#!/usr/bin/env python3
"""DOME 2.0 schema built from the 108 questions exactly as sent in the four review Google Forms.

    python3 build_from_form.py --from-md PATH/DOME2_question_set_review_version.md   # (re)extract dome2-questions.json
    python3 build_from_form.py                                                      # build schema files + run tests

dome2-questions.json   the 108 form questions verbatim: question, answer format, options, purpose
dome2-entry-schema.json      JSON Schema (Draft-07) for an entry answering those questions
dome2-entry-template.json    empty entry ("pure" version)
dome2-entry-annotated.json   same shape; every value states the question, answer format and possible values

Nothing is reworded, added or removed. The only structure added is what the forms state:
  Data is answered per dataset, Optimisation per model component, Model per component, Evaluation once.
Gates are added only where the question itself says "If ..." and points at an option of an earlier form question.
"""
import json
import re
import sys
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft7Validator

HERE = Path(__file__).parent
QFILE = HERE / "dome2-questions.json"
BASE_ID = "https://github.com/BioComputingUP/dome-schema/DOME_2.0_Development/schema"
LABELS = "Options|Units|Type|Methods|Hardware|Uncertainty|Method"
PILLAR_KEY = {"D": "data", "O": "optimisation", "M": "model", "E": "evaluation"}
REPEATED = {"D": "per dataset", "O": "per model component", "M": "per model component"}   # as stated in the form

# Conditional questions, taken from the question's own "If ..." wording (form text quoted in `because`).
GATES = {
    "D1.4": ("D1.3", ["Public database"], "If the data comes from a database"),
    "D1.11": ("D1.2", ["Pretraining"], "For pretraining data"),
    "D2.5": ("D2.4", ["Categorical"], "If the target is categorical"),
    "D2.6": ("D2.4", ["Continuous"], "If the target is continuous"),
    "O1.4": ("O1.3", ["Modified existing", "New"], "If new or modified"),
    "O5.3": ("O5.2", ["Yes"], "If yes"),
    "E1.7": ("E1.1", ["Simulation"], "If simulation was used"),
    "E1.9": ("E1.8", ["Assessed and quantified", "Assessed qualitatively"], "If assessed"),
}
# Two answers are "NUM, NUM": the two numbers are named from the question's own words.
PAIR_NAMES = {"D2.3": ["NUM (labelled)", "NUM (unlabelled)"], "O4.1": ["NUM (total)", "NUM (trainable)"]}
# O2.2 is a TABLE whose columns are the items listed in the question.
TABLE_COLS = {"O2.2": ["name", "version/checkpoint", "layer used", "embedding dimension"]}


# ------------------------------------------------------------------ 1. extract the form questions verbatim
def split_opts(text):
    return [o.strip() for o in text.strip().rstrip(".").split(" · ")]


def parse_md(path):
    md = Path(path).read_text()
    out = {"title": re.search(r"^# (.+)$", md, re.M).group(1),
           "about": md.split("\n\n")[1].strip(),
           "answer_format_codes": dict(re.findall(r"^\| ([A-Z/\-]+) \| (.+?) \|$", md.split("## Answer format codes")[1].split("---")[0], re.M)),
           "pillars": []}
    out["answer_format_codes"].pop("Code", None)
    for pblock in re.split(r"^## (?=[DOME] – )", md, flags=re.M)[1:]:
        ptitle, rest = pblock.split("\n", 1)
        pillar = {"title": ptitle.strip(), "description": re.search(r"^\*(.+)\*$", rest, re.M).group(1), "subsections": []}
        for sblock in re.split(r"^### ", rest, flags=re.M)[1:]:
            stitle = sblock.split("\n", 1)[0].strip()
            qs = []
            for m in re.finditer(r"\*\*([DOME]\d+\.\d+)\*\* (.+?)\n- \*\*Answer format:\*\* (.+?)\n- \*\*Purpose:\*\* (.+?)\n", sblock):
                qid, text, fmt, purpose = (x.strip() for x in m.groups())
                q = {"id": qid, "question": text, "answer_format": fmt}
                if qid == "E2.1":
                    groups = fmt.split("grouped by task: ", 1)[1]
                    q["options"] = {}
                    for g in split_opts(groups):
                        gm = re.match(r"(.+?) \((.+)\)$", g)
                        q["options"][gm.group(1) if gm else g] = [x.strip() for x in gm.group(2).split(", ")] if gm else [g]
                elif re.match(r"VOCAB \(ordinal 0–5\): ", fmt):
                    q["options"] = split_opts(fmt.split(": ", 1)[1])
                else:
                    for label, vals in re.findall(rf"({LABELS}): (.+?)(?=\. (?:{LABELS}): |$)", fmt):
                        q["options" if label == "Options" else label] = split_opts(vals)
                q["purpose"] = purpose
                qs.append(q)
            pillar["subsections"].append({"title": stitle, "questions": qs})
        out["pillars"].append(pillar)
    n = sum(len(s["questions"]) for p in out["pillars"] for s in p["subsections"])
    assert n == 108, n
    QFILE.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"dome2-questions.json: {n} questions extracted verbatim")


