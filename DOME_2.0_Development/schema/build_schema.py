#!/usr/bin/env python3
"""Build the DOME 2.0 entry schemas, templates and annotated files from the question set.

Reads  dome2-question-set.json
Writes, for each variant (A = consolidated-artefacts/, B = per-section-availability/):
  dome2-entry-schema.json        JSON Schema Draft-07, "complete" mode: core questions required when shown,
                                 gates enforced both ways (shown -> answered if core; hidden -> empty / not_applicable)
  dome2-entry-schema.draft.json  same structure, types and allowed values only (for partial drafts / Copilot output)
  dome2-entry-template.json      EMPTY "pure" entry: every key, empty values, one empty item per repeatable list
  dome2-entry-annotated.json     same shape; every value replaced by its question, type, allowed values and gate

Gates are compiled to Draft-07 if/then/else. Conditions on the Profile ("$.") are expanded at the entry root and pushed
into each repeated item; conditions inside an item ("@.") or table row ("^.") are compiled at that level.

Usage: python3 build_schema.py
"""
import copy
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
QS = json.load(open(HERE / "dome2-question-set.json"))
VARIANTS = {"A": "consolidated-artefacts", "B": "per-section-availability"}
BASE_ID = "https://github.com/BioComputingUP/dome-schema/blob/main/DOME_2.0_Development/schema"
REF_PREFIX = {"dataset": "D", "split": "S", "component": "C", "evaluation": "EV", "artefact": "A"}
SPDX_SPECIAL = ["inherited_from_source", "not_stated", "proprietary", "other"]
SPDX_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9.+\-]*( (AND|OR|WITH) [A-Za-z0-9][A-Za-z0-9.+\-]*)*$"

EMPTYISH = {"anyOf": [{"type": "null"}, {"const": ""}, {"type": "array", "maxItems": 0}]}
NONEMPTY = {"not": EMPTYISH}
EMPTY_LEAF = {"anyOf": [{"type": "null"}, {"const": ""}, {"type": "array", "maxItems": 0}, {"const": "not_applicable"},
                        {"type": "array", "items": {"const": "not_applicable"}}]}

# ----------------------------------------------------------------------------- variant filtering


def keep(node, v):
    return node.get("variants") is None or v in node["variants"]


def filtered(node, v):
    if not keep(node, v):
        return None
    n = dict(node)
    if "children" in n:
        n["children"] = [c for c in (filtered(x, v) for x in n["children"]) if c is not None]
    return n


def with_other(children):
    """Expand allow_other into a companion '<key>_other' text field gated on the 'other' option."""
    out = []
    for c in children:
        out.append(c)
        if c["kind"] == "question" and c.get("allow_other"):
            op = "contains_any" if c["answer_type"] == "VOCAB-N" else "in"
            out.append({"kind": "question", "key": c["key"] + "_other", "path": c["path"] + "_other",
                        "question": f"If 'Other': specify ({c['question'][:60].rstrip('?')})", "answer_type": "TEXT-S",
                        "tier": c["tier"], "other_of": c["key"], "required_when_shown": True,
                        "gate": {"when": {"field": "<sibling>", "op": op, "value": ["other"]}, "text": "Shown if 'Other' is chosen."}})
    return out


# ----------------------------------------------------------------------------- leaf schemas


def opt_values(q):
    return [o["value"] for o in q.get("options", [])]


def leaf_base(q, draft):
    """Type / allowed-value schema for a question (null and empty always structurally allowed)."""
    t = q["answer_type"]
    if t in ("BOOL4", "VOCAB-1"):
        s = {"enum": opt_values(q) + [None]}
    elif t == "VOCAB-N":
        s = {"type": "array", "items": {"enum": opt_values(q)}, "uniqueItems": True}
    elif t in ("INT", "NUM"):
        num = {"type": "integer", "minimum": 0} if t == "INT" else {"type": "number"}
        s = {"anyOf": [num, {"type": "null"}] + ([{"enum": q["also_allowed"]}] if q.get("also_allowed") else [])}
    elif t in ("TEXT-S", "TEXT-L", "URL-PID"):
        s = {"type": ["string", "null"]}
        if t == "TEXT-S":
            s["maxLength"] = 500
    elif t == "DATE":
        s = {"anyOf": [{"type": "string", "pattern": r"^\d{4}(-\d{2}(-\d{2})?)?$"}, {"type": "null"}]}
    elif t == "SPDX-N":
        s = {"type": "array", "uniqueItems": True,
             "items": {"anyOf": [{"enum": SPDX_SPECIAL}, {"type": "string", "pattern": SPDX_PATTERN}]}}
    elif t == "ID":
        s = {"anyOf": [{"type": "string", "pattern": f"^{q['_id_prefix']}[1-9][0-9]*$"}, {"type": "null"}]}
    elif t in ("REF", "REF-N"):
        pre = "|".join(REF_PREFIX[r] for r in q["ref_types"])
        one = {"type": "string", "pattern": f"^({pre})[1-9][0-9]*$"}
        s = {"anyOf": [one, {"type": "null"}]} if t == "REF" else {"type": "array", "items": one, "uniqueItems": True}
    elif t == "TABLE":
        s = {"type": "array", "items": row_schema(q, draft)}
    elif t == "DERIVED":
        s = {"readOnly": True}
    else:
        raise ValueError(t)
    return annotate(s, q)


