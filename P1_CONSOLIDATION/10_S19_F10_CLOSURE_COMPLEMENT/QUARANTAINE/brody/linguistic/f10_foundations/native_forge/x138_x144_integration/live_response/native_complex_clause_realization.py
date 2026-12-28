
"""Source-bound complex clause realization using X72.

No new grammatical generator.
No automatic recombination of independent predicates.
Unsupported structures remain explicit.
"""

from pathlib import Path
from copy import deepcopy
from importlib import import_module

import hashlib
import json

from .native_semantic_response_planning import (
    prepare_native_realization_inputs,
)


HERE = Path(__file__).resolve().parent

CONTRACT_SHA256 = "f2a607d9ebfc64c175194eda38bbd4b4278cf0b0a5cbaa8ad94880e6d3d20ca3"

MAX_DEPTH = 16
MAX_LEAVES = 32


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


def _sha(raw):

    return hashlib.sha256(raw).hexdigest()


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


def load_x72_clause_bindings():

    raw = (
        HERE / "NATIVE_X72_CLAUSE_BINDINGS.json"
    ).read_bytes()

    if _sha(raw) != CONTRACT_SHA256:
        raise ValueError("X72_CLAUSE_BINDING_HASH_INVALID")

    return json.loads(raw)


def resolve_x72_realizer(extended=False):

    if type(extended) is not bool:
        raise ValueError("EXTENDED_REALIZER_SWITCH_INVALID")

    bindings = load_x72_clause_bindings()

    for filename, row in bindings[
        "historical_sources"
    ].items():

        path = HERE / "x72_native" / filename

        if _sha(path.read_bytes()) != row["adapted_sha256"]:

            raise ValueError(
                "X72_RUNTIME_SOURCE_CHANGED:" + filename
            )

    lexical = import_module(
        "brody.linguistic.lexical_corpus"
    )

    if _sha(
        Path(lexical.__file__).read_bytes()
    ) != bindings["canonical_lexical_corpus_sha256"]:

        raise ValueError("X72_LEXICAL_CORPUS_SOURCE_CHANGED")

    module = import_module(
        __package__ + ".x72_native.native_clause_realization"
    )

    expected = (
        HERE / "x72_native/native_clause_realization.py"
    ).resolve()

    if Path(module.__file__).resolve() != expected:

        raise ValueError("X72_IMPORT_ORIGIN_DIVERGENCE")

    name = (

        "realize_extended_clause_tree"

        if extended

        else "realize_clause_tree"
    )

    return getattr(module, name)


# ==================================================
# 4. VALIDATE ORIGINAL X72 TREE STRUCTURE
# ==================================================

