
"""Native memory continuity bridge for the canonical turn.

Consultative only.
No admission into permanent memory.
No replacement of the original cognitive pipeline.
"""

from copy import deepcopy
import hashlib
import json

from .x137_memory_continuity_runtime import (
    x137_memory_continuity_context,
)


def _digest(value):

    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()


def _find_memzum_signal(
    engine_results,
    cognitive_packet,
    runtime_signals=None,
):

    runtime = (
        runtime_signals
        if isinstance(runtime_signals, dict)
        else {}
    )

    raw = runtime.get("memzum_activation")

    routing = runtime.get("memzum_routing_decision")

    micro = (
        cognitive_packet.get("micro_core")
        if isinstance(cognitive_packet, dict)
        else None
    )

    blocked = bool(

        isinstance(micro, dict)
        and micro.get("is_adversarial") is True
    )

    if isinstance(raw, dict):

        basis = raw.get("activation_basis")

        blocked = blocked or (

            raw.get("reason")
            == "MEMORY_BLOCKED_ADVERSARIAL"
        )

        blocked = blocked or bool(

            isinstance(basis, dict)
            and basis.get("is_adversarial") is True
        )

    if isinstance(routing, dict):

        blocked = blocked or (

            routing.get("is_adversarial") is True

            or routing.get("routing_mode")
            == "MEMZUM_BLOCKED_ADVERSARIAL"
        )

    if blocked:

        return {

            "status": "HOLD",

            "reason": "MEMZUM_BLOCKED_ADVERSARIAL",

            "memory_required": False,

            "signal_candidates": [],

            "canonical_signal_consumed": True,
        }

    # Prefer the actual effective routing decision
    # when the existing pipeline has produced it.

    for origin, value in (

        ("runtime_signals.memzum_routing_decision", routing),

        ("runtime_signals.memzum_activation", raw),
    ):

        if not isinstance(value, dict):
            continue

        required = value.get("memory_required")

        if type(required) is bool:

            return {

                "status": "MEMZUM_SIGNAL_AVAILABLE",

                "memory_required": required,

                "signal_candidates": [{
                    "origin": origin,
                    "value": required,
                }],

                "canonical_signal_consumed": True,

                "effective_routing_consumed":
                    origin.endswith("routing_decision"),
            }

    # Unknown signals do not authorize retrieval.

    return {

        "status": "HOLD",

        "reason": "MEMZUM_CANONICAL_SIGNAL_NOT_EXPOSED",

        "memory_required": None,

        "signal_candidates": [],

        "canonical_signal_consumed": False,
    }


