
"""Source-bound semantic response planning.

The plan preserves the distinction between understood
relations and independently established propositions.

Explicit relations are prepared for native X60 realization.
No external model and no fact promotion.
"""

from copy import deepcopy
from pathlib import Path
import hashlib
import json
import unicodedata

from .native_response_evidence_context import (
    validate_native_response_context,
)


HERE = Path(__file__).resolve().parent

CONTRACT_SHA256 = "55880e50f68e8b7fe4322bb20251afbaf359280631a5d707a6a9d56ab0d5948a"

MAX_RELATIONS = 32
MAX_TEXT = 4096
MAX_PLAN_BYTES = 2 * 1024 * 1024
MAX_DEPENDENCIES = 16


def _encode(value):

    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")


def _digest(value):

    return hashlib.sha256(
        _encode(value)
    ).hexdigest()


def _boundary():

    return {
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "verified_fact": False,
        "memory_write": False,
        "method_promotion": False,
    }


def _hold(reason, **details):

    return {
        "status": "HOLD",
        "reason": reason,
        **details,
        **_boundary(),
    }


def load_semantic_plan_contract():

    raw = (
        HERE / "NATIVE_SEMANTIC_PLAN_CONTRACT.json"
    ).read_bytes()

    actual = hashlib.sha256(raw).hexdigest()

    if actual != CONTRACT_SHA256:
        raise ValueError("SEMANTIC_PLAN_CONTRACT_HASH_INVALID")

    return json.loads(raw)


# ==================================================
# 5. SOURCE EVIDENCE INDEX
# ==================================================

def build_response_evidence_index(response_context):

    validated = validate_native_response_context(
        response_context
    )

    if validated.get("status") != (
        "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE"
    ):
        raise ValueError("RESPONSE_CONTEXT_NOT_VALIDATED")

    body = response_context["context"]

    index = {}

    for organ in (

        body["native_evidence_organs"]

        + body["additional_engine_observations"]
    ):

        if organ.get("payload") is None:
            continue

        digest = organ["source_result_sha256"]

        if digest != _digest(organ["payload"]):
            raise ValueError("ORGAN_SOURCE_HASH_INVALID")

        index.setdefault(digest, []).append({

            "organ": organ["organ"],

            "availability": organ["availability"],

            "payload": organ["payload"],
        })

    return index


def _resolve_path(payload, path):

    if not isinstance(path, list) or len(path) > 24:
        raise ValueError("EVIDENCE_PATH_INVALID")

    value = payload

    for component in path:

        if isinstance(value, dict):

            if not isinstance(component, str):
                raise ValueError("EVIDENCE_MAPPING_KEY_INVALID")

            value = value[component]

        elif isinstance(value, list):

            if (
                type(component) is not int
                or not 0 <= component < len(value)
            ):
                raise ValueError("EVIDENCE_INDEX_INVALID")

            value = value[component]

        else:
            raise ValueError("EVIDENCE_PATH_NOT_TRAVERSABLE")

    return value


# ==================================================
# 6. EXACT NATIVE RELATION VALIDATION
# ==================================================

def _normalized_text(value, field, allow_empty=False):

    if not isinstance(value, str):
        raise ValueError("RELATION_TEXT_REQUIRED:" + field)

    value = unicodedata.normalize("NFC", value)

    if len(value) > MAX_TEXT:
        raise ValueError("RELATION_TEXT_BUDGET:" + field)

    if not allow_empty and not value.strip():
        raise ValueError("RELATION_TEXT_EMPTY:" + field)

    if any(ord(char) < 32 for char in value):
        raise ValueError("RELATION_CONTROL_CHARACTER:" + field)

    return value


