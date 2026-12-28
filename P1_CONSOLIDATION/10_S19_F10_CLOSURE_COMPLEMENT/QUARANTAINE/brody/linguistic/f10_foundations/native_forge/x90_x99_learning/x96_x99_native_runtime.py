
from copy import deepcopy
from collections import Counter, defaultdict
from dataclasses import asdict
import hashlib
import json
import math

from .. import construction

from .x96_causal_controls import (
    _build_hypothesis_catalog,
    _build_dummy_controls,
    _build_shuffled_controls,
    _summarize,
)

from .x97_probe_catalog import (
    build_probe_catalog,
)

from .x98_historical_scoring import (
    score_case,
    summarize_ablation,
)

from .x99_historical_metrics import (
    compute_metrics,
)

from .x92_x95_native_runtime import (
    _source,
    _target,
    transform,
)


def _envelope(operation, payload):

    return construction._envelope(
        operation,
        {
            **payload,
            "global_certification": "HOLD",
            "method_promoted": False,
            "memory_write": False,
            "execution_authorized": False,
        }
    )


def _sha(source):

    return hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()


def _record(value):

    if hasattr(value, "to_dict"):
        return value.to_dict()

    return asdict(value)


def _nonnegative_int(value):

    return (
        type(value) is int
        and 0 <= value <= 1000000
    )


def _nonnegative_number(value):

    return (
        type(value) in {int, float}
        and math.isfinite(value)
        and value >= 0
    )


# ==================================================
# X96 - HISTORICAL CAUSAL CONTROL INVENTORIES
# ==================================================

def x96_causal_control_inventory():

    c1 = [
        _record(item)
        for item in _build_hypothesis_catalog()
    ]

    c2 = [
        _record(item)
        for item in _build_dummy_controls()
    ]

    c3 = [
        _record(item)
        for item in _build_shuffled_controls()
    ]

    controls = {
        "C0": [],
        "C1": c1,
        "C2": c2,
        "C3": c3,
    }

    return _envelope(
        "X96_CAUSAL_CONTROL_INVENTORY",
        {
            "controls": controls,

            "control_counts": {
                key: len(value)
                for key, value in controls.items()
            },

            "inventory_sha256":
                construction._digest(controls),

            "C0": "NO_EXPERIENCE_BASELINE",
            "C1": "HISTORICAL_HYPOTHESIS_CATALOG",
            "C2": "DUMMY_CONTROL",
            "C3": "WRONG_TARGET_CONTROL",

            "historical_control_bodies_reused":
                True,

            "controls_executed": False,

            "causal_gain_verified": False,

            "new_methods_discovered": 0,
        }
    )


# ==================================================
# X96 - ORIGINAL CAUSAL SUMMARY
# ==================================================

def x96_causal_summary(
    rows,
    label="NATIVE",
):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 1024
    ):

        raise ValueError(
            "CAUSAL_COHORT_INVALID"
        )

    rows = deepcopy(rows)

    boolean_fields = (
        "red_to_green",
        "diagnosis_exact",
        "proposal_valid",
        "ambiguity_preserved",
        "refusal_correct",
        "hold_correct",
        "false_fix",
        "regression",
    )

    for row in rows:

        if not isinstance(row, dict):
            raise TypeError("CAUSAL_ROW_INVALID")

        if row.get("category") not in {
            "VALID_REPAIRABLE",
            "AMBIGUOUS",
            "INVALID",
            "INSUFFICIENT_EVIDENCE",
        }:

            raise ValueError(
                "CAUSAL_CATEGORY_INVALID"
            )

        for field in boolean_fields:

            if type(row.get(field)) is not bool:

                raise ValueError(
                    "BOOLEAN_EVIDENCE_REQUIRED:"
                    + field
                )

        for field in (
            "duration_ms",
            "cpu_ms",
            "peak_kb",
        ):

            if not _nonnegative_number(
                row.get(field)
            ):

                raise ValueError(
                    "MEASUREMENT_INVALID:" + field
                )

    digest = construction._digest(rows)

    result = _summarize(rows, label)

    if construction._digest(rows) != digest:

        raise ValueError(
            "CAUSAL_INPUT_MUTATED"
        )

    return _envelope(
        "X96_CAUSAL_SUMMARY",
        {
            "summary": result,
            "cohort_sha256": digest,
            "historical_summary_reused": True,
            "evidence_provenance": "CALLER_SUPPLIED",
            "causal_experiment_executed": False,
            "causal_certification": "HOLD",
        }
    )


