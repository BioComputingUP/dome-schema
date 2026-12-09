# DOME 2.0 development

This folder has the DOME 2.0 questions that went out for review in the Google Forms, along with a JSON schema for them.

- [dome2-questions.json](schema/dome2-questions.json) lists all 108 questions with their answer formats and options.
- [dome2-entry-schema.json](schema/dome2-entry-schema.json) is the schema.
- [dome2-entry-template.json](schema/dome2-entry-template.json) is a blank entry to fill in.

## Answer format codes

| Code | Meaning |
|---|---|
| VOCAB | Fixed list: pick from set options (ontology-backed where possible) |
| BOOL | Yes / No |
| NUM | Number |
| URL/ID | Link or persistent identifier (DOI, accession, bio.tools ID…) |
| PID | Persistent identifier (DOI, accession…) |
| SPDX | Licence chosen from the standard SPDX licence list |
| TABLE | Small structured table (e.g. class → count) |
| TEXT-L | Longer free text |
| TEXT | Short free text |
| DERIVED | Not asked: calculated automatically from other answers |