def validate_x72_clause_tree(
    tree,
    language,
    *,
    extended=False,
):

    try:

        if language not in {"fr", "en"}:
            return _hold("X72_LANGUAGE_UNSUPPORTED")

        bindings = load_x72_clause_bindings()

        allowed = set(bindings["base_fields"])

        if extended:
            allowed.update(bindings["extended_fields"])

        connectors = set(bindings["connectors"])

        leaves = []
        edges = []

        def visit(node, path, depth):

            if depth > MAX_DEPTH:
                raise ValueError("X72_TREE_DEPTH_EXCEEDED")

            if not isinstance(node, dict):
                raise ValueError("X72_TREE_NODE_INVALID")

            if "connector" in node:

                if set(node) != {
                    "connector", "left", "right"
                }:

                    raise ValueError(
                        "X72_BINARY_CLAUSE_SCHEMA_INVALID"
                    )

                connector = node["connector"]

                if connector not in connectors:

                    raise ValueError(
                        "X72_CONNECTOR_UNSUPPORTED"
                    )

                edges.append({

                    "path":
                        list(path),

                    "connector":
                        connector,
                })

                visit(
                    node["left"],
                    path + ("left",),
                    depth + 1,
                )

                visit(
                    node["right"],
                    path + ("right",),
                    depth + 1,
                )

                return

            if not {
                "subject", "verb_lemma"
            } <= set(node):

                raise ValueError("X72_LEAF_INCOMPLETE")

            if set(node) - allowed:

                raise ValueError(
                    "X72_LEAF_FIELDS_UNSUPPORTED"
                )

            if any(
                not isinstance(value, str)
                for value in node.values()
            ):

                raise ValueError("X72_LEAF_VALUE_INVALID")

            if not node["subject"].strip():
                raise ValueError("X72_SUBJECT_EMPTY")

            if not node["verb_lemma"].strip():
                raise ValueError("X72_LEMMA_EMPTY")

            if extended:

                voice = node.get("voice", "active")
                act = node.get("surface_act", "declarative")

                if voice not in {
                    "active", "passive"
                }:
                    raise ValueError("X72_VOICE_UNSUPPORTED")

                if act not in {
                    "declarative", "interrogative"
                }:
                    raise ValueError("X72_SURFACE_ACT_UNSUPPORTED")

                # Historical passive auxiliary selection is
                # only reliable in this bounded third-person route.

                if voice == "passive":

                    if node.get("person", "3") != "3":

                        raise ValueError(
                            "X72_PASSIVE_PERSON_UNSUPPORTED"
                        )

                    if node.get("obj"):

                        raise ValueError(
                            "X72_PASSIVE_OBJECT_NOT_REPRESENTED"
                        )

                elif node.get("agent"):

                    raise ValueError(
                        "X72_ACTIVE_AGENT_FIELD_NOT_CONSUMED"
                    )

                # The historical extended active-declarative
                # branch does not forward gender to X60.
                if voice == "active" and "gender" in node:

                    if node["gender"] != "masc":

                        raise ValueError(
                            "X72_ACTIVE_GENDER_NOT_PRESERVED"
                        )

            leaves.append({

                "path":
                    list(path),

                "relation":
                    deepcopy(node),

                "relation_sha256":
                    _digest(node),
            })

            if len(leaves) > MAX_LEAVES:

                raise ValueError("X72_TREE_LEAF_BUDGET")

        visit(tree, (), 1)

        return {

            "status":
                "X72_CLAUSE_TREE_STRUCTURE_AVAILABLE",

            "tree_sha256":
                _digest(tree),

            "leaf_count":
                len(leaves),

            "connector_count":
                len(edges),

            "leaves":
                leaves,

            "connectors":
                edges,

            "structural_scope_preserved":
                True,

            "linguistic_correctness_certified":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 5. BUILD CLAUSE TREE FROM GROUNDED PROPOSITIONS
# ==================================================

def build_native_clause_response_plan(
    response_context,
    semantic_plan,
    composition,
):

    try:

        prepared = prepare_native_realization_inputs(

            response_context,

            semantic_plan,
        )

        if prepared.get("status") != (
            "NATIVE_REALIZATION_INPUTS_AVAILABLE"
        ):
            return prepared

        body = prepared["body"]

        if _digest(body) != prepared["inputs_sha256"]:
            return _hold("NATIVE_INPUT_HASH_INVALID")

        inputs = body["realization_inputs"]

        by_id = {}

        for item in inputs:

            identifier = item["proposition_id"]

            if identifier in by_id:
                return _hold("DUPLICATE_PROPOSITION_ID")

            by_id[identifier] = item

        used = []
        relation_bindings = []

        def visit(node, path=(), depth=1):

            if depth > MAX_DEPTH:
                raise ValueError("COMPOSITION_DEPTH_EXCEEDED")

            if not isinstance(node, dict):
                raise ValueError("COMPOSITION_NODE_INVALID")

            if set(node) == {"proposition_id"}:

                identifier = node["proposition_id"]

                if identifier not in by_id:
                    raise ValueError("UNKNOWN_PROPOSITION")

                if identifier in used:
                    raise ValueError("REPEATED_PROPOSITION")

                item = by_id[identifier]

                arguments = deepcopy(item["arguments"])

                arguments.pop("lang", None)

                # The historical base tree cannot represent
                # arbitrary mood or reflexive constructions.

                if arguments.pop("mood") != "indicative":

                    raise ValueError(
                        "NON_INDICATIVE_CLAUSE_UNSUPPORTED"
                    )

                if arguments.pop("is_pronominal") is not False:

                    raise ValueError(
                        "PRONOMINAL_CLAUSE_UNSUPPORTED"
                    )

                gender = arguments.pop("gender")

                if gender != "masc":

                    raise ValueError(
                        "BASE_CLAUSE_GENDER_NOT_PRESERVED"
                    )

                used.append(identifier)

                relation_bindings.append({

                    "path":
                        list(path),

                    "proposition_id":
                        identifier,

                    "relation_sha256":
                        _digest(arguments),

                    "epistemic_mode":
                        item["epistemic_mode"],

                    "epistemic_qualification_required":
                        True,

                    "evidence_refs":
                        item["evidence_refs"],
                })

                return arguments

            if set(node) != {
                "connector", "left", "right"
            }:

                raise ValueError("COMPOSITION_SCHEMA_INVALID")

            if node["connector"] not in {
                "and", "but", "because", "when"
            }:

                raise ValueError(
                    "COMPOSITION_CONNECTOR_UNSUPPORTED"
                )

            return {

                "connector":
                    node["connector"],

                "left":
                    visit(
                        node["left"],
                        path + ("left",),
                        depth + 1,
                    ),

                "right":
                    visit(
                        node["right"],
                        path + ("right",),
                        depth + 1,
                    ),
            }

        tree = visit(composition)

        if set(used) != set(by_id):

            return _hold(

                "CLAUSE_COMPOSITION_INCOMPLETE",

                missing_proposition_ids=sorted(
                    set(by_id) - set(used)
                ),
            )

        # Preserve the planner's dependency ordering.
        # Do not silently reorder propositions in the tree.

        expected_order = [

            item["proposition_id"]

            for item in inputs
        ]

        if used != expected_order:

            return _hold(
                "CLAUSE_DEPENDENCY_ORDER_DIVERGENCE"
            )

        language = semantic_plan["plan"]["language"]

        validation = validate_x72_clause_tree(

            tree,

            language,

            extended=False,
        )

        if validation.get("status") != (
            "X72_CLAUSE_TREE_STRUCTURE_AVAILABLE"
        ):
            return validation

        plan = {

            "schema":
                "F10_NATIVE_CLAUSE_RESPONSE_PLAN_V1",

            "response_context_sha256":
                response_context["context_sha256"],

            "semantic_plan_sha256":
                semantic_plan["plan_sha256"],

            "language":
                language,

            "tree":
                tree,

            "tree_sha256":
                _digest(tree),

            "composition":
                deepcopy(composition),

            "relation_bindings":
                relation_bindings,

            "proposition_order":
                used,

            "composition_origin":
                "EXPLICIT_TYPED_COMPOSITION",

            "connectors_semantically_certified":
                False,

            "all_propositions_preserved":
                True,

            "epistemic_qualification_required":
                True,

            **_boundary(),
        }

        return {

            "status":
                "NATIVE_CLAUSE_RESPONSE_PLAN_AVAILABLE",

            "plan":
                plan,

            "plan_sha256":
                _digest(plan),

            "native_realizer_invoked":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 6. INVOKE EXACT HISTORICAL X72 REALIZER
# ==================================================

def realize_native_clause_tree(
    tree,
    language,
    *,
    extended=False,
):

    try:

        validation = validate_x72_clause_tree(

            tree,

            language,

            extended=extended,
        )

        if validation.get("status") != (
            "X72_CLAUSE_TREE_STRUCTURE_AVAILABLE"
        ):
            return validation

        realizer = resolve_x72_realizer(
            extended=extended
        )

        result = realizer(

            deepcopy(tree),

            language=language,
        )

        if not isinstance(result, dict):
            return _hold("X72_RESULT_SCHEMA_INVALID")

        if result.get("decision_authority") != "KX108_ONLY":
            return _hold("X72_AUTHORITY_INVALID")

        if result.get("is_world_fact_established") is not False:
            return _hold("X72_FACT_BOUNDARY_INVALID")

        text = result.get("text")

        limitations = result.get("limitation_reason")

        if (
            not isinstance(text, str)
            or not text.strip()
            or limitations is not None
        ):

            return _hold(

                "X72_NATIVE_LINGUISTIC_LIMITATION",

                native_result=result,

                native_realizer_invoked=True,
            )

        clauses = result.get("clauses")

        if not isinstance(clauses, list):
            return _hold("X72_CLAUSE_RESULT_INVALID")

        if len(clauses) != validation["leaf_count"]:

            return _hold(
                "X72_REALIZED_CLAUSE_COUNT_DIVERGENCE"
            )

        body = {

            "language":
                language,

            "tree_sha256":
                validation["tree_sha256"],

            "native_result":
                result,

            "native_result_sha256":
                _digest(result),

            "realized_text":
                text,

            "native_clause_count":
                len(clauses),

            "historical_producer":
                (
                    "realize_extended_clause_tree"

                    if extended

                    else "realize_clause_tree"
                ),

            "semantic_equivalence_certified":
                False,
        }

        return {

            "status":
                "X72_NATIVE_CLAUSE_REALIZATION_AVAILABLE",

            "body":
                body,

            "realization_sha256":
                _digest(body),

            "native_realizer_invoked":
                True,

            "epistemic_qualification_complete":
                False,

            "final_answer_available":
                False,

            "external_model_called":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 7. CONSUME SOURCE-BOUND CLAUSE RESPONSE PLAN
# ==================================================

def realize_native_clause_response_plan(
    response_context,
    semantic_plan,
    clause_plan,
):

    try:

        if clause_plan.get("status") != (
            "NATIVE_CLAUSE_RESPONSE_PLAN_AVAILABLE"
        ):

            return _hold(
                "NATIVE_CLAUSE_RESPONSE_PLAN_REQUIRED"
            )

        plan = clause_plan["plan"]

        if _digest(plan) != clause_plan["plan_sha256"]:

            return _hold("CLAUSE_PLAN_HASH_INVALID")

        rebuilt = build_native_clause_response_plan(

            response_context,

            semantic_plan,

            plan["composition"],
        )

        if rebuilt.get("status") != (
            "NATIVE_CLAUSE_RESPONSE_PLAN_AVAILABLE"
        ):
            return rebuilt

        if rebuilt["plan_sha256"] != (
            clause_plan["plan_sha256"]
        ):

            return _hold("CLAUSE_PLAN_REBUILD_DIVERGENCE")

        realized = realize_native_clause_tree(

            plan["tree"],

            plan["language"],

            extended=False,
        )

        return {

            "status": (

                "NATIVE_COMPLEX_RESPONSE_CANDIDATE_AVAILABLE"

                if realized.get("status") == (
                    "X72_NATIVE_CLAUSE_REALIZATION_AVAILABLE"
                )

                else "HOLD"
            ),

            "clause_plan":
                clause_plan,

            "native_realization":
                realized,

            "relation_bindings":
                plan["relation_bindings"],

            "native_connectors_preserved":
                True,

            "connective_entailment_proven":
                False,

            "epistemic_qualification_required":
                True,

            "final_answer_available":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )


# ==================================================
# 8. PRESERVE COMPLEX NATIVE FRAME STRUCTURES
# ==================================================

def prepare_complex_native_frame_context(
    frame_context,
    joint_morphology=None,
):

    try:

        if frame_context.get("status") != (
            "NATIVE_FRAME_RESPONSE_CONTEXT_AVAILABLE"
        ):
            return _hold("NATIVE_FRAME_CONTEXT_REQUIRED")

        body = frame_context["body"]

        if _digest(body) != frame_context[
            "context_sha256"
        ]:
            return _hold("FRAME_CONTEXT_HASH_INVALID")

        record = body["native_frame"]

        frame = record["frame"]

        if _digest(frame) != record["frame_sha256"]:
            return _hold("NATIVE_FRAME_HASH_INVALID")

        joint_ref = None

        if joint_morphology is not None:

            joint_body = joint_morphology.get("body")

            if isinstance(joint_body, dict):

                if _digest(joint_body) != joint_morphology.get(
                    "context_sha256"
                ):

                    return _hold("JOINT_MORPHOLOGY_HASH_INVALID")

                if joint_body.get("frame_context_sha256") != (
                    frame_context["context_sha256"]
                ):

                    return _hold(
                        "JOINT_MORPHOLOGY_FRAME_DIVERGENCE"
                    )

                joint_ref = joint_morphology["context_sha256"]

        preserved = {

            key: deepcopy(frame.get(key))

            for key in (

                "predicate_units",

                "relations",

                "coordinations",

                "operator_scopes",

                "participant_configurations",

                "oblique_arguments",

                "manner_modifiers",

                "constraints",

                "contradictions",

                "unresolved_references",

                "native_semantic_closure",
            )
        }

        complex_structure = any(

            preserved.get(key)

            for key in (

                "relations",

                "coordinations",

                "operator_scopes",

                "oblique_arguments",

                "manner_modifiers",
            )
        )

        result = {

            "frame_context_sha256":
                frame_context["context_sha256"],

            "native_frame_sha256":
                record["frame_sha256"],

            "joint_morphology_sha256":
                joint_ref,

            "preserved_native_structure":
                preserved,

            "complex_structure_observed":
                bool(complex_structure),

            "automatic_clause_tree":
                None,

            "missing_inputs": [

                "NATIVE_RELATION_TO_CONNECTOR_ALIGNMENT",

                "UNAMBIGUOUS_GRAMMATICAL_FEATURES",

                "SOURCE_BOUND_CLAUSE_SCOPE",

                "RESPONSE_INTENT_ALIGNMENT",
            ],

            "automatic_flattening_performed":
                False,

            "native_realizer_invoked":
                False,
        }

        return {

            "status": (

                "COMPLEX_NATIVE_FRAME_CONTEXT_AVAILABLE"

                if complex_structure

                else "NO_COMPLEX_CLAUSE_STRUCTURE_OBSERVED"
            ),

            "body":
                result,

            "context_sha256":
                _digest(result),

            "final_answer_available":
                False,

            **_boundary(),
        }

    except Exception as exc:

        return _hold(
            type(exc).__name__,
            detail=str(exc)[:2048],
        )
