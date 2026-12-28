from __future__ import annotations

def ticket_for(row: dict[str, str], probe: dict[str, str] | None) -> dict:
    family = row["family"]
    if family.startswith("cross_depth_"):
        first = "ORACLE: AST stores clause subject/head edges but lacks full recursive role, scope, agreement and alternative contract."
        component = "X62 cross-composition oracle schema"
        repair = "Supply independently adjudicated complete structural expectations; retain HOLD until then."
        tests = ["test_x63_crossed_oracle_remains_hold_without_complete_relations"]
    elif family == "discourse_context":
        first = "INPUT: isolated utterance contains no preceding turns, speaker/receiver state or discourse references."
        component = "historical discourse-context case input"
        repair = "Create a separate sealed multi-turn exam with explicit participant and turn-state evidence."
        tests = ["test_communication_requires_supplied_context", "test_closed_session_and_cross_session_have_no_binding_or_change"]
    elif family == "grammatical_ambiguity":
        first = "ORACLE: generated realization identifies one construction but not the exhaustive admissible-reading set and disambiguating conditions."
        component = "grammatical-ambiguity oracle contract"
        repair = "Independently annotate all admissible readings and constraints; do not select a reading from Brody output."
        tests = ["test_lexical_ambiguity_candidates_remain_exposed"]
    elif family == "idioms":
        first = "ORACLE: occurrence-level idiomatic sense and literal-vs-idiomatic judgment are absent."
        component = "idiom reference annotations"
        repair = "Provide an independently sourced occurrence/span/sense inventory with literal alternatives."
        tests = ["test_idiom_evidence_is_not_promoted_to_sense_without_annotation"]
    elif family == "pronouns_coreference":
        first = "INPUT: historical utterance has no entity IDs or independently bounded admissible-antecedent set."
        component = "coreference input annotation"
        repair = "Use a new sealed multi-turn set with entity/mention IDs, scope and independently adjudicated antecedents."
        tests = ["test_prior_interlocutor_is_a_candidate_not_a_selected_identity", "test_x63_reference_candidates_remain_unresolved"]
    else:
        first = row.get("reason", "Required contract evidence is absent.")
        component = "source or contract evidence"
        repair = "Supply the missing independent contract/source; preserve HOLD until available."
        tests = ["test_x63_existing_contract_boundaries"]

    evidence = {
        "residual_category": row.get("category"),
        "residual_reason": row.get("reason"),
        "x63_probe_status": probe.get("probe_status") if probe else None,
        "x63_probe": probe.get("probe") if probe else None,
        "x63_probe_evidence": probe.get("evidence") if probe else None,
        "x63_text_sha256": probe.get("text_sha256") if probe else None,
        "historical_case_replayed_in_x64": False,
    }
    return {
        "case_id": row["id"],
        "family": family,
        "language": row.get("language"),
        "expected_contract": "Incomplete or unsupported for strict full-family PASS; see evidence and residual reason.",
        "observed_output": None,
        "observed_output_status": "NOT_REPLAYED_IN_X64",
        "first_divergence": first,
        "evidence": evidence,
        "affected_component": component,
        "admissible_repair": repair,
        "regression_tests": tests,
        "status": "HOLD",
    }