def normalize_native_relation(relation):

    if not isinstance(relation, dict):
        raise TypeError("RELATION_MAPPING_REQUIRED")

    required = {
        "subject",
        "verb_lemma",
    }

    allowed = required | {
        "obj",
        "mood",
        "tense",
        "aspect",
        "is_pronominal",
        "polarity",
        "person",
        "number",
        "gender",
    }

    if not required <= set(relation):
        raise ValueError("RELATION_REQUIRED_FIELDS_MISSING")

    if set(relation) - allowed:
        raise ValueError("RELATION_UNKNOWN_FIELDS")

    # Preserve the actual defaults of the X60 producer.
    # No agreement inference is claimed by this adapter.

    defaults = {

        "obj": "",

        "mood": "indicative",

        "tense": "present",

        "aspect": "simple",

        "is_pronominal": False,

        "polarity": "affirmative",

        "person": "3",

        "number": "sg",

        "gender": "masc",
    }

    row = {
        **defaults,
        **deepcopy(relation),
    }

    for key in row:

        if key == "is_pronominal":

            if type(row[key]) is not bool:
                raise ValueError("PRONOMINAL_FLAG_INVALID")

        else:

            row[key] = _normalized_text(

                row[key],

                key,

                allow_empty=(key == "obj"),
            )

    if row["person"] not in {"1", "2", "3"}:
        raise ValueError("PERSON_INVALID")

    if row["number"] not in {"sg", "pl"}:
        raise ValueError("NUMBER_INVALID")

    if row["gender"] not in {"masc", "fem"}:
        raise ValueError("GENDER_INVALID")

    if row["polarity"] not in {
        "affirmative", "negative"
    }:
        raise ValueError("POLARITY_INVALID")

    return row


# ==================================================
# 7. PRESERVE RELATION PROVENANCE
# ==================================================

def bind_relation_evidence(
    relation,
    references,
    evidence_index,
):

    if not isinstance(references, list):
        raise ValueError("RELATION_EVIDENCE_LIST_REQUIRED")

    if not 1 <= len(references) <= MAX_DEPENDENCIES:
        raise ValueError("RELATION_EVIDENCE_BUDGET")

    bound = []

    for reference in references:

        required = {
            "source_result_sha256",
            "source_path",
            "relation_field",
        }

        if (
            not isinstance(reference, dict)
            or set(reference) != required
        ):
            raise ValueError("RELATION_REFERENCE_SCHEMA_INVALID")

        digest = reference["source_result_sha256"]

        sources = evidence_index.get(digest, [])

        if not sources:
            raise ValueError("RELATION_EVIDENCE_UNKNOWN")

        field = reference["relation_field"]

        if field not in relation:
            raise ValueError("RELATION_FIELD_REFERENCE_UNKNOWN")

        observed = _resolve_path(

            sources[0]["payload"],

            reference["source_path"],
        )

        expected = relation[field]

        if type(observed) is not type(expected):
            raise ValueError("RELATION_EVIDENCE_TYPE_DIVERGENCE")

        if isinstance(observed, str):

            observed = unicodedata.normalize(
                "NFC",
                observed,
            )

        if observed != expected:
            raise ValueError("RELATION_EVIDENCE_VALUE_DIVERGENCE")

        bound.append({

            **deepcopy(reference),

            "producer_organs": sorted({

                source["organ"]

                for source in sources
            }),

            "exact_source_value_match": True,

            "source_observation_available": any(

                source["availability"] ==
                "OBSERVATION_AVAILABLE"

                for source in sources
            ),

            "semantic_truth_established": False,
        })

    return bound


# ==================================================
# 8. PLAN INDIVIDUAL PROPOSITIONS
# ==================================================

def build_response_proposition(
    proposition,
    evidence_index,
):

    contract = load_semantic_plan_contract()

    required = {
        "proposition_id",
        "relation",
        "epistemic_mode",
        "evidence_refs",
    }

    allowed = required | {
        "depends_on",
        "response_role",
    }

    if not isinstance(proposition, dict):
        raise ValueError("PROPOSITION_MAPPING_REQUIRED")

    if not required <= set(proposition):
        raise ValueError("PROPOSITION_FIELDS_MISSING")

    if set(proposition) - allowed:
        raise ValueError("PROPOSITION_FIELDS_UNKNOWN")

    identifier = proposition["proposition_id"]

    if (
        not isinstance(identifier, str)
        or not identifier
        or len(identifier) > 128
    ):
        raise ValueError("PROPOSITION_IDENTIFIER_INVALID")

    mode = proposition["epistemic_mode"]

    if mode not in contract["epistemic_modes"]:
        raise ValueError("PROPOSITION_EPISTEMIC_MODE_INVALID")

    relation = normalize_native_relation(
        proposition["relation"]
    )

    references = bind_relation_evidence(

        relation,

        proposition["evidence_refs"],

        evidence_index,
    )

    grounded_fields = {

        item["relation_field"]

        for item in references

        if item["source_observation_available"]
    }

    # The subject, predicate and nonempty object must
    # all be attached to actual source values.

    necessary = {
        "subject",
        "verb_lemma",
    }

    if relation["obj"]:
        necessary.add("obj")

    lexical_grounding_complete = (
        necessary <= grounded_fields
    )

    dependencies = proposition.get(
        "depends_on",
        [],
    )

    if (
        not isinstance(dependencies, list)
        or len(dependencies) > MAX_DEPENDENCIES
        or any(
            not isinstance(item, str) or not item
            for item in dependencies
        )
        or len(dependencies) != len(set(dependencies))
    ):
        raise ValueError("PROPOSITION_DEPENDENCY_INVALID")

    role = proposition.get(
        "response_role",
        "BODY",
    )

    if role not in {
        "INTRODUCTION",
        "BODY",
        "QUALIFICATION",
        "CONCLUSION",
    }:
        raise ValueError("PROPOSITION_ROLE_INVALID")

    return {

        "proposition_id": identifier,

        "relation": relation,

        "explicit_relation_fields":
            sorted(proposition["relation"]),

        "defaulted_relation_fields":
            sorted(
                set(relation)
                - set(proposition["relation"])
            ),

        "epistemic_mode": mode,

        "evidence_refs": references,

        "grounded_relation_fields":
            sorted(grounded_fields),

        "lexical_grounding_complete":
            lexical_grounding_complete,

        "depends_on": dependencies,

        "response_role": role,

        "realization_candidate":
            lexical_grounding_complete
            and mode != "UNRESOLVED",

        "unqualified_assertion_allowed":
            False,

        "epistemic_qualification_required":
            True,

        "verified_fact":
            False,

        "logical_entailment_proven":
            False,
    }