# ==================================================
# X97 - HISTORICAL DISCOVERY PRIMITIVES
# ==================================================

def x97_probe_inventory():

    probes = [
        {
            "discovery_type": kind,
            "mechanism": _record(experience),
            "current_origin": "HISTORICAL_RECOVERY",
            "new_native_discovery": False,
        }
        for kind, experience
        in build_probe_catalog()
        if experience is not None
    ]

    return _envelope(
        "X97_PROBE_INVENTORY",
        {
            "probes": probes,
            "probe_count": len(probes),
            "inventory_sha256":
                construction._digest(probes),
            "historical_probes_restored": True,
            "new_methods_discovered": 0,
        }
    )


# ==================================================
# X97 - OBSERVABLE CANDIDATE CONSTRUCTION
# ==================================================

def x97_probe_candidates(
    source,
    target,
    language,
    symptoms,
    budget=8,
):

    _source(source)

    target = _target(target)

    if language not in {"en", "fr"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )

    if (
        not isinstance(symptoms, list)
        or not 1 <= len(symptoms) <= 128
        or any(
            not isinstance(value, str)
            or not value
            or len(value) > 1024
            for value in symptoms
        )
    ):

        raise ValueError(
            "SYMPTOM_INVENTORY_INVALID"
        )

    if (
        type(budget) is not int
        or not 1 <= budget <= 32
    ):

        raise ValueError(
            "PROBE_BUDGET_INVALID"
        )

    observed = {
        item.casefold()
        for item in symptoms
    }

    candidates = []
    rejected = []
    attempted = 0

    for kind, experience in build_probe_catalog():

        if experience is None:
            continue

        pre = experience.preconditions

        if pre.get("language") != language:
            continue

        suffix = pre.get("target_suffix")

        if (
            not isinstance(suffix, str)
            or not target.endswith(suffix)
        ):
            continue

        relevant = {
            value.casefold()
            for value in pre.get(
                "symptom_tokens", []
            )
        }

        relevant.add(
            experience.observed_symptom.casefold()
        )

        if not observed & relevant:
            continue

        if attempted >= budget:
            break

        attempted += 1

        try:

            result = transform(
                source,
                target,
                experience,
            )

        except Exception as exc:

            rejected.append({
                "mechanism_id":
                    experience.mechanism_id,

                "reason":
                    "TRANSFORMATION_REJECTED",

                "error_type":
                    type(exc).__name__,

                "detail":
                    str(exc)[:1024],
            })

            continue

        if result.get("status") != (
            "TRANSFORMATION_CANDIDATE_AVAILABLE"
        ):

            rejected.append({
                "mechanism_id":
                    experience.mechanism_id,

                "reason":
                    result.get("reason"),
            })

            continue

        candidates.append({
            **result,

            "discovery_type": kind,

            "origin":
                "HISTORICAL_PROBE_APPLICATION",

            "historical_mechanism":
                _record(experience),

            "new_method_discovered":
                False,

            "counterexamples_executed":
                False,

            "independent_retest_executed":
                False,

            "admitted": False,

            "proof_level":
                "STRUCTURAL_CANDIDATE_ONLY",
        })

    return _envelope(
        "X97_PROBE_CANDIDATES",
        {
            "status": (
                "CANDIDATES_AVAILABLE"
                if candidates
                else "HOLD"
            ),

            "source_sha256":
                _sha(source),

            "target": target,
            "language": language,

            "attempted_count": attempted,

            "candidates": candidates,

            "candidate_count":
                len(candidates),

            "rejected": rejected,

            "new_methods_discovered": 0,

            "causal_improvement_verified": False,

            "native_source_written": False,

            "missing_primitive_contract_required":
                not bool(candidates),
        }
    )


# ==================================================
# X98 - ORIGINAL FOUR-CLASS SCORING
# ==================================================