def annotate(s, q):
    s = dict(s)
    s["title"] = q["question"]
    desc = [q.get("help")] if q.get("help") else []
    if q.get("gate"):
        desc.append(q["gate"]["text"])
    if desc:
        s["description"] = " ".join(desc)
    s["x-dome-answer-type"] = q["answer_type"]
    s["x-dome-tier"] = q["tier"]
    if q.get("gate") and q["gate"]["when"].get("field") != "<sibling>":
        s["x-dome-gate"] = q["gate"]
    if q.get("options") and q["answer_type"] != "BOOL4":
        s["x-dome-option-labels"] = {o["value"]: o["label"] for o in q["options"]}
    if q.get("ontology_hint"):
        s["x-dome-ontology"] = q["ontology_hint"]
    if q.get("unit"):
        s["x-dome-unit"] = q["unit"]
    if q.get("legacy_review_ids"):
        s["x-dome-review-ids"] = q["legacy_review_ids"]
    if q.get("derived_from"):
        s["x-dome-derived-from"] = q["derived_from"]
    return s


def empty_schema(node):
    if node["kind"] == "group":
        return {"anyOf": [{"type": "null"},
                          {"type": "object", "properties": {c["key"]: empty_schema(c) for c in with_other(node["children"])}}]}
    if node.get("answer_type") == "TABLE":
        return {"anyOf": [{"type": "null"}, {"type": "array", "items": empty_row(node)}]}
    return EMPTY_LEAF


# ----------------------------------------------------------------------------- conditions


def ckey(a):
    return json.dumps(a, sort_keys=True)


def atoms(c):
    if c is True or c is False:
        return []
    if "all" in c or "any" in c:
        return [a for x in c.get("all", c.get("any", [])) for a in atoms(x)]
    return [c]


def simplify(c, assign):
    if c is True or c is False:
        return c
    if "all" in c or "any" in c:
        is_all = "all" in c
        parts = [simplify(x, assign) for x in c["all" if is_all else "any"]]
        if is_all:
            if any(p is False for p in parts):
                return False
            parts = [p for p in parts if p is not True]
            return True if not parts else parts[0] if len(parts) == 1 else {"all": parts}
        if any(p is True for p in parts):
            return True
        parts = [p for p in parts if p is not False]
        return False if not parts else parts[0] if len(parts) == 1 else {"any": parts}
    return assign.get(ckey(c), c)


def nest(rel, leaf, required=True):
    """properties chain along a dotted path, ending in `leaf`."""
    parts = [p for p in rel.split(".") if p]
    s = leaf
    for p in reversed(parts):
        s = {"properties": {p: s}}
        if required:
            s["required"] = [p]
    return s


def atom_schema(a, strip):
    rel = a["field"][len(strip):]
    op, v = a["op"], a["value"]
    if op == "eq":
        return nest(rel, {"const": v})
    if op == "in":
        return nest(rel, {"enum": v})
    if op == "contains_any":
        return nest(rel, {"type": "array", "contains": {"enum": v}})
    if op == "not_contains_any":
        return {"not": nest(rel, {"type": "array", "contains": {"enum": v}})}
    if op == "min_items":
        return nest(rel, {"type": "array", "minItems": v})
    raise ValueError(op)


def compile_level(c, prefix, then_fn, else_fn):
    """Shannon-expand condition c over atoms with the given scope prefix ('@.' or '^.')."""
    c = simplify(c, {})
    if c is True:
        return then_fn()
    if c is False:
        return else_fn()
    local = [a for a in atoms(c) if a["field"].startswith(prefix)]
    assert local and len(local) == len(atoms(c)), (prefix, c)
    a = local[0]
    return {"if": atom_schema(a, prefix),
            "then": compile_level(simplify(c, {ckey(a): True}), prefix, then_fn, else_fn),
            "else": compile_level(simplify(c, {ckey(a): False}), prefix, then_fn, else_fn)}


