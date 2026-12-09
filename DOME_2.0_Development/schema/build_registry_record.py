#!/usr/bin/env python3
"""Build the DOME 2.0 registry-record schema: the practical fields a DOME Registry keeps around an entry.

Source: DOME Registry v3 data model (registry-ws/src/models/entry.model.ts, journal.model.ts, support.model.ts,
scoring/score.ts). Field meanings and enum values are kept verbatim from v3; names are snake_case. This layer is
deliberately SEPARATE from the DOME 2.0 questions: it links to an entry only through `identifiers.dome_entry_ref`.

Left out on purpose (system internals or personal data, not part of a record): sessions, API tokens, mail jobs,
spend, account authentication / e-mail, the audit hash chain, reviewer notes and claim requests.

Writes registry-record/dome2-registry-record-{schema,template,annotated,example}.json
Usage: python3 build_registry_record.py
"""
import json
from pathlib import Path

from jsonschema import Draft7Validator

HERE = Path(__file__).resolve().parent
OUT = HERE / "registry-record"
BASE_ID = "https://github.com/BioComputingUP/dome-schema/blob/main/DOME_2.0_Development/schema/registry-record"
V3 = "dome-registry-v3"

DT = {"type": ["string", "null"], "format": "date-time"}
OBJID = {"type": ["string", "null"], "pattern": "^[0-9a-f]{24}$"}
ORCID = {"type": ["string", "null"], "pattern": r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$"}


def F(t, desc, v3, *, enum=None, req=False, items=None, props=None, pattern=None, extra=None):
    return dict(t=t, desc=desc, v3=v3, enum=enum, req=req, items=items, props=props, pattern=pattern, extra=extra)


PERSON = {"id": F("objectid", "Registry account ID", "Person.id", req=True),
          "name": F("string", "Display name (only if the person chose to show it)", "Person.name / Account.displayName+showName"),
          "orcid": F("orcid", "ORCID iD (bare form)", "Person.orcid / Account.orcid")}
MARK = {"by": F("objectid", "Account that made the change", "PublicMark.by", req=True),
        "at": F("datetime", "When", "PublicMark.at", req=True),
        "reason": F("string", "Reason shown publicly", "PublicMark.reason", req=True),
        "role": F("string", "Role of the actor (missing on old rows)", "PublicMark.role")}

SPEC = {
    "identifiers": F("object", "Stable identifiers of the registry record", "Entry", req=True, props={
        "shortid": F("string", "Public ID used in URLs and citations; never changes", "Entry.shortid", req=True),
        "uuid": F("uuid", "UUID; never changes", "Entry.uuid", req=True),
        "schema_version": F("string", "DOME question-set version the linked entry follows (e.g. 2.0.0-draft.1)",
                            "Revision.schemaVersion", req=True),
        "dome_entry_ref": F("string", "PLACEHOLDER pointer to the DOME 2.0 entry (question answers) this record describes. "
                                      "Not yet merged: the entry is a separate document.", "Revision.content (replaced)", req=True),
    }),
    "publication": F("object", "The publication the entry describes", "Revision.publication", req=True, props={
        "title": F("string", "Paper title", "Publication.title", req=True),
        "authors": F("string", "Author list as one string", "Publication.authors", req=True),
        "author_orcids": F("array", "Author ORCID iDs (bare form) from Europe PMC or Crossref; never typed by hand",
                           "Publication.authorOrcids", items="orcid"),
        "journal": F("string", "Journal or preprint server name as text", "Publication.journal", req=True),
        "year": F("string", "Publication year", "Publication.year", req=True, pattern=r"^(\d{4})?$"),
        "doi": F("string", "DOI (may be empty)", "Publication.doi"),
        "pmid": F("string", "PubMed ID (may be empty)", "Publication.pmid"),
        "pmcid": F("string", "PubMed Central ID (may be empty)", "Publication.pmcid"),
        "tags": F("array", "Free tags", "Publication.tags", items="string"),
        "journal_link": F("object", "Link to the Registry's journal list", "Entry.journalId / journalSource / Journal.kind", props={
            "journal_id": F("string", "NLM ID, 'server:<name>' or 'local:<slug>'", "Entry.journalId"),
            "kind": F("enum", "Kind of venue", "Journal.kind", enum=["journal", "preprint", "other"]),
            "source": F("enum", "How the journal link was set", "Entry.journalSource", enum=["identifier", "admin", "import", "none"]),
        }),
        "normalised_ids": F("object", "Cleaned identifiers used to spot duplicates", "Entry.normalised", props={
            "doi": F("string", "", "Entry.normalised.doi"), "pmid": F("string", "", "Entry.normalised.pmid"),
            "pmcid": F("string", "", "Entry.normalised.pmcid")}),
    }),
    "submission": F("object", "Who owns and submitted the record", "Entry / Revision", props={
        "owner": F("person", "Account that owns the entry", "Entry.ownerId"),
        "created_by": F("person", "Who created this version", "Revision.createdBy"),
        "submitter_is_author": F("boolean", "Sender ticked 'I am an author of this paper'", "Revision.submitterIsAuthor"),
    }),
    "curation": F("object", "Review workflow and public notices", "Revision.state / Entry flags", req=True, props={
        "state": F("enum", "State of this version ('changes_requested' only on old rows, read as draft)", "Revision.state",
                   req=True, enum=["draft", "submitted", "changes_requested", "published", "rejected", "superseded"]),
        "public_status": F("enum", "Status shown publicly (derived from state, withdrawn, hidden, purged)", "API status (derived)",
                           enum=["draft", "submitted", "published", "rejected", "removed"]),
        "submitted_at": F("datetime", "When sent for review", "Revision.submittedAt"),
        "decided_by": F("objectid", "Reviewer who decided", "Revision.decidedBy"),
        "decided_at": F("datetime", "When decided", "Revision.decidedAt"),
        "published_at": F("datetime", "When released", "Revision.publishedAt"),
        "first_sent_at": F("datetime", "First time the entry was sent for review", "Entry.sentAt"),
        "assigned_to": F("objectid", "Assigned curator", "Entry.assignedTo"),
        "locked": F("boolean", "Locked against changes", "Entry.locked"),
        "hidden": F("mark", "One published version hidden", "Revision.hidden"),
        "withdrawn": F("mark", "Entry removed: answers hidden, publication details kept", "Entry.withdrawn"),
        "withdrawal_requested": F("mark", "Owner asked for the entry to be flagged or removed", "Entry.withdrawalRequested"),
        "flag": F("object", "Public notice on a released entry", "Entry.flag", props={
            **MARK, "kind": F("enum", "Kind of notice", "Entry.flag.kind", req=True, enum=["retracted", "concern", "other"])}),
        "possible_duplicate_of": F("array", "Other entries for the same paper at send time (shown to reviewers only)",
                                   "Revision.possibleDuplicateOf", items="objectid"),
        "purged_at": F("datetime", "Legal erasure date", "Entry.purgedAt"),
    }),
    "versioning": F("object", "Versions of the record", "Entry / Revision", req=True, props={
        "version_number": F("integer", "1, 2, 3 ... set on release", "Revision.versionNumber"),
        "published_versions": F("integer", "Number of released versions", "Entry.publishedVersions"),
        "change_note": F("string", "What changed in this version", "Revision.changeNote"),
        "based_on": F("objectid", "Version this one was copied from", "Revision.basedOn"),
        "rev": F("integer", "Counter used to refuse stale saves", "Entry.rev / Revision.rev"),
        "created_at": F("datetime", "Created", "createdAt", req=True),
        "updated_at": F("datetime", "Last updated", "updatedAt", req=True),
    }),
    "provenance": F("object", "Where the answers came from", "Revision.provenance / Entry.isAiGenerated", props={
        "is_ai_generated": F("nullable_boolean", "Entry was made by AI", "Entry.isAiGenerated"),
        "authorship": F("enum", "Derived from per-answer provenance", "API authorship (derived)", enum=["ai", "human"]),
        "answers": F("map", "Per-answer provenance, keyed by DOME 2.0 field path (e.g. 'datasets[D1].identity.name')",
                     "Revision.provenance", props={
            "source": F("enum", "Where the answer came from", "AnswerProvenance.source", req=True,
                        enum=["manual", "copilot", "agent_skill", "curator", "v1_import", "wizard"]),
            "accepted_by": F("objectid", "Who accepted an AI answer", "AnswerProvenance.acceptedBy"),
            "accepted_at": F("datetime", "When accepted", "AnswerProvenance.acceptedAt"),
            "run_id": F("objectid", "Copilot run that produced it", "AnswerProvenance.runId"),
            "model": F("string", "Model used", "AnswerProvenance.model"),
            "host": F("string", "Host, when a person used their own model", "AnswerProvenance.host"),
            "prompt_version": F("string", "Prompt version", "AnswerProvenance.promptVersion"),
            "quote": F("string", "Supporting quote from the paper", "AnswerProvenance.quote"),
            "page": F("integer", "Page of the quote", "AnswerProvenance.page"),
            "quote_verified": F("boolean", "Quote found in the document", "AnswerProvenance.quoteVerified"),
            "edited": F("boolean", "Edited by a person after drafting", "AnswerProvenance.edited")}),
        "copilot_run": F("object", "Summary of the Copilot run that drafted the entry, if any", "CopilotRun", props={
            "provider": F("string", "Model provider", "CopilotRun.provider"),
            "model": F("string", "Model", "CopilotRun.model"),
            "prompt_version": F("string", "Prompt version", "CopilotRun.promptVersion"),
            "consent_version": F("string", "Consent text version accepted", "CopilotRun.consentVersion"),
            "task": F("enum", "What was drafted", "CopilotRun.task", enum=["answers", "details"])}),
    }),
    "score": F("object", "Completeness score. v3 counts the 21 DOME 1 fields; the DOME 2.0 rule is not yet defined "
                         "(see 'derived.completeness' in the question set).", "Revision.score (DomeScore)", props={
        "version": F("integer", "Scoring-rule version", "DomeScore.version"),
        "total": F("integer", "Points scored", "DomeScore.total"),
        "max": F("integer", "Maximum points", "DomeScore.max"),
        "sections": F("map", "Per-section counts", "DomeScore.sections", props={
            "done": F("integer", "Answered", "sections.done", req=True), "skip": F("integer", "Skipped", "sections.skip", req=True)}),
        "unreported": F("array", "Field paths the score did not count", "API unreported", items="string"),
    }),
    "legacy": F("object", "The DOME Registry v1 record this one came from, if imported", "Entry.legacy", props={
        "v1_id": F("string", "v1 record ID", "legacy.v1Id"), "source_hash": F("string", "Hash of the imported v1 record", "legacy.sourceHash"),
        "owner_orcid": F("orcid", "v1 owner's ORCID (used for claiming)", "legacy.ownerOrcid"),
        "journal_text": F("string", "v1 journal text", "legacy.journalText"),
        "score": F("integer", "v1 score", "legacy.score"), "list_score": F("integer", "v1 list score", "legacy.listScore"),
        "created": F("datetime", "v1 created", "legacy.created"), "updated": F("datetime", "v1 updated", "legacy.updated")}),
}


def to_schema(f):
    t = f["t"]
    if t == "object":
        s = {"type": ["object", "null"], "additionalProperties": False,
             "properties": {k: to_schema(v) for k, v in f["props"].items()}}
        req = [k for k, v in f["props"].items() if v["req"]]
        if req:
            s["required"] = req
    elif t == "map":
        inner = to_schema(dict(f, t="object"))
        inner["type"] = "object"
        s = {"type": ["object", "null"], "additionalProperties": inner}
    elif t == "person":
        s = to_schema(F("object", "", "", props=PERSON))
    elif t == "mark":
        s = to_schema(F("object", "", "", props=MARK))
    elif t == "enum":
        s = {"enum": f["enum"] + [None]}
    elif t == "array":
        item = {"string": {"type": "string"}, "orcid": dict(ORCID, type="string"), "objectid": dict(OBJID, type="string")}[f["items"]]
        s = {"type": ["array", "null"], "items": item}
    elif t == "string":
        s = {"type": ["string", "null"]}
        if f["pattern"]:
            s["pattern"] = f["pattern"]
    elif t == "uuid":
        s = {"type": ["string", "null"], "format": "uuid"}
    elif t == "datetime":
        s = dict(DT)
    elif t == "objectid":
        s = dict(OBJID)
    elif t == "orcid":
        s = dict(ORCID)
    elif t == "integer":
        s = {"type": ["integer", "null"], "minimum": 0}
    elif t == "boolean":
        s = {"type": ["boolean", "null"]}
    elif t == "nullable_boolean":
        s = {"type": ["boolean", "null"]}
    else:
        raise ValueError(t)
    if f["desc"]:
        s["description"] = f["desc"]
    s["x-registry-v3-source"] = f["v3"]
    if f["req"] and t not in ("object",):
        s["x-required-non-empty"] = True
    return s


def template(f):
    t = f["t"]
    if t == "object":
        return {k: template(v) for k, v in f["props"].items()}
    if t in ("person", "mark"):
        return {k: template(v) for k, v in (PERSON if t == "person" else MARK).items()}
    if t == "map":
        return {}
    if t == "array":
        return []
    if t == "string":
        return ""
    return None


def annotate(f):
    t = f["t"]
    if t == "object":
        return {"_about": f"{f['desc']} [v3: {f['v3']}]", **{k: annotate(v) for k, v in f["props"].items()}}
    if t == "map":
        return {"<key>": {k: annotate(v) for k, v in f["props"].items()}, "_about": f"{f['desc']} [v3: {f['v3']}]"}
    if t in ("person", "mark"):
        return {"_about": f"{f['desc']} [v3: {f['v3']}]",
                **{k: annotate(v) for k, v in (PERSON if t == "person" else MARK).items()}}
    kind = {"enum": "One of: " + " | ".join(f["enum"]) if f["enum"] else "", "datetime": "ISO 8601 date-time",
            "objectid": "24-hex registry object ID", "orcid": "ORCID iD 0000-0000-0000-0000", "uuid": "UUID",
            "integer": "Whole number", "boolean": "true | false", "nullable_boolean": "true | false | null",
            "string": "Text", "array": f"List of {f['items']}"}[t]
    req = "[required] " if f["req"] else ""
    return f"{req}{f['desc']} — {kind} [v3: {f['v3']}]"


def main():
    OUT.mkdir(exist_ok=True)
    root = F("object", "", "", props=SPEC)
    schema = {"$schema": "http://json-schema.org/draft-07/schema#", "$id": f"{BASE_ID}/dome2-registry-record-schema.json",
              "title": "DOME 2.0 registry record (practical layer, separate from the DOME questions)",
              "description": ("Practical fields a DOME Registry keeps about an entry: identifiers, publication, submission, curation "
                              "workflow, versioning, provenance, score and legacy import. Field meanings and enum values follow the "
                              "DOME Registry v3 data model verbatim (snake_case). Not yet merged with the DOME 2.0 entry: the "
                              "link is identifiers.dome_entry_ref."),
              **{k: v for k, v in to_schema(root).items() if k not in ("description", "x-registry-v3-source")}}
    schema["type"] = "object"
    schema["properties"] = {"_comment": {"type": "string"}, **schema["properties"]}
    Draft7Validator.check_schema(schema)
    tmpl = template(root)
    ann = {"_comment": "DOME 2.0 registry record — POSSIBLE VALUES. Each value: description — allowed values [v3 source field].",
           **{k: annotate(v) for k, v in SPEC.items()}}
    example = {
        "_comment": "FICTIONAL example (placeholder identifiers).",
        "identifiers": {"shortid": "abc123xyz0", "uuid": "3f2b8c1e-5a7d-4e8f-9b0c-1d2e3f4a5b6c", "schema_version": "2.0.0-draft.1",
                        "dome_entry_ref": "consolidated-artefacts/dome2-entry-example.json"},
        "publication": {"title": "Predicting enzyme thermostability from protein language model embeddings (fictional)",
                        "authors": "Example A, Example B", "author_orcids": ["0000-0002-1825-0097"], "journal": "Example Journal",
                        "year": "2026", "doi": "10.0000/example.2026.001", "pmid": "", "pmcid": "", "tags": ["protein", "enzyme"],
                        "journal_link": {"journal_id": "local:example-journal", "kind": "journal", "source": "identifier"},
                        "normalised_ids": {"doi": "10.0000/example.2026.001", "pmid": "", "pmcid": ""}},
        "submission": {"owner": {"id": "65a1b2c3d4e5f60718293a4b", "name": "", "orcid": "0000-0002-1825-0097"},
                       "created_by": {"id": "65a1b2c3d4e5f60718293a4b", "name": "", "orcid": None}, "submitter_is_author": True},
        "curation": {"state": "published", "public_status": "published", "submitted_at": "2026-11-02T10:00:00Z",
                     "decided_by": "65a1b2c3d4e5f60718293a4c", "decided_at": "2026-11-05T09:30:00Z",
                     "published_at": "2026-11-05T09:30:00Z", "first_sent_at": "2026-11-02T10:00:00Z", "assigned_to": None,
                     "locked": False, "hidden": None, "withdrawn": None, "withdrawal_requested": None, "flag": None,
                     "possible_duplicate_of": [], "purged_at": None},
        "versioning": {"version_number": 1, "published_versions": 1, "change_note": "First release", "based_on": None, "rev": 3,
                       "created_at": "2026-11-01T08:00:00Z", "updated_at": "2026-11-05T09:30:00Z"},
        "provenance": {"is_ai_generated": False, "authorship": "human",
                       "answers": {"datasets[D1].identity.name": {"source": "copilot", "accepted_by": "65a1b2c3d4e5f60718293a4b",
                                                                  "accepted_at": "2026-11-01T09:00:00Z", "run_id": None,
                                                                  "model": "example-model", "host": None, "prompt_version": "p1",
                                                                  "quote": "We used the ExampleThermo dataset", "page": 3,
                                                                  "quote_verified": True, "edited": False}},
                       "copilot_run": None},
        "score": {"version": None, "total": None, "max": None, "sections": {}, "unreported": []},
        "legacy": None,
    }
    errs = list(Draft7Validator(schema).iter_errors(example)) + list(Draft7Validator(schema).iter_errors(tmpl))
    assert not errs, [e.message for e in errs]
    for name, obj in [("schema", schema), ("template", tmpl), ("annotated", ann), ("example", example)]:
        json.dump(obj, open(OUT / f"dome2-registry-record-{name}.json", "w"), indent=1, ensure_ascii=False)
    print("registry-record: schema valid; template and example validate; files written")


if __name__ == "__main__":
    main()
