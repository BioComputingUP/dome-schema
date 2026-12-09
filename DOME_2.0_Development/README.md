# DOME 2.0 development

Work towards **DOME 2.0**. This folder is separate from the released schemas in [`releases/`](../releases/) and changes nothing in them.

| Folder | What it holds |
|---|---|
| [`schema/`](schema/) | The 108 DOME 2.0 questions **exactly as sent in the four review Google Forms** (Data, Optimisation, Model, Evaluation), a JSON Schema for answering them, an empty template, a possible-values file, and a separate registry-record schema. Start with [`schema/README.md`](schema/README.md). |
| `survey_responses/` | **Not in this repository.** The reviewers' answers are personal data and are kept locally by the DOME 2.0 coordinators. Only per-question aggregate ratings (no response-level data) are here: [`schema/review_ratings_aggregate.json`](schema/review_ratings_aggregate.json). |

The 108 questions were rated 1–5 for importance by 18 reviewers from 6 ELIXIR Nodes and one non-ELIXIR institution, between 6 November and 8 December 2026.