def compile_root(c, repeat_key, rel, T, E):
    """Gate compiled at the entry root. T/E are (schema, required) applied at `rel` (inside repeat items if repeat_key)."""
    c = simplify(c, {})

    def place(X):
        sch, req = X
        inner = nest(rel, sch, required=req)
        return {"properties": {repeat_key: {"items": inner}}} if repeat_key else inner

    if c is True or c is False:
        return place(T if c else E)
    roots = [a for a in atoms(c) if a["field"].startswith("$.")]
    if roots:
        a = roots[0]
        return {"if": atom_schema(a, "$."),
                "then": compile_root(simplify(c, {ckey(a): True}), repeat_key, rel, T, E),
                "else": compile_root(simplify(c, {ckey(a): False}), repeat_key, rel, T, E)}
    assert repeat_key, ("item-level condition outside a repeat", c)
    item = compile_level(c, "@.", lambda: nest(rel, T[0], T[1]), lambda: nest(rel, E[0], E[1]))
    return {"properties": {repeat_key: {"items": item}}}


# ----------------------------------------------------------------------------- objects


ROOT_RULES = []   # (populated during a build) root-level allOf entries


def eff_and(parent, own):
    if parent is None:
        return own
    if own is None:
        return parent
    return {"all": [parent, own]}


def resolve_sibling(cond, q, parent_rel_prefix):
    """Companion '_other' fields gate on their sibling question; rewrite '<sibling>' to a real path."""
    if cond.get("field") == "<sibling>":
        return dict(cond, field=parent_rel_prefix + q["other_of"])
    return cond


def row_schema(table_q, draft):
    cols = with_other(table_q["columns"])
    props, rules, req = {}, [], []
    for c in cols:
        props[c["key"]] = leaf_base(c, draft)
        if draft:
            continue
        g = c.get("gate")
        cond = None
        if g:
            cond = resolve_sibling(g["when"], c, "^.")
        if cond is None:
            if c["key"] in (table_q.get("required_columns") or []):
                req.append(c["key"])
                props[c["key"]] = {"allOf": [props[c["key"]], NONEMPTY]}
        else:
            is_req = c["tier"] == "core" or c.get("required_when_shown") or c["key"] in (table_q.get("required_columns") or [])
            T = (NONEMPTY, True) if is_req else ({}, False)
            rules.append(compile_level(cond, "^.", lambda T=T, k=c["key"]: nest(k, T[0], T[1]),
                                       lambda k=c["key"], cc=c: nest(k, EMPTY_LEAF, False)))
    s = {"type": "object", "additionalProperties": False, "properties": props}
    if req:
        s["required"] = req
    if rules:
        s["allOf"] = rules
    if draft:
        return s
    return {"anyOf": [empty_row(table_q), s]}


def empty_row(table_q):
    return {"type": "object", "properties": {c["key"]: EMPTY_LEAF for c in with_other(table_q["columns"])}}


def nonempty_for(q):
    """'Answered' test: for tables, at least one row that is not an empty placeholder."""
    if q.get("answer_type") == "TABLE":
        return {"type": "array", "contains": {"not": empty_row(q)}}
    return NONEMPTY


def object_schema(node, draft, scope, rel_prefix, parent_cond):
    """node: group or repeat item. scope: (repeat_key or None). rel_prefix: dotted path of this object within scope."""
    props, req = {}, []
    for c in with_other(node["children"]):
        own = c.get("gate", {}).get("when") if c.get("gate") else None
        if own is not None:
            own = resolve_sibling(own, c, ("@." if scope else "$.") + rel_prefix)
        cond = eff_and(parent_cond, own)
        rel = rel_prefix + c["key"]
        if c["kind"] == "group":
            props[c["key"]] = object_schema(c, draft, scope, rel + ".", cond)
            props[c["key"]] = dict(props[c["key"]], title=c["title"], **({"description": " ".join(
                x for x in (c.get("help"), c.get("gate", {}).get("text")) if x)} if (c.get("help") or c.get("gate")) else {}))
            if c.get("gate"):
                props[c["key"]]["x-dome-gate"] = c["gate"]
            if c.get("legacy_review_ids"):
                props[c["key"]]["x-dome-review-ids"] = c["legacy_review_ids"]
            if not draft and own is not None:
                ROOT_RULES.append(compile_root(cond, scope, rel, ({}, False), (empty_schema(c), False)))
            continue
        props[c["key"]] = leaf_base(c, draft)
        if draft or c["answer_type"] == "DERIVED":
            continue
        is_core = c["tier"] == "core" or c["answer_type"] == "ID" or bool(c.get("required_when_shown"))
        if cond is None:
            if is_core:
                req.append(c["key"])
                props[c["key"]] = {"allOf": [props[c["key"]], nonempty_for(c)], "title": props[c["key"]]["title"]}
        else:
            T = (nonempty_for(c), True) if is_core else ({}, False)
            ROOT_RULES.append(compile_root(cond, scope, rel, T, (empty_schema(c), False)))
    s = {"type": "object", "additionalProperties": False, "properties": props}
    if req:
        s["required"] = req
    return s


