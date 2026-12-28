
from copy import deepcopy
from collections import Counter
import hashlib
import json

from .. import construction

from .x96_causal_controls import (
    _build_hypothesis_catalog,
    _build_dummy_controls,
    _build_shuffled_controls,
)

from .x97_probe_catalog import (
    build_probe_catalog,
)

from .x95_experience_schema import (
    check_ast_preconditions,
    _check_ast_preconditions_parsed,
)

from .x92_x95_native_runtime import (
    _source,
    _target,
    transform,
)


CONFIGURATIONS = (
    "C0", "C1", "C2", "C3"
)

CLASSES = {
    "VALID",
    "AMBIGUOUS",
    "INVALID",
    "INSUFFICIENT_EVIDENCE",
}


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


def _digest(value):

    return construction._digest(value)


def _language(language):

    if language not in {"en", "fr"}:

        raise ValueError(
            "LANGUAGE_UNSUPPORTED"
        )


def _record(experience):

    return experience.to_dict()


def _symptoms(values):

    if (
        not isinstance(values, list)
        or not 1 <= len(values) <= 128
        or any(
            not isinstance(value, str)
            or not value
            or len(value) > 1024
            for value in values
        )
    ):

        raise ValueError(
            "SYMPTOM_INVENTORY_INVALID"
        )

    return {
        value.casefold()
        for value in values
    }


# ==================================================
# SOURCE-BOUND HISTORICAL MECHANISM SELECTION
# ==================================================

def _applicability(
    experience,
    source,
    target,
    language,
    symptoms,
    *, parsed_tree=None,
):

    pre = experience.preconditions

    if pre.get("language") != language:

        return False, "LANGUAGE_MISMATCH"

    suffix = pre.get("target_suffix")

    if (
        not isinstance(suffix, str)
        or not suffix
        or not target.endswith(suffix)
    ):

        return False, "TARGET_MISMATCH"

    relevant = {
        value.casefold()
        for value in pre.get(
            "symptom_tokens", []
        )
    }

    relevant.add(
        experience.observed_symptom.casefold()
    )

    if not symptoms & relevant:

        return False, "SYMPTOM_MISMATCH"

    if parsed_tree is not None:
        return _check_ast_preconditions_parsed(experience, source, parsed_tree)
    return check_ast_preconditions(
        experience,
        source,
    )


# ==================================================
# X96 - PREPARE ACTUAL SOURCE INTERVENTIONS
# ==================================================

def _interventions(
    source,
    target,
    language,
    symptoms,
    budget,
):

    _source(source)

    target = _target(target)

    _language(language)

    symptoms = _symptoms(symptoms)

    if (
        type(budget) is not int
        or not 1 <= budget <= 32
    ):

        raise ValueError(
            "INTERVENTION_BUDGET_INVALID"
        )

    catalogs = {

        "C0": [],

        "C1":
            _build_hypothesis_catalog(),

        "C2":
            _build_dummy_controls(),

        "C3":
            _build_shuffled_controls(),
    }

    configurations = {}

    for name, catalog in catalogs.items():

        candidates = []
        rejected = []
        attempts = 0

        for experience in catalog:

            applicable, reason = (
                _applicability(
                    experience,
                    source,
                    target,
                    language,
                    symptoms,
                )
            )

            if not applicable:

                rejected.append({
                    "mechanism_id":
                        experience.mechanism_id,

                    "reason": reason,
                })

                continue

            if attempts >= budget:
                break

            attempts += 1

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

            candidate = result[
                "candidate_source"
            ]

            if _sha(candidate) != result[
                "after_sha256"
            ]:

                raise ValueError(
                    "CANDIDATE_HASH_DIVERGENCE"
                )

            candidates.append({
                **result,

                "mechanism":
                    _record(experience),

                "historical_origin": True,

                "selected": False,
            })

        configurations[name] = {

            "configuration": name,

            "baseline_sha256":
                _sha(source),

            "catalog_count":
                len(catalog),

            "attempted_count":
                attempts,

            "candidates":
                candidates,

            "candidate_count":
                len(candidates),

            "rejected":
                rejected,

            "selected_candidate":
                None,

            "unchanged_baseline_available":
                True,

            "profile_executed":
                False,

            "candidate_applied":
                False,
        }

    return configurations


