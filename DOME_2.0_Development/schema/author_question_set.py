#!/usr/bin/env python3
"""Author the DOME 2.0 question set.

This file is the human-editable definition of the new question set. Running it
writes the canonical, fully expanded `dome2-question-set.json` and
`CHANGELOG_from_review_set.md`. Every schema, template and annotated file is then
generated from that JSON by `build_schema.py` (never edit those by hand).

Design rules applied (from the Nov-Dec 2026 review, 18 reviewers, 108 questions):
  * Tier from mean importance (1-5): >= 4.25 core, 3.75-4.24 recommended,
    3.00-3.74 optional, < 3.00 dropped or folded. Reviewer comments override the
    rule where they asked for a merge, split, rewording or gate; every exception
    carries a reason.
  * No numbering: every question has a stable semantic key and path. The old
    review IDs are kept only in `legacy_review_ids` for traceability.
  * A Profile section routes the questionnaire (gating). Sub-questions appear only
    when their gate is true ("if yes, then ...").
  * One publication can hold several datasets, split schemes, model components
    and evaluations; they cross-reference each other by ID.
  * "No", "Not reported" and "Not applicable" are separate answers.
  * Release locations and licences come in two layouts (variant A: one
    consolidated artefacts[] block; variant B: inside each section).

Usage:  python3 author_question_set.py
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATINGS = {q["review_id"]: q for q in json.load(open(HERE / "review_ratings_aggregate.json"))["questions"]}
VERSION = "2.0.0-draft.1"

# ---------------------------------------------------------------------------- helpers


def slug(label: str) -> str:
    s = label.lower()
    s = re.sub(r"\(.*?\)", "", s)
    s = s.replace("&", " and ").replace("+", " plus ").replace("/", " ")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s[:48].rstrip("_")


def opts(*items):
    """Options from labels, or (value, label) tuples to fix the value."""
    out = []
    for it in items:
        if isinstance(it, tuple):
            out.append({"value": it[0], "label": it[1]})
        else:
            out.append({"value": slug(it), "label": it})
    return out


def Q(key, question, atype, tier, *, legacy=(), change="kept", reason="", options=None, help=None,
      gate=None, na=False, nr=True, other=False, unit=None, onto=None, variants=None, cols=None,
      derived_from=None, ref=None, required_cols=None):
    return {k: v for k, v in dict(
        kind="question", key=key, question=question, answer_type=atype, tier=tier, help=help,
        options=options, allow_other=other or None, add_not_reported=(nr if atype in ("VOCAB-1", "VOCAB-N") else None),
        add_not_applicable=(na or None), unit=unit, ontology_hint=onto, gate=gate, variants=variants,
        columns=cols, required_columns=required_cols, derived_from=derived_from, ref_types=ref,
        legacy_review_ids=list(legacy), change=change, reason=reason or None).items() if v not in (None, [], "")}


def G(key, title, children, *, gate=None, help=None, variants=None, legacy=(), change=None, reason=None):
    return {k: v for k, v in dict(kind="group", key=key, title=title, help=help, gate=gate, variants=variants,
                                  legacy_review_ids=list(legacy) or None, change=change, reason=reason,
                                  children=children).items() if v is not None}


def R(key, title, id_prefix, children, *, help=None, min_items=1, variants=None):
    return {k: v for k, v in dict(kind="repeat", key=key, title=title, id_prefix=id_prefix, help=help,
                                  min_items=min_items, variants=variants, children=children).items() if v is not None}


# gate builders. Paths: "$.x.y" = from entry root; "@.x.y" = within the current
# repeated item (dataset, split, component, evaluation, artefact); "^.x" = within
# the current table row.
def eq(p, v): return {"field": p, "op": "eq", "value": v}
def isin(p, vs): return {"field": p, "op": "in", "value": list(vs)}
def has(p, vs): return {"field": p, "op": "contains_any", "value": list(vs)}
def lacks(p, vs): return {"field": p, "op": "not_contains_any", "value": list(vs)}
def min_items(p, n): return {"field": p, "op": "min_items", "value": n}
def ALL(*cs): return {"all": list(cs)}
def ANY(*cs): return {"any": list(cs)}


def gate(cond, text):
    return {"when": cond, "text": text}


YES = "yes"

# ---- entry-level routing conditions (Profile) ----
C_RL = has("$.profile.paradigms", ["reinforcement"])
C_FED = has("$.profile.paradigms", ["federated"])
C_UNSUP = ANY(has("$.profile.paradigms", ["unsupervised"]),
              has("$.profile.task_types", ["clustering", "dimensionality_reduction"]))
C_CLUSTER = has("$.profile.task_types", ["clustering"])
C_GEN = ANY(has("$.profile.paradigms", ["generative"]), has("$.profile.task_types", ["generation"]))
C_FM = ANY(isin("$.profile.foundation_model_use", ["uses_existing", "builds_new", "both"]),
           has("$.profile.paradigms", ["transfer_fine_tuning", "zero_few_shot"]))
C_BUILD_FM = ANY(isin("$.profile.foundation_model_use", ["builds_new", "both"]),
                 has("$.profile.paradigms", ["self_supervised"]))
C_NO_LABELS = ANY(has("$.profile.paradigms", ["unsupervised", "self_supervised", "generative"]),
                  has("$.profile.task_types", ["clustering", "dimensionality_reduction", "representation_learning", "generation"]))
C_MULTIMODAL = min_items("$.profile.data_modalities", 2)
C_TRAINED = isin("@.training_status", ["trained_from_scratch", "fine_tuned"])

# ---- shared option lists ----
UNITS = opts("Species / taxon", "Individual / patient", "Sample", "Timepoint", "Tissue block", "Slide",
             "Field of view", "Tile / patch", "Cell", "Protein family", "Protein / gene", "Variant / mutation",
             "Sequence", "Structure", "Molecule", "Episode / trajectory", "Token", "Publication / experiment",
             "Data point (row)")
SPLIT_LEVELS = opts("Data point", "Sample", "Individual / patient", "Site / batch", "Time", "Chromosome / genomic region",
                    "Protein family", "Sequence-similarity cluster", "Structure-similarity cluster", "Chemical scaffold",
                    "Species / taxon", "Publication / source study")
ACCESS = opts(("public_open", "Public, open access"), ("public_controlled", "Public, controlled access (e.g. EGA, dbGaP)"),
              ("on_request", "Available on request"), ("restricted", "Restricted (trusted research / secure processing environment)"),
              ("not_released", "Not released"))
REPOS = opts("Zenodo", "Figshare", "GitHub", "GitLab / Codeberg", "Software Heritage", "Hugging Face", "EMBL-EBI / ENA archive",
             "PDB / wwPDB", "bio.tools", "WorkflowHub", "Docker Hub / quay.io", "BioImage Model Zoo", "Kaggle",
             "Institutional repository", "Journal supplement")


def locations(key, question, tier, legacy, gate_=None, reason="", variants=("B",)):
    """Variant-B location table + licence list (variant A uses artefacts[] instead)."""
    return [
        Q(key + "_locations", question, "TABLE", tier, legacy=legacy, change="restructured", variants=list(variants),
          reason=reason or "Per-section release location (variant B layout). Several locations and versions allowed; persistent IDs preferred.",
          gate=gate_, required_cols=["pid_or_url"], cols=[
              Q("pid_or_url", "Persistent identifier or URL (DOI, accession, repository URL)", "URL-PID", "core"),
              Q("repository", "Repository / archive", "VOCAB-1", "recommended", options=REPOS, other=True, nr=False),
              Q("version", "Version, release or tag", "TEXT-S", "recommended")]),
        Q(key + "_licences", "Under what licence(s)? Use SPDX identifiers; several are allowed if parts differ.", "SPDX-N", tier,
          legacy=legacy, change="restructured", variants=list(variants), gate=gate_,
          reason="Licence chosen from SPDX, with explicit options for 'inherited from source' and 'not stated'; several licences allowed."),
    ]


# ============================================================================ PROFILE
profile = G("profile", "Profile (routes the questionnaire)", help=(
    "Answered once per publication. The answers switch paradigm-specific questions on or off everywhere else, "
    "so authors only see what applies to them."), children=[
    Q("paradigms", "Which learning paradigm(s) does the method use?", "VOCAB-N", "core", change="new",
      reason="Reviewers repeatedly flagged questions as relevant to one paradigm only and asked for conditional questions. "
             "The Profile from the earlier draft is restored as the router.",
      options=opts(("supervised", "Supervised"), ("semi_supervised", "Semi-supervised"),
                   ("weakly_supervised", "Weakly supervised / multiple-instance learning"), ("self_supervised", "Self-supervised"),
                   ("unsupervised", "Unsupervised"), ("reinforcement", "Reinforcement learning"),
                   ("transfer_fine_tuning", "Transfer learning / fine-tuning"), ("generative", "Generative modelling"),
                   ("federated", "Federated learning"), ("zero_few_shot", "Zero- or few-shot use of a pretrained model")),
      other=True, nr=False),
    Q("task_types", "What task type(s) does the method perform?", "VOCAB-N", "core", change="new",
      reason="Separates the task from the output type (old 'classification or regression?'); drives metric and validation questions.",
      options=opts(("binary_classification", "Binary classification"), ("multiclass_classification", "Multi-class classification"),
                   ("multilabel_classification", "Multi-label classification"), ("regression", "Regression"),
                   ("ordinal", "Ordinal prediction"), ("survival", "Survival / time-to-event"), ("clustering", "Clustering"),
                   ("dimensionality_reduction", "Dimensionality reduction / embedding"),
                   ("representation_learning", "Representation learning (pretraining)"),
                   ("segmentation", "Segmentation / dense prediction"), ("detection", "Object or event detection"),
                   ("structure_prediction", "Structure prediction"), ("generation", "Sequence / molecule / text generation"),
                   ("ranking_retrieval", "Ranking / retrieval / prioritisation"), ("anomaly_detection", "Anomaly detection"),
                   ("policy_control", "Policy learning / control")), other=True, nr=False),
    Q("data_modalities", "Which biological domain(s) and data modality(ies) are used?", "VOCAB-N", "core", change="new",
      onto="EDAM Topic", reason="Domain and modality support search and route multimodal questions (two or more = multimodal).",
      options=opts(("protein_sequence", "Protein sequence"), ("nucleic_acid_sequence", "Nucleic acid sequence"),
                   ("structure", "Macromolecular structure"), ("bulk_omics", "Bulk omics"), ("single_cell", "Single-cell omics"),
                   ("spatial_omics", "Spatial omics"), ("microscopy", "Microscopy / bioimaging"),
                   ("histopathology", "Histopathology"), ("medical_imaging", "Medical imaging"),
                   ("clinical_ehr", "Clinical / EHR data"), ("small_molecule", "Small molecules / chemistry"),
                   ("text_literature", "Text / literature"), ("ecology_environment", "Ecology / environmental data")),
      other=True, nr=False),
    Q("foundation_model_use", "Does the method use or produce a pretrained / foundation model?", "VOCAB-1", "core", change="new",
      reason="Switches on the upstream-model, adaptation, pretraining and data-overlap questions.",
      options=opts(("no", "No"), ("uses_existing", "Uses an existing pretrained model"),
                   ("builds_new", "Builds a new pretrained model"), ("both", "Both")), nr=False),
    Q("multi_component", "Is the method made of more than one separately trained or configured model or step "
      "(pipeline, ensemble, multi-model)?", "BOOL4", "core", change="new",
      help="If yes, describe each one as its own entry in components[] and link them with inputs_from.",
      reason="Multi-model and pipeline publications are common; components[] replaces the single flat model of DOME 1/2."),
])

# ============================================================================ DATASETS
datasets = R("datasets", "Datasets (one entry per dataset)", "D", help=(
    "Guidelines for the integrity, provenance and reusability of the data used for pretraining, training and evaluation. "
    "Repeat for every dataset; other sections refer to datasets by dataset_id."), children=[
    Q("dataset_id", "Dataset ID within this entry (D1, D2, ...)", "ID", "core", change="new",
      reason="Lets splits, components, evaluations and artefacts point at a dataset."),
    G("identity", "Identity and role", [
        Q("name", "Dataset name", "TEXT-S", "core", legacy=["D1.1"], change="split",
          reason="Rated essential (4.94). Name and identifier are now separate fields, repeated per dataset for studies using several."),
        Q("has_persistent_identifier", "Does the dataset have a persistent identifier?", "VOCAB-1", "core", legacy=["D1.1"],
          change="extended", reason="Reviewers asked for an explicit 'no identifier exists' answer instead of free-text 'NA / none'.",
          options=opts(("yes", "Yes"), ("no_identifier_exists", "No identifier exists"))),
        Q("persistent_identifier", "Persistent identifier (DOI, accession) or stable URL", "URL-PID", "core", legacy=["D1.1"],
          gate=gate(eq("@.identity.has_persistent_identifier", "yes"), "Shown if the dataset has a persistent identifier.")),
        Q("version", "Dataset version, release or download date", "TEXT-S", "core", legacy=["D1.1", "D1.4"], change="merged",
          reason="Reviewers asked for the dataset version alongside its identifier."),
        Q("roles", "What role(s) does this dataset play in the study?", "VOCAB-N", "core", legacy=["D1.2"], change="extended",
          reason="Kept (4.24, top of recommended; promoted to core because it routes pretraining and RL questions). "
                 "Multiple selection allowed; RL option widened to reward data; 'biological validation' generalised.",
          options=opts(("pretraining", "Pretraining"), ("training", "Training"), ("fine_tuning", "Fine-tuning"),
                       ("validation_tuning", "Validation / tuning"), ("internal_test", "Internal test"),
                       ("external_test", "External / independent test"),
                       ("rl_environment", "RL environment / simulator / reward data"), ("benchmark", "Benchmark"),
                       ("downstream_reference", "Reference for downstream analysis or biological validation"))),
    ]),
    G("provenance", "Provenance", [
        Q("origin", "Is the data new or reused?", "VOCAB-1", "recommended", legacy=["D1.7"], change="reworded",
          reason="Old 'has the dataset been used before?' (3.41) was unclear to reviewers; reworded as new vs reuse, with "
                 "'modified version' added. Kept as recommended because it routes the measurement-protocol question.",
          options=opts(("generated_in_study", "Generated in this study"), ("reused_as_published", "Reused as published"),
                       ("reused_modified", "Reused and modified (subset, relabelled, merged)"),
                       ("community_benchmark", "Recognised community benchmark"))),
        Q("origin_reference", "Publication or record describing the original data", "URL-PID", "optional", legacy=["D1.7"],
          change="new", reason="Reviewers asked for a link to where reused data was first published.",
          gate=gate(isin("@.provenance.origin", ["reused_as_published", "reused_modified", "community_benchmark"]),
                    "Shown if the data is reused.")),
        Q("sources", "Where does the data come from? Add one row per source.", "TABLE", "core",
          legacy=["D1.3", "D1.4", "D1.10"], change="merged", required_cols=["source_type"],
          reason="Source type (4.53), database release (4.18) and RL environment (3.36) merged into one source table: reviewers "
                 "asked for multiple sources, for 'which model / which database / which version' to sit with the source, "
                 "and for source and curation method to be distinguishable.",
          cols=[Q("source_type", "Source type", "VOCAB-1", "core", nr=False, other=True, options=opts(
                    ("direct_measurement", "Direct experiment / measurement"), ("manual_curation", "Manual curation"),
                    ("automated_extraction", "Automated or AI-assisted extraction"), ("public_database", "Public database"),
                    ("publication", "Publication / supplementary data"), ("simulation_synthetic", "Simulation / synthetic"),
                    ("model_output", "Output of another model"), ("rl_environment", "RL environment / simulator"))),
                Q("name", "Name (database, model, simulator, study)", "TEXT-S", "core"),
                Q("version_or_release", "Release / version", "TEXT-S", "recommended"),
                Q("access_date", "Download or access date", "DATE", "recommended"),
                Q("pid_or_url", "Persistent identifier or URL", "URL-PID", "recommended")]),
        G("rl_environment", "RL environment configuration", gate=gate(has("@.identity.roles", ["rl_environment"]),
          "Shown if the dataset role includes RL environment / simulator."), legacy=["D1.10"], change="gated",
          reason="Rated 3.36 (optional) and judged narrow; kept only behind a gate, with configuration and seeds as reviewers asked.",
          children=[Q("environment_id", "Environment identifier (e.g. Gymnasium ID, simulator release DOI)", "URL-PID", "optional",
                      legacy=["D1.10"]),
                    Q("configuration", "Configuration (episode settings, observation/action spaces, seeds)", "TEXT-L", "optional",
                      legacy=["D1.10"])]),
        Q("measurement_protocol", "Is the measurement technique and protocol described?", "VOCAB-1", "recommended",
          legacy=["D1.5"], change="gated",
          reason="3.94. Reviewers said it matters for studies that generate their own data, so it is gated on origin; "
                 "'partially described' added.",
          gate=gate(isin("@.provenance.origin", ["generated_in_study", "reused_modified"]), "Shown if the data was generated or modified in this study."),
          options=opts(("fully_described", "Fully described"), ("partially_described", "Partially described"),
                       ("not_described", "Not described"))),
        Q("protocol_reference", "Protocol reference (protocols.io, method paper, SOP)", "URL-PID", "optional", legacy=["D1.5"],
          gate=gate(isin("@.provenance.measurement_protocol", ["fully_described", "partially_described"]), "Shown if the protocol is described.")),
    ]),
    G("content", "Content, type and structure", [
        Q("data_types", "What type(s) of data are they?", "VOCAB-N", "core", legacy=["D1.6"], change="split", onto="EDAM Data",
          reason="4.41. Reviewers asked to split data type from file format and to allow several.",
          options=opts("Protein sequence", "Nucleic acid sequence", "3D structure", "Gene expression / counts",
                       "Variant / genotype", "Mass spectrometry / proteomics", "Metabolomics", "Image",
                       "Time series / signal", "Tabular clinical / phenotypic", "Text", "Small-molecule structure",
                       "Graph / network"), other=True),
        Q("data_formats", "In which file format(s) is the data provided?", "VOCAB-N", "recommended", legacy=["D1.6"],
          change="split", onto="EDAM Format", options=opts(
              "FASTA", "FASTQ", "PDB", "mmCIF", "BAM / CRAM", "VCF", "h5ad / AnnData", "HDF5", "CSV / TSV", "Parquet",
              "DICOM", "OME-TIFF / TIFF", "JSON", "SDF / SMILES"), other=True),
        Q("data_point_unit", "What is one data point?", "VOCAB-1", "core", legacy=["D2.1"], change="reworded",
          reason="4.44. Reviewers asked to define the data point before counting it.", options=UNITS, other=True),
        Q("n_data_points", "How many data points are there?", "INT", "core", legacy=["D2.1"], change="split",
          reason="Count separated from its unit so it is machine-readable."),
        Q("is_hierarchical", "Is the data hierarchically structured (e.g. cells within slides within patients)?", "BOOL4",
          "recommended", legacy=["D1.8"], change="merged",
          reason="3.94. Several reviewers asked to merge the hierarchy and data-point questions and give counts per level."),
        Q("hierarchy_levels", "List the levels from top to bottom, with counts", "TABLE", "recommended",
          legacy=["D1.8", "D2.1"], change="merged", required_cols=["unit", "count"],
          gate=gate(eq("@.content.is_hierarchical", YES), "Shown if the data is hierarchical."),
          reason="Counts per level (e.g. 200 patients, 1,000 slides, 2 M cells); several hierarchies allowed; records the level labels sit at.",
          cols=[Q("level", "Level position (1 = top)", "INT", "core"),
                Q("unit", "Unit at this level", "VOCAB-1", "core", options=UNITS, other=True, nr=False),
                Q("count", "Count", "INT", "core"),
                Q("labels_at_this_level", "Are labels given at this level?", "BOOL4", "optional")]),
        G("technical_variation", "Technical variation", legacy=["D1.9"], change="gated", reason=(
            "3.88. Gated on a yes/no question; covariate list widened (operator, sample preparation, processing protocol)."), children=[
            Q("combines_sources", "Does the data combine several sites, batches, instruments or modalities?", "BOOL4",
              "recommended", legacy=["D1.9"], change="new"),
            Q("covariates_recorded", "Which technical covariates were recorded?", "VOCAB-N", "recommended", legacy=["D1.9"],
              gate=gate(eq("@.content.technical_variation.combines_sources", YES), "Shown if the data combines sources."),
              options=opts("Site / centre", "Instrument / scanner", "Batch / run", "Operator", "Sample preparation",
                           "Staining", "Fixation", "Processing pipeline / protocol version", "Modality"), other=True)]),
        G("pretraining_corpus", "Pretraining corpus", gate=gate(has("@.identity.roles", ["pretraining"]),
          "Shown if the dataset is used for pretraining."), legacy=["D1.11"], change="gated", reason=(
            "4.00. Kept for pretraining data; tokenisation moved to encoding; filtering criteria and before/after sizes added."), children=[
            Q("composition_reported", "Are the corpus composition and filtering reported?", "BOOL4", "recommended", legacy=["D1.11"]),
            Q("composition", "Composition (e.g. taxonomic or family make-up, length distribution, redundancy)", "TEXT-L",
              "optional", legacy=["D1.11"], gate=gate(eq("@.content.pretraining_corpus.composition_reported", YES), "Shown if reported.")),
            Q("filtering_criteria", "Filtering criteria (identity thresholds, quality filters, deduplication)", "TEXT-L",
              "optional", legacy=["D1.11"], gate=gate(eq("@.content.pretraining_corpus.composition_reported", YES), "Shown if reported.")),
            Q("size_before_filtering", "Corpus size before filtering", "INT", "optional", change="new"),
            Q("size_after_filtering", "Corpus size after filtering", "INT", "optional", change="new")]),
        G("metadata_record", "Machine-readable metadata", legacy=["D1.12"], children=[
            Q("url", "Link to machine-readable dataset metadata", "URL-PID", "recommended", legacy=["D1.12"],
              reason="4.00. Kept: links to existing descriptions rather than duplicating them."),
            Q("standard", "Metadata standard used", "VOCAB-1", "recommended", legacy=["D1.12"],
              options=opts("Croissant", "RO-Crate", "DATS", "Schema.org Dataset", "FAIRsharing record"), other=True)]),
    ]),
    G("labels", "Targets and labels", [
        Q("target_types", "What does the model learn to predict from this dataset (the target)?", "VOCAB-N", "core",
          legacy=["D2.4"], change="reworded",
          reason="4.06. Promoted to core because it routes the label questions; reviewers asked for it to come before the "
                 "label questions, plainer wording, multi-task support and RL / no-target options.",
          options=opts(("categorical", "Categorical (class labels)"), ("continuous", "Continuous value"), ("ordinal", "Ordinal"),
                       ("time_to_event", "Time-to-event"), ("structured", "Structured output (sequence, structure, graph)"),
                       ("per_position", "Per-position / per-element labels"), ("action_policy", "Action / policy (RL)"),
                       ("no_target", "No target (representation learning, clustering, generative pretraining)"))),
        Q("label_status", "How much of the data is labelled?", "VOCAB-1", "core", legacy=["D2.2"], change="extended",
          gate=gate(lacks("@.labels.target_types", ["no_target"]), "Shown unless the dataset has no target."),
          reason="4.41. Noisy / uncertain labels added as a separate option.",
          options=opts(("fully_labelled", "Fully labelled"), ("fully_labelled_noisy", "Fully labelled, noisy or uncertain labels"),
                       ("partially_labelled", "Partially labelled"), ("weak_bag_labels", "Weak / bag-level labels"),
                       ("reward_only", "Reward signal only"))),
        Q("n_labelled", "Number of labelled data points", "INT", "recommended", legacy=["D2.3"], change="merged",
          gate=gate(isin("@.labels.label_status", ["partially_labelled", "weak_bag_labels"]), "Shown if partially or weakly labelled."),
          reason="3.94. Merged under label status as reviewers suggested, with two clearly labelled number fields."),
        Q("n_unlabelled", "Number of unlabelled data points", "INT", "recommended", legacy=["D2.3"], change="merged",
          gate=gate(isin("@.labels.label_status", ["partially_labelled", "weak_bag_labels"]), "Shown if partially or weakly labelled.")),
        Q("label_sources", "How were the labels or ground truth obtained?", "VOCAB-N", "core", legacy=["D2.7"], change="extended",
          gate=gate(lacks("@.labels.target_types", ["no_target"]), "Shown unless the dataset has no target."),
          reason="4.41. Multiple selection allowed; AI-assisted extraction and clinical outcome added.",
          options=opts(("experimental_measurement", "Experimental measurement"), ("expert_annotation", "Expert / manual annotation"),
                       ("database_annotation", "Database annotation"),
                       ("ai_assisted_extraction", "Automated or AI-assisted extraction (with or without manual check)"),
                       ("computational_prediction", "Computational prediction"), ("proxy_label", "Proxy / derived label"),
                       ("clinical_outcome", "Clinical follow-up / outcome")), other=True),
        Q("class_counts", "Class counts (one row per class; add a level column for multi-level labels)", "TABLE", "optional",
          legacy=["D2.5"], change="gated", required_cols=["class_name", "n"],
          gate=gate(has("@.labels.target_types", ["categorical"]), "Shown if the target is categorical."),
          reason="3.82 but contested and seen as derivable from the data; kept as optional, gated on a categorical target, "
                 "with label levels for hierarchical annotations and a summary alternative.",
          cols=[Q("label_level", "Label level (for hierarchical labels)", "TEXT-S", "optional"),
                Q("class_name", "Class", "TEXT-S", "core"), Q("n", "Number of data points", "INT", "core")]),
        Q("class_balance_summary", "Short summary of class balance (alternative to a long table)", "TEXT-S", "optional",
          legacy=["D2.5"], change="new", gate=gate(has("@.labels.target_types", ["categorical"]), "Shown if the target is categorical.")),
        G("continuous_target", "Continuous target summary", gate=gate(has("@.labels.target_types", ["continuous"]),
          "Shown if the target is continuous."), legacy=["D2.6"], change="restructured", reason=(
            "3.47 and contested; kept optional with structured numeric fields instead of free text."), children=[
            Q("n_values", "Number of values", "INT", "optional", legacy=["D2.6"]),
            Q("unit", "Unit", "TEXT-S", "optional", legacy=["D2.6"]),
            Q("min", "Minimum", "NUM", "optional", legacy=["D2.6"]), Q("max", "Maximum", "NUM", "optional", legacy=["D2.6"]),
            Q("mean", "Mean", "NUM", "optional", legacy=["D2.6"]), Q("median", "Median", "NUM", "optional", legacy=["D2.6"]),
            Q("iqr_low", "Lower quartile", "NUM", "optional", legacy=["D2.6"]),
            Q("iqr_high", "Upper quartile", "NUM", "optional", legacy=["D2.6"]),
            Q("distribution_note", "Shape of the distribution (skew, outliers)", "TEXT-S", "optional", legacy=["D2.6"])]),
    ]),
    G("human_data", "Human-subject data", [
        Q("human_subjects", "Does the dataset contain data derived from human individuals?", "BOOL4", "recommended", change="new",
          reason="Added: reviewers noted nothing covered consent or anonymisation of patient-level data."),
        Q("consent_and_approval", "Which consent and ethics information is stated?", "VOCAB-N", "recommended", change="new",
          gate=gate(eq("@.human_data.human_subjects", YES), "Shown if the data comes from human individuals."),
          options=opts("Informed consent stated", "Ethics approval stated", "Consent waiver / public-domain data")),
        Q("deidentification", "How are individuals' identifiers handled?", "VOCAB-1", "recommended", change="new",
          gate=gate(eq("@.human_data.human_subjects", YES), "Shown if the data comes from human individuals."),
          options=opts("Anonymised", "Pseudonymised / coded identifiers", "Identifiable (controlled access only)")),
    ]),
    G("availability", "Data availability", [
        Q("release_status", "Is the data available, and how?", "VOCAB-1", "core", legacy=["D5.1"], change="reworded",
          reason="4.82. Reworded so the answers match the question.", options=ACCESS),
        Q("not_released_reason", "Why is it not openly available?", "TEXT-S", "optional", legacy=["D5.1"], change="new",
          gate=gate(isin("@.availability.release_status", ["on_request", "restricted", "not_released"]), "Shown if not openly available."),
          reason="Reviewers noted some data (e.g. health data) cannot be shared; the reason is recorded instead."),
        Q("stable_entry_ids", "Does every data entry have a stable identifier within the dataset, so predictions can be mapped back to it?",
          "BOOL4", "recommended", legacy=["D5.5"], change="reworded",
          reason="4.24. Clarified as an ID within the dataset, not a global PID."),
        *locations("data", "Where is the data released?", "core", ["D5.3"],
                   gate(isin("@.availability.release_status", ["public_open", "public_controlled"]), "Shown if the data is publicly available.")),
    ]),
])

# ============================================================================ SPLITS
splits = R("splits", "Partitioning and leakage (one entry per split scheme)", "S", help=(
    "A split scheme describes how one or more datasets were partitioned for one or more components. Most studies have one; "
    "pretraining plus fine-tuning or multi-model studies may have several."), children=[
    Q("split_id", "Split scheme ID (S1, S2, ...)", "ID", "core", change="new"),
    Q("datasets", "Which dataset(s) does this split scheme partition?", "REF-N", "core", ref=["dataset"], change="new"),
    Q("used_by_components", "Which component(s) were trained or tuned with it?", "REF-N", "recommended", ref=["component"], change="new"),
    G("design", "Partition design", [
        Q("design", "How was the data partitioned?", "VOCAB-N", "core", legacy=["D3.1"], change="extended",
          reason="4.71. Multiple selection; group-based CV, leave-group-out and bootstrap added.",
          options=opts(("fixed_train_val_test", "Fixed train / (validation) / test"), ("k_fold_cv", "k-fold cross-validation"),
                       ("nested_cv", "Nested cross-validation"), ("group_cv", "Group-based cross-validation"),
                       ("leave_group_out", "Leave-one-group-out"), ("bootstrap", "Bootstrap / resampling"),
                       ("train_plus_external", "Train + external test set"), ("temporal", "Temporal split"),
                       ("no_partition", "No partition (all data used, e.g. clustering)")), other=True),
        Q("partition_sizes", "How large is each partition? One row per partition (and per dataset if several).", "TABLE", "core",
          legacy=["D3.2"], change="extended", required_cols=["partition", "n"],
          gate=gate(lacks("@.design.design", ["no_partition"]), "Shown unless no partition was made."),
          reason="4.47. Each row names the dataset it belongs to.",
          cols=[Q("partition", "Partition", "VOCAB-1", "core", nr=False, other=True, options=opts(
                    "Pretraining", "Training", "Validation / tuning", "Test", "External test", ("cv_fold", "Cross-validation fold"))),
                Q("dataset", "Dataset", "REF", "recommended", ref=["dataset"]),
                Q("n", "Number of data points", "INT", "core")]),
        Q("n_folds_or_repeats", "Number of folds or resampling repeats", "INT", "optional", legacy=["D3.1"], change="new",
          gate=gate(has("@.design.design", ["k_fold_cv", "nested_cv", "group_cv", "bootstrap"]), "Shown for cross-validation or resampling.")),
        Q("ratio_rationale", "How was the partition ratio chosen?", "TEXT-S", "optional", legacy=["D3.2"], change="new",
          reason="A reviewer asked whether ratios were justified or conventional (e.g. 70/30)."),
        Q("tuning_independent_of_test", "How were tuning decisions kept independent of the final test data?", "VOCAB-1", "core",
          legacy=["D3.3"], change="reworded",
          reason="4.53. Reviewers noted a separate validation set is not the only way: inner cross-validation also counts.",
          options=opts(("separate_validation_set", "Separate validation / tuning set"),
                       ("inner_cross_validation", "Cross-validation within the training data"),
                       ("no_tuning", "No tuning was done"))),
        Q("test_used_for_model_selection", "Was the final test data used in any way for model selection "
          "(hyperparameters, features, early stopping, architecture)?", "BOOL4", "core", legacy=["D3.3"], change="new",
          reason="Direct leakage question suggested by a reviewer."),
        Q("split_levels", "At what unit or level was the split made?", "VOCAB-N", "core", legacy=["D3.4"], change="extended",
          reason="4.71. Multiple selection; protein family, sequence/structure similarity, species and source study added.",
          gate=gate(lacks("@.design.design", ["no_partition"]), "Shown unless no partition was made."),
          options=SPLIT_LEVELS, other=True),
        Q("strategy", "What splitting strategy was used?", "VOCAB-N", "recommended", legacy=["D3.5"], change="extended",
          gate=gate(lacks("@.design.design", ["no_partition"]), "Shown unless no partition was made."),
          reason="4.12. Multiple selection; 'published / community split' added with a link.",
          options=opts("Random", "Stratified", "Grouped", "Similarity-clustered", "Temporal", "Site / batch hold-out", "Scaffold",
                       ("published_split", "Published / community split")), other=True),
        Q("strategy_reference", "Reference for the published split", "URL-PID", "optional", legacy=["D3.5"], change="new",
          gate=gate(has("@.design.strategy", ["published_split"]), "Shown if a published split was used.")),
        G("distribution_comparison", "Comparison of partitions", legacy=["D3.6"], change="extended", reason=(
            "3.94. Reviewers asked what was compared, how, and with what outcome."), children=[
            Q("compared", "Were the data distributions across partitions compared?", "VOCAB-1", "recommended", legacy=["D3.6"],
              options=opts(("compared_and_shown", "Compared and shown (plot / table)"), ("compared_not_shown", "Compared, not shown"),
                           ("not_compared", "Not compared"))),
            Q("what_compared", "What was compared?", "VOCAB-N", "optional", legacy=["D3.6"],
              gate=gate(isin("@.design.distribution_comparison.compared", ["compared_and_shown", "compared_not_shown"]), "Shown if compared."),
              options=opts("Labels / class balance", "Feature distributions", "Covariates / metadata", "Embedding space",
                           "Sequence or structural similarity"), other=True),
            Q("how_compared", "How?", "VOCAB-N", "optional", legacy=["D3.6"],
              gate=gate(isin("@.design.distribution_comparison.compared", ["compared_and_shown", "compared_not_shown"]), "Shown if compared."),
              options=opts("Plot", "Statistical test", "Summary statistics"), other=True),
            Q("outcome", "What was the outcome?", "TEXT-S", "optional", legacy=["D3.6"],
              gate=gate(isin("@.design.distribution_comparison.compared", ["compared_and_shown", "compared_not_shown"]), "Shown if compared."))]),
    ]),
    G("leakage", "Independence and leakage", [
        Q("partitions_independent", "Are the partitions independent at the split level(s) given above?", "BOOL4", "core",
          legacy=["D4.1"], change="extended", reason="4.29. A short description of how independence was checked was added."),
        Q("independence_check", "How was independence checked?", "TEXT-S", "recommended", legacy=["D4.1"], change="new",
          gate=gate(eq("@.leakage.partitions_independent", YES), "Shown if the partitions are independent.")),
        Q("redundancy_methods", "How was redundancy between partitions reduced?", "VOCAB-N", "core", legacy=["D4.2"],
          change="extended", reason="4.38. Tool, similarity metric and number removed captured as separate fields; more methods.",
          options=opts("Sequence-identity clustering", "Structural-similarity clustering", "Scaffold grouping",
                       "Exact de-duplication", "Near-duplicate removal", "Metadata-based grouping (patient, batch)",
                       "Embedding / dimensionality-reduction based", ("none", "None")), other=True),
        Q("redundancy_tool", "Tool used (e.g. MMseqs2, CD-HIT, Foldseek, RDKit)", "TEXT-S", "recommended", legacy=["D4.2"],
          gate=gate(lacks("@.leakage.redundancy_methods", ["none"]), "Shown if redundancy was reduced.")),
        Q("similarity_metric", "Similarity metric", "VOCAB-1", "recommended", legacy=["D4.2"],
          gate=gate(lacks("@.leakage.redundancy_methods", ["none"]), "Shown if redundancy was reduced."),
          options=opts("Sequence identity (%)", "TM-score", "RMSD", "Tanimoto", "Embedding distance"), other=True),
        Q("similarity_threshold", "Threshold", "NUM", "recommended", legacy=["D4.2"],
          gate=gate(lacks("@.leakage.redundancy_methods", ["none"]), "Shown if redundancy was reduced.")),
        Q("n_removed", "Number of items removed or regrouped", "INT", "optional", legacy=["D4.2"], change="new",
          gate=gate(lacks("@.leakage.redundancy_methods", ["none"]), "Shown if redundancy was reduced.")),
        Q("upstream_overlap", "Was overlap between the test data and the training data of any upstream or pretrained model checked?",
          "VOCAB-1", "core", legacy=["D4.3"], change="extended",
          gate=gate(C_FM, "Shown if a pretrained or foundation model is used."),
          reason="4.47. Gated on foundation-model use; outcome options replace yes/no.",
          options=opts(("found_removed", "Overlap found and removed"), ("found_kept", "Overlap found and kept (stated)"),
                       ("checked_none", "Checked, no overlap"), ("not_checked", "Not checked"),
                       ("not_possible", "Not possible (upstream training data unknown)"))),
        Q("upstream_overlap_method", "How was overlap checked?", "TEXT-S", "optional", legacy=["D4.3"],
          gate=gate(isin("@.leakage.upstream_overlap", ["found_removed", "found_kept", "checked_none"]), "Shown if overlap was checked.")),
        Q("temporal_leakage_controlled", "Was temporal leakage controlled (e.g. test data released after the training cut-off)?",
          "BOOL4", "recommended", legacy=["D4.4"], reason="4.12. 'Not applicable' is available."),
        Q("confounding", "Were technical covariates checked for confounding with labels or partitions?", "VOCAB-1", "recommended",
          legacy=["D4.5"], change="extended", reason="3.94. 'Confounded, not mitigated' added, plus space for suspected confounders.",
          options=opts(("not_confounded", "Checked, not confounded"), ("confounded_mitigated", "Checked, confounded and mitigated"),
                       ("confounded_not_mitigated", "Checked, confounded, not mitigated"), ("not_checked", "Not checked"))),
        Q("potential_confounders", "Known or suspected confounders", "TEXT-S", "optional", legacy=["D4.5"], change="new"),
        Q("representativeness", "Does the data represent the population or setting the model is intended for?", "VOCAB-1",
          "optional", legacy=["D4.6"], change="replaced",
          reason="Old 'compare the distribution with published ML datasets' (3.44, contested, most-commented D question) was seen "
                 "as vague and hard to answer; replaced by a reviewer-suggested representativeness question.",
          options=opts(("yes_evidenced", "Yes, argued with evidence"), ("partially", "Partially / known gaps stated"),
                       ("not_discussed", "Not discussed"))),
        Q("representativeness_note", "Known gaps or comparison with related datasets", "TEXT-S", "optional", legacy=["D4.6"],
          change="new"),
    ]),
    G("availability", "Split availability", [
        Q("splits_released", "Are the exact partitions released?", "VOCAB-1", "core", legacy=["D5.2"], change="extended",
          reason="4.35. Covers all folds; regenerating from code + seed is an explicit option.",
          options=opts(("all_released", "All partitions / folds released"), ("partially_released", "Partially released"),
                       ("regenerable", "Regenerable from released code and seed"), ("not_released", "Not released"))),
        *locations("splits", "Where are the partitions released?", "recommended", ["D5.2", "D5.3"],
                   gate(isin("@.availability.splits_released", ["all_released", "partially_released"]), "Shown if released.")),
    ]),
])

# ============================================================================ COMPONENTS
components = R("components", "Model components (one entry per component)", "C", help=(
    "A component is any separately trained, fine-tuned or configured model or step. Single-model methods have one. "
    "Pipelines (e.g. pretrained model -> embeddings -> classifier) have one per step, linked with inputs_from."), children=[
    Q("component_id", "Component ID (C1, C2, ...)", "ID", "core", change="new"),
    Q("name", "Component name", "TEXT-S", "core", legacy=["O1.1"], change="split",
      reason="4.10. 'Component' was found ambiguous; it is now defined in the help text and split into name, role and links."),
    Q("role", "What role does this component play?", "VOCAB-1", "core", legacy=["O1.1"], change="restructured",
      options=opts(("end_to_end", "End-to-end model (single component)"), ("pretrained_model", "Pretrained / foundation model"),
                   ("feature_extractor", "Feature extractor / embedding generator"), ("task_head", "Task head / predictor"),
                   ("processing_model", "Pre- or post-processing model"), ("ensemble_member", "Ensemble member"),
                   ("meta_predictor", "Meta-predictor / aggregator"), ("generator", "Generator"), ("policy_agent", "Policy / agent")),
      other=True),
    Q("inputs_from", "What does it take input from (dataset and/or component IDs)?", "REF-N", "core", ref=["dataset", "component"],
      legacy=["O1.1"], change="new", reason="Encodes the pipeline graph so multi-model methods are explicit."),
    Q("training_status", "How was this component obtained?", "VOCAB-1", "core", change="new",
      reason="Suggested by a reviewer; also switches training-only questions off for components used as-is.",
      options=opts(("trained_from_scratch", "Trained from scratch"), ("pretrained_as_is", "Pretrained, used as-is (frozen)"),
                   ("fine_tuned", "Pretrained and fine-tuned"), ("not_trained", "Not trained (rule-based / fixed parameters)"))),
    G("optimisation", "Optimisation", help="Transparent and robust training of the component.", children=[
        G("algorithm", "Algorithm", [
            Q("classes", "What is the algorithm class?", "VOCAB-N", "core", legacy=["O1.2"], change="extended",
              onto="DOME Observatory algorithm vocabulary / FAIR4ML (TBD)",
              reason="4.50. Multiple selection for hybrid architectures; MLP, Gaussian process, Bayesian, regularised linear, "
                     "decision tree, normalising flow and manifold embedding added.",
              options=opts("Linear / logistic regression", "Regularised linear (lasso, ridge, elastic net)",
                           "Decision tree", "Tree ensemble (random forest, gradient boosting)", "Support vector machine",
                           "k-nearest neighbours", "Naive Bayes / Bayesian model", "Gaussian process",
                           ("mlp", "Multilayer perceptron (MLP)"), ("cnn", "Convolutional neural network (CNN)"),
                           ("rnn", "Recurrent network (RNN / LSTM / GRU)"), "Transformer", ("gnn", "Graph neural network"),
                           "Autoencoder / VAE", "Diffusion model", ("gan", "GAN"), "Normalising flow",
                           "Clustering (k-means, hierarchical, Leiden, GMM)", "Matrix factorisation (PCA, NMF)",
                           "Manifold embedding (UMAP, t-SNE)", ("rl_algorithm", "RL algorithm (policy gradient, Q-learning, PPO)"),
                           ("llm", "Large language model")), other=True),
            Q("novelty", "Is the algorithm new?", "VOCAB-1", "recommended", legacy=["O1.3"], change="extended",
              reason="4.10. 'Novel combination of existing algorithms' added; 'new' clarified as first described in this work.",
              options=opts(("established", "Established, used as published"), ("modified", "Modified existing algorithm"),
                           ("novel_combination", "Novel combination of existing algorithms"),
                           ("new", "New algorithm (first described in this work)"))),
            Q("novelty_justification", "Why was it chosen over established alternatives?", "TEXT-L", "optional", legacy=["O1.4"],
              change="gated", reason="3.50 and contested; kept optional and shown only for new or modified algorithms.",
              gate=gate(isin("@.optimisation.algorithm.novelty", ["modified", "novel_combination", "new"]), "Shown if not established.")),
            Q("reimplementable_description", "Is the description detailed enough to re-implement it?", "BOOL4", "recommended",
              legacy=["O1.3"], change="new",
              gate=gate(isin("@.optimisation.algorithm.novelty", ["modified", "novel_combination", "new"]), "Shown if not established.")),
            Q("software", "Framework / library and version (one row each)", "TABLE", "core", legacy=["O1.5"], change="split",
              required_cols=["library"], reason="4.50. Library and version as separate fields; documentation link added.",
              cols=[Q("library", "Library / framework", "TEXT-S", "core"), Q("version", "Version", "TEXT-S", "core"),
                    Q("documentation_url", "Documentation link", "URL-PID", "optional")]),
        ]),
        G("upstream", "Upstream models and pretrained inputs", [
            Q("uses_upstream_outputs", "Does this component take outputs of other models as input (predictions, embeddings, "
              "predicted structures)?", "BOOL4", "core", legacy=["O2.1"],
              help="If the upstream model is trained in this work, describe it as its own component and list it in inputs_from."),
            Q("upstream_models", "For each upstream model: name, version/checkpoint, layer and embedding size", "TABLE", "core",
              legacy=["O2.2", "O2.3"], change="merged", required_cols=["name", "version_or_checkpoint"],
              gate=gate(eq("@.optimisation.upstream.uses_upstream_outputs", YES), "Shown if upstream model outputs are used."),
              reason="O2.2 (4.50) with O2.3 closed-API details (4.10) folded in as row-level fields shown only for API models.",
              cols=[Q("name", "Model name", "TEXT-S", "core"), Q("version_or_checkpoint", "Version / checkpoint", "TEXT-S", "core"),
                    Q("pid_or_url", "Identifier or URL", "URL-PID", "recommended"),
                    Q("layer_used", "Layer / output used", "TEXT-S", "recommended"),
                    Q("embedding_dimension", "Embedding dimension", "INT", "recommended"),
                    Q("access", "Access", "VOCAB-1", "core", nr=False, options=opts(("open_weights", "Open weights"),
                                                                                    ("closed_api", "Closed / commercial API"))),
                    Q("api_identifier", "Exact API model identifier", "TEXT-S", "core", legacy=["O2.3"],
                      gate=gate(eq("^.access", "closed_api"), "Shown for closed / commercial API models.")),
                    Q("access_date", "Access date", "DATE", "core", legacy=["O2.3"],
                      gate=gate(eq("^.access", "closed_api"), "Shown for closed / commercial API models."))]),
            Q("adaptation", "How was the pretrained model adapted?", "VOCAB-N", "core", legacy=["O2.4"], change="extended",
              gate=gate(ANY(isin("@.training_status", ["pretrained_as_is", "fine_tuned"]),
                            eq("@.optimisation.upstream.uses_upstream_outputs", YES)),
                        "Shown if this component is or uses a pretrained model."),
              reason="4.30. Multiple selection; 'frozen features combined with other features' and prompting added.",
              options=opts("Zero-shot", "Few-shot / in-context", ("linear_probe", "Frozen embeddings + new head (linear probe)"),
                           ("frozen_feature_augmentation", "Frozen features combined with other features"),
                           "Partial fine-tuning", "Full fine-tuning", ("peft", "Parameter-efficient fine-tuning (e.g. LoRA)"),
                           "Continued pretraining", "Prompting / prompt engineering")),
            Q("domain_similarity", "Is the similarity between the source and target domains described?", "VOCAB-1", "optional",
              legacy=["O2.5"], change="extended",
              gate=gate(ANY(isin("@.training_status", ["pretrained_as_is", "fine_tuned"]),
                            eq("@.optimisation.upstream.uses_upstream_outputs", YES)),
                        "Shown if this component is or uses a pretrained model."),
              reason="3.40 and contested (hard to estimate); optional, with 'unable to assess' and the method used.",
              options=opts("Quantified", "Described qualitatively", "Unable to assess")),
            Q("domain_similarity_method", "How (e.g. sequence identity, protein family, embedding distance)?", "TEXT-S", "optional",
              legacy=["O2.5"], change="new",
              gate=gate(isin("@.optimisation.upstream.domain_similarity", ["quantified", "described_qualitatively"]), "Shown if described.")),
        ]),
        G("encoding", "Data encoding and preprocessing", [
            Q("input_encoding", "How was the input encoded?", "VOCAB-N", "core", legacy=["O3.1"], change="extended",
              reason="4.70. Multiple selection; fingerprints, PSSM/MSA profiles and tokenisation (moved from Data) added.",
              options=opts("One-hot", "k-mer counts", "Physicochemical / handcrafted descriptors",
                           "Molecular fingerprints (e.g. Morgan)", ("pssm_msa", "Position-specific scoring matrix / MSA profile"),
                           "Pretrained embedding", "Learned end-to-end embedding", ("tokenisation", "Tokenisation"),
                           "Image patches / pixels", "Graph representation", "Raw tabular features"), other=True),
            Q("tokenisation", "Tokenisation scheme (e.g. per-residue, BPE, k-mer)", "TEXT-S", "recommended", legacy=["O3.1", "D1.11"],
              change="moved", gate=gate(has("@.optimisation.encoding.input_encoding", ["tokenisation"]), "Shown if tokenised.")),
            Q("preprocessing", "Which preprocessing steps were applied?", "VOCAB-N", "core", legacy=["O3.2"], change="extended",
              reason="4.40. Scaling, transforms, resampling and missing-value handling added (missing values were flagged as uncovered).",
              options=opts("Normalisation", "Scaling / standardisation", "Log / variance-stabilising transform", "Batch correction",
                           "Missing-value imputation", "Missing values removed", "Filtering / QC",
                           "Resampling / class rebalancing", "Augmentation", "Dimensionality reduction", ("none", "None")),
              other=True),
            Q("preprocessing_details", "Key parameters (thresholds, normalisation method, imputation method)", "TEXT-L",
              "recommended", legacy=["O3.2"], change="new",
              gate=gate(lacks("@.optimisation.encoding.preprocessing", ["none"]), "Shown if preprocessing was applied.")),
            Q("fitted_on_training_only", "Were all fitted preprocessing steps (scalers, imputers, batch correction, "
              "unsupervised steps such as PCA or clustering) fitted on training data only?", "BOOL4", "core",
              legacy=["O3.3"], change="reworded",
              reason="4.70. Reworded to name unsupervised steps run on the whole dataset; 'not applicable' available.",
              gate=gate(lacks("@.optimisation.encoding.preprocessing", ["none"]), "Shown if preprocessing was applied.")),
            Q("fitted_on_what", "What was fitted, and on which split?", "TEXT-S", "optional", legacy=["O3.3"], change="new",
              gate=gate(lacks("@.optimisation.encoding.preprocessing", ["none"]), "Shown if preprocessing was applied.")),
            Q("multimodal_fusion", "For multimodal input, what integration strategy was used?", "VOCAB-N", "optional",
              legacy=["O3.4"], change="gated", gate=gate(C_MULTIMODAL, "Shown if two or more data modalities are used."),
              reason="3.70. Gated on multimodal data; multiple selection; hybrid fusion added.",
              options=opts("Early fusion", "Intermediate / joint fusion", "Late fusion", "Hybrid / multi-stage fusion"), other=True),
            Q("missing_modality_handling", "How were missing modalities handled?", "TEXT-S", "optional", legacy=["O3.4"],
              gate=gate(C_MULTIMODAL, "Shown if two or more data modalities are used.")),
            Q("pretraining_objective", "What was the pretraining objective?", "VOCAB-N", "optional", legacy=["O3.5"], change="gated",
              gate=gate(ALL(C_BUILD_FM, isin("@.training_status", ["trained_from_scratch", "fine_tuned"])),
                        "Shown if this work builds a pretrained / self-supervised model and this component is trained."),
              reason="3.50. Kept optional, shown only when a pretrained model is built.",
              options=opts("Masked modelling", "Autoregressive / next-token", "Contrastive", "Reconstruction", "Denoising",
                           "Multi-task"), other=True),
        ]),
        G("parameters", "Parameters and hyperparameters", [
            Q("n_parameters_total", "Total number of parameters", "INT", "core", legacy=["O4.1"], change="split", na=True,
              reason="4.30. Total and trainable now separate fields; 'not applicable' allowed (e.g. non-parametric models)."),
            Q("n_parameters_trainable", "Number of trainable parameters", "INT", "core", legacy=["O4.1"], change="split", na=True),
            Q("parameters_note", "Model-size note for non-parametric or tree models (e.g. trees x depth)", "TEXT-S", "optional",
              legacy=["O4.1"], change="new"),
            Q("hyperparameter_selection", "How were the architecture and hyperparameters selected?", "VOCAB-N", "core",
              legacy=["O4.2"], gate=gate(C_TRAINED, "Shown if this component is trained or fine-tuned."),
              reason="4.50. Kept; multiple selection; grid and random search separated.",
              options=opts("Defaults", "Manual / trial and error", "Grid search", "Random search", "Bayesian optimisation / AutoML",
                           "Adopted from prior work")),
            G("structural_hyperparameters", "Structural hyperparameters (unsupervised)", gate=gate(C_UNSUP,
              "Shown for unsupervised / clustering / dimensionality-reduction methods."), legacy=["O4.3"], change="gated",
              reason="4.20. The unsupervised equivalent of tuning, gated on paradigm; 'tuned against labels' added.", children=[
                Q("values", "Values (e.g. number of clusters, resolution, latent dimensions, PCs, neighbours)", "TABLE",
                  "recommended", legacy=["O4.3"], required_cols=["name", "value"],
                  cols=[Q("name", "Hyperparameter", "TEXT-S", "core"), Q("value", "Value", "TEXT-S", "core")]),
                Q("selection_method", "How were they chosen?", "VOCAB-N", "recommended", legacy=["O4.3"],
                  options=opts("Default", "Heuristic (e.g. elbow)", "Internal validity index", "Stability analysis",
                               "Biological prior", ("tuned_against_labels", "Tuned against labels / evaluation metric")))]),
            G("reward", "Reward (reinforcement learning)", gate=gate(C_RL, "Shown for reinforcement learning."),
              legacy=["O4.4", "O4.5"], change="gated", reason="O4.4 4.20 / O4.5 3.78; RL-only questions moved behind the RL gate.",
              children=[
                Q("definition", "How is the reward function defined?", "TEXT-L", "recommended", legacy=["O4.4"]),
                Q("objective_type", "Single- or multi-objective?", "VOCAB-1", "recommended", legacy=["O4.4"],
                  options=opts("Single-objective", "Multi-objective")),
                Q("combination", "How are the objectives combined and weighted?", "TEXT-S", "recommended", legacy=["O4.4"],
                  change="new", gate=gate(eq("@.optimisation.parameters.reward.objective_type", "multi_objective"), "Shown if multi-objective.")),
                Q("reward_hacking_safeguards", "What safeguards are in place against reward hacking (proxy reward diverging "
                  "from the biological objective)?", "TEXT-L", "recommended", legacy=["O4.5"])]),
        ]),
        G("features", "Features", [
            Q("n_input_features", "How many input features are there (the embedding dimension, if embeddings are the input)?",
              "INT", "core", legacy=["O5.1"], na=True, reason="4.30. 'Not applicable' allowed (e.g. raw images, sequences)."),
            Q("feature_selection_performed", "Was feature selection performed?", "BOOL4", "core", legacy=["O5.2"],
              reason="4.50. Kept; method and number selected added as sub-questions."),
            Q("feature_selection_method", "Method", "TEXT-S", "recommended", legacy=["O5.2"], change="new",
              gate=gate(eq("@.optimisation.features.feature_selection_performed", YES), "Shown if feature selection was performed.")),
            Q("feature_selection_training_only", "Was feature selection done on training data only?", "BOOL4", "core",
              legacy=["O5.3"], gate=gate(eq("@.optimisation.features.feature_selection_performed", YES),
                                         "Shown if feature selection was performed."), reason="4.80. Kept as a gated sub-question."),
            Q("n_selected_features", "Number of features selected", "INT", "optional", legacy=["O5.3"], change="new",
              gate=gate(eq("@.optimisation.features.feature_selection_performed", YES), "Shown if feature selection was performed.")),
        ]),
        G("fitting", "Fitting and regularisation", gate=gate(C_TRAINED, "Shown if this component is trained or fine-tuned."),
          children=[
            Q("fit_risk_ratio", "Ratio of trainable parameters and features to training points", "DERIVED", "recommended",
              legacy=["O6.1"], change="derived",
              derived_from=["components[].optimisation.parameters.n_parameters_trainable",
                            "components[].optimisation.features.n_input_features", "splits[].design.partition_sizes"],
              reason="3.60; reviewers doubted the ratio is meaningful across model types, so it is computed as a flag, never asked."),
            Q("fit_assessment", "How were overfitting and underfitting assessed?", "VOCAB-N", "core", legacy=["O6.2"],
              change="reworded", reason="4.40. 'Assessed' instead of 'ruled out'; multiple selection; regularisation options "
                                         "moved to the next question to remove overlap.",
              options=opts("Training / validation curves", "Train vs held-out performance gap", "Variance across folds / runs",
                           "Comparison with a simpler baseline", ("not_assessed", "Not assessed"))),
            Q("regularisation", "Which overfitting-prevention techniques were used?", "VOCAB-N", "recommended", legacy=["O7.1"],
              change="extended", reason="4.20. Tree constraints, bagging, batch normalisation and feature selection added.",
              options=opts("Early stopping", "Dropout", "Weight decay / L1 / L2", "Data augmentation",
                           "Tree depth / leaf constraints", "Pruning", "Ensembling / bagging", "Feature selection",
                           "Batch normalisation", ("none", "None")), other=True),
        ]),
        G("reproducibility", "Training reproducibility", [
            Q("random_seeds", "Were random seeds fixed and reported?", "VOCAB-1", "recommended", legacy=["O8.1"], change="extended",
              reason="4.20. Multiple seeds and 'deterministic' options added.",
              options=opts(("fixed_reported", "Fixed and reported"), ("fixed_not_reported", "Fixed, not reported"),
                           ("multiple_reported", "Several seeds, all reported"), ("not_fixed", "Not fixed")), na=True),
            G("federated", "Federated learning", gate=gate(C_FED, "Shown for federated learning."), legacy=["O8.2"],
              change="gated", reason="4.00 from those who rated it; narrow, so gated on the federated paradigm.", children=[
                Q("n_clients", "Number of clients / sites", "INT", "recommended", legacy=["O8.2"]),
                Q("aggregation", "Aggregation method", "VOCAB-1", "recommended", legacy=["O8.2"],
                  options=opts("FedAvg", "FedProx", "Secure aggregation"), other=True),
                Q("heterogeneity", "Heterogeneity across clients", "TEXT-S", "recommended", legacy=["O8.2"])]),
        ]),
        G("configuration", "Availability of configuration", [
            Q("config_reported", "Are the hyperparameters and training schedule reported?", "VOCAB-1", "core", legacy=["O9.1"],
              reason="4.50. Kept; what is missing is now asked when only partial.",
              options=opts(("full_config_file", "Full configuration file released"), ("complete_in_paper", "Complete in paper / supplement"),
                           ("partial", "Partial"), ("not_reported_config", "Not reported")), nr=False),
            Q("config_missing", "What is missing?", "TEXT-S", "optional", legacy=["O9.1"], change="new",
              gate=gate(eq("@.optimisation.configuration.config_reported", "partial"), "Shown if only partially reported.")),
            *locations("config", "Where is the configuration released?", "recommended", ["O9.2"],
                       gate(eq("@.optimisation.configuration.config_reported", "full_config_file"), "Shown if a configuration file is released.")),
        ]),
    ]),
    G("model", "Model", help="Description and dissemination of the trained component so others can reuse it.", children=[
        G("explainability", "Explainability", legacy=["M1.1", "M1.2", "M1.3"], change="restructured", reason=(
            "M1.1 (4.27) kept but its 0-5 scale replaced: reviewers said it mixed the kind of explanation with how it was "
            "checked, that global and local explanations are complementary, and that simple models scored 'none'. Now four "
            "questions: type, scope, method, validation, plus an example."), children=[
            Q("interpretability_type", "How interpretable is the model?", "VOCAB-1", "core", legacy=["M1.1"], change="restructured",
              options=opts(("by_design", "Interpretable by design (e.g. linear model, rules, shallow tree)"),
                           ("post_hoc", "Black box with post-hoc explanation"), ("black_box", "Black box, no explanation")), na=True),
            Q("explanation_scope", "What does the explanation cover?", "VOCAB-N", "recommended", legacy=["M1.1"], change="split",
              gate=gate(isin("@.model.explainability.interpretability_type", ["by_design", "post_hoc"]), "Shown if explained."),
              options=opts(("global", "Global (feature importance across the dataset)"), ("local", "Local (per-prediction)"))),
            Q("explanation_methods", "Which explanation method(s) were used?", "VOCAB-N", "optional", legacy=["M1.2"],
              change="gated", reason="3.73. Folded under the type question; shown only if there is an explanation.",
              gate=gate(isin("@.model.explainability.interpretability_type", ["by_design", "post_hoc"]), "Shown if explained."),
              options=opts("Model coefficients / rules (inherent)", "SHAP", "Integrated gradients", "Attention analysis",
                           "Saliency / gradient maps", "LIME", "Permutation importance", "Embedding probing",
                           "In-silico mutagenesis / perturbation"), other=True),
            Q("explanation_validation", "How was the explanation checked?", "VOCAB-N", "recommended", legacy=["M1.1"],
              change="split", gate=gate(isin("@.model.explainability.interpretability_type", ["by_design", "post_hoc"]), "Shown if explained."),
              reason="Former levels 3-5 of the scale. 'Mechanism' claims need perturbation or lab confirmation.",
              options=opts(("not_validated", "Not checked"), ("known_biology", "Consistent with known biology / literature"),
                           ("expert_evaluation", "Evaluated by domain experts"),
                           ("experimental_confirmation", "Confirmed by perturbation, wet-lab or clinical follow-up")), nr=False),
            Q("example_location", "Where is a typical example shown (figure, section, or persistent link)?", "TEXT-S", "optional",
              legacy=["M1.3"], change="reworded",
              gate=gate(isin("@.model.explainability.interpretability_type", ["by_design", "post_hoc"]), "Shown if explained."),
              reason="3.55 and contested; optional, asking for a typical rather than the best example."),
        ]),
        G("output", "Output", [
            Q("output_types", "What does the model output?", "VOCAB-N", "core", legacy=["M2.1"], change="extended",
              reason="4.82. Multiple selection; per-position labels, ranking, graph, image and effect scores added.",
              options=opts("Class label", "Class probability / score", "Continuous value",
                           ("per_position", "Per-position labels (per residue / base / pixel)"), "Ranking / prioritised list",
                           "Cluster assignment", "Embedding / representation", "3D structure",
                           "Generated sequence / molecule", "Segmentation mask", "Image", "Graph / network",
                           "Effect / variant score", "Action / policy", "Text"), other=True),
            Q("output_meaning", "What does the output mean biologically, and in what unit (e.g. binding affinity in nM)?",
              "TEXT-S", "recommended", legacy=["M2.1"], change="new"),
            Q("evaluated_output", "If there are several outputs, which one is evaluated?", "TEXT-S", "optional", legacy=["M2.1"],
              change="new"),
            Q("uncertainty_provided", "Does the model give a per-prediction uncertainty or confidence?", "BOOL4", "recommended",
              legacy=["M2.2"], change="split", reason="4.00. Split into yes/no, method and calibration as reviewers asked."),
            Q("uncertainty_method", "How is it produced?", "VOCAB-1", "optional", legacy=["M2.2"], change="new",
              gate=gate(eq("@.model.output.uncertainty_provided", YES), "Shown if uncertainty is provided."),
              options=opts("Probabilistic output", "Ensemble variance", "Monte Carlo dropout", "Conformal prediction",
                           "Bayesian posterior"), other=True),
            Q("uncertainty_calibration", "Is it calibrated?", "VOCAB-1", "recommended", legacy=["M2.2"],
              gate=gate(eq("@.model.output.uncertainty_provided", YES), "Shown if uncertainty is provided."),
              options=opts("Calibrated and assessed", "Assessed, not calibrated", "Not assessed")),
        ]),
        G("execution", "Execution and compute", [
            G("inference", "Prediction (inference) cost", legacy=["M3.1"], change="extended", reason=(
                "3.91. Input size, chip model and memory added; edge devices added."), children=[
                Q("time_per_prediction", "How long does a representative prediction take?", "NUM", "recommended", legacy=["M3.1"]),
                Q("time_unit", "Unit", "VOCAB-1", "recommended", legacy=["M3.1"], nr=False,
                  options=opts(("ms", "milliseconds"), ("s", "seconds"), ("min", "minutes"), ("h", "hours"))),
                Q("input_size", "For what input size?", "TEXT-S", "optional", legacy=["M3.1"], change="new"),
                Q("hardware", "On what hardware?", "VOCAB-1", "recommended", legacy=["M3.1"],
                  options=opts("CPU desktop / laptop", "Single GPU", "Multi-GPU / HPC", "Cloud API / hosted", "Mobile / edge device"),
                  other=True),
                Q("hardware_model", "Processor / GPU model", "TEXT-S", "optional", legacy=["M3.1"], change="new"),
                Q("memory_gb", "Memory needed (RAM or GPU memory, GB)", "NUM", "optional", legacy=["M3.1"], change="new")]),
            Q("training_compute", "What compute did training need? One row per hardware type.", "TABLE", "recommended",
              legacy=["M3.2"], change="restructured", required_cols=["processor_type"],
              gate=gate(C_TRAINED, "Shown if this component is trained or fine-tuned."),
              reason="4.09. Table so CPU and GPU hours and chip models can be recorded (GPU-hours differ across chips).",
              cols=[Q("processor_type", "Processor type", "VOCAB-1", "core", nr=False, options=opts("CPU", "GPU", "TPU / other accelerator")),
                    Q("hardware_model", "Model", "TEXT-S", "recommended"), Q("n_devices", "Number of devices", "INT", "optional"),
                    Q("device_hours", "Device-hours", "NUM", "recommended")]),
            G("energy", "Energy and carbon (optional)", legacy=["M3.3"], change="folded", reason=(
                "2.91, the only Model question below 3; folded into training compute as optional fields with the estimation method."),
              gate=gate(C_TRAINED, "Shown if this component is trained or fine-tuned."), children=[
                Q("energy_kwh", "Estimated energy (kWh)", "NUM", "optional", legacy=["M3.3"]),
                Q("co2e_kg", "Estimated emissions (kg CO2e)", "NUM", "optional", legacy=["M3.3"]),
                Q("estimation_method", "How estimated (tool or calculation)", "TEXT-S", "optional", legacy=["M3.3"])]),
        ]),
        G("availability", "Availability of software and model", [
            Q("source_code", "Is the source code released?", "VOCAB-1", "core", legacy=["M4.1"], change="extended",
              reason="5.00 (unanimous). Inference-only and embargo options added.",
              options=opts(("full", "Full code released (training and inference)"), ("inference_only", "Inference code only"),
                           ("embargo", "Under embargo (release planned)"), ("on_request", "On request"),
                           ("not_released", "Not released")), na=True),
            Q("trained_model", "Is the trained model released?", "VOCAB-1", "core", legacy=["M4.2"], change="extended",
              reason="4.91. 'Model' instead of 'weights' (not all models have weights); not-applicable and a reason added.",
              options=opts(("public", "Public, open"), ("gated", "Gated / controlled access"), ("api_only", "API access only"),
                           ("restricted", "Restricted (TRE / SPE)"), ("not_released", "Not released")), na=True),
            Q("not_released_reason", "Why is the trained model not openly released?", "VOCAB-1", "optional", legacy=["M4.2"],
              change="new", gate=gate(isin("@.model.availability.trained_model", ["api_only", "restricted", "not_released"]),
                                      "Shown if not openly released."),
              options=opts("Privacy / patient data", "Licence restrictions", "Commercial", "Size / hosting"), other=True),
            Q("model_formats", "In what format(s) is the trained model released?", "VOCAB-N", "optional", legacy=["M4.3"],
              change="merged", gate=gate(isin("@.model.availability.trained_model", ["public", "gated"]), "Shown if the model is released."),
              reason="3.55 and contested ('too technical'); merged under the release question and shown only when released.",
              options=opts("ONNX", "safetensors", "PyTorch checkpoint", "TensorFlow SavedModel / Keras", "joblib / pickle",
                           "PMML", "GGUF"), other=True),
            Q("run_modes", "How can the method be run?", "VOCAB-N", "core", legacy=["M4.4"], change="extended",
              reason="4.45. Multiple selection; CLI, hosted API, Apptainer, executable and source-only added.",
              options=opts("Command-line tool", "Package (PyPI, Bioconda, CRAN, Bioconductor)", ("container_docker", "Container (Docker)"),
                           ("container_apptainer", "Container (Apptainer / Singularity)"), "Web server", "Hosted API",
                           "Workflow (Galaxy, Nextflow, Snakemake, CWL)", "Notebook", "Standalone executable",
                           "Source only (must be built)", ("none", "None"))),
            Q("documentation", "What documentation is provided?", "VOCAB-N", "optional", legacy=["M4.4"], change="new",
              options=opts("Usage documentation", "Example / test data", "Tutorial", ("none", "None"))),
            Q("environment_specification", "Is the software environment specified?", "VOCAB-1", "core", legacy=["M4.5"],
              change="extended", reason="4.36. Conda files and containers listed explicitly.",
              options=opts("Pinned lock file / requirements", "Conda environment file", "Container image",
                           "Unpinned dependency list", ("none", "None"))),
            Q("environment_versions", "Language, key library and GPU driver / CUDA versions", "TEXT-S", "recommended",
              legacy=["M4.5"], change="new"),
            Q("intermediate_artefacts", "Are intermediate artefacts needed to rerun the model (e.g. precomputed embeddings, MSAs, "
              "feature files) released?", "VOCAB-1", "recommended", legacy=["M4.8"], change="reworded",
              reason="3.91. Clarified as artefacts needed to rerun the model, not the training data.",
              options=opts("Released", "Partially released", "Not released"), na=True),
            *locations("code", "Where is the code released?", "core", ["M4.6", "M4.7"],
                       gate(isin("@.model.availability.source_code", ["full", "inference_only"]), "Shown if code is released.")),
            *locations("model", "Where is the trained model released?", "core", ["M4.6", "M4.7"],
                       gate(isin("@.model.availability.trained_model", ["public", "gated", "api_only"]), "Shown if the model is available.")),
            *locations("artefact", "Where are the intermediate artefacts released?", "recommended", ["M4.8"],
                       gate(isin("@.model.availability.intermediate_artefacts", ["released", "partially_released"]), "Shown if released.")),
        ]),
    ]),
])

# ============================================================================ EVALUATIONS
METRICS = opts(
    ("auroc", "Classification: AUROC"), ("auprc", "Classification: AUPRC"), ("mcc", "Classification: MCC"),
    ("f1", "Classification: F1"), ("accuracy", "Classification: accuracy"), ("balanced_accuracy", "Classification: balanced accuracy"),
    ("precision", "Classification: precision"), ("recall_sensitivity", "Classification: recall / sensitivity"),
    ("specificity", "Classification: specificity"),
    ("pearson", "Regression: Pearson r"), ("spearman", "Regression: Spearman rho"), ("rmse", "Regression: RMSE"),
    ("mae", "Regression: MAE"), ("r2", "Regression: R²"),
    ("top_k", "Ranking: top-k accuracy"), ("enrichment_factor", "Ranking: enrichment factor"), ("ndcg", "Ranking: NDCG"),
    ("precision_at_k", "Ranking: precision@k"),
    ("c_index", "Survival: C-index"), ("integrated_brier", "Survival: integrated Brier score"),
    ("time_dependent_auc", "Survival: time-dependent AUC"),
    ("ari", "Clustering vs labels: ARI"), ("nmi", "Clustering vs labels: NMI"),
    ("silhouette", "Clustering, internal: silhouette"), ("calinski_harabasz", "Clustering, internal: Calinski-Harabasz"),
    ("davies_bouldin", "Clustering, internal: Davies-Bouldin"), ("reconstruction_error", "Reconstruction error"),
    ("dice", "Imaging: Dice"), ("iou", "Imaging: IoU"), ("hausdorff", "Imaging: Hausdorff distance"),
    ("tm_score", "Structure: TM-score"), ("lddt", "Structure: lDDT"), ("gdt", "Structure: GDT"), ("rmsd", "Structure: RMSD"),
    ("validity", "Generative: validity"), ("novelty", "Generative: novelty"), ("diversity", "Generative: uniqueness / diversity"),
    ("perplexity", "Generative: perplexity"), ("distribution_distance", "Generative: distribution distance (e.g. FID-type)"),
    ("factual_correctness", "Text: factual correctness"), ("faithfulness", "Text: faithfulness"), ("bleu_rouge", "Text: BLEU / ROUGE"),
    ("episodic_reward", "RL: episodic / cumulative reward"), ("ece", "Calibration: ECE"), ("brier", "Calibration: Brier score"))

evaluations = R("evaluations", "Evaluations (one entry per evaluation)", "EV", help=(
    "Fair and comprehensive assessment of performance. Repeat for each evaluation (e.g. internal test, external cohort, "
    "benchmark); each refers to the component(s), split scheme and dataset(s) it uses."), children=[
    Q("evaluation_id", "Evaluation ID (EV1, EV2, ...)", "ID", "core", change="new"),
    Q("components", "Which component(s) are evaluated?", "REF-N", "core", ref=["component"], change="new"),
    Q("split", "Which split scheme does it use?", "REF-N", "recommended", ref=["split"], change="new"),
    Q("datasets", "Which dataset(s) is it evaluated on?", "REF-N", "core", ref=["dataset"], legacy=["E1.1"], change="new",
      reason="Evaluation answers reference dataset IDs, as the review set intended."),
    G("design", "Evaluation method", [
        Q("methods", "How was the method evaluated?", "VOCAB-N", "core", legacy=["E1.1"], change="extended",
          reason="4.91. Multiple selection; grouped / leave-group-out, similarity-stratified and 'other' added; follow-ups for "
                 "groups, LLM judges and simulation are gated on the answer.",
          options=opts(("k_fold_cv", "k-fold cross-validation"), ("nested_cv", "Nested cross-validation"),
                       ("grouped_cv", "Grouped / leave-group-out cross-validation"), ("held_out_test", "Held-out internal test set"),
                       ("external_cohort", "Independent external dataset / cohort"),
                       ("similarity_stratified", "Similarity-stratified evaluation"), ("temporal_prospective", "Temporal / prospective"),
                       ("blind_challenge", "Community blind challenge (e.g. CASP, CAID, DREAM)"), ("simulation", "Simulation"),
                       ("wet_lab", "Wet-lab validation"), ("orthogonal_assay", "Orthogonal assay"), ("expert_review", "Expert review"),
                       ("biological_priors", "Known biological markers / priors"), ("llm_judge", "Automated / LLM-as-judge evaluation")),
          other=True),
        Q("group_definition", "What defines a group (e.g. protein family, patient, species)?", "TEXT-S", "recommended",
          legacy=["E1.1"], change="new", gate=gate(has("@.design.methods", ["grouped_cv"]), "Shown for grouped cross-validation.")),
        G("llm_judge", "LLM-as-judge details", gate=gate(has("@.design.methods", ["llm_judge"]), "Shown if an LLM judge was used."),
          change="new", reason="Reviewers asked which judge model and prompt were used, and how it agreed with humans.", children=[
            Q("judge_model", "Judge model and version", "TEXT-S", "recommended"),
            Q("prompt_location", "Where is the judging prompt?", "URL-PID", "recommended"),
            Q("human_agreement", "Agreement with human assessment", "TEXT-S", "recommended")]),
        G("simulation", "Simulation", gate=gate(has("@.design.methods", ["simulation"]), "Shown if simulation was used."),
          legacy=["E1.7"], change="gated", reason="3.36 and contested; kept optional behind the simulation answer, with name/version "
                                                   "and whether real data was also tested.", children=[
            Q("simulator", "Simulator name", "TEXT-S", "optional", legacy=["E1.7"]),
            Q("simulator_version", "Version", "TEXT-S", "optional", legacy=["E1.7"]),
            Q("realism_assessment", "How was its realism assessed (incl. population skew of virtual cohorts)?", "TEXT-L", "optional",
              legacy=["E1.7"]),
            Q("tested_on_real_data", "Was the model also tested on real data?", "BOOL4", "optional", legacy=["E1.7"], change="new")]),
        Q("performance_levels", "At what level(s) was performance measured?", "VOCAB-N", "recommended", legacy=["E1.2"],
          change="extended", reason="4.18. Multiple selection; same levels as the split; aggregation and the independent unit "
                                    "for statistics added.", options=SPLIT_LEVELS, other=True),
        Q("aggregation", "How were predictions aggregated across levels?", "TEXT-S", "optional", legacy=["E1.2"], change="new"),
        Q("independent_unit", "Which unit was treated as independent for confidence intervals and tests?", "TEXT-S", "optional",
          legacy=["E1.2"], change="new"),
        Q("pretrained_setting", "In which setting was the pretrained model evaluated?", "VOCAB-N", "core", legacy=["E1.3"],
          change="extended", gate=gate(C_FM, "Shown if a pretrained or foundation model is used."),
          reason="4.27. Multiple selection; frozen-feature augmentation added.",
          options=opts("Zero-shot", "Few-shot / in-context", ("linear_probe", "Linear probe on frozen embeddings"),
                       ("frozen_feature_augmentation", "Frozen features combined with other features"), "Fine-tuned")),
        Q("representation_quality_evaluated", "Was representation quality evaluated separately from downstream performance?",
          "BOOL4", "optional", legacy=["E1.4"], change="folded", gate=gate(C_FM, "Shown if a pretrained or foundation model is used."),
          reason="3.20; reviewers suggested merging it with the pretrained-setting question; kept as an optional sub-question."),
        Q("biological_validation", "Without ground-truth labels, how were results validated against biology?", "VOCAB-N", "core",
          legacy=["E1.5"], gate=gate(C_NO_LABELS, "Shown for unsupervised, self-supervised, generative or representation-learning work."),
          reason="4.45. Kept; gated on label-free paradigms; evidence links added.",
          options=opts("Known labels / markers", "Positive / negative controls", "Orthogonal assay", "Wet-lab follow-up",
                       "External cohort replication", "Consistency with literature / pathways", "Expert consensus", "Simulation",
                       ("none", "None"))),
        Q("biological_validation_evidence", "Supporting references, figures or links", "TABLE", "recommended", legacy=["E1.5"],
          change="new", required_cols=["reference"],
          gate=gate(ALL(C_NO_LABELS, lacks("@.design.biological_validation", ["none"])), "Shown if validated against biology."),
          cols=[Q("reference", "Reference (DOI, URL, figure)", "URL-PID", "core"), Q("note", "Note", "TEXT-S", "optional")]),
        Q("cluster_stability", "How was the stability of discovered structure (e.g. clusters) assessed?", "VOCAB-N",
          "recommended", legacy=["E1.6"], change="extended", gate=gate(C_CLUSTER, "Shown for clustering."),
          reason="3.82. Gated on clustering; seed variation and convergence added.",
          options=opts("Resampling / bootstrap", "Random-seed variation", "External cohort replication",
                       "Hyperparameter sensitivity", "Convergence checks", ("none", "None"))),
        G("invalid_outputs", "Invalid, implausible or confidently wrong outputs", legacy=["E1.8", "E1.9", "E1.10", "E1.11"],
          change="gated", reason=("Reworded for all model types ('confidently wrong' rather than only 'hallucinated'); "
                                  "the four questions form a chain: assessed -> how -> how often -> safeguards."), children=[
            Q("assessed", "Were invalid, implausible or confidently wrong outputs assessed (e.g. impossible structures, "
              "hallucinated text)?", "VOCAB-1", "recommended", legacy=["E1.8"], change="reworded",
              options=opts(("quantified", "Assessed and quantified"), ("qualitative", "Assessed qualitatively"),
                           ("not_assessed", "Not assessed")), na=True),
            Q("how", "How?", "VOCAB-N", "recommended", legacy=["E1.9"], change="extended",
              gate=gate(isin("@.design.invalid_outputs.assessed", ["quantified", "qualitative"]), "Shown if assessed."),
              reason="4.09. Multiple selection; LLM-as-judge and analysis of confident errors added.",
              options=opts("Comparison to known ground truth", "Validity / physical plausibility checks",
                           "Novelty / memorisation vs training set", "Blind community challenge", "Experimental testing",
                           "Expert review", "LLM-as-judge (with human agreement)", "Confidence calibration / thresholds",
                           "Analysis of confident errors"), other=True),
            Q("rate_percent", "How often did they occur (%)?", "NUM", "optional", legacy=["E1.10"], change="gated",
              gate=gate(eq("@.design.invalid_outputs.assessed", "quantified"), "Shown if quantified."),
              reason="3.64; optional, shown only if quantified."),
            Q("scenarios", "In which scenarios?", "TEXT-S", "optional", legacy=["E1.10"],
              gate=gate(isin("@.design.invalid_outputs.assessed", ["quantified", "qualitative"]), "Shown if assessed.")),
            Q("safeguards", "Are safeguards in place to prevent or flag unreliable outputs?", "VOCAB-N", "optional", legacy=["E1.11"],
              change="extended", reason="3.73; optional; reworded so confidence thresholds are not framed only as hallucination checks.",
              options=opts("Confidence threshold", "Abstain / 'unknown' output", "Out-of-distribution detector",
                           "Post-hoc validity filter", ("none", "None")), na=True)]),
    ]),
    G("measures", "Performance measures", [
        Q("metrics", "Which metrics are reported? One row per metric (and per dataset).", "TABLE", "core", legacy=["E2.1"],
          change="extended", required_cols=["metric"],
          reason="4.82. Controlled list grouped by task; accuracy, precision/recall, ranking, survival, text and structure "
                 "metrics added; 'other' and per-dataset values allowed.",
          cols=[Q("metric", "Metric", "VOCAB-1", "core", options=METRICS, other=True, nr=False),
                Q("value", "Reported value", "NUM", "optional"), Q("dataset", "Dataset", "REF", "optional", ref=["dataset"])]),
        Q("test_class_balance", "Class balance of the test data (important for ROC-based metrics)", "TEXT-S", "optional",
          legacy=["E2.1"], change="new"),
        Q("community_guideline", "Which community guideline or standard benchmark defined the metrics, if any?", "TEXT-S",
          "optional", legacy=["E2.2"], change="replaced",
          reason="E2.2 'is the set of metrics representative?' was the lowest-rated question (2.10, 70% rated 1-2: subjective). "
                 "Replaced by naming the guideline followed (e.g. Metrics Reloaded, CAID), which can be checked."),
        Q("community_guideline_reference", "Reference for the guideline or benchmark", "URL-PID", "optional", legacy=["E2.2"],
          change="new"),
        Q("failure_analysis", "Where does the model fail? How is performance broken down?", "VOCAB-N", "optional",
          legacy=["E2.3", "E2.4"], change="merged",
          reason="E2.3 (3.64, contested) and E2.4 (3.73) merged into one 'where does it fail' question, as a reviewer suggested.",
          options=opts("Per subgroup (e.g. species, family, site)", "By similarity / distance to training data",
                       "Difficulty tiers (e.g. easy / medium / hard)", "Out-of-distribution test set"), na=True),
        Q("failure_analysis_criteria", "Subgroup or distance definitions, thresholds and group sizes", "TEXT-S", "optional",
          legacy=["E2.3", "E2.4"], change="new",
          gate=gate(lacks("@.measures.failure_analysis", ["not_reported", "not_applicable"]), "Shown if a breakdown is reported.")),
    ]),
    G("comparison", "Comparison", [
        Q("published_comparison", "Was the method compared with published methods?", "VOCAB-1", "core", legacy=["E3.1"],
          change="extended", reason="4.27. 'No suitable benchmark exists' separated from 'not compared'; fairness and overlap added.",
          options=opts(("public_benchmark", "Yes, on a public benchmark"), ("own_data", "Yes, on own data only"),
                       ("no_benchmark_exists", "No suitable benchmark or method exists"), ("not_compared", "Not compared"))),
        Q("benchmarks", "Benchmark(s) used", "TABLE", "recommended", legacy=["E3.1"], required_cols=["name"],
          gate=gate(eq("@.comparison.published_comparison", "public_benchmark"), "Shown if a public benchmark was used."),
          cols=[Q("name", "Benchmark name", "TEXT-S", "core"), Q("pid_or_url", "Identifier or URL", "URL-PID", "recommended")]),
        Q("comparison_fairness", "How were the other methods' results obtained?", "VOCAB-1", "recommended", legacy=["E3.1"],
          change="new", gate=gate(isin("@.comparison.published_comparison", ["public_benchmark", "own_data"]), "Shown if compared."),
          options=opts(("rerun_same_splits", "Re-run on the same splits with comparable tuning"),
                       ("rerun_defaults", "Re-run with default settings"), ("copied", "Numbers copied from publications"),
                       ("mixed", "Mixed"))),
        Q("benchmark_overlap_checked", "Was overlap between benchmark test data and the model's training or pretraining data checked?",
          "BOOL4", "recommended", legacy=["E3.1"], change="new",
          gate=gate(isin("@.comparison.published_comparison", ["public_benchmark", "own_data"]), "Shown if compared.")),
        Q("baselines", "Was it compared with simpler baselines, and which ones?", "VOCAB-N", "core", legacy=["E3.2"],
          change="extended", reason="4.36. Multiple selection; MLP, tree-based and nearest-neighbour baselines added.",
          options=opts("Random / majority class", "Linear / logistic regression", "Tree-based model", "Nearest neighbour",
                       ("mlp", "MLP"), "Template / homology-based", "One-hot vs learned embedding",
                       ("from_scratch", "Trained from scratch (vs transfer / foundation model)"), "Default-parameter version",
                       ("none", "None")), other=True),
    ]),
    G("confidence", "Confidence", [
        Q("metric_uncertainty", "How is the uncertainty of the metrics reported?", "VOCAB-1", "core", legacy=["E4.1"],
          reason="4.55. Kept.", options=opts("Confidence intervals", "SD / SE across folds or runs", "Both", ("none", "None"))),
        Q("uncertainty_estimation", "How was it estimated?", "VOCAB-N", "recommended", legacy=["E4.1"],
          gate=gate(isin("@.confidence.metric_uncertainty", ["confidence_intervals", "sd_se_across_folds_or_runs", "both"]),
                    "Shown if uncertainty is reported."),
          options=opts("Bootstrap", "Across seeds", "Across folds", "Analytical")),
        Q("superiority_claims", "Are superiority claims statistically supported?", "VOCAB-1", "recommended", legacy=["E4.2"],
          reason="4.18. Test name and multiple-comparison correction added as sub-questions.",
          options=opts(("tested_significant", "Tested, significant"), ("tested_not_significant", "Tested, not significant"),
                       ("claim_without_test", "Claim made without a test"), ("no_claim", "No superiority claim"))),
        Q("statistical_test", "Which test?", "TEXT-S", "recommended", legacy=["E4.2"], onto="STATO",
          gate=gate(isin("@.confidence.superiority_claims", ["tested_significant", "tested_not_significant"]), "Shown if tested.")),
        Q("multiple_comparison_correction", "Was a correction for multiple comparisons applied?", "VOCAB-1", "recommended",
          legacy=["E4.2"], change="new",
          gate=gate(isin("@.confidence.superiority_claims", ["tested_significant", "tested_not_significant"]), "Shown if tested."),
          options=opts(("applied", "Applied"), ("not_applied", "Not applied"), ("single_comparison", "Not needed (single comparison)"))),
        Q("n_independent_runs", "How many independent training runs or seeds underlie the reported results?", "INT",
          "recommended", legacy=["E4.3"], na=True, reason="4.09. 'Not applicable' and what varied between runs added."),
        Q("run_variation", "What differed between runs?", "VOCAB-N", "optional", legacy=["E4.3"], change="new",
          options=opts("Initial weights / seed", "Data order", "Data split", "Hyperparameters")),
        Q("ground_truth_reliability", "How reliable is the ground truth used for evaluation?", "VOCAB-N", "recommended",
          legacy=["E4.4"], change="extended", reason="4.09. Replicate agreement added; multiple selection.",
          options=opts("Inter-annotator agreement quantified (e.g. Cohen's kappa)", "Agreement between experimental replicates",
                       "Label noise / variability described"), na=True),
        Q("limitations_stated", "Are the limitations of the evaluation stated?", "BOOL4", "optional", legacy=["E4.5"],
          reason="3.73; partly covered by earlier answers, so optional."),
        Q("limitations", "Main limitations (ground-truth quality, changing label definitions, benchmark coverage)", "TEXT-L",
          "optional", legacy=["E4.5"], gate=gate(eq("@.confidence.limitations_stated", YES), "Shown if limitations are stated.")),
    ]),
    G("availability", "Availability of evaluation", [
        Q("predictions_released", "Are the raw predictions and evaluation files released?", "VOCAB-1", "core", legacy=["E5.1"],
          reason="4.73. Kept.", options=opts(("public", "Public"), ("on_request", "On request"), ("not_released", "Not released"))),
        Q("per_item_mapping", "Are per-item predictions mapped to dataset entry IDs?", "BOOL4", "recommended", legacy=["E5.2"],
          gate=gate(isin("@.availability.predictions_released", ["public", "on_request"]), "Shown if predictions are available."),
          reason="3.91. Fold and run identifiers added for repeated evaluations."),
        Q("fold_run_ids_included", "Are fold and run identifiers included?", "BOOL4", "optional", legacy=["E5.2"], change="new",
          gate=gate(eq("@.availability.per_item_mapping", YES), "Shown if predictions are mapped to entry IDs.")),
        Q("evaluation_code_released", "Is the evaluation and statistics code released?", "BOOL4", "core", legacy=["E5.3"],
          reason="4.55. Kept; one-script reproduction added."),
        Q("single_script_reproduction", "Does one script or workflow reproduce the paper's tables and figures?", "BOOL4", "optional",
          legacy=["E5.3"], change="new",
          gate=gate(eq("@.availability.evaluation_code_released", YES), "Shown if evaluation code is released.")),
        G("llm_run_settings", "Prompts and sampling settings", gate=gate(ANY(C_GEN, has("@.design.methods", ["llm_judge"])),
          "Shown for generative / LLM-based work or LLM-judged evaluations."), change="new",
          reason="A reviewer asked that LLM-based work release prompts and sampling settings.", children=[
            Q("prompts_released", "Are the prompts released?", "BOOL4", "recommended"),
            Q("sampling_settings", "Sampling settings (temperature, top-p, number of samples)", "TEXT-S", "recommended")]),
        *locations("evaluation", "Where are the predictions and evaluation code released?", "core", ["E5.4"],
                   gate(ANY(eq("@.availability.predictions_released", "public"), eq("@.availability.evaluation_code_released", YES)),
                        "Shown if predictions or evaluation code are released.")),
    ]),
])

# ============================================================================ ARTEFACTS (variant A)
artefacts = R("artefacts", "Released artefacts (one entry per released item)", "A", variants=["A"], min_items=0, help=(
    "Variant A layout: every release location, version, access level and licence is recorded once here and linked to the "
    "datasets, splits, components or evaluations it belongs to. The 'is it released?' questions stay in each section."),
    children=[
    Q("artefact_id", "Artefact ID (A1, A2, ...)", "ID", "core", change="new"),
    Q("artefact_type", "What is released?", "VOCAB-1", "core", legacy=["D5.3", "O9.2", "M4.6", "M4.8", "E5.4"], change="consolidated",
      reason="Reviewers noted location and licence were asked in many places and asked for one block; this replaces the five "
             "'where / under what licence' questions (D5.3 4.41, D5.4 4.29, O9.2 4.10, M4.6 4.82, M4.7 4.09, E5.4 4.27).",
      options=opts("Dataset", ("splits", "Data splits / partitions"), "Training code", "Inference code", "Evaluation code",
                   ("configuration", "Configuration / hyperparameters"), ("trained_model", "Trained model / weights"),
                   ("predictions", "Predictions / evaluation outputs"),
                   ("intermediate", "Intermediate artefacts (embeddings, MSAs, features)"), "Container image", "Environment file",
                   "Documentation"), other=True, nr=False),
    Q("refers_to", "Which dataset, split, component or evaluation does it belong to?", "REF-N", "core",
      ref=["dataset", "split", "component", "evaluation"], change="new"),
    Q("access", "Access level", "VOCAB-1", "core", legacy=["D5.1", "M4.2"], change="consolidated", nr=False,
      options=opts(("public_open", "Public, open"), ("public_controlled", "Public, controlled access"), ("on_request", "On request"),
                   ("restricted", "Restricted (TRE / SPE)"), ("api_only", "API access only"))),
    Q("locations", "Where is it? (several allowed; persistent identifiers preferred)", "TABLE", "core",
      legacy=["D5.3", "O9.2", "M4.6", "M4.8", "E5.4"], change="consolidated", required_cols=["pid_or_url"],
      cols=[Q("pid_or_url", "Persistent identifier or URL", "URL-PID", "core"),
            Q("repository", "Repository / archive", "VOCAB-1", "recommended", options=REPOS, other=True, nr=False)]),
    Q("version", "Version, release or tag", "TEXT-S", "recommended", change="new"),
    Q("licences", "Under what licence(s)? SPDX identifiers.", "SPDX-N", "core", legacy=["D5.4", "O9.2", "M4.7", "M4.8", "E5.4"],
      change="consolidated"),
    Q("restriction_reason", "Reason for restricted access", "TEXT-S", "optional", change="new",
      gate=gate(isin("@.access", ["on_request", "restricted", "api_only"]), "Shown if access is restricted.")),
])

# ============================================================================ DERIVED
derived = G("derived", "Derived by the Registry (never asked)", help=(
    "Computed from the answers by the Registry or DOME Copilot; authors do not fill these in."), children=[
    Q("fit_risk_flags", "Over/under-fitting risk flags per component (p >> N, f > 100)", "DERIVED", "recommended",
      legacy=["O6.1"], change="derived", derived_from=["components[].optimisation.fitting.fit_risk_ratio"]),
    Q("leakage_risk_flags", "Leakage risk flags (split level, independence, redundancy, preprocessing, upstream overlap)",
      "DERIVED", "recommended", change="derived",
      derived_from=["splits[].design.split_levels", "splits[].leakage", "components[].optimisation.encoding.fitted_on_training_only"]),
    Q("reproducibility_tier", "Reproducibility tier 0-5 (nothing released ... executable with GUI and source)", "DERIVED",
      "recommended", change="derived",
      derived_from=["datasets[].availability", "splits[].availability", "components[].model.availability", "evaluations[].availability"]),
    Q("completeness", "Completeness per tier (core / recommended / optional answered among those shown)", "DERIVED", "recommended",
      change="derived", derived_from=["all"]),
])

SECTIONS = [profile, datasets, splits, components, evaluations, artefacts, derived]

# ============================================================================ expand & write
BOOL4 = [{"value": "yes", "label": "Yes"}, {"value": "no", "label": "No"},
         {"value": "not_reported", "label": "Not reported"}, {"value": "not_applicable", "label": "Not applicable"}]
NR = {"value": "not_reported", "label": "Not reported"}
NA = {"value": "not_applicable", "label": "Not applicable"}
OTHER = {"value": "other", "label": "Other (specify)"}


def finalise(node, path, scope_path):
    """Attach paths, expand options, attach ratings."""
    if node["kind"] == "repeat":
        node["path"] = node["key"] + "[]"
        for c in node["children"]:
            finalise(c, node["path"] + "." + c["key"], node["path"])
        return
    node["path"] = path
    if node["kind"] == "group":
        for c in node["children"]:
            finalise(c, path + "." + c["key"], scope_path)
        if node.get("legacy_review_ids"):
            node["rating"] = [{k: RATINGS[r][k] for k in ("review_id", "n", "mean", "sd", "pct_4_5")} for r in node["legacy_review_ids"]]
        return
    t = node["answer_type"]
    if t == "BOOL4":
        node["options"] = BOOL4
    elif t in ("VOCAB-1", "VOCAB-N"):
        o = list(node["options"])
        if node.pop("allow_other", None):
            o.append(OTHER)
            node["allow_other"] = True
        if node.pop("add_not_reported", None):
            o.append(NR)
        if node.pop("add_not_applicable", None):
            o.append(NA)
        vals = [x["value"] for x in o]
        assert len(vals) == len(set(vals)), (path, vals)
        node["options"] = o
    elif t in ("INT", "NUM") and node.pop("add_not_applicable", None):
        node["also_allowed"] = ["not_reported", "not_applicable"]
    node.pop("add_not_reported", None)
    node.pop("add_not_applicable", None)
    if node.get("columns"):
        for c in node["columns"]:
            finalise(c, path + "[]." + c["key"], scope_path)
    if node.get("legacy_review_ids"):
        node["rating"] = [{k: RATINGS[r][k] for k in ("review_id", "n", "mean", "sd", "pct_4_5")} for r in node["legacy_review_ids"]]


for s in SECTIONS:
    finalise(s, s["key"], "")


def walk(node):
    yield node
    for c in node.get("children", []) + node.get("columns", []):
        yield from walk(c)


ALLQ = [n for s in SECTIONS for n in walk(s) if n["kind"] == "question"]

# ---- integrity checks ----
paths = [q["path"] for q in ALLQ]
assert len(paths) == len(set(paths)), "duplicate paths"
covered = {r for s in SECTIONS for n in walk(s) for r in n.get("legacy_review_ids", [])}
missing = sorted(set(RATINGS) - covered, key=lambda r: ("DOME".index(r[0]), int(r[1:].split(".")[0]), int(r.split(".")[1])))
assert not missing, f"review questions not mapped: {missing}"

question_set = {
    "name": "DOME 2.0 question set",
    "version": VERSION,
    "status": "Draft for DOME 2.0 working-group review",
    "date": "2026-12-09",
    "description": ("Recommendations for reporting machine learning in the life sciences across Data, Optimisation, Model and "
                    "Evaluation, revised after a structured review of 108 draft questions by 18 reviewers. Paradigm-neutral, "
                    "with a routing Profile, conditional sub-questions, and repeatable datasets, split schemes, model components, "
                    "evaluations and (variant A) released artefacts."),
    "conventions": {
        "answer_types": {
            "VOCAB-1": "Pick one from a fixed list (ontology-backed where possible).",
            "VOCAB-N": "Pick one or more from a fixed list.",
            "BOOL4": "Yes / No / Not reported / Not applicable.",
            "INT": "Whole number.", "NUM": "Number.",
            "TEXT-S": "Short free text (one line).", "TEXT-L": "Longer free text.",
            "URL-PID": "Persistent identifier (DOI, accession) or resolvable URL; PIDs preferred.",
            "SPDX-N": "One or more SPDX licence identifiers, or: inherited_from_source, not_stated, proprietary, other.",
            "DATE": "ISO 8601 date: YYYY, YYYY-MM or YYYY-MM-DD.",
            "TABLE": "A list of rows; each row has the listed columns.",
            "ID": "Identifier of a repeated item within this entry (D1, S1, C1, EV1, A1).",
            "REF / REF-N": "One / several IDs of other items in this entry.",
            "DERIVED": "Computed by the Registry; never asked.",
        },
        "not_reported_vs_not_applicable": ("'No', 'Not reported' and 'Not applicable' are different answers. Fixed lists include "
                                           "'Not reported'; 'Not applicable' is offered where a question can legitimately not apply."),
        "tiers": {"core": "Mean rating >= 4.25, or needed to route the questionnaire. Must be answered when shown.",
                  "recommended": "Mean rating 3.75-4.24. Should be answered when shown.",
                  "optional": "Mean rating 3.00-3.74, or added detail. Answer if available.",
                  "dropped / folded": "Mean rating < 3.00: removed, or kept only as an optional sub-field of another question."},
        "gates": ("A question with a 'gate' is shown only when its condition is true; when false it must be left empty or "
                  "'not_applicable'. Paths: '$.' = from the entry root, '@.' = within the current repeated item, "
                  "'^.' = within the current table row. Operators: eq, in, contains_any, not_contains_any, min_items; "
                  "combined with all / any."),
        "repeats": {"datasets[]": "per dataset", "splits[]": "per split scheme", "components[]": "per model component",
                    "evaluations[]": "per evaluation", "artefacts[]": "per released artefact (variant A only)"},
        "variants": {"A": "consolidated-artefacts: location / licence / access recorded once in artefacts[]",
                     "B": "per-section-availability: location / licence recorded inside each section's availability block"},
        "ratings": "Aggregate importance ratings from the review (1 = not needed, 5 = essential), attached for traceability.",
    },
    "summary": {},
    "sections": SECTIONS,
}
COLUMN_IDS = {id(c) for q in ALLQ for c in q.get("columns", [])}
TOPQ = [q for q in ALLQ if id(q) not in COLUMN_IDS and q["answer_type"] not in ("DERIVED", "ID")]


def in_variant(sec, q, v):
    vs = q.get("variants") or sec.get("variants")
    return vs is None or v in vs


def section_of(q):
    return next(s for s in SECTIONS if any(n is q for n in walk(s)))


def gated(q):
    if q.get("gate"):
        return True
    # inherited from an enclosing group
    for s in SECTIONS:
        stack = [(s, False)]
        while stack:
            n, g = stack.pop()
            g = g or bool(n.get("gate"))
            if n is q:
                return g
            for c in n.get("children", []):
                stack.append((c, g))
    return False


by_tier = {}
for q in TOPQ:
    by_tier[q["tier"]] = by_tier.get(q["tier"], 0) + 1
question_set["summary"] = {
    "questions": len(TOPQ),
    "questions_by_tier": by_tier,
    "questions_always_shown": sum(1 for q in TOPQ if not gated(q)),
    "questions_gated": sum(1 for q in TOPQ if gated(q)),
    "table_columns": len(COLUMN_IDS),
    "id_fields": sum(1 for q in ALLQ if q["answer_type"] == "ID"),
    "derived_fields": sum(1 for q in ALLQ if q["answer_type"] == "DERIVED"),
    "questions_in_variant_A": sum(1 for q in TOPQ if in_variant(section_of(q), q, "A")),
    "questions_in_variant_B": sum(1 for q in TOPQ if in_variant(section_of(q), q, "B")),
    "review_questions_mapped": len(covered),
}
json.dump(question_set, open(HERE / "dome2-question-set.json", "w"), indent=1, ensure_ascii=False)

# ---------------------------------------------------------------- CHANGELOG (review question -> new fields)
crosswalk = {}
for s in SECTIONS:
    for n in walk(s):
        for r in n.get("legacy_review_ids", []):
            crosswalk.setdefault(r, []).append(n)


def sort_key(r):
    return ("DOME".index(r[0]), int(r[1:].split(".")[0]), int(r.split(".")[1]))


lines = ["# DOME 2.0 question set — changes from the review set", "",
         f"Generated by `author_question_set.py` for question set **{VERSION}**. Each of the 108 questions reviewed in the "
         "Nov–Dec 2026 forms is mapped to the field(s) that now carry it, with the action taken and why. Ratings are aggregate "
         "means on a 1–5 scale (1 = not needed, 5 = essential); see `review_ratings_aggregate.json`.", "",
         "## Summary", "",
         f"- Questions in the new set: **{question_set['summary']['questions']}** (core {by_tier.get('core', 0)}, recommended "
         f"{by_tier.get('recommended', 0)}, optional {by_tier.get('optional', 0)}), plus {question_set['summary']['table_columns']} table "
         f"columns. Only **{question_set['summary']['questions_always_shown']}** are always shown; "
         f"{question_set['summary']['questions_gated']} appear only when their gate is true. Variant A uses "
         f"{question_set['summary']['questions_in_variant_A']}, variant B {question_set['summary']['questions_in_variant_B']}.",
         "- Many old questions became several precise fields (e.g. type vs format, total vs trainable parameters), and several were "
         "merged; the count is larger, but most new fields are conditional and only shown when they apply.",
         "- Dropped or replaced: E2.2 (metric representativeness, 2.10) → guideline followed; D4.6 (compare with published datasets) "
         "→ representativeness; M3.3 (energy, 2.91) folded into training compute as optional fields.",
         "- New structural features: routing Profile; repeatable datasets, split schemes, components, evaluations; pipeline links; "
         "two release layouts (A consolidated artefacts, B per section); derived flags.", "",
         "## Crosswalk", "", "| Review ID | Mean (n) | Review question | New field path(s) | Action | Tier | Reason |",
         "|---|---|---|---|---|---|---|"]
for r in sorted(crosswalk, key=sort_key):
    rt = RATINGS[r]
    nodes = crosswalk[r]
    main = next((n for n in nodes if n.get("reason") and n["legacy_review_ids"][0] == r and len(n["legacy_review_ids"]) == 1), None) \
        or next((n for n in nodes if n.get("reason") and n["legacy_review_ids"][0] == r), None) \
        or next((n for n in nodes if n.get("reason")), nodes[0])
    fpaths = "<br>".join(f"`{n['path']}`" + (f" ({'/'.join(n['variants'])})" if n.get("variants") else "") for n in nodes)
    lines.append(f"| {r} | {rt['mean']:.2f} ({rt['n']}) | {rt['question']} | {fpaths} | {main.get('change', 'kept')} | "
                 f"{main.get('tier', '—')} | {(main.get('reason') or '').replace('|', '/')} |")
lines += ["", "## New questions (not in the review set)", "", "| Path | Question | Tier | Reason |", "|---|---|---|---|"]
for q in ALLQ:
    if not q.get("legacy_review_ids") and q["answer_type"] not in ("ID",) and not q["path"].count("[]") > 1:
        lines.append(f"| `{q['path']}` | {q['question']} | {q['tier']} | {(q.get('reason') or '').replace('|', '/')} |")
open(HERE / "CHANGELOG_from_review_set.md", "w").write("\n".join(lines) + "\n")

print("questions:", question_set["summary"])