# ==================================================
# 9. DETERMINISTIC PROPOSITION ORDERING
# ==================================================

def order_response_propositions(propositions):

    inventory = {}

    for proposition in propositions:

        identifier = proposition["proposition_id"]

        if identifier in inventory:
            raise ValueError("DUPLICATE_PROPOSITION_ID")

        inventory[identifier] = proposition

    for item in propositions:

        for dependency in item["depends_on"]:

            if dependency not in inventory:
                raise ValueError("UNKNOWN_PROPOSITION_DEPENDENCY")

            if dependency == item["proposition_id"]:
                raise ValueError("SELF_REFERENTIAL_PROPOSITION")

    ordered = []
    remaining = list(propositions)
    emitted = set()

    roles = {

        "INTRODUCTION": 0,

        "BODY": 1,

        "QUALIFICATION": 2,

        "CONCLUSION": 3,
    }

    positions = {

        item["proposition_id"]: index

        for index, item in enumerate(propositions)
    }

    while remaining:

        ready = [

            item

            for item in remaining

            if set(item["depends_on"]) <= emitted
        ]

        if not ready:
            raise ValueError("CYCLIC_PROPOSITION_DEPENDENCIES")

        ready.sort(
            key=lambda item: (

                roles[item["response_role"]],

                positions[item["proposition_id"]],
            )
        )

        selected = ready[0]

        ordered.append(selected)

        emitted.add(selected["proposition_id"])

        remaining.remove(selected)

    return ordered


# ==================================================
# 10. BUILD NATIVE SEMANTIC RESPONSE PLAN
# ==================================================

