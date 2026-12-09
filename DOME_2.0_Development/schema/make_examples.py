#!/usr/bin/env python3
"""Write a FICTIONAL, fully worked DOME 2.0 example entry for each variant.

Scenario (invented for illustration; identifiers are placeholders): a two-component pipeline that predicts whether an
enzyme is thermostable. C1 = a public protein language model used frozen to embed sequences; C2 = an MLP classifier
trained on those embeddings. Two datasets (training data reused from a public database; a new external test set),
one split scheme, two evaluations (internal held-out test, external test).

Usage: python3 make_examples.py   (run build_schema.py first)
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NR, NA = "not_reported", "not_applicable"


def merge(base, over):
    """Deep-merge `over` into a copy of `base`; lists in `over` replace lists in `base`."""
    out = copy.deepcopy(base)
    for k, v in over.items():
        assert k in out, f"unknown key {k}"
        if isinstance(v, dict) and isinstance(out[k], dict):
            out[k] = merge(out[k], v)
        else:
            out[k] = v
    return out


def item(template_list, over):
    return merge(template_list[0], over)


ZEN = "https://doi.org/10.5281/zenodo.0000000"   # placeholder DOI pattern used throughout (fictional)

PROFILE = {"paradigms": ["supervised", "transfer_fine_tuning"], "task_types": ["binary_classification"],
           "data_modalities": ["protein_sequence"], "foundation_model_use": "uses_existing", "multi_component": "yes"}


def datasets(T, variant):
    common_avail_B = variant == "B"
    d1 = item(T["datasets"], {
        "dataset_id": "D1",
        "identity": {"name": "ExampleThermo training set", "has_persistent_identifier": "yes",
                     "persistent_identifier": ZEN + "1", "version": "v1.2 (downloaded 2026-03-01)",
                     "roles": ["training", "validation_tuning", "internal_test"]},
        "provenance": {"origin": "reused_modified", "origin_reference": "https://doi.org/10.0000/example.thermodb",
                       "sources": [{"source_type": "public_database", "source_type_other": "", "name": "ExampleThermoDB",
                                    "version_or_release": "2026_01", "access_date": "2026-03-01",
                                    "pid_or_url": "https://example.org/thermodb"}],
                       "measurement_protocol": "partially_described",
                       "protocol_reference": "https://doi.org/10.0000/example.protocol"},
        "content": {"data_types": ["protein_sequence"], "data_formats": ["fasta", "csv_tsv"],
                    "data_point_unit": "protein_gene", "n_data_points": 12450, "is_hierarchical": "no", "hierarchy_levels": [],
                    "technical_variation": {"combines_sources": "no"},
                    "metadata_record": {"url": ZEN + "1/croissant.json", "standard": "croissant"}},
        "labels": {"target_types": ["categorical"], "label_status": "fully_labelled",
                   "label_sources": ["experimental_measurement", "database_annotation"],
                   "class_counts": [{"label_level": "", "class_name": "thermostable", "n": 4980},
                                    {"label_level": "", "class_name": "mesostable", "n": 7470}],
                   "class_balance_summary": "40% thermostable / 60% mesostable"},
        "human_data": {"human_subjects": "no"},
        "availability": {"release_status": "public_open", "stable_entry_ids": "yes"},
    })
    d2 = item(T["datasets"], {
        "dataset_id": "D2",
        "identity": {"name": "ExampleThermo external test set", "has_persistent_identifier": "yes",
                     "persistent_identifier": ZEN + "2", "version": "v1.0", "roles": ["external_test"]},
        "provenance": {"origin": "generated_in_study",
                       "sources": [{"source_type": "direct_measurement", "source_type_other": "", "name": "Differential scanning fluorimetry",
                                    "version_or_release": "", "access_date": None, "pid_or_url": ""}],
                       "measurement_protocol": "fully_described",
                       "protocol_reference": "https://doi.org/10.0000/example.dsf.protocol"},
        "content": {"data_types": ["protein_sequence"], "data_formats": ["fasta", "csv_tsv"],
                    "data_point_unit": "protein_gene", "n_data_points": 640, "is_hierarchical": "no", "hierarchy_levels": [],
                    "technical_variation": {"combines_sources": "yes", "covariates_recorded": ["batch_run", "instrument_scanner"]},
                    "metadata_record": {"url": "", "standard": None}},
        "labels": {"target_types": ["categorical"], "label_status": "fully_labelled",
                   "label_sources": ["experimental_measurement"],
                   "class_counts": [{"label_level": "", "class_name": "thermostable", "n": 250},
                                    {"label_level": "", "class_name": "mesostable", "n": 390}]},
        "human_data": {"human_subjects": "no"},
        "availability": {"release_status": "public_open", "stable_entry_ids": "yes"},
    })
    if common_avail_B:
        for d, n in ((d1, "1"), (d2, "2")):
            d["availability"]["data_locations"] = [{"pid_or_url": ZEN + n, "repository": "zenodo", "repository_other": "",
                                                    "version": d["identity"]["version"]}]
            d["availability"]["data_licences"] = ["CC-BY-4.0"]
    return [d1, d2]


def splits(T, variant):
    s1 = item(T["splits"], {
        "split_id": "S1", "datasets": ["D1"], "used_by_components": ["C2"],
        "design": {"design": ["fixed_train_val_test"],
                   "partition_sizes": [{"partition": "training", "partition_other": "", "dataset": "D1", "n": 8715},
                                       {"partition": "validation_tuning", "partition_other": "", "dataset": "D1", "n": 1245},
                                       {"partition": "test", "partition_other": "", "dataset": "D1", "n": 2490}],
                   "ratio_rationale": "70/10/20 of sequence clusters",
                   "tuning_independent_of_test": "separate_validation_set", "test_used_for_model_selection": "no",
                   "split_levels": ["sequence_similarity_cluster"], "strategy": ["grouped", "similarity_clustered"],
                   "distribution_comparison": {"compared": "compared_and_shown", "what_compared": ["labels_class_balance"],
                                               "how_compared": ["plot"], "outcome": "Class balance within 2% across partitions"}},
        "leakage": {"partitions_independent": "yes", "independence_check": "No pair across partitions above 30% identity",
                    "redundancy_methods": ["sequence_identity_clustering"], "redundancy_tool": "MMseqs2",
                    "similarity_metric": "sequence_identity", "similarity_threshold": 30, "n_removed": 0,
                    "upstream_overlap": "found_kept", "upstream_overlap_method": "MMseqs2 search of test sequences against UniRef50",
                    "temporal_leakage_controlled": NA, "confounding": "not_checked"},
        "availability": {"splits_released": "all_released"},
    })
    if variant == "B":
        s1["availability"]["splits_locations"] = [{"pid_or_url": ZEN + "1", "repository": "zenodo", "repository_other": "", "version": "v1.2"}]
        s1["availability"]["splits_licences"] = ["CC-BY-4.0"]
    return [s1]


def components(T, variant):
    c1 = item(T["components"], {
        "component_id": "C1", "name": "Protein language model embedder", "role": "feature_extractor",
        "inputs_from": ["D1", "D2"], "training_status": "pretrained_as_is",
        "optimisation": {
            "algorithm": {"classes": ["transformer"], "novelty": "established",
                          "software": [{"library": "fair-esm", "version": "2.0.0", "documentation_url": ""}]},
            "upstream": {"uses_upstream_outputs": "no", "upstream_models": [], "adaptation": ["linear_probe"],
                         "domain_similarity": "described_qualitatively",
                         "domain_similarity_method": "Both are natural protein sequences (UniRef-derived)"},
            "encoding": {"input_encoding": ["tokenisation"], "tokenisation": "Per-residue tokens", "preprocessing": ["none"]},
            "parameters": {"n_parameters_total": 650000000, "n_parameters_trainable": 0},
            "features": {"n_input_features": NA, "feature_selection_performed": "no"},
            "reproducibility": {"random_seeds": NA},
            "configuration": {"config_reported": "complete_in_paper"},
        },
        "model": {
            "explainability": {"interpretability_type": "black_box"},
            "output": {"output_types": ["embedding_representation"], "output_meaning": "1280-d mean-pooled sequence embedding",
                       "uncertainty_provided": "no"},
            "execution": {"inference": {"time_per_prediction": 0.2, "time_unit": "s", "hardware": "single_gpu",
                                        "hardware_model": "NVIDIA A100 40GB", "memory_gb": 8}, "training_compute": []},
            "availability": {"source_code": "full", "trained_model": "public", "model_formats": ["pytorch_checkpoint"],
                             "run_modes": ["package", "command_line_tool"], "environment_specification": "pinned_lock_file_requirements",
                             "environment_versions": "Python 3.11, PyTorch 2.3, CUDA 12.1", "intermediate_artefacts": "released"},
        },
    })
    c2 = item(T["components"], {
        "component_id": "C2", "name": "Thermostability MLP classifier", "role": "task_head",
        "inputs_from": ["C1", "D1"], "training_status": "trained_from_scratch",
        "optimisation": {
            "algorithm": {"classes": ["mlp"], "novelty": "established",
                          "software": [{"library": "PyTorch", "version": "2.3.0", "documentation_url": ""},
                                       {"library": "scikit-learn", "version": "1.5.0", "documentation_url": ""}]},
            "upstream": {"uses_upstream_outputs": "yes",
                         "upstream_models": [{"name": "ESM-2", "version_or_checkpoint": "esm2_t33_650M_UR50D",
                                              "pid_or_url": "https://github.com/facebookresearch/esm", "layer_used": "33 (final), mean-pooled",
                                              "embedding_dimension": 1280, "access": "open_weights", "api_identifier": "",
                                              "access_date": None}],
                         "adaptation": ["linear_probe"], "domain_similarity": "described_qualitatively",
                         "domain_similarity_method": "Protein sequences, same alphabet as pretraining corpus"},
            "encoding": {"input_encoding": ["pretrained_embedding"], "preprocessing": ["scaling_standardisation"],
                         "preprocessing_details": "Per-feature z-score", "fitted_on_training_only": "yes",
                         "fitted_on_what": "StandardScaler fitted on the S1 training partition"},
            "parameters": {"n_parameters_total": 164353, "n_parameters_trainable": 164353,
                           "hyperparameter_selection": ["random_search"]},
            "features": {"n_input_features": 1280, "feature_selection_performed": "no"},
            "fitting": {"fit_assessment": ["training_validation_curves", "train_vs_held_out_performance_gap"],
                        "regularisation": ["early_stopping", "dropout", "weight_decay_l1_l2"]},
            "reproducibility": {"random_seeds": "multiple_reported"},
            "configuration": {"config_reported": "full_config_file"},
        },
        "model": {
            "explainability": {"interpretability_type": "post_hoc", "explanation_scope": ["local"],
                               "explanation_methods": ["in_silico_mutagenesis_perturbation"],
                               "explanation_validation": ["known_biology"], "example_location": "Figure 4b"},
            "output": {"output_types": ["class_probability_score"], "output_meaning": "Probability that the enzyme is thermostable (Tm > 60 °C)",
                       "uncertainty_provided": "yes", "uncertainty_method": "ensemble_variance",
                       "uncertainty_calibration": "calibrated_and_assessed"},
            "execution": {"inference": {"time_per_prediction": 1, "time_unit": "ms", "hardware": "cpu_desktop_laptop",
                                        "hardware_model": "", "memory_gb": 1},
                          "training_compute": [{"processor_type": "gpu", "hardware_model": "NVIDIA A100 40GB", "n_devices": 1,
                                                "device_hours": 3.5}],
                          "energy": {"energy_kwh": 1.4, "co2e_kg": None, "estimation_method": "Device power x hours"}},
            "availability": {"source_code": "full", "trained_model": "public", "model_formats": ["safetensors"],
                             "run_modes": ["package", "command_line_tool", "container_docker"],
                             "documentation": ["usage_documentation", "example_test_data"],
                             "environment_specification": "pinned_lock_file_requirements",
                             "environment_versions": "Python 3.11, PyTorch 2.3, CUDA 12.1", "intermediate_artefacts": "released"},
        },
    })
    if variant == "B":
        for c in (c1, c2):
            av = c["model"]["availability"]
            av["code_locations"] = [{"pid_or_url": "https://github.com/example-org/thermo-plm", "repository": "github",
                                     "repository_other": "", "version": "v1.0.0"}]
            av["code_licences"] = ["MIT"]
            av["model_locations"] = [{"pid_or_url": ZEN + "3", "repository": "zenodo", "repository_other": "", "version": "v1.0.0"}]
            av["model_licences"] = ["MIT"] if c is c1 else ["CC-BY-4.0"]
            av["artefact_locations"] = [{"pid_or_url": ZEN + "4", "repository": "zenodo", "repository_other": "", "version": "v1.0.0"}]
            av["artefact_licences"] = ["CC-BY-4.0"]
        c2["optimisation"]["configuration"]["config_locations"] = [
            {"pid_or_url": "https://github.com/example-org/thermo-plm", "repository": "github", "repository_other": "", "version": "v1.0.0"}]
        c2["optimisation"]["configuration"]["config_licences"] = ["MIT"]
    return [c1, c2]


def evaluations(T, variant):
    common = {
        "measures": {"test_class_balance": "40/60", "failure_analysis": ["by_similarity_distance_to_training_data"],
                     "failure_analysis_criteria": "Test proteins binned by max identity to training set: <20%, 20-30%"},
        "comparison": {"published_comparison": "own_data", "comparison_fairness": "rerun_same_splits",
                       "benchmark_overlap_checked": "yes", "benchmarks": [],
                       "baselines": ["linear_logistic_regression", "one_hot_vs_learned_embedding"]},
        "confidence": {"metric_uncertainty": "confidence_intervals", "uncertainty_estimation": ["bootstrap"],
                       "superiority_claims": "tested_significant", "statistical_test": "Paired bootstrap test",
                       "multiple_comparison_correction": "applied", "n_independent_runs": 5,
                       "run_variation": ["initial_weights_seed"], "ground_truth_reliability": ["agreement_between_experimental_replicates"],
                       "limitations_stated": "yes", "limitations": "Only single-domain enzymes; Tm threshold is a simplification"},
        "availability": {"predictions_released": "public", "per_item_mapping": "yes", "fold_run_ids_included": "yes",
                         "evaluation_code_released": "yes", "single_script_reproduction": "yes"},
    }
    ev1 = item(T["evaluations"], merge(common, {}) | {
        "evaluation_id": "EV1", "components": ["C2"], "split": ["S1"], "datasets": ["D1"],
        "design": {"methods": ["held_out_test"], "performance_levels": ["sequence_similarity_cluster"],
                   "independent_unit": "Sequence cluster", "pretrained_setting": ["linear_probe"],
                   "representation_quality_evaluated": "no",
                   "invalid_outputs": {"assessed": NA, "safeguards": ["confidence_threshold"]}},
    })
    ev1["measures"]["metrics"] = [{"metric": "mcc", "metric_other": "", "value": 0.71, "dataset": "D1"},
                                  {"metric": "auroc", "metric_other": "", "value": 0.92, "dataset": "D1"}]
    ev2 = item(T["evaluations"], merge(common, {}) | {
        "evaluation_id": "EV2", "components": ["C2"], "split": [], "datasets": ["D2"],
        "design": {"methods": ["external_cohort", "orthogonal_assay"], "performance_levels": ["data_point"],
                   "pretrained_setting": ["linear_probe"], "representation_quality_evaluated": "no",
                   "invalid_outputs": {"assessed": NA, "safeguards": ["confidence_threshold"]}},
    })
    ev2["measures"]["metrics"] = [{"metric": "mcc", "metric_other": "", "value": 0.63, "dataset": "D2"},
                                  {"metric": "auroc", "metric_other": "", "value": 0.88, "dataset": "D2"}]
    for ev in (ev1, ev2):
        if variant == "B":
            ev["availability"]["evaluation_locations"] = [{"pid_or_url": ZEN + "5", "repository": "zenodo",
                                                           "repository_other": "", "version": "v1.0.0"}]
            ev["availability"]["evaluation_licences"] = ["CC-BY-4.0"]
    return [ev1, ev2]


def artefacts(T):
    def a(i, typ, refs, url, repo, lic, access="public_open"):
        return item(T["artefacts"], {"artefact_id": f"A{i}", "artefact_type": typ, "refers_to": refs, "access": access,
                                     "locations": [{"pid_or_url": url, "repository": repo, "repository_other": ""}],
                                     "version": "v1.0.0", "licences": lic})
    return [a(1, "dataset", ["D1", "S1"], ZEN + "1", "zenodo", ["CC-BY-4.0"]),
            a(2, "dataset", ["D2"], ZEN + "2", "zenodo", ["CC-BY-4.0"]),
            a(3, "training_code", ["C1", "C2"], "https://github.com/example-org/thermo-plm", "github", ["MIT"]),
            a(4, "trained_model", ["C2"], ZEN + "3", "zenodo", ["CC-BY-4.0"]),
            a(5, "intermediate", ["C1"], ZEN + "4", "zenodo", ["CC-BY-4.0"]),
            a(6, "predictions", ["EV1", "EV2"], ZEN + "5", "zenodo", ["CC-BY-4.0"]),
            a(7, "configuration", ["C2"], "https://github.com/example-org/thermo-plm", "github", ["MIT"])]


def main():
    for v, folder in (("A", "consolidated-artefacts"), ("B", "per-section-availability")):
        T = json.load(open(HERE / folder / "dome2-entry-template.json"))
        ex = merge(T, {"profile": PROFILE})
        ex["datasets"] = datasets(T, v)
        ex["splits"] = splits(T, v)
        ex["components"] = components(T, v)
        ex["evaluations"] = evaluations(T, v)
        if v == "A":
            ex["artefacts"] = artefacts(T)
        ex = {"_comment": "FICTIONAL example for illustration only. Dataset names, DOIs and URLs are placeholders.", **ex}
        json.dump(ex, open(HERE / folder / "dome2-entry-example.json", "w"), indent=1, ensure_ascii=False)
        print("wrote", folder)


if __name__ == "__main__":
    main()