def entry_schema(sections, v, draft):
    ROOT_RULES.clear()
    props = {"_comment": {"type": "string", "title": "Free comment (ignored)"},
             "schema_version": {"const": QS["version"],
                                "title": "DOME question-set version this entry follows"},
             "variant": {"const": VARIANTS[v], "title": "Release-information layout"}}
    req = ["schema_version", "variant"] if not draft else []
    for s in sections:
        if s["kind"] == "repeat":
            for c in s["children"]:
                if c["answer_type"] == "ID" if c["kind"] == "question" else False:
                    c["_id_prefix"] = s["id_prefix"]
            item = object_schema(s, draft, s["key"], "", None)
            arr = {"type": "array", "title": s["title"], "description": s.get("help", ""), "items": item,
                   "x-dome-repeat": f"one item per {s['key'][:-1]}", "x-dome-id-prefix": s["id_prefix"]}
            if not draft and s.get("min_items"):
                arr["minItems"] = s["min_items"]
                req.append(s["key"])
            props[s["key"]] = arr
        else:
            props[s["key"]] = object_schema(s, draft, None, s["key"] + ".", None)
            props[s["key"]].update(title=s["title"], description=s.get("help", ""))
            if not draft and s["key"] != "derived":
                req.append(s["key"])
    schema = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "$id": f"{BASE_ID}/{VARIANTS[v]}/dome2-entry-schema{'.draft' if draft else ''}.json",
        "title": f"DOME 2.0 entry ({VARIANTS[v]}{', draft' if draft else ''})",
        "description": (f"{QS['description']} Variant {v}: {QS['conventions']['variants'][v]}. "
                        + ("DRAFT mode: checks structure, types and allowed values only; nothing is required and gates are not enforced."
                           if draft else "COMPLETE mode: core questions must be answered when shown; questions whose gate is false "
                                         "must be empty or 'not_applicable'. Cross-references between IDs are checked by validate_examples.py.")),
        "x-dome-question-set-version": QS["version"],
        "type": "object", "additionalProperties": False, "properties": props, "required": req,
    }
    if not draft and ROOT_RULES:
        schema["allOf"] = list(ROOT_RULES)
    return schema


# ----------------------------------------------------------------------------- template & annotated


def template_value(q):
    t = q["answer_type"]
    if t in ("VOCAB-N", "REF-N", "SPDX-N"):
        return []
    if t == "TABLE":
        return [{c["key"]: template_value(c) for c in with_other(q["columns"])}]
    if t in ("TEXT-S", "TEXT-L", "URL-PID"):
        return ""
    return None


def template_obj(node):
    out = {}
    for c in with_other(node["children"]):
        out[c["key"]] = template_obj(c) if c["kind"] == "group" else template_value(c)
    return out


def describe(q):
    t = q["answer_type"]
    bits = [f"{t} [{q['tier']}] {q['question']}"]
    if q.get("options") and t != "BOOL4":
        bits.append("Allowed: " + " | ".join(o["value"] for o in q["options"]))
    elif t == "BOOL4":
        bits.append("Allowed: yes | no | not_reported | not_applicable")
    if q.get("also_allowed"):
        bits.append("Or: " + " | ".join(q["also_allowed"]))
    if t == "SPDX-N":
        bits.append("Allowed: SPDX identifiers (e.g. MIT, Apache-2.0, CC-BY-4.0) or " + " | ".join(SPDX_SPECIAL))
    if t in ("REF", "REF-N"):
        bits.append("Allowed: IDs of " + ", ".join(f"{r}s ({REF_PREFIX[r]}1, {REF_PREFIX[r]}2 ...)" for r in q["ref_types"]))
    if t == "ID":
        bits.append(f"Format: {q.get('_id_prefix', '')}1, {q.get('_id_prefix', '')}2 ...")
    if t == "DATE":
        bits.append("Format: YYYY, YYYY-MM or YYYY-MM-DD")
    if t == "DERIVED":
        bits.append("Computed by the Registry from: " + ", ".join(q.get("derived_from", [])))
    if q.get("ontology_hint"):
        bits.append(f"Vocabulary: {q['ontology_hint']}")
    if q.get("gate"):
        bits.append(q["gate"]["text"])
    return " — ".join(bits)