def build_native_semantic_response_plan(
    response_context,
    intent,
    propositions,
):

    try:

        contract = load_semantic_plan_contract()

        if intent not in contract["response_intents"]:
            return _hold("RESPONSE_INTENT_UNSUPPORTED")

        if not isinstance(propositions, list):
            return _hold("PROPOSITION_LIST_REQUIRED")

        if not 1 <= len(propositions) <= MAX_RELATIONS:
            return _hold("PROPOSITION_BUDGET_INVALID")

        evidence_index = build_response_evidence_index(
            response_context
        )

        normalized = [

            build_response_proposition(

                item,

                evidence_index,
            )

            for item in propositions
        ]

        ordered = order_response_propositions(
            normalized
        )

        body = response_context["context"]

        available = [

            item["proposition_id"]

            for item in ordered

            if item["realization_candidate"]
        ]

        unresolved = [

            item["proposition_id"]

            for item in ordered

            if not item["realization_candidate"]
        ]

        plan = {

            "schema":
                "F10_NATIVE_SEMANTIC_RESPONSE_PLAN_V1",

            "response_context_sha256":
                response_context["context_sha256"],

            "user_text_sha256":
                body["user_text_sha256"],

            "language":
                body["language"],

            "intent":
                intent,

            "ordered_propositions":
                ordered,

            "realization_candidate_ids":
                available,

            "unresolved_proposition_ids":
                unresolved,

            "intent_origin":
                "EXPLICIT_TYPED_REQUEST",

            "automatic_intent_inference":
                False,

            "proposition_grounding":
                "EXACT_FIELD_VALUE_REFERENCES",

            "relational_entailment_proven":
                False,

            "native_realization_performed":
                False,

            "verified_fact_admission":
                False,

            "external_model_called":
                False,

            **_boundary(),
        }

        encoded = _encode(plan)

        if len(encoded) > MAX_PLAN_BYTES:
            return _hold("SEMANTIC_RESPONSE_PLAN_BUDGET")

        return {

            "status": (

                "NATIVE_SEMANTIC_RESPONSE_PLAN_AVAILABLE"

                if available and not unresolved

                else "HOLD"
            ),

            "plan":
                plan,

            "plan_sha256":
                hashlib.sha256(encoded).hexdigest(),

            "proposition_count":
                len(ordered),

            "realization_candidate_count":
                len(available),

            "unresolved_proposition_count":
                len(unresolved),

            "native_response_generated":
                False,

            "epistemic_qualification_required":
                True,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 11. PREPARE NATIVE X60 REALIZATION CONTRACT
# ==================================================

def prepare_native_realization_inputs(
    response_context,
    semantic_plan,
):

    try:

        validated = validate_native_response_context(
            response_context
        )

        if validated.get("status") != (
            "NATIVE_RESPONSE_CONTEXT_INTEGRITY_AVAILABLE"
        ):
            return validated

        if semantic_plan.get("status") != (
            "NATIVE_SEMANTIC_RESPONSE_PLAN_AVAILABLE"
        ):
            return _hold("SEMANTIC_PLAN_NOT_AVAILABLE")

        plan = semantic_plan["plan"]

        if _digest(plan) != semantic_plan["plan_sha256"]:
            return _hold("SEMANTIC_PLAN_HASH_DIVERGENCE")

        if plan["response_context_sha256"] != (
            response_context["context_sha256"]
        ):
            return _hold("PLAN_CONTEXT_BINDING_DIVERGENCE")

        index = build_response_evidence_index(
            response_context
        )

        inputs = []

        for proposition in plan["ordered_propositions"]:

            if proposition.get("verified_fact") is not False:
                return _hold("PROPOSITION_FACT_BOUNDARY_INVALID")

            if proposition.get(
                "unqualified_assertion_allowed"
            ) is not False:
                return _hold("UNQUALIFIED_ASSERTION_NOT_ALLOWED")

            if not proposition.get("realization_candidate"):
                return _hold("UNRESOLVED_PROPOSITION")

            relation = normalize_native_relation(
                proposition["relation"]
            )

            references = [

                {
                    key: item[key]

                    for key in (

                        "source_result_sha256",

                        "source_path",

                        "relation_field",
                    )
                }

                for item in proposition["evidence_refs"]
            ]

            rebound = bind_relation_evidence(

                relation,

                references,

                index,
            )

            grounded = {

                item["relation_field"]

                for item in rebound

                if item["source_observation_available"]
            }

            needed = {
                "subject",
                "verb_lemma",
            }

            if relation["obj"]:
                needed.add("obj")

            if not needed <= grounded:
                return _hold("REALIZATION_EVIDENCE_INCOMPLETE")

            inputs.append({

                "proposition_id":
                    proposition["proposition_id"],

                "producer":
                    "realize_semantic_relation",

                "arguments": {

                    **relation,

                    "lang":
                        plan["language"],
                },

                "epistemic_mode":
                    proposition["epistemic_mode"],

                "epistemic_qualification_required":
                    True,

                "unqualified_output_permitted":
                    False,

                "evidence_refs":
                    rebound,
            })

        result = {

            "semantic_plan_sha256":
                semantic_plan["plan_sha256"],

            "response_context_sha256":
                response_context["context_sha256"],

            "realization_inputs":
                inputs,
        }

        return {

            "status":
                "NATIVE_REALIZATION_INPUTS_AVAILABLE",

            "body":
                result,

            "inputs_sha256":
                _digest(result),

            "native_realizer_invoked":
                False,

            "native_response_generated":
                False,

            "epistemic_qualification_required":
                True,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )



def construct_source_bound_response_propositions(
    response_context,
    relation_contracts,
):

    """Project complete relations from explicit evidence paths."""

    from copy import deepcopy

    try:

        if not isinstance(relation_contracts, list):

            return _hold(
                "RELATION_CONTRACT_LIST_REQUIRED"
            )

        if not 1 <= len(relation_contracts) <= MAX_RELATIONS:

            return _hold(
                "RELATION_CONTRACT_BUDGET"
            )

        evidence_index = build_response_evidence_index(
            response_context
        )

        propositions = []

        relation_fields = {

            "subject",

            "verb_lemma",

            "obj",

            "mood",

            "tense",

            "aspect",

            "person",

            "number",

            "gender",

            "is_pronominal",

            "polarity",
        }

        for item in relation_contracts:

            if not isinstance(item, dict):

                return _hold(
                    "RELATION_CONTRACT_MAPPING_REQUIRED"
                )

            required = {

                "proposition_id",

                "source_result_sha256",

                "relation_source_path",

                "epistemic_mode",
            }

            if not required <= set(item):

                return _hold(
                    "RELATION_SOURCE_CONTRACT_INCOMPLETE"
                )

            source_hash = item["source_result_sha256"]

            sources = evidence_index.get(
                source_hash,
                [],
            )

            available = [

                source

                for source in sources

                if source.get("availability") == (
                    "OBSERVATION_AVAILABLE"
                )
            ]

            if not available:

                return _hold(
                    "NATIVE_RELATION_SOURCE_UNAVAILABLE"
                )

            path = item["relation_source_path"]

            if not isinstance(path, list):

                return _hold(
                    "RELATION_SOURCE_PATH_INVALID"
                )

            if len(path) > 24:

                return _hold(
                    "RELATION_SOURCE_PATH_BUDGET"
                )

            values = [

                _resolve_path(
                    source["payload"],
                    path,
                )

                for source in available
            ]

            relation = values[0]

            if any(
                other != relation
                for other in values
            ):

                return _hold(
                    "RELATION_SOURCE_ALTERNATIVES_DIVERGE"
                )

            if not isinstance(relation, dict):

                return _hold(
                    "NATIVE_RELATION_MAPPING_REQUIRED"
                )

            # Never complete missing tense, polarity,
            # agreement or modality from arbitrary defaults.

            if not relation_fields <= set(relation):

                return _hold(

                    "NATIVE_RELATION_FEATURES_INCOMPLETE",

                    missing_fields=sorted(
                        relation_fields - set(relation)
                    ),
                )

            if set(relation) != relation_fields:

                return _hold(
                    "NATIVE_RELATION_ADDITIONAL_SCOPE_UNRESOLVED"
                )

            relation = {

                field: deepcopy(relation[field])

                for field in sorted(relation_fields)
            }

            normalized = normalize_native_relation(
                relation
            )

            if normalized != relation:

                return _hold(
                    "NATIVE_RELATION_NORMALIZATION_DIVERGENCE"
                )

            references = [

                {

                    "source_result_sha256":
                        source_hash,

                    "source_path":
                        path + [field],

                    "relation_field":
                        field,
                }

                for field in sorted(relation_fields)
            ]

            if len(references) > MAX_DEPENDENCIES:

                return _hold(
                    "COMPLETE_RELATION_EVIDENCE_BUDGET"
                )

            # A relation comes from one complete source.
            # No cross-source recombination of lexical fields.

            proposition = {

                "proposition_id":
                    item["proposition_id"],

                "relation":
                    relation,

                "epistemic_mode":
                    item["epistemic_mode"],

                "evidence_refs":
                    references,

                "depends_on":
                    deepcopy(
                        item.get("depends_on", [])
                    ),

                "response_role":
                    item.get("response_role", "BODY"),
            }

            checked = build_response_proposition(

                proposition,

                evidence_index,
            )

            if not checked.get(
                "realization_candidate"
            ):

                return _hold(
                    "NATIVE_PROPOSITION_UNRESOLVED"
                )

            if set(
                checked["grounded_relation_fields"]
            ) != relation_fields:

                return _hold(
                    "COMPLETE_RELATION_GROUNDING_UNRESOLVED"
                )

            propositions.append(proposition)

        body = {

            "response_context_sha256":
                response_context["context_sha256"],

            "propositions":
                propositions,

            "proposition_count":
                len(propositions),

            "all_relation_fields_source_bound":
                True,

            "cross_source_relation_recombination":
                False,

            "missing_grammatical_features_invented":
                False,

            "epistemic_mode_origin":
                "EXPLICIT_TYPED_CONTRACT",

            "logical_entailment_certified":
                False,

            "answer_relevance_certified":
                False,
        }

        return {

            "status":
                "SOURCE_BOUND_RESPONSE_PROPOSITIONS_AVAILABLE",

            "body":
                body,

            "proposition_projection_sha256":
                _digest(body),

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