def build_normal_turn_memory_context(
    query,
    session_id,
    engine_results,
    cognitive_packet,
    runtime_signals=None,
    active_session=None,
    ars_ard_snapshot=None,
    language=None,
):

    if (
        not isinstance(query, str)
        or not 1 <= len(query) <= 8192
    ):

        return {
            "status": "HOLD",
            "reason": "MEMORY_QUERY_UNSUPPORTED",
        }

    if (
        not isinstance(session_id, str)
        or not session_id
        or len(session_id) > 256
    ):

        return {
            "status": "HOLD",
            "reason": "SESSION_ID_UNAVAILABLE",
        }

    activation = _find_memzum_signal(
        engine_results,
        cognitive_packet,
        runtime_signals,
    )

    memory_required = activation[
        "memory_required"
    ]

    # Never invent a positive retrieval decision.
    # An unknown activation remains unknown.

    retrieval_enabled = memory_required is True

    try:

        envelope = x137_memory_continuity_context(
            query=query,

            session_id=session_id,

            memory_required=retrieval_enabled,

            milestone="X137",

            include_teacher=True,

            limit=8,
        )

        if not isinstance(envelope, dict):
            raise TypeError("MEMORY_ENVELOPE_INVALID")

        if envelope.get("decision_authority") != (
            "KX108_ONLY"
        ):
            raise ValueError("MEMORY_AUTHORITY_INVALID")

        for field in (
            "execution_authorized",
            "memory_write",
            "method_promoted",
            "verified_fact",
        ):

            if envelope.get(field) is True:

                raise ValueError(
                    "MEMORY_BOUNDARY_CONFLICT:" + field
                )

        payload = envelope.get("result")

        if not isinstance(payload, dict):

            return {
                "status": "HOLD",

                "reason": "MEMORY_PAYLOAD_UNAVAILABLE",

                "native_result": envelope,

                "memzum_activation": activation,
            }

        planes = payload.get("planes")

        if not isinstance(planes, dict):

            return {
                "status": "HOLD",

                "reason": "MEMORY_PLANES_UNAVAILABLE",

                "native_result": envelope,

                "memzum_activation": activation,
            }

        native = planes.get(
            "native_project_session_documentary"
        ) or {}

        components = native.get(
            "components"
        ) or {}

        # Keep each memory plane independent.

        context = {

            "schema":
                "F10_X137_NORMAL_TURN_MEMORY_CONTEXT_V1",

            "status":
                "MEMORY_CONTEXT_AVAILABLE",

            "session_id":
                session_id,

            "memzum_activation":
                activation,

            "documentary_retrieval_enabled":
                retrieval_enabled,

            "project_memory":
                deepcopy(components.get("project_memory")),

            "session_memory":
                deepcopy(components.get("session_memory")),

            "session_followup":
                deepcopy(components.get("session_followup")),

            "documentary_retrieval":
                deepcopy(components.get("documentary_retrieval")),

            "historical_procedural_anchors":
                deepcopy(
                    planes.get("historical_procedural_anchors")
                ),

            "historical_x106_experiences":
                deepcopy(
                    planes.get("historical_x106_experiences")
                ),

            "historical_fractal_snapshot":
                deepcopy(
                    planes.get("historical_fractal_snapshot")
                ),

            "live_fractal_graph":
                None,

            "returned_components":
                native.get("returned_components", []),

            "held_components":
                native.get("held_components", []),

            "historical_memory_as_live_memory":
                False,

            "native_continuity_invoked":
                True,

            "memory_admission_requested":
                False,

            "memory_influenced_final_answer":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,

            "verified_fact":
                False,
        }


        from ..x138_x144_integration.live_memory.live_session_memory import (
            build_live_memory_context,
        )

        live = build_live_memory_context(
            active_session=active_session,
            ars_ard_snapshot=ars_ard_snapshot,
        )

        context["live_memory_context"] = live

        context["live_fractal_graph"] = live[
            "session_fractal_graph"
        ]

        context["live_fractal_graph_origin"] = (
            "CANONICAL_SESSION_LEDGER"
        )

        context["persistent_global_store_connected"] = False


        # T10.3B: optional persisted fractal continuity.
        # A session must explicitly associate a checkpoint.

        checkpoint_id = getattr(
            active_session,
            "f10_fractal_checkpoint_id",
            None,
        )

        continuity = {
            "status": "NOT_ASSOCIATED",
            "knowledge_admission": False,
        }

        if checkpoint_id is not None:

            try:

                from ..x138_x144_integration.live_memory.persistent_fractal_memory import (
                    project_checkpoint_continuity,
                )

                continuity = project_checkpoint_continuity(
                    active_session,
                    checkpoint_id,
                )

            except Exception as exc:

                continuity = {
                    "status": "HOLD",
                    "reason": type(exc).__name__,
                    "detail": str(exc)[:1024],
                    "knowledge_admission": False,
                }

        context["persisted_fractal_continuity"] = continuity

        context["persistent_checkpoint_associated"] = (
            checkpoint_id is not None
        )

        context["persistent_checkpoint_reloaded"] = (
            continuity.get("status")
            == "CONTINUITY_CANDIDATES_AVAILABLE"
        )

        context["global_memory_automatically_admitted"] = False


        # T10.3C: consume native cognitive dimensions
        # and observed stigmergic events without fabrication.

        try:

            from ..x138_x144_integration.live_memory.multidimensional_memory import (
                build_multidimensional_memory_context,
            )

            observed_events = None

            if isinstance(runtime_signals, dict):

                observed_events = runtime_signals.get(
                    "swarm_observation_events"
                )

            multidimensional = build_multidimensional_memory_context(
                live_memory=live,
                cognitive_packet=cognitive_packet,
                observations=observed_events,
            )

        except Exception as exc:

            multidimensional = {

                "status": "HOLD",

                "reason": type(exc).__name__,

                "detail": str(exc)[:1024],

                "decision_authority": "KX108_ONLY",

                "execution_authorized": False,

                "memory_write": False,
            }

        context["multidimensional_memory"] = multidimensional

        # F10_T10_4A_AUTOMATIC_FRACTAL_ACTIVATION

        try:

            from ..x138_x144_integration.live_memory.automatic_fractal_activation import (
                activate_fractal_memory,
            )

            # Language must originate from the actual
            # canonical turn, never from a guessed default.

            if language not in {"fr", "en"}:

                activation_context = {
                    "status": "HOLD",
                    "reason": "TURN_LANGUAGE_UNAVAILABLE",
                }

            elif activation.get("memory_required") is not True:

                activation_context = {
                    "status": "NOT_ACTIVATED",
                    "reason": "MEMZUM_RETRIEVAL_NOT_REQUIRED",
                }

            else:

                activation_context = activate_fractal_memory(

                    text=query,

                    language=language,

                    active_session=active_session,

                    existing_graph=live.get(
                        "session_fractal_graph"
                    ),

                    max_depth=3,

                    node_budget=128,
                )

            if activation_context.get("status") == (
                "ACTIVE_FRACTAL_CONTEXT_AVAILABLE"
            ):

                projected_graph = activation_context[
                    "active_graph"
                ]

                live["session_fractal_graph"] = projected_graph

                context["live_fractal_graph"] = projected_graph

                multidimensional = build_multidimensional_memory_context(

                    live_memory=live,

                    cognitive_packet=cognitive_packet,

                    observations=observed_events,
                )

                context["multidimensional_memory"] = multidimensional

        except Exception as exc:

            activation_context = {

                "status": "HOLD",

                "reason": type(exc).__name__,

                "detail": str(exc)[:1024],
            }

        context["automatic_fractal_activation"] = activation_context

        # F10_T10_4C1_LOCAL_SWARM_EXECUTION

        try:

            from ..x138_x144_integration.live_memory.fractal_exploration_workers import (
                run_local_fractal_swarm,
                project_node_memory_dimensions,
            )

            if activation.get("memory_required") is not True:

                swarm_cycle = {
                    "status": "NOT_ACTIVATED",
                    "reason": "MEMZUM_RETRIEVAL_NOT_REQUIRED",
                    "observation_events": [],
                }

            elif activation_context.get("status") != (
                "ACTIVE_FRACTAL_CONTEXT_AVAILABLE"
            ):

                swarm_cycle = {
                    "status": "HOLD",
                    "reason": "NO_ACTIVE_FRACTAL_CONTEXT",
                    "observation_events": [],
                }

            else:

                swarm_cycle = run_local_fractal_swarm(

                    activation_context,

                    active_session,
                    existing_tree_bindings=(
                        runtime_signals.get("fractal_tree_bindings")
                        if isinstance(runtime_signals, dict) else None
                    ),
                )

            if swarm_cycle.get("status") == (
                "LOCAL_SWARM_EXPLORATION_EXECUTED"
            ):

                generated_events = swarm_cycle[
                    "observation_events"
                ]

                # Use locally executed observations.
                # External observations remain separately
                # available in the previous context.

                local_multidimensional = (
                    build_multidimensional_memory_context(

                        live_memory=live,

                        cognitive_packet=cognitive_packet,

                        observations=generated_events,
                    )
                )

                context[
                    "locally_observed_multidimensional_memory"
                ] = local_multidimensional

                node_features = project_node_memory_dimensions(

                    activation_context,

                    swarm_cycle,

                    local_multidimensional.get(
                        "point_cloud_21d"
                    ),
                )

            else:

                node_features = {

                    "status": "HOLD",

                    "reason":
                        "LOCAL_SWARM_ACTIVITY_UNAVAILABLE",
                }

        except Exception as exc:

            swarm_cycle = {

                "status": "HOLD",

                "reason": type(exc).__name__,

                "detail": str(exc)[:1024],
            }

            node_features = {

                "status": "HOLD",

                "reason":
                    "NODE_FEATURE_PROJECTION_UNAVAILABLE",
            }

        context["local_fractal_swarm_cycle"] = swarm_cycle

        # F10_T10_4C3B_FEEDBACK_CONTEXT

        context["stigmergic_exploration_feedback"] = {

            "status": (

                "HISTORICAL_TERRAIN_INFLUENCED_ORDER"

                if swarm_cycle.get(
                    "history_influenced_traversal_order"
                ) is True

                else "NO_OBSERVED_ORDER_CHANGE"
            ),

            "ordering_changes": swarm_cycle.get(
                "historical_ordering_changes",
                0,
            ),

            "historical_observations_as_new_votes":
                False,

            "historical_relation_admission":
                False,

            "decision_authority":
                "KX108_ONLY",

            "execution_authorized":
                False,

            "memory_write":
                False,
        }



        context["node_memory_dimensions"] = node_features

        # F10_T10_4C3A_STIGMERGIC_PERSISTENCE

        try:

            import os as _f10_memory_os

            from ..x138_x144_integration.live_memory.persistent_stigmergic_memory import (
                build_stigmergic_persistence_context,
            )

            _stigmergic_save_enabled = (

                _f10_memory_os.environ.get(
                    "OBSIDIA_F10_STIGMERGIC_TECHNICAL_SAVE"
                ) == "1"
            )

            if activation.get("memory_required") is True:

                stigmergic_persistence = (
                    build_stigmergic_persistence_context(

                        activation_context=activation_context,

                        swarm_cycle=swarm_cycle,

                        active_session=active_session,

                        explicit_local_save=_stigmergic_save_enabled,
                    )
                )

            else:

                stigmergic_persistence = {

                    "status": "NOT_ACTIVATED",

                    "reason": "MEMZUM_RETRIEVAL_NOT_REQUIRED",

                    "knowledge_admission": False,
                }

        except Exception as exc:

            stigmergic_persistence = {

                "status": "HOLD",

                "reason": type(exc).__name__,

                "detail": str(exc)[:1024],

                "knowledge_admission": False,
            }

        context["persistent_stigmergic_memory"] = (
            stigmergic_persistence
        )





        # F10_T10_4B_MEMORY_TREE_CONSUMPTION

        try:

            from ..x138_x144_integration.live_memory.memory_tree_consumption import (
                build_memory_influenced_tree_context,
            )

            tree_bindings = None
            domain_sigma = None

            if isinstance(runtime_signals, dict):

                tree_bindings = runtime_signals.get(
                    "fractal_tree_bindings"
                )

                domain_sigma = runtime_signals.get(
                    "domain_sigma_envelope"
                )


            # F10_T10_4C2A_AUTOMATIC_TREE_BINDINGS

            from ..x138_x144_integration.live_memory.automatic_tree_bindings import (
                produce_native_tree_bindings,
            )

            automatic_associations = produce_native_tree_bindings(

                activation_context=activation_context,

                node_features=context.get(
                    "node_memory_dimensions"
                ),

                existing_bindings=tree_bindings,
            )

            context["automatic_tree_associations"] = (
                automatic_associations
            )

            if automatic_associations.get("status") == (
                "TREE_BINDING_CANDIDATES_AVAILABLE"
            ):

                tree_bindings = automatic_associations[
                    "bindings"
                ]

            tree_context = build_memory_influenced_tree_context(

                activation_context=activation_context,

                cognitive_packet=cognitive_packet,

                tree_bindings=tree_bindings,

                domain_sigma_envelope=domain_sigma,
            )

        except Exception as exc:

            tree_context = {

                "status": "HOLD",

                "reason": type(exc).__name__,

                "detail": str(exc)[:1024],

                "decision_authority": "KX108_ONLY",

                "execution_authorized": False,

                "memory_write": False,
            }

        context["memory_influenced_tree_context"] = tree_context





        # F10_T10_4C3C_INDIVIDUAL_MEMORY_POINT_CLOUD

        try:

            from ..x138_x144_integration.live_memory.individual_memory_point_cloud import (
                build_individual_memory_point_cloud,
            )

            _local_multi = context.get(
                "locally_observed_multidimensional_memory",
                context.get("multidimensional_memory", {}),
            )

            if not isinstance(_local_multi, dict):
                _local_multi = {}

            individual_cloud = build_individual_memory_point_cloud(

                activation_context=activation_context,

                swarm_cycle=context.get(
                    "local_fractal_swarm_cycle"
                ),

                persistent_context=context.get(
                    "persistent_stigmergic_memory"
                ),

                tree_associations=context.get(
                    "automatic_tree_associations"
                ),

                global_point_cloud=_local_multi.get(
                    "point_cloud_21d"
                ),
            )

        except Exception as exc:

            individual_cloud = {
                "status": "HOLD",
                "reason": type(exc).__name__,
                "detail": str(exc)[:1024],
                "decision_authority": "KX108_ONLY",
                "execution_authorized": False,
                "memory_write": False,
            }

        context["individual_memory_point_cloud"] = (
            individual_cloud
        )

        context["context_sha256"] = _digest(
            context
        )

        return context

    except Exception as exc:

        return {
            "status": "HOLD",

            "reason": type(exc).__name__,

            "detail": str(exc)[:2048],

            "memzum_activation": activation,

            "decision_authority": "KX108_ONLY",

            "execution_authorized": False,

            "memory_write": False,
        }