def x96_intervention_plan(
    source,
    target,
    language,
    symptoms,
    budget=8,
):

    configurations = _interventions(
        source,
        target,
        language,
        symptoms,
        budget,
    )

    return _envelope(
        "X96_INTERVENTION_PLAN",
        {
            "status":
                "INTERVENTIONS_AVAILABLE"
                if configurations["C1"][
                    "candidate_count"
                ]
                else "HOLD",

            "target": _target(target),

            "language": language,

            "baseline_source": source,

            "baseline_sha256":
                _sha(source),

            "configurations":
                configurations,

            "configuration_sha256":
                _digest(configurations),

            "historical_catalogs_used":
                True,

            "controls_executed":
                False,

            "candidate_sources_constructed":
                sum(
                    item["candidate_count"]
                    for item
                    in configurations.values()
                ),

            "causal_improvement_verified":
                False,

            "selected_method":
                None,
        }
    )


# ==================================================
# X97 - NATIVE DISCOVERY SESSION
# ==================================================

def x97_discovery_session(
    source,
    target,
    language,
    symptoms,
    budget=8,
):

    parsed_tree = _source(source)

    target = _target(target)

    _language(language)

    observed = _symptoms(symptoms)

    if (
        type(budget) is not int
        or not 1 <= budget <= 32
    ):

        raise ValueError(
            "DISCOVERY_BUDGET_INVALID"
        )

    candidates = []
    rejected = []
    attempted = 0

    seen = set()

    for discovery_type, experience in (
        build_probe_catalog()
    ):

        if experience is None:
            continue

        ok, reason = _applicability(
            experience,
            source,
            target,
            language,
            observed,
            parsed_tree=parsed_tree,
        )

        if not ok:

            rejected.append({
                "mechanism_id":
                    experience.mechanism_id,
                "reason": reason,
            })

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
                "reason": str(exc)[:1024],
                "error_type":
                    type(exc).__name__,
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

        identity = result["after_sha256"]

        if identity in seen:

            rejected.append({
                "mechanism_id":
                    experience.mechanism_id,
                "reason":
                    "EQUIVALENT_CANDIDATE_ALREADY_PRESENT",
                "candidate_sha256": identity,
            })

            continue

        seen.add(identity)

        candidates.append({

            **result,

            "mechanism":
                _record(experience),

            "discovery_type":
                discovery_type,

            "origin":
                "HISTORICAL_STRUCTURAL_PROBE",

            "self_critique": {

                "source_changed":
                    True,

                "syntax_valid":
                    result["syntax_valid"],

                "scope_preserved":
                    result[
                        "declared_ast_scope_preserved"
                    ],

                "independent_counterexamples":
                    "PENDING",

                "delayed_transfer":
                    "PENDING",

                "native_novelty":
                    "UNVERIFIED",
            },

            "new_method_discovered":
                False,

            "admitted":
                False,
        })

    session_core = {

        "source_sha256":
            _sha(source),

        "target": target,

        "language": language,

        "symptoms":
            sorted(observed),

        "candidate_sha256s":
            sorted(seen),

        "attempted_count":
            attempted,
    }

    return _envelope(
        "X97_DISCOVERY_SESSION",
        {
            "status":
                "CANDIDATES_AVAILABLE"
                if candidates
                else "HOLD",

            "session_id":
                "X97-"
                + _digest(session_core)[:24],

            "session_core":
                session_core,

            "candidates":
                candidates,

            "candidate_count":
                len(candidates),

            "rejected":
                rejected,

            "historical_probe_application":
                True,

            "new_native_methods_discovered":
                0,

            "functional_retest_executed":
                False,

            "learning_completed":
                False,
        }
    )


# ==================================================
# X98 - INDEPENDENT EXPERIMENT CONTRACT
# ==================================================