# ------------------------------------------------------------------ 2. answer shape from the answer-format codes
def code_of(part):
    for c in ("BOOL", "SPDX", "TEXT-L", "TEXT", "NUM", "VOCAB", "URL/ID", "TABLE", "DERIVED"):
        if part.startswith(c):
            return c
    return "TEXT"   # unlabelled parts such as "date", "version/date", "unit", "benchmark name/PID"


def parts_of(q, by_id):
    """[(key, kind, options)] for one question. kind: BOOL, VOCAB, NUM, TEXT, TABLE, LIST, DERIVED."""
    fmt, qid = q["answer_format"], q["id"]
    if fmt.startswith("DERIVED"):
        return [(None, "DERIVED", None)]
    head = re.split(rf"\. (?:{LABELS}|If yes)|: |, grouped", fmt)[0]
    raw = re.split(r" \+ |, (?![^()]*\))", head)
    labelled = [k for k in q if k in LABELS.split("|") and k != "Options"]
    parts = []
    for i, p in enumerate(raw):
        c = code_of(p)
        kind = {"SPDX": "TEXT", "TEXT-L": "TEXT", "URL/ID": "TEXT"}.get(c, c)
        if c == "VOCAB":
            if qid == "E1.2":
                opts = by_id["D3.4"]["options"]                      # "same levels as D3.4"
            elif isinstance(q.get("options"), dict):
                opts = [m for ms in q["options"].values() for m in ms]
            else:
                opts = q.get("options")
            if labelled and qid == "E4.1":
                parts += [(lab, "VOCAB", q[lab]) for lab in labelled]
                continue
            if labelled:
                parts.append((labelled[0], "VOCAB", q[labelled[0]]))
                continue
            parts.append((p, "VOCAB" if opts else "TEXT", opts))
        else:
            parts.append((p, kind, None))
    if qid in PAIR_NAMES:
        parts = [(PAIR_NAMES[qid][i], k, o) for i, (_, k, o) in enumerate(parts)]
    if "Type" in q and not any(k == "Type" for k, _, _ in parts):  # D1.12: URL/ID. Type: ...
        parts.append(("Type", "VOCAB", q["Type"]))
    if fmt.startswith("BOOL. If yes: "):                            # D1.8
        parts.append(("If yes: ordered list of levels", "LIST", None))
    if len(parts) == 1:
        parts = [(None,) + parts[0][1:]]
    return parts


def table_cols(q):
    if q["id"] in TABLE_COLS:
        return TABLE_COLS[q["id"]]
    m = re.search(r"TABLE \((.+?) → (.+?)\)", q["answer_format"])
    return [m.group(1), m.group(2)]


def leaf_schema(kind, opts, q):
    if kind == "BOOL":
        return {"enum": ["Yes", "No", ""]}
    if kind == "VOCAB":
        return {"anyOf": [{"enum": opts + [""]}, {"type": "array", "items": {"enum": opts}, "uniqueItems": True}]}
    if kind == "NUM":
        return {"type": ["number", "null"]}
    if kind == "LIST":
        return {"type": "array", "items": {"type": "string"}}
    if kind == "TABLE":
        cols = table_cols(q)
        return {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                           "properties": {c: ({"type": ["number", "null"]} if c in ("N", "embedding dimension")
                                                              else {"type": "string"}) for c in cols}}}
    if kind == "DERIVED":
        return {"description": "Not asked: calculated automatically. " + q["answer_format"]}
    return {"type": "string"}


