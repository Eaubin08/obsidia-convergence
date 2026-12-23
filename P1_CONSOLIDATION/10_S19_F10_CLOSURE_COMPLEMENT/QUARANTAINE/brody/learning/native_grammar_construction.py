
"""Native Brody consumer for historical F10 grammar construction."""

from copy import deepcopy
import hashlib
import json


def _hold(reason):

    return {
        "schema": "BRODY_NATIVE_GRAMMAR_CONSTRUCTION_V1",
        "status": "HOLD",
        "reason": reason,
        "verified_fact": False,
        "memory_write": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


def consume_native_grammar_construction(request):

    if not isinstance(request, dict):
        return _hold("NATIVE_REQUEST_REQUIRED")

    operation = request.get("operation")

    contracts = {
        "PROFILES": set(),

        "CONFIGURATIONS": {
            "profile", "limit",
        },

        "MUTATIONS": {
            "config",
        },

        "PAIRWISE": {
            "seed",
            "budget_seconds",
            "budget_mib",
        },

        "REALIZE": {
            "config", "seed", "case_id",
        },

        "CORPUS_INTEGRITY": {
            "rows",
        },
    }
    contracts["X45R_INDEPENDENT_CONSTRUCT"]={"language","seed","family","depth","count","series","max_attempts"}
    contracts["X42_X44_LOCAL_CONTRACTS"]={"language","seed","depth","count"}
    contracts["X26_INDEPENDENT_CONSTRUCT"]={"language","seed","family","depth","count","series"}
    contracts["X36_DEPENDENCY_GRAPH"]={"families","language","seed","topology","clause_families","observe"}
    contracts["X36_MATRIX_CONTEXT"]={"families","language","series"}
    contracts["X36_MATRIX_BOUND_CROSS"]={"families","language","seed","topology","clause_families"}
    contracts["X36_EXPLICIT_CROSS"]={"language","families","seed","topology","clause_families"}
    contracts["X36_ORDERED_PRODUCT"]={"language","depth","seed","topology","offset","limit"}
    contracts["X36_CROSS_CONTRACTS"]={"language","depth","seed","count","series","evaluate"}

    contracts["X31_ISOLATED_ABLATION"] = {"family", "seed", "count", "series", "version"}

    contracts["STABILIZED_PAIRED_DIFFERENTIAL"] = {"configurations"}

    contracts["AST_SURFACE_ORACLE_RECONCILE"] = {
        "language", "seed", "family", "depth",
        "count", "series", "version",
    }

    contracts["STABILIZED_METHOD_RECONCILE"] = {
        "family", "language", "seed",
        "series", "count", "version",
    }

    contracts["X38_ROLE_EVALUATE"] = {"language", "clauses"}

    contracts.update({
        "X37_COMPILE_CONTRACTS": {
            "family", "language", "seed",
            "count", "series", "version",
        },
        "X39_COPULAR_REALIZE": {
            "language", "seed", "aspect",
            "number", "negative", "question",
        },
    })

    contracts.update({
        "X23_SUBORDINATION_TEMPLATES": set(),

        "X23_SUBORDINATION_PAIR": {
            "language",
            "matrix_id",
            "subordinate_id",
            "connector",
            "series",
            "evaluate",
        },
    })

    contracts.update({
        "X21_ORACLE_CONTRACTS": set(),

        "X21_MULTIDIMENSIONAL_EVALUATE": {
            "language", "seed", "family", "depth",
            "series", "count", "version",
        },
    })

    contracts.update({
        "NATIVE_CELL_CONTRACTS": {
            "version",
        },
        "NATIVE_CELL_CONSTRUCT": {
            "family", "language", "seed",
            "series", "count", "version",
        },
        "NATIVE_DEPTH_COMPOSE": {
            "depth", "language", "seed",
            "series", "count", "version",
        },
    })

    contracts["X19_X20_EVALUATE"] = {
        "family", "language", "seed", "count",
    }
    contracts["X20_RELATION_METRICS"] = {"tp", "fp", "fn"}

    contracts.update({
        "AST_FIRST_FAMILIES": set(),

        "DOUBLE_SPAN_CONSTRUCT": {
            "family", "index",
        },

        "AST_FIRST_CONSTRUCT": {
            "family", "language", "seed",
            "version", "count",
        },

        "AST_CROSS_COMPOSE": {
            "language", "seed", "count",
            "version",
        },
    })

    contracts.update({
        "COMPOSITION_FAMILIES": set(),
        "X11C_CONSTRUCT": {
            "seed", "count_per_family",
        },
        "X12C_CONSTRUCT": {
            "seed", "per_family",
        },
        "X13_COMPOSE": {
            "per_family_language",
        },
    })


    contracts.update({
        "X46_FAMILY_CONTRACTS": set(),
        "X47_INDEPENDENT_ORACLE": {"row"},
        "X47_V2_LOCAL_EVALUATION": {
            "row", "analysis",
        },
        "X48_SOURCE_BOUND_EVALUATION": {
            "row", "analysis",
        },
    })


    contracts["X45R_X48_AUTOMATIC_EVALUATION"] = {
        "language", "seed", "family",
        "depth", "count", "series",
        "max_attempts",
    }


    contracts.update({
        "X49_MORPHOLOGICAL_RULES": {
            "language", "slots",
        },
        "X49_COMPOSE_CONSTRAINTS": {
            "language", "slots",
            "expected", "candidate_budget",
        },
    })


    contracts.update({
        "X49_SOURCE_CANDIDATES": {
            "language", "source_text",
            "source_text_sha256", "analysis",
            "role", "source_span",
        },
        "X49_NOMINAL_MORPHOLOGY": {
            "oracle", "source_text",
            "analysis", "candidate_budget",
        },
    })


    contracts["X45R_X49_AUTOMATIC_EVALUATION"] = {
        "language",
        "seed",
        "family",
        "depth",
        "count",
        "series",
        "max_attempts",
        "candidate_budget",
    }


    contracts.update({
        "X58_LEMMA_EVIDENCE": {
            "language", "expected", "candidates",
            "analysis", "head_span",
        },
        "X58_TIME_ASPECT_EVIDENCE": {
            "feature", "chain",
        },
    })


    contracts.update({
        'X50_FINITE_SUBJECT_ANCHOR': {'analysis', 'np_span', 'predicate_span'},
        'X50_NOMINAL_CONTEXT': {'language', 'slots'},
        'X50_JOINT_MORPHOLOGY': {'analysis', 'expected', 'language', 'nominal_slots', 'np_span', 'predicate_span', 'source_text'},
        'X50_COPULAR_SURFACE': {'feature', 'language', 'text'},
    })


    contracts.update({
        'X51_TRANSFORMATION_EVALUATE': {'contract_id'},
        'X52_RELATIONAL_SIDECAR': {'context', 'language', 'text'},
        'X53_BOUNDED_RELATIONAL_EVALUATE': {'row'},
        'X53_HELD_PROPERTIES': {'contract_id'},
    })

    contracts.update({'X54_SEGMENTATION_TRACE': {'text','language'}, 'X57_PASSIVE_DIAGNOSTICS': {'text','language','feature'}})

    contracts.update({'X58_PREDICATE_RECONCILIATION': {'row'}, 'X59_SOURCE_BOUND_ADVISORY': {'text', 'language'}})


    contracts.update({
        'X60_REALIZE_RELATION': {'aspect', 'gender', 'is_pronominal', 'language', 'mood', 'number', 'obj', 'person', 'polarity', 'subject', 'tense', 'verb_lemma'},
        'X60_REALIZE_CLAUSE_TREE': {'language', 'tree'},
        'X60_ANALYZE_LEXICAL_TEXT': {'include_senses', 'language', 'text'},
    })


    contracts["X60_UNIFIED_LINGUISTIC_PIPELINE"] = {
        "text",
        "language",
        "row",
        "context",
        "include_senses",
        "candidate_budget",
    }


    contracts.update({
        'X60_WHOLE_MESSAGE_CORRECTION': {'language', 'text'},
        'X60_CORRECTION_CANDIDATES': {'candidate_budget', 'language', 'text'},
    })


    contracts["X58_FAMILY_RECONCILIATION"] = {
        "row", "run_advisory"
    }


    contracts.update({
        'X62_INDEPENDENT_CLAUSE_BOUNDS': {'text', 'tree'},
        'X62_INDEPENDENT_ROLE_REFERENCE': {'features', 'text', 'tree'},
        'X62_RELATIONAL_PROJECTION_EVALUATE': {'family', 'features', 'text', 'tree'},
        'X62_INDEPENDENT_GENERATION_REFERENCE': {'features', 'text', 'tree'},
        'X62_LEXICAL_REFERENCE_EVALUATE': {'include_senses', 'language', 'text'},
    })


    contracts.update({
        'X62_COMPLETE_GENERATION': {'language', 'tree'},
        'X62_GENERATION_CONTRACT_EVALUATE': {'evaluate_projection', 'features', 'text', 'tree'},
        'X62_BLOCKED_CONTRACT_REQUIREMENTS': {'evidence', 'family'},
    })


    contracts.update({
        'X63_NATIVE_EVIDENCE_PROBE': {'row'},
        'X64_REMEDIATION_TICKET': {'probe', 'row'},
        'X65_CROSSED_ORACLE_COMPILE': {'geometry', 'row'},
        'X65_CROSSED_FACT_EVALUATE': {'geometry', 'row'},
    })


    contracts.update({
        'X65_INDEPENDENT_GEOMETRY': {'row'},
        'X65_AUTOMATIC_ORACLE_COMPILE': {'row'},
        'X65_AUTOMATIC_FACT_EVALUATE': {'row'},
    })


    contracts.update({
        'X66_TEMPORAL_HOST_DOMAINS': {'hosts'},
        'X66_COORDINATION_GROUPINGS': {'language', 'text'},
        'X66_WRITTEN_SCOPE_EVALUATE': {'connectors', 'geometry', 'language', 'text', 'topology'},
        'X67_ANTECEDENT_CANDIDATES': {'language', 'text'},
        'X67_VOICE_ALTERNATIVES': {'language', 'text'},
        'X68_CONTEXTUAL_ANTECEDENTS': {'current_text', 'inventory_complete', 'language', 'scope_id', 'turns'},
        'X68_INDEPENDENT_CONTRACT_EVALUATE': {'case'},
    })


    contracts.update({
        'X67_EXTENDED_CROSSED_ORACLE': {'row', 'geometry'},
        'X67_EXTENDED_CROSSED_EVALUATE': {'row', 'geometry'},
    })


    contracts.update({
        'X69_COMPLETE_CROSSED_ORACLE': {'row'},
        'X69_COMPLETE_CROSSED_EVALUATE': {'row'},
        'X70_NOMINAL_BRANCH_COMPILE': {'row'},
        'X70_NOMINAL_BRANCH_EVALUATE': {'row'},
        'X71_STRUCTURAL_DIVERSITY': {'cohort', 'language', 'rows', 'scope'},
        'X72_EXTENDED_REALIZATION': {'language', 'tree'},
        'X72_GRAMMATICAL_OBSERVATION': {'language', 'text'},
        'X72_ISOLATED_ROUNDTRIP': {'language', 'realization_request', 'text'},
        'X72_EXPERIENCE_CANDIDATE': {'candidate_fix', 'component_versions', 'first_demonstrated_cause', 'language', 'measured_result', 'observation_original', 'observed_error', 'retest_result', 'rule_or_mechanism'},
    })


    contracts.update({
        'X71_INDEPENDENT_CONTEXT_SCENE': {'language', 'mode', 'seed'},
        'X71_CONTEXT_SCENE_EVALUATE': {'language', 'mode', 'seed'},
        'X71_GRAMMATICAL_PLAN_SIGNATURE': {'tree'},
    })


    contracts.update({
        'X73_MULTIWORD_REFERENCE': {'language', 'limit', 'offset'},
        'X74_SOURCE_LINEAGE': {'filename'},
        'X75_GRAMMATICAL_EXPERIENCE': {'attested_lemma', 'attested_pos', 'corpus_source_id', 'language', 'observed_error', 'rule_id', 'source_text', 'target_surface'},
        'X75_EXPERIENCE_ATTESTATION': {'record'},
        'X75_EXPERIENCE_CONSULTATION': {'experiences', 'language', 'text'},
        'X76_EXPANDED_NOMINAL_CONSTRUCTION': {'gender', 'language', 'nouns', 'number'},
        'X76_EXPERIENCE_TRANSFER': {'experiences', 'language', 'text'},
    })


    contracts.update({
        'X77_STRUCTURAL_TRANSITION': {'after', 'before'},
        'X78_FIRST_DIVERGENCE': {'after', 'before'},
        'X79_CORRECTION_ADMISSIBILITY': {'contract', 'language', 'text'},
        'X80_FRESH_CORRECTION_CONTRACTS': {'excluded_texts', 'language', 'limit', 'seed', 'series'},
    })


    contracts.update({
        'X81_DIVERSITY_DIMENSIONS': {'crossed', 'rows'},
        'X82_RELATIONAL_COMPOSITION': {'language', 'minimum_relations', 'text'},
        'X84_CLAUSE_FORGE': {'count', 'language', 'negative', 'passive', 'seed'},
        'X85_RESIDUAL_EXTRACTION': {'rows'},
        'X86_BATCH_RELATIONAL_EVALUATION': {'rows'},
        'X88_TOPOLOGICAL_SIGNATURE': {'language', 'text'},
        'X88_HARD_CONTRACT_FORGE': {'axis', 'case_class', 'index', 'language', 'seed'},
        'X88_HARD_CONTRACT_EVALUATION': {'row'},
        'X89_FRESH_CONTRACT_FORGE': {'axis', 'case_class', 'count', 'excluded_texts', 'language', 'seed', 'start_index'},
    })


    contracts.update({
        'X82_METAMORPHIC_COMPARISON': {'expectation', 'language', 'original', 'transformed'},
        'X82_DIRECT_OBJECT_CONTRACT': {'exact', 'expected_objects', 'language', 'text'},
        'X83_ADVERSARIAL_FORGE': {'axis', 'count', 'depth', 'excluded_texts', 'language', 'seed'},
        'X87_RESUMABLE_BATCH': {'cursor', 'limit', 'rows'},
        'X88_TOPOLOGICAL_NOVELTY': {'language', 'prior_edges', 'prior_topologies', 'text'},
        'X89_FOUR_CLASS_EVALUATION': {'row'},
        'X89_CONTRACT_BATCH_EVALUATION': {'rows'},
    })


    contracts.update({
        'X92_EXPERIENCE_RETRIEVAL': {'keywords', 'language', 'ledger', 'mode', 'objective', 'raw_details', 'summary', 'symptom', 'target'},
        'X93_GENERIC_EXPERIENCE_BASE': set(),
        'X93_AST_PRECONDITIONS': {'record', 'source', 'target'},
        'X95_GENERIC_EXPERIENCE_BASE': {'phase'},
        'X95_MECHANISM_SELECTION': {'experiences', 'keywords', 'language', 'objective', 'raw_details', 'source', 'summary', 'symptom', 'target'},
        'X95_NATIVE_TRANSFORMATION': {'record', 'source', 'target'},
        'X95_MECHANISM_COMPOSITION': {'experiences', 'source', 'target'},
    })


    contracts.update({
        'X91_ERROR_CONTEXT': {'attempt', 'case_report', 'target'},
        'X91_REPAIR_REQUEST': {'case_reports', 'target'},
        'X91_SEMANTIC_OPERATION': {'case_report', 'source'},
        'X91_REPAIR_PROPOSAL': {'case_report', 'source'},
        'X98_SIGMA_EVIDENCE': {'case', 'observation'},
    })


    contracts.update({
        'X91_NATIVE_DELTA': {'case_report'},
        'X91_NATIVE_PLAN': {'case_report'},
        'X91_NATIVE_REPAIR_PIPELINE': {'case_report'},
    })


    contracts.update({
        'X96_CAUSAL_CONTROL_INVENTORY': set(),
        'X96_CAUSAL_SUMMARY': {'label', 'rows'},
        'X97_PROBE_INVENTORY': set(),
        'X97_PROBE_CANDIDATES': {'budget', 'language', 'source', 'symptoms', 'target'},
        'X98_OBSERVATION_SCORING': {'case', 'observation'},
        'X98_PAIRED_COMPARISON': {'after', 'before', 'case'},
        'X99_AUTONOMY_METRICS': {'cpu_s', 'label', 'peak_kb', 'rows', 'wall_s'},
        'X96_X99_ABLATION_COMPARISON': {'configurations'},
    })


    contracts.update({
        'X96_INTERVENTION_PLAN': {'budget', 'language', 'source', 'symptoms', 'target'},
        'X97_DISCOVERY_SESSION': {'budget', 'language', 'source', 'symptoms', 'target'},
        'X98_EXPERIMENT_CONTRACT': {'counterexample_cases', 'discovery_cases', 'regression_cases', 'transfer_cases'},
        'X99_LEARNING_EVIDENCE': {'configurations', 'experiment'},
    })


    contracts.update({
        'X100_METHOD_SIGNATURE': {'transformation'},
        'X100_FIRST_FAULT': {'case', 'observation'},
        'X101_EDUCATION_INVENTORY': set(),
        'X101_LESSON_CONSULTATION': {'executable_only', 'family', 'language', 'lesson_id'},
        'X107_STRUCTURAL_PROBE_SCORING': {'cases', 'observations'},
    })


    contracts.update({
        'X102_NEGATIVE_EXPERIENCE': {'candidate_sha256', 'evidence', 'failure_kind', 'language', 'mechanism_id', 'reference_sha256', 'source_sha256', 'symptom', 'target'},
        'X102_NEGATIVE_MEMORY_FILTER': {'language', 'mechanism_id', 'records', 'reference_sha256', 'source_sha256', 'symptom', 'target'},
        'X102_METHOD_REVISION': {'source', 'target'},
        'X103_METHOD_STABILIZATION': {'source', 'target'},
        'X103_STABILIZATION_METRICS': {'after', 'before', 'metric_profile'},
        'X104_CONTINUOUS_LEARNING_STEP': {'budget', 'experiences', 'language', 'negative_experiences', 'reference_sha256', 'source', 'symptom', 'target'},
    })


    contracts.update({
        'X105_PROGRESSIVE_WAVE': {'excluded_texts', 'phase', 'wave_index'},
        'X105_SUPERVISOR_INITIALIZE': {'method_inventory_sha256', 'reference_inventory_sha256', 'session_id', 'source_sha256', 'stagnation_limit', 'wave_budget'},
        'X105_CHECKPOINT_SEAL': {'state'},
        'X105_CHECKPOINT_RESTORE': {'checkpoint', 'expected_method_inventory_sha256', 'expected_reference_inventory_sha256', 'expected_source_sha256'},
        'X106_STRUCTURAL_NOVELTY': {'observation', 'state', 'surface'},
        'X106_LEARNING_WAVE': {'cases', 'observations', 'scores', 'state'},
        'X106_STRATEGY_ROTATION': {'cluster_key', 'reason', 'state'},
    })


    contracts.update({
        'X107_RELATIVE_HYPOTHESIS_INVENTORY': set(),
        'X107_RELATIVE_TRANSFORMATION': {'mechanism', 'source'},
        'X108_METHOD_INTERNALIZATION': {'expected_experience_sha256', 'experience', 'source'},
        'X108_TRANSFER_METRICS': {'configurations'},
        'X108_DELAYED_RELOAD_CONTRACT': {'candidate_sha256', 'delayed_cases', 'experience', 'source_sha256', 'transfer_cases'},
    })


    contracts.update({
        'X109_X116_METHOD_INVENTORY': {'include_controls', 'language'},
        'X109_X116_METHOD_TRANSFORMATION': {'control_only', 'method_id', 'source'},
        'X114_LESSON_COMPILATION': {'cluster', 'text'},
        'X114_COMPILED_TRANSFORMATION': {'english_source', 'french_source', 'lessons'},
        'X116_LEARNING_STEP_RECORD': {'record'},
        'X109_X117_INDEPENDENT_SCORING': {'cases', 'milestone', 'observations'},
    })


    contracts.update({
        'X115_GENERALIZED_METHOD_MEMORY': {'method_id'},
        'X116_PROCEDURAL_METHOD_MEMORY': {'method_id'},
        'X116_METHOD_COMPATIBILITY': {'method_ids'},
        'X117_TRAJECTORY_INITIALIZE': {'session_id', 'use_cost_memory', 'use_memory'},
        'X117_TRAJECTORY_RANKING': {'case', 'state'},
        'X117_EXPERIENCE_REVISION': {'case', 'cost_ms', 'method_id', 'note', 'observation_sha256', 'passed', 'reference_sha256', 'state'},
        'X112_NATIVE_BEFORE_QWEN': {'allow_teacher', 'case', 'native_attempts'},
    })


    contracts.update({
        'X117_THERMO_OBSERVATION': {'answer_text', 'memory_hits', 'mismatch_score', 'session_id', 'sigma_pressure', 'truth_score'},
        'X117_SIGMA_STRUCTURAL_SIGNAL': {'case', 'contradictions', 'method_id', 'method_version', 'mismatch_score', 'observation', 'provenance', 'relevant_experiences', 'truth_score', 'unknowns'},
        'X117_SIGMA_GUARD_REVIEW': {'expected_signal_sha256', 'signal'},
        'X117_WORLD_IMAGE_HYPOTHESIS': {'antecedent_node', 'family', 'hypothesis_id', 'missing_nodes', 'proposed_edges', 'rel_verb_node'},
        'X117_MULTIDIMENSIONAL_MEMORY': set(),
        'X117_B6_PROCEDURAL_PROJECTION': {'method_id'},
        'X117_CAUSAL_ADMISSIBILITY': {'baseline_pass', 'candidate_pass', 'method_id', 'regressions', 'target_family'},
    })


    contracts.update({
        'X117_GOVERNANCE_REVIEW': {'candidate', 'sigma_signal', 'source'},
        'X117_THERMO_TRAJECTORY_RANKING': {'case', 'state'},
        'X117_NATIVE_TRAJECTORY_CONSTRUCTION': {'language', 'method_id', 'source'},
        'X117_GOVERNED_LEARNING_CYCLE': {'candidate_budget', 'case', 'negative_experiences', 'source', 'state', 'use_thermo'},
        'X117_METHOD_LIFECYCLE_RECORD': {'applicability_domain', 'method_id', 'parent_method_ids', 'preconditions', 'provenance', 'rollback_source_sha256', 'source', 'supersedes_method_id', 'version'},
    })


    contracts.update({
        'X120_PROCEDURAL_REGISTRY': {'method_id'},
        'X120_PASSIVE_SCOPE_COMPOSITION': {'graph', 'language'},
        'X120_PASSIVE_SCOPE_DERIVATION': {'graph', 'language'},
        'X120_MULTIMODAL_WORKING_STATE': {'memory_items', 'query', 'session_history', 'spatial_edges', 'telemetry'},
        'X120_BOUND_RELATIVE_METRIC': {'entity_a', 'entity_b', 'expected_frame', 'expected_unit', 'maximum_time_delta', 'minimum_quality', 'observations'},
    })


    contracts.update({
        'X120_R25_AGENT_PROJECTION': {'graph', 'passive_evidence', 'text'},
        'X120_R26_CONTEXT_ADAPTATION': {'graph', 'passive_evidence', 'text'},
        'X120_R25_R29_PROCEDURAL_CHAIN': {'graph', 'passive_evidence', 'text'},
        'X120_SESSION_CHECKPOINT': {'snapshot'},
        'X120_SESSION_RELOAD': {'checkpoint', 'expected_session_id'},
    })


    contracts.update({
        'X125_NATIVE_EXACT_ARITHMETIC': {'query'},
        'X125_NATIVE_PRE_TURN_JOIN': {'arguments'},
        'X125_NATIVE_POST_TURN_JOIN': {'arguments'},
        'X125_NATIVE_FINAL_SENSE': {'calibration_context', 'memory_refs', 'symbolic_context'},
    })


    contracts.update({
        'X129_TYPED_EXPERIENCE_SELECTION': {'request', 'source'},
        'X129_TYPED_METHOD_CONSTRUCTION': {'request', 'source'},
        'X129_FRACTAL_LINK_FILTER': {'candidate_links', 'evidence_records'},
        'X129_FRACTAL_CONTEXT_PROJECTION': {'active_entity', 'candidate_links', 'evidence_records', 'max_depth', 'node_budget'},
    })


    contracts.update({
        'X129_FRACTAL_TREE_ACTIVATION': {'active_entity', 'base_activations', 'candidate_links', 'evidence_records', 'max_depth', 'memory_gain', 'node_budget', 'tree_bindings'},
        'X129_FRACTAL_COGNITIVE_CONTEXT': {'active_entity', 'base_activations', 'candidate_links', 'evidence_records', 'max_depth', 'memory_gain', 'node_budget', 'theta', 'tree_bindings'},
        'X129_MEMORY_INFLUENCED_PRE_TURN': {'active_entity', 'base_activations', 'candidate_links', 'cognitive_packet', 'evidence_records', 'language', 'max_depth', 'memory_gain', 'node_budget', 'os_trad_ir', 'theta', 'tree_bindings', 'user_message'},
    })


    contracts.update({
        'X106_HISTORICAL_EXPERIENCE_RELOAD': {'include_teacher'},
        'X106_EXECUTABLE_EXPERIENCE_MEMORY': {'include_teacher'},
        'X130_EXPERIENCE_DRIVEN_SELECTION': {'include_teacher', 'request', 'source'},
        'X130_EXPERIENCE_DRIVEN_CONSTRUCTION': {'include_teacher', 'request', 'source'},
        'X130_PROCEDURAL_MEMORY_DISPATCH': {'graph', 'include_teacher', 'passive_evidence', 'request', 'source'},
    })


    contracts.update({
        'X137_PERSISTED_MEMORY_RELOAD': {'milestone'},
        'X137_PERSISTED_PROCEDURAL_DISPATCH': {'graph', 'memory_enabled', 'milestone', 'passive_evidence', 'text'},
        'X137_NATIVE_MEMORY_CONTEXT': {'limit', 'memory_required', 'query', 'session_id'},
        'X137_MEMORY_CONTINUITY_CONTEXT': {'include_teacher', 'limit', 'memory_required', 'milestone', 'query', 'session_id'},
    })


    contracts.update({
        'X144_NATIVE_PHONETIC_PROJECTION': {'extraction', 'language', 'text'},
        'X144_NATIVE_SEMANTIC_CLOSURE': {'language', 'text'},
        'X144_NATIVE_SEMANTIC_IR': {'language', 'text'},
    })


    contracts.update({
        'X144_FREEDICT_NATIVE_EXTRACTION': {'corpus_path'},
        'X144_NATIVE_PHONETIC_ROUNDTRIP': {'candidate_budget', 'corpus_path', 'language', 'lemma'},
        'X144_NATIVE_EVENT_SEMANTIC_CHAIN': {'language', 'text'},
    })

    # SCI-01/03/04/05 bounded native operations.
    contracts.update({
        'SCI_CELL_PAGE': {'count', 'version', 'cell_ids', 'seed'},
        'SCI_X117_RANKING_ABLATION': {'state', 'case'},
        'SCI_UCR22_SOURCE_BINDINGS': set(),
    })

    if not isinstance(operation, str):
        return _hold("OPERATION_REQUIRED")

    if operation not in contracts:
        return _hold("UNKNOWN_CONSTRUCTION_OPERATION")

    try:

        encoded = json.dumps(
            request,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if len(encoded) > 2000000:
            return _hold("CONSTRUCTION_INPUT_TOO_LARGE")

        inputs = {
            k: deepcopy(v)
            for k, v in request.items()
            if k != "operation"
        }

        if set(inputs) - contracts[operation]:
            return _hold("UNKNOWN_CONSTRUCTION_INPUT")

        from brody.linguistic.f10_foundations.native_forge import (
            construction as native,
        )

        operations = {
            "PROFILES":
                native.describe_native_profiles,

            "CONFIGURATIONS":
                native.native_compatible_configurations,

            "MUTATIONS":
                native.native_config_mutations,

            "PAIRWISE":
                native.native_pairwise_construction,

            "REALIZE":
                native.realize_native_structure,

            "CORPUS_INTEGRITY":
                native.verify_generated_corpus,
        }
        from brody.linguistic.f10_foundations.native_forge.x45r_independence import x45r_independent_construct
        operations["X45R_INDEPENDENT_CONSTRUCT"]=x45r_independent_construct
        from brody.linguistic.f10_foundations.native_forge.x42_x44_local import evaluate_local_contracts
        operations["X42_X44_LOCAL_CONTRACTS"]=evaluate_local_contracts
        from brody.linguistic.f10_foundations.native_forge.independent_construction import independent_construct
        operations["X26_INDEPENDENT_CONSTRUCT"]=independent_construct
        from brody.linguistic.f10_foundations.native_forge.dependency_graph import dependency_graph
        operations["X36_DEPENDENCY_GRAPH"]=dependency_graph
        from brody.linguistic.f10_foundations.native_forge.matrix_interactions import matrix_context, constrained_cross
        operations["X36_MATRIX_CONTEXT"]=matrix_context
        operations["X36_MATRIX_BOUND_CROSS"]=constrained_cross
        from brody.linguistic.f10_foundations.native_forge.explicit_products import explicit_cross, ordered_product
        operations["X36_EXPLICIT_CROSS"]=explicit_cross
        operations["X36_ORDERED_PRODUCT"]=ordered_product
        from brody.linguistic.f10_foundations.native_forge.crossed_contracts import crossed_contracts
        operations["X36_CROSS_CONTRACTS"]=crossed_contracts

        from brody.linguistic.f10_foundations.native_forge.isolated_ablation import run_isolated_ablation
        operations["X31_ISOLATED_ABLATION"] = run_isolated_ablation

        from brody.linguistic.f10_foundations.native_forge.paired_differential import compare_paired_configurations
        operations["STABILIZED_PAIRED_DIFFERENTIAL"] = compare_paired_configurations

        from brody.linguistic.f10_foundations.native_forge.ast_surface_reconciliation import (
            reconcile_ast_surface_oracle,
        )

        operations["AST_SURFACE_ORACLE_RECONCILE"] = (
            reconcile_ast_surface_oracle
        )

        from brody.linguistic.f10_foundations.native_forge.stabilized_method import (
            reconcile_stabilized_contracts,
        )

        operations["STABILIZED_METHOD_RECONCILE"] = (
            reconcile_stabilized_contracts
        )

        from brody.linguistic.f10_foundations.native_forge.x38_roles_native import evaluate_roles
        operations["X38_ROLE_EVALUATE"] = evaluate_roles

        from brody.linguistic.f10_foundations.native_forge import (
            structural_contracts as native_contracts,
        )

        operations.update({
            "X37_COMPILE_CONTRACTS":
                native_contracts.compile_structural_contracts,

            "X39_COPULAR_REALIZE":
                native_contracts.native_copular_realization,
        })

        from brody.linguistic.f10_foundations.native_forge import (
            subordination_transformation as native_subordination,
        )

        operations.update({
            "X23_SUBORDINATION_TEMPLATES":
                native_subordination.describe_subordination_templates,

            "X23_SUBORDINATION_PAIR":
                native_subordination.native_subordination_pair,
        })

        from brody.linguistic.f10_foundations.native_forge import (
            multidimensional_evaluation as native_x21_evaluation,
        )

        operations.update({
            "X21_ORACLE_CONTRACTS":
                native_x21_evaluation.describe_multidimensional_contracts,

            "X21_MULTIDIMENSIONAL_EVALUATE":
                native_x21_evaluation.evaluate_combinatorial_construction,
        })

        from brody.linguistic.f10_foundations.native_forge import (
            combinatorial_construction as native_combinations,
        )

        operations.update({
            "NATIVE_CELL_CONTRACTS":
                native_combinations.describe_native_cell_contracts,

            "NATIVE_CELL_CONSTRUCT":
                native_combinations.native_cell_construction,

            "NATIVE_DEPTH_COMPOSE":
                native_combinations.native_depth_composition,
        })

        from brody.linguistic.f10_foundations.native_forge.relation_evaluation import (
            evaluate_native_relations,
        )

        operations["X19_X20_EVALUATE"] = evaluate_native_relations
        operations["X20_RELATION_METRICS"] = _native_x20_relation_metrics

        from brody.linguistic.f10_foundations.native_forge import (
            ast_first as native_ast_first,
        )

        operations.update({
            "AST_FIRST_FAMILIES":
                native_ast_first.describe_ast_first_families,

            "DOUBLE_SPAN_CONSTRUCT":
                native_ast_first.native_double_span_construction,

            "AST_FIRST_CONSTRUCT":
                native_ast_first.native_ast_first_construction,

            "AST_CROSS_COMPOSE":
                native_ast_first.native_ast_cross_composition,
        })

        from brody.linguistic.f10_foundations.native_forge import (
            composition as native_composition,
        )

        operations.update({
            "COMPOSITION_FAMILIES":
                native_composition.describe_composition_families,

            "X11C_CONSTRUCT":
                native_composition.native_x11c_construction,

            "X12C_CONSTRUCT":
                native_composition.native_x12c_construction,

            "X13_COMPOSE":
                native_composition.native_x13_composition,
        })


        if operation in {
            "X46_FAMILY_CONTRACTS",
            "X47_INDEPENDENT_ORACLE",
            "X47_V2_LOCAL_EVALUATION",
            "X48_SOURCE_BOUND_EVALUATION",
        }:
            from brody.linguistic.f10_foundations.native_forge.x46_x48_scientific import scientific_bridge

            operations.update({
                "X46_FAMILY_CONTRACTS":
                    scientific_bridge.x46_family_contracts,
                "X47_INDEPENDENT_ORACLE":
                    scientific_bridge.x47_independent_oracle,
                "X47_V2_LOCAL_EVALUATION":
                    scientific_bridge.x47_v2_local_evaluation,
                "X48_SOURCE_BOUND_EVALUATION":
                    scientific_bridge.x48_source_bound_evaluation,
            })


        if operation == "X45R_X48_AUTOMATIC_EVALUATION":
            from brody.linguistic.f10_foundations.native_forge.x46_x48_scientific.automatic_chain import x45r_x48_automatic_evaluation

            operations[
                "X45R_X48_AUTOMATIC_EVALUATION"
            ] = x45r_x48_automatic_evaluation


        if operation in {
            "X49_MORPHOLOGICAL_RULES",
            "X49_COMPOSE_CONSTRAINTS",
        }:
            from brody.linguistic.f10_foundations.native_forge.x49_morphology import native_bridge as x49

            operations.update({
                "X49_MORPHOLOGICAL_RULES":
                    x49.x49_morphological_rules,
                "X49_COMPOSE_CONSTRAINTS":
                    x49.x49_compose_constraints,
            })


        if operation in {
            "X49_SOURCE_CANDIDATES",
            "X49_NOMINAL_MORPHOLOGY",
        }:
            from brody.linguistic.f10_foundations.native_forge.x49_morphology import source_bound_morphology as x49source

            operations.update({
                "X49_SOURCE_CANDIDATES":
                    x49source.x49_source_candidates,
                "X49_NOMINAL_MORPHOLOGY":
                    x49source.x49_nominal_morphology,
            })


        if operation == "X45R_X49_AUTOMATIC_EVALUATION":

            from brody.linguistic.f10_foundations.native_forge.x49_morphology.automatic_morphology import x45r_x49_automatic_evaluation

            operations[
                "X45R_X49_AUTOMATIC_EVALUATION"
            ] = x45r_x49_automatic_evaluation


        if operation in {
            "X58_LEMMA_EVIDENCE",
            "X58_TIME_ASPECT_EVIDENCE",
        }:
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific import x58_native_bridge

            operations.update({
                "X58_LEMMA_EVIDENCE":
                    x58_native_bridge.x58_lemma_evidence,
                "X58_TIME_ASPECT_EVIDENCE":
                    x58_native_bridge.x58_time_aspect_evidence,
            })


        if operation in ('X50_FINITE_SUBJECT_ANCHOR', 'X50_NOMINAL_CONTEXT', 'X50_JOINT_MORPHOLOGY', 'X50_COPULAR_SURFACE'):
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific import x50_native_bridge
            operations.update({
                'X50_FINITE_SUBJECT_ANCHOR': x50_native_bridge.x50_finite_subject_anchor,
                'X50_NOMINAL_CONTEXT': x50_native_bridge.x50_nominal_context,
                'X50_JOINT_MORPHOLOGY': x50_native_bridge.x50_joint_morphology,
                'X50_COPULAR_SURFACE': x50_native_bridge.x50_copular_surface,
            })


        if operation in ('X51_TRANSFORMATION_EVALUATE', 'X52_RELATIONAL_SIDECAR', 'X53_BOUNDED_RELATIONAL_EVALUATE', 'X53_HELD_PROPERTIES'):
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific import x51_x53_native_bridge
            operations.update({
                'X51_TRANSFORMATION_EVALUATE': x51_x53_native_bridge.x51_transformation_evaluate,
                'X52_RELATIONAL_SIDECAR': x51_x53_native_bridge.x52_relational_sidecar,
                'X53_BOUNDED_RELATIONAL_EVALUATE': x51_x53_native_bridge.x53_bounded_relational_evaluate,
                'X53_HELD_PROPERTIES': x51_x53_native_bridge.x53_held_properties,
            })

        if operation in ('X54_SEGMENTATION_TRACE', 'X57_PASSIVE_DIAGNOSTICS'):
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific import x54_x57_native_bridge as b5457
            operations.update({'X54_SEGMENTATION_TRACE': b5457.x54_segmentation_trace, 'X57_PASSIVE_DIAGNOSTICS': b5457.x57_passive_diagnostics})

        if operation in ('X58_PREDICATE_RECONCILIATION', 'X59_SOURCE_BOUND_ADVISORY'):
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific import x58_x59_native_bridge as b5859
            operations.update({'X58_PREDICATE_RECONCILIATION': b5859.x58_predicate_reconciliation, 'X59_SOURCE_BOUND_ADVISORY': b5859.x59_source_bound_advisory})


        if operation in ('X60_REALIZE_RELATION', 'X60_REALIZE_CLAUSE_TREE', 'X60_ANALYZE_LEXICAL_TEXT'):
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific.x60_native import native_bridge as x60
            operations.update({
                'X60_REALIZE_RELATION': x60.x60_realize_relation,
                'X60_REALIZE_CLAUSE_TREE': x60.x60_realize_clause_tree,
                'X60_ANALYZE_LEXICAL_TEXT': x60.x60_analyze_lexical_text,
            })


        if operation == "X60_UNIFIED_LINGUISTIC_PIPELINE":

            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific.unified_runtime import x60_unified_linguistic_pipeline

            operations[
                "X60_UNIFIED_LINGUISTIC_PIPELINE"
            ] = x60_unified_linguistic_pipeline


        if operation in ('X60_WHOLE_MESSAGE_CORRECTION', 'X60_CORRECTION_CANDIDATES'):
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific import x60_correction_runtime
            operations.update({
                'X60_WHOLE_MESSAGE_CORRECTION': x60_correction_runtime.x60_whole_message_correction,
                'X60_CORRECTION_CANDIDATES': x60_correction_runtime.x60_correction_candidates,
            })


        if operation == "X58_FAMILY_RECONCILIATION":
            from brody.linguistic.f10_foundations.native_forge.x50_x60_scientific.x58_family_runtime import x58_family_reconciliation
            operations["X58_FAMILY_RECONCILIATION"] = x58_family_reconciliation


        if operation in ('X62_INDEPENDENT_CLAUSE_BOUNDS', 'X62_INDEPENDENT_ROLE_REFERENCE', 'X62_RELATIONAL_PROJECTION_EVALUATE', 'X62_INDEPENDENT_GENERATION_REFERENCE', 'X62_LEXICAL_REFERENCE_EVALUATE'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x62_native_bridge
            operations.update({
                'X62_INDEPENDENT_CLAUSE_BOUNDS': x62_native_bridge.x62_independent_clause_bounds,
                'X62_INDEPENDENT_ROLE_REFERENCE': x62_native_bridge.x62_independent_role_reference,
                'X62_RELATIONAL_PROJECTION_EVALUATE': x62_native_bridge.x62_relational_projection_evaluate,
                'X62_INDEPENDENT_GENERATION_REFERENCE': x62_native_bridge.x62_independent_generation_reference,
                'X62_LEXICAL_REFERENCE_EVALUATE': x62_native_bridge.x62_lexical_reference_evaluate,
            })


        if operation in ('X62_COMPLETE_GENERATION', 'X62_GENERATION_CONTRACT_EVALUATE', 'X62_BLOCKED_CONTRACT_REQUIREMENTS'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x62_complete_runtime
            operations.update({
                'X62_COMPLETE_GENERATION': x62_complete_runtime.x62_complete_generation,
                'X62_GENERATION_CONTRACT_EVALUATE': x62_complete_runtime.x62_generation_contract_evaluate,
                'X62_BLOCKED_CONTRACT_REQUIREMENTS': x62_complete_runtime.x62_blocked_contract_requirements,
            })


        if operation in ('X63_NATIVE_EVIDENCE_PROBE', 'X64_REMEDIATION_TICKET', 'X65_CROSSED_ORACLE_COMPILE', 'X65_CROSSED_FACT_EVALUATE'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x63_x65_native_bridge
            operations.update({
                'X63_NATIVE_EVIDENCE_PROBE': x63_x65_native_bridge.x63_native_evidence_probe,
                'X64_REMEDIATION_TICKET': x63_x65_native_bridge.x64_remediation_ticket,
                'X65_CROSSED_ORACLE_COMPILE': x63_x65_native_bridge.x65_crossed_oracle_compile,
                'X65_CROSSED_FACT_EVALUATE': x63_x65_native_bridge.x65_crossed_fact_evaluate,
            })


        if operation in ('X65_INDEPENDENT_GEOMETRY', 'X65_AUTOMATIC_ORACLE_COMPILE', 'X65_AUTOMATIC_FACT_EVALUATE'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x65_geometry_runtime
            operations.update({
                'X65_INDEPENDENT_GEOMETRY': x65_geometry_runtime.x65_independent_geometry,
                'X65_AUTOMATIC_ORACLE_COMPILE': x65_geometry_runtime.x65_automatic_oracle_compile,
                'X65_AUTOMATIC_FACT_EVALUATE': x65_geometry_runtime.x65_automatic_fact_evaluate,
            })


        if operation in ('X66_TEMPORAL_HOST_DOMAINS', 'X66_COORDINATION_GROUPINGS', 'X66_WRITTEN_SCOPE_EVALUATE', 'X67_ANTECEDENT_CANDIDATES', 'X67_VOICE_ALTERNATIVES', 'X68_CONTEXTUAL_ANTECEDENTS', 'X68_INDEPENDENT_CONTRACT_EVALUATE'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x66_x68_native_bridge
            operations.update({
                'X66_TEMPORAL_HOST_DOMAINS': x66_x68_native_bridge.x66_temporal_host_domains,
                'X66_COORDINATION_GROUPINGS': x66_x68_native_bridge.x66_coordination_groupings,
                'X66_WRITTEN_SCOPE_EVALUATE': x66_x68_native_bridge.x66_written_scope_evaluate,
                'X67_ANTECEDENT_CANDIDATES': x66_x68_native_bridge.x67_antecedent_candidates,
                'X67_VOICE_ALTERNATIVES': x66_x68_native_bridge.x67_voice_alternatives,
                'X68_CONTEXTUAL_ANTECEDENTS': x66_x68_native_bridge.x68_contextual_antecedents,
                'X68_INDEPENDENT_CONTRACT_EVALUATE': x66_x68_native_bridge.x68_independent_contract_evaluate,
            })


        if operation in ('X67_EXTENDED_CROSSED_ORACLE', 'X67_EXTENDED_CROSSED_EVALUATE'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x67_extended_runtime
            operations.update({
                'X67_EXTENDED_CROSSED_ORACLE': x67_extended_runtime.x67_extended_crossed_oracle,
                'X67_EXTENDED_CROSSED_EVALUATE': x67_extended_runtime.x67_extended_crossed_evaluate,
            })


        if operation in ('X69_COMPLETE_CROSSED_ORACLE', 'X69_COMPLETE_CROSSED_EVALUATE', 'X70_NOMINAL_BRANCH_COMPILE', 'X70_NOMINAL_BRANCH_EVALUATE', 'X71_STRUCTURAL_DIVERSITY', 'X72_EXTENDED_REALIZATION', 'X72_GRAMMATICAL_OBSERVATION', 'X72_ISOLATED_ROUNDTRIP', 'X72_EXPERIENCE_CANDIDATE'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x69_x72_native_runtime
            operations.update({
                'X69_COMPLETE_CROSSED_ORACLE': x69_x72_native_runtime.x69_complete_crossed_oracle,
                'X69_COMPLETE_CROSSED_EVALUATE': x69_x72_native_runtime.x69_complete_crossed_evaluate,
                'X70_NOMINAL_BRANCH_COMPILE': x69_x72_native_runtime.x70_nominal_branch_compile,
                'X70_NOMINAL_BRANCH_EVALUATE': x69_x72_native_runtime.x70_nominal_branch_evaluate,
                'X71_STRUCTURAL_DIVERSITY': x69_x72_native_runtime.x71_structural_diversity,
                'X72_EXTENDED_REALIZATION': x69_x72_native_runtime.x72_extended_realization,
                'X72_GRAMMATICAL_OBSERVATION': x69_x72_native_runtime.x72_grammatical_observation,
                'X72_ISOLATED_ROUNDTRIP': x69_x72_native_runtime.x72_isolated_roundtrip,
                'X72_EXPERIENCE_CANDIDATE': x69_x72_native_runtime.x72_experience_candidate,
            })


        if operation in ('X71_INDEPENDENT_CONTEXT_SCENE', 'X71_CONTEXT_SCENE_EVALUATE', 'X71_GRAMMATICAL_PLAN_SIGNATURE'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x71_scene_runtime
            operations.update({
                'X71_INDEPENDENT_CONTEXT_SCENE': x71_scene_runtime.x71_independent_context_scene,
                'X71_CONTEXT_SCENE_EVALUATE': x71_scene_runtime.x71_context_scene_evaluate,
                'X71_GRAMMATICAL_PLAN_SIGNATURE': x71_scene_runtime.x71_grammatical_plan_signature,
            })


        if operation in ('X73_MULTIWORD_REFERENCE', 'X74_SOURCE_LINEAGE', 'X75_GRAMMATICAL_EXPERIENCE', 'X75_EXPERIENCE_ATTESTATION', 'X75_EXPERIENCE_CONSULTATION', 'X76_EXPANDED_NOMINAL_CONSTRUCTION', 'X76_EXPERIENCE_TRANSFER'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x73_x76_native_runtime
            operations.update({
                'X73_MULTIWORD_REFERENCE': x73_x76_native_runtime.x73_multiword_reference,
                'X74_SOURCE_LINEAGE': x73_x76_native_runtime.x74_source_lineage,
                'X75_GRAMMATICAL_EXPERIENCE': x73_x76_native_runtime.x75_grammatical_experience,
                'X75_EXPERIENCE_ATTESTATION': x73_x76_native_runtime.x75_experience_attestation,
                'X75_EXPERIENCE_CONSULTATION': x73_x76_native_runtime.x75_experience_consultation,
                'X76_EXPANDED_NOMINAL_CONSTRUCTION': x73_x76_native_runtime.x76_expanded_nominal_construction,
                'X76_EXPERIENCE_TRANSFER': x73_x76_native_runtime.x76_experience_transfer,
            })


        if operation in ('X77_STRUCTURAL_TRANSITION', 'X78_FIRST_DIVERGENCE', 'X79_CORRECTION_ADMISSIBILITY', 'X80_FRESH_CORRECTION_CONTRACTS'):
            from brody.linguistic.f10_foundations.native_forge.x61_x80_scientific import x77_x80_native_runtime
            operations.update({
                'X77_STRUCTURAL_TRANSITION': x77_x80_native_runtime.x77_structural_transition,
                'X78_FIRST_DIVERGENCE': x77_x80_native_runtime.x78_first_divergence,
                'X79_CORRECTION_ADMISSIBILITY': x77_x80_native_runtime.x79_correction_admissibility,
                'X80_FRESH_CORRECTION_CONTRACTS': x77_x80_native_runtime.x80_fresh_correction_contracts,
            })


        if operation in ('X81_DIVERSITY_DIMENSIONS', 'X82_RELATIONAL_COMPOSITION', 'X84_CLAUSE_FORGE', 'X85_RESIDUAL_EXTRACTION', 'X86_BATCH_RELATIONAL_EVALUATION', 'X88_TOPOLOGICAL_SIGNATURE', 'X88_HARD_CONTRACT_FORGE', 'X88_HARD_CONTRACT_EVALUATION', 'X89_FRESH_CONTRACT_FORGE'):
            from brody.linguistic.f10_foundations.native_forge.x81_x89_scientific import x81_x89_native_runtime
            operations.update({
                'X81_DIVERSITY_DIMENSIONS': x81_x89_native_runtime.x81_diversity_dimensions,
                'X82_RELATIONAL_COMPOSITION': x81_x89_native_runtime.x82_relational_composition,
                'X84_CLAUSE_FORGE': x81_x89_native_runtime.x84_clause_forge,
                'X85_RESIDUAL_EXTRACTION': x81_x89_native_runtime.x85_residual_extraction,
                'X86_BATCH_RELATIONAL_EVALUATION': x81_x89_native_runtime.x86_batch_relational_evaluation,
                'X88_TOPOLOGICAL_SIGNATURE': x81_x89_native_runtime.x88_topological_signature,
                'X88_HARD_CONTRACT_FORGE': x81_x89_native_runtime.x88_hard_contract_forge,
                'X88_HARD_CONTRACT_EVALUATION': x81_x89_native_runtime.x88_hard_contract_evaluation,
                'X89_FRESH_CONTRACT_FORGE': x81_x89_native_runtime.x89_fresh_contract_forge,
            })


        if operation in ('X82_METAMORPHIC_COMPARISON', 'X82_DIRECT_OBJECT_CONTRACT', 'X83_ADVERSARIAL_FORGE', 'X87_RESUMABLE_BATCH', 'X88_TOPOLOGICAL_NOVELTY', 'X89_FOUR_CLASS_EVALUATION', 'X89_CONTRACT_BATCH_EVALUATION'):
            from brody.linguistic.f10_foundations.native_forge.x81_x89_scientific import x82_x89_complementary_runtime
            operations.update({
                'X82_METAMORPHIC_COMPARISON': x82_x89_complementary_runtime.x82_metamorphic_comparison,
                'X82_DIRECT_OBJECT_CONTRACT': x82_x89_complementary_runtime.x82_direct_object_contract,
                'X83_ADVERSARIAL_FORGE': x82_x89_complementary_runtime.x83_adversarial_forge,
                'X87_RESUMABLE_BATCH': x82_x89_complementary_runtime.x87_resumable_batch,
                'X88_TOPOLOGICAL_NOVELTY': x82_x89_complementary_runtime.x88_topological_novelty,
                'X89_FOUR_CLASS_EVALUATION': x82_x89_complementary_runtime.x89_four_class_evaluation,
                'X89_CONTRACT_BATCH_EVALUATION': x82_x89_complementary_runtime.x89_contract_batch_evaluation,
            })


        if operation in ('X92_EXPERIENCE_RETRIEVAL', 'X93_GENERIC_EXPERIENCE_BASE', 'X93_AST_PRECONDITIONS', 'X95_GENERIC_EXPERIENCE_BASE', 'X95_MECHANISM_SELECTION', 'X95_NATIVE_TRANSFORMATION', 'X95_MECHANISM_COMPOSITION'):
            from brody.linguistic.f10_foundations.native_forge.x90_x99_learning import x92_x95_native_runtime
            operations.update({
                'X92_EXPERIENCE_RETRIEVAL': x92_x95_native_runtime.x92_experience_retrieval,
                'X93_GENERIC_EXPERIENCE_BASE': x92_x95_native_runtime.x93_generic_experience_base,
                'X93_AST_PRECONDITIONS': x92_x95_native_runtime.x93_ast_preconditions,
                'X95_GENERIC_EXPERIENCE_BASE': x92_x95_native_runtime.x95_generic_experience_base,
                'X95_MECHANISM_SELECTION': x92_x95_native_runtime.x95_mechanism_selection,
                'X95_NATIVE_TRANSFORMATION': x92_x95_native_runtime.x95_native_transformation,
                'X95_MECHANISM_COMPOSITION': x92_x95_native_runtime.x95_mechanism_composition,
            })


        if operation in ('X91_ERROR_CONTEXT', 'X91_REPAIR_REQUEST', 'X91_SEMANTIC_OPERATION', 'X91_REPAIR_PROPOSAL', 'X98_SIGMA_EVIDENCE'):
            from brody.linguistic.f10_foundations.native_forge.x90_x99_learning import x91_x98_native_bridge
            operations.update({
                'X91_ERROR_CONTEXT': x91_x98_native_bridge.x91_error_context,
                'X91_REPAIR_REQUEST': x91_x98_native_bridge.x91_repair_request,
                'X91_SEMANTIC_OPERATION': x91_x98_native_bridge.x91_semantic_operation,
                'X91_REPAIR_PROPOSAL': x91_x98_native_bridge.x91_repair_proposal,
                'X98_SIGMA_EVIDENCE': x91_x98_native_bridge.x98_sigma_evidence,
            })


        if operation in ('X91_NATIVE_DELTA', 'X91_NATIVE_PLAN', 'X91_NATIVE_REPAIR_PIPELINE'):
            from brody.linguistic.f10_foundations.native_forge.x90_x99_learning import x91_native_compiler_pipeline
            operations.update({
                'X91_NATIVE_DELTA': x91_native_compiler_pipeline.x91_native_delta,
                'X91_NATIVE_PLAN': x91_native_compiler_pipeline.x91_native_plan,
                'X91_NATIVE_REPAIR_PIPELINE': x91_native_compiler_pipeline.x91_native_repair_pipeline,
            })


        if operation in ('X96_CAUSAL_CONTROL_INVENTORY', 'X96_CAUSAL_SUMMARY', 'X97_PROBE_INVENTORY', 'X97_PROBE_CANDIDATES', 'X98_OBSERVATION_SCORING', 'X98_PAIRED_COMPARISON', 'X99_AUTONOMY_METRICS', 'X96_X99_ABLATION_COMPARISON'):
            from brody.linguistic.f10_foundations.native_forge.x90_x99_learning import x96_x99_native_runtime
            operations.update({
                'X96_CAUSAL_CONTROL_INVENTORY': x96_x99_native_runtime.x96_causal_control_inventory,
                'X96_CAUSAL_SUMMARY': x96_x99_native_runtime.x96_causal_summary,
                'X97_PROBE_INVENTORY': x96_x99_native_runtime.x97_probe_inventory,
                'X97_PROBE_CANDIDATES': x96_x99_native_runtime.x97_probe_candidates,
                'X98_OBSERVATION_SCORING': x96_x99_native_runtime.x98_observation_scoring,
                'X98_PAIRED_COMPARISON': x96_x99_native_runtime.x98_paired_comparison,
                'X99_AUTONOMY_METRICS': x96_x99_native_runtime.x99_autonomy_metrics,
                'X96_X99_ABLATION_COMPARISON': x96_x99_native_runtime.x96_x99_ablation_comparison,
            })


        if operation in ('X96_INTERVENTION_PLAN', 'X97_DISCOVERY_SESSION', 'X98_EXPERIMENT_CONTRACT', 'X99_LEARNING_EVIDENCE'):
            from brody.linguistic.f10_foundations.native_forge.x90_x99_learning import x96_x99_causal_orchestration
            operations.update({
                'X96_INTERVENTION_PLAN': x96_x99_causal_orchestration.x96_intervention_plan,
                'X97_DISCOVERY_SESSION': x96_x99_causal_orchestration.x97_discovery_session,
                'X98_EXPERIMENT_CONTRACT': x96_x99_causal_orchestration.x98_experiment_contract,
                'X99_LEARNING_EVIDENCE': x96_x99_causal_orchestration.x99_learning_evidence,
            })


        if operation in ('X100_METHOD_SIGNATURE', 'X100_FIRST_FAULT', 'X101_EDUCATION_INVENTORY', 'X101_LESSON_CONSULTATION', 'X107_STRUCTURAL_PROBE_SCORING'):
            from brody.linguistic.f10_foundations.native_forge.x100_x108_learning import x100_x107_education_runtime
            operations.update({
                'X100_METHOD_SIGNATURE': x100_x107_education_runtime.x100_method_signature,
                'X100_FIRST_FAULT': x100_x107_education_runtime.x100_first_fault,
                'X101_EDUCATION_INVENTORY': x100_x107_education_runtime.x101_education_inventory,
                'X101_LESSON_CONSULTATION': x100_x107_education_runtime.x101_lesson_consultation,
                'X107_STRUCTURAL_PROBE_SCORING': x100_x107_education_runtime.x107_structural_probe_scoring,
            })


        if operation in ('X102_NEGATIVE_EXPERIENCE', 'X102_NEGATIVE_MEMORY_FILTER', 'X102_METHOD_REVISION', 'X103_METHOD_STABILIZATION', 'X103_STABILIZATION_METRICS', 'X104_CONTINUOUS_LEARNING_STEP'):
            from brody.linguistic.f10_foundations.native_forge.x100_x108_learning import x102_x104_learning_runtime
            operations.update({
                'X102_NEGATIVE_EXPERIENCE': x102_x104_learning_runtime.x102_negative_experience,
                'X102_NEGATIVE_MEMORY_FILTER': x102_x104_learning_runtime.x102_negative_memory_filter,
                'X102_METHOD_REVISION': x102_x104_learning_runtime.x102_method_revision,
                'X103_METHOD_STABILIZATION': x102_x104_learning_runtime.x103_method_stabilization,
                'X103_STABILIZATION_METRICS': x102_x104_learning_runtime.x103_stabilization_metrics,
                'X104_CONTINUOUS_LEARNING_STEP': x102_x104_learning_runtime.x104_continuous_learning_step,
            })


        if operation in ('X105_PROGRESSIVE_WAVE', 'X105_SUPERVISOR_INITIALIZE', 'X105_CHECKPOINT_SEAL', 'X105_CHECKPOINT_RESTORE', 'X106_STRUCTURAL_NOVELTY', 'X106_LEARNING_WAVE', 'X106_STRATEGY_ROTATION'):
            from brody.linguistic.f10_foundations.native_forge.x100_x108_learning import x105_x106_supervision_runtime
            operations.update({
                'X105_PROGRESSIVE_WAVE': x105_x106_supervision_runtime.x105_progressive_wave,
                'X105_SUPERVISOR_INITIALIZE': x105_x106_supervision_runtime.x105_supervisor_initialize,
                'X105_CHECKPOINT_SEAL': x105_x106_supervision_runtime.x105_checkpoint_seal,
                'X105_CHECKPOINT_RESTORE': x105_x106_supervision_runtime.x105_checkpoint_restore,
                'X106_STRUCTURAL_NOVELTY': x105_x106_supervision_runtime.x106_structural_novelty,
                'X106_LEARNING_WAVE': x105_x106_supervision_runtime.x106_learning_wave,
                'X106_STRATEGY_ROTATION': x105_x106_supervision_runtime.x106_strategy_rotation,
            })


        if operation in ('X107_RELATIVE_HYPOTHESIS_INVENTORY', 'X107_RELATIVE_TRANSFORMATION', 'X108_METHOD_INTERNALIZATION', 'X108_TRANSFER_METRICS', 'X108_DELAYED_RELOAD_CONTRACT'):
            from brody.linguistic.f10_foundations.native_forge.x100_x108_learning import x107_x108_internalization_runtime
            operations.update({
                'X107_RELATIVE_HYPOTHESIS_INVENTORY': x107_x108_internalization_runtime.x107_relative_hypothesis_inventory,
                'X107_RELATIVE_TRANSFORMATION': x107_x108_internalization_runtime.x107_relative_transformation,
                'X108_METHOD_INTERNALIZATION': x107_x108_internalization_runtime.x108_method_internalization,
                'X108_TRANSFER_METRICS': x107_x108_internalization_runtime.x108_transfer_metrics,
                'X108_DELAYED_RELOAD_CONTRACT': x107_x108_internalization_runtime.x108_delayed_reload_contract,
            })


        if operation in ('X109_X116_METHOD_INVENTORY', 'X109_X116_METHOD_TRANSFORMATION', 'X114_LESSON_COMPILATION', 'X114_COMPILED_TRANSFORMATION', 'X116_LEARNING_STEP_RECORD', 'X109_X117_INDEPENDENT_SCORING'):
            from brody.linguistic.f10_foundations.native_forge.x109_x117_learning import x109_x117_advanced_runtime
            operations.update({
                'X109_X116_METHOD_INVENTORY': x109_x117_advanced_runtime.x109_x116_method_inventory,
                'X109_X116_METHOD_TRANSFORMATION': x109_x117_advanced_runtime.x109_x116_method_transformation,
                'X114_LESSON_COMPILATION': x109_x117_advanced_runtime.x114_lesson_compilation,
                'X114_COMPILED_TRANSFORMATION': x109_x117_advanced_runtime.x114_compiled_transformation,
                'X116_LEARNING_STEP_RECORD': x109_x117_advanced_runtime.x116_learning_step_record,
                'X109_X117_INDEPENDENT_SCORING': x109_x117_advanced_runtime.x109_x117_independent_scoring,
            })


        if operation in ('X115_GENERALIZED_METHOD_MEMORY', 'X116_PROCEDURAL_METHOD_MEMORY', 'X116_METHOD_COMPATIBILITY', 'X117_TRAJECTORY_INITIALIZE', 'X117_TRAJECTORY_RANKING', 'X117_EXPERIENCE_REVISION', 'X112_NATIVE_BEFORE_QWEN'):
            from brody.linguistic.f10_foundations.native_forge.x109_x117_learning import x115_x117_routing_runtime
            operations.update({
                'X115_GENERALIZED_METHOD_MEMORY': x115_x117_routing_runtime.x115_generalized_method_memory,
                'X116_PROCEDURAL_METHOD_MEMORY': x115_x117_routing_runtime.x116_procedural_method_memory,
                'X116_METHOD_COMPATIBILITY': x115_x117_routing_runtime.x116_method_compatibility,
                'X117_TRAJECTORY_INITIALIZE': x115_x117_routing_runtime.x117_trajectory_initialize,
                'X117_TRAJECTORY_RANKING': x115_x117_routing_runtime.x117_trajectory_ranking,
                'X117_EXPERIENCE_REVISION': x115_x117_routing_runtime.x117_experience_revision,
                'X112_NATIVE_BEFORE_QWEN': x115_x117_routing_runtime.x112_native_before_qwen,
            })


        if operation in ('X117_THERMO_OBSERVATION', 'X117_SIGMA_STRUCTURAL_SIGNAL', 'X117_SIGMA_GUARD_REVIEW', 'X117_WORLD_IMAGE_HYPOTHESIS', 'X117_MULTIDIMENSIONAL_MEMORY', 'X117_B6_PROCEDURAL_PROJECTION', 'X117_CAUSAL_ADMISSIBILITY'):
            from brody.linguistic.f10_foundations.native_forge.x109_x117_learning import x117_cognitive_organs_runtime
            operations.update({
                'X117_THERMO_OBSERVATION': x117_cognitive_organs_runtime.x117_thermo_observation,
                'X117_SIGMA_STRUCTURAL_SIGNAL': x117_cognitive_organs_runtime.x117_sigma_structural_signal,
                'X117_SIGMA_GUARD_REVIEW': x117_cognitive_organs_runtime.x117_sigma_guard_review,
                'X117_WORLD_IMAGE_HYPOTHESIS': x117_cognitive_organs_runtime.x117_world_image_hypothesis,
                'X117_MULTIDIMENSIONAL_MEMORY': x117_cognitive_organs_runtime.x117_multidimensional_memory,
                'X117_B6_PROCEDURAL_PROJECTION': x117_cognitive_organs_runtime.x117_b6_procedural_projection,
                'X117_CAUSAL_ADMISSIBILITY': x117_cognitive_organs_runtime.x117_causal_admissibility,
            })


        if operation in ('X117_GOVERNANCE_REVIEW', 'X117_THERMO_TRAJECTORY_RANKING', 'X117_NATIVE_TRAJECTORY_CONSTRUCTION', 'X117_GOVERNED_LEARNING_CYCLE', 'X117_METHOD_LIFECYCLE_RECORD'):
            from brody.linguistic.f10_foundations.native_forge.x109_x117_learning import x117_governed_learning_runtime
            operations.update({
                'X117_GOVERNANCE_REVIEW': x117_governed_learning_runtime.x117_governance_review,
                'X117_THERMO_TRAJECTORY_RANKING': x117_governed_learning_runtime.x117_thermo_trajectory_ranking,
                'X117_NATIVE_TRAJECTORY_CONSTRUCTION': x117_governed_learning_runtime.x117_native_trajectory_construction,
                'X117_GOVERNED_LEARNING_CYCLE': x117_governed_learning_runtime.x117_governed_learning_cycle,
                'X117_METHOD_LIFECYCLE_RECORD': x117_governed_learning_runtime.x117_method_lifecycle_record,
            })


        if operation in ('X120_PROCEDURAL_REGISTRY', 'X120_PASSIVE_SCOPE_COMPOSITION', 'X120_PASSIVE_SCOPE_DERIVATION', 'X120_MULTIMODAL_WORKING_STATE', 'X120_BOUND_RELATIVE_METRIC'):
            from brody.linguistic.f10_foundations.native_forge.x118_x120_integration import x118_x120_native_runtime
            operations.update({
                'X120_PROCEDURAL_REGISTRY': x118_x120_native_runtime.x120_procedural_registry,
                'X120_PASSIVE_SCOPE_COMPOSITION': x118_x120_native_runtime.x120_passive_scope_composition,
                'X120_PASSIVE_SCOPE_DERIVATION': x118_x120_native_runtime.x120_passive_scope_derivation,
                'X120_MULTIMODAL_WORKING_STATE': x118_x120_native_runtime.x120_multimodal_working_state,
                'X120_BOUND_RELATIVE_METRIC': x118_x120_native_runtime.x120_bound_relative_metric,
            })


        if operation in ('X120_R25_AGENT_PROJECTION', 'X120_R26_CONTEXT_ADAPTATION', 'X120_R25_R29_PROCEDURAL_CHAIN', 'X120_SESSION_CHECKPOINT', 'X120_SESSION_RELOAD'):
            from brody.linguistic.f10_foundations.native_forge.x118_x120_integration import x120_procedural_session_runtime
            operations.update({
                'X120_R25_AGENT_PROJECTION': x120_procedural_session_runtime.x120_r25_agent_projection,
                'X120_R26_CONTEXT_ADAPTATION': x120_procedural_session_runtime.x120_r26_context_adaptation,
                'X120_R25_R29_PROCEDURAL_CHAIN': x120_procedural_session_runtime.x120_r25_r29_procedural_chain,
                'X120_SESSION_CHECKPOINT': x120_procedural_session_runtime.x120_session_checkpoint,
                'X120_SESSION_RELOAD': x120_procedural_session_runtime.x120_session_reload,
            })


        if operation in ('X125_NATIVE_EXACT_ARITHMETIC', 'X125_NATIVE_PRE_TURN_JOIN', 'X125_NATIVE_POST_TURN_JOIN', 'X125_NATIVE_FINAL_SENSE'):
            from brody.linguistic.f10_foundations.native_forge.x121_x125_integration import x125_transversal_cognitive_runtime
            operations.update({
                'X125_NATIVE_EXACT_ARITHMETIC': x125_transversal_cognitive_runtime.x125_native_exact_arithmetic,
                'X125_NATIVE_PRE_TURN_JOIN': x125_transversal_cognitive_runtime.x125_native_pre_turn_join,
                'X125_NATIVE_POST_TURN_JOIN': x125_transversal_cognitive_runtime.x125_native_post_turn_join,
                'X125_NATIVE_FINAL_SENSE': x125_transversal_cognitive_runtime.x125_native_final_sense,
            })


        if operation in ('X129_TYPED_EXPERIENCE_SELECTION', 'X129_TYPED_METHOD_CONSTRUCTION', 'X129_FRACTAL_LINK_FILTER', 'X129_FRACTAL_CONTEXT_PROJECTION'):
            from brody.linguistic.f10_foundations.native_forge.x126_x130_integration import x129_typed_fractal_runtime
            operations.update({
                'X129_TYPED_EXPERIENCE_SELECTION': x129_typed_fractal_runtime.x129_typed_experience_selection,
                'X129_TYPED_METHOD_CONSTRUCTION': x129_typed_fractal_runtime.x129_typed_method_construction,
                'X129_FRACTAL_LINK_FILTER': x129_typed_fractal_runtime.x129_fractal_link_filter,
                'X129_FRACTAL_CONTEXT_PROJECTION': x129_typed_fractal_runtime.x129_fractal_context_projection,
            })


        if operation in ('X129_FRACTAL_TREE_ACTIVATION', 'X129_FRACTAL_COGNITIVE_CONTEXT', 'X129_MEMORY_INFLUENCED_PRE_TURN'):
            from brody.linguistic.f10_foundations.native_forge.x126_x130_integration import x129_fractal_tree_runtime
            operations.update({
                'X129_FRACTAL_TREE_ACTIVATION': x129_fractal_tree_runtime.x129_fractal_tree_activation,
                'X129_FRACTAL_COGNITIVE_CONTEXT': x129_fractal_tree_runtime.x129_fractal_cognitive_context,
                'X129_MEMORY_INFLUENCED_PRE_TURN': x129_fractal_tree_runtime.x129_memory_influenced_pre_turn,
            })


        if operation in ('X106_HISTORICAL_EXPERIENCE_RELOAD', 'X106_EXECUTABLE_EXPERIENCE_MEMORY', 'X130_EXPERIENCE_DRIVEN_SELECTION', 'X130_EXPERIENCE_DRIVEN_CONSTRUCTION', 'X130_PROCEDURAL_MEMORY_DISPATCH'):
            from brody.linguistic.f10_foundations.native_forge.x126_x130_integration import x130_experience_memory_runtime
            operations.update({
                'X106_HISTORICAL_EXPERIENCE_RELOAD': x130_experience_memory_runtime.x106_historical_experience_reload,
                'X106_EXECUTABLE_EXPERIENCE_MEMORY': x130_experience_memory_runtime.x106_executable_experience_memory,
                'X130_EXPERIENCE_DRIVEN_SELECTION': x130_experience_memory_runtime.x130_experience_driven_selection,
                'X130_EXPERIENCE_DRIVEN_CONSTRUCTION': x130_experience_memory_runtime.x130_experience_driven_construction,
                'X130_PROCEDURAL_MEMORY_DISPATCH': x130_experience_memory_runtime.x130_procedural_memory_dispatch,
            })


        if operation in ('X137_PERSISTED_MEMORY_RELOAD', 'X137_PERSISTED_PROCEDURAL_DISPATCH', 'X137_NATIVE_MEMORY_CONTEXT', 'X137_MEMORY_CONTINUITY_CONTEXT'):
            from brody.linguistic.f10_foundations.native_forge.x131_x137_integration import x137_memory_continuity_runtime
            operations.update({
                'X137_PERSISTED_MEMORY_RELOAD': x137_memory_continuity_runtime.x137_persisted_memory_reload,
                'X137_PERSISTED_PROCEDURAL_DISPATCH': x137_memory_continuity_runtime.x137_persisted_procedural_dispatch,
                'X137_NATIVE_MEMORY_CONTEXT': x137_memory_continuity_runtime.x137_native_memory_context,
                'X137_MEMORY_CONTINUITY_CONTEXT': x137_memory_continuity_runtime.x137_memory_continuity_context,
            })


        if operation in ('X144_NATIVE_PHONETIC_PROJECTION', 'X144_NATIVE_SEMANTIC_CLOSURE', 'X144_NATIVE_SEMANTIC_IR'):
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration import x144_native_producer_runtime
            operations.update({
                'X144_NATIVE_PHONETIC_PROJECTION': x144_native_producer_runtime.x144_native_phonetic_projection,
                'X144_NATIVE_SEMANTIC_CLOSURE': x144_native_producer_runtime.x144_native_semantic_closure,
                'X144_NATIVE_SEMANTIC_IR': x144_native_producer_runtime.x144_native_semantic_ir,
            })


        if operation in ('X144_FREEDICT_NATIVE_EXTRACTION', 'X144_NATIVE_PHONETIC_ROUNDTRIP', 'X144_NATIVE_EVENT_SEMANTIC_CHAIN'):
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration import x144_semantic_phonetic_chain
            operations.update({
                'X144_FREEDICT_NATIVE_EXTRACTION': x144_semantic_phonetic_chain.x144_freedict_native_extraction,
                'X144_NATIVE_PHONETIC_ROUNDTRIP': x144_semantic_phonetic_chain.x144_native_phonetic_roundtrip,
                'X144_NATIVE_EVENT_SEMANTIC_CHAIN': x144_semantic_phonetic_chain.x144_native_event_semantic_chain,
            })

        if operation == "CORPUS_INTEGRITY":

            rows = inputs.get("rows")

            if not isinstance(rows, list):
                return _hold("CORPUS_ROWS_REQUIRED")

            if len(rows) > 256:
                return _hold("CORPUS_ROW_LIMIT_EXCEEDED")

        operations.update({
            "SCI_CELL_PAGE": _sci_cell_page,
            "SCI_X117_RANKING_ABLATION": _sci_x117_ranking_ablation,
            "SCI_UCR22_SOURCE_BINDINGS": _sci_ucr22_source_bindings,
        })
        result = operations[operation](**inputs)

        if not isinstance(result, dict):
            return _hold("NATIVE_CONSTRUCTION_RESULT_INVALID")

        if result.get("status") == "HOLD":

            held = _hold("NATIVE_CONSTRUCTION_HOLD")
            held["native_result"] = result

            return held

        if result.get("schema") != "F10_NATIVE_CONSTRUCTION_V1":
            return _hold("NATIVE_CONSTRUCTION_SCHEMA_INVALID")

        if result.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
            return _hold("NATIVE_CONSTRUCTION_STATUS_INVALID")

        if result.get("decision_authority") != "KX108_ONLY":
            return _hold("DECISION_BOUNDARY_INVALID")

        for key in (
            "verified_fact",
            "memory_write",
            "execution_authorized",
        ):

            if result.get(key) is not False:
                return _hold("NATIVE_BOUNDARY_INVALID:" + key)

        actual = native._digest(result["result"])

        if actual != result.get("result_sha256"):
            return _hold("NATIVE_RESULT_HASH_MISMATCH")

        return {
            "schema": "BRODY_NATIVE_GRAMMAR_CONSTRUCTION_V1",
            "status": "NATIVE_CONSTRUCTION_CANDIDATE",
            "operation": operation,
            "request_sha256": hashlib.sha256(
                encoded
            ).hexdigest(),
            "native_result": result,
            "native_result_sha256": actual,
            "learning_candidate_only": True,
            "method_discovered": False,
            "method_learned": False,
            "method_promoted": False,
            "verified_fact": False,
            "memory_write": False,
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY",
        }

    except Exception as exc:

        result = _hold("NATIVE_CONSTRUCTION_FAILED")
        result["error_type"] = type(exc).__name__

        return result


def _native_x20_relation_metrics(*, tp, fp, fn):
    from brody.linguistic.f10_foundations.native_forge import construction, x20_metrics
    if any(type(n) is not int or not 0 <= n <= 10**12 for n in (tp, fp, fn)):
        raise ValueError("X20_INVALID_RELATION_COUNTS")
    return construction._envelope("X20_RELATION_METRICS", {
        "metrics": x20_metrics._prf(tp, fp, fn),
        "count_source": "CALLER_SUPPLIED_UNVERIFIED",
        "coverage_known": False,
        "certification_status": "HOLD",
    })


# SCI-01/03: bounded explicit development cells; never a historical exam replay.
def _sci_checked(envelope, native):
    if not isinstance(envelope, dict) or envelope.get("schema") != "F10_NATIVE_CONSTRUCTION_V1":
        raise ValueError("SCI_ENVELOPE_INVALID")
    if envelope.get("decision_authority") != "KX108_ONLY" or any(envelope.get(k) is not False for k in ("memory_write", "verified_fact", "execution_authorized")):
        raise ValueError("SCI_BOUNDARY_INVALID")
    if envelope.get("status") != "STRUCTURAL_RESULT_AVAILABLE":
        raise ValueError("SCI_NATIVE_HOLD:" + str(envelope.get("reason")))
    body = envelope["result"]
    if native._digest(body) != envelope.get("result_sha256"):
        raise ValueError("SCI_HASH_INVALID")
    return body


def _sci_cell_page(*, cell_ids, seed, count=1, version="X29"):
    from collections import Counter
    from brody.linguistic.f10_foundations.native_forge import construction as native, combinatorial_construction as forge, multidimensional_evaluation as evaluator, x21_metrics
    if (not isinstance(cell_ids, list) or not 1 <= len(cell_ids) <= 4 or any(not isinstance(x, str) for x in cell_ids)
            or len(set(cell_ids)) != len(cell_ids) or type(seed) is not int or not -(2**63) <= seed < 2**63
            or type(count) is not int or not 1 <= count <= 3 or version not in ("X21", "X29")):
        raise ValueError("SCI_CELL_PAGE_CONTRACT_INVALID")
    catalog = _sci_checked(forge.describe_native_cell_contracts(version=version), native)
    cells = {c["cell_id"]: c for c in catalog["individual_cells"] + catalog["crossed_cells"]}
    if len(cells) != 126 or any(x not in cells for x in cell_ids):
        raise ValueError("SCI_CELL_ID_OR_CATALOG_INVALID")
    results = []; aggregate = {}; dimensions = {}; parser_identity = None; cohorts = []
    for cell_id in cell_ids:
        cell = cells[cell_id]
        # Same cell has the same seed independent of page/order.
        local_seed = int(native._digest([seed, version, cell_id])[:16], 16)
        kw = dict(language=cell["language"], series=cell["series"], seed=local_seed, count=count, version=version)
        kw.update(family=cell["family"]) if "family" in cell else kw.update(depth=cell["composition_depth"])
        try:
            env = evaluator.evaluate_combinatorial_construction(**kw)
            body = _sci_checked(env, native)
            if body["language"] != cell["language"] or body["series"] != cell["series"] or body["case_count"] != count or body["version"] != version:
                raise ValueError("SCI_CELL_RESULT_DIVERGENCE")
            family = cell.get("family", "cross_depth_" + str(cell.get("composition_depth")))
            if body["family"] != family: raise ValueError("SCI_CELL_FAMILY_DIVERGENCE")
            if parser_identity is not None and body["parser_sha256"] != parser_identity:
                raise ValueError("SCI_PARSER_IDENTITY_DIVERGENCE")
            metric = body["resolved_case_metrics"]
            overall = metric["overall"]
            statuses = body["native_strict_statuses"]
            if sum(statuses.values()) != count or body["scored_cases"] + body["hold_cases"] != count:
                raise ValueError("SCI_COVERAGE_DIVERGENCE")
            # Prepare dimensions locally before committing this cell.
            local_dimensions = {}
            for name, d in metric["dimension_status"].items():
                if not 0 <= d["correct"] <= d["evaluated"]: raise ValueError("SCI_DIMENSION_COUNTS_INVALID")
                local_dimensions[name] = {"correct":d["correct"], "evaluated":d["evaluated"]}
            aggregate[cell_id] = dict(family=family, language=cell["language"], series=cell["series"], cases=count,
                relation_cases=body["scored_cases"], relation={k:overall[k] for k in ("tp","fp","fn")}, certification=statuses)
            for name, d in local_dimensions.items():
                entry = dimensions.setdefault(name, {"correct":0,"evaluated":0,"cells":{}})
                entry["correct"] += d["correct"]; entry["evaluated"] += d["evaluated"]; entry["cells"][cell_id] = d
            parser_identity = body["parser_sha256"]
            cohorts.append([cell_id,body["construction_sha256"]])
            results.append(dict(cell_id=cell_id, status="EVALUATED_DEVELOPMENT_ONLY", seed=local_seed, result_sha256=env["result_sha256"], native_result=body))
        except Exception as exc:
            results.append(dict(cell_id=cell_id, status="HOLD", seed=local_seed, reason=str(exc)[:240], error_type=type(exc).__name__))
    summary = x21_metrics.evaluate(dict(split="runtime_development_page", dataset_sha256=native._digest(cohorts), parser_sha256=parser_identity, cells=aggregate, dimensions=dimensions)) if aggregate else None
    missing = len(cell_ids) - len(aggregate)
    held = sum(r["certification"].get("HOLD",0) for r in aggregate.values())
    return native._envelope("SCI_CELL_PAGE", dict(status="PARTIAL_RESULTS" if missing or held else "DEVELOPMENT_RESULTS_AVAILABLE", catalog_cell_count=126,
        individual_cell_count=108, crossed_cell_count=18, requested_cell_count=len(cell_ids), evaluated_cell_count=len(aggregate),
        requested_case_count=len(cell_ids)*count, unavailable_case_count=missing*count, evaluated_hold_case_count=held,
        unrequested_cell_count=126-len(cell_ids), evaluated_cell_ids=list(aggregate), cells=results,
        metrics_over_evaluated_cells_only=summary, full_interaction_certified=False, historical_exam_equivalence=False, current_mastery_certified=False))


# SCI-04: paired ranking experiment, NOT an execution/correctness ablation.
def _sci_x117_ranking_ablation(*, state, case):
    from brody.linguistic.f10_foundations.native_forge import construction as native
    from brody.linguistic.f10_foundations.native_forge.x109_x117_learning import x115_x117_routing_runtime as routing, x117_governed_learning_runtime as governed
    state, _, _ = routing._restore(state)
    case = routing._case(case)
    if not state["use_memory"] or not state["use_cost_memory"]:
        raise ValueError("SCI_FULL_BASELINE_STATE_REQUIRED")
    configs = {"FULL_PRIORS": deepcopy(state), "NO_MEMORY":deepcopy(state), "NO_COST_MEMORY":deepcopy(state)}
    configs["NO_MEMORY"]["use_memory"] = False
    configs["NO_COST_MEMORY"]["use_cost_memory"] = False
    runs = {}
    for name, candidate in configs.items():
        body = _sci_checked(routing.x117_trajectory_ranking(candidate, case),native)
        if body["case_sha256"] != native._digest(case) or body["state_sha256"] != native._digest(candidate):
            raise ValueError("SCI_RANKING_IDENTITY_DIVERGENCE")
        runs[name] = body
    thermo = _sci_checked(governed.x117_thermo_trajectory_ranking(state,case),native)
    if thermo.get("status") != "THERMO_RANKING_AVAILABLE":
        return native._envelope("SCI_X117_RANKING_ABLATION", dict(status="PARTIAL_RESULTS", runs=runs, thermo=thermo, actual_method_execution=False, causal_gain_certified=False))
    if thermo["state_sha256"] != native._digest(state) or thermo["case_sha256"] != native._digest(case):
        raise ValueError("SCI_THERMO_IDENTITY_DIVERGENCE")
    original = runs["FULL_PRIORS"]["ranking"]
    baseline = thermo["baseline_ranking"]
    if [(r["method_id"],r["score"]) for r in original] != [(r["method_id"],r["score"]) for r in baseline]:
        raise ValueError("SCI_THERMO_BASELINE_DIVERGENCE")
    by = {"THERMO_PRIORS":thermo["thermo_ranking"], **{k:v["ranking"] for k,v in runs.items()}}
    base_scores = {r["method_id"]:r["score"] for r in original}; comparisons={}
    for name, rows in by.items():
        scores = {r["method_id"]:r["score"] for r in rows}
        if len(scores)!=len(rows) or set(scores)!=set(base_scores): raise ValueError("SCI_RANKING_POPULATION_DIVERGENCE")
        comparisons[name] = dict(order=[r["method_id"] for r in rows], score_delta_vs_full={k:(scores[k]-v if scores[k]>-999 and v>-999 else None) for k,v in base_scores.items()})
    return native._envelope("SCI_X117_RANKING_ABLATION", dict(status="RANKING_COMPARISON_AVAILABLE", case_sha256=native._digest(case), state_sha256=native._digest(state), runs=runs, thermo=thermo, comparisons=comparisons,
        historical_priors_only=True, actual_method_execution=False, physical_energy_measured=False, causal_gain_certified=False))


def _sci_ucr22_source_bindings():
    from brody.learning.ucr22_algorithm_registry import list_algorithms
    from pathlib import Path
    import ast
    from brody.linguistic.f10_foundations.native_forge import construction as native
    root=Path(__file__).resolve().parents[2]
    # Explicit reviewed associations, not proof of historical equivalence.
    base="brody/linguistic/f10_foundations/native_forge/"
    sources={
        "ALG-01-ACTANTIAL-LATTICE": [("brody/linguistic/french_grammar.py","parse_utterance"),("brody/linguistic/structural_deciphering.py","decipher_frame")],
        "ALG-02-AST-KWARG-PROPAGATION": [(base+"x90_x99_learning/x95_historical_engine.py","apply_generic_op"),(base+"x90_x99_learning/x92_x95_native_runtime.py","transform")],
        "ALG-03-AST-DISJUNCTIVE-GUARD": [(base+"x90_x99_learning/x95_historical_engine.py","apply_generic_op"),(base+"x90_x99_learning/x92_x95_native_runtime.py","transform")],
        "ALG-04-ACTANTIAL-PROJECTION": [(base+"x118_x120_integration/x120_procedural_session_runtime.py","x120_r25_agent_projection")],
        "ALG-05-PASSIVE-SCOPE-COMPOSITION": [(base+"x118_x120_integration/x118_x120_native_runtime.py","x120_passive_scope_composition")],
        "ALG-06-BOUNDED-GOVERNOR-DERIVATION": [(base+"x118_x120_integration/x118_x120_native_runtime.py","x120_passive_scope_derivation")],
        "ALG-07-TENSOR-EQUILIBRIUM-21D": [("brody/cognition/point_cloud_21d.py","BrodyPointCloud21DSelector"),("brody/cognition/balance_engine.py","BrodyBalanceEngine")],
        "ALG-08-FRACTAL-ACTIVE-FORGETTING": [("brody/memory/fractal.py","validate_and_filter_fractal_links")],
    }
    rows=[]
    for item in list_algorithms():
        aid=item["algorithm_id"]; matches=[]
        for path,symbol in sources.get(aid,[]):
            try:
                p=root/path; raw=p.read_bytes(); tree=ast.parse(raw.decode("utf-8-sig")); nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==symbol]
                if len(nodes)!=1: raise ValueError("SYMBOL_NOT_UNIQUE")
                matches.append(dict(path=path,symbol=symbol,sha256=hashlib.sha256(raw).hexdigest(),status="SOURCE_SYMBOL_PRESENT"))
            except (OSError,ValueError,SyntaxError) as exc:
                matches.append(dict(path=path,symbol=symbol,status="HOLD",reason=type(exc).__name__))
        rows.append(dict(algorithm_id=aid,historical_status=item["status"],source_candidates=matches, historical_equivalence_verified=False, executed=False, certification="HOLD"))
    return native._envelope("SCI_UCR22_SOURCE_BINDINGS",dict(status="SOURCE_BINDINGS_PARTIAL", algorithms=rows, source_candidate_coverage=sum(bool(r["source_candidates"]) and all(x["status"]=="SOURCE_SYMBOL_PRESENT" for x in r["source_candidates"]) for r in rows), historical_registry_mutated=False, current_certification=False))
