# DOME 2.0 development

Work in progress towards **DOME 2.0**, the next version of the DOME recommendations for reporting machine learning in the life sciences. This folder is separate from the released schemas in [`releases/`](../releases/). Nothing here changes v1.0.0 or v2.0.0, and nothing here is a release yet.

| Folder | What it holds |
|---|---|
| [`schema/`](schema/) | The new DOME 2.0 question set (JSON), the entry schema in two layouts, empty templates, possible-values files, worked examples, a separate registry-record schema, and the scripts that build and test them. Start with [`schema/README.md`](schema/README.md). |
| `survey_responses/` | **Not in this repository.** The reviewers' answers to the question review are personal data. They are kept locally by the DOME 2.0 coordinators and excluded from git. Only aggregate ratings per question (no response-level data) appear in this repository, in [`schema/review_ratings_aggregate.json`](schema/review_ratings_aggregate.json). |

## How the question set was revised

1. **Review.** 108 draft questions, sent as four forms (Data, Optimisation, Model, Evaluation), were rated 1–5 for importance and commented on by 18 reviewers from 6 ELIXIR Nodes and one non-ELIXIR institution.
2. **Analysis.** Each question was ranked by its mean rating. Contested questions and comment themes were identified, and a decision rule set each question's tier: core, recommended, optional, or dropped/folded.
3. **Revision.** The ratings and comments produced the new un-numbered question set. It has a routing Profile, conditional sub-questions, and repeatable datasets, split schemes, model components and evaluations.
4. **Schema.** The question set is compiled into JSON Schema (Draft-07) with the gating built in.

Every one of the 108 review questions is traced to its new field(s) in [`schema/CHANGELOG_from_review_set.md`](schema/CHANGELOG_from_review_set.md).