def _case(row):

    if not isinstance(row, dict):

        raise TypeError(
            "CASE_REQUIRED"
        )

    row = deepcopy(row)

    for name in (
        "case_id",
        "surface",
        "population",
        "f10_family",
        "base_profile",
    ):

        value = row.get(name)

        if (
            not isinstance(value, str)
            or not value
            or len(value) > 65536
        ):

            raise ValueError(
                "CASE_FIELD_INVALID:" + name
            )

    _language(
        row.get("language")
    )

    if row.get("expected_status") not in CLASSES:

        raise ValueError(
            "EXPECTED_STATUS_INVALID"
        )

    for field in (
        "expected_subject",
        "expected_object",
        "expected_agent",
        "depth",
    ):

        value = row.get(field)

        if (
            type(value) is not int
            or not 0 <= value <= 4096
        ):

            raise ValueError(
                "REFERENCE_COUNT_INVALID:" + field
            )

    return row


def _population(rows):

    if (
        not isinstance(rows, list)
        or not 1 <= len(rows) <= 256
    ):

        raise ValueError(
            "POPULATION_SIZE_INVALID"
        )

    rows = [
        _case(row)
        for row in rows
    ]

    ids = [
        row["case_id"]
        for row in rows
    ]

    if len(set(ids)) != len(ids):

        raise ValueError(
            "DUPLICATE_CASE_ID"
        )

    return rows


def x98_experiment_contract(
    discovery_cases,
    counterexample_cases,
    transfer_cases,
    regression_cases,
):

    populations = {

        "DISCOVERY":
            _population(discovery_cases),

        "COUNTEREXAMPLE":
            _population(counterexample_cases),

        "TRANSFER":
            _population(transfer_cases),

        "REGRESSION":
            _population(regression_cases),
    }

    identities = {}
    surfaces = {}

    for name, rows in populations.items():

        for row in rows:

            identity = row["case_id"]

            surface = (
                row["language"]
                + ":"
                + row["surface"].casefold()
            )

            if identity in identities:

                raise ValueError(
                    "POPULATION_ID_LEAKAGE:"
                    + identity
                )

            if (
                surface in surfaces
                and surfaces[surface] != name
            ):

                raise ValueError(
                    "CROSS_POPULATION_SURFACE_LEAKAGE:"
                    + name
                )

            identities[identity] = name
            surfaces[surface] = name

    references = {

        row["case_id"]:
            _digest(row)

        for rows in populations.values()
        for row in rows
    }

    inventory = {

        "populations":
            populations,

        "population_sha256s": {

            name: _digest(rows)

            for name, rows
            in populations.items()
        },

        "reference_sha256s":
            references,

        "configuration_names":
            list(CONFIGURATIONS),
    }

    return _envelope(
        "X98_EXPERIMENT_CONTRACT",
        {
            "status":
                "EXPERIMENT_CONTRACT_AVAILABLE",

            "experiment":
                inventory,

            "experiment_sha256":
                _digest(inventory),

            "population_counts": {

                name: len(rows)

                for name, rows
                in populations.items()
            },

            "cross_population_id_leakage":
                False,

            "cross_population_exact_surface_leakage":
                False,

            "semantic_leakage_verified":
                False,

            "oracle_origin":
                "CALLER_SUPPLIED",

            "independent_oracle_certified":
                False,

            "producer_executed":
                False,

            "experiment_executed":
                False,
        }
    )


# ==================================================
# X99 - LEARNING EVIDENCE CONSTRUCTION
# ==================================================