def empty_leaf(kind):
    return {"BOOL": {"const": ""}, "VOCAB": {"anyOf": [{"const": ""}, {"type": "array", "maxItems": 0}]},
            "NUM": {"type": "null"}, "LIST": {"maxItems": 0}, "TABLE": {"maxItems": 0}, "DERIVED": {}}.get(kind, {"const": ""})


def template_leaf(kind):
    return {"NUM": None, "LIST": [], "TABLE": [], "DERIVED": None}.get(kind, "")


def answer_schema(q, by_id, empty=False):
    parts = parts_of(q, by_id)
    f = (lambda k, o: empty_leaf(k)) if empty else (lambda k, o: leaf_schema(k, o, q))
    if parts[0][0] is None:
        return f(parts[0][1], parts[0][2])
    return {"type": "object", "additionalProperties": False, "required": [k for k, _, _ in parts],
            "properties": {k: f(kind, o) for k, kind, o in parts}}


def answer_template(q, by_id):
    parts = parts_of(q, by_id)
    if parts[0][0] is None:
        return template_leaf(parts[0][1])
    return {k: template_leaf(kind) for k, kind, _ in parts}


def describe(kind, opts, q):
    if kind == "VOCAB":
        return "one option, or a list of options, from: " + " · ".join(opts)
    if kind == "BOOL":
        return "Yes | No"
    if kind == "TABLE":
        return "list of rows, each {" + ", ".join(f'"{c}"' for c in table_cols(q)) + "}"
    return {"NUM": "number", "LIST": "list of text", "DERIVED": "not asked (calculated automatically)"}.get(kind, "text")


def annotated_value(q, by_id):
    parts = parts_of(q, by_id)
    s = f"{q['question']} — Answer format: {q['answer_format']}"
    if parts[0][0] is None:
        s += f" — Fill with: {describe(parts[0][1], parts[0][2], q)}"
    else:
        s += " — Fill with: {" + "; ".join(f'"{k}": {describe(kind, o, q)}' for k, kind, o in parts) + "}"
    if q["id"] in GATES:
        src, vals, because = GATES[q["id"]]
        s += f" — {because}: leave empty unless {src} is " + " or ".join(f"'{v}'" for v in vals)
    return s


# ------------------------------------------------------------------ 3. build
def includes(vals):
    return {"anyOf": [{"enum": vals}, {"type": "array", "contains": {"enum": vals}}]}


def build():
    Q = json.loads(QFILE.read_text())
    by_id = {q["id"]: q for p in Q["pillars"] for s in p["subsections"] for q in s["questions"]}
    for qid, (src, vals, _) in GATES.items():
        opts = by_id[src].get("options") or ["Yes", "No"]
        assert all(v in opts for v in vals), (qid, vals)

    schema = {"$schema": "http://json-schema.org/draft-07/schema#", "$id": f"{BASE_ID}/dome2-entry-schema.json",
              "title": "DOME 2.0 entry — 108 review-form questions",
              "description": "Answers to the 108 DOME 2.0 questions exactly as sent in the review Google Forms. Keys are the "
                             "form's question IDs. Data is answered per dataset, Optimisation and Model per model component, "
                             "Evaluation once. Empty values ('' / null / []) mean not yet answered.",
              "type": "object", "additionalProperties": False, "required": list(PILLAR_KEY.values()),
              "properties": {"_comment": {"type": "string"}}}
    template, annotated = {}, {"_comment": "POSSIBLE VALUES: each value states the question, its answer format as sent in the "
                                           "form, and what to fill in. Same shape as dome2-entry-template.json."}
    for pillar in Q["pillars"]:
        letter = pillar["title"][0]
        qs = [q for s in pillar["subsections"] for q in s["questions"]]
        item = {"type": "object", "additionalProperties": False, "required": [q["id"] for q in qs],
                "properties": {q["id"]: {"title": q["question"], "description": f"Answer format: {q['answer_format']}",
                                         **answer_schema(q, by_id)} for q in qs}}
        gates = [{"if": {"properties": {src: includes(vals)}},
                  "else": {"properties": {qid: answer_schema(by_id[qid], by_id, empty=True)}}}
                 for qid, (src, vals, _) in GATES.items() if qid[0] == letter]
        if letter == "D":   # D1.8: BOOL. If yes: ordered list of levels
            gates.append({"if": {"properties": {"D1.8": {"properties": {"BOOL": {"const": "Yes"}}}}},
                          "else": {"properties": {"D1.8": {"properties": {"If yes: ordered list of levels": {"maxItems": 0}}}}}})
        if gates:
            item["allOf"] = gates
        key = PILLAR_KEY[letter]
        desc = f"{pillar['title']}. {pillar['description']}"
        if letter in REPEATED:
            schema["properties"][key] = {"description": desc + f" One item {REPEATED[letter]}.", "type": "array", "minItems": 1, "items": item}
        else:
            schema["properties"][key] = {"description": desc, **item}
        t = {q["id"]: answer_template(q, by_id) for q in qs}
        a = {q["id"]: annotated_value(q, by_id) for q in qs}
        template[key] = [t] if letter in REPEATED else t
        annotated[key] = [a] if letter in REPEATED else a

    Draft7Validator.check_schema(schema)
    for name, obj in [("schema", schema), ("template", template), ("annotated", annotated)]:
        (HERE / f"dome2-entry-{name}.json").write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    print("written: dome2-entry-schema.json, dome2-entry-template.json, dome2-entry-annotated.json")
    test(schema, template, by_id)