def annotated_obj(node, is_section=False):
    out = {}
    if node["kind"] in ("group", "repeat"):
        label = "_section" if is_section else "_group"
        txt = node.get("title", "")
        if node.get("help"):
            txt += ". " + node["help"]
        if node.get("gate"):
            txt += " " + node["gate"]["text"]
        out[label] = txt
    for c in with_other(node["children"]):
        if c["kind"] == "group":
            out[c["key"]] = annotated_obj(c)
        elif c["answer_type"] == "TABLE":
            row = {"_table": describe(c)}
            row.update({cc["key"]: describe(cc) for cc in with_other(c["columns"])})
            out[c["key"]] = [row]
        else:
            out[c["key"]] = describe(c)
    return out


# ----------------------------------------------------------------------------- checks on the question set itself


def check_gates(sections):
    """Every gate must point at an existing field and use values it can take."""
    index = {}

    def reg(node, scope, rel):
        for c in node.get("children", []):
            r = rel + c["key"]
            index[(scope, r)] = c
            if c["kind"] == "group":
                reg(c, scope, r + ".")
    for s in sections:
        if s["kind"] == "repeat":
            reg(s, "@", "")
        else:
            index[("$", s["key"])] = s
            reg(s, "$", s["key"] + ".")
    problems = []

    def chk(cond, where, cols=None):
        for a in atoms(cond):
            f = a["field"]
            if f.startswith("^."):
                tgt = next((c for c in cols or [] if c["key"] == f[2:]), None)
            else:
                tgt = index.get((f[0], f[2:]))
            if tgt is None:
                problems.append(f"{where}: unknown gate field {f}")
                continue
            if a["op"] in ("eq", "in", "contains_any", "not_contains_any") and tgt.get("options"):
                vals = a["value"] if isinstance(a["value"], list) else [a["value"]]
                bad = [x for x in vals if x not in opt_values(tgt)]
                if bad:
                    problems.append(f"{where}: values {bad} not options of {f}")

    def visit(node):
        for c in node.get("children", []):
            if c.get("gate"):
                chk(c["gate"]["when"], c["path"])
            for col in c.get("columns", []) or []:
                if col.get("gate"):
                    chk(col["gate"]["when"], col["path"], c["columns"])
            visit(c)
    for s in sections:
        visit(s)
    return problems


# ----------------------------------------------------------------------------- main


def main():
    probs = check_gates(QS["sections"])
    assert not probs, "\n".join(probs)
    for v, folder in VARIANTS.items():
        out = HERE / folder
        out.mkdir(exist_ok=True)
        secs = [x for x in (filtered(s, v) for s in QS["sections"]) if x is not None]
        for s in secs:
            if s["kind"] == "repeat":
                for c in s["children"]:
                    if c["kind"] == "question" and c["answer_type"] == "ID":
                        c["_id_prefix"] = s["id_prefix"]
        full = entry_schema(copy.deepcopy(secs), v, draft=False)
        draft = entry_schema(copy.deepcopy(secs), v, draft=True)
        template = {"schema_version": QS["version"], "variant": folder}
        annotated = {"_comment": (f"DOME 2.0 entry — POSSIBLE VALUES ({folder}). Each value describes the question: answer type, "
                                  "[tier], question text, allowed values, and when it is shown. Copy dome2-entry-template.json "
                                  "to start an entry; repeat list items as needed (D1, D2 ... / C1, C2 ...)."),
                     "schema_version": f"Fixed: {QS['version']}", "variant": f"Fixed: {folder}"}
        for s in secs:
            if s["kind"] == "repeat":
                item_t = template_obj(s)
                template[s["key"]] = [item_t]
                annotated[s["key"]] = [annotated_obj(s, is_section=True)]
            else:
                template[s["key"]] = template_obj(s)
                annotated[s["key"]] = annotated_obj(s, is_section=True)
        for name, obj in [("dome2-entry-schema.json", full), ("dome2-entry-schema.draft.json", draft),
                          ("dome2-entry-template.json", template), ("dome2-entry-annotated.json", annotated)]:
            json.dump(obj, open(out / name, "w"), indent=1, ensure_ascii=False)
        print(f"variant {v} ({folder}): {len(full.get('allOf', []))} gate rules; files written")


if __name__ == "__main__":
    main()