def x99_learning_evidence(
    experiment,
    configurations,
):

    if not isinstance(experiment, dict):

        raise TypeError(
            "EXPERIMENT_REQUIRED"
        )

    populations = experiment.get(
        "populations"
    )

    references = experiment.get(
        "reference_sha256s"
    )

    if (
        not isinstance(populations, dict)
        or set(populations) != {
            "DISCOVERY",
            "COUNTEREXAMPLE",
            "TRANSFER",
            "REGRESSION",
        }
        or not isinstance(references, dict)
    ):

        raise ValueError(
            "EXPERIMENT_CONTRACT_INVALID"
        )

    if (
        not isinstance(configurations, dict)
        or set(configurations)
            != set(CONFIGURATIONS)
    ):

        raise ValueError(
            "FOUR_CONFIGURATIONS_REQUIRED"
        )

    cases = {}
    population_map = {}

    for name, rows in populations.items():

        rows = _population(rows)

        if _digest(rows) != experiment[
            "population_sha256s"
        ][name]:

            raise ValueError(
                "POPULATION_HASH_DIVERGENCE"
            )

        for row in rows:

            identity = row["case_id"]

            if identity in cases:

                raise ValueError(
                    "DUPLICATE_EXPERIMENT_CASE"
                )

            if references.get(identity) != (
                _digest(row)
            ):

                raise ValueError(
                    "REFERENCE_HASH_DIVERGENCE:"
                    + identity
                )

            cases[identity] = row
            population_map[identity] = name

    if set(references) != set(cases):

        raise ValueError(
            "REFERENCE_INVENTORY_DIVERGENCE"
        )

    observed = {}

    for name in CONFIGURATIONS:

        rows = configurations[name]

        if not isinstance(rows, list):

            raise TypeError(
                "OBSERVATION_COHORT_INVALID"
            )

        by_id = {}

        for row in rows:

            if not isinstance(row, dict):

                raise TypeError(
                    "OBSERVATION_INVALID"
                )

            identity = row.get("case_id")

            if (
                identity not in cases
                or identity in by_id
            ):

                raise ValueError(
                    "OBSERVATION_ID_INVALID"
                )

            if row.get("reference_sha256") != (
                references[identity]
            ):

                raise ValueError(
                    "OBSERVATION_REFERENCE_DIVERGENCE"
                )

            if row.get("verdict") not in {
                "PASS",
                "PARTIAL",
                "FAIL",
                "HOLD",
            }:

                raise ValueError(
                    "VERDICT_INVALID"
                )

            for field in (
                "tp",
                "fp",
                "fn",
                "false_attachment",
            ):

                value = row.get(field)

                if (
                    type(value) is not int
                    or value < 0
                ):

                    raise ValueError(
                        "MEASUREMENT_INVALID:"
                        + field
                    )

            by_id[identity] = deepcopy(row)

        if set(by_id) != set(cases):

            raise ValueError(
                "OBSERVATION_COVERAGE_INCOMPLETE:"
                + name
            )

        observed[name] = by_id

    comparisons = {}

    for population in populations:

        ids = sorted(
            identity
            for identity, name
            in population_map.items()
            if name == population
        )

        comparisons[population] = {}

        for control in ("C0", "C2", "C3"):

            gains = []
            regressions = []

            for identity in ids:

                before = observed[control][identity]
                after = observed["C1"][identity]

                if (
                    before["verdict"] != "PASS"
                    and after["verdict"] == "PASS"
                ):

                    gains.append(identity)

                if (
                    before["verdict"] == "PASS"
                    and after["verdict"] != "PASS"
                ):

                    regressions.append(identity)

            comparisons[population][control] = {

                "red_to_green":
                    gains,

                "regressions":
                    regressions,

                "gain_count":
                    len(gains),

                "regression_count":
                    len(regressions),

                "fp_delta":
                    sum(
                        observed["C1"][i]["fp"]
                        - observed[control][i]["fp"]
                        for i in ids
                    ),

                "false_attachment_delta":
                    sum(
                        observed["C1"][i][
                            "false_attachment"
                        ]
                        - observed[control][i][
                            "false_attachment"
                        ]
                        for i in ids
                    ),
            }

    transfer_gain = all(

        comparisons["TRANSFER"][name][
            "gain_count"
        ] > 0

        for name in ("C0", "C2", "C3")
    )

    no_observed_regression = all(

        result["regression_count"] == 0

        for group in comparisons.values()
        for result in group.values()
    )

    evidence_core = {

        "experiment_sha256":
            _digest(experiment),

        "configuration_sha256s": {

            name: _digest(rows)

            for name, rows
            in observed.items()
        },

        "comparisons":
            comparisons,
    }

    return _envelope(
        "X99_LEARNING_EVIDENCE",
        {
            "status":
                "DECLARED_EVIDENCE_ASSEMBLED",

            "evidence":
                evidence_core,

            "evidence_sha256":
                _digest(evidence_core),

            "declared_transfer_gain":
                transfer_gain,

            "no_declared_regression":
                no_observed_regression,

            "complete_case_coverage":
                True,

            "observation_origin":
                "CALLER_SUPPLIED",

            "actual_interventions_verified":
                False,

            "isolated_execution_verified":
                False,

            "independent_causal_proof":
                False,

            "native_learning_completed":
                False,

            "method_admission":
                "HOLD",

            "native_memory_written":
                False,
        }
    )