# ------------------------------------------------------------------ 4. tests (in memory; nothing written)
def test(schema, template, by_id):
    V = Draft7Validator(schema)
    ok = lambda e: not list(V.iter_errors(e))
    results = [("schema is valid Draft-07", True), ("empty template validates", ok(template))]

    def fill(q):
        parts = parts_of(q, by_id)
        def val(kind, o):
            if kind == "TABLE":
                return [{c: (1 if c in ("N", "embedding dimension") else "x") for c in table_cols(q)}]
            return {"BOOL": "Yes", "VOCAB": (o or [""])[0], "NUM": 1, "LIST": ["level"], "DERIVED": None}.get(kind, "x")
        return val(parts[0][1], parts[0][2]) if parts[0][0] is None else {k: val(kind, o) for k, kind, o in parts}

    full = deepcopy(template)
    for key, block in full.items():
        for item in (block if isinstance(block, list) else [block]):
            for qid in item:
                item[qid] = fill(by_id[qid])
    for qid, (src, vals, _) in GATES.items():
        item = full[PILLAR_KEY[src[0]]]
        (item[0] if isinstance(item, list) else item)[src] = vals[0]
    full["data"][0]["D2.4"] = ["Categorical", "Continuous"]
    results.append(("every question answered (gates satisfied) validates", ok(full)))
    results.append(("several datasets / components validate", ok({**full, "data": full["data"] * 2,
                                                                    "optimisation": full["optimisation"] * 3, "model": full["model"] * 3})))

    def bad(label, mutate):
        e = deepcopy(full); mutate(e); results.append((label, not ok(e)))

    other = {"D1.3": "Direct experiment", "D1.2": "Training", "D2.4": "None", "O1.3": "Established", "O5.2": "No",
             "E1.1": "k-fold CV", "E1.8": "Not assessed"}
    for qid, (src, vals, because) in GATES.items():
        def m(e, src=src):
            item = e[PILLAR_KEY[src[0]]]
            (item[0] if isinstance(item, list) else item)[src] = other[src]
        bad(f"rejects {qid} answered when '{because}' is not met", m)
    bad("rejects D1.8 levels when BOOL is No", lambda e: e["data"][0]["D1.8"].update({"BOOL": "No"}))
    bad("rejects a value outside the form's options", lambda e: e["data"][0].update({"D1.2": "Something else"}))
    bad("rejects BOOL other than Yes/No", lambda e: e["data"][0].update({"D3.3": "Maybe"}))
    bad("rejects a missing question", lambda e: e["model"][0].pop("M4.1"))
    bad("rejects a question that is not in the form", lambda e: e["model"][0].update({"M9.9": "x"}))
    bad("rejects text in a NUM answer", lambda e: e["optimisation"][0].update({"O5.1": "many"}))
    bad("rejects no datasets", lambda e: e.update({"data": []}))
    for label, passed in results:
        print(f"  [{'PASS' if passed else 'FAIL'}] {label}")
    assert all(p for _, p in results), "TESTS FAILED"
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    if "--from-md" in sys.argv:
        parse_md(sys.argv[sys.argv.index("--from-md") + 1])
    build()
