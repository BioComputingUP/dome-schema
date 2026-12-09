#!/usr/bin/env python3
"""Validate the DOME 2.0 example entries and run negative tests (both variants).

Checks:
  1. every schema is a valid Draft-07 schema
  2. the empty template passes the DRAFT schema
  3. the worked example passes the COMPLETE schema and the cross-reference check
  4. negative tests fail as expected (gate on + core sub-answer missing; gate off + answer given;
     bad allowed value; bad ID format; dangling reference; duplicate ID)

Usage: python3 validate_examples.py [entry.json --variant A|B]   (no arguments = run the full test suite)
"""
import copy
import json
import sys
from pathlib import Path

from jsonschema import Draft7Validator

HERE = Path(__file__).resolve().parent
FOLDERS = {"A": "consolidated-artefacts", "B": "per-section-availability"}
ID_FIELDS = {"datasets": "dataset_id", "splits": "split_id", "components": "component_id",
             "evaluations": "evaluation_id", "artefacts": "artefact_id"}
PREFIX_TYPE = {"D": "dataset", "S": "split", "C": "component", "EV": "evaluation", "A": "artefact"}


def ref_errors(entry, schema):
    """Cross-reference integrity: IDs unique, every REF points at an existing item of an allowed type."""
    errs, ids = [], {}
    for sec, f in ID_FIELDS.items():
        for i, it in enumerate(entry.get(sec, []) or []):
            v = it.get(f)
            if v in ids:
                errs.append(f"duplicate ID {v}")
            ids[v] = sec

    def walk(node, sch, path):
        if isinstance(node, dict):
            props = sch.get("properties", {})
            for k, v in node.items():
                walk(v, props.get(k, {}), f"{path}.{k}")
        elif isinstance(node, list):
            items = sch.get("items", {})
            if sch.get("x-dome-answer-type") == "REF-N":
                for v in node:
                    if v not in ids:
                        errs.append(f"{path}: reference {v} does not exist")
            for i, v in enumerate(node):
                walk(v, items, f"{path}[{i}]")
        elif isinstance(node, str) and sch.get("x-dome-answer-type") == "REF" and node not in ids:
            errs.append(f"{path}: reference {node} does not exist")

    def unwrap(s):
        # properties may be wrapped as {"allOf": [base, NONEMPTY], "title": ...}
        if "allOf" in s and "properties" not in s and s["allOf"] and isinstance(s["allOf"][0], dict):
            base = dict(s["allOf"][0])
            return base
        return s

    def norm(s):
        if isinstance(s, dict):
            s = unwrap(s)
            out = dict(s)
            if "properties" in s:
                out["properties"] = {k: norm(v) for k, v in s["properties"].items()}
            if "items" in s and isinstance(s["items"], dict):
                out["items"] = norm(s["items"])
            return out
        return s
    walk(entry, norm(schema), "$")
    return errs


def validate(entry, variant, draft=False):
    sch = json.load(open(HERE / FOLDERS[variant] / f"dome2-entry-schema{'.draft' if draft else ''}.json"))
    v = Draft7Validator(sch)
    errors = [f"{e.json_path}: {e.message[:160]}" for e in sorted(v.iter_errors(entry), key=lambda e: e.json_path)]
    if not draft:
        errors += ref_errors(entry, sch)
    return errors


def expect(name, errors, should_fail):
    ok = bool(errors) == should_fail
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + ("" if ok else f"  -> {errors[:3] if errors else 'no errors'}"))
    return ok


def suite():
    all_ok = True
    for var, folder in FOLDERS.items():
        print(f"variant {var} ({folder})")
        for f in ("dome2-entry-schema.json", "dome2-entry-schema.draft.json"):
            Draft7Validator.check_schema(json.load(open(HERE / folder / f)))
        print("  [PASS] schemas are valid Draft-07")
        tmpl = json.load(open(HERE / folder / "dome2-entry-template.json"))
        ex = json.load(open(HERE / folder / "dome2-entry-example.json"))
        all_ok &= expect("empty template passes the draft schema", validate(tmpl, var, draft=True), False)
        all_ok &= expect("empty template is NOT complete", validate(tmpl, var), True)
        errs = validate(ex, var)
        all_ok &= expect("worked example passes the complete schema + references", errs, False)

        def neg(name, mutate):
            e = copy.deepcopy(ex)
            mutate(e)
            return expect(name, validate(e, var), True)

        all_ok &= neg("gate on, core sub-answer missing (feature selection yes, train-only blank)",
                      lambda e: e["components"][1]["optimisation"]["features"].update(feature_selection_performed="yes"))
        all_ok &= neg("profile gate off, gated answer given (RL reward without RL paradigm)",
                      lambda e: e["components"][1]["optimisation"]["parameters"]["reward"].update(definition="binding score"))
        all_ok &= neg("profile gate on, core answer missing (foundation model used, upstream overlap blank)",
                      lambda e: e["splits"][0]["leakage"].update(upstream_overlap=None))
        all_ok &= neg("row-level gate (closed API model without identifier)",
                      lambda e: e["components"][1]["optimisation"]["upstream"]["upstream_models"][0].update(access="closed_api"))
        all_ok &= neg("'Other' chosen without specifying",
                      lambda e: e["datasets"][0]["provenance"]["sources"][0].update(source_type="other"))
        all_ok &= neg("value not in the allowed list", lambda e: e["profile"].update(foundation_model_use="maybe"))
        all_ok &= neg("bad ID format", lambda e: e["datasets"][0].update(dataset_id="dataset-1"))
        all_ok &= neg("dangling reference (evaluation points at D9)", lambda e: e["evaluations"][0].update(datasets=["D9"]))
        all_ok &= neg("duplicate dataset ID", lambda e: e["datasets"][1].update(dataset_id="D1"))
        all_ok &= neg("unknown field", lambda e: e["profile"].update(colour="blue"))
        all_ok &= neg("no evaluations", lambda e: e.update(evaluations=[]))
    print("ALL TESTS PASSED" if all_ok else "SOME TESTS FAILED")
    return all_ok


if __name__ == "__main__":
    if len(sys.argv) > 1:
        entry = json.load(open(sys.argv[1]))
        var = sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else "A"
        errs = validate(entry, var, draft="--draft" in sys.argv)
        print("VALID" if not errs else "INVALID\n" + "\n".join(errs))
        sys.exit(1 if errs else 0)
    sys.exit(0 if suite() else 1)
