# DOME 2.0 schema (draft `2.0.0-draft.1`)

The DOME 2.0 question set and the JSON Schemas generated from it. This is a draft for the working group, not a release.

## What is here

| File | Purpose |
|---|---|
| `dome2-questions.json` | **Start here: the questions, easy to read.** Data → Optimisation → Model → Evaluation, then the publication profile. Each question gives only the question, the answer type, its fixed options, when it is shown, and its tier. |
| `dome2-question-set.json` | **The full question set.** Every question has its text, help, answer type, allowed values, tier, gate (when it is shown), repeat level, the review question(s) it came from, aggregate rating, and the reason for any change. No numbering: questions are identified by semantic paths such as `datasets[].labels.label_status`. |
| `CHANGELOG_from_review_set.md` | Each of the 108 review questions mapped to its new field(s), with action (kept, reworded, split, merged, gated, replaced, folded…), tier and reason. Also lists the questions that are new. |
| `review_ratings_aggregate.json` | Aggregate importance ratings per review question (n, mean, median, SD, % rated 4–5 and 1–2). There is no response-level data. |
| `consolidated-artefacts/` | **Variant A.** Release locations, versions, access levels and licences are recorded once, in a top-level `artefacts[]` list linked to datasets, splits, components and evaluations. |
| `per-section-availability/` | **Variant B.** Each section's availability block holds its own `*_locations` table and `*_licences` list. There is no `artefacts[]`. |
| `registry-record/` | **Separate practical layer** taken from the DOME Registry v3 data model: identifiers, publication, submission, curation workflow, versioning, answer provenance, score and legacy import. It is deliberately not merged with the DOME questions. It points to an entry through `identifiers.dome_entry_ref`. |

Each variant folder contains:

| File | Purpose |
|---|---|
| `dome2-entry-schema.json` | **Complete** schema. Core questions must be answered when shown. Questions whose gate is false must be empty or `not_applicable`. |
| `dome2-entry-schema.draft.json` | **Draft** schema. It checks structure, types and allowed values only, for partial entries and machine-drafted (Copilot) output. |
| `dome2-entry-template.json` | **Empty "pure" entry.** Every key is present with an empty value, and each repeatable list has one empty item. Copy it to start an entry. |
| `dome2-entry-annotated.json` | **Possible values.** It has the same shape as the template, but every value states the answer type, tier, question, allowed values and when the question is shown. |
| `dome2-entry-example.json` | A **fictional** worked example: a two-component pipeline (frozen protein language model → MLP classifier) with two datasets, one split scheme and two evaluations. |

## Structure of an entry

```
profile          once per publication — routes the questionnaire (paradigms, tasks, modalities, foundation-model use, multi-component?)
datasets[]       one per dataset           (D1, D2, …)  identity, provenance, content, labels, human data, availability
splits[]         one per split scheme      (S1, …)      design, partition sizes, split level, leakage checks, split availability
components[]     one per model component   (C1, C2, …)  inputs_from links components into a pipeline; optimisation + model
evaluations[]    one per evaluation        (EV1, …)     refers to components, split and datasets; method, metrics, comparison, confidence
artefacts[]      variant A only            (A1, …)      every released item: type, refers_to, access, locations, version, licences
derived          computed by the Registry  (fit-risk and leakage flags, reproducibility tier, completeness) — never asked
```

Items refer to each other by ID. For example, `components[1].inputs_from = ["C1", "D1"]`, and `evaluations[0].datasets = ["D2"]`.

## Conventions

- **Answer types:**

  | Type | Meaning |
  |---|---|
  | `VOCAB-1` / `VOCAB-N` | One value / several values from a fixed list |
  | `BOOL4` | yes / no / not_reported / not_applicable |
  | `INT`, `NUM` | Numbers |
  | `TEXT-S` / `TEXT-L` | Short / long text |
  | `URL-PID` | Persistent ID or URL |
  | `SPDX-N` | SPDX licence IDs, plus `inherited_from_source`, `not_stated`, `proprietary`, `other` |
  | `DATE` | Date |
  | `TABLE` | List of rows |
  | `ID` / `REF` / `REF-N` | An item's own ID / references to other items |
  | `DERIVED` | Computed by the Registry |

- **No / Not reported / Not applicable are different answers.** Fixed lists include `not_reported`, and `not_applicable` is offered where a question can legitimately not apply.
- **"Other"** adds a `<field>_other` text field. It is required when "other" is chosen.
- **Tiers** come from the review's mean rating:

  | Tier | Rule |
  |---|---|
  | core | ≥ 4.25, or needed for routing |
  | recommended | 3.75–4.24 |
  | optional | 3.00–3.74 |
  | dropped / folded | < 3.00 |

  Comments could override the rule; each exception is explained in the CHANGELOG.
- **Gates.** A gated question is shown only when its condition is true. Conditions use paths that start from:

  | Prefix | Starts from |
  |---|---|
  | `$.` | The entry root, e.g. a Profile answer |
  | `@.` | The current dataset, split, component or evaluation |
  | `^.` | The current table row |

  The operators are `eq`, `in`, `contains_any`, `not_contains_any` and `min_items`, combined with `all` / `any`. The schemas compile gates into Draft-07 `if/then/else`. Profile conditions are expanded at the root and pushed into every repeated item.
- **Placeholder rows.** Empty placeholder rows from the template are accepted, but a core table needs at least one filled row.

## Rebuild and test

The JSON files are generated; do not edit them by hand. Edit `author_question_set.py` (or `build_registry_record.py`) and rebuild:

```bash
cd DOME_2.0_Development/schema
python3 author_question_set.py      # -> dome2-question-set.json, CHANGELOG_from_review_set.md
python3 make_readable.py            # -> dome2-questions.json (readable version)
python3 build_schema.py             # -> both variants: schema, draft schema, template, annotated
python3 make_examples.py            # -> worked example per variant
python3 build_registry_record.py    # -> registry-record/*
python3 validate_examples.py        # test suite (both variants)
python3 validate_examples.py my-entry.json --variant A           # validate your own entry (complete mode)
python3 validate_examples.py my-entry.json --variant A --draft   # … or only its structure
```

The test suite runs these checks:
- All schemas are valid Draft-07.
- The empty template passes the draft schema and fails the complete schema.
- The worked example passes the complete schema and the cross-reference check.
- Each of the following is rejected:
  - a gate switched on with a core sub-answer missing (both item-level and Profile-driven gates)
  - a gated answer given while its gate is off
  - a row-level gate violation
  - "Other" chosen without specifying it
  - a value outside the allowed list
  - a malformed ID
  - a dangling reference
  - a duplicate ID
  - an unknown field
  - an entry with no evaluations

The tools need Python 3.10+ and `jsonschema`.

## Open decisions for the working group

1. **Release layout:** choose variant A (consolidated `artefacts[]`) or variant B (per section).
2. **Ontology binding** for the fixed lists: EDAM (topic, data, format), STATO (tests), SPDX, and FAIR4ML / ML Schema or the DOME Observatory vocabulary (algorithm classes).
3. **Scoring:** the DOME 2.0 completeness score and reproducibility tier (`derived`) are named but not yet defined.
4. **Merging the registry-record layer with the entry**, and migrating DOME Registry v3 / schema v2.0.0 entries.
5. **A second review round** on the gated, paradigm-specific questions (reinforcement, federated, foundation models), with reviewers from more ELIXIR Nodes.
