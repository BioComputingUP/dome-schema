# DOME 2.0 schema — the 108 review-form questions

Everything here uses the 108 questions **exactly as sent in the four DOME 2.0 review Google Forms**. The question text, answer format, options and purpose are all word for word. Nothing is reworded, added or removed.

| File | What it is |
|---|---|
| [`dome2-questions.json`](dome2-questions.json) | **The questions.** D → O → M → E, by subsection. Each question has its form ID, question, answer format, options (where the form lists them) and purpose. |
| [`dome2-entry-schema.json`](dome2-entry-schema.json) | JSON Schema (Draft-07) for an entry answering the 108 questions. |
| [`dome2-entry-template.json`](dome2-entry-template.json) | **Empty ("pure") entry.** Every question is present with an empty value. |
| [`dome2-entry-annotated.json`](dome2-entry-annotated.json) | **Possible values.** It has the same shape as the template, but every value states the question, its answer format and what may be filled in. |
| [`review_ratings_aggregate.json`](review_ratings_aggregate.json) | Aggregate importance ratings per question (n, mean, median, SD, % rated 4–5 and 1–2). |
| [`build_from_form.py`](build_from_form.py) | Builds the files above and runs the tests. |
| [`registry-record/`](registry-record/) + `build_registry_record.py` | Separate practical layer taken from the DOME Registry v3 data model: publication, submission, curation and versioning fields. It is not merged with the questions. |

## How the answer formats become JSON

| Form code | JSON value |
|---|---|
| `BOOL` | `"Yes"` or `"No"` |
| `VOCAB` with options | one option, or a list of options. The form did not say single or multiple, so both are accepted. |
| `VOCAB` without options (D1.6, O4.4, O8.2) | text |
| `NUM` | number |
| `TEXT`, `TEXT-L`, `URL/ID`, `SPDX` | text |
| `TABLE` | list of rows. The columns come from the form: D2.5 *class → N*, D3.2 *partition → N*, O2.2 the items its question lists. |
| `DERIVED` (O6.1) | not asked; left `null` |

- **Combined formats** (e.g. `TEXT + URL/ID`) become an object with one key per part, named as in the form: `{"TEXT": "", "URL/ID": ""}`.
- **Named option lists** (Units, Type, Methods, Hardware, Uncertainty / Method) become keys with those names.
- **The two `NUM, NUM` answers** take their names from the question's own words: D2.3 *labelled / unlabelled* and O4.1 *total / trainable*.
- **E1.2** uses the D3.4 levels, as the form says.

## Structure

The structure follows what the form states for each pillar:
- `data`: a list, one item **per dataset**.
- `optimisation` and `model`: lists, one item **per model component**.
- `evaluation`: answered once.

Keys inside each item are the form's question IDs (`D1.1` …).

## Conditional questions

A conditional question must be left empty unless the earlier answer it depends on applies. This is enforced only where the question's own wording says so and points at an option of an earlier form question:

| Question | Form wording | Answer only if |
|---|---|---|
| D1.4 | "If the data comes from a database" | D1.3 includes *Public database* |
| D1.8 levels | "If yes: ordered list of levels" | D1.8 is *Yes* |
| D1.11 | "For pretraining data" | D1.2 includes *Pretraining* |
| D2.5 | "If the target is categorical" | D2.4 includes *Categorical* |
| D2.6 | "If the target is continuous" | D2.4 includes *Continuous* |
| O1.4 | "If new or modified" | O1.3 is *Modified existing* or *New* |
| O5.3 | "If yes" | O5.2 is *Yes* |
| E1.7 | "If simulation was used" | E1.1 includes *Simulation* |
| E1.9 | "If assessed" | E1.8 is *Assessed and quantified* or *Assessed qualitatively* |

Some questions are conditional in wording but have no earlier form question to depend on, so they are not enforced:
- D1.9 (multi-site / multimodal)
- D1.10 (RL)
- O2.3 (closed API)
- O3.4 (multimodal)
- O8.2 (federated)
- E1.5 (no ground truth)

No question is marked required, because the form did not mark any as required. Empty values (`""`, `null`, `[]`) mean "not answered".

## Rebuild and test

```bash
python3 build_from_form.py                     # rebuild schema, template, annotated; run tests
python3 build_from_form.py --from-md PATH/DOME2_question_set_review_version.md   # re-extract dome2-questions.json from the form text
python3 build_registry_record.py
```

The tests check that:
- the schema is valid and the empty template passes;
- a fully answered entry passes, and so does one with several datasets and components;
- an entry is rejected for:
  - each conditional answer given when its condition is not met
  - an option not in the form
  - a BOOL other than Yes/No
  - a missing question
  - a question not in the form
  - text in a number
  - no datasets

The tools need Python 3 and `jsonschema`.
