"""Write dome2-questions.json: the DOME 2.0 questions in plain reading order.

Data -> Optimisation -> Model -> Evaluation -> Publication profile.
Each question shows only: the question, the answer type, the fixed options
(if any) and when it is shown. Availability uses the per-section layout.
Run after author_question_set.py.
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
QS = json.loads((HERE / "dome2-question-set.json").read_text())
SECTIONS = {s["key"]: s for s in QS["sections"]}

BOOL4 = ["Yes", "No", "Not reported", "Not applicable"]
REF_NAMES = {"dataset": "datasets (D1, D2, ...)", "split": "split schemes (S1, ...)",
             "component": "model components (C1, C2, ...)", "evaluation": "evaluations (EV1, ...)"}
ANSWER = {
    "VOCAB-1": "Pick one",
    "VOCAB-N": "Pick one or more",
    "BOOL4": "Pick one",
    "INT": "Whole number",
    "NUM": "Number",
    "TEXT-S": "Short text",
    "TEXT-L": "Free text",
    "URL-PID": "Identifier or link (DOI, accession, URL)",
    "SPDX-N": "Licence(s): SPDX IDs, or Inherited from source / Not stated / Proprietary / Other",
    "DATE": "Date (YYYY, YYYY-MM or YYYY-MM-DD)",
    "ID": "ID",
}
NICE = {"not_reported": "Not reported", "not_applicable": "Not applicable"}


def question(n):
    t = n["answer_type"]
    out = {"question": n["question"]}
    if t == "TABLE":
        out["answer"] = "Table: add one row per item"
        out["columns"] = [question(c) for c in n["columns"]]
    elif t in ("REF", "REF-N"):
        what = " or ".join(REF_NAMES[r] for r in n["ref_types"])
        out["answer"] = ("Pick one of this entry's " if t == "REF" else "Pick one or more of this entry's ") + what
    else:
        out["answer"] = ANSWER[t]
        if n.get("also_allowed"):
            out["answer"] += " (or " + " / ".join(NICE[a] for a in n["also_allowed"]) + ")"
    if t == "BOOL4":
        out["options"] = BOOL4
    elif n.get("options"):
        out["options"] = [o["label"] for o in n["options"]]
        if n.get("allow_other") and not any(o["value"] == "other" for o in n["options"]):
            out["options"].append("Other (specify)")
        elif n.get("allow_other"):
            out["options"] = [("Other (specify)" if o["value"] == "other" else o["label"]) for o in n["options"]]
    if n.get("gate"):
        out["only_if"] = n["gate"]["text"]
    out["tier"] = n["tier"]
    return out


def collect(node, heading, into, first_heading):
    """Flatten a group tree into {subsection title: [questions]} in order."""
    for c in node.get("children", []):
        if "B" not in c.get("variants", ["B"]):
            continue  # skip variant-A-only items
        if c["kind"] == "question":
            if c["answer_type"] == "DERIVED":
                continue
            into.setdefault(heading or first_heading, []).append(question(c))
        else:
            sub = c["title"] if not heading or heading == first_heading else f"{heading}: {c['title']}"
            collect(c, sub, into, first_heading)


def section(keys_and_starts):
    out = {}
    for node, first in keys_and_starts:
        collect(node, None, out, first)
    return out


def group_of(key, sub):
    return next(c for c in SECTIONS[key]["children"] if c.get("key") == sub)


comp = SECTIONS["components"]
comp_top = {"children": [c for c in comp["children"] if c["kind"] == "question"]}

readable = {
    "title": "DOME 2.0 question set",
    "version": QS["version"],
    "how_to_read": [
        "Data, Optimisation, Model and Evaluation are answered once per dataset, per model component and per evaluation, so papers with several datasets or models are covered.",
        "'only_if' means the question is shown only when that condition is met; otherwise skip it.",
        "tier: core = must answer, recommended = should answer, optional = answer if known.",
        "The full machine-readable version with gating logic, provenance and ratings is dome2-question-set.json.",
    ],
    "Data (once per dataset)": section([(SECTIONS["datasets"], "Dataset")]),
    "Data: partitioning and leakage (once per split scheme)": section([(SECTIONS["splits"], "Split scheme")]),
    "Optimisation (once per model component)": section([(comp_top, "Model component"),
                                                        (group_of("components", "optimisation"), "Optimisation")]),
    "Model (once per model component)": section([(group_of("components", "model"), "Model")]),
    "Evaluation (once per evaluation)": section([(SECTIONS["evaluations"], "Evaluation")]),
    "Publication profile (asked first; decides which questions are shown)": section([(SECTIONS["profile"], "Profile")]),
}

(HERE / "dome2-questions.json").write_text(json.dumps(readable, indent=2, ensure_ascii=False) + "\n")
n = sum(len(v) for k, s in readable.items() if isinstance(s, dict) for v in s.values())
print(f"dome2-questions.json: {n} questions")