def _case_observation(case, observation):

    if (
        not isinstance(case, dict)
        or not isinstance(observation, dict)
    ):

        raise TypeError(
            "CASE_AND_OBSERVATION_REQUIRED"
        )

    case = deepcopy(case)
    observation = deepcopy(observation)

    identity = case.get("case_id")

    if (
        not isinstance(identity, str)
        or not identity
        or observation.get("case_id") != identity
    ):

        raise ValueError(
            "CASE_IDENTITY_DIVERGENCE"
        )

    if case.get("expected_status") not in {
        "VALID",
        "AMBIGUOUS",
        "INVALID",
        "INSUFFICIENT_EVIDENCE",
    }:

        raise ValueError(
            "EXPECTED_STATUS_INVALID"
        )

    if case.get("language") not in {"en", "fr"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )

    for field in (
        "population",
        "f10_family",
        "base_profile",
    ):

        if (
            not isinstance(case.get(field), str)
            or not case[field]
        ):

            raise ValueError(
                "CASE_FIELD_INVALID:" + field
            )

    if not _nonnegative_int(case.get("depth")):

        raise ValueError("DEPTH_INVALID")

    for field in (
        "expected_subject",
        "expected_object",
        "expected_agent",
    ):

        if not _nonnegative_int(case.get(field)):

            raise ValueError(
                "REFERENCE_COUNT_INVALID:" + field
            )

    for field in (
        "subject",
        "direct_object",
        "agent",
    ):

        if not _nonnegative_int(
            observation.get(field)
        ):

            raise ValueError(
                "OBSERVED_COUNT_INVALID:" + field
            )

    if type(
        observation.get("unselected_alts")
    ) not in {int, bool}:

        raise ValueError(
            "ALTERNATIVE_EVIDENCE_INVALID"
        )

    if not isinstance(
        observation.get("status"), str
    ):

        raise ValueError(
            "OBSERVED_STATUS_INVALID"
        )

    if (
        observation.get("readonly") is not True
        or observation.get("authority")
            != "KX108_ONLY"
        or observation.get("verified_fact")
            is True
    ):

        raise ValueError(
            "OBSERVATION_BOUNDARY_INVALID"
        )

    return case, observation


def _score(case, observation):

    case, observation = _case_observation(
        case,
        observation,
    )

    reference_hash = construction._digest(case)
    observation_hash = construction._digest(observation)

    result = score_case(
        case,
        observation,
    )

    if (
        construction._digest(case) != reference_hash
        or construction._digest(observation) != observation_hash
    ):

        raise ValueError(
            "SCORING_INPUT_MUTATED"
        )

    return {
        **result,
        "reference_sha256": reference_hash,
        "observation_sha256": observation_hash,
        "complete_oracle_verified": False,
        "scoring_scope": "HISTORICAL_PARTIAL_CONTRACT",
    }


def x98_observation_scoring(
    case,
    observation,
):

    result = _score(
        case,
        observation,
    )

    return _envelope(
        "X98_OBSERVATION_SCORING",
        {
            "score": result,
            "historical_scorer_reused": True,
            "independent_observation_origin_verified":
                False,
            "complete_grammar_certification":
                "HOLD",
        }
    )


# ==================================================
# X98 - PAIRED RED/GREEN COMPARISON
# ==================================================

def x98_paired_comparison(
    case,
    before,
    after,
):

    red = _score(case, before)
    green = _score(case, after)

    transition = (
        red["verdict"]
        + "->"
        + green["verdict"]
    )

    apparent_gain = (
        red["verdict"] != "PASS"
        and green["verdict"] == "PASS"
    )

    regression = (
        red["verdict"] == "PASS"
        and green["verdict"] != "PASS"
    )

    return _envelope(
        "X98_PAIRED_COMPARISON",
        {
            "before": red,
            "after": green,
            "transition": transition,
            "same_reference":
                red["reference_sha256"]
                == green["reference_sha256"],

            "historical_red_to_green":
                apparent_gain,

            "historical_regression":
                regression,

            "tp_delta":
                green["tp"] - red["tp"],

            "fp_delta":
                green["fp"] - red["fp"],

            "fn_delta":
                green["fn"] - red["fn"],

            "observations_executed_by_runtime":
                False,

            "intervention_identity_verified":
                False,

            "causal_improvement_verified":
                False,

            "proof_level":
                "PAIRED_OBSERVATION_COMPARISON",

            "admitted": False,
        }
    )


# ==================================================
# X99 - HISTORICAL METRICS
# ==================================================

def _scored_rows(rows):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 1024
    ):

        raise ValueError(
            "SCORED_COHORT_INVALID"
        )

    rows = deepcopy(rows)

    ids = set()

    for row in rows:

        if not isinstance(row, dict):
            raise TypeError("SCORE_ROW_INVALID")

        identity = row.get("case_id")

        if (
            not isinstance(identity, str)
            or not identity
            or identity in ids
        ):

            raise ValueError(
                "SCORE_CASE_ID_INVALID"
            )

        ids.add(identity)

        if row.get("verdict") not in {
            "PASS", "PARTIAL", "FAIL", "HOLD"
        }:

            raise ValueError(
                "VERDICT_INVALID"
            )

        for field in (
            "tp", "fp", "fn",
            "false_attachment",
        ):

            if not _nonnegative_int(
                row.get(field)
            ):

                raise ValueError(
                    "SCORE_COUNT_INVALID:" + field
                )

    return rows


def x99_autonomy_metrics(
    rows,
    label="NATIVE",
    wall_s=0.0,
    cpu_s=0.0,
    peak_kb=0.0,
):

    rows = _scored_rows(rows)

    if not all(
        _nonnegative_number(value)
        for value in (
            wall_s, cpu_s, peak_kb
        )
    ):

        raise ValueError(
            "PERFORMANCE_MEASUREMENT_INVALID"
        )

    metrics = compute_metrics(
        label,
        rows,
        wall_s,
        cpu_s,
        peak_kb,
    )

    return _envelope(
        "X99_AUTONOMY_METRICS",
        {
            "metrics": metrics,

            "cohort_sha256":
                construction._digest(rows),

            "historical_metrics_reused":
                True,

            "performance_measurements":
                "CALLER_SUPPLIED",

            "independent_execution_verified":
                False,

            "native_autonomy_certified":
                False,

            "external_agent_absence_verified":
                False,
        }
    )


# ==================================================
# X96/X98/X99 - CAUSAL ABLATION COMPARISON
# ==================================================

def x96_x99_ablation_comparison(
    configurations,
):

    required = {
        "C0", "C1", "C2", "C3"
    }

    if (
        not isinstance(configurations, dict)
        or set(configurations) != required
    ):

        raise ValueError(
            "FOUR_CAUSAL_CONFIGURATIONS_REQUIRED"
        )

    cohorts = {
        name: _scored_rows(
            configurations[name]
        )
        for name in sorted(required)
    }

    maps = {
        name: {
            row["case_id"]: row
            for row in rows
        }
        for name, rows in cohorts.items()
    }

    identities = set(maps["C0"])

    if any(
        set(items) != identities
        for items in maps.values()
    ):

        raise ValueError(
            "ABLATION_CASE_POPULATION_DIVERGENCE"
        )

    # Require the same independent reference in
    # every configuration for every compared case.

    for identity in identities:

        references = {
            items[identity].get(
                "reference_sha256"
            )
            for items in maps.values()
        }

        if len(references) != 1:

            raise ValueError(
                "ABLATION_REFERENCE_DIVERGENCE"
            )

        reference = next(iter(references))

        if (
            not isinstance(reference, str)
            or len(reference) != 64
            or any(
                c not in "0123456789abcdef"
                for c in reference
            )
        ):

            raise ValueError(
                "REFERENCE_SHA256_REQUIRED"
            )

    metrics = {
        name: summarize_ablation(
            name,
            rows,
            0.0,
            0.0,
        )
        for name, rows in cohorts.items()
    }

    transitions = {}

    for control in ("C0", "C2", "C3"):

        improved = []
        regressed = []

        for identity in sorted(identities):

            baseline = maps[control][identity]
            candidate = maps["C1"][identity]

            if (
                baseline["verdict"] != "PASS"
                and candidate["verdict"] == "PASS"
            ):

                improved.append(identity)

            if (
                baseline["verdict"] == "PASS"
                and candidate["verdict"] != "PASS"
            ):

                regressed.append(identity)

        transitions[control] = {
            "improved_case_ids": improved,
            "regressed_case_ids": regressed,
            "improved_count": len(improved),
            "regressed_count": len(regressed),

            "pass_gain":
                metrics["C1"]["PASS"]
                - metrics[control]["PASS"],
        }

    numerical_gain = all(
        transitions[name]["pass_gain"] > 0
        and transitions[name]["regressed_count"] == 0
        and metrics["C1"]["FP"]
            <= metrics[name]["FP"]
        for name in ("C0", "C2", "C3")
    )

    return _envelope(
        "X96_X99_ABLATION_COMPARISON",
        {
            "metrics": metrics,

            "paired_transitions": transitions,

            "population_size":
                len(identities),

            "same_case_ids": True,

            "same_declared_reference_hashes":
                True,

            "configuration_sha256": {
                name: construction._digest(rows)
                for name, rows in cohorts.items()
            },

            "C1_numerical_gain_over_controls":
                numerical_gain,

            "independent_execution_verified":
                False,

            "control_interventions_verified":
                False,

            "delayed_transfer_verified":
                False,

            "causal_improvement_verified":
                False,

            "learning_completed":
                False,

            "proof_level":
                "DECLARED_OBSERVATION_COMPARISON",

            "method_admission":
                "HOLD",
        }
    )
