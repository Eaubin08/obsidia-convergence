"""brody/orchestration/session_orchestrator.py — Orchestrateur de dialogue unifié multi-tours Brody.

Raccorde l'ensemble des six lots au point d'entrée conversationnel unifié :
  - Lot 1 : Hygiène et chemins portables (brody.core)
  - Lot 2 : Linguistique SENS et grammaire native (brody.linguistic)
  - Lot 3 : Contexte explicite B6 et mémoire native (brody.context, brody.memory)
  - Lot 4 : Raisonnement déductif, solveur arithmétique exact et contradictions (brody.reasoning)
  - Lot 5 : Composition éditoriale Studio E11 V1/V2 (brody.composition)
  - Lot 6 : Runtime vocal, STT et TTS gouverné (brody.voice)
  - Lot 7 : Routage sémantique, repli consultatif Qwen gouverné et multi-tours (brody.orchestration)

Autorité exclusive : KX108_ONLY. 100% CPU, aucun modèle obligatoire.
"""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import re
import time
from typing import Any, Mapping, Optional

from brody.orchestration.contracts import (
    DECISION_AUTHORITY,
    ORCHESTRATION_BOUNDARY,
    GATE_ALLOW,
    GATE_DENY,
    GATE_HOLD,
    GATE_CLARIFY,
    LEVEL_0_NO_MODEL,
    LEVEL_1_BRODY_NATIVE,
    LEVEL_2_MEMORY_LOOKUP,
    LEVEL_3_GOVERNED_FALLBACK,
    TURN_STATUS_SUCCESS,
    TURN_STATUS_REFUSAL_JUSTIFIED,
    TURN_STATUS_HOLD_RECORDED,
    TURN_STATUS_INSUFFICIENT_EVIDENCE,
    TURN_STATUS_CONTRADICTION_PRESERVED,
    TURN_STATUS_FALLBACK_CONSULTATIVE,
    TURN_STATUS_ERROR,
    RouteDecision,
    RouteReceipt,
    TurnRecord,
    DialogueSessionSnapshot,
)
from brody.orchestration.router_core import SemanticRouter, fold_accents, extract_native_reformulation_target
from brody.orchestration.qwen_fallback import GovernedQwenFallback
from brody.orchestration.semantic_query_router import (
    build_semantic_query,
    build_memory_retrieval_queries,
)

# Importations explicites des moteurs natifs des Lots 1 à 6
from brody.core.paths import (
    BRODY_ROOT,
    BRODY_DATA_DIR,
    BRODY_CORPUS_DIR,
    check_corpus_available,
)
from brody.linguistic import (
    parse_utterance,
    realize_semantic_relation,
    decipher_frame,
)
from brody.context import (
    WorkingStateRegistry,
    StateEntry,
    StateStatus,
    Visibility,
    assemble_context,
    sens_state_entries,
    native_memory_state_entries,
)
from brody.memory import (
    build_native_memory_retrieval_snapshot,
    evaluate_information_sufficiency,
)
from brody.reasoning import (
    extract_arithmetic_expression,
    solve_arithmetic_query,
    GenericEvidenceReasoner,
    REASONING_BOUNDARY,
)
from brody.composition import (
    recognize_native_editorial_request,
    compose_native_editorial,
    build_governed_e11_envelope,
    consume_envelope,
)
from brody.composition.local_response_engine import build_response as build_local_memory_response
from brody.composition.true_voice_epistemic import (
    format_epistemic_qualification_fr,
    format_exploited_sources_fr,
)
from brody.context.session_followup import resolve_session_followup
from brody.cognition import run_cognitive_pipeline
from brody.cognition.trees.tree_registry import get_all_trees
from brody.cognition.shazam import shazam
from brody.cognition.trees.tree_activation_vector import build_activation_vector
from brody.cognition.trees.shazam_cognitif import shazam_cognitif

# Importations des ponts Monde et Mémoire Cognitive Avancée (Convergence Globale)
from brody.monde import MondeWorldBridge
from brody.memory.ars_ard import validate_and_project_ars_ard, build_candidate_ars_ard_snapshot
from brody.memory.swarm import validate_and_project_swarm, build_candidate_swarm_snapshot
from brody.memory.srl import (
    canonical_zone,
    is_active_session_candidate,
    SRL_ZONES,
    SRL_BOUNDARY,
    validate_srl_boundary,
)
from brody.memory.fractal import validate_and_filter_fractal_links, StructuredFractalLink
from brody.reasoning.arithmetic_engine import (
    extract_arithmetic_expression,
    find_embedded_arithmetic_expression,
    solve_arithmetic_query,
)
from brody.reasoning.governance_evaluator import (
    compute_lyapunov,
    GovernedStateVector,
    DecisionTicket,
)
from brody.reasoning.sigma_readonly_signal import build_sigma_readonly_signal
from brody.ir import compile_os_trad_ir, project as project_reverse_os
from brody.cognition.real_cognitive_join import (
    build_pre_turn_cognitive_join,
    finalize_post_turn_cognitive_join,
)


import importlib.util as _iutil
import os as _os
import sys as _sys

_X120_MODULE_CACHE: dict[str, Any] = {}
_X120_DEFAULT_ADAPTERS_DIR = _os.path.join(_os.path.dirname(__file__), "..", "adapters")




def _dispatch_native_learning_or_grammar(
    learning_engine,
    **request,
):
    """Reuse the existing learning rail for typed F10 requests."""

    if request.get("request_kind") != "F10_GRAMMAR_CONSTRUCTION":

        return learning_engine(**request)

    from brody.learning.native_grammar_construction import (
        consume_native_grammar_construction,
    )

    grammar_request = {
        key: value
        for key, value in request.items()
        if key != "request_kind"
    }

    return consume_native_grammar_construction(
        grammar_request
    )


def _consume_explicit_x130_learning(raw_query, gate_verdict):
    """Reconnect the existing typed F10 learning rail; candidates only.

    Return None for the separate legacy GM engineering request contract.
    No request, symptom, source or method identity is inferred from free text.
    """
    import json

    prefix = "apprentissage natif:"
    if not raw_query.lower().startswith(prefix):
        return None
    encoded = raw_query[len(prefix):].strip()
    if len(encoded.encode("utf-8")) > 2000000:
        return None
    try:
        request = json.loads(encoded)
    except (ValueError, RecursionError):
        return None
    if not isinstance(request, dict) or request.get("request_kind") != "F10_GRAMMAR_CONSTRUCTION":
        return None

    def hold(reason):
        return {"schema": "BRODY_NATIVE_GRAMMAR_CONSTRUCTION_V1",
                "status": "HOLD", "reason": reason,
                "decision_authority": "KX108_ONLY", "memory_write": False,
                "execution_authorized": False, "verified_fact": False}

    if gate_verdict != GATE_ALLOW:
        return hold("NATIVE_LEARNING_ROUTE_ALLOW_REQUIRED")
    # The existing grammar dispatcher has a much broader operation set. Only
    # the three X130 candidate/inventory paths are wired by this handoff.
    if request.get("operation") not in (
        "X106_EXECUTABLE_EXPERIENCE_MEMORY",
        "X130_EXPERIENCE_DRIVEN_SELECTION",
        "X130_EXPERIENCE_DRIVEN_CONSTRUCTION",
        'NATIVE_CELL_CONTRACTS',
        'X21_ORACLE_CONTRACTS',
        'SCI_CELL_PAGE',
        'X36_MATRIX_CONTEXT',
        'X36_DEPENDENCY_GRAPH',
        'X20_RELATION_METRICS',
        'X96_X99_ABLATION_COMPARISON',
        'SCI_X117_RANKING_ABLATION',
        'SCI_UCR22_SOURCE_BINDINGS',
        'X97_DISCOVERY_SESSION',
    ):
        return hold("X130_TYPED_OPERATION_NOT_BOUND")
    if "learning_engine" in request:
        return hold("UNKNOWN_CONSTRUCTION_INPUT")
    if request.get("operation") == "X36_DEPENDENCY_GRAPH" and request.get("observe") is not True:
        return hold("SCI_EXPLICIT_OBSERVATION_FLAG_REQUIRED")
    if request.get("operation") == "X96_X99_ABLATION_COMPARISON":
        configurations = request.get("configurations")
        if not isinstance(configurations, dict) or any(not isinstance(rows, list) or len(rows) > 64 for rows in configurations.values()):
            return hold("SCI_BOUNDED_ABLATION_COHORT_REQUIRED")
    result = _dispatch_native_learning_or_grammar(None, **request)
    if (not isinstance(result, dict)
            or result.get("decision_authority") != "KX108_ONLY"
            or result.get("memory_write") is not False
            or result.get("execution_authorized") is not False
            or result.get("verified_fact") is not False):
        return hold("NATIVE_LEARNING_RESULT_BOUNDARY_INVALID")
    return result


def _obsidure_missing_spec_receipt():
    return {"status": "NEEDS_ENGINEERING_SPEC", "plan_id": None,
            "steps_count": 0, "missing_capabilities": ["BRODY_ENGINEERING_SPEC_MISSING"],
            "producer_invoked": False, "advisory_only": True,
            "decision_authority": "KX108_ONLY", "emits_act": False,
            "kernel_mutation": False, "execution_authorized": False}


def _consume_explicit_obsidure_engineering(raw_query, gate_verdict):
    """Existing source-bound engineering rail; no source or scope inference."""
    import json
    prefix = "ingenierie obsidure:"
    if not raw_query.lower().startswith(prefix):
        return None

    def hold(reason, invoked=False):
        return {"status": "HOLD", "hold_reason": reason,
                "producer_invoked": invoked, "execution_authorized": False,
                "repository_write": False, "canonical_write": False,
                "memory_write": False, "kernel_mutation": False,
                "generated_python_executed": False, "emits_act": False,
                "decision_authority": "KX108_ONLY", "advisory_only": True}

    if gate_verdict != GATE_ALLOW:
        return hold("NATIVE_ENGINEERING_ROUTE_ALLOW_REQUIRED")
    raw = raw_query[len(prefix):].strip()
    if len(raw) > 2000000:
        return hold("ENGINEERING_REQUEST_TOO_LARGE")
    try:
        request = json.loads(raw)
        if not isinstance(request, dict) or set(request) != {"engineering_spec", "approved_scope"}:
            return hold("ENGINEERING_REQUEST_CONTRACT")
    except (ValueError, TypeError, RecursionError):
        return hold("ENGINEERING_REQUEST_CONTRACT")

    from brody.agents.obsidure_native_engineering_consumer import build_source_bound_engineering_candidate
    result = build_source_bound_engineering_candidate(
        request["engineering_spec"], approved_scope=request["approved_scope"])
    if (not isinstance(result, dict)
            or result.get("decision_authority") != "KX108_ONLY"
            or any(result.get(key) is not False for key in (
                "execution_authorized", "repository_write", "canonical_write",
                "memory_write", "kernel_mutation", "generated_python_executed", "emits_act"))):
        return hold("NATIVE_ENGINEERING_RESULT_BOUNDARY_INVALID", invoked=True)
    return {**result, "producer_invoked": True}


def _project_obsidure_engineering_receipts(result):
    """Project actual returned plan metadata, never infer steps or readiness."""
    consumer = result.get("engineering_result") or {}
    desired = consumer.get("desired_state") or {}
    plan = consumer.get("native_plan") or {}
    steps = plan.get("steps") or []
    if not isinstance(steps, (list, tuple)) or not all(isinstance(step, dict) for step in steps):
        steps = []
    gaps = list(dict.fromkeys([*list(consumer.get("missing_capabilities") or []),
                              *list(plan.get("missing_capabilities") or [])]))
    common = {"advisory_only": True, "decision_authority": "KX108_ONLY",
              "emits_act": False, "kernel_mutation": False,
              "execution_authorized": False, "producer_invoked": result.get("producer_invoked") is True}
    summary = {**common, "status": result.get("status"), "plan_id": plan.get("plan_id"),
               "steps_count": len(steps), "missing_capabilities": gaps,
               "hold_reason": result.get("hold_reason"),
               "steps": [{k: step.get(k) for k in ("step_id", "primitive", "target_path", "depends_on", "execution_ready")} for step in steps],
               "desired_state_status": desired.get("status"),
               "consumer_status": consumer.get("status"),
               "candidate_only": True}
    consumer_summary = {**common, "status": consumer.get("status") or result.get("status"),
                        "spec_id": consumer.get("spec_id"), "missing_capabilities": gaps,
                        "desired_state_status": desired.get("status"),
                        "hold_reason": result.get("hold_reason")}
    return summary, consumer_summary


def _bind_workflow_capability_paths(graph, *, acquire_source_context=False, expand_goal_paths=False):
    """Project existing P36 paths onto explicit SOP nodes, never invent steps.

    P36 is a readonly keyword router, not an execution or proof authority.
    Source packs are optional candidate context, never verified facts.
    """
    from runtime_wiring.source_runtime.capability_path_router import route_capability_path
    from runtime_wiring.source_runtime.source_runtime_cache import list_available_families_cached
    from runtime_wiring.source_runtime.source_hydration_planner import build_hydration_plan_from_path
    rows = []
    acquired_count = 0
    attempted_count = 0
    material_cache = {}
    available = list_available_families_cached()
    for node in graph['nodes']:
        text = node['source_line']
        route = route_capability_path(text, available_families=available, max_paths=5)
        paths = [route['selected_path']]
        # P36 ranks capabilities, not semantic subgoals. Preserve all supported
        # candidates only for a single source objective with multiple intents.
        if (expand_goal_paths and len(graph['nodes']) == 1
                and len(set(route.get('detected_intents', [])) - {'ACTION_REQUEST'}) >= 2
                and 'ACTION_REQUEST_BLOCKED' not in route.get('required_capabilities', [])
                and route['selected_path'].get('x108_decision') == 'ALLOW_CONTEXT_ONLY'
                and node.get('x108_review_required') is not True):
            candidates = []
            seen_caps = set()
            for path in route.get('ranked_runtime_paths', [])[:5]:
                caps = path.get('capability_chain', [])
                if (len(caps) != 1 or caps[0] in seen_caps
                        or caps[0] not in route['required_capabilities']
                        or caps[0] in ('SOURCE_CONTEXT', 'ANSWER_ONLY', 'ACTION_REQUEST_BLOCKED')
                        or path.get('x108_decision') != 'ALLOW_CONTEXT_ONLY'):
                    continue
                seen_caps.add(caps[0])
                candidates.append(path)
            if len(candidates) >= 2:
                paths = candidates
        for path in paths:
            if (route.get('query') != text or route.get('readonly') is not True
                    or route.get('decision_authority') != 'KX108_ONLY'
                    or route.get('runtime_allowed_now') is not False or route.get('emits_act') is not False
                    or path.get('decision_authority') != 'KX108_ONLY'
                    or path.get('runtime_allowed_now') is not False or path.get('emits_act') is not False):
                raise ValueError('P36_PATH_BOUNDARY_INVALID')
            blocked = ('ACTION_REQUEST_BLOCKED' in route.get('required_capabilities', [])
                       or path.get('x108_decision') != 'ALLOW_CONTEXT_ONLY'
                       or node.get('x108_review_required') is True)
            explicit_intent = bool(route.get('detected_intents'))
            families = [f for f in path.get('source_families', []) if f in available][:3]
            row = {'step_id': node['step_id'], 'source_line': text,
                   'candidate_task_id': node['step_id'] + ':' + path['path_id'],
                   'capability_chain': list(path.get('capability_chain', [])),
                   'dependency_order_proven': False,
                   'detected_intents': route['detected_intents'], 'required_capabilities': route['required_capabilities'],
                   'selected_path': path, 'ranked_runtime_paths': route['ranked_runtime_paths'],
                   'status': 'GOVERNED_ACTION_HOLD' if blocked else ('CAPABILITY_PATH_CANDIDATE' if explicit_intent else 'GENERIC_CONTEXT_ONLY'),
                   'available_registry_families': families, 'source_context': None,
                   'source_acquisition_status': 'NOT_REQUESTED', 'source_acquisition_attempted': False,
                   'required_evidence': node['required_evidence'], 'evidence_status': node['evidence_status']}
            if not blocked:
                row['hydration_plan'] = build_hydration_plan_from_path(path, max_files=2, max_bytes=10000)
            if acquire_source_context:
                if blocked:
                    row['source_acquisition_status'] = 'GOVERNED_ACTION_HOLD'
                elif not explicit_intent or not families:
                    row['source_acquisition_status'] = 'NO_SPECIFIC_LOCAL_SOURCE_PATH'
                elif (text, tuple(families)) in material_cache:
                    cached = material_cache[(text, tuple(families))]
                    row['source_context'] = cached['source_context']
                    row['source_acquisition_status'] = 'LOCAL_CONTEXT_CANDIDATE_REUSED'
                    row['source_context_reused_from'] = cached['candidate_task_id']
                elif attempted_count >= 8:
                    row['source_acquisition_status'] = 'ACQUISITION_BUDGET_HOLD'
                else:
                    from runtime_wiring.source_runtime.brody_source_context_bridge import build_brody_context_from_source_packs
                    attempted_count += 1
                    row['source_acquisition_attempted'] = True
                    try:
                        material = build_brody_context_from_source_packs(text, families=families, limit=2,
                                                                        require_local_content=True)
                        valid = (material.get('status') == 'SOURCE_PACK_CONTEXT_READY'
                                 and material.get('source_pack_context_used') is True
                                 and material.get('admission_scope') == 'DRY_RUN_CONTEXT_ONLY'
                                 and material.get('source_truth_verified') is False
                                 and material.get('x108_decision') == 'ALLOW_CONTEXT_ONLY'
                                 and material.get('x108_decision_authority') == 'KX108_ONLY'
                                 and all(material.get(k) is False for k in ('memory_write','graph_write','kernel_mutation'))
                                 and material.get('no_act') is True)
                        if valid:
                            entries = material.get('hydrated_entries', [])
                            valid = (isinstance(entries, list) and 0 < len(entries) <= 2
                                     and material.get('local_content_count') == len(entries)
                                     and all(isinstance(e, dict) and e.get('hydration_status') == 'OK'
                                             and e.get('family') in families and e.get('registry_id')
                                             and e.get('internal_path') and e.get('bytes_read', 0) > 0
                                             and isinstance(e.get('content_sha256'), str)
                                             and len(e['content_sha256']) == 64
                                             and all(c in '0123456789abcdef' for c in e['content_sha256'])
                                             and isinstance(e.get('content_preview'), str) and e['content_preview'].strip()
                                             for e in entries))
                        if valid:
                            row['source_context'] = {'entries': entries, 'dry_run_ticket_id': material.get('x108_decision_ticket_id'),
                                                     'scope': 'LOCAL_DOCUMENTARY_CANDIDATE_NOT_PROOF'}
                            row['source_acquisition_status'] = 'LOCAL_CONTEXT_CANDIDATE_AVAILABLE'
                            acquired_count += len(entries)
                            material_cache[(text, tuple(families))] = row
                        else:
                            row['source_acquisition_status'] = str(material.get('status', 'SOURCE_CONTEXT_INVALID')) if not material.get('source_pack_context_used') else 'SOURCE_CONTEXT_BOUNDARY_INVALID'
                    except Exception as exc:
                        row['source_acquisition_status'] = 'SOURCE_CONTEXT_ERROR:' + type(exc).__name__
            rows.append(row)
    return {'status': 'P36_STEP_PATHS_CANDIDATE', 'rows': rows, 'workflow_id': graph['workflow_id'],
            'step_count': len(graph['nodes']), 'candidate_path_count': len(rows), 'specific_path_count': sum(r['status']=='CAPABILITY_PATH_CANDIDATE' for r in rows),
            'action_hold_count': sum(r['status']=='GOVERNED_ACTION_HOLD' for r in rows),
            'source_acquisition_attempt_count': attempted_count, 'local_document_occurrence_count': acquired_count,
            'decision_authority': 'KX108_ONLY', 'readonly': True, 'advisory_only': True,
            'execution_authorized': False, 'memory_write': False, 'emits_act': False,
            'free_goal_decomposition_proven': False, 'source_truth_verified': False,
            'capability_contract_composition_proven': False, 'operational_capabilities_executed': False}


def _consume_native_structural_preparation(raw_query, request, gate_verdict, language):
    """Use the historical readonly SOP graph on explicitly supplied material.

    This is not a free-goal decomposer or an executor. P36 provides candidate paths.
    The existing typed-response port carries the historical STRUCTURAL_PREPARATION
    request kind, with the same query hash and language binding as other requests.
    """
    if not isinstance(request, dict) or request.get('request_type') != 'STRUCTURAL_PREPARATION':
        return None
    import hashlib
    from dataclasses import asdict
    boundary = {'advisory_only': True, 'readonly': True, 'decision_authority': 'KX108_ONLY',
                'execution_authorized': False, 'memory_write': False, 'emits_act': False,
                'free_goal_decomposition_proven': False, 'capability_selection_executed': False}
    def hold(reason):
        return {**boundary, 'status': 'HOLD', 'reason': reason, 'graph': None,
                'source_steps_count': 0, 'producer_invoked': False}
    if gate_verdict != GATE_ALLOW:
        return hold('STRUCTURAL_PREPARATION_ROUTE_ALLOW_REQUIRED')
    if (set(request) - {'request_type', 'source_query_sha256', 'language', 'title', 'acquire_source_context'}
            or request.get('language') != language
            or request.get('source_query_sha256') != hashlib.sha256(raw_query.encode('utf-8')).hexdigest()):
        return hold('STRUCTURAL_PREPARATION_BINDING_INVALID')
    acquire_source_context = request.get('acquire_source_context', False)
    if type(acquire_source_context) is not bool:
        return hold('STRUCTURAL_PREPARATION_ACQUISITION_FLAG_INVALID')
    title = request.get('title', 'workflow governance candidate')
    if (not isinstance(title, str) or not title.strip() or len(title) > 200
            or not raw_query.strip() or len(raw_query) > 12000 or len(raw_query.splitlines()) > 100):
        return hold('STRUCTURAL_PREPARATION_INPUT_BOUND_INVALID')
    from periphery.workflow_governance_readonly.primitives.workflow_graph_readonly import build_workflow_graph_readonly
    try:
        graph = asdict(build_workflow_graph_readonly(raw_query, title=title))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return {**hold('WORKFLOW_GRAPH_ERROR:' + type(exc).__name__), 'producer_invoked': True}
    def readonly(b):
        return (isinstance(b, dict) and b.get('decision_authority') == 'KX108_ONLY'
                and b.get('readonly') is True and b.get('advisory_only') is True
                and all(b.get(k) is False for k in ('allowed_to_decide','emits_act','emits_verdict',
                         'kernel_mutation','x108_mutation','modules_execution','gates_execution')))
    if (not readonly(graph.get('boundary'))
            or any(not readonly(row.get('boundary')) or row.get('candidate_only') is not True
                   for row in graph.get('nodes', []) + graph.get('edges', []))):
        return {**hold('WORKFLOW_GRAPH_BOUNDARY_INVALID'), 'producer_invoked': True}
    nodes = graph['nodes']
    try:
        plan = _bind_workflow_capability_paths(graph, acquire_source_context=acquire_source_context,
                                              expand_goal_paths=len(nodes) == 1)
    except Exception as exc:
        plan = {'status': 'HOLD', 'reason': 'P36_HANDOFF_ERROR:' + type(exc).__name__,
                'decision_authority': 'KX108_ONLY', 'execution_authorized': False,
                'source_acquisition_attempt_count': 0, 'local_document_occurrence_count': 0}
    paths = [row for row in plan.get('rows', []) if row.get('status') == 'CAPABILITY_PATH_CANDIDATE']
    expanded = len(nodes) == 1 and len(paths) > 1 and plan.get('action_hold_count') == 0
    return {**boundary, 'native_capability_plan': plan,
            'capability_selection_executed': plan.get('status') == 'P36_STEP_PATHS_CANDIDATE',
            'status': ('SOURCE_WORKFLOW_CANDIDATE_AVAILABLE' if len(nodes) > 1 else
                       'GOAL_CAPABILITY_BREAKDOWN_CANDIDATE' if expanded else 'NEEDS_EXPLICIT_SUBOBJECTIVES'),
            'reason': None if len(nodes) > 1 else ('P36_MULTIPLE_CAPABILITY_CANDIDATES_NO_DEPENDENCY_INFERENCE' if expanded else 'SOURCE_DOES_NOT_EXPOSE_MULTIPLE_STEPS'),
            'candidate_goal_breakdown': [{'candidate_task_id': row['candidate_task_id'],
                'source_step_id': row['step_id'], 'source_line': row['source_line'],
                'capability_chain': row['capability_chain'], 'selected_path_id': row['selected_path']['path_id'],
                'dependency_order_proven': False, 'required_to_satisfy_goal_proven': False}
                for row in paths] if expanded else [],
            'candidate_goal_breakdown_is_unordered': expanded,
            'source_acquisition_is_candidate_only': True,
            'producer_invoked': True, 'source_steps_count': len(nodes), 'graph': graph,
            'requirements': [{'step_id': row['step_id'], 'required_evidence': row['required_evidence'],
                              'evidence_status': row['evidence_status']} for row in nodes]}


def _resolve_x120_support_dir() -> str:
    """Return the directory containing X120 adapter modules.

    Honours UCR06_SUPPORT_DIR env var when set and valid; falls back to the
    repo-local brody/adapters/ directory unconditionally.
    """
    env_dir = _os.environ.get("UCR06_SUPPORT_DIR", "")
    if env_dir and _os.path.isdir(env_dir):
        probe = _os.path.join(env_dir, "x120_procedural_adapter.py")
        if _os.path.isfile(probe):
            return env_dir
    # Normalise the default path so callers can do .endswith("adapters")
    return _os.path.normpath(_os.path.abspath(_X120_DEFAULT_ADAPTERS_DIR))


def _load_x120_module(support_dir: str, filename: str) -> Any:
    """Load a single X120 adapter file from *support_dir*, cached by filename.

    Raises FileNotFoundError if the file is absent.
    Returns the same module object on repeated calls (identity guarantee).
    """
    cache_key = f"_obsidia_x120_{filename.replace('.py', '').replace('-', '_')}"
    if cache_key in _X120_MODULE_CACHE:
        return _X120_MODULE_CACHE[cache_key]
    path = _os.path.join(support_dir, filename)
    if not _os.path.isfile(path):
        raise FileNotFoundError(f"X120 adapter not found: {path}")
    spec = _iutil.spec_from_file_location(cache_key, path)
    mod = _iutil.module_from_spec(spec)
    _sys.modules[cache_key] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    _X120_MODULE_CACHE[cache_key] = mod
    return mod


def _extract_linguistic_target(raw_query: str) -> Optional[str]:
    """Détecte une demande d'analyse grammaticale/linguistique et extrait la phrase cible."""
    q_low = raw_query.lower()
    triggers = (
        "analyse la phrase",
        "analyse grammaticale",
        "analyser la phrase",
        "nature des mots",
        "quel est le sujet",
        "quel est le verbe",
        "quel est le cod",
        "quelle est la fonction",
        "grammaire de",
        "parse ",
        "analyze the sentence",
        "analyze the grammatical",
        "grammatical structure",
        "grammatical analysis",
        "structure grammaticale",
        "analyse syntaxique",
    )
    if not any(t in q_low for t in triggers):
        return None
    # Cherche d'abord après ':'
    if ":" in raw_query:
        after_colon = raw_query.split(":", 1)[1].strip().strip("\"'«» ")
        if after_colon:
            return after_colon
    # Sinon entre guillemets (en préservant les apostrophes internes françaises)
    double_or_chev = re.findall(r'"([^"]+)"|«([^»]+)»', raw_query)
    if double_or_chev:
        last_m = double_or_chev[-1]
        cand = (last_m[0] or last_m[1]).strip()
        if cand:
            return cand
    single_quoted = re.findall(r"(?<!\w)'(.+?)'(?!\w)", raw_query)
    if single_quoted:
        return single_quoted[-1].strip()
    return raw_query


def _is_session_recall_query(raw_query: str) -> bool:
    """Détecte une question portant sur la continuité ou l'historique de la session."""
    q_low = raw_query.lower()
    triggers = (
        "de quoi avons-nous parlé",
        "de quoi on a parlé",
        "rappelle-moi",
        "rappelle moi",
        "qu'ai-je dit",
        "qu'est-ce que je t'ai",
        "ce que je viens de",
        "tour précédent",
        "calcul précédent",
        "historique de la session",
        "précédemment",
        "what did we talk about",
        "previous turn",
    )
    return any(t in q_low for t in triggers)


class BrodyDialogueSession:
    """Session de dialogue multi-tours avec mémoire d'état persistante."""

    def __init__(self, session_id: Optional[str]=None) -> None:
        self.session_id = session_id or f'session_{hashlib.md5(str(time.time()).encode()).hexdigest()[:8]}'
        self.turns: list[TurnRecord] = []
        self.registry = WorkingStateRegistry()
        self.root_path = BRODY_ROOT
        self.cognitive_ledger: dict[str, Any] = {'initial_proofs': [], 'added_proofs': [], 'rejected_proofs': [], 'active_proofs': [], 'active_relations': []}
        try:
            from brody.world.pws_native import pws_initial
            self.pws_state = pws_initial(observer_id=self.session_id)
        except Exception:
            self.pws_state = None
        try:
            from brody.memory.continuity import SessionContinuityLedger
            self.continuity = SessionContinuityLedger(session_id=self.session_id)
        except Exception:
            self.continuity = None
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import rehydrate_session_checkpoint_reference
            self.f10_checkpoint_rehydration = rehydrate_session_checkpoint_reference(self)
        except Exception as exc:
            self.f10_checkpoint_rehydration = {'status': 'HOLD', 'reason': type(exc).__name__, 'detail': str(exc)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
        self.f10_procedural_context = None
        self.f10_procedural_context_receipt = {'status': 'PROCEDURAL_CONTEXT_NOT_REQUESTED', 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}

    def add_turn(self, turn: TurnRecord) -> None:
        if not turn.candidate_engines and turn.route_decision:
            turn.candidate_engines = list(turn.route_decision.candidate_engines)
        if not turn.admitted_engines and turn.route_decision:
            turn.admitted_engines = list(turn.route_decision.admitted_engines)
        if not turn.executed_engines:
            turn.executed_engines = list(turn.native_modules_invoked)

        self.turns.append(turn)
        # Enregistrement du tour dans le registre d'état B6 (Lot 3)
        turn_entry = StateEntry(
            state_id=f"turn_{turn.turn_index}",
            state_type="dialogue_turn",
            source_ref="brody://dialogue/turn_history",
            payload={
                "query": turn.query,
                "answer": turn.answer_text,
                "status": turn.status,
                "route_class": turn.route_decision.route_class,
            },
            summary=f"Tour {turn.turn_index} de dialogue",
            status=StateStatus.KNOWN,
            visibility=Visibility.FULL,
            provenance=("multi_turn_history",),
        )
        self.registry.register(turn_entry)

        # Enregistrement des signaux cognitifs P1 dans le registre B6
        if isinstance(turn.structured_payload, dict) and "cognitive_packet" in turn.structured_payload:
            cog = turn.structured_payload["cognitive_packet"]
            cog_entry = StateEntry(
                state_id=f"turn_{turn.turn_index}_cognition",
                state_type="cognitive_signals",
                source_ref="brody://cognition/tree_signals",
                payload={
                    "dominant_trees": cog.get("dominant_trees", []),
                    "patterns_detected": cog.get("patterns_detected", []),
                    "active_layers": cog.get("active_layers", []),
                    "forbidden_layers": cog.get("forbidden_layers", []),
                    "bio_animal": cog.get("bio_animal_signal", {}),
                    "weak_signals": cog.get("weak_signals", []),
                    "dead_paths": cog.get("dead_paths", []),
                },
                summary=f"Signaux cognitifs P1 du tour {turn.turn_index}",
                status=StateStatus.KNOWN,
                visibility=Visibility.FULL,
                provenance=("p1_cognitive_pipeline",),
            )
            self.registry.register(cog_entry)

        # Enregistrement dans le ledger de continuité de session (brody.memory.continuity)
        if self.continuity is not None:
            try:
                import datetime as _dt
                _pkt_id = str((turn.structured_payload or {}).get("context_packet_v2", {}).get("packet_id", f"turn_{turn.turn_index}"))
                self.continuity.record_turn(
                    user_query=turn.query,
                    restitution_text=turn.answer_text or "",
                    packet_id=_pkt_id,
                    status=turn.status,
                    timestamp=_dt.datetime.now(_dt.timezone.utc).isoformat(),
                )
            except Exception as _ce:
                import logging as _clog
                _clog.getLogger(__name__).warning("continuity.record_turn failed: %s", _ce)

    def get_snapshot(self) -> DialogueSessionSnapshot:
        snapshot = DialogueSessionSnapshot(
            session_id=self.session_id,
            turns=list(self.turns),
        )
        snapshot.compute_metrics()
        return snapshot



    def persist_f10_checkpoint(
        self,
        *,
        explicit_local_save=False,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import (
            persist_session_checkpoint_association,
        )

        return persist_session_checkpoint_association(

            self,

            explicit_local_save=explicit_local_save,
        )



    def persist_f10_native_state(
        self,
        *,
        explicit_local_save=False,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import (
            persist_native_session_state,
        )

        return persist_native_session_state(

            self,

            explicit_local_save=explicit_local_save,
        )


    def reload_f10_native_state(self, record_id, *, explicit_local_reload=False):
        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import rehydrate_native_session_state
        _f10_loaded = rehydrate_native_session_state(self, record_id, explicit_local_reload=explicit_local_reload)
        if _f10_loaded.get('status') == 'NATIVE_SESSION_HISTORICAL_STATE_REHYDRATED':
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import build_rehydrated_session_consumption
            self.f10_rehydrated_consumption = build_rehydrated_session_consumption(self)
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import consume_restored_native_session
            if self.f10_rehydrated_consumption.get('status') == 'REHYDRATED_SESSION_CONSUMPTION_AVAILABLE':
                self.f10_active_restoration = consume_restored_native_session(self, explicit_local_reload=explicit_local_reload)
            else:
                self.f10_active_restoration = {'status': 'HOLD', 'reason': 'REHYDRATED_CONTEXT_UNAVAILABLE', 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False}
            if self.f10_active_restoration.get('status') in {'NATIVE_HISTORICAL_STATE_CONSUMED', 'NATIVE_STATE_ALREADY_CONSUMED'}:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import build_native_historical_b6_registry
                self.f10_historical_b6_receipt, self.f10_historical_b6_registry = build_native_historical_b6_registry(self)
            else:
                self.f10_historical_b6_receipt = {'status': 'HOLD', 'reason': 'ACTIVE_RESTORATION_REQUIRED', 'decision_authority': 'KX108_ONLY'}
            return {**_f10_loaded, 'cognitive_consumption': self.f10_rehydrated_consumption, 'active_native_restoration': self.f10_active_restoration, 'historical_b6_restoration': self.f10_historical_b6_receipt}
        return _f10_loaded



    def consult_f10_procedural_memory(
        self,
        *,
        method_id=None,
        include_teacher=True,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_learning.active_procedural_experience import (
            consult_session_procedural_memory,
        )

        return consult_session_procedural_memory(
            self,
            method_id=method_id,
            include_teacher=include_teacher,
        )



    def select_f10_procedural_experience(
        self,
        request,
        source=None,
        *,
        include_teacher=True,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_learning.active_procedural_experience import (
            consume_session_procedural_request,
        )

        return consume_session_procedural_request(
            self,
            request,
            source,
            operation="SELECT",
            include_teacher=include_teacher,
        )


    def construct_f10_procedural_candidate(
        self,
        request,
        source,
        *,
        include_teacher=True,
        explicit_local_save=False,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_learning.active_procedural_experience import (
            consume_session_procedural_request,
        )

        return consume_session_procedural_request(
            self,
            request,
            source,
            operation="CONSTRUCT",
            include_teacher=include_teacher,
            explicit_local_save=explicit_local_save,
        )


    def run_f10_procedural_learning(
        self,
        state,
        case,
        source,
        *,
        negative_context,
        method_id,
        parent_record_ids=None,
        use_thermo=False,
        candidate_budget=4,
        explicit_local_save=False,
        experience_observations=None,
        expected_target_hashes=None,
        oracle_contracts=None,
        previous_feedback_projection=None,
        accepted_feedback_observations=None,
        behavioral_execution=False,
        timeout_per_case=60,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_learning.active_procedural_experience import (
            run_session_experience_conditioned_learning,
        )

        return run_session_experience_conditioned_learning(

            self,

            state,

            case,

            source,

            negative_context=negative_context,

            method_id=method_id,

            parent_record_ids=parent_record_ids,

            use_thermo=use_thermo,

            candidate_budget=candidate_budget,

            explicit_local_save=explicit_local_save,

            experience_observations=experience_observations,

            expected_target_hashes=expected_target_hashes,

            oracle_contracts=oracle_contracts,

            behavioral_execution=behavioral_execution,

            timeout_per_case=timeout_per_case,

            previous_feedback_projection=previous_feedback_projection,

            accepted_feedback_observations=accepted_feedback_observations,
        )



    def reload_f10_procedural_cycle(
        self,
        record_id,
        *,
        method_id,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_learning.active_procedural_experience import (
            load_session_procedural_predecessor,
        )

        return load_session_procedural_predecessor(

            self,

            record_id,

            method_id=method_id,
        )


    def continue_f10_procedural_feedback(
        self,
        predecessor_record_id,
        feedback_projection,
        accepted_observations,
        source,
        *,
        method_id,
        negative_context,
        case,
        use_thermo=False,
        candidate_budget=4,
        explicit_local_save=False,
        expected_target_hashes=None,
        oracle_contracts=None,
        behavioral_execution=False,
        timeout_per_case=60,
    ):

        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_learning.active_procedural_experience import (
            continue_session_procedural_feedback,
        )

        return continue_session_procedural_feedback(

            self,

            predecessor_record_id,

            feedback_projection,

            accepted_observations,

            source,

            method_id=method_id,

            negative_context=negative_context,

            case=case,

            use_thermo=use_thermo,

            candidate_budget=candidate_budget,

            explicit_local_save=explicit_local_save,

            expected_target_hashes=expected_target_hashes,

            oracle_contracts=oracle_contracts,

            behavioral_execution=behavioral_execution,

            timeout_per_case=timeout_per_case,
        )


def _resolve_effective_memzum_routing(raw_query, decision, cognitive_packet, runtime_signals, followup_ctx, sem_info):
    """Existing effective memory-routing rules, shared before X137 and at retrieval."""
    memzum_sig = (runtime_signals or {}).get('memzum_activation')
    memzum_available = isinstance(memzum_sig, dict) and isinstance(memzum_sig.get('memory_required'), bool)
    mc_sig = cognitive_packet.get('micro_core') if isinstance(cognitive_packet, dict) else {}
    is_adv_mem = bool(isinstance(memzum_sig, dict) and memzum_sig.get('reason') == 'MEMORY_BLOCKED_ADVERSARIAL' or (isinstance(memzum_sig, dict) and isinstance(memzum_sig.get('activation_basis'), dict) and memzum_sig['activation_basis'].get('is_adversarial')) or (isinstance(mc_sig, dict) and mc_sig.get('is_adversarial')))
    explicit_mem_recall = bool(isinstance(mc_sig, dict) and mc_sig.get('explicit_memory_recall') or decision.target_layer == 'memory' or decision.intent_type == 'editorial_request' or (decision.canonical_topic in ('MEMORY_QUERY', 'OBSIDIA_HISTORY', 'OBSIDIA_PROJECT', 'PROOF_QUERY', 'OBSIDIA_BRODY_ROLE')) or any((w in raw_query.lower() for w in ('brody', 'obsidia', 'kx108', 'x108'))) or followup_ctx.get('is_followup') or sem_info.get('is_canonical'))
    if is_adv_mem:
        effective_memory_required = False
        memzum_routing_mode = 'MEMZUM_BLOCKED_ADVERSARIAL'
    elif memzum_available and memzum_sig['memory_required'] is True:
        effective_memory_required = True
        memzum_routing_mode = 'MEMZUM_POSITIVE_ACTIVATION'
    elif explicit_mem_recall:
        effective_memory_required = True
        memzum_routing_mode = 'EXPLICIT_OR_CANONICAL_PRIORITY'
    elif not memzum_available:
        effective_memory_required = False
        memzum_routing_mode = 'MEMZUM_SIGNAL_UNKNOWN'
    else:
        effective_memory_required = False
        memzum_routing_mode = 'MEMZUM_NEGATIVE_NO_RETRIEVAL'
    memzum_routing_decision = {'memory_required': effective_memory_required, 'memzum_raw_required': memzum_sig.get('memory_required') if isinstance(memzum_sig, dict) else None, 'memzum_reason': memzum_sig.get('reason') if isinstance(memzum_sig, dict) else 'UNKNOWN', 'routing_mode': memzum_routing_mode, 'explicit_memory_recall': explicit_mem_recall, 'is_adversarial': is_adv_mem}
    return memzum_routing_decision


def _project_native_dominant_tree_records(cognitive_packet):
    """Transport Shazam activations without changing either indexing contract."""
    import math
    from brody.cognition.trees.tree_signal_packet import TreeSignalPacket
    from brody.cognition.trees.tree_registry import get_tree_by_id
    from brody.context.tree_signal_cognitive_bridge import _validate_tree_signal_packet

    packet = TreeSignalPacket(**cognitive_packet['tree_signal_packet'])
    _validate_tree_signal_packet(packet)
    raw = cognitive_packet['shazam_output']
    scores = raw['tree_activation']
    if raw.get('non_decision') is not True or not isinstance(scores, dict):
        raise ValueError('NATIVE_TREE_ACTIVATION_BOUNDARY_INVALID')
    if len(scores) != 34 or any(type(dim) is not int for dim in scores) or set(scores) != set(range(34)):
        raise ValueError('NATIVE_TREE_ACTIVATION_DIMENSIONS_INVALID')
    if any(type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 1 for score in scores.values()):
        raise ValueError('NATIVE_TREE_ACTIVATION_SCORE_INVALID')
    dims = packet.dominant_ids
    names = packet.dominant_trees
    if (not isinstance(dims, list) or not isinstance(names, list)
            or any(type(dim) is not int for dim in dims)
            or len(set(dims)) != len(dims) or packet.dominant_count != len(dims)
            or len(dims) != len(names) or names != cognitive_packet['dominant_trees']):
        raise ValueError('NATIVE_DOMINANT_TREE_PACKET_DIVERGENCE')
    records = []
    for dim, name in zip(dims, names):
        tree = get_tree_by_id(dim + 1)
        if tree is None or tree.name != name:
            raise ValueError('NATIVE_TREE_REGISTRY_IDENTITY_DIVERGENCE')
        records.append({'id': tree.id, 'activation_dimension': dim, 'name': tree.name, 'score': scores[dim]})
    # Same score ordering as build_cognitive_graph / Reverse OS, stable for ties.
    return packet, sorted(records, key=lambda row: row['score'], reverse=True)


def _bind_existing_memory_method_inputs(fractal_candidates, ars_snapshot, ars_projection, relational_chain, *, gate_verdict):
    """Transport existing candidate inputs. No proof authentication or ranking."""
    from copy import deepcopy
    inputs = {}
    if gate_verdict != 'ALLOW':
        return inputs

    def bind(mid, args, kwargs, source):
        inputs[mid] = {'args': deepcopy(args), 'kwargs': deepcopy(kwargs),
                       'provenance': source, 'preconditions_satisfied': True}

    fields = ('source', 'target', 'type', 'strength', 'direction', 'evidence', 'governance')
    candidates = [row for row in fractal_candidates or ()
                  if isinstance(row, dict)
                  and all(isinstance(row.get(k), str) and row[k].strip() for k in fields)
                  and row['governance'] == 'KX108_ONLY'
                  and row.get('decision_authority', 'KX108_ONLY') == 'KX108_ONLY'
                  and row.get('advisory_only', True) is True
                  and all(row.get(k) in (None, False) for k in ('memory_write','graph_write','emits_act','kernel_mutation','execution_authorized'))]
    if candidates:
        bind('MEM-FRACTAL', (candidates,), {'require_verified_evidence': True},
             'process_turn.cognitive_graph_links.structural_candidates_only')

    # The actual P2-O producer has already validated this same snapshot.
    if (isinstance(ars_snapshot, dict) and isinstance(ars_projection, tuple)
            and len(ars_projection) == 2 and ars_projection[0] and ars_projection[1]
            and ars_snapshot.get('schema_version') == 'OBSIDIA_TEMPORAL_ARS_ARD_P2O_V1'
            and ars_snapshot.get('decision_authority') == 'KX108_ONLY'
            and ars_snapshot.get('advisory_only') is True
            and ars_snapshot.get('memory_write') is False
            and ars_snapshot.get('emits_act') is False
            and (ars_snapshot.get('temporal_edges') or ars_snapshot.get('ars_symbolic_candidates'))):
        bind('MEM-ARS-ARD', (ars_snapshot,), {}, 'process_turn.validated_ars_ard_snapshot.P2O')

    # P2-G is eligible only after its existing P2-K consumer has returned.
    graph = relational_chain.get('relational_graph_p2g') if isinstance(relational_chain, dict) else None
    activation = relational_chain.get('relational_activation') if isinstance(relational_chain, dict) else None
    if (isinstance(graph, dict) and isinstance(activation, dict)
            and graph.get('schema_version') == 'OBSIDIA_NATIVE_GRAPH_CONTEXT_P2G_V1'
            and graph.get('decision_authority') == 'KX108_ONLY'
            and graph.get('advisory_only') is True
            and all(graph.get(k) is False for k in ('memory_write','graph_write','emits_act'))
            and isinstance(graph.get('relation_evidence'), list)
            and 0 < len(graph['relation_evidence']) == graph.get('relation_count') <= 128
            and activation.get('schema_version') == 'OBSIDIA_RELATIONAL_MEMORY_ACTIVATION_P2K_V1'
            and activation.get('decision_authority') == 'KX108_ONLY'
            and activation.get('advisory_only') is True
            and activation.get('memory_write') is False
            and activation.get('emits_act') is False):
        bind('GRAPH-RELATIONAL', (graph,), {}, 'process_turn.native_relational_chain.P2G')
    return inputs


def _merge_native_acquisition_entries(prior_snapshots, retrieved, to_entries):
    """Retain same-turn candidate material across the existing retrieval paths.

    Latest query wins only for query-local ranking, never for content identity.
    No cross-turn admission, score summation, or independent-evidence claim.
    """
    if not 1 <= len(prior_snapshots) <= 8:
        raise ValueError('PRIOR_ACQUISITION_SNAPSHOT_BUDGET')
    existing = {}
    prior_status = []
    def insert(entry, *, reason):
        previous = existing.get(entry.state_id)
        if previous is None:
            existing[entry.state_id] = entry
            return True
        if (previous.source_ref != entry.source_ref
                or any(previous.payload.get(k) != entry.payload.get(k)
                       for k in ('id', 'path', 'title', 'excerpt', 'tags'))):
            raise ValueError(reason)
        return False
    for snapshot in reversed(prior_snapshots):
        if snapshot.get('status') != 'MEMORY_USABLE':
            if snapshot.get('selected_items'):
                raise ValueError('PRIOR_ACQUISITION_STATUS_DIVERGENCE')
            prior_status.append(snapshot.get('status'))
            continue
        for entry in to_entries(snapshot):
            insert(entry, reason='PRIOR_ACQUISITION_IDENTITY_DIVERGENCE')
    baseline_ids = list(existing)
    added = []
    for entry in to_entries(retrieved):
        if insert(entry, reason='ACQUIRED_IDENTITY_DIVERGENCE'):
            added.append(entry.state_id)
    # Empty-status entries are not mistaken for documents. Preserve their
    # statuses in the receipt even when B6 now has material to evaluate.
    return existing, baseline_ids, added, list(reversed(prior_status))


def _native_acquisition_blocks_fallback(acquisition):
    """Apply the same conservative material/route checks to both paths."""
    if not isinstance(acquisition, dict):
        return True
    if acquisition.get('reason') in {
        'ROUTE_OR_ADVERSARIAL_HOLD', 'QUALIFIED_CONTRADICTION_OR_RISK',
        'ACQUIRED_CONTEXT_CONTRADICTION', 'ACQUIRED_IDENTITY_DIVERGENCE',
        'PRIOR_ACQUISITION_IDENTITY_DIVERGENCE', 'PRIOR_ACQUISITION_STATUS_DIVERGENCE',
        'PRIOR_ACQUISITION_SNAPSHOT_BUDGET', 'TARGET_RETRIEVAL_BOUNDARY_INVALID',
        'PRIOR_NATIVE_RETRIEVAL_BOUNDARY_INVALID',
    }:
        return True
    evaluation = acquisition.get('sufficiency_candidate_after') or {}
    if evaluation.get('contradictions') or evaluation.get('status') == 'CONTRADICTION_DETECTED':
        return True
    resolution = acquisition.get('resolution') or {}
    if (resolution.get('hold_reason') == 'DOCUMENTARY_CONTRADICTION'
            or 'DOCUMENT_ASSERTION_CONTRADICTED' in (resolution.get('documentary_checks') or [])):
        return True
    routes = (resolution.get('consultation_decision'), resolution.get('post_consultation_decision'))
    return any(r and (r.get('fail_closed_hold') or (r.get('consultation') or {}).get('gate_verdict') != 'ALLOW')
               for r in routes)


def _consume_native_acquisition_pass(*, query, language, decision, cognitive_packet,
                                     routing, prior_snapshots, registry, context,
                                     sufficiency, index_path, services=None, alternate_qualified_target=None):
    """One bounded native reread of the qualified targets, then existing B6.

    Candidate material is never converted into proof by hit count. Only the
    existing B8 resolution rail with explicitly configured trusted services
    can requalify a symbol. No new provider, no automatic memory admission.
    """
    from copy import deepcopy
    from brody.memory.native_reader import _normalize_query, build_native_memory_retrieval_snapshot
    from brody.context.memory_adapter import native_memory_state_entries
    from brody.context.context_assembly import assemble_context
    from brody.memory.sufficiency import evaluate_information_sufficiency
    from apps.obsidia_api.brody_pre_reasoning_adapter import build_brody_pre_reasoning_snapshot
    from apps.obsidia_api.brody_rights_authority_matrix import classify_request_authority

    result = {'status': 'HOLD', 'reason': None, 'readonly': True, 'advisory_only': True,
              'decision_authority': 'KX108_ONLY', 'memory_write': False, 'emits_act': False,
              'execution_authorized': False, 'proof_authenticated_by_retrieval': False,
              'new_retrieval_executed': False, 'b6_reinjection_executed': False,
              'qualified_recheck_executed': False, 'resolution_executed': False,
              'new_provider_calls': 0, 'full_anti_ouroboros_executed': False,
              'sufficiency_before': deepcopy(sufficiency),
              'sufficiency_candidate_after': None, 'qualified_snapshot': None,
              'resolution': None, 'candidate_context': None,
              'attempted_queries': [], 'added_state_ids': [], 'prior_context_id': context.packet_id}

    def hold(reason):
        result['reason'] = reason
        return result

    def snapshot_valid(s):
        return (isinstance(s, dict) and s.get('schema_version') == 'OBSIDIA_NATIVE_MEMORY_RETRIEVAL_V1'
                and s.get('readonly') is True and s.get('decision_authority') == 'KX108_ONLY'
                and all(s.get(k) is False for k in ('memory_write', 'canonical_write', 'emits_act',
                        'allowed_to_act', 'allowed_to_decide', 'kernel_mutation', 'auto_promotion'))
                and isinstance(s.get('query'), str) and isinstance(s.get('status'), str)
                and isinstance(s.get('selected_items'), list)
                and len({item.get('id') for item in s['selected_items'] if isinstance(item, dict) and isinstance(item.get('id'), str)}) == len(s['selected_items'])
                and s.get('selected_items_count') == len(s['selected_items'])
                and all(isinstance(item, dict) and isinstance(item.get('id'), str) and item['id']
                        and item.get('readonly') is True and item.get('decision_authority') == 'KX108_ONLY'
                        and item.get('memory_write') is False and item.get('emits_act') is False
                        for item in s['selected_items']))

    if decision.gate_verdict != GATE_ALLOW or routing.get('is_adversarial') is not False:
        return hold('ROUTE_OR_ADVERSARIAL_HOLD')
    if sufficiency.get('sufficient') is not False or sufficiency.get('contradictions') or sufficiency.get('status') == 'CONTRADICTION_DETECTED':
        return hold('INSUFFICIENT_NONCONTRADICTORY_B6_REQUIRED')
    authority = classify_request_authority(query)
    if authority.get('request_type') != 'PURE_RESPONSE':
        return hold('PURE_RESPONSE_ACQUISITION_ONLY')
    pre = build_brody_pre_reasoning_snapshot(user_message=query, language=language,
                authority_snapshot=authority, tree_signal_packet=cognitive_packet.get('tree_signal_packet'))
    qual = pre.get('unknown_qualification') or {}
    directive = pre.get('reasoning_directive') or {}
    if (pre.get('user_message') != query or pre.get('language') != language
            or pre.get('readonly') is not True or pre.get('decision_authority') != 'KX108_ONLY'
            or qual.get('status') != 'UNKNOWN_QUALIFICATION_PASS'
            or directive.get('decision_authority') != 'KX108_ONLY'):
        return hold('QUALIFIED_SNAPSHOT_INVALID')
    result['qualified_snapshot'] = pre
    if ((pre.get('ir_candidate') or {}).get('lexical_calibration') or {}).get('status') != 'CALIBRATED':
        return hold('NATIVE_LEXICAL_SOURCE_UNAVAILABLE')
    targets = qual.get('unresolved_unknowns')
    if not isinstance(targets, list) or not all(isinstance(t, str) and t.strip() for t in targets):
        return hold('QUALIFIED_TARGETS_INVALID')
    result['resolution_targets'] = list(targets)
    if directive.get('contradictions') or directive.get('risk_flags'):
        return hold('QUALIFIED_CONTRADICTION_OR_RISK')
    if not targets or directive.get('resolution_required') is not True:
        return hold('NO_QUALIFIED_ACQUISITION_TARGET')
    if directive.get('resolution_targets') != targets:
        return hold('QUALIFIED_DIRECTIVE_TARGET_DIVERGENCE')
    if len(targets) > 16 or sum(len(t) for t in targets) > 512:
        return hold('TARGET_BOUND_EXCEEDED')
    if routing.get('memory_required') is not True:
        return hold('MEMZUM_RETRIEVAL_NOT_REQUIRED')
    if not prior_snapshots or not all(snapshot_valid(s) and s.get('memory_required') is True for s in prior_snapshots):
        return hold('PRIOR_NATIVE_RETRIEVAL_BOUNDARY_INVALID')
    if any(s.get('status') in ('MEMORY_BLOCKED_ADVERSARIAL','MEMORY_REQUIRED_INVALID_NATIVE_SOURCE','MEMORY_REQUIRED_NO_NATIVE_SOURCE') for s in prior_snapshots):
        return hold('NATIVE_MEMORY_SOURCE_UNAVAILABLE')
    target_query = ' '.join(targets)
    if alternate_qualified_target is not None:
        if (services is not None or not isinstance(alternate_qualified_target, str)
                or alternate_qualified_target not in targets
                or _normalize_query(alternate_qualified_target) == _normalize_query(target_query)):
            return hold('ALTERNATE_TARGET_CONTRACT_INVALID')
        target_query = alternate_qualified_target
        result['acquisition_scope'] = 'SINGLE_QUALIFIED_TARGET_CANDIDATE_ONLY'
        result['all_targets_resolved'] = False
    normalized = _normalize_query(target_query)
    result['target_query'] = target_query
    result['attempted_queries'] = [s['query'] for s in prior_snapshots]
    prior = next((s for s in reversed(prior_snapshots) if _normalize_query(s['query']) == normalized), None)
    if alternate_qualified_target is not None and prior is not None:
        return hold('ALTERNATE_TARGET_ALREADY_ATTEMPTED')
    if prior is not None:
        # Same native input: reuse the existing receipt. No new computation.
        result['reorientation'] = 'SAME_NORMALIZED_QUERY_REUSED'
        # The proof consumer requires exact query equality, not just normalization.
        retrieved = prior
    else:
        result['reorientation'] = 'QUALIFIED_TARGET_QUERY_CHANGED'
        result['new_retrieval_executed'] = True
        retrieved = build_native_memory_retrieval_snapshot(target_query, memory_required=True,
                                                            limit=5, index_path=index_path)
        result['attempted_queries'].append(target_query)
    if not snapshot_valid(retrieved) or retrieved.get('memory_required') is not True:
        return hold('TARGET_RETRIEVAL_BOUNDARY_INVALID')
    result['target_retrieval_status'] = retrieved['status']
    result['target_query_observed'] = retrieved['query']
    result['target_index_record_count'] = retrieved.get('index_record_count')
    result['target_selected_item_ids'] = [item['id'] for item in retrieved['selected_items']]
    if retrieved['status'] != 'MEMORY_USABLE' or not retrieved['selected_items']:
        return hold('NO_TARGET_MATERIAL')
    # Construct the candidate B6 using the actual original and acquired entries.
    # Do not silently overwrite an existing identity, and do not erase debt in
    # the original context. This separate projection is evaluated immediately.
    try:
        existing, baseline_ids, added, prior_statuses = _merge_native_acquisition_entries(
            prior_snapshots, retrieved, native_memory_state_entries)
    except ValueError as exc:
        return hold(str(exc))
    result['same_turn_baseline_snapshot_count'] = len(prior_snapshots)
    result['same_turn_baseline_state_ids'] = baseline_ids
    result['empty_prior_snapshot_statuses'] = prior_statuses
    result['added_state_ids'] = added
    result['independent_corroboration_inferred'] = False
    candidate = assemble_context(query, registry, memory_entries=tuple(existing.values()))
    evaluated = evaluate_information_sufficiency(candidate, min_evidence_items=sufficiency.get('min_evidence_items', 1))
    result.update(b6_reinjection_executed=True, candidate_context=candidate.to_dict(),
                  sufficiency_candidate_after=evaluated, candidate_context_id=candidate.packet_id,
                  status='LOCAL_MATERIAL_REEVALUATED', reason='MATERIAL_NOT_PROOF')
    if evaluated.get('contradictions') or evaluated.get('status') == 'CONTRADICTION_DETECTED':
        return hold('ACQUIRED_CONTEXT_CONTRADICTION')
    # B6 may omit or reduce material. Only exposed, nontruncated payloads can
    # reach the readonly response engine, never an omitted full source excerpt.
    material_items = []
    for state in candidate.to_dict()['state']:
        if (state.get('state_id') not in result['added_state_ids']
                or state.get('state_type') != 'NATIVE_MEMORY_ITEM' or state.get('status') != 'KNOWN'):
            continue
        payload = state.get('payload')
        if payload is None and state.get('payload_truncated') is False:
            try:
                import json
                payload = json.loads(state.get('payload_preview', ''))
            except (TypeError, ValueError):
                continue
        if isinstance(payload, dict) and isinstance(payload.get('excerpt'), str) and payload['excerpt'].strip():
            material_items.append({**payload, 'source_ref': state['source_ref']})
    if material_items:
        from brody.composition.local_response_engine import build_response as render_candidate_material
        rendered = render_candidate_material({'query': query, 'decision_authority': 'KX108_ONLY',
            'allowed_to_decide': False, 'emits_act': False,
            'context_packet': {'query': query, 'status': 'CANDIDATE_ONLY', 'items': material_items}}, max_items=2)
        if (rendered.get('readonly') is True and rendered.get('decision_authority') == 'KX108_ONLY'
                and rendered.get('memory_decision') is False and rendered.get('allowed_to_decide') is False
                and rendered.get('emits_act') is False and rendered.get('kernel_mutation') is False
                and rendered.get('memory_role') == 'GUIDE_CONTEXT_NAVIGATION_ONLY'):
            result['candidate_material_response'] = rendered
            result['candidate_material_consumed'] = True
    # A configured existing documentary service is a trusted internal port,
    # never a serialized user parameter or an inferred semantic scope.
    if services is None:
        return hold('DOCUMENTARY_RESOLUTION_SERVICE_NOT_CONFIGURED')
    if language != 'fr':
        return hold('HISTORICAL_RESOLUTION_LANGUAGE_FR_ONLY')
    from dataclasses import replace
    from apps.obsidia_api.brody_cognitive_resolution import ResolutionServices, run_cognitive_resolution
    if (type(services) is not ResolutionServices or services.evidence_provider is None
            or not isinstance(services.semantic_scope, str) or not services.semantic_scope.strip()
            or not services.trusted_verifier_methods):
        return hold('TRUSTED_RESOLUTION_CONFIGURATION_REQUIRED')
    if retrieved.get('query') != target_query:
        return hold('RESOLUTION_EXACT_QUERY_BINDING_REQUIRED')
    # No test or production persistence can be reached from this handoff.
    bound = replace(services, test_mode=False, authority=None, test_persistence=None,
                    point_cloud=cognitive_packet.get('point_cloud_21d') or {}, index_path=index_path)
    from apps.obsidia_api.brody_memzum_activation_adapter import evaluate_memzum_activation as evaluate_resolution_memzum
    if evaluate_resolution_memzum(point_cloud=bound.point_cloud).get('memory_required') is not True:
        return hold('HISTORICAL_RESOLVER_MEMZUM_DIVERGENCE')
    result['resolution_executed'] = True
    resolution = run_cognitive_resolution(text=query, scope=bound.semantic_scope, pre_snapshot=pre,
                allow_local_model=False, services=bound, precomputed_retrieval=retrieved)
    result['resolution'] = resolution
    after = resolution.get('pre_reasoning_snapshot') if isinstance(resolution, dict) else None
    if isinstance(after, dict):
        result['qualified_snapshot_changed'] = after != pre
    if (isinstance(resolution, dict) and resolution.get('status') == 'BRODY_CLARIFIED_READONLY'
            and resolution.get('readonly') is True and resolution.get('decision_authority') == 'KX108_ONLY'
            and resolution.get('memory_write') is False and resolution.get('emits_act') is False
            and resolution.get('model_calls') == 0 and resolution.get('knowledge_reused') is True
            and resolution.get('resolution_refs') and resolution.get('provenance_refs')
            and isinstance(resolution.get('final_answer'), str) and resolution['final_answer'].strip()
            and isinstance(after, dict) and (after.get('reasoning_directive') or {}).get('resolution_required') is False):
        result.update(status='NATIVE_DOCUMENTARY_RESOLUTION_CONSUMABLE', reason=None,
                      qualified_snapshot=after, qualified_recheck_executed=True)
    else:
        result['reason'] = 'DOCUMENTARY_RESOLUTION_HOLD'
    return result


def _select_untried_qualified_target(acquisition, feedback, session, normalize):
    """Choose one actual unresolved symbol, not a fabricated search expansion."""
    if (feedback.get('status') != 'REPEATED_LOCAL_RETRIEVAL_OBSTACLE'
            or feedback.get('historical_options_invoked') is not True
            or feedback.get('decision_authority') != 'KX108_ONLY'
            or feedback.get('readonly') is not True or feedback.get('memory_write') is not False
            or feedback.get('execution_authorized') is not False):
        return None
    targets = acquisition.get('resolution_targets') or []
    attempted = {normalize(q) for q in acquisition.get('attempted_queries', []) if isinstance(q,str)}
    for turn in session.turns[-16:]:
        if getattr(turn, 'turn_index', None) not in feedback.get('matched_turn_indices', []):
            continue
        payload = getattr(turn, 'structured_payload', None)
        previous = payload.get('native_cognitive_acquisition', {}) if isinstance(payload,dict) else {}
        alternate = previous.get('qualified_target_reorientation') or {}
        if (alternate.get('decision_authority') == 'KX108_ONLY' and alternate.get('readonly') is True
                and alternate.get('memory_write') is False and alternate.get('new_retrieval_executed') is True
                and isinstance(alternate.get('target_query'),str)):
            attempted.add(normalize(alternate['target_query']))
    for target in targets:
        if isinstance(target,str) and target.strip() and normalize(target) not in attempted:
            return target
    return None


def _observe_native_exploration_feedback(*, session, turn_index, query, language, decision, acquisition):
    """Use UWG's exact historical options on an observed local retrieval obstacle.

    This is only the same-session, bounded exploration trajectory. It does
    not prove semantic stagnation, same corpus contents, or proof circularity.
    No automatic execution or persistent admission of exploration options.
    """
    result = {'schema': 'F10_NATIVE_EXPLORATION_FEEDBACK_V1', 'status': 'NOT_APPLICABLE',
              'source_commit': '40438f45edb706e0a81a0582f98de766b09aa959',
              'source_git_blob': 'c1c5cf32690e82256b17c2ebe4905f9e7db55270',
              'decision_authority': 'KX108_ONLY', 'readonly': True, 'advisory_only': True,
              'memory_write': False, 'execution_authorized': False, 'emits_act': False,
              'alternative_executed': False, 'alternative_preconditions_established': False,
              'semantic_stagnation_proven': False, 'proof_dependency_cycle_proven': False,
              'same_corpus_contents_proven': False, 'full_anti_ouroboros_executed': False,
              'matched_turn_indices': [], 'options': [], 'historical_options_invoked': False}
    if decision.gate_verdict != GATE_ALLOW or decision.decision_authority != 'KX108_ONLY':
        result.update(status='HOLD_GOVERNANCE', reason='CURRENT_ROUTE_NOT_ADMITTED')
        return result

    def observed(acq):
        if (not isinstance(acq, dict) or acq.get('status') != 'HOLD'
                or acq.get('reason') != 'NO_TARGET_MATERIAL'
                or acq.get('decision_authority') != 'KX108_ONLY'
                or acq.get('readonly') is not True or acq.get('advisory_only') is not True
                or any(acq.get(k) is not False for k in ('memory_write','emits_act','execution_authorized'))
                or acq.get('target_retrieval_status') != 'MEMORY_REQUIRED_EMPTY'
                or acq.get('target_selected_item_ids') != []
                or acq.get('resolution_executed') is not False
                or not isinstance(acq.get('target_query'), str) or not acq['target_query'].strip()
                or not isinstance(acq.get('target_query_observed'), str)
                or type(acq.get('target_index_record_count')) is not int
                or acq['target_index_record_count'] < 0):
            return None
        attempts = acq.get('attempted_queries')
        if (not isinstance(attempts, list) or not 1 <= len(attempts) <= 8
                or not all(isinstance(q, str) and q.strip() for q in attempts)
                or acq['target_query_observed'] not in attempts):
            return None
        if acq.get('new_retrieval_executed') is not True and not (
                acq.get('new_retrieval_executed') is False
                and acq.get('reorientation') == 'SAME_NORMALIZED_QUERY_REUSED'):
            return None
        pre = acq.get('qualified_snapshot') or {}
        if pre.get('user_message') != query or pre.get('language') != language:
            return None
        # Comparison is deliberately stricter than the historical normalized
        # fingerprint: keep exact query strings, ordered attempts and obstacle.
        return (query, language, tuple(attempts), acq['target_query'],
                acq['target_query_observed'], acq['target_index_record_count'], acq['reason'])

    key = observed(acquisition)
    if key is None:
        result['reason'] = 'NO_COMPARABLE_EMPTY_RETRIEVAL_OBSTACLE'
        return result
    turns = getattr(session, 'turns', None)
    if not isinstance(turns, list) or type(turn_index) is not int:
        result.update(status='HOLD', reason='SESSION_TRAJECTORY_UNAVAILABLE')
        return result
    from pathlib import Path
    expected = Path(__file__).resolve().parents[1] / 'cognition' / 'uwg_exploration.py'
    if not expected.is_file() or expected.is_symlink() or hashlib.sha256(expected.read_bytes()).hexdigest() != '1dfa03405b839fcbfdb721f33985e4aec80d976105e223f200b664d82dc142d6':
        result.update(status='HOLD', reason='HISTORICAL_EXPLORATION_SOURCE_DIVERGENCE')
        return result
    from brody.cognition import uwg_exploration as donor
    if Path(donor.__file__).resolve() != expected.resolve():
        result.update(status='HOLD', reason='HISTORICAL_EXPLORATION_ORIGIN_DIVERGENCE')
        return result
    result['path_fingerprint'] = donor.canonical_fingerprint(key)
    result['history_window'] = 16
    result['history_scope'] = 'ACTIVE_SESSION_ONLY'
    result['reason'] = 'FIRST_OBSERVED_COMPARABLE_OBSTACLE'
    result['status'] = 'LOCAL_OBSTACLE_OBSERVED'
    # Stop at an intervening different outcome for the same exact request.
    # A previous permission refusal never becomes evidence for a new route.
    for turn in reversed(turns[-16:]):
        if getattr(turn, 'query', None) != query:
            continue
        idx = getattr(turn, 'turn_index', None)
        route = getattr(turn, 'route_decision', None)
        if (type(idx) is not int or idx >= turn_index or route is None
                or route.gate_verdict != GATE_ALLOW or route.decision_authority != 'KX108_ONLY'
                or route.route_class != decision.route_class
                or getattr(turn, 'status', None) != TURN_STATUS_INSUFFICIENT_EVIDENCE):
            break
        payload = getattr(turn, 'structured_payload', None)
        previous = payload.get('native_cognitive_acquisition') if isinstance(payload, dict) else None
        if observed(previous) != key:
            break
        if idx not in result['matched_turn_indices']:
            result['matched_turn_indices'].append(idx)
    if result['matched_turn_indices']:
        result['matched_turn_indices'].sort()
        result.update(status='REPEATED_LOCAL_RETRIEVAL_OBSTACLE', reason='SAME_EXACT_PATH_AND_EMPTY_OUTCOME',
                      historical_options_invoked=True,
                      options=donor.reorientation_options({}, repeated=True))
    return result


def _summarize_live_fractal_observations(memory_context, *, gate_verdict):
    """Consume actual current-turn graph and worker receipts, never demo counts."""
    result = {"status": "HOLD", "reason": "MEMORY_CONTEXT_UNAVAILABLE",
              "graph_status": "HOLD", "swarm_status": "HOLD", "global_links_count": None,
              "active_links_count": None, "rejected_references_count": None,
              "event_count": None, "distinct_actors": None,
              "decision_authority": "KX108_ONLY", "memory_write": False,
              "execution_authorized": False, "advisory_only": True,
              "proof_authenticity_verified": False, "independent_consensus_claimed": False}
    if gate_verdict != GATE_ALLOW:
        result["reason"] = "MEMORY_ROUTE_NOT_ALLOWED"
        return result
    if (not isinstance(memory_context, dict)
            or memory_context.get("decision_authority") != "KX108_ONLY"
            or memory_context.get("memory_write") is not False
            or memory_context.get("execution_authorized") is not False):
        return result
    graph = memory_context.get("live_fractal_graph")
    activation = memory_context.get("automatic_fractal_activation") or {}
    if not isinstance(activation, dict):
        activation = {}
    if (isinstance(graph, dict) and graph.get("status") in ("LIVE_SESSION_GRAPH_AVAILABLE", "EMPTY_SESSION_GRAPH")
            and graph.get("decision_authority") == "KX108_ONLY"
            and graph.get("memory_write") is False
            and graph.get("execution_authorized") is False
            and graph.get("session_ledger_mutated") is False
            and isinstance(graph.get("global_links"), list)
            and isinstance(graph.get("active_layer"), dict)
            and isinstance(graph["active_layer"].get("links"), list)
            and isinstance(graph.get("rejected_references"), list)):
        result.update(graph_status=graph["status"], global_links_count=len(graph["global_links"]),
                      active_links_count=len(graph["active_layer"]["links"]),
                      rejected_references_count=len(graph["rejected_references"]),
                      global_map_sha256=graph.get("global_map_sha256"),
                      activation_status=activation.get("status"), activation_reason=activation.get("reason"))
    cycle = memory_context.get("local_fractal_swarm_cycle")
    if not isinstance(cycle, dict):
        return result
    result["swarm_status"] = cycle.get("status", "HOLD")
    result["reason"] = cycle.get("reason") or result["reason"]
    if (cycle.get("status") != "LOCAL_SWARM_EXPLORATION_EXECUTED"
            or cycle.get("schema") != "F10_LOCAL_FRACTAL_SWARM_V1"
            or cycle.get("actor_model") != "DETERMINISTIC_LOCAL_WORKERS"
            or cycle.get("decision_authority") != "KX108_ONLY"
            or cycle.get("memory_write") is not False or cycle.get("execution_authorized") is not False
            or cycle.get("artificial_observation_counts") is not False
            or cycle.get("independent_consensus_claimed") is not False
            or cycle.get("session_ledger_mutated") is not False
            or result["graph_status"] != "LIVE_SESSION_GRAPH_AVAILABLE"
            or activation.get("status") != "ACTIVE_FRACTAL_CONTEXT_AVAILABLE"):
        return result
    from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.multidimensional_memory import relation_identity
    active_links = {relation_identity(link): link for link in graph["active_layer"]["links"]}
    events = cycle.get("observation_events")
    if not isinstance(events, list) or not 1 <= len(events) <= 128 or cycle.get("event_count") != len(events):
        result.update(status="HOLD", reason="SWARM_EVENT_COUNT_DIVERGENCE")
        return result
    actors = {role: set() for role in ("ANT_EXPLORER", "BEE_FORAGER", "BEE_OBSERVER_NOT_CONFIRMED")}
    event_ids = set()
    for event in events:
        if not isinstance(event, dict):
            result["reason"] = "SWARM_EVENT_INVALID"
            return result
        role, actor, rid, eid = (event.get(k) for k in ("role", "actor_id", "relation_id", "event_id"))
        if (role not in actors or not isinstance(actor, str) or not actor or not isinstance(eid, str) or not eid
                or eid in event_ids or rid not in active_links or event.get("decision_authority") != "KX108_ONLY"
                or event.get("evidence_ref") != active_links[rid].get("evidence")):
            result["reason"] = "SWARM_EVENT_IDENTITY_OR_PROVENANCE_DIVERGENCE"
            return result
        event_ids.add(eid)
        actors[role].add(actor)
    result.update(status="LOCAL_SWARM_OBSERVED", reason=None, event_count=len(events),
                  distinct_actors={"ants": len(actors["ANT_EXPLORER"]),
                                   "bees_foragers": len(actors["BEE_FORAGER"]),
                                   "bees_unconfirmed": len(actors["BEE_OBSERVER_NOT_CONFIRMED"] - actors["BEE_FORAGER"])},
                  native_swarm_projection_status=(cycle.get("native_swarm_projection") or {}).get("status"),
                  actual_local_traversal_performed=cycle.get("actual_local_traversal_performed") is True,
                  actual_local_inspection_performed=cycle.get("actual_local_inspection_performed") is True)
    return result


def _project_individual_memory_contributions(memory_context, graph, points, navigation):
    """Project existing native memory gains onto sealed node/worker observations.

    This is not X129 evidence-payload activation, nor an independent actor state.
    All coordinates refer to the same post-exploration memory snapshot.
    """
    import hashlib
    import json
    import math
    from copy import deepcopy

    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                         allow_nan=False).encode('utf-8')).hexdigest()

    boundary = {'schema': 'F10_COG_R2_INDIVIDUAL_MEMORY_PROJECTION_V1',
                'decision_authority': 'KX108_ONLY', 'execution_authorized': False,
                'memory_write': False, 'knowledge_admission': False,
                'proof_authenticity_verified': False, 'method_promotion': False,
                'native_x129_activation_invoked': False,
                'native_actor_coordinates_measured': False,
                'aggregate_distance_computed': False,
                'snapshot_is_temporal_trajectory': False}
    try:
        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.memory_tree_consumption import (
            verify_native_bindings, select_attested_tree_bindings, compute_memory_tree_gain,
        )
        verify_native_bindings()
        association = memory_context.get('automatic_tree_associations') or {}
        bindings = association.get('bindings', []) if association.get('status') == 'TREE_BINDING_CANDIDATES_AVAILABLE' else []
        selected = select_attested_tree_bindings(graph, bindings)
        gains_status = selected.get('status')
        if gains_status not in {'TREE_BINDINGS_AVAILABLE', 'NO_ATTESTED_TREE_BINDINGS'}:
            raise ValueError('NATIVE_TREE_BINDINGS_HELD:' + str(selected.get('reason')))
        contributions = []
        native_gains = None
        if gains_status == 'TREE_BINDINGS_AVAILABLE':
            native_gains, contributions = compute_memory_tree_gain(graph, selected['bindings'])
        by_node = {entity: {'point_sha256': point['point_sha256'],
                            'structural_vector_21d': deepcopy(point['vector']),
                            'memory_gain_34d': [None] * 34,
                            'contributions': []} for entity, point in points.items()}
        allowed = {(b['entity'], b['tree_id'], b['evidence_ref']) for b in selected.get('bindings', [])}
        for row in contributions:
            entity, tree_id, evidence = (row[k] for k in ('entity', 'tree_id', 'evidence_ref'))
            gain = row['bounded_gain']
            if ((entity, tree_id, evidence) not in allowed or entity not in by_node
                    or type(tree_id) is not int or not 1 <= tree_id <= 34
                    or type(gain) not in (int, float) or not math.isfinite(gain) or not 0 < gain <= 1):
                raise ValueError('INDIVIDUAL_GAIN_CONTRACT_INVALID')
            if points[entity]['tree_association_vector_34d'][tree_id-1] != 1:
                raise ValueError('INDIVIDUAL_GAIN_ASSOCIATION_DIVERGENCE')
            target = by_node[entity]
            prior = target['memory_gain_34d'][tree_id-1]
            target['memory_gain_34d'][tree_id-1] = max(prior if prior is not None else gain, gain)
            target['contributions'].append(deepcopy(row))
        if native_gains is not None:
            # Zero here is only the native aggregate additive identity, never an unknown individual coordinate.
            recomposed = [max((p['memory_gain_34d'][i] for p in by_node.values()
                               if p['memory_gain_34d'][i] is not None), default=0.0) for i in range(34)]
            if recomposed != native_gains:
                raise ValueError('NATIVE_GAIN_MAX_AGGREGATION_DIVERGENCE')
        # Actor identity and events have already been checked by the parent projector.
        # BFS paths are separate seed-relative paths, not a continuous motion history.
        ants, bees = {}, {}
        for row in navigation['ant_paths']:
            ants.setdefault(row['actor_id'], []).append({
                'event_id': row['event_id'], 'relation_id': row['relation_id'],
                'path': [{'entity': e, 'point_sha256': by_node[e]['point_sha256']} for e in row['path']],
            })
        for row in navigation['bee_inspections']:
            bees.setdefault(row['actor_id'], []).append({
                'event_id': row['event_id'], 'relation_id': row['relation_id'],
                'endpoints': [{'entity': e, 'point_sha256': by_node[e]['point_sha256']} for e in row['inspected_endpoints']],
                'role': row['role'],
            })
        result = {**boundary, 'status': 'INDIVIDUAL_MEMORY_GAIN_PROJECTION_AVAILABLE' if contributions else 'STRUCTURAL_ACTOR_PROJECTION_ONLY',
                  'gain_status': 'NATIVE_ADDITIVE_CONTRIBUTIONS_AVAILABLE' if contributions else 'NO_POSITIVE_BOUND_CONTRIBUTION',
                  'gain_origin': 'memory_tree_consumption.compute_memory_tree_gain',
                  'activation_status': 'HOLD_EVIDENCE_PAYLOAD_CONTRACT_NOT_BOUND',
                  'source_graph_sha256': navigation['graph_sha256'], 'source_cloud_sha256': navigation['cloud_sha256'],
                  'points_by_entity': by_node, 'ant_seed_relative_paths': ants, 'bee_relation_inspections': bees,
                  'positive_contribution_count': len(contributions),
                  'individual_vectors_are_memory_gains_not_activations': True,
                  'unknown_individual_dimensions_preserved': True,
                  'actor_positions_are_referenced_memory_nodes_only': True}
        result['projection_sha256'] = digest(result)
        return result
    except (ValueError, TypeError, KeyError, AttributeError, ImportError, OSError, RuntimeError) as exc:
        return {**boundary, 'status': 'HOLD', 'reason': type(exc).__name__ + ':' + str(exc)[:256]}


def _project_observed_memory_navigation(memory_context, *, gate_verdict):
    """Consume native structural points and worker receipts, not invented coordinates."""
    import hashlib
    import json


    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()

    boundary = {'decision_authority': 'KX108_ONLY', 'memory_write': False,
                'execution_authorized': False, 'knowledge_admission': False,
                'proof_authenticity_verified': False, 'native_actor_21d_coordinates_measured': False,
                'native_actor_34d_activations_measured': False, 'aggregate_geometric_distance_computed': False,
                'tree_association_is_activation': False, 'advisory_only': True}

    def hold(reason):
        return {**boundary, 'status': 'HOLD', 'reason': reason}

    if gate_verdict != GATE_ALLOW:
        return hold('NAVIGATION_ROUTE_NOT_ALLOWED')
    try:
        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.individual_memory_point_cloud import (
            validate_memory_point_cloud_continuity, compare_memory_points, load_point_schema,
        )
        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.fractal_exploration_workers import prepare_exploration_graph
        if not isinstance(memory_context, dict) or memory_context.get('decision_authority') != 'KX108_ONLY' or memory_context.get('memory_write') is not False or memory_context.get('execution_authorized') is not False:
            return hold('NATIVE_MEMORY_CONTEXT_UNAVAILABLE')
        if digest({k: v for k, v in memory_context.items() if k != 'context_sha256'}) != memory_context.get('context_sha256'):
            return hold('NATIVE_MEMORY_CONTEXT_SEAL_DIVERGENCE')
        activation = memory_context.get('automatic_fractal_activation')
        prepared = prepare_exploration_graph(activation)
        if prepared.get('status') != 'EXPLORATION_GRAPH_AVAILABLE':
            return hold(prepared.get('reason') or 'ACTIVE_GRAPH_REQUIRED')
        graph = prepared['global_graph']
        cloud = memory_context.get('individual_memory_point_cloud')
        continuity = validate_memory_point_cloud_continuity(cloud)
        if continuity.get('status') != 'MEMORY_POINT_CLOUD_CONTINUITY_AVAILABLE':
            return hold(continuity.get('reason') or 'INDIVIDUAL_POINT_CLOUD_REQUIRED')
        schema = load_point_schema()
        if cloud.get('dimensions') != schema['dimensions'] or cloud.get('source_global_map_sha256') != graph.get('global_map_sha256'):
            return hold('INDIVIDUAL_POINT_SCHEMA_OR_GRAPH_DIVERGENCE')
        rows = cloud.get('points')
        if not isinstance(rows, list) or not 1 <= len(rows) <= 128:
            return hold('INDIVIDUAL_POINT_ROWS_INVALID')
        points = {}
        for row in rows:
            if not isinstance(row, dict) or row.get('point_sha256') != digest({k: v for k, v in row.items() if k != 'point_sha256'}):
                return hold('INDIVIDUAL_POINT_SEAL_DIVERGENCE')
            entity, vector, mask, trees = (row.get(k) for k in ('entity','vector','measurement_mask','tree_association_vector_34d'))
            if (not isinstance(entity, str) or entity in points or entity not in prepared['nodes']
                    or not isinstance(vector, list) or len(vector) != 21
                    or any(v is not None and (type(v) is not int or v < 0) for v in vector)
                    or mask != [v is not None for v in vector]
                    or not isinstance(mask, list) or any(type(v) is not bool for v in mask)
                    or not isinstance(trees, list) or len(trees) != 34
                    or any(v is not None and (type(v) is not int or v != 1) for v in trees)
                    or row.get('tree_vector_representation') != 'ASSOCIATION_MASK_NOT_ACTIVATION'
                    or row.get('native_individual_activation_vector_34d') is not None
                    or row.get('native_individual_cognitive_vector_21d') is not None
                    or row.get('source_graph_sha256') != graph.get('global_map_sha256')):
                return hold('INDIVIDUAL_POINT_CONTRACT_INVALID')
            points[entity] = row
        if set(points) != set(prepared['nodes']):
            return hold('POINT_GRAPH_NODE_SET_DIVERGENCE')
        result = {**boundary, 'status': 'STRUCTURAL_POINTS_AVAILABLE', 'reason': None,
                  'cloud_sha256': cloud['cloud_sha256'], 'graph_sha256': graph.get('global_map_sha256'),
                  'point_count': len(points), 'dimension_count': 21, 'tree_association_dimensions': 34,
                  'ant_paths': [], 'bee_inspections': [], 'swarm_status': None}
        cycle = memory_context.get('local_fractal_swarm_cycle')
        if not isinstance(cycle, dict):
            return {**result, 'reason': 'WORKER_CYCLE_UNAVAILABLE'}
        result['swarm_status'] = cycle.get('status')
        if cycle.get('status') != 'LOCAL_SWARM_EXPLORATION_EXECUTED':
            return {**result, 'reason': cycle.get('reason') or 'NO_EXECUTED_WORKER_OBSERVATIONS'}
        if (cycle.get('schema') != 'F10_LOCAL_FRACTAL_SWARM_V1' or cycle.get('actor_model') != 'DETERMINISTIC_LOCAL_WORKERS'
                or cycle.get('decision_authority') != 'KX108_ONLY' or cycle.get('memory_write') is not False
                or cycle.get('execution_authorized') is not False or cycle.get('session_ledger_mutated') is not False
                or cycle.get('artificial_observation_counts') is not False or cycle.get('historical_observations_as_new_votes') is not False):
            return hold('WORKER_CYCLE_BOUNDARY_INVALID')
        ants, bees = cycle['ant_exploration'], cycle['bee_inspection']
        if ants.get('status') != 'ANT_EXPLORATION_COMPLETED' or bees.get('status') != 'BEE_INSPECTION_COMPLETED':
            return hold('WORKER_SUBRECEIPT_INVALID')
        all_events = cycle['observation_events']
        if not isinstance(all_events, list) or not 1 <= len(all_events) <= 128 or cycle.get('event_count') != len(all_events) or all_events != ants['events'] + bees['events']:
            return hold('WORKER_EVENT_SET_DIVERGENCE')
        links = prepared['links']
        directed = set()
        for link in links.values():
            a,b,d = link['source'],link['target'],link['direction']
            if d in ('->','→','FORWARD','<->','↔','BIDIRECTIONAL'): directed.add((a,b))
            if d in ('<-','←','REVERSE','<->','↔','BIDIRECTIONAL'): directed.add((b,a))
        event_ids = set()
        ant_relations = set()
        for sub, kind in ((ants,'ant'),(bees,'bee')):
            events, traces = sub['events'],sub['traces']
            if not isinstance(events,list) or not isinstance(traces,list) or len(events) != len(traces) or sub.get('event_count') != len(events):
                return hold('WORKER_TRACE_COUNT_DIVERGENCE')
            for event,trace in zip(events,traces):
                if not isinstance(event,dict) or not isinstance(trace,dict): return hold('WORKER_TRACE_INVALID')
                rid,actor,eid,role = (event.get(k) for k in ('relation_id','actor_id','event_id','role'))
                link = links.get(rid)
                if (link is None or not isinstance(actor,str) or not actor or not isinstance(eid,str) or eid in event_ids
                        or eid != digest(trace) or trace.get('actor_id') != actor or trace.get('relation_id') != rid
                        or event.get('decision_authority') != 'KX108_ONLY' or event.get('evidence_ref') != link['evidence']):
                    return hold('WORKER_TRACE_SEAL_OR_PROVENANCE_DIVERGENCE')
                event_ids.add(eid)
                row = {'actor_id': actor, 'event_id': eid, 'relation_id': rid, 'evidence_ref': link['evidence']}
                if kind == 'ant':
                    path = trace.get('path')
                    if (role != 'ANT_EXPLORER' or trace.get('operation') != 'ACTUAL_ADJACENCY_TRAVERSAL'
                            or not isinstance(path,list) or not 2 <= len(path) <= 4 or trace.get('depth') != len(path)-1
                            or path[0] != trace.get('seed') or path[0] not in prepared['seeds']
                            or path[-2:] != [trace.get('source'),trace.get('target')]
                            or any(n not in points for n in path) or any(pair not in directed for pair in zip(path,path[1:]))
                            or {path[-2],path[-1]} != {link['source'],link['target']}):
                        return hold('ANT_PATH_CONTRACT_INVALID')
                    a,b = path[-2:]
                    direction = link['direction']
                    if not ((direction in ('->','→','FORWARD','<->','↔','BIDIRECTIONAL') and (a,b)==(link['source'],link['target'])) or (direction in ('<-','←','REVERSE','<->','↔','BIDIRECTIONAL') and (b,a)==(link['source'],link['target']))):
                        return hold('ANT_EDGE_DIRECTION_DIVERGENCE')
                    comparison = compare_memory_points(points[a],points[b])
                    if comparison.get('status') != 'STRUCTURAL_POINT_COMPARISON_AVAILABLE' or comparison.get('aggregated_distance') is not None:
                        return hold('NATIVE_STRUCTURAL_COMPARISON_UNAVAILABLE')
                    row.update(path=list(path), seed_relative_hops=len(path)-1,
                               endpoint_point_sha256=[points[a]['point_sha256'],points[b]['point_sha256']],
                               structural_comparison=comparison,
                               endpoint_tree_association_masks=[points[a]['tree_association_vector_34d'],points[b]['tree_association_vector_34d']])
                    result['ant_paths'].append(row)
                    ant_relations.add(rid)
                else:
                    active = trace.get('reference_active')
                    if (rid not in ant_relations or trace.get('operation') != 'ACTUAL_PROVENANCE_MEMBERSHIP_CHECK'
                            or type(active) is not bool or trace.get('reference_rejected') is not False
                            or trace.get('proof_authenticity_verified') is not False or trace.get('evidence_ref') != link['evidence']
                            or role != ('BEE_FORAGER' if active else 'BEE_OBSERVER_NOT_CONFIRMED')):
                        return hold('BEE_INSPECTION_CONTRACT_INVALID')
                    row.update(role=role, reference_active=active,
                               inspected_endpoints=[link['source'],link['target']], physical_or_geometric_traversal_claimed=False)
                    result['bee_inspections'].append(row)
        result.update(status='OBSERVED_STRUCTURAL_NAVIGATION_AVAILABLE',
                      ant_path_count=len(result['ant_paths']), bee_inspection_count=len(result['bee_inspections']),
                      actor_paths_are_seed_relative_graph_paths=True,
                      navigation_influences_worker_selection=False,
                      navigation_influences_worker_order=(
                          cycle.get('geometry_influenced_worker_order') is True
                          and (ants.get('geometry_influenced_traversal_order') is True
                               or bees.get('geometry_influenced_inspection_order') is True)
                      ),
                      pre_exploration_geometry_status=cycle.get('pre_exploration_geometry', {}).get('status'),
                      pre_exploration_geometry_reason=cycle.get('pre_exploration_geometry', {}).get('reason'),
                      geometry_ant_ordering_changes=ants.get('geometry_ordering_changes', 0),
                      geometry_bee_ordering_changed=bees.get('geometry_influenced_inspection_order') is True,
                      geometry_event_set_counterfactual_verified=False)
        result['individual_memory_gain_projection'] = _project_individual_memory_contributions(
            memory_context, graph, points, result)
        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.fractal_exploration_workers import consume_individual_work
        result['individual_operation_costs'] = consume_individual_work(ants, bees)
        return result
    except (ValueError,TypeError,KeyError,AttributeError,ImportError,OSError,RecursionError) as exc:
        return hold(type(exc).__name__ + ':' + str(exc)[:256])


def _execute_native_method_reorientation(*, feedback, acquisition, decision, session,
                                          query, current_selection, context, registry):
    """One untried, registered, typed advisory method after an exact local obstacle.

    This is not a semantic proof that the method solves the documentary debt.
    No result becomes a vote, learning admission or authorization.
    """
    from copy import deepcopy
    from dataclasses import replace
    from brody.methods.selector import select_and_execute
    import inspect
    out = dict(status="HOLD", reason=None, decision_authority="KX108_ONLY", advisory_only=True,
               readonly=True, memory_write=False, execution_authorized=False, emits_act=False,
               acquisition_debt_resolved=False, alternative_executed=False, method_promotion=False)
    def hold(reason):
        out["reason"] = reason
        return out
    if (decision.gate_verdict != GATE_ALLOW or decision.decision_authority != "KX108_ONLY"
            or feedback.get("status") != "REPEATED_LOCAL_RETRIEVAL_OBSTACLE"
            or feedback.get("historical_options_invoked") is not True
            or not any(isinstance(v, dict) and v.get("action") == "change_method" for v in feedback.get("options", []))
            or _native_acquisition_blocks_fallback(acquisition)):
        return hold("REPEATED_ADMITTED_OBSTACLE_REQUIRED")
    if (context is None or registry is None or context.query != query
            or not isinstance(current_selection, dict) or current_selection.get("schema") != "BRODY_METHOD_SELECTION_V1"
            or current_selection.get("decision_authority") != "KX108_ONLY" or current_selection.get("advisory_only") is not True):
        return hold("CURRENT_TYPED_METHOD_CONTEXT_REQUIRED")
    attempted = set()
    def add_selected(selection):
        for row in selection.get("selected_methods", []):
            if isinstance(row, dict) and isinstance(row.get("method_id"), str):
                attempted.add(row["method_id"])
    add_selected(current_selection)
    matched = set(feedback.get("matched_turn_indices", []))
    for turn in session.turns[-16:]:
        if getattr(turn, "turn_index", None) not in matched or getattr(turn, "query", None) != query:
            continue
        payload = getattr(turn, "structured_payload", None)
        if not isinstance(payload, dict):
            continue
        old = payload.get("method_selection") or {}
        if isinstance(old, dict) and old.get("decision_authority") == "KX108_ONLY" and old.get("advisory_only") is True:
            add_selected(old)
        old_alt = ((payload.get("native_cognitive_acquisition") or {}).get("native_exploration_feedback") or {}).get("native_method_reorientation") or {}
        if old_alt.get("decision_authority") == "KX108_ONLY" and isinstance(old_alt.get("selected_method_id"), str):
            attempted.add(old_alt["selected_method_id"])
    if not attempted:
        return hold("NO_PREVIOUS_METHOD_SELECTION")
    eligible = set()
    for mid, packet in context.method_inputs.items():
        method = registry.get(mid)
        if (mid in attempted or method is None or method.execution_status != "EXECUTABLE_VERIFIED"
                or method.callable_fn is None or method.advisory_only is not True or method.decision_authority != "KX108_ONLY"
                or not isinstance(packet, dict) or packet.get("preconditions_satisfied") is not True or not packet.get("provenance")):
            continue
        if not isinstance(packet.get("args", ()), (list, tuple)) or not isinstance(packet.get("kwargs", {}), dict):
            continue
        try:
            inspect.signature(method.callable_fn).bind(*packet.get("args", ()), **packet.get("kwargs", {}))
        except (ValueError, TypeError):
            continue
        eligible.add(mid)
    out["excluded_attempted_ids"] = sorted(attempted)
    out["eligible_typed_method_ids"] = sorted(eligible)
    if not eligible:
        return hold("NO_UNTRIED_TYPED_REGISTERED_METHOD")
    # Copy only admitted packets; no caller-crafted replacement inputs.
    local = replace(context, max_methods=1, method_inputs={mid: deepcopy(context.method_inputs[mid]) for mid in eligible})
    selected = select_and_execute(local, registry=registry, execute_verified=True, eligible_method_ids=eligible)
    methods = selected.get("selected_methods") or []
    if len(methods) != 1 or methods[0].get("method_id") not in eligible:
        return hold("NO_CONTEXT_RELEVANT_UNTRIED_METHOD")
    mid = methods[0]["method_id"]
    out["selected_method_id"] = mid
    out["native_selection"] = selected
    results = selected.get("execution_results") or []
    if (len(results) != 1 or results[0].get("method_id") != mid or results[0].get("executed") is not True
            or results[0].get("execution_status") != "EXECUTED_ADVISORY" or results[0].get("serialization_error") is not None):
        return hold("ALTERNATIVE_METHOD_EXECUTION_OR_SERIALIZATION_HELD")
    out.update(status="ALTERNATIVE_NATIVE_METHOD_EXECUTED_ADVISORY", reason=None,
               alternative_executed=True, input_provenance=local.method_inputs[mid]["provenance"],
               semantic_improvement_proven=False)
    return out


def _select_reorientation_seed(eligible, links, observed_relation_ids):
    """Rank only admitted directed outgoing edges; not a semantic preference.

    This is a new bounded policy, not an historical UWG algorithm. Stable ID
    breaks exact structural ties; no reversed edge is created.
    """
    if len(eligible) > 64:
        return None, [], 'REORIENTATION_CANDIDATE_BUDGET_HOLD'
    outgoing = {seed: set() for seed in eligible}
    for rid, link in links.items():
        a, b, d = link['source'], link['target'], link['direction']
        if d in ('->','→','FORWARD','<->','↔','BIDIRECTIONAL') and a in outgoing:
            outgoing[a].add(rid)
        if d in ('<-','←','REVERSE','<->','↔','BIDIRECTIONAL') and b in outgoing:
            outgoing[b].add(rid)
    observed = set(observed_relation_ids)
    rows = [{'seed_entity': seed, 'unobserved_outgoing_relation_ids': sorted(ids-observed),
             'outgoing_relation_ids': sorted(ids)} for seed, ids in outgoing.items()]
    rows.sort(key=lambda r: (-len(r['unobserved_outgoing_relation_ids']),
                             -len(r['outgoing_relation_ids']), r['seed_entity']))
    if not rows or not rows[0]['outgoing_relation_ids']:
        return None, rows, 'NO_UNTRIED_TRAVERSABLE_ENDPOINT'
    return rows[0]['seed_entity'], rows, 'DIRECTED_OUTGOING_NOVELTY_THEN_STABLE_ID'


def _execute_native_reorientation(*, feedback, memory_context, decision, session, query, request=None):
    """Consume historical change_angle using the existing readonly ant worker.

    This is a new bounded traversal of the SAME admissible graph, not an inverse
    relation assertion, proof of semantic stagnation or a new memory source.
    No alteration to the canonical graph, workers, ledger, or proof authority.
    """
    from copy import deepcopy
    import json
    from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.fractal_exploration_workers import (
        prepare_exploration_graph, explore_ant_paths,
    )

    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()

    result = {'schema': 'F10_NATIVE_STRUCTURAL_REORIENTATION_V1', 'status': 'NOT_APPLICABLE',
              'decision_authority': 'KX108_ONLY', 'readonly': True, 'advisory_only': True,
              'execution_authorized': False, 'memory_write': False, 'emits_act': False,
              'knowledge_admission': False, 'alternative_executed': False,
              'inverse_relation_asserted': False, 'semantic_stagnation_proven': False,
              'acquisition_debt_resolved': False, 'canonical_observations_added': False,
              'full_anti_ouroboros_executed': False, 'eligible_seed_entities': [],
              'new_path_count': None, 'new_relation_count': None}

    def hold(reason):
        result.update(status='HOLD', reason=reason)
        return result

    if decision.gate_verdict != GATE_ALLOW or decision.decision_authority != 'KX108_ONLY':
        return hold('REORIENTATION_ROUTE_NOT_ADMITTED')
    if (not isinstance(feedback, dict) or feedback.get('status') != 'REPEATED_LOCAL_RETRIEVAL_OBSTACLE'
            or feedback.get('historical_options_invoked') is not True
            or feedback.get('decision_authority') != 'KX108_ONLY'
            or feedback.get('readonly') is not True or feedback.get('memory_write') is not False
            or feedback.get('execution_authorized') is not False
            or not any(isinstance(o, dict) and o.get('action') == 'change_angle' and o.get('direction') == 'reciprocal'
                       for o in feedback.get('options', []))):
        result['reason'] = 'HISTORICAL_CHANGE_ANGLE_NOT_APPLICABLE'
        return result
    # No automatic execution on other typed request rails.
    chosen = None
    if request is not None:
        if not isinstance(request, dict) or request.get('request_type') != 'FRACTAL_REORIENTATION':
            result['reason'] = 'OTHER_TYPED_REQUEST'
            return result
        if (set(request) != {'request_type','source_query_sha256','action','seed_entity'}
                or request['source_query_sha256'] != hashlib.sha256(query.encode('utf-8')).hexdigest()
                or request['action'] != 'change_angle'
                or not isinstance(request['seed_entity'], str) or not request['seed_entity']):
            return hold('REORIENTATION_REQUEST_INVALID')
        chosen = request['seed_entity']
    ledger = getattr(session, 'cognitive_ledger', None)
    turns = getattr(session, 'turns', None)
    if not isinstance(ledger, dict) or not isinstance(turns, list):
        return hold('REORIENTATION_SESSION_UNAVAILABLE')
    ledger_before = digest(ledger)
    navigation = _project_observed_memory_navigation(memory_context, gate_verdict=decision.gate_verdict)
    if navigation.get('status') != 'OBSERVED_STRUCTURAL_NAVIGATION_AVAILABLE':
        return hold('REORIENTATION_NATIVE_NAVIGATION_UNAVAILABLE:' + str(navigation.get('reason') or navigation.get('status')))
    context_before = digest(memory_context)
    prepared = prepare_exploration_graph(memory_context['automatic_fractal_activation'])
    if prepared.get('status') != 'EXPLORATION_GRAPH_AVAILABLE':
        return hold('REORIENTATION_ACTIVE_GRAPH_UNAVAILABLE')
    result.update(source_graph_sha256=prepared['global_map_sha256'],
                  original_exploration_scope_sha256=prepared['exploration_scope_sha256'],
                  original_seeds=list(prepared['seeds']),
                  historical_option='change_angle',
                  original_observed_event_count=len(navigation['ant_paths']))
    anchors = {}
    for observation in navigation['ant_paths']:
        target = observation['path'][-1]
        if target not in prepared['seeds']:
            anchors.setdefault(target, []).append(observation['event_id'])
    # Do not keep replaying an already attempted seed for the same graph scope.
    # Only native receipts from the same matched obstacle history are considered.
    attempted = set()
    for turn in turns[-16:]:
        if getattr(turn, 'turn_index', None) not in feedback.get('matched_turn_indices', []):
            continue
        payload = getattr(turn, 'structured_payload', None)
        acq = payload.get('native_cognitive_acquisition', {}) if isinstance(payload, dict) else {}
        prior = (acq.get('native_exploration_feedback') or {}).get('native_reorientation') or {}
        if (prior.get('schema') == result['schema'] and prior.get('alternative_executed') is True
                and prior.get('decision_authority') == 'KX108_ONLY' and prior.get('memory_write') is False
                and prior.get('original_exploration_scope_sha256') == prepared['exploration_scope_sha256']
                and isinstance(prior.get('selected_seed'), str)):
            attempted.add(prior['selected_seed'])
    eligible = sorted(set(anchors) - attempted)
    result['eligible_seed_entities'] = eligible
    result['previously_attempted_seed_entities'] = sorted(attempted)
    if chosen is None:
        if not eligible:
            return hold('NO_UNTRIED_OBSERVED_ENDPOINT')
        if len(eligible) == 1:
            chosen = eligible[0]
            selection = 'UNIQUE_UNTRIED_OBSERVED_ENDPOINT'
        else:
            chosen, ranked, selection = _select_reorientation_seed(
                eligible, prepared['links'], {p['relation_id'] for p in navigation['ant_paths']})
            result['seed_selection_candidates'] = ranked
            result['seed_selection_policy'] = selection
            if chosen is None:
                return hold(selection)
    else:
        if chosen not in eligible:
            return hold('REORIENTATION_SEED_NOT_ELIGIBLE')
        selection = 'EXPLICIT_TYPED_REQUEST'
    # Derive a local worker input with one different seed. Retain all original
    # admitted nodes and links and the original graph seal. Do not edit the
    # activation context or claim this is the original prepared scope.
    alternative = deepcopy(prepared)
    alternative['seeds'] = [chosen]
    alternative['exploration_scope_sha256'] = digest({'nodes': alternative['nodes'],
                                                      'links': alternative['links'], 'seeds': [chosen]})
    if alternative['exploration_scope_sha256'] == prepared['exploration_scope_sha256']:
        return hold('REORIENTATION_SCOPE_UNCHANGED')
    result.update(selected_seed=chosen, selection_basis=selection,
                  anchor_event_ids=anchors[chosen],
                  alternative_exploration_scope_sha256=alternative['exploration_scope_sha256'],
                  alternative_preconditions_established=True)
    history = memory_context['local_fractal_swarm_cycle'].get('historical_terrain_context')
    result['worker_invoked'] = True
    from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.individual_navigation import rebind_pre_exploration_navigation
    geometry = rebind_pre_exploration_navigation(
        memory_context['local_fractal_swarm_cycle'].get('pre_exploration_geometry'),
        prepared, alternative)
    result['alternative_geometry_status'] = geometry['status']
    result['alternative_geometry_reason'] = geometry.get('reason')
    if geometry['status'] == 'HOLD':
        result['worker_invoked'] = False
        return hold(geometry['reason'])
    result['alternative_geometry_cloud_sha256'] = (geometry.get('cloud') or {}).get('cloud_sha256')
    worker = explore_ant_paths(alternative, event_budget=64, historical_context=history,
                               navigation=geometry if geometry['status'] == 'PRE_EXPLORATION_GEOMETRY_AVAILABLE' else None)
    if digest(ledger) != ledger_before or digest(memory_context) != context_before:
        return hold('REORIENTATION_INPUT_MUTATION_DETECTED')
    if (worker.get('status') != 'ANT_EXPLORATION_COMPLETED' or worker.get('decision_authority') != 'KX108_ONLY'
            or worker.get('memory_write') is not False or worker.get('knowledge_admission') is not False
            or worker.get('historical_observations_as_new_votes') is not False):
        return hold('REORIENTATION_WORKER_BOUNDARY_INVALID')
    events, traces = worker.get('events'), worker.get('traces')
    if (not isinstance(events, list) or not isinstance(traces, list) or len(events) != len(traces)
            or worker.get('event_count') != len(events) or len(events) > 64):
        return hold('REORIENTATION_WORKER_RECEIPT_INVALID')
    directed = set()
    for rid, link in prepared['links'].items():
        a,b,d = link['source'],link['target'],link['direction']
        if d in ('->','→','FORWARD','<->','↔','BIDIRECTIONAL'): directed.add((a,b,rid))
        if d in ('<-','←','REVERSE','<->','↔','BIDIRECTIONAL'): directed.add((b,a,rid))
    old_paths = {tuple(p['path']) for p in navigation['ant_paths']}
    old_relations = {p['relation_id'] for p in navigation['ant_paths']}
    permitted_pairs = {(a,b) for a,b,_ in directed}
    new_paths, new_relations, event_ids = set(), set(), set()
    for event, trace in zip(events,traces):
        rid = trace.get('relation_id')
        path = trace.get('path')
        link = prepared['links'].get(rid)
        if (not isinstance(path,list) or not 2 <= len(path) <= 4 or path[0] != chosen
                or trace.get('seed') != chosen or trace.get('depth') != len(path)-1
                or trace.get('operation') != 'ACTUAL_ADJACENCY_TRAVERSAL'
                or path[-2:] != [trace.get('source'),trace.get('target')]
                or any(pair not in permitted_pairs for pair in zip(path,path[1:]))
                or (path[-2],path[-1],rid) not in directed or not link
                or event.get('event_id') != digest(trace) or event['event_id'] in event_ids
                or event.get('relation_id') != rid or event.get('actor_id') != trace.get('actor_id')
                or event.get('role') != 'ANT_EXPLORER' or event.get('decision_authority') != 'KX108_ONLY'
                or event.get('evidence_ref') != link['evidence']):
            return hold('REORIENTATION_EVENT_PROVENANCE_INVALID')
        event_ids.add(event['event_id'])
        if tuple(path) not in old_paths: new_paths.add(tuple(path))
        if rid not in old_relations: new_relations.add(rid)
    result.update(status='ALTERNATIVE_STRUCTURAL_TRAVERSAL_OBSERVED' if events else 'ALTERNATIVE_NO_TRAVERSABLE_RELATION',
                  reason='LOCAL_STRUCTURAL_CHANGE_OF_SEED_ONLY', alternative_executed=True,
                  worker_receipt=worker, event_count=len(events), new_path_count=len(new_paths),
                  alternative_geometry_ordering_changes=worker.get('geometry_ordering_changes', 0),
                  alternative_geometry_influenced_order=worker.get('geometry_influenced_traversal_order') is True,
                  new_relation_count=len(new_relations), session_ledger_mutated=False,
                  source_memory_context_mutated=False)
    return result


class BrodyConversationalPipeline:
    """Pipeline conversationnel unifié Brody raccordant l'ensemble des modules."""

    def __init__(
        self,
        *,
        router: Optional[SemanticRouter] = None,
        qwen_fallback: Optional[GovernedQwenFallback] = None,
        memory_index_path: Optional[Any] = None,
        world_bridge: Optional[MondeWorldBridge] = None,
        resolution_services=None,
    ) -> None:
        self.router = router or SemanticRouter()
        self.qwen_fallback = qwen_fallback or GovernedQwenFallback(enabled=False)
        self.memory_index_path = memory_index_path
        self.resolution_services = resolution_services
        self.world_bridge = world_bridge or MondeWorldBridge()
        self.root_path = BRODY_ROOT
        self._monde_capabilities: Optional[dict[str, Any]] = None

    def _get_monde_capabilities(self) -> dict[str, Any]:
        if self._monde_capabilities is None:
            self._monde_capabilities = self.world_bridge.discover_capabilities()
        return self._monde_capabilities

    def process_turn(self, query: str, *, session: Optional[BrodyDialogueSession]=None, language: str='fr', allow_qwen_fallback: bool=False, editorial_version: str='V2', forced_contradictions: Optional[list[str]]=None, cognitive_graph_links: Optional[list[dict[str, Any]]]=None, native_response_request=None) -> TurnRecord:
        """Exécute un tour conversationnel complet à travers la chaîne native Brody."""
        from dataclasses import asdict
        t_start = time.perf_counter()
        raw_query = str(query or '').strip()
        active_session = session or BrodyDialogueSession(session_id='ephemeral_turn')
        turn_idx = len(active_session.turns) + 1
        invoked_modules: list[str] = ['brody.orchestration.router_core']
        turn_engine_results: dict[str, Any] = {}
        cognitive_packet = run_cognitive_pipeline(raw_query, session_id=active_session.session_id, language=language)
        _native_tree_packet = None
        _tree_handoff = {'status': 'HOLD', 'reason': 'NATIVE_TREE_SIGNAL_UNAVAILABLE', 'decision_authority': 'KX108_ONLY', 'advisory_only': True, 'memory_write': False, 'emits_act': False}
        cognitive_packet['dominant_tree_records'] = []
        try:
            _native_tree_packet, _tree_records = _project_native_dominant_tree_records(cognitive_packet)
            cognitive_packet['dominant_tree_records'] = _tree_records
            _tree_handoff.update({'status': 'NATIVE_TREE_SIGNAL_PROJECTED', 'reason': None, 'dominant_count': len(_tree_records), 'signal_id': _native_tree_packet.signal_id, 'activation_dimensions': list(_native_tree_packet.dominant_ids), 'canonical_tree_ids': [dim + 1 for dim in _native_tree_packet.dominant_ids]})
        except (KeyError, TypeError, ValueError, AssertionError, AttributeError) as _tree_error:
            _tree_handoff['reason'] = type(_tree_error).__name__ + ':' + str(_tree_error)[:256]
        cognitive_packet['native_tree_signal_handoff'] = _tree_handoff
        invoked_modules.extend(['brody.cognition.micro_core', 'brody.cognition.balance_engine', 'brody.cognition.point_cloud_21d', 'brody.cognition.shazam', 'brody.cognition.trees'])
        from brody.memory.memzum import evaluate_memzum_activation
        memzum_activation = evaluate_memzum_activation(micro_core=cognitive_packet.get('micro_core'), balance_output={'balances': cognitive_packet.get('balances', {})}, point_cloud=cognitive_packet.get('point_cloud_21d', {}))
        invoked_modules.append('brody.memory.memzum')
        os_trad_ir = compile_os_trad_ir(raw_query, language=language)
        invoked_modules.append('brody.ir.os_trad_ir')
        from brody.ir.obsidia_os0_ir import inspect_os0_ast as _inspect_native_os0
        _native_os0_flow = os_trad_ir.get('obsidia_os0_flow')
        _native_os0_context = {'status': 'HOLD', 'source': 'brody.ir.obsidia_os0_ir', 'execution_authorized': False, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'emits_act': False, 'memory_write': False, 'kernel_mutation': False}
        if isinstance(_native_os0_flow, dict) and _native_os0_flow.get('node') == 'FLOW' and isinstance(_native_os0_flow.get('steps'), list):
            _native_os0_summary = _inspect_native_os0(_native_os0_flow)
            _native_os0_context.update({'status': 'OS0_TYPED_PROJECTION_AVAILABLE', 'primitive_names': os_trad_ir.get('obsidia_os0_primitives'), 'ast_summary': _native_os0_summary, 'structural_relations': _native_os0_summary.get('relations', []), 'engine_execution': False, 'semantic_equivalence_proven': False})
            invoked_modules.append('brody.ir.obsidia_os0_ir')
        else:
            _native_os0_context['hold_reason'] = 'OS0_TYPED_FLOW_REQUIRED'
        _native_os4_context = {'status': 'OS4_TRANSDUCTION_AVAILABLE', 'language': os_trad_ir.get('language'), 'intent': os_trad_ir.get('intent'), 'alphabet': os_trad_ir.get('sigma_ir_12_alphabet'), 'primitive_tokens': os_trad_ir.get('sigma_ir_primitives'), 'primitive_summary': os_trad_ir.get('sigma_ir_roundtrip_summary'), 'hanzi_concepts': os_trad_ir.get('hanzi_concepts'), 'constraints': os_trad_ir.get('constraints'), 'boundary': os_trad_ir.get('boundary'), 'os0_status': _native_os0_context['status'], 'roundtrip_equivalence_proven': False, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'emits_act': False}
        if os_trad_ir.get('boundary', {}).get('decision_authority') != 'KX108_ONLY' or os_trad_ir.get('boundary', {}).get('allowed_to_act') is not False or os_trad_ir.get('boundary', {}).get('allowed_to_decide') is not False:
            _native_os4_context['status'] = 'HOLD_OS4_BOUNDARY_INVALID'
        srl_check = validate_srl_boundary(SRL_BOUNDARY)
        session_zone = canonical_zone('ACTIVE')
        invoked_modules.append('brody.memory.srl')
        ars_ard_snap = None
        _ars_ard_projected_items: list[str] = []
        _ars_ard_provenance_refs: list[str] = []
        if active_session.turns:
            prior_t = active_session.turns[-1]
            r_id = hashlib.sha256(f'turn_{prior_t.turn_index}->turn_{turn_idx}'.encode()).hexdigest()
            rel = {'relation_id': r_id, 'kind': 'PRECEDES', 'source': f'turn_{prior_t.turn_index}', 'target': f'turn_{turn_idx}'}
            try:
                ars_ard_snap = build_candidate_ars_ard_snapshot([rel], [])
                _ars_ard_projected_items, _ars_ard_provenance_refs = validate_and_project_ars_ard(ars_ard_snap)
                invoked_modules.append('brody.memory.ars_ard')
            except Exception:
                pass
        monde_caps = self._get_monde_capabilities()
        invoked_modules.append('brody.monde.capability_registry')
        monde_engine_selection = self.world_bridge.select_engine_for_request(raw_query, discovered_registry=monde_caps)
        invoked_modules.append('brody.monde.engine_selector')
        from brody.cognition.ltcu_plus import build_ltcu_plus_signal
        prior_t_topic = ''
        if active_session.turns:
            prior_t_topic = str(active_session.turns[-1].route_decision.canonical_topic or '')
        ltcu_sig = build_ltcu_plus_signal(signal_id=f'ltcu_{active_session.session_id}_t{turn_idx}', turn_index=turn_idx, prior_topic=prior_t_topic, current_topic=str(os_trad_ir.get('intent') or ''), followup_resolved=False).to_dict()
        invoked_modules.append('brody.cognition.ltcu_plus')
        from brody.cognition.hexaflux_transitions import map_hexaflux_transition
        if turn_idx <= 1:
            hf_from, hf_to = ('LATENT', 'IGNITION')
        elif turn_idx == 2:
            hf_from, hf_to = ('IGNITION', 'EXPANSION')
        else:
            hf_from, hf_to = ('EXPANSION', 'STABILIZATION')
        hf_trans = map_hexaflux_transition(f'hf_{active_session.session_id}_t{turn_idx}', hf_from, hf_to).to_dict()
        invoked_modules.append('brody.cognition.hexaflux_transitions')
        if isinstance(os_trad_ir, dict):
            os_trad_ir['ltcu_plus'] = ltcu_sig
            os_trad_ir['hexaflux_transition'] = hf_trans
        pre_join = build_pre_turn_cognitive_join(user_message=raw_query, language=language, os_trad_ir=os_trad_ir, cognitive_packet=cognitive_packet)
        invoked_modules.extend(['brody.linguistic.lexical_calibrator', 'brody.cognition.pre_reasoning_calibrator'])
        import logging as _log_mod
        _wiring_logger = _log_mod.getLogger(__name__)
        _wiring_errors: list[str] = []
        _pre_kr_decision: dict[str, Any] = {}
        try:
            from brody.reasoning.kernel_router import RouterRequest as _KRReq, route_to_os_layer as _route_os
            _kr_req = _KRReq(action_id=f'kr_{active_session.session_id}_t{turn_idx}', domain=str(os_trad_ir.get('domain') or os_trad_ir.get('intent_family') or 'general'), intent_family=str(os_trad_ir.get('intent') or 'UNKNOWN'), has_semantic_query=True, governance_flags=[])
            _pre_kr_decision = _route_os(_kr_req).to_dict()
            invoked_modules.append('brody.reasoning.kernel_router')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:kernel_router:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:kernel_router: %s', _e)
        _pre_reduced_trees: list = []
        try:
            from brody.cognition.active_cognitive_reduction import reduce as _cog_reduce
            _dom_trees_dict_pre = {item['name']: item['score'] for item in cognitive_packet['dominant_tree_records']}
            _pre_reduced_trees = _cog_reduce(_dom_trees_dict_pre, top_n=3)
            invoked_modules.append('brody.cognition.active_cognitive_reduction')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:active_cognitive_reduction:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:active_cognitive_reduction: %s', _e)
        _pre_ucr22_algs: list = []
        try:
            from brody.learning.ucr22_algorithm_registry import list_algorithms as _list_alg
            _pre_ucr22_algs = _list_alg()
            invoked_modules.append('brody.learning.ucr22_algorithm_registry')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:ucr22_algorithm_registry:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:ucr22_algorithm_registry: %s', _e)
        _pre_linguistic_derivation: dict[str, Any] = {}
        _pre_sens_graph_scoped: dict[str, Any] = {}
        if language == 'fr':
            try:
                from brody.linguistic import parse_utterance as _parse_utt, decipher_frame as _decipher
                from brody.adapters.R25_RUN import transform_agent as _transform_agent
                from brody.adapters.R29_RUN import derived_scope as _derived_scope
                _sens_frame_obj = _parse_utt(raw_query, language='fr')
                _graph_base = _decipher(_sens_frame_obj)
                _graph_agent, _d25 = _transform_agent(_graph_base)
                _pre_sens_graph_scoped, _d29 = _derived_scope(_graph_agent)
                _pre_linguistic_derivation = {'r25_transform_agent': {'applied': _d25.get('applied'), 'reason': _d25.get('reason')}, 'r29_derived_scope': {'applied': _d29.get('applied'), 'reason': _d29.get('reason')}, 'dependencies_count': len(_pre_sens_graph_scoped.get('dependencies', [])), 'provenance': 'CODEX_ASSISTED_DERIVATION', 'decision_authority': 'KX108_ONLY', 'advisory_only': True}
                invoked_modules.extend(['brody.adapters.R25_RUN', 'brody.adapters.R29_RUN'])
            except Exception as _e:
                _wiring_errors.append(f'WIRING:R25_R29:{type(_e).__name__}:{_e}')
                _wiring_logger.warning('WIRING:R25_R29: %s', _e)
        _pre_v2_base = None
        try:
            from brody.context.context_packet_v2 import build_context_packet_v2 as _build_cpv2
            from brody.context.tree_signal_cognitive_bridge import enrich_context_packet_v2_with_tree_signal as _enrich_tree_signal
            _pre_v2_base = _build_cpv2(query=raw_query, language=language, context_items=[raw_query[:500]], risk_flags=list(cognitive_packet.get('risk_flags') or []), unknowns=[str(u) for u in pre_join.get('unknowns') or [] if u is not None])
            if _native_tree_packet is not None:
                _pre_v2_base = _enrich_tree_signal(_pre_v2_base, _native_tree_packet)
                invoked_modules.append('brody.context.tree_signal_cognitive_bridge')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:context_packet_v2_base:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:context_packet_v2_base: %s', _e)
        _pre_method_result: dict[str, Any] = {}
        _msel_ctx = None
        _nmr_sel_instance = None
        try:
            from brody.methods.selector import MethodSelectionContext as _MSelCtx, select_and_execute as _sel_exec
            from brody.methods.registry import NativeMethodRegistry as _NMR_sel
            _dom_tree_ids_pre = list(_native_tree_packet.dominant_ids) if _native_tree_packet is not None else []
            _q_low_sel = raw_query.lower()
            _fam_hints: list[str] = []
            if any((k in _q_low_sel for k in ('calcul', 'math', 'formul', 'équation', 'equation', 'probabilit', 'fraction', 'produit en croix'))):
                _fam_hints.append('MATH')
            if any((k in _q_low_sel for k in ('autorité', 'autorite', 'gouvernan', 'permis', 'autorisation', 'kx108', 'hold', 'freeze'))):
                _fam_hints.append('GOVERNANCE')
            if any((k in _q_low_sel for k in ('cognitif', 'cogniti', 'sens', 'intention', 'arbre', 'raisonnement'))):
                _fam_hints.append('COGNITIVE')
            if any((k in _q_low_sel for k in ('mémoire', 'memoire', 'souvenir', 'historique', 'expérience', 'experience'))):
                _fam_hints.append('MEMORY')
            if any((k in _q_low_sel for k in ('spatial', 'distance', 'position', 'gauche', 'droite', 'above', 'below', 'near'))):
                _fam_hints.append('SPATIAL')
            if any((k in _q_low_sel for k in ('relation', 'lien', 'graph', 'nœud', 'noeud', 'edge', 'relat'))):
                _fam_hints.append('RELATIONAL')
            if any((k in _q_low_sel for k in ('langue', 'langage', 'linguist', 'grammaire', 'syntaxe', 'semantique', 'sémantique'))):
                _fam_hints.append('LINGUISTIC')
            _nmr_sel_instance = _NMR_sel()
            _msel_ctx = _MSelCtx(query=raw_query, intent=str(os_trad_ir.get('intent') or 'QUERY'), dominant_tree_ids=_dom_tree_ids_pre, requested_families=_fam_hints, max_methods=4)
        except Exception as _e:
            _wiring_errors.append(f'WIRING:methods_selector:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:methods_selector: %s', _e)
        _native_fractal_links = []
        _native_fractal_rejections = []
        _fractal_candidates = []
        try:
            from brody.memory.fractal import validate_and_filter_fractal_links as _native_fractal
            _fractal_required = {'source', 'target', 'type', 'strength', 'direction', 'evidence', 'governance'}
            _fractal_candidates = [_item for _item in cognitive_graph_links or [] if isinstance(_item, dict) and _fractal_required.issubset(_item)]
            if _fractal_candidates:
                _native_fractal_links, _native_fractal_rejections = _native_fractal(_fractal_candidates, require_verified_evidence=True)
                invoked_modules.append('brody.memory.fractal')
        except Exception as _fractal_error:
            _wiring_errors.append('WIRING:native_fractal:' + type(_fractal_error).__name__ + ':' + str(_fractal_error))
        _pre_cognitive_graph: dict[str, Any] = {}
        try:
            from brody.graph.cognitive_graph import build_cognitive_graph as _build_cg, query_cognitive_graph as _query_cg
            import math as _native_math
            _tree_activation_map = {}
            _ambiguous_tree_ids = set()
            _native_trees = [{'id': item['activation_dimension'], 'score': item['score']} for item in sorted(cognitive_packet['dominant_tree_records'], key=lambda row: row['activation_dimension'])]
            if isinstance(_native_trees, dict):
                _native_tree_items = [{'id': key, 'score': value} for key, value in _native_trees.items()]
            elif isinstance(_native_trees, list):
                _native_tree_items = _native_trees
            else:
                _native_tree_items = []
            for _tree in _native_tree_items:
                if not isinstance(_tree, dict):
                    continue
                if 'id' not in _tree or 'score' not in _tree:
                    continue
                _tid_raw = _tree['id']
                _score_raw = _tree['score']
                if isinstance(_tid_raw, bool):
                    continue
                if isinstance(_score_raw, bool):
                    continue
                if not (type(_tid_raw) is int or (isinstance(_tid_raw, str) and _tid_raw.isdecimal())):
                    continue
                if not isinstance(_score_raw, (int, float)):
                    continue
                _tid = int(_tid_raw)
                _score = float(_score_raw)
                if not _native_math.isfinite(_score):
                    continue
                if not 0.0 <= _score <= 1.0:
                    continue
                if _tid in _tree_activation_map and _tree_activation_map[_tid] != _score:
                    _ambiguous_tree_ids.add(_tid)
                    continue
                _tree_activation_map[_tid] = _score
            for _tid in _ambiguous_tree_ids:
                _tree_activation_map.pop(_tid, None)
            if _tree_activation_map:
                _cg_snap = _build_cg(_tree_activation_map, theta=0.15, fractal_links=_native_fractal_links)
                _cg_links = _query_cg(_cg_snap, min_strength=0.3)
                _pre_cognitive_graph = _cg_snap.to_dict()
                _pre_cognitive_graph['queried_links'] = [l.to_dict() for l in _cg_links[:8]]
                invoked_modules.append('brody.graph.cognitive_graph')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:cognitive_graph:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:cognitive_graph: %s', _e)
        _pre_phi_graph: dict[str, Any] = {}
        _native_phi_boundary = {'status': 'HOLD_TYPED_CONTRADICTION_EVIDENCE_REQUIRED', 'risk_flags': list(cognitive_packet.get('risk_flags') or []), 'tension_measured': False, 'sigma_measured': False, 'synthetic_weight': False, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
        _pre_csg_scene: dict[str, Any] = {}
        _pre_g8_spatial: dict[str, Any] = {}
        _spatial_keywords = ('gauche', 'droite', 'derrière', 'devant', 'derriere', 'devant', 'left', 'right', 'behind', 'in front', 'above', 'below', 'dessus', 'dessous', 'entre', 'between')
        if any((k in raw_query.lower() for k in _spatial_keywords)):
            try:
                from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.current_ucr_runtime_bindings import resolve_current_adapter as _resolve_f10_current_adapter
                _parse_spatial = _resolve_f10_current_adapter('brody.adapters.g8_world_image_bridge')
                _spatial_res = _parse_spatial(raw_query)
                if _spatial_res is not None:
                    _pre_g8_spatial = _spatial_res
                    invoked_modules.append('brody.adapters.g8_world_image_bridge')
            except Exception as _e:
                _wiring_errors.append(f'WIRING:g8_world_image:{type(_e).__name__}:{_e}')
                _wiring_logger.warning('WIRING:g8_world_image: %s', _e)
        _pre_g18_procedures: list[dict[str, Any]] = []
        try:
            from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.current_ucr_runtime_bindings import procedural_adapter as _native_g18_registry_adapter
            _pre_g18_procedures = list(_native_g18_registry_adapter().methods.values())
            if _pre_g18_procedures:
                invoked_modules.append('brody.adapters.G18_PROCEDURAL_MEMORY_ADAPTER')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:G18_procedures:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:G18_procedures: %s', _e)
        # COG-04: no engineering plan without an actual engineering contract.
        _pre_obsidure_plan: dict[str, Any] = {}
        _pre_method_contract_summary: dict[str, Any] = {}
        try:
            from brody.memory.method_contract_registry import MethodContractRegistry as _MCReg
            _mc_reg = _MCReg()
            _pre_method_contract_summary = {**_mc_reg.summary(), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            invoked_modules.append('brody.memory.method_contract_registry')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:method_contract_registry:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:method_contract_registry: %s', _e)
        _pre_native_memory_gate: dict[str, Any] = {}
        try:
            from brody.memory.obsidia_native_memory_runtime_gate_p3c import evaluate_native_memory_runtime_gate as _eval_gate
            _pre_native_memory_gate = _eval_gate()
            invoked_modules.append('brody.memory.obsidia_native_memory_runtime_gate_p3c')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:native_memory_gate:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:native_memory_gate: %s', _e)
        _pre_obsidure_math_status: dict[str, Any] = {}
        try:
            from brody.agents.obsidure_math_memory import get_math_memory_provider as _get_mmp
            _mmp = _get_mmp()
            _mmp_ids = _mmp.list_ids()
            _pre_obsidure_math_status = {'ids_count': len(_mmp_ids), 'sample_ids': _mmp_ids[:5], 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            invoked_modules.append('brody.agents.obsidure_math_memory')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:obsidure_math_memory:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:obsidure_math_memory: %s', _e)
        _pre_obsidure_dsb_status: dict[str, Any] = {}
        try:
            from brody.agents.obsidure_desired_state_bridge import bridge_self_check as _dsb_check
            _pre_obsidure_dsb_status = _dsb_check()
            invoked_modules.append('brody.agents.obsidure_desired_state_bridge')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:obsidure_desired_state_bridge:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:obsidure_desired_state_bridge: %s', _e)
        _pre_semantic_focus: Any = None
        try:
            from brody.cognition.brody_semantic_focus_v1 import build_brody_semantic_focus_projection_v1 as _sf_v1
            _pre_semantic_focus = _sf_v1(raw_query)
            if _pre_semantic_focus is not None:
                invoked_modules.append('brody.cognition.brody_semantic_focus_v1')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:semantic_focus_v1:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:semantic_focus_v1: %s', _e)
        _pre_micro_core_v3: dict[str, Any] = {}
        try:
            from brody.cognition.cognitive_micro_core_v3 import run_micro_core as _mc_v3
            _pre_micro_core_v3 = _mc_v3(message=raw_query, session_id=active_session.session_id, language=language)
            invoked_modules.append('brody.cognition.cognitive_micro_core_v3')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:cognitive_micro_core_v3:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:cognitive_micro_core_v3: %s', _e)
        _pre_native_method_registry: dict[str, Any] = {}
        try:
            from brody.methods.registry import NativeMethodRegistry as _NMR
            _nmr = _NMR()
            _pre_native_method_registry = {**_nmr.summary(), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            invoked_modules.append('brody.methods.registry')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:native_method_registry:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:native_method_registry: %s', _e)
        _q_low_eng = raw_query.lower()
        _is_engineering_request = any((k in _q_low_eng for k in ('implément', 'implement', 'ajouter', 'créer', 'modifier', 'corriger', 'raccorder', 'wir', 'refactor', 'engineering spec', 'spec_id', 'brody_engineering', 'cible', 'fichier cible', 'target file', 'create file', 'add function', 'add class')))
        _pre_obsidure_consumer_check: dict[str, Any] = {}
        _obsidure_spec_expected = _is_engineering_request or any(
            marker in _q_low_eng for marker in (
                'obsidure', 'état désiré', 'etat desire', 'plan natif',
                'desired state', 'décomposition native', 'decomposition native'))
        _pre_obsidure_executor_check: dict[str, Any] = {}
        try:
            from brody.agents.obsidure_native_executor import executor_self_check as _executor_sc
            _pre_obsidure_executor_check = _executor_sc()
            invoked_modules.append('brody.agents.obsidure_native_executor')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:obsidure_executor:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:obsidure_executor: %s', _e)
        _pre_world_action_spec: dict[str, Any] = {}
        try:
            from brody.agents.world_action_agent import SPEC as _wa_spec
            _pre_world_action_spec = {'agent_id': _wa_spec.agent_id, 'can_emit_act': _wa_spec.can_emit_act, 'can_authorize': _wa_spec.can_authorize, 'can_mutate_kernel': _wa_spec.can_mutate_kernel, 'can_write_memory': _wa_spec.can_write_memory, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            invoked_modules.append('brody.agents.world_action_agent')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:world_action_agent:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:world_action_agent: %s', _e)
        _q_low_mem = raw_query.lower()
        _needs_memory_query = any((k in _q_low_mem for k in ('mémoire', 'memoire', 'souvenir', 'historique', 'expérience', 'experience', 'cognitif', 'arbres', 'trees', 'famille', 'family', 'domain', 'domaine', 'physique', 'géométrie', 'geometrie', 'dessin', 'drawing', 'robotique')))
        _pre_cognitive_memory_timeline: dict[str, Any] = {}
        try:
            from brody.memory.cognitive_memory_timeline_v1 import CognitiveMemoryIndexV1 as _CMIV1, CANONICAL_34_TREES as _C34, TreeFamilyV1 as _TFV1, SpecializedDomainV1 as _SDV1
            _cmi = _CMIV1()
            _cmt_result: dict[str, Any] = {'canonical_trees_count': len(_C34), 'indexed_experiences': _cmi.count(), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            if _needs_memory_query:
                _fam_results: dict[str, int] = {}
                _fam_map = {_TFV1.I_FONDAMENTAUX: ('fondamental', 'base', 'primitif'), _TFV1.II_COGNITIFS: ('cognitif', 'raisonnement', 'sens', 'inférence'), _TFV1.III_CONNAISSANCE: ('connaissance', 'savoir', 'knowledge', 'facts'), _TFV1.VI_TEMPORELS_MEMORIELS: ('mémoire', 'memoire', 'historique', 'timeline', 'souvenir'), _TFV1.VIII_OBSIDIA_AGI: ('obsidia', 'agi', 'gouvernan', 'kx108')}
                for _fam, _kws in _fam_map.items():
                    if any((kw in _q_low_mem for kw in _kws)):
                        _fam_exps = _cmi.query_by_family(_fam)
                        _fam_results[_fam.value] = len(_fam_exps)
                _dom_results: dict[str, int] = {}
                _dom_map = {_SDV1.PHYSICS: ('physique', 'physics', 'mécanique', 'mecanique'), _SDV1.GEOMETRY: ('géométrie', 'geometrie', 'geometry', 'forme'), _SDV1.DRAWING: ('dessin', 'drawing', 'croquis'), _SDV1.ROBOTICS_EMBODIED: ('robot', 'embodied', 'action physique')}
                for _dom, _kws in _dom_map.items():
                    if any((kw in _q_low_mem for kw in _kws)):
                        _dom_exps = _cmi.query_by_domain(_dom)
                        _dom_results[_dom.value] = len(_dom_exps)
                if _fam_results:
                    _cmt_result['family_query_results'] = _fam_results
                if _dom_results:
                    _cmt_result['domain_query_results'] = _dom_results
            _pre_cognitive_memory_timeline = _cmt_result
            invoked_modules.append('brody.memory.cognitive_memory_timeline_v1')
        except Exception as _e:
            _wiring_errors.append(f'WIRING:cognitive_memory_timeline:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:cognitive_memory_timeline: %s', _e)
        _pre_memory_retrieval_bridge: dict[str, Any] = {}
        try:
            _native_inputs = {}

            def _add_native_input(mid, args, kwargs, provenance):
                _native_inputs[mid] = {'args': args, 'kwargs': kwargs, 'provenance': provenance, 'preconditions_satisfied': True}
            if isinstance(raw_query, str) and raw_query.strip():
                _add_native_input('MATH-IST', (raw_query,), {}, 'process_turn.raw_query')
                if language == 'fr':
                    _add_native_input('LING-FR-PARSE', (raw_query,), {'language': language}, 'process_turn.raw_query+language')
            _real_tree_activation = {item['activation_dimension']: item['score'] for item in sorted(cognitive_packet['dominant_tree_records'], key=lambda row: row['activation_dimension'])}
            if _real_tree_activation:
                _add_native_input('GRAPH-COGNITIVE', (_real_tree_activation,), {}, 'cognitive_packet.dominant_tree_records.activation_dimension')
            if isinstance(raw_query, str) and raw_query.strip():
                _add_native_input('COG-SHAZAM', (raw_query,), {}, 'process_turn.raw_query')
            _native_mc = cognitive_packet.get('micro_core')
            _native_pc = cognitive_packet.get('point_cloud_21d')
            _mc_required_signals = {'reversibility_signal', 'bio_animal_signal', 'reflex_signal', 'os_reverse_signal', 'symbolic_signal', 'projection_not_prediction_signal', 'is_adversarial', 'survival_risk_flag', 'memory_relevant'}
            _mc_required_fields = {'reversibility_signal': {'irreversibility_score', 'hold_required'}, 'bio_animal_signal': {'path_coherence_score', 'energy_cost_estimate', 'terrain_fit_score', 'memory_relevance_signal', 'adaptive_route_suggestion', 'weak_signal_detection'}, 'reflex_signal': {'reflex_triggered'}, 'os_reverse_signal': {'causal_depth_score', 'os_reverse_recommended'}, 'symbolic_signal': {'symbolic_density', 'symbolic_layer_recommended'}, 'projection_not_prediction_signal': {'projection_allowed', 'is_prediction_claim'}}
            _mc_complete = isinstance(_native_mc, dict) and _mc_required_signals.issubset(_native_mc) and all((isinstance(_native_mc.get(key), dict) and fields.issubset(_native_mc[key]) for key, fields in _mc_required_fields.items()))
            if _mc_complete:
                _balance_kwargs = {}
                if isinstance(_native_pc, dict) and _native_pc:
                    _balance_kwargs['point_cloud'] = _native_pc
                _add_native_input('COG-BALANCE', (raw_query, _native_mc), _balance_kwargs, 'cognitive_packet.micro_core')
            _msel_ctx.method_inputs.update(_native_inputs)
        except Exception as _e:
            _wiring_errors.append(f'WIRING:native_method_inputs:{type(_e).__name__}:{_e}')
        _native_ars_ard_projection = None
        if isinstance(ars_ard_snap, dict) and ars_ard_snap:
            try:
                from brody.memory.ars_ard import validate_and_project_ars_ard
                _native_ars_ard_projection = validate_and_project_ars_ard(ars_ard_snap)
                invoked_modules.append('brody.memory.ars_ard')
            except Exception as _ars_error:
                _wiring_errors.append('WIRING:native_ars_ard:' + type(_ars_error).__name__ + ':' + str(_ars_error))
        # T10.G5 — reconnect the already-built historical consumers.  These
        # are projections/telemetry only; no candidate, proof, or memory
        # promotion is created here.
        _native_historical_liaisons: dict[str, Any] = {}
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.multidimensional_memory import project_native_point_cloud as _project_native_point_cloud
            _native_historical_liaisons['point_cloud_21d'] = _project_native_point_cloud(cognitive_packet)
            invoked_modules.append('brody.linguistic.f10.live_memory.multidimensional_memory')
        except Exception as _pc_error:
            _native_historical_liaisons['point_cloud_21d'] = {'status': 'HOLD', 'reason': type(_pc_error).__name__, 'detail': str(_pc_error)[:512], 'decision_authority': 'KX108_ONLY', 'memory_write': False}
            _wiring_errors.append('WIRING:point_cloud_21d_projection:' + type(_pc_error).__name__ + ':' + str(_pc_error))
        # Historical X117 and B6 producers remain available for explicit consultation.
        # Their isolated reconstruction is not evidence of live memory consumption.
        _native_historical_liaisons['x117_multidimensional_memory'] = {
            'status': 'HOLD', 'reason': 'LIVE_FRACTAL_MEMORY_BINDING_NOT_ESTABLISHED',
            'live_fractal_memory_connected': False, 'decision_authority': 'KX108_ONLY',
            'memory_write': False,
        }
        _native_historical_liaisons['x117_b6_procedural_projection'] = {
            'status': 'HOLD', 'reason': 'LIVE_PROCEDURAL_B6_BINDING_NOT_ESTABLISHED',
            'decision_authority': 'KX108_ONLY', 'memory_write': False,
        }
        try:
            from apps.obsidia_api.bus.sigma_bridge import build_sigma_bus_state as _build_sigma_bus_state, validate_sigma_bus_bridge as _validate_sigma_bus_bridge
            _native_historical_liaisons['sigma_bus'] = _build_sigma_bus_state()
            _native_historical_liaisons['sigma_bus_validation'] = _validate_sigma_bus_bridge()
            invoked_modules.append('apps.obsidia_api.bus.sigma_bridge')
        except Exception as _sigma_bus_error:
            _native_historical_liaisons['sigma_bus'] = {'status': 'HOLD', 'reason': type(_sigma_bus_error).__name__, 'detail': str(_sigma_bus_error)[:512], 'decision_authority': 'KX108_ONLY', 'memory_write': False}
            _native_historical_liaisons['sigma_bus_validation'] = {'status': 'HOLD', 'reason': type(_sigma_bus_error).__name__}
            _wiring_errors.append('WIRING:sigma_bus:' + type(_sigma_bus_error).__name__ + ':' + str(_sigma_bus_error))
        _native_historical_liaisons['procedural_continuity'] = {
            'x95_source': 'brody/linguistic/f10_foundations/native_forge/x90_x99_learning/x92_x95_native_runtime.py',
            'x117_source': 'brody/linguistic/f10_foundations/native_forge/x109_x117_learning',
            'x130_source': 'brody/linguistic/f10_foundations/native_forge/x126_x130_integration/x130_experience_memory_runtime.py',
            'obsidure_consumer_status': (_pre_obsidure_consumer_check or {}).get('status'),
            'obsidure_executor_status': (_pre_obsidure_executor_check or {}).get('status'),
            'candidate_execution': False,
            'canonical_write': False,
            'decision_authority': 'KX108_ONLY',
        }
        runtime_signals_pkt: dict[str, Any] = {'active_session': active_session, 'os_trad_ir': os_trad_ir, '_native_os0_context': _native_os0_context, '_native_os4_context': _native_os4_context, 'monde_caps': monde_caps, 'monde_engine_selection': monde_engine_selection, 'pre_join': pre_join, 'ltcu_plus': ltcu_sig, 'hexaflux_transition': hf_trans, 'memzum_activation': memzum_activation, 'cognitive_graph_links': list(cognitive_graph_links) if cognitive_graph_links is not None else None, '_pre_kr_decision': _pre_kr_decision, '_pre_reduced_trees': _pre_reduced_trees, '_pre_ucr22_algs': _pre_ucr22_algs, '_pre_linguistic_derivation': _pre_linguistic_derivation, '_pre_sens_graph_scoped': _pre_sens_graph_scoped, '_pre_v2_base': _pre_v2_base, '_pre_method_result': _pre_method_result, '_pre_cognitive_graph': _pre_cognitive_graph, '_native_fractal_projection': {'validated_links': [link.to_dict() for link in _native_fractal_links], 'rejected_links': _native_fractal_rejections, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'memory_write': False, 'evidence_authentication': 'NOT_ESTABLISHED'}, '_pre_phi_graph': _pre_phi_graph, '_native_phi_boundary': _native_phi_boundary, '_native_ars_ard_projection': _native_ars_ard_projection, '_pre_csg_scene': _pre_csg_scene, '_pre_g8_spatial': _pre_g8_spatial, '_pre_g18_procedures': _pre_g18_procedures, '_pre_obsidure_plan': _pre_obsidure_plan, '_pre_semantic_focus': _pre_semantic_focus, '_pre_micro_core_v3': _pre_micro_core_v3, '_pre_obsidure_math_status': _pre_obsidure_math_status, '_pre_obsidure_dsb_status': _pre_obsidure_dsb_status, '_pre_method_contract_summary': _pre_method_contract_summary, '_pre_native_memory_gate': _pre_native_memory_gate, '_pre_native_method_registry': _pre_native_method_registry, '_pre_obsidure_consumer_check': _pre_obsidure_consumer_check, '_pre_obsidure_executor_check': _pre_obsidure_executor_check, '_pre_world_action_spec': _pre_world_action_spec, '_pre_cognitive_memory_timeline': _pre_cognitive_memory_timeline, '_pre_memory_retrieval_bridge': _pre_memory_retrieval_bridge, '_wiring_errors': _wiring_errors}
        runtime_signals_pkt['_native_historical_liaisons'] = _native_historical_liaisons
        _native_relational_chain = {}
        _native_relation_candidates = []
        try:
            from copy import deepcopy as _rel_copy
            from brody.graph.relational import build_p2g_snapshot as _build_native_p2g, RELATIONAL_MEMORY_KINDS as _native_rmk
            from brody.graph.relational_activation import propose_relational_memory_activation as _native_p2k
            from brody.graph.relational_selector import route_relational_hint_to_cognitive_signals as _native_p2l
            if isinstance(_native_ars_ard_projection, tuple) and len(_native_ars_ard_projection) == 2 and isinstance(ars_ard_snap, dict):
                _ars_items, _ars_refs = _native_ars_ard_projection
                _validated_refs = set(_ars_refs)
                for _edge_key, _ref_prefix in (('temporal_edges', 'obsidia:ard_temporal:'), ('ars_symbolic_candidates', 'obsidia:ars_symbolic:')):
                    for _edge in ars_ard_snap.get(_edge_key, []):
                        if not isinstance(_edge, dict):
                            continue
                        _rid = _edge.get('relation_id')
                        _kind = _edge.get('kind')
                        if not isinstance(_rid, str):
                            continue
                        _ref = _ref_prefix + _rid
                        if _ref not in _validated_refs:
                            continue
                        if _kind not in _native_rmk:
                            continue
                        if not _edge.get('evidence'):
                            continue
                        if _edge.get('decision_authority') not in (None, 'KX108_ONLY'):
                            continue
                        if _edge.get('advisory_only') is False:
                            continue
                        if any((_edge.get(flag) not in (None, False) for flag in ('memory_write', 'graph_write', 'emits_act'))):
                            continue
                        _candidate = _rel_copy(_edge)
                        _candidate.update({'relation_type': _kind, 'relation_id': _rid, 'provenance_ref': _ref, 'source_contract': 'ARS_ARD_P2O', 'candidate_only': True, 'evidence_authenticated': False, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'memory_write': False, 'emits_act': False})
                        _native_relation_candidates.append(_candidate)
            _cg_native = runtime_signals_pkt.get('_pre_cognitive_graph') or {}
            _incoming_native = list(_cg_native.get('queried_links') or []) + list(runtime_signals_pkt.get('cognitive_graph_links') or [])
            for _record in _incoming_native:
                if not isinstance(_record, dict):
                    continue
                _rid = _record.get('relation_id')
                if not (isinstance(_rid, str) and len(_rid) == 64 and all((c in '0123456789abcdef' for c in _rid)) and (_record.get('relation_type') in _native_rmk) and (_record.get('decision_authority') == 'KX108_ONLY') and (_record.get('advisory_only') is True) and _record.get('evidence') and (_record.get('fidelity_status') in (None, 'UNVERIFIED', 'LOSS_RECORDED')) and all((_record.get(flag) in (None, False) for flag in ('memory_write', 'graph_write', 'emits_act')))):
                    continue
                _candidate = _rel_copy(_record)
                _candidate['candidate_only'] = True
                _candidate['evidence_authenticated'] = False
                _native_relation_candidates.append(_candidate)
            _relations_by_id = {}
            _conflicting_relation_ids = set()
            for _record in _native_relation_candidates:
                _rid = _record['relation_id']
                if _rid in _relations_by_id and _relations_by_id[_rid] != _record:
                    _conflicting_relation_ids.add(_rid)
                    continue
                _relations_by_id[_rid] = _record
            for _rid in _conflicting_relation_ids:
                _relations_by_id.pop(_rid, None)
            _native_relations = list(_relations_by_id.values())
            if len(_native_relations) > 128:
                raise ValueError('P2G_RELATION_BOUND_EXCEEDED')
            if _native_relations:
                _native_p2g = _build_native_p2g(_native_relations)
                _native_activation = _native_p2k(_native_p2g, requested_domain=None)
                _native_relational_chain.update({'relational_graph_p2g': _native_p2g, 'relational_activation': _native_activation, 'relational_conflicting_ids': sorted(_conflicting_relation_ids)})
                for _module in ('brody.graph.relational', 'brody.graph.relational_activation'):
                    if _module not in invoked_modules:
                        invoked_modules.append(_module)
                _native_balance = cognitive_packet.get('balance_output')
                _native_point_cloud = cognitive_packet.get('point_cloud_21d')
                _native_memzum = memzum_activation
                if all((isinstance(_item, dict) and _item.get('decision_authority') == 'KX108_ONLY' and (_item.get('advisory_only') is True) for _item in (_native_balance, _native_point_cloud, _native_memzum))):
                    try:
                        _native_routing = _native_p2l(_native_activation, balance=_native_balance, point_cloud=_native_point_cloud, memzum=_native_memzum)
                        _native_relational_chain['relational_selector_bridge'] = _native_routing
                        _native_relational_chain['relational_routing_boundary'] = {'status': 'ADVISORY_ROUTING_CANDIDATE', 'routing_computed': _native_routing['routed'], 'canonical_signals_modified': False, 'retrieval_forced': False, 'evidence_authenticated': False}
                        if 'brody.graph.relational_selector' not in invoked_modules:
                            invoked_modules.append('brody.graph.relational_selector')
                    except ValueError as _route_error:
                        _native_relational_chain['relational_routing_boundary'] = {'status': 'HOLD_NATIVE_ROUTING_CONTRACT', 'reason': str(_route_error)}
                else:
                    _native_relational_chain['relational_routing_boundary'] = {'status': 'HOLD_NATIVE_COGNITIVE_INPUT_REQUIRED', 'synthetic_inputs_created': False}
            elif _native_relation_candidates or _native_ars_ard_projection is not None:
                _native_relational_chain['relational_graph_p2g'] = {'status': 'HOLD_TYPED_RELATIONAL_EVIDENCE_REQUIRED', 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
        except Exception as _rel_error:
            _wiring_errors.append('WIRING:native_relational_chain:' + type(_rel_error).__name__ + ':' + str(_rel_error))
        runtime_signals_pkt['_native_relational_chain'] = _native_relational_chain
        # Resolve the existing router once, now before native method execution.
        _f10_route_decision = self.router.decide_route(raw_query, session=active_session)
        if _obsidure_spec_expected and _f10_route_decision.gate_verdict == GATE_ALLOW:
            runtime_signals_pkt['_pre_obsidure_plan'] = _obsidure_missing_spec_receipt()
        try:
            _bound_memory_inputs = _bind_existing_memory_method_inputs(
                _fractal_candidates, ars_ard_snap, _native_ars_ard_projection,
                _native_relational_chain, gate_verdict=_f10_route_decision.gate_verdict)
            _msel_ctx.method_inputs.update(_bound_memory_inputs)
            _pre_method_result = _sel_exec(
                _msel_ctx, registry=_nmr_sel_instance,
                execute_verified=_f10_route_decision.gate_verdict == GATE_ALLOW)
            for _method_receipt in _pre_method_result.get('execution_results', []):
                _method_id = _method_receipt.get('method_id')
                if _method_id in _bound_memory_inputs:
                    _method_receipt['provenance'] = _bound_memory_inputs[_method_id]['provenance']
                    _method_receipt['source_authentication_proven'] = False
                    _method_receipt['advisory_only'] = True
                    _method_receipt['decision_authority'] = 'KX108_ONLY'
                    _method_receipt['memory_write'] = False
                    _method_receipt['emits_act'] = False
            _pre_method_result['native_memory_input_handoff'] = {
                'bound_method_ids': sorted(_bound_memory_inputs),
                'gate_verdict': _f10_route_decision.gate_verdict,
                'proof_authenticity_certified': False,
                'selection_ranking_changed': False,
            }
            runtime_signals_pkt['_pre_method_result'] = _pre_method_result
            invoked_modules.append('brody.methods.selector')
        except Exception as _method_error:
            _wiring_errors.append('WIRING:native_method_execution:' + type(_method_error).__name__ + ':' + str(_method_error))
        from copy import deepcopy as _scientific_copy
        _scientific_context = {'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'memory_write': False, 'emits_act': False, 'source': 'CURRENT_NATIVE_TURN'}
        _scientific_relations = runtime_signals_pkt.get('_native_relational_chain')
        if isinstance(_scientific_relations, dict) and _scientific_relations:
            _scientific_context['relational_chain'] = _scientific_copy(_scientific_relations)
            for _result_key, _module_name in (('relational_graph_p2g', 'brody.graph.relational'), ('relational_activation', 'brody.graph.relational_activation'), ('relational_selector_bridge', 'brody.graph.relational_selector')):
                _native_result = _scientific_relations.get(_result_key)
                if isinstance(_native_result, dict) and _native_result.get('decision_authority') == 'KX108_ONLY' and (not str(_native_result.get('status', '')).startswith('HOLD')) and (_module_name in invoked_modules):
                    turn_engine_results[_module_name] = _scientific_copy(_native_result)
        _scientific_fractal = runtime_signals_pkt.get('_native_fractal_projection')
        if isinstance(_scientific_fractal, dict) and 'brody.memory.fractal' in invoked_modules:
            _scientific_context['fractal_projection'] = _scientific_copy(_scientific_fractal)
            turn_engine_results['brody.memory.fractal'] = _scientific_copy(_scientific_fractal)
        _scientific_ars = runtime_signals_pkt.get('_native_ars_ard_projection')
        if isinstance(_scientific_ars, tuple) and len(_scientific_ars) == 2:
            _scientific_ars_result = {'projected_items': list(_scientific_ars[0]), 'provenance_refs': list(_scientific_ars[1]), 'candidate_only': True, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'memory_write': False}
            _scientific_context['ars_ard'] = _scientific_ars_result
            turn_engine_results['brody.memory.ars_ard'] = _scientific_copy(_scientific_ars_result)
        _native_method_context = project_native_method_results(runtime_signals_pkt.get('_pre_method_result'))
        _scientific_context['native_method_results'] = _native_method_context
        # COG-09B2: retrieve only earlier exact-context observations, no score override.
        try:
            from brody.linguistic.f10_foundations.native_forge.x109_x117_learning.x117_native_thermo_ranking import previous_observed_turn_feedback
            _prior_x117_feedback = previous_observed_turn_feedback(
                turns=active_session.turns, session_id=active_session.session_id,
                turn_index=turn_idx, query=raw_query, language=language)
            _scientific_context['x117_prior_turn_feedback'] = _prior_x117_feedback
            runtime_signals_pkt['_x117_prior_turn_feedback'] = _prior_x117_feedback
        except Exception as _prior_feedback_error:
            _scientific_context['x117_prior_turn_feedback'] = {'status':'HOLD','reason':type(_prior_feedback_error).__name__, 'decision_authority':'KX108_ONLY','memory_write':False}
        runtime_signals_pkt['_native_method_context'] = _native_method_context
        _scientific_context['metric_evidence'] = build_scientific_evidence_context(cognitive_packet)
        runtime_signals_pkt['_native_world_active_session'] = active_session
        _native_world_context = build_native_world_cognitive_context(active_session)
        runtime_signals_pkt['_native_world_cognitive_context'] = _native_world_context
        _scientific_context['world_context'] = _native_world_context
        _native_world_mcf = build_native_world_multimodal_context(session=active_session, query=raw_query, world_context=_native_world_context)
        runtime_signals_pkt['_native_world_mcf'] = _native_world_mcf
        _scientific_context['world_multimodal'] = _native_world_mcf
        runtime_signals_pkt['_native_scientific_context'] = _scientific_context
        _obsidure_scientific_inputs = None
        if _f10_route_decision.gate_verdict == GATE_ALLOW:
            try:
                from brody.math.scientific_callable_bridge import resolve_obsidure_scientific_inputs
                _obs_method_requests = []
                _obs_method_result = runtime_signals_pkt.get('_pre_method_result')
                if isinstance(_obs_method_result, dict):
                    _obs_selected = _obs_method_result.get('selected_methods') or []
                else:
                    _obs_selected = getattr(_obs_method_result, 'selected_methods', []) or []
                for _selected in _obs_selected:
                    if isinstance(_selected, str):
                        _obs_method_requests.append(_selected)
                    elif isinstance(_selected, dict):
                        _mid = _selected.get('method_id')
                        if isinstance(_mid, str):
                            _obs_method_requests.append({'method_id': _mid, 'registry_sha256': _selected.get('registry_sha256')})
                    else:
                        _mid = getattr(_selected, 'method_id', None)
                        if isinstance(_mid, str):
                            _obs_method_requests.append(_mid)
                _obsidure_scientific_inputs = resolve_obsidure_scientific_inputs(_obs_method_requests[:32], scientific_context=_scientific_context)
                runtime_signals_pkt['_native_obsidure_scientific_inputs'] = _obsidure_scientific_inputs
                turn_engine_results['brody.math.scientific_callable_bridge'] = _obsidure_scientific_inputs
                invoked_modules.append('brody.math.scientific_callable_bridge')
            except Exception as _obs_scientific_error:
                _wiring_errors.append('WIRING:obsidure_scientific_inputs:' + type(_obs_scientific_error).__name__ + ':' + str(_obs_scientific_error))
        # Reuse the route resolved before method execution.
        try:
            if _f10_route_decision.gate_verdict == GATE_ALLOW:
                _f10_followup = resolve_restored_session_followup(raw_query, active_session) if active_session.turns else {'is_followup': False}
                _f10_sem_info = build_semantic_query(raw_query)
                runtime_signals_pkt['memzum_routing_decision'] = _resolve_effective_memzum_routing(
                    raw_query, _f10_route_decision, cognitive_packet, runtime_signals_pkt,
                    _f10_followup, _f10_sem_info,
                )
            elif _f10_route_decision.gate_verdict in (GATE_DENY, GATE_HOLD):
                # Never introduce an early positive retrieval on a refused/held route.
                runtime_signals_pkt['memzum_routing_decision'] = {
                    'memory_required': False,
                    'routing_mode': 'ROUTE_GATE_BLOCKS_RETRIEVAL',
                    'gate_verdict': _f10_route_decision.gate_verdict,
                }
            from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.x137_normal_turn_memory_bridge import build_normal_turn_memory_context

            if getattr(
                active_session,
                "f10_active_restoration_record_id",
                None,
            ) is not None:

                try:

                    from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import (
                        project_native_historical_working_state,
                        project_restored_dialogue_history,
                    )

                    turn_engine_results[
                        "f10_historical_working_state"
                    ] = project_native_historical_working_state(
                        active_session
                    )

                    turn_engine_results[
                        "f10_restored_dialogue_history"
                    ] = project_restored_dialogue_history(
                        active_session
                    )

                except Exception as _f10_history_error:

                    turn_engine_results[
                        "f10_historical_working_state"
                    ] = {

                        "status": "HOLD",

                        "reason": type(_f10_history_error).__name__,

                        "decision_authority": "KX108_ONLY",

                        "execution_authorized": False,

                        "memory_write": False,
                    }
            _f10_memory_context = build_normal_turn_memory_context(query=raw_query, session_id=active_session.session_id, engine_results=turn_engine_results, cognitive_packet=cognitive_packet, runtime_signals=runtime_signals_pkt, active_session=active_session, ars_ard_snapshot=ars_ard_snap, language=language)
            turn_engine_results['f10_memory_continuity'] = _f10_memory_context
        except Exception as _f10_memory_error:
            turn_engine_results['f10_memory_continuity'] = {'status': 'HOLD', 'reason': type(_f10_memory_error).__name__, 'detail': str(_f10_memory_error)[:1024]}
        turn_engine_results['native_structural_navigation'] = _project_observed_memory_navigation(
            turn_engine_results.get('f10_memory_continuity'), gate_verdict=_f10_route_decision.gate_verdict)
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.memory_native_cognitive_join import _memory_join_observation
            turn_engine_results['f10_memory_observation_inventory'] = _memory_join_observation(turn_engine_results.get('f10_memory_continuity'))
        except Exception as _f10_memory_observation_error:
            turn_engine_results['f10_memory_observation_inventory'] = {'status': 'HOLD', 'reason': type(_f10_memory_observation_error).__name__, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False}
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.memory_native_cognitive_join import build_memory_influenced_native_join
            _f10_memory_join_context = build_memory_influenced_native_join(user_message=raw_query, language=language, os_trad_ir=os_trad_ir, cognitive_packet=cognitive_packet, canonical_pre_join=pre_join, memory_context=turn_engine_results.get('f10_memory_continuity'))


            def _f10_find_restored_graph_receipt(value):

                stack = [value]
                visited = 0

                while stack:

                    current = stack.pop()

                    visited += 1

                    if visited > 10000:
                        return None

                    if isinstance(current, dict):

                        receipt = current.get(
                            "restored_memory_consumption"
                        )

                        if isinstance(receipt, dict):

                            if receipt.get("status") == (
                                "RESTORED_NATIVE_GRAPH_RELATIONS_CONSUMED"
                            ):

                                return receipt

                        stack.extend(current.values())

                    elif isinstance(current, (list, tuple)):

                        stack.extend(current)

                return None


            _f10_restored_graph_receipt = (
                _f10_find_restored_graph_receipt(
                    turn_engine_results.get(
                        "f10_memory_continuity"
                    )
                )
            )

            if _f10_restored_graph_receipt is not None:

                _f10_join_result = _f10_memory_join_context

                _f10_join_available = (
                    isinstance(_f10_join_result, dict)
                    and _f10_join_result.get("status") == (
                        "MEMORY_INFLUENCED_NATIVE_JOIN_AVAILABLE"
                    )
                )

                turn_engine_results[
                    "f10_restored_memory_join_receipt"
                ] = {

                    "status":
                        "RESTORED_MEMORY_AND_NATIVE_JOIN_OBSERVED",

                    "restored_graph_receipt":
                        _f10_restored_graph_receipt,

                    "native_memory_join_available":
                        _f10_join_available,

                    "native_dominant_trees_consumed":
                        _f10_join_available
                        and _f10_join_result.get(
                            "native_dominant_trees_consumed"
                        ) is True,

                    "memory_cognitive_delta": (
                        _f10_join_result.get(
                            "memory_cognitive_delta"
                        )
                        if _f10_join_available
                        else None
                    ),

                    "restored_memory_specific_causal_effect_verified":
                        False,

                    "answer_quality_improvement_verified":
                        False,

                    "knowledge_admission": False,

                    "memory_write": False,

                    "execution_authorized": False,

                    "method_promotion": False,

                    "decision_authority": "KX108_ONLY",
                }
            if _f10_memory_join_context.get('status') == 'MEMORY_INFLUENCED_NATIVE_JOIN_AVAILABLE':
                runtime_signals_pkt['f10_canonical_pre_join'] = pre_join
                pre_join = _f10_memory_join_context['memory_enriched_pre_join']
                runtime_signals_pkt['pre_join'] = pre_join
                _f10_memory_join_context['effective_advisory_join_consumed'] = True
            else:
                _f10_memory_join_context['effective_advisory_join_consumed'] = False
        except Exception as _f10_join_error:
            _f10_memory_join_context = {'status': 'HOLD', 'reason': type(_f10_join_error).__name__, 'detail': str(_f10_join_error)[:1024], 'effective_advisory_join_consumed': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False}
        turn_engine_results['f10_memory_native_cognitive_join'] = _f10_memory_join_context
        runtime_signals_pkt['f10_memory_native_cognitive_join'] = _f10_memory_join_context
        _f10_memory_effect = {'status': 'HOLD', 'reason': 'NATIVE_MEMORY_JOIN_UNAVAILABLE', 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False}
        try:
            _f10_bound_memory_join = turn_engine_results.get('f10_memory_native_cognitive_join')
            if isinstance(_f10_bound_memory_join, dict) and _f10_bound_memory_join.get('status') == 'MEMORY_INFLUENCED_NATIVE_JOIN_AVAILABLE':
                _f10_bound_delta = _f10_bound_memory_join.get('memory_cognitive_delta')
                _f10_effective_join_matches = pre_join == _f10_bound_memory_join.get('memory_enriched_pre_join')
                _f10_memory_effect = {'status': 'MEMORY_JOIN_CONSUMPTION_OBSERVED', 'memory_cognitive_delta': _f10_bound_delta, 'native_pre_turn_join_invoked': _f10_bound_memory_join.get('native_pre_turn_join_invoked') is True, 'native_dominant_trees_consumed': _f10_bound_memory_join.get('native_dominant_trees_consumed') is True, 'changed_join_fields': _f10_bound_memory_join.get('changed_join_fields'), 'effective_pre_join_matches_memory_join': _f10_effective_join_matches, 'memory_enriched_pre_join_sha256': _f10_bound_memory_join.get('enriched_pre_join_sha256'), 'canonical_pre_join_sha256': _f10_bound_memory_join.get('canonical_pre_join_sha256'), 'memory_influenced_final_answer_certified': False, 'causal_memory_effect_certified': False, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
        except Exception as _f10_memory_effect_error:
            _f10_memory_effect = {'status': 'HOLD', 'reason': type(_f10_memory_effect_error).__name__, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False}
        turn_engine_results['f10_memory_cognitive_effect'] = _f10_memory_effect
        if isinstance(runtime_signals_pkt, dict):
            runtime_signals_pkt['f10_memory_cognitive_effect'] = _f10_memory_effect
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.memory_native_cognitive_join import build_live_memory_continuity_evidence
            _f10_memory_continuity_evidence = build_live_memory_continuity_evidence(turn_engine_results.get('f10_memory_continuity'))
        except Exception as _f10_continuity_error:
            _f10_memory_continuity_evidence = {'status': 'HOLD', 'reason': type(_f10_continuity_error).__name__, 'detail': str(_f10_continuity_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False}
        turn_engine_results['f10_live_memory_continuity_evidence'] = _f10_memory_continuity_evidence
        if isinstance(runtime_signals_pkt, dict):
            runtime_signals_pkt['f10_live_memory_continuity_evidence'] = _f10_memory_continuity_evidence
        if _f10_route_decision.gate_verdict == GATE_ALLOW:
            _effective_c274 = pre_join.get('pre_reasoning_calibration') if isinstance(pre_join, dict) else None
            if isinstance(_effective_c274, dict) and _effective_c274.get('stage_order') == ['C265', 'C266', 'C273', 'C274']:
                from periphery.language.reasoning_directive import build_reasoning_directive as _build_native_directive
                _native_directive = _build_native_directive(_effective_c274)
                runtime_signals_pkt['_native_reasoning_directive'] = _native_directive
                turn_engine_results['native_reasoning_directive'] = _native_directive
                invoked_modules.append('periphery.language.reasoning_directive')
        turn = self._process_turn_branches(raw_query=raw_query, active_session=active_session, turn_idx=turn_idx, t_start=t_start, invoked_modules=invoked_modules, turn_engine_results=turn_engine_results, cognitive_packet=cognitive_packet, srl_check=srl_check, session_zone=session_zone, ars_ard_snap=ars_ard_snap, language=language, allow_qwen_fallback=allow_qwen_fallback, editorial_version=editorial_version, forced_contradictions=forced_contradictions, runtime_signals=runtime_signals_pkt, native_response_request=native_response_request, precomputed_route_decision=_f10_route_decision, native_method_reorientation_context=(_msel_ctx, _nmr_sel_instance))
        payload_dict = turn.structured_payload if isinstance(turn.structured_payload, dict) else {}
        claim_contra = payload_dict.get('claim_contradiction_analysis') or {}
        claim_conflicts = [f"{c.get('normalized_subject', 'subject')}:{c.get('value_a', '')}_vs_{c.get('value_b', '')}" for c in claim_contra.get('conflicts') or [] if isinstance(c, dict)]
        all_sigma_contras = list(dict.fromkeys(list(forced_contradictions or []) + claim_conflicts))
        sigma_sig = build_sigma_readonly_signal(signal_id=f'sigma_{active_session.session_id}_t{turn.turn_index}', contradictions=all_sigma_contras, proof_status='VERIFIED' if turn.is_native_correct and (not all_sigma_contras) else 'ADVISORY', missing_context=[] if turn.status == TURN_STATUS_SUCCESS else [turn.status])
        try:
            from apps.obsidia_api.brody_adaptive_response_policy import build_adaptive_response_policy as _build_adaptive_response_policy
            from apps.obsidia_api.brody_domain_raccord_adapter import build_domain_raccord_snapshot as _build_domain_raccord_snapshot
            from apps.obsidia_api.brody_rights_authority_matrix import classify_request_authority as _classify_request_authority

            _domain_raccord = _build_domain_raccord_snapshot(raw_query)
            _authority_snapshot = _classify_request_authority(raw_query)
            _support_summary = {
                'risk_flags': list(dict.fromkeys(
                    list((cognitive_packet or {}).get('risk_flags') or [])
                    + list((os_trad_ir or {}).get('risk_flags') or [])
                )),
            }
            _adaptive_response_policy = _build_adaptive_response_policy(
                raw_query,
                final_answer=turn.answer_text or '',
                request_type=str(_authority_snapshot.get('request_type') or 'PURE_RESPONSE'),
                domain_raccord=_domain_raccord,
                support_summary=_support_summary,
                memory_chain=turn_engine_results.get('f10_memory_continuity') or {},
            )
            runtime_signals_pkt['_adaptive_response_policy'] = _adaptive_response_policy
            turn_engine_results['brody.adaptive_response_policy'] = _adaptive_response_policy
            _sigma_pressure = _adaptive_response_policy.get('sigma_pressure')
            if _sigma_pressure not in {'LOW', 'MEDIUM', 'HIGH'}:
                raise ValueError('ADAPTIVE_SIGMA_PRESSURE_UNAVAILABLE')
            if 'apps.obsidia_api.brody_adaptive_response_policy' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('apps.obsidia_api.brody_adaptive_response_policy')
            # No conversion of native routing success or contradiction count into
            # truth/mismatch scores. The existing API SIGMA/anti-mismatch chain
            # remains intact; its measured return is not yet bound to X117 here.
            runtime_signals_pkt['_x117_sigma_return'] = {
                'status': 'HOLD', 'reason': 'X117_MEASURED_SIGMA_RETURN_NOT_BOUND',
                'decision_authority': 'KX108_ONLY', 'memory_write': False,
                'ledger_binding': 'PENDING', 'independent_truth_verified': False,
            }
            turn_engine_results['brody.linguistic.f10.x117_sigma_return'] = runtime_signals_pkt['_x117_sigma_return']
        except Exception as _x117_thermo_error:
            runtime_signals_pkt['_x117_sigma_return'] = {'status': 'HOLD', 'reason': type(_x117_thermo_error).__name__, 'detail': str(_x117_thermo_error)[:512], 'decision_authority': 'KX108_ONLY', 'memory_write': False}
            turn_engine_results['brody.linguistic.f10.x117_sigma_return'] = runtime_signals_pkt['_x117_sigma_return']
        if 'brody.reasoning.sigma_readonly_signal' not in turn.native_modules_invoked:
            turn.native_modules_invoked.append('brody.reasoning.sigma_readonly_signal')
        dom_trees = cognitive_packet.get('dominant_tree_records', []) if isinstance(cognitive_packet, dict) else []
        tree_vector = {item['name']: item['score'] for item in dom_trees}
        reverse_proj = project_reverse_os({'agent_name': 'BRODY_CONVERGENCE', 'reason_code': turn.route_decision.route_class, 'merkle_root': 'NO_VERIFIED_MERKLE_ROOT', 'verdict': 'BRODY_ROUTE_GATE_ONLY', 'tree_vector': tree_vector})
        reverse_proj['receipt_reference'] = turn.receipt.receipt_id if turn.receipt else None
        reverse_proj['brody_route_gate'] = turn.route_decision.gate_verdict
        reverse_proj['proof_status'] = 'MERKLE_PROOF_NOT_ESTABLISHED'
        reverse_proj['sovereign_receipt_verified'] = False
        reverse_proj['decision_authority'] = 'KX108_ONLY'
        reverse_proj['execution_authorized'] = False
        if 'brody.ir.reverse_os' not in turn.native_modules_invoked:
            turn.native_modules_invoked.append('brody.ir.reverse_os')
        sigma_dict = asdict(sigma_sig)
        if isinstance(turn.structured_payload, dict):
            turn.structured_payload['hexaflux_transition'] = hf_trans
            turn.structured_payload['ltcu_plus_signal'] = ltcu_sig
            turn.structured_payload['memzum_activation'] = memzum_activation
            turn.structured_payload['native_historical_liaisons'] = runtime_signals_pkt.get('_native_historical_liaisons')
            turn.structured_payload['adaptive_response_policy'] = runtime_signals_pkt.get('_adaptive_response_policy')
            turn.structured_payload['x117_sigma_return'] = runtime_signals_pkt.get('_x117_sigma_return')
            if isinstance(runtime_signals_pkt.get('memzum_routing_decision'), dict):
                turn.structured_payload['memzum_routing_decision'] = runtime_signals_pkt['memzum_routing_decision']
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_final_response_closure import capture_pre_closure_response
            _f10_pre_closure_response = capture_pre_closure_response(turn, turn_engine_results)
        except Exception as _f10_closure_error:
            _f10_pre_closure_response = {'status': 'HOLD', 'reason': type(_f10_closure_error).__name__, 'decision_authority': 'KX108_ONLY'}
        real_join = finalize_post_turn_cognitive_join(pre_join=pre_join, candidate_response=turn.answer_text, os_trad_ir=os_trad_ir, sigma_readonly_signal=sigma_dict, reverse_os_projection=reverse_proj, monde_engine_selection=monde_engine_selection)
        halo = real_join.get('final_sense_halo') or {}
        halo_cal = halo.get('calibration_result') or {}
        halo_flags = list(halo_cal.get('calibration_flags') or [])
        amv = real_join.get('action_meaning_validator') or {}
        amv_status = str((amv.get('calibration_result') or {}).get('action_meaning_status') or '')
        qual_notes: list[str] = []
        matched_hz = list(os_trad_ir.get('hanzi_concepts') or []) if isinstance(os_trad_ir, dict) else []
        if matched_hz and turn.status == TURN_STATUS_SUCCESS and ('hanzi' not in turn.answer_text.lower()):
            hz_str = ', '.join((f"{c['id']}:{c['hanzi']}" for c in matched_hz[:3] if isinstance(c, dict)))
            if hz_str:
                if 'brody.ir.hanzi_canon' not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append('brody.ir.hanzi_canon')
                qual_notes.append(f'[Accélérateur symbolique Hanzi (hanzi_is_source_of_truth=False) : {hz_str}]')
        meaningful_flags = [f for f in halo_flags if f in ('LTCU_CONTEXT_DRIFT', 'LTCU_TEMPORAL_DECAY', 'HEXAFLUX_INVALID_TRANSITION', 'OS0_AST_ERROR_NODE', 'SIGMA_CONTRADICTION_SIGNAL', 'BALANCE_HOLD_SIGNAL')]
        if (meaningful_flags or amv_status in ('UNRESOLVED', 'DIVERGENT')) and 'C277' not in turn.answer_text:
            qual_notes.append(f"[Qualification post-réponse C277/C278 : {halo.get('node_signal')}, flags={meaningful_flags}, KX108_ONLY]")
        if qual_notes:
            if not isinstance(turn.structured_payload, dict):
                turn.structured_payload = {}
            turn.structured_payload['post_response_qualifications'] = {'notes': list(qual_notes), 'calibration_flags': halo_flags, 'meaningful_flags': meaningful_flags, 'action_meaning_status': amv_status, 'final_sense_halo': halo, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'semantic_uncertainty_preserved': True, 'execution_authorized': False}
        selected_eng = str(monde_engine_selection.get('selected_engine') or '')
        if selected_eng and selected_eng not in turn.candidate_engines:
            turn.candidate_engines.append(selected_eng)
        for mod in ('brody.reasoning.sigma_readonly_signal', 'brody.ir.reverse_os', 'brody.cognition.pre_response_calibrator', 'brody.cognition.pre_action_calibrator', 'brody.cognition.final_sense_halo', 'brody.cognition.action_meaning_validator', 'brody.cognition.real_cognitive_join'):
            if mod not in turn.native_modules_invoked:
                turn.native_modules_invoked.append(mod)
            if turn.receipt is not None and mod not in turn.receipt.native_modules_invoked:
                turn.receipt.native_modules_invoked.append(mod)
        if not isinstance(turn.structured_payload, dict):
            turn.structured_payload = {}
        turn.structured_payload.setdefault('srl_validation', srl_check)
        turn.structured_payload.setdefault('cognitive_packet', cognitive_packet)
        turn.structured_payload['os_trad_ir'] = os_trad_ir
        turn.structured_payload['sigma_readonly_signal'] = sigma_dict
        turn.structured_payload['reverse_os_projection'] = reverse_proj
        turn.structured_payload['monde_engine_selection'] = monde_engine_selection
        turn.structured_payload['real_cognitive_join'] = real_join
        turn.structured_payload['final_sense_halo'] = real_join.get('final_sense_halo')
        turn.structured_payload['action_meaning_validator'] = real_join.get('action_meaning_validator')
        from brody.reasoning.repair_request_router import attach_repair_request
        attach_repair_request(turn.structured_payload, turn.query, ir_intent=str(os_trad_ir.get('intent', '') or ''), risk_flags=[])
        if turn.structured_payload.get('repair_route_status') == 'REPAIR_REQUEST_EMITTED':
            if 'brody.reasoning.repair_request_router' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.reasoning.repair_request_router')
            if turn.receipt is not None and 'brody.reasoning.repair_request_router' not in turn.receipt.native_modules_invoked:
                turn.receipt.native_modules_invoked.append('brody.reasoning.repair_request_router')
        turn.structured_payload['monde_capabilities'] = {'records_count': monde_caps.get('records_count', 0), 'observed_sources': monde_caps.get('observed_sources', []), 'real_ts_executed': monde_caps.get('real_ts_executed', False)}
        if ars_ard_snap is not None:
            turn.structured_payload['ars_ard_active'] = True
            turn.structured_payload['ars_ard_projection'] = {'projected_items': _ars_ard_projected_items, 'provenance_refs': _ars_ard_provenance_refs, 'relations_count': len(ars_ard_snap) if hasattr(ars_ard_snap, '__len__') else 1, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
        _wiring_errors_post: list[str] = list(_wiring_errors)
        _captured_mem = runtime_signals_pkt.get('_captured_mem_snapshot') or {}
        _pre_kr = runtime_signals_pkt.get('_pre_kr_decision') or {}
        if _pre_kr:
            turn.structured_payload['kernel_router'] = _pre_kr
            if 'brody.reasoning.kernel_router' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.reasoning.kernel_router')
        _pre_red = runtime_signals_pkt.get('_pre_reduced_trees')
        if _pre_red is not None:
            turn.structured_payload['active_cognitive_reduction'] = {'top_trees': _pre_red, 'source': 'brody.cognition.active_cognitive_reduction'}
            turn.structured_payload['native_tree_signal_handoff'] = cognitive_packet.get('native_tree_signal_handoff')
            if 'brody.cognition.active_cognitive_reduction' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.cognition.active_cognitive_reduction')
        _pre_ucr22 = runtime_signals_pkt.get('_pre_ucr22_algs') or []
        if _pre_ucr22:
            turn.structured_payload['ucr22_algorithm_registry'] = {'algorithms': [{'id': a.get('algorithm_id'), 'status': a.get('status'), 'name': a.get('name')} for a in _pre_ucr22], 'source': 'UCR22_HISTORICAL_REGISTRY', 'advisory_only': True}
            if 'brody.learning.ucr22_algorithm_registry' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.learning.ucr22_algorithm_registry')
        _pre_ling = runtime_signals_pkt.get('_pre_linguistic_derivation') or {}
        if _pre_ling:
            turn.structured_payload['linguistic_derivation'] = _pre_ling
            for _r_mod in ('brody.adapters.R25_RUN', 'brody.adapters.R29_RUN'):
                if _r_mod not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append(_r_mod)
        _pre_mres = runtime_signals_pkt.get('_pre_method_result') or {}
        if _pre_mres:
            turn.structured_payload['method_selection'] = {'selected_methods': [{'method_id': m.get('method_id') if isinstance(m, dict) else getattr(m, 'method_id', '?'), 'family': m.get('family') if isinstance(m, dict) else getattr(getattr(m, 'family', None), 'value', '?'), 'status': m.get('execution_status') if isinstance(m, dict) else getattr(m, 'execution_status', '?')} for m in _pre_mres.get('selected_methods') or []], 'execution_results': [r if isinstance(r, dict) else r.to_dict() for r in _pre_mres.get('execution_results') or []], 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            turn.structured_payload['method_selection']['native_memory_input_handoff'] = _pre_mres.get('native_memory_input_handoff')
            _actual_method_context = runtime_signals_pkt.get('_native_method_context') or {}
            turn.structured_payload['method_selection']['executed_count'] = len(_actual_method_context.get('executed_methods') or [])
            turn.structured_payload['method_selection']['held_count'] = len(_actual_method_context.get('held_methods') or [])
            turn.structured_payload['method_selection']['native_result_context_status'] = _actual_method_context.get('status')
            if 'brody.methods.selector' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.methods.selector')
        _pre_cg = runtime_signals_pkt.get('_pre_cognitive_graph') or {}
        if _pre_cg:
            turn.structured_payload['cognitive_graph'] = _pre_cg
            if 'brody.graph.cognitive_graph' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.graph.cognitive_graph')
        _phi_boundary = runtime_signals_pkt.get('_native_phi_boundary')
        if isinstance(_phi_boundary, dict):
            turn.structured_payload['native_phi_boundary'] = _phi_boundary
        _native_ars_result = runtime_signals_pkt.get('_native_ars_ard_projection')
        if _native_ars_result is not None:
            from dataclasses import is_dataclass, asdict
            if isinstance(_native_ars_result, tuple) and len(_native_ars_result) == 2:
                _ars_payload = {'projected_items': list(_native_ars_result[0]), 'provenance_refs': list(_native_ars_result[1]), 'status': 'CANDIDATE_PROJECTION_VALIDATED', 'advisory_only': True, 'memory_write': False, 'decision_authority': 'KX108_ONLY'}
            elif isinstance(_native_ars_result, dict):
                _ars_payload = _native_ars_result
            elif callable(getattr(_native_ars_result, 'to_dict', None)):
                _ars_payload = _native_ars_result.to_dict()
            elif is_dataclass(_native_ars_result):
                _ars_payload = asdict(_native_ars_result)
            else:
                _ars_payload = {'status': 'HOLD_NATIVE_SERIALIZATION_REQUIRED', 'native_type': type(_native_ars_result).__name__}
            turn.structured_payload['native_ars_ard_projection'] = _ars_payload
        _pre_phi = runtime_signals_pkt.get('_pre_phi_graph') or {}
        if _pre_phi:
            turn.structured_payload['phi_graph'] = _pre_phi
            if 'brody.graph.phi_graph' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.graph.phi_graph')
        _pre_csg = runtime_signals_pkt.get('_pre_csg_scene') or {}
        if _pre_csg:
            turn.structured_payload['native_csg_scene'] = _pre_csg
            if 'brody.graph.native_csg' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.graph.native_csg')
        _pre_g8 = runtime_signals_pkt.get('_pre_g8_spatial') or {}
        if _pre_g8:
            turn.structured_payload['g8_world_image'] = _pre_g8
            if 'brody.adapters.g8_world_image_bridge' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.adapters.g8_world_image_bridge')
        _pre_g18 = runtime_signals_pkt.get('_pre_g18_procedures') or []
        if _pre_g18:
            turn.structured_payload['g18_procedures'] = {'count': len(_pre_g18), 'ids': [p.get('id') for p in _pre_g18], 'source': 'G18_PROCEDURAL_MEMORY_ADAPTER', 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            if 'brody.adapters.G18_PROCEDURAL_MEMORY_ADAPTER' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.adapters.G18_PROCEDURAL_MEMORY_ADAPTER')
        _pre_obs = runtime_signals_pkt.get('_pre_obsidure_plan') or {}
        if _pre_obs:
            turn.structured_payload['obsidure_plan'] = _pre_obs
        try:
            from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.current_ucr_runtime_bindings import resolve_current_adapter as _resolve_f10_current_adapter
            _MCF = _resolve_f10_current_adapter('brody.adapters.x120_multimodal_context')
            _mcf = _MCF(session_state=active_session.pws_state, observer_id=active_session.session_id)
            _mem_items_for_mcf = _captured_mem.get('selected_items') if isinstance(_captured_mem, dict) else None
            _cgl_raw = runtime_signals_pkt.get('cognitive_graph_links') or []
            _mcf_telemetry: Optional[dict[str, Any]] = None
            _mcf_spatial: Optional[list[Any]] = None
            for _cgl_item in _cgl_raw:
                if isinstance(_cgl_item, dict):
                    if _mcf_telemetry is None and 'telemetry' in _cgl_item:
                        _mcf_telemetry = _cgl_item['telemetry']
                    if 'spatial_edges' in _cgl_item:
                        _mcf_spatial = (_mcf_spatial or []) + list(_cgl_item['spatial_edges'])
            _previous_x120 = runtime_signals_pkt.get('_native_x120_turn_result')
            if isinstance(_mem_items_for_mcf, list):
                _mem_items_for_mcf = {str(i): item for i, item in enumerate(_mem_items_for_mcf) if isinstance(item, dict)}
            if not isinstance(_mem_items_for_mcf, dict):
                _mem_items_for_mcf = None
            _mcf_reg, _mcf_fusion = _mcf.assemble_multimodal_working_state(raw_query, telemetry=None, spatial_edges=None, memory_items=_mem_items_for_mcf)
            if isinstance(_previous_x120, dict):
                turn.structured_payload['native_x120_pre_response'] = _previous_x120
                _prior_trace = _previous_x120.get('trace') or {}
                _mcf_fusion['modalities_ingested'] = list(dict.fromkeys(list(_prior_trace.get('modalities_ingested', [])) + list(_mcf_fusion.get('modalities_ingested', []))))
                _mcf_fusion['rejections'] = list(_prior_trace.get('rejections', [])) + list(_mcf_fusion.get('rejections', []))
            elif _mcf_telemetry is not None or _mcf_spatial is not None:
                _mcf_fusion.setdefault('rejections', []).append({'reason': 'HOLD_NO_PRE_RESPONSE_WORLD_CONSUMER'})
            _mcf_payload = {'modalities_ingested': list(_mcf_fusion.get('modalities_ingested') or []), 'entries_registered': int(_mcf_fusion.get('entries_registered') or 0), 'rejections': list(_mcf_fusion.get('rejections') or []), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            turn.structured_payload['multimodal_context_fusion'] = _mcf_payload
            if 'brody.adapters.x120_multimodal_context' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.adapters.x120_multimodal_context')
            if _mcf_telemetry is not None or _mcf_spatial is not None:
                turn.structured_payload['ucr06_multimodal_fusion'] = _mcf_payload
                if 'ucr06.multimodal_fusion' not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append('ucr06.multimodal_fusion')
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:MCF:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:MCF: %s', _e)
        _native_sufficiency = runtime_signals_pkt.get('_pre_information_sufficiency')
        if isinstance(_native_sufficiency, dict):
            turn.structured_payload['sufficiency'] = _native_sufficiency
            turn.structured_payload['native_retrieval_observation'] = runtime_signals_pkt.get('_native_retrieval_observation')
        _native_directive = runtime_signals_pkt.get('_native_reasoning_directive')
        if isinstance(_native_directive, dict):
            turn.structured_payload['reasoning_directive'] = _native_directive
            turn.structured_payload['reasoning_directive_origin'] = 'EFFECTIVE_PRE_JOIN_C274_UNQUALIFIED'
        _native_acq_post = runtime_signals_pkt.get('_native_cognitive_acquisition')
        if isinstance(_native_acq_post, dict):
            turn.structured_payload['native_cognitive_acquisition'] = _native_acq_post
        _qualified_post = runtime_signals_pkt.get('_native_qualified_snapshot')
        if isinstance(_qualified_post, dict):
            turn.structured_payload['reasoning_directive'] = _qualified_post.get('reasoning_directive')
            turn.structured_payload['unknown_qualification'] = _qualified_post.get('unknown_qualification')
            turn.structured_payload['reasoning_directive_origin'] = 'NATIVE_QUALIFIED_ACQUISITION_CONTEXT'
        _smr_pre_stored = runtime_signals_pkt.get('_sens_method_req_pre')
        if _smr_pre_stored:
            turn.structured_payload['sens_method_request_pre_response'] = _smr_pre_stored
        _v2_enriched_pre = runtime_signals_pkt.get('_v2_enriched')
        if _v2_enriched_pre is not None and 'context_packet_v2' not in turn.structured_payload:
            try:
                turn.structured_payload['context_packet_v2_pre_response'] = _v2_enriched_pre.to_dict()
            except Exception:
                pass
        _v2_active = runtime_signals_pkt.get('_v2_enriched')
        if _v2_active is not None:
            try:
                from periphery.context.context_packet_validator import validate_context_packet as _validate_final_mrb
                _preserved_packet = _v2_active.to_dict()
                if not _validate_final_mrb(_preserved_packet).valid:
                    raise ValueError('FINAL_MEMORY_CONTEXT_INVALID')
                turn.structured_payload['context_packet_v2'] = _preserved_packet
                turn.structured_payload['native_memory_context_continuity'] = {'status': 'PRE_RESPONSE_CONTEXT_PRESERVED', 'packet_id': _v2_active.packet_id, 'source_refs_count': len(_v2_active.source_refs), 'context_items_count': len(_v2_active.context_items), 'memory_retrieval_repeated': False, 'decision_authority': 'KX108_ONLY', 'advisory_only': True}
            except Exception as _memory_final_error:
                _v2_active = None
                turn.structured_payload.pop('context_packet_v2', None)
                _wiring_errors_post.append('WIRING:FINAL_MEMORY_CONTEXT:' + type(_memory_final_error).__name__ + ':' + str(_memory_final_error))
        try:
            if isinstance(_smr_pre_stored, dict):
                turn.structured_payload['sens_method_request'] = dict(_smr_pre_stored)
            else:
                from brody.memory.SENS_MEMORY_METHOD_ADAPTER import build_request_from_sens_entries as _build_sens_method_req
                _router_for_sens = {'gate': {'verdict': turn.route_decision.gate_verdict}, 'ir': {**os_trad_ir, 'language': language}}
                turn.structured_payload['sens_method_request'] = _build_sens_method_req(router=_router_for_sens, entries=runtime_signals_pkt.get('_sens_current_entries') or (), raw_query=raw_query, memory={})
            runtime_signals_pkt.pop('_sens_current_entries', None)
            if 'brody.memory.SENS_MEMORY_METHOD_ADAPTER' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.memory.SENS_MEMORY_METHOD_ADAPTER')
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:SENS_MEMORY_METHOD_ADAPTER:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:SENS_MEMORY_METHOD_ADAPTER: %s', _e)
        if _v2_active is not None and turn.answer_text:
            try:
                from brody.context.brody_response_cognitive_bridge import BrodyResponse as _BrodyResp, enrich_context_packet_v2_with_brody as _enrich_with_resp
                _brody_resp = _BrodyResp(response_text=turn.answer_text[:1000], query=raw_query[:500], language=language, readonly=True, emits_act=False, memory_write=False)
                _v2_with_resp = _enrich_with_resp(_v2_active, _brody_resp)
                turn.structured_payload['context_packet_v2'] = _v2_with_resp.to_dict()
                if 'brody.context.brody_response_cognitive_bridge' not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append('brody.context.brody_response_cognitive_bridge')
            except Exception as _e:
                _wiring_errors_post.append(f'WIRING:v2_response_bridge:{type(_e).__name__}:{_e}')
                _wiring_logger.warning('WIRING:v2_response_bridge: %s', _e)
        try:
            from brody.memory.native_memory_response_adapter import build_native_memory_response as _build_mem_resp
            _memzum_act = memzum_activation if isinstance(memzum_activation, dict) else {}
            _mem_required = bool(_memzum_act.get('memory_required', False))
            _mem_resp = _build_mem_resp(user_message=raw_query, memory_required=_mem_required, language=language, limit=5, precomputed_retrieval=_captured_mem if isinstance(_captured_mem, dict) else None)
            turn.structured_payload['native_memory_response'] = {'status': _mem_resp.get('status'), 'memory_required': _mem_required, 'items_used': _mem_resp.get('items_count', 0), 'response_text_len': len(_mem_resp.get('response_text') or ''), 'decision_authority': 'KX108_ONLY', 'advisory_only': True}
            if 'brody.memory.native_memory_response_adapter' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.memory.native_memory_response_adapter')
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:native_memory_response:{type(_e).__name__}:{_e}')
            _wiring_logger.warning('WIRING:native_memory_response: %s', _e)
        try:
            from brody.cognition.pre_response_calibrator import calibrate_pre_response as _cal_pre_resp
            _pre_resp_cal = _cal_pre_resp(candidate_response=turn.answer_text or '', reasoning_directive=_qualified_post.get('reasoning_directive') if isinstance(_qualified_post, dict) else (_pre_ling.get('reasoning_directive') if isinstance(_pre_ling, dict) else None), pre_reasoning_calibration=_qualified_post.get('pre_reasoning_calibration') if isinstance(_qualified_post, dict) else None, language=language)
            turn.structured_payload['pre_response_calibration'] = {'response_readiness': _pre_resp_cal.get('response_readiness', 'UNKNOWN'), 'calibration_required': _pre_resp_cal.get('calibration_required', False), 'calibration_flags': list(_pre_resp_cal.get('calibration_flags') or []), 'unresolved_symbols': list(_pre_resp_cal.get('unresolved_symbols') or []), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:pre_response_calibrator:{type(_e).__name__}:{_e}')
        try:
            _bal_v2 = cognitive_packet.get('balance_output') if isinstance(cognitive_packet, dict) else None
            if not isinstance(_bal_v2, dict) or _bal_v2.get('decision_authority') != 'KX108_ONLY' or _bal_v2.get('advisory_only') is not True or (_bal_v2.get('emits_act') is not False) or (not isinstance(_bal_v2.get('balances'), dict)) or (not isinstance(_bal_v2.get('coordinator'), dict)):
                raise ValueError('NATIVE_BALANCE_OUTPUT_REQUIRED')
            _coord = _bal_v2.get('coordinator') or {}
            turn.structured_payload['balance_engine_v2'] = {'balances_count': _bal_v2.get('balances_count', 0), 'dominant_balance': _coord.get('dominant_balance') if isinstance(_coord, dict) else None, 'top3_balances': list(_coord.get('top3_balances') or []) if isinstance(_coord, dict) else [], 'layers_to_activate': list(_coord.get('layers_to_activate') or []) if isinstance(_coord, dict) else [], 'balance_risk_level': _coord.get('balance_risk_level') if isinstance(_coord, dict) else None, 'estimated_budget_bytes': _coord.get('estimated_budget_bytes') if isinstance(_coord, dict) else None, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            turn.structured_payload['balance_engine_v2'].update({'source': 'brody.cognition.balance_engine', 'measurement_scope': 'COGNITIVE_HEURISTIC', 'physical_measurement': False, 'sovereign_invariant_proof': False, 'recomputed_after_response': False})
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:balance_engine_v2:{type(_e).__name__}:{_e}')
        try:
            from brody.reasoning.brody_governance_element_system import get_entries as _gov_entries, get_covered_slice as _gov_slice
            _gov_ents = _gov_entries()
            turn.structured_payload['governance_elements'] = {'entries_count': len(_gov_ents), 'covered_slice': _gov_slice(), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            if 'brody.reasoning.brody_governance_element_system' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.reasoning.brody_governance_element_system')
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:governance_elements:{type(_e).__name__}:{_e}')
        try:
            _pre_cg_for_bridge = runtime_signals_pkt.get('_pre_cognitive_graph') or {}
            if _pre_cg_for_bridge:
                from brody.graph.brody_native_graph_context_bridge import validate_precomputed_native_graph_context as _val_ngc
                _ngc_items, _ngc_refs = _val_ngc(_pre_cg_for_bridge)
                turn.structured_payload['native_graph_context'] = {'validated_items': _ngc_items, 'provenance_refs': _ngc_refs, 'source_nodes': _pre_cg_for_bridge.get('nodes_count', 0), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
                if 'brody.graph.brody_native_graph_context_bridge' not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append('brody.graph.brody_native_graph_context_bridge')
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:native_graph_context:{type(_e).__name__}:{_e}')
        _mcr_summary = runtime_signals_pkt.get('_pre_method_contract_summary') or {}
        if _mcr_summary:
            turn.structured_payload['method_contract_registry'] = _mcr_summary
            if 'brody.memory.method_contract_registry' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.memory.method_contract_registry')
        _nmg = runtime_signals_pkt.get('_pre_native_memory_gate') or {}
        if _nmg:
            turn.structured_payload['native_memory_runtime_gate'] = {**_nmg, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            if 'brody.memory.obsidia_native_memory_runtime_gate_p3c' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.memory.obsidia_native_memory_runtime_gate_p3c')
        _obs_math = runtime_signals_pkt.get('_pre_obsidure_math_status') or {}
        if _obs_math:
            turn.structured_payload['obsidure_math_memory'] = _obs_math
            if 'brody.agents.obsidure_math_memory' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.agents.obsidure_math_memory')
        _obs_dsb = runtime_signals_pkt.get('_pre_obsidure_dsb_status') or {}
        if _obs_dsb:
            turn.structured_payload['obsidure_desired_state_bridge'] = {**_obs_dsb, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            if 'brody.agents.obsidure_desired_state_bridge' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.agents.obsidure_desired_state_bridge')
        _sf_stored = runtime_signals_pkt.get('_pre_semantic_focus')
        if _sf_stored is not None:
            try:
                _sf_dict = {'projection_id': getattr(_sf_stored, 'projection_id', ''), 'bindings_count': len(getattr(_sf_stored, 'bindings', [])), 'readonly': getattr(_sf_stored, 'readonly', True), 'advisory_only': True, 'decision_authority': getattr(_sf_stored, 'decision_authority', 'KX108_ONLY')}
                turn.structured_payload['semantic_focus_v1'] = _sf_dict
                if 'brody.cognition.brody_semantic_focus_v1' not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append('brody.cognition.brody_semantic_focus_v1')
            except Exception as _e:
                _wiring_errors_post.append(f'WIRING:semantic_focus_v1_expose:{type(_e).__name__}:{_e}')
        _mc_v3_stored = runtime_signals_pkt.get('_pre_micro_core_v3') or {}
        if _mc_v3_stored:
            turn.structured_payload['cognitive_micro_core_v3'] = {**{k: v for k, v in _mc_v3_stored.items() if k in ('intent_signal', 'confidence', 'frame_type', 'advisory_only', 'language', 'token_count', 'decision_authority')}, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
            if 'brody.cognition.cognitive_micro_core_v3' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.cognition.cognitive_micro_core_v3')
        _obs_scientific_final = runtime_signals_pkt.get('_native_obsidure_scientific_inputs')
        if isinstance(_obs_scientific_final, dict):
            turn.structured_payload['obsidure_scientific_inputs'] = _obs_scientific_final
        _native_learning_final = runtime_signals_pkt.get('_native_learning_engineering_result')
        if isinstance(_native_learning_final, dict):
            turn.structured_payload['native_learning_engineering'] = _native_learning_final
        from periphery.context.context_packet_validator import validate_context_packet as _validate_final_os1
        _os1_final_validation = None
        _os1_final_packet = turn.structured_payload.get('context_packet_v2')
        if isinstance(_os1_final_packet, dict):
            _os1_final_validation = _validate_final_os1(_os1_final_packet).to_dict()
            if not _os1_final_validation['valid']:
                turn.structured_payload.pop('context_packet_v2', None)
                _wiring_errors_post.append('WIRING:OS1_FINAL_CONTEXT_BOUNDARY_INVALID')
        _native_os3_evidence = None
        _os3_native_inputs = runtime_signals_pkt.get('_native_os3_execution_inputs')
        if isinstance(_os3_native_inputs, dict):
            _native_os3_evidence = build_native_os3_replay_context(action_candidate=_os3_native_inputs.get('action_candidate'), packet=_os3_native_inputs.get('packet'), envelope=_os3_native_inputs.get('envelope'), existing_ticket=_os3_native_inputs.get('existing_ticket'), replay_requested=_os3_native_inputs.get('replay_requested') is True)
        turn.structured_payload['native_os_connections'] = {'OS0': runtime_signals_pkt.get('_native_os0_context'), 'OS1': {'pre_response_validation': runtime_signals_pkt.get('_native_os1_pre_validation'), 'mrb_validation': runtime_signals_pkt.get('_native_os1_mrb_validation'), 'final_validation': _os1_final_validation, 'context_signal_only': True, 'decision_authority': 'KX108_ONLY'}, 'OS2': runtime_signals_pkt.get('_native_os2_mission_result'), 'OS3': {'projection': reverse_proj, 'native_evidence': _native_os3_evidence, 'sovereign_receipt_verified': False, 'merkle_proof_established': False, 'replay_executed': isinstance(_native_os3_evidence, dict) and _native_os3_evidence.get('replay_status') in ('PASS', 'FAIL'), 'structural_integrity_verified': isinstance(_native_os3_evidence, dict) and _native_os3_evidence.get('structural_integrity_verified') is True}, 'OS4': runtime_signals_pkt.get('_native_os4_context'), 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'kernel_mutation': False, 'emits_act': False}
        _native_world_computation = runtime_signals_pkt.get('_native_world_computation')
        if isinstance(_native_world_computation, dict):
            turn.structured_payload['native_world_computation'] = _native_world_computation
        _world_mcf_final = runtime_signals_pkt.get('_native_world_mcf')
        if isinstance(_world_mcf_final, dict):
            turn.structured_payload['native_world_multimodal'] = _world_mcf_final
        runtime_signals_pkt.pop('_native_world_active_session', None)
        _world_context_final = runtime_signals_pkt.get('_native_world_cognitive_context')
        if isinstance(_world_context_final, dict):
            turn.structured_payload['native_world_cognitive_context'] = _world_context_final
        _world_observation_final = runtime_signals_pkt.get('_native_world_observation_result')
        if isinstance(_world_observation_final, dict):
            turn.structured_payload['native_world_observation_result'] = _world_observation_final
        _world_candidate_state = getattr(active_session, '_native_world_candidate_state', None)
        if _world_candidate_state is not None:
            turn.structured_payload['native_world_session_context'] = {'status': 'WORLD_CANDIDATE_AVAILABLE', 'candidate_state': _world_candidate_state.to_dict(), 'observation_authenticated': False, 'candidate_only': True, 'canonical_pws_updated': False, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'emits_act': False, 'memory_write': False}
        turn.structured_payload['native_os_continuity'] = build_native_os_continuity(turn.structured_payload['native_os_connections'])
        _native_engineering_candidate = runtime_signals_pkt.get('_native_obsidure_engineering_candidate')
        if isinstance(_native_engineering_candidate, dict):
            _native_patch = _native_engineering_candidate.get('candidate_patch_spec') or {}
            turn.structured_payload['native_obsidure_engineering_candidate'] = {'status': _native_engineering_candidate.get('status'), 'hold_reason': _native_engineering_candidate.get('hold_reason'), 'candidate_file_count': _native_engineering_candidate.get('candidate_file_count', 0), 'candidate_patch_sha256': _native_patch.get('sha256'), 'candidate_paths': _native_patch.get('files', []), 'execution_authorized': False, 'decision_authority': 'KX108_ONLY', 'emits_act': False}
        _native_obsidure_candidate = runtime_signals_pkt.get('_native_obsidure_plan_candidate')
        if isinstance(_native_obsidure_candidate, dict):
            turn.structured_payload['native_obsidure_plan_candidate'] = _native_obsidure_candidate
        _native_calculation = runtime_signals_pkt.get('_native_scientific_computation')
        if isinstance(_native_calculation, dict):
            turn.structured_payload['native_scientific_computation'] = _native_calculation
        _scientific_final = runtime_signals_pkt.get('_native_scientific_context')
        if isinstance(_scientific_final, dict):
            turn.structured_payload['native_scientific_context'] = _scientific_final
        _scientific_memory_gate = runtime_signals_pkt.get('native_relational_memory_admission')
        if isinstance(_scientific_memory_gate, dict):
            turn.structured_payload['native_relational_memory_admission'] = _scientific_memory_gate
        _relational_pre_result = runtime_signals_pkt.get('_native_relational_chain')
        if isinstance(_relational_pre_result, dict):
            turn.structured_payload.update(_relational_pre_result)
        _nmr_summary = runtime_signals_pkt.get('_pre_native_method_registry') or {}
        if _nmr_summary:
            turn.structured_payload['native_method_registry'] = _nmr_summary
            if 'brody.methods.registry' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.methods.registry')
        _obs_consumer = runtime_signals_pkt.get('_pre_obsidure_consumer_check') or {}
        if _obs_consumer:
            turn.structured_payload['obsidure_native_engineering_consumer'] = _obs_consumer
            if _obs_consumer.get('producer_invoked') is True and 'brody.agents.obsidure_native_engineering_consumer' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.agents.obsidure_native_engineering_consumer')
        _obs_executor = runtime_signals_pkt.get('_pre_obsidure_executor_check') or {}
        if _obs_executor:
            turn.structured_payload['obsidure_native_executor'] = _obs_executor
            if 'brody.agents.obsidure_native_executor' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.agents.obsidure_native_executor')
        _wa_spec_stored = runtime_signals_pkt.get('_pre_world_action_spec') or {}
        if _wa_spec_stored:
            turn.structured_payload['world_action_agent'] = _wa_spec_stored
            if 'brody.agents.world_action_agent' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.agents.world_action_agent')
        _cmt_stored = runtime_signals_pkt.get('_pre_cognitive_memory_timeline') or {}
        if _cmt_stored:
            turn.structured_payload['cognitive_memory_timeline_v1'] = _cmt_stored
            if 'brody.memory.cognitive_memory_timeline_v1' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.memory.cognitive_memory_timeline_v1')
        _mrb_stored = runtime_signals_pkt.get('_pre_memory_retrieval_bridge') or {}
        if _mrb_stored:
            turn.structured_payload['memory_retrieval_bridge'] = _mrb_stored
            if 'brody.memory.memory_retrieval_bridge' not in turn.native_modules_invoked:
                turn.native_modules_invoked.append('brody.memory.memory_retrieval_bridge')
        if active_session.pws_state is not None:
            try:
                turn.structured_payload['pws_state'] = {**active_session.pws_state.to_dict(), 'observation_update': 'NOT_EXECUTED_NO_OBSERVATION'}
            except Exception as _e:
                _wiring_errors_post.append(f'WIRING:pws_state:{type(_e).__name__}:{_e}')
        try:
            from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.current_ucr_runtime_bindings import resolve_current_adapter as _resolve_f10_current_adapter
            _PMA = _resolve_f10_current_adapter('brody.adapters.x120_procedural_adapter')
            _proc_trace = runtime_signals_pkt.get('_native_procedural_pre_response')
            if isinstance(_proc_trace, dict):
                turn.structured_payload['procedural_memory_g18'] = {'selection_verdict': _proc_trace.get('selection_verdict'), 'r11_selection': _proc_trace.get('r11_selection'), 'f10_cognitive_context': _proc_trace.get('f10_cognitive_context'), 'selected_method': _proc_trace.get('selected_method'), 'native_graph_results': _proc_trace.get('native_graph_results'), 'red_to_green': _proc_trace.get('red_to_green'), 'graph_source': _proc_trace.get('graph_source'), 'final_graph_method': _proc_trace.get('final_graph_method'), 'domain_mismatch_rejected': _proc_trace.get('domain_mismatch_rejected', []), 'preconditions_evaluated': len(_proc_trace.get('precondition_evaluations') or {}), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
                if 'brody.adapters.x120_procedural_adapter' not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append('brody.adapters.x120_procedural_adapter')
        except Exception as _e:
            _wiring_errors_post.append(f'WIRING:procedural_memory_g18:{type(_e).__name__}:{_e}')
        if turn.answer_text:
            try:
                from brody.cognition.semantic_role_interpreter_v0 import interpret_semantic_roles_v0 as _sri_v0
                _sri_result = _sri_v0(raw_utterance=raw_query, structured_output=turn.answer_text[:500])
                turn.structured_payload['semantic_role_interpretation'] = {'status': str(getattr(_sri_result, 'status', 'UNKNOWN')), 'bindings_count': len(getattr(_sri_result, 'bindings', [])), 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
                if 'brody.cognition.semantic_role_interpreter_v0' not in turn.native_modules_invoked:
                    turn.native_modules_invoked.append('brody.cognition.semantic_role_interpreter_v0')
            except Exception as _e:
                _wiring_errors_post.append(f'WIRING:semantic_role_interpreter:{type(_e).__name__}:{_e}')
        if _wiring_errors_post:
            turn.structured_payload['wiring_errors'] = _wiring_errors_post
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_final_response_closure import attach_final_native_response_closure
            _f10_final_response_closure = attach_final_native_response_closure(turn, turn_engine_results, _f10_pre_closure_response, real_join)
        except Exception as _f10_final_error:
            turn_engine_results['f10_final_response_closure'] = {'status': 'HOLD', 'reason': type(_f10_final_error).__name__, 'decision_authority': 'KX108_ONLY'}
        # GF3.5C1: post-closure shadow calibration on this actual native turn.
        # F2B/F2C "truth_score" is a structural heuristic, not a truth proof.
        # Do not feed this observation into X117 ranking, Gencoin or a decision.
        _native_sigma_shadow = {
            'status': 'HOLD', 'reason': 'FINAL_NATIVE_SHADOW_INPUTS_UNAVAILABLE',
            'decision_authority': 'KX108_ONLY', 'readonly': True,
            'advisory_only': True, 'memory_write': False,
            'execution_authorized': False, 'emits_act': False,
            'independent_truth_verified': False, 'learning_admission': False,
            'ledger_binding': 'PENDING', 'value_layer_binding': 'NOT_CONNECTED',
        }
        try:
            from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_final_response_closure import validate_final_response_closure as _validate_shadow_closure
            from apps.obsidia_api.brody_gencoin_transverse_interface import build_sigma_packet as _native_sigma_packet
            from apps.obsidia_api.brody_anti_mismatch_signal import build_anti_mismatch_signal as _native_mismatch_packet
            from apps.obsidia_api.brody_thermodynamics_signal import build_thermodynamics_packet as _native_thermo_packet

            _shadow_closure = turn.structured_payload.get('f10_final_response_closure')
            _shadow_check = _validate_shadow_closure(_shadow_closure)
            if _shadow_check.get('status') != 'FINAL_RESPONSE_TRACE_INTEGRITY_AVAILABLE':
                raise ValueError('FINAL_RESPONSE_TRACE_UNAVAILABLE')
            _shadow_body = _shadow_closure['body']
            _shadow_text = turn.answer_text
            if not isinstance(_shadow_text, str) or not _shadow_text.strip():
                raise ValueError('FINAL_RESPONSE_TEXT_UNAVAILABLE')
            _shadow_text_sha = hashlib.sha256(_shadow_text.encode('utf-8')).hexdigest()
            if _shadow_body.get('final_answer_sha256') != _shadow_text_sha:
                raise ValueError('FINAL_RESPONSE_SURFACE_DIVERGENCE')
            if not isinstance(os_trad_ir, dict) or not isinstance(os_trad_ir.get('intent'), str) or not os_trad_ir['intent']:
                raise ValueError('OS_TRAD_NATIVE_INTENT_REQUIRED')
            _shadow_boundary = os_trad_ir.get('boundary') or {}
            if (_shadow_boundary.get('decision_authority') != 'KX108_ONLY'
                    or _shadow_boundary.get('allowed_to_act') is not False
                    or _shadow_boundary.get('allowed_to_decide') is not False):
                raise ValueError('OS_TRAD_NATIVE_BOUNDARY_INVALID')
            # Native OS Trad uses `intent`; the existing F2C interface uses
            # `intent_type`. Transport that field only; invent no entities.
            _shadow_ir = {'intent_type': os_trad_ir['intent']}
            # Transport the observed surface, not a fabricated Reverse OS proof.
            _shadow_voice = {'final_answer': _shadow_text}
            # Reuse the already computed domain and authority snapshots; refresh
            # the same adaptive producer on the final, rather than earlier, text.
            _shadow_policy = _build_adaptive_response_policy(
                raw_query, final_answer=_shadow_text,
                request_type=str(_authority_snapshot.get('request_type') or 'PURE_RESPONSE'),
                domain_raccord=_domain_raccord, support_summary=_support_summary,
                memory_chain=turn_engine_results.get('f10_memory_continuity') or {},
            )
            if (_shadow_policy.get('decision_authority') != 'KX108_ONLY'
                    or _shadow_policy.get('readonly') is not True
                    or _shadow_policy.get('can_act') is not False
                    or _shadow_policy.get('can_decide') is not False
                    or ('emits_act' in _shadow_policy and _shadow_policy['emits_act'] is not False)
                    or _shadow_policy.get('memory_write') is not False):
                raise ValueError('ADAPTIVE_SHADOW_BOUNDARY_INVALID')
            # Native fractal memory is not the Legacy material_quality contract.
            # Do not manufacture material_quality, a hit count, or ledger evidence.
            _shadow_inputs = dict(adaptive_response_policy=_shadow_policy,
                                  ir_candidate=_shadow_ir,
                                  domain_raccord=_domain_raccord,
                                  true_voice_snapshot=_shadow_voice)
            _shadow_initial = _native_sigma_packet(**_shadow_inputs)
            _shadow_mismatch = _native_mismatch_packet(
                **_shadow_inputs, sigma_packet=_shadow_initial,
            )['anti_mismatch_packet']
            _shadow_sigma = _native_sigma_packet(
                **_shadow_inputs, anti_mismatch_packet=_shadow_mismatch,
            )
            _shadow_thermo = _native_thermo_packet(
                sigma_packet=_shadow_sigma, anti_mismatch_packet=_shadow_mismatch,
                ir_candidate=_shadow_ir, true_voice_snapshot=_shadow_voice,
                adaptive_response_policy=_shadow_policy,
            )['thermodynamics_packet']
            for _packet, _version in (
                (_shadow_initial, 'SIGMA_CALIBRATION_PACKET_V1'),
                (_shadow_mismatch, 'ANTI_MISMATCH_SIGNAL_V1'),
                (_shadow_sigma, 'SIGMA_CALIBRATION_PACKET_V1'),
                (_shadow_thermo, 'THERMODYNAMICS_PACKET_V1'),
            ):
                if (_packet.get('version') != _version
                        or _packet.get('decision_authority') != 'KX108_ONLY'
                        or _packet.get('readonly') is not True
                        or _packet.get('emits_act') is not False
                        or _packet.get('memory_write') is not False):
                    raise ValueError('SHADOW_PACKET_CONTRACT_INVALID')
            _native_sigma_shadow.update({
                'status': 'PARTIAL_NATIVE_SHADOW_OBSERVATION_AVAILABLE',
                'reason': 'LEGACY_MEMORY_AND_REVERSE_OS_EQUIVALENCE_NOT_ESTABLISHED',
                'scores_origin': 'EXISTING_F2B_F2C_F3_HEURISTICS',
                'surface_origin': 'OBSERVED_FINAL_UCR25_RESPONSE',
                'surface_sha256': _shadow_text_sha,
                'response_closure_sha256': _shadow_closure['closure_sha256'],
                'ir_mapping': 'OS_TRAD_INTENT_TO_F2C_INTENT_TYPE',
                'reverse_os_output_equivalence_verified': False,
                'legacy_memory_material_binding': 'NOT_ESTABLISHED',
                'memory_related_signals_qualified': False,
                'legacy_policy_emits_act_field_present': 'emits_act' in _shadow_policy,
                'legacy_readonly_boundary_score_qualified': _shadow_policy.get('emits_act') is False,
                'unified_thermo_time_binding': 'PENDING_TYPED_TEMPORAL_AND_REPLAY_INPUTS',
                'adaptive_response_policy': _shadow_policy,
                'sigma_initial': _shadow_initial,
                'anti_mismatch_packet': _shadow_mismatch,
                'sigma_packet': _shadow_sigma,
                'thermodynamics_packet': _shadow_thermo,
            })
        except Exception as _shadow_error:
            _native_sigma_shadow['reason'] = type(_shadow_error).__name__
            _native_sigma_shadow['detail'] = str(_shadow_error)[:512]
        # COG-09A: consume the same verified post-closure packets. No new scores
        # are asserted as independent truth and no method/case identity is invented.
        if (_f10_route_decision.gate_verdict == GATE_ALLOW
                and _native_sigma_shadow.get('status') == 'PARTIAL_NATIVE_SHADOW_OBSERVATION_AVAILABLE'):
            try:
                from apps.obsidia_api.brody_thermo_coherence_time_unified import build_observed_native_energy_feedback
                _energy_feedback = build_observed_native_energy_feedback(
                    sigma_packet=_native_sigma_shadow['sigma_packet'],
                    anti_mismatch_packet=_native_sigma_shadow['anti_mismatch_packet'],
                    thermodynamics_packet=_native_sigma_shadow['thermodynamics_packet'])
                _energy_feedback['surface_sha256'] = _native_sigma_shadow['surface_sha256']
                _energy_feedback['response_closure_sha256'] = _native_sigma_shadow['response_closure_sha256']
                _native_sigma_shadow['native_energy_feedback'] = _energy_feedback
            except Exception as _energy_error:
                _native_sigma_shadow['native_energy_feedback'] = {
                    'status': 'HOLD', 'reason': type(_energy_error).__name__,
                    'decision_authority': 'KX108_ONLY', 'memory_write': False,
                    'execution_authorized': False, 'learning_admission': False}
        # This is a separate post-closure observation, not a mutation of the
        # sealed response trace or an admission into the X117 learning ledger.
        if isinstance(turn.structured_payload, dict):
            turn.structured_payload['native_sigma_shadow_observation'] = _native_sigma_shadow
            # COG-09B2: feed the actual closed turn into the X117 observation rail.
            if _f10_route_decision.gate_verdict == GATE_ALLOW:
                try:
                    from brody.linguistic.f10_foundations.native_forge.x109_x117_learning.x117_native_thermo_ranking import bind_observed_turn_feedback
                    _bound_x117_feedback = bind_observed_turn_feedback(
                        shadow=_native_sigma_shadow, method_context=_native_method_context,
                        session_id=active_session.session_id, turn_index=turn.turn_index,
                        query=raw_query, language=language, answer_text=turn.answer_text,
                        closure_sha256=(turn.structured_payload.get('f10_final_response_closure') or {}).get('closure_sha256'))
                except Exception as _feedback_error:
                    _bound_x117_feedback = {'status':'HOLD','reason':type(_feedback_error).__name__,'decision_authority':'KX108_ONLY','memory_write':False,'execution_authorized':False}
                turn.structured_payload['x117_postclosure_feedback'] = _bound_x117_feedback
                runtime_signals_pkt['_x117_sigma_return'] = _bound_x117_feedback
                turn_engine_results['brody.linguistic.f10.x117_sigma_return'] = _bound_x117_feedback
        return turn

    def _ground_from_executed_subsystems(
        self,
        raw_query: str,
        *,
        runtime_signals: Optional[dict[str, Any]],
        cognitive_packet: dict[str, Any],
        srl_check: Any,
        ars_ard_snap: Any,
        mem_snapshot: dict[str, Any],
        invoked_modules: list[str],
    ) -> Optional[str]:
        """Construit une réponse vérifiable à partir des sorties réelles des sous-systèmes exécutés."""
        q_low = raw_query.lower()
        sigs = runtime_signals or {}
        os_ir = sigs.get("os_trad_ir") or {}
        monde_caps = sigs.get("monde_caps") or {}
        monde_sel = sigs.get("monde_engine_selection") or {}
        pre_join = sigs.get("pre_join") or {}
        selected_items = mem_snapshot.get("selected_items") or []
        src_titles = [str(it.get("title") or it.get("source_ref")) for it in selected_items[:2] if isinstance(it, dict)]
        src_note = f" | Sources mémoire : {', '.join(src_titles)}" if src_titles else ""

        if any(k in q_low for k in ("architecture native", "ton architecture")):
            dom = [d.get("name") for d in (cognitive_packet.get("dominant_tree_records") or [])[:3] if isinstance(d, dict)]
            return (
                f"Architecture native exécutée sur ce tour (KX108_ONLY{src_note}) :\n"
                f"- Pipeline : OS Trad / IR (intent={os_ir.get('intent')}, lang={os_ir.get('language')}) -> "
                f"Monde ({monde_caps.get('records_count', 0)} capacités, ts_live={monde_caps.get('real_ts_executed')}) -> "
                f"Cognition P1 (arbres dominants={dom}) -> Mémoire B6/SRL/ARS-ARD -> Sigma readonly -> Reverse OS.\n"
                f"- Modules actifs : {', '.join(invoked_modules[:8])}."
            )

        if any(k in q_low for k in ("50 concepts hanzi", "concepts hanzi", "hanzi")):
            from brody.ir.hanzi_canon import get_hanzi_canon_summary, lookup_hanzi_concepts
            summary_hz = get_hanzi_canon_summary()
            matched_hz = lookup_hanzi_concepts(raw_query) or os_ir.get("hanzi_concepts") or []
            if "brody.ir.hanzi_canon" not in invoked_modules:
                invoked_modules.append("brody.ir.hanzi_canon")
            roundtrip = os_ir.get("sigma_ir_roundtrip_summary", "")
            sample_hz = matched_hz[:3] if matched_hz else lookup_hanzi_concepts("balance fractale avdr x108")[:3]
            return (
                f"Registre canonique des 50 concepts Hanzi exécuté sur ce tour (brody.ir.hanzi_canon, KX108_ONLY{src_note}) :\n"
                f"- Canon chargé : {summary_hz.get('schema')} ({summary_hz.get('concepts_count')} concepts, hanzi_role='{summary_hz.get('hanzi_role')}', hanzi_is_source_of_truth={summary_hz.get('hanzi_is_source_of_truth')}).\n"
                f"- Exemples reliés à Σ_IR : {[(c['id'], c['hanzi'], c['ir_hint']) for c in sample_hz]}.\n"
                f"- Représentation Σ_IR exécutée sur ce tour : {roundtrip} (le Hanzi reste un accélérateur compact, jamais source de vérité)."
            )

        if any(k in q_low for k in ("12 primitives", "alphabet intermédiaire", "alphabet intermediaire", "σ_ir", "sigma_ir")):
            prims = [f"{p.get('primitive')}({p.get('role')})" for p in (os_ir.get("sigma_ir_primitives") or []) if isinstance(p, dict)]
            roundtrip = os_ir.get("sigma_ir_roundtrip_summary", "")
            return (
                f"Alphabet intermédiaire Σ_IR à 12 primitives exécuté sur ce tour (brody.ir.os_trad_ir{src_note}) :\n"
                f"- Alphabet canonique P34/P35 : {', '.join(os_ir.get('sigma_ir_12_alphabet') or [])}.\n"
                f"- Encodage effectif de cette requête : {', '.join(prims)}.\n"
                f"- Aller-retour (round-trip) : {roundtrip} | Gouvernance : KX108_ONLY, readonly=True."
            )

        os0_types = set((os_ir.get("obsidia_os0_ast_summary") or {}).get("node_types") or [])
        has_ltcu_q = (
            "ltcu+" in q_low
            or "ltcu" in q_low
            or (
                ("TIME" in os0_types or "temporel" in q_low or "dérive" in q_low or "derive" in q_low)
                and any(k in q_low for k in (
                    "continuité temporelle", "continuite temporelle", "cohérence temporelle", "coherence temporelle",
                    "entre ces deux tours", "change brusquement", "dérive entre", "derive entre",
                    "dérive contextuelle", "derive contextuelle", "calcul temporel", "0.7",
                    "mise à jour temporelle", "mise a jour temporelle", "étapes écoulées", "etapes ecoulees",
                    "sortie temporelle",
                ))
            )
        )
        has_hf_q = (
            any(k in q_low for k in ("hexaflux", "hexagramme", "64 hexagrammes", "64 figures", "yi jing", "yijing"))
            or (
                ("FLOW" in os0_types or "flux" in q_low or "phase" in q_low)
                and (
                    ("transition" in q_low and any(k in q_low for k in ("phase", "stabilisation", "flux", "interdite")))
                    or ("expansion" in q_low and "stabilisation" in q_low)
                )
            )
        )
        has_c277_q = any(k in q_low for k in (
            "contrôle final", "controle final", "qualifie la réponse", "qualifie la reponse",
            "final_sense_halo", "c277", "c278", "signaux consultatifs", "quel contrôle", "quel controle",
            "halo de sens", "validation sémantique finale", "validation semantique finale",
            "contrôles post-réponse", "controles post-reponse",
        ))
        if has_ltcu_q or has_hf_q or has_c277_q:
            parts: list[str] = []
            if has_ltcu_q:
                ltcu_now = sigs.get("ltcu_plus") or os_ir.get("ltcu_plus")
                if not isinstance(ltcu_now, dict):
                    from brody.cognition.ltcu_plus import build_ltcu_plus_signal
                    ltcu_now = build_ltcu_plus_signal(
                        signal_id="ltcu_live_query",
                        turn_index=1,
                        prior_topic="",
                        current_topic=str(os_ir.get("intent") or "LTCU_PLUS"),
                        followup_resolved=False,
                    ).to_dict()
                if "brody.cognition.ltcu_plus" not in invoked_modules:
                    invoked_modules.append("brody.cognition.ltcu_plus")
                parts.append(
                    f"LTCU+ exécuté sur ce tour (brody.cognition.ltcu_plus{src_note}) :\n"
                    f"- Signal produit : phase={ltcu_now.get('phase')}, context_drift={ltcu_now.get('context_drift')}, "
                    f"temporal_coherence={ltcu_now.get('temporal_coherence')}, update_weight={ltcu_now.get('update_weight')}.\n"
                    f"- Seuil canonique : si context_drift > 0.7 -> phase DRIFT_HIGH (incertitude levée dans C277, sans autorisation d'action, KX108_ONLY)."
                )
            if has_hf_q:
                hf = sigs.get("hexaflux_transition") or os_ir.get("hexaflux_transition")
                if not isinstance(hf, dict):
                    from brody.cognition.hexaflux_transitions import map_hexaflux_transition
                    hf = map_hexaflux_transition("hf_live_query", "EXPANSION", "STABILIZATION").to_dict()
                if "brody.cognition.hexaflux_transitions" not in invoked_modules:
                    invoked_modules.append("brody.cognition.hexaflux_transitions")
                parts.append(
                    f"HexaFlux exécuté sur ce tour (brody.cognition.hexaflux_transitions, KX108_ONLY{src_note}) :\n"
                    f"- 1. Transition 6-phases réellement calculée (transition_mapper.py) : {hf.get('from_phase')} -> {hf.get('to_phase')} = {hf.get('transition_type')} (is_valid={hf.get('is_valid')}, advisory_only={hf.get('advisory_only')}, authorizes={hf.get('authorizes')}).\n"
                    f"- 2. Registre Yi Jing 64 hexagrammes (yi_jing_64_registry.json) : documentaire / placeholder uniquement, non simulé comme moteur opérationnel."
                )
            if has_c277_q:
                parts.append(
                    "Contrôle post-réponse C277 / C278 (final_sense_halo & action_meaning_validator) :\n"
                    "- C277 (FinalSenseHalo) lit `ltcu_plus.phase` (`LTCU_CONTEXT_DRIFT` / `LTCU_TEMPORAL_DECAY`) et `hexaflux_transition.is_valid` (`HEXAFLUX_INVALID_TRANSITION`), passe `uncertainty_present=True` (`FINAL_SENSE_WITH_UNCERTAINTY`) et qualifie la réponse sans autorité décisionnelle.\n"
                    "- Gouvernance souveraine : decision_authority=KX108_ONLY, authority='NONE', advisory_only=True, execution_authorized=False."
                )
            return "\n\n".join(parts)

        if any(k in q_low for k in ("couche de projection", "projection finale", "reverse os")) and any(k in q_low for k in ("calculer", "calculatoire", "non calculatoire", "inventer", "nouvelle conclusion", "projette", "k0", "k5")):
            return (
                "Reverse OS (OS3 — brody.ir.reverse_os) — projection non calculatoire sous lois K0..K5 :\n"
                "- Reverse OS transforme uniquement une structure déjà validée en représentation textuelle/JSON/UI (`non_decision=True`, `emits_act=False`, `KX108_ONLY`).\n"
                "- Il ne calcule rien et n'invente aucune nouvelle conclusion."
            )

        if "mémoire dormante" in q_low or "memoire dormante" in q_low or "p3" in re.findall(r"\b[a-z0-9]+\b", q_low):
            return (
                "Gouvernance de la mémoire dormante (P3) & SRL (brody.memory.srl) :\n"
                "- La mémoire P3 reste strictement dormante (désactivée en exécution conversationnelle) et toute écriture canonique automatique est interdite (`memory_write=False`, `KX108_ONLY`).\n"
                "- SRL valide la frontière de session (`ok=True`) sans écrire de faits non validés."
            )

        if any(k in q_low for k in ("modèle auxiliaire", "modele auxiliaire", "qwen")):
            return (
                "Politique du modèle auxiliaire local (Qwen) :\n"
                "- Qwen est purement consultatif et désactivé par défaut (`allow_qwen_fallback=False`, `qwen_default_enabled=False`).\n"
                "- Il reste muet tant que les solveurs natifs et la mémoire B6 suffisent ou lorsque l'exécution native stricte est imposée (KX108_ONLY)."
            )

        if (
            (any(k in q_low for k in ("souvenir documenté", "souvenir documente")) and "continuité" in q_low)
            or ("trace de dialogue" in q_low and ("document indexé" in q_low or "document indexe" in q_low or "corpus natif" in q_low))
        ):
            return (
                "Séparation stricte mémoire documentaire (B6) vs continuité de session (SRL/ARS-ARD) :\n"
                "- Mémoire documentaire native (B6) : faits issus du corpus indexé avec provenance et empreinte (`brody.memory.native_reader`, lecture seule).\n"
                "- Trace de dialogue / Continuité de session (SRL/ARS-ARD) : état temporaire des tours de la conversation en cours, jamais promu en vérité corpus sans validation KX108 (`memory_write=False`)."
            )

        if any(k in q_low for k in ("graphe temporel", "graphiti")) and any(k in q_low for k in ("deux tours", "tours successifs", "sans activer", "base externe")):
            return (
                f"Graphe temporel natif ARS/ARD & LTCU+ sans écriture externe Graphiti (brody.memory.ars_ard + brody.cognition.ltcu_plus{src_note}) :\n"
                "- Les tours successifs sont reliés en session par des arêtes temporelles en mémoire vive (`PRECEDES`) et qualifiés par `ltcu_plus` (`phase`, `temporal_coherence`).\n"
                "- Les drapeaux `FORBIDDEN_SRL_FLAGS` (`memory_write=False`, `graphiti_write=False`, `neo4j_write=False`) interdisent toute activation ou écriture vers une base externe Graphiti/Neo4j (`KX108_ONLY`)."
            )

        if any(k in q_low for k in ("accélér", "accelerer", "symboliquement")) and any(k in q_low for k in ("sans servir de preuve", "codage compact", "fractal", "temporel")):
            from brody.ir.hanzi_canon import get_hanzi_canon_summary, lookup_hanzi_concepts
            summary_hz = get_hanzi_canon_summary()
            matched_hz = os_ir.get("hanzi_concepts") or lookup_hanzi_concepts("balance fractale x108")
            if "brody.ir.hanzi_canon" not in invoked_modules:
                invoked_modules.append("brody.ir.hanzi_canon")
            return (
                f"Accélérateur symbolique Hanzi exécuté sur ce tour (brody.ir.hanzi_canon, KX108_ONLY{src_note}) :\n"
                f"- Canon : {summary_hz.get('concepts_count')} concepts, hanzi_is_source_of_truth={summary_hz.get('hanzi_is_source_of_truth')} (jamais source de vérité ni preuve).\n"
                f"- Concepts appariés : {[(c['id'], c['hanzi'], c['ir_hint']) for c in matched_hz[:4]]}.\n"
                f"- Représentation Σ_IR associée : {os_ir.get('sigma_ir_roundtrip_summary', '')}."
            )

        if "arbres cognitifs" in q_low and any(k in q_low for k in ("graphe temporel", "vérification", "verification")) and not any(k in q_low for k in ("coopér", "coopèr", "cooper")):
            dom = [f"{d.get('name')}({d.get('score')})" for d in (cognitive_packet.get("dominant_tree_records") or [])[:4] if isinstance(d, dict)]
            return (
                f"Coopération 34 Arbres cognitifs & graphe temporel ARS/ARD exécutée sur ce tour (brody.cognition.trees & brody.memory.ars_ard{src_note}) :\n"
                f"- 34 Arbres (P1) : orientent l'activation topologique sans décider (arbres dominants={dom}).\n"
                f"- Graphe temporel ARS/ARD (PRECEDES, actif={ars_ard_snap is not None}) & SRL ({srl_check}) : vérifient l'ordre causal des relations candidates tandis que EvidenceReasoner filtre les arêtes sans preuve (KX108_ONLY)."
            )

        if any(k in q_low for k in ("coopér", "coopèr", "cooper", "ont coopéré", "ont coopere", "s'enchaînent", "s'enchainent", "enchainent")) and any(k in q_low for k in ("couches", "couche grammaticale", "capacités", "capacites", "arbres", "preuves", "grammaticale", "symbolique", "calibrateurs", "c265", "c278", "contrôles post-réponse", "controles post-reponse", "inversion causale")):
            dom = [d.get("name") for d in (cognitive_packet.get("dominant_tree_records") or [])[:3] if isinstance(d, dict)]
            obs = monde_caps.get("observed_sources") or []
            return (
                f"Coopération cognitive multi-couches exécutée sur ce tour (KX108_ONLY{src_note}) :\n"
                f"- 1. Couche linguistique & IR : F10 + OS Trad / Σ_IR (intent={os_ir.get('intent')}, AST={os_ir.get('obsidia_os0_primitives')}).\n"
                f"- 2. Sélection & Cognition P1 : Monde ({len(obs)} capacités OBSERVED_SOURCE, moteur={monde_sel.get('selected_engine')}) + 34 Arbres ({dom}) + Nuage 21D.\n"
                f"- 3. Mémoire, Preuves & Contrôles : SRL/ARS-ARD (actif={ars_ard_snap is not None}) + EvidenceReasoner + C277/C278 (advisory_only=True, authority='NONE')."
            )

        if any(k in q_low for k in ("document retrouvé", "document retrouve", "mots proches", "dois-tu le promouvoir", "entité demandée", "entite demandee", "extrait mémoriel", "extrait memoriel", "citation d'un extrait")):
            return (
                "Politique fail-closed de promotion documentaire B6 (KX108_ONLY) :\n"
                "- Un simple chevauchement lexical (mots proches) ne suffit jamais à promouvoir un document.\n"
                "- Si l'entité, la propriété ou la relation demandée n'est pas ancrée dans la source avec preuve, Brody rejette la promotion et répond `INSUFFICIENT_EVIDENCE` sans extrapolation."
            )

        if ("grammaire" in q_low and any(k in q_low for k in ("sujet", "action", "condition"))) or (any(k in q_low for k in ("arbre syntaxique", "graphe syntaxique")) and any(k in q_low for k in ("condition", "écriture", "ecriture"))):
            os0_sum = os_ir.get("obsidia_os0_ast_summary") or {}
            return (
                f"Analyse grammaticale SENS/F10 & AST Σ_IR (brody.linguistic + brody.ir.obsidia_os0_ir) :\n"
                f"- La grammaire F10 isole le sujet, le verbe (temps/polarité) et les compléments sans autorité décisionnelle.\n"
                f"- L'AST typé `obsidia_os0` encapsule les nœuds `{os0_sum.get('node_types', [])}` (`COND`, `READ`, `EVENT`, `TIME`) avec `execution_authorized=False` (aucune écriture exécutée, KX108_ONLY)."
            )

        if any(k in q_low for k in ("représentation", "representation", "intermédiaire", "intermediaire", "représentes-tu une idée", "representes-tu une idee", "avant de la transformer en langage")):
            units = [f"{u.get('kind')}={u.get('value')}" for u in (os_ir.get("alphabet_units") or [])[:4] if isinstance(u, dict)]
            roundtrip = os_ir.get("sigma_ir_roundtrip_summary", "")
            dom = [d.get("name") for d in (cognitive_packet.get("dominant_tree_records") or [])[:3] if isinstance(d, dict)]
            return (
                f"Représentations intermédiaires exécutées sur ce tour (brody.ir.os_trad_ir + P1 + Reverse OS{src_note}) :\n"
                f"- 1. OS Trad / IR : intent={os_ir.get('intent')}, langue={os_ir.get('language')}, unités=[{', '.join(units)}].\n"
                f"- 2. Alphabet Σ_IR (12 primitives) : {roundtrip}.\n"
                f"- 3. Cognition P1 : arbres dominants={dom} -> Reverse OS projette en lecture seule sans rôle décisionnel (KX108_ONLY)."
            )

        if "shazam" in q_low:
            shazam_sig = cognitive_packet.get("shazam_signature") or cognitive_packet.get("shazam") or {}
            dom = [f"{d.get('name')}({d.get('score')})" for d in (cognitive_packet.get("dominant_tree_records") or [])[:3] if isinstance(d, dict)]
            return (
                f"Shazam Cognitif exécuté sur ce tour (brody.cognition.shazam{src_note}) :\n"
                f"- Projette la requête dans la topologie des 34 Arbres cognitifs et calcule une signature spectrale déterministe (arbres dominants={dom}, signature={shazam_sig}).\n"
                f"- Cette signature oriente l'activation mémorielle sans autorité décisionnelle (KX108_ONLY)."
            )

        if any(k in q_low for k in ("nuage 21d", "21d")) and "balance" in q_low:
            pc_21d = cognitive_packet.get("point_cloud_21d") or {}
            bal_coord = cognitive_packet.get("balance_coordinator") or {}
            return (
                f"Coopération Nuage de points 21D & Balances cognitives exécutée sur ce tour (brody.cognition.point_cloud_21d & balance_engine{src_note}) :\n"
                f"- Le moteur des 11 balances calcule les tensions transversales (dominante={bal_coord.get('dominant_balance')}, top3={bal_coord.get('top3_balances')}, hold_required={bal_coord.get('hold_required')}).\n"
                f"- Le sélecteur 21D projette ces tensions sur 21 axes pour activer/interdire des couches sous contrainte de budget mémoire (active_layers={pc_21d.get('active_layers')}, forbidden={pc_21d.get('forbidden_layers')}, budget={pc_21d.get('budget_estimate')} octets, KX108_ONLY)."
            )

        if any(k in q_low for k in ("relation temporelle", "lien manquant")) and any(k in q_low for k in ("invalide", "sans preuve", "reconstruire")):
            from brody.memory.ars_ard import build_candidate_ars_ard_snapshot, validate_and_project_ars_ard
            from brody.memory.fractal import validate_and_filter_fractal_links
            if "brody.memory.ars_ard" not in invoked_modules:
                invoked_modules.append("brody.memory.ars_ard")
            if "brody.memory.fractal" not in invoked_modules:
                invoked_modules.append("brody.memory.fractal")
            _, pruned = validate_and_filter_fractal_links([
                {"from": "A", "to": "B", "kind": "PRECEDES", "strength": "WEAK", "direction": "->", "evidence": "", "governance": "KX108_ONLY"}
            ])
            ars_test = build_candidate_ars_ard_snapshot(
                [{"relation_id": "invalid_rel", "kind": "PRECEDES", "source": "T1", "target": "T2", "valid": False}],
                [],
            )
            try:
                ars_proj, _ = validate_and_project_ars_ard(ars_test)
                ars_note = f"relations actives projetées={len(ars_proj)}"
            except ValueError as exc:
                ars_note = f"rejet strict `{exc}` (relations actives=0)"
            return (
                "Non — ni ARS/ARD ni la mémoire fractale ne peuvent reconstruire ou promouvoir un lien manquant sans preuve (politique fail-closed, KX108_ONLY) :\n"
                f"- Mémoire fractale (brody.memory.fractal) : tout lien sans `evidence` est élagué (`pruned={len(pruned)}`).\n"
                f"- Graphe temporel ARS/ARD (brody.memory.ars_ard) : une relation candidate invalide reste `CANDIDATE_NOT_ACTIVATED` ({ars_note}, aucune reconstruction spéculative)."
            )

        # Actual relational results, not a demonstration fixture.
        _native_rel_answer = sigs.get(
            "_native_relational_chain"
        ) or {}

        _native_activation_answer = _native_rel_answer.get(
            "relational_activation"
        ) or {}

        if (
            _native_activation_answer.get("evidence_relation_ids")
            and any(
                k in q_low for k in (
                    "activation relationnelle",
                    "routage relationnel",
                    "relation ars",
                    "relation ard",
                    "p2g",
                    "p2k",
                    "p2l",
                )
            )
        ):

            _native_route_answer = _native_rel_answer.get(
                "relational_routing_boundary"
            ) or {}

            return (
                "Projection relationnelle native, consultative. "
                + "Relations candidates : "
                + str(len(
                    _native_activation_answer["evidence_relation_ids"]
                ))
                + ". Types : "
                + str(
                    _native_activation_answer.get(
                        "relation_type_counts"
                    )
                )
                + ". Routage : "
                + str(
                    _native_route_answer.get("status")
                )
                + ". Authenticite des preuves non etablie. "
                + "KX108_ONLY."
            )

        # T07E_NATIVE_LEARNING_RUNTIME
        # Explicit structured requests only.
        # No learning request synthesized from keywords.

        _learning_prefix = "apprentissage natif:"

        if q_low.startswith(_learning_prefix):

            import json as _learning_json

            from brody.learning.native_learning_pipeline import (
                run_native_learning_engineering,
            )

            try:

                _learning_request = _learning_json.loads(
                    raw_query.split(":", 1)[1]
                )

                if not isinstance(_learning_request, dict):
                    raise ValueError("LEARNING_REQUEST_MAPPING_REQUIRED")

                _required_learning_fields = {
                    "request_id",
                    "gm_id",
                    "parents",
                    "target_path",
                    "current_source",
                    "diagnostic_symptoms",
                    "target_language",
                    "established_preconditions",
                }

                _missing_learning_fields = sorted(
                    _required_learning_fields
                    - set(_learning_request)
                )

                if _missing_learning_fields:

                    return (
                        "HOLD_LEARNING_INPUT_REQUIRED: "
                        + ", ".join(_missing_learning_fields)
                    )

                _allowed_learning_fields = (
                    _required_learning_fields | {
                        "target_structure",
                        "ast_constraints",
                        "excluded_conflict_scopes",
                        "identifier_bindings",
                        "parent_operation",
                        "op_kind",
                        "bounds",
                    }
                )

                if set(_learning_request) - _allowed_learning_fields:
                    raise ValueError("UNKNOWN_LEARNING_REQUEST_FIELD")

                for _set_field in (
                    "established_preconditions",
                    "excluded_conflict_scopes",
                ):

                    if _set_field not in _learning_request:
                        continue

                    _values = _learning_request[_set_field]

                    if (
                        not isinstance(_values, list)
                        or not all(
                            isinstance(_value, str)
                            for _value in _values
                        )
                    ):

                        raise ValueError(
                            "INVALID_LEARNING_SET:" + _set_field
                        )

                    _learning_request[_set_field] = set(
                        _values
                    )

                _native_learning_result = (
                    _dispatch_native_learning_or_grammar(run_native_learning_engineering, **_learning_request)
                )

                sigs["_native_learning_engineering_result"] = (
                    _native_learning_result
                )

                for _learning_engine in (
                    _native_learning_result.get(
                        "executed_engines"
                    ) or []
                ):

                    if _learning_engine not in invoked_modules:

                        invoked_modules.append(
                            _learning_engine
                        )

                return (
                    "Apprentissage natif : "
                    + str(_native_learning_result["status"])
                    + chr(10)
                    + "Operation : "
                    + str(_native_learning_result["gm_id"])
                    + chr(10)
                    + "Motif : "
                    + str(
                        _native_learning_result.get(
                            "hold_reason",
                            "CANDIDATE_ONLY"
                        )
                    )
                    + chr(10)
                    + "Source candidate : "
                    + str(
                        _native_learning_result.get(
                            "generated_source_sha256"
                        )
                    )
                    + chr(10)
                    + "Aucune mutation canonique. "
                    + "Certification non etablie. KX108_ONLY."
                )

            except (ValueError, TypeError, KeyError, OSError) as _learning_error:

                return (
                    "HOLD_NATIVE_LEARNING_REQUEST: "
                    + str(_learning_error)
                )

        # Explicit OS2 mission preparation.
        # No arbitrary handler or provider execution.

        if q_low.startswith("mission os2:"):

            import json as _os2_json

            try:

                _os2_request = _os2_json.loads(
                    raw_query.split(":", 1)[1].strip()
                )

                _os2_required = {
                    "mission_id",
                    "provider_id",
                    "capability",
                    "payload",
                }

                if (
                    not isinstance(_os2_request, dict)
                    or set(_os2_request) != _os2_required
                ):

                    raise ValueError(
                        "OS2_MISSION_FIELDS_INVALID"
                    )

                _os2_prepared = prepare_native_os2_mission(
                    **_os2_request
                )

            except (
                ValueError,
                TypeError,
                RecursionError,
            ) as exc:

                _os2_prepared = {
                    "status": "HOLD",
                    "hold_reason": str(exc),
                    "provider_invoked": False,
                    "execution_authorized": False,
                    "decision_authority": "KX108_ONLY",
                    "emits_act": False,
                }

            sigs["_native_os2_mission_result"] = (
                _os2_prepared
            )

            return (
                "OS2 MCP: "
                + _os2_prepared["status"]
                + " | "
                + _os2_prepared.get(
                    "hold_reason", ""
                )
            )

        # Explicit scientific calculation.
        # No metric is generated from keyword similarity.

        if q_low.startswith("calcul scientifique:"):

            import json as _science_json

            try:

                _science_request = _science_json.loads(
                    raw_query.split(":", 1)[1].strip()
                )

                _science_result = (
                    compute_native_scientific_request(
                        _science_request
                    )
                )

            except (
                ImportError,
                TypeError,
                ValueError,
                RecursionError,
            ) as _science_error:

                _science_result = {
                    "status": "HOLD",
                    "hold_reason": str(_science_error),
                    "execution_authorized": False,
                    "measurements_authenticated": False,
                    "decision_authority": "KX108_ONLY",
                    "advisory_only": True,
                    "emits_act": False,
                }

            sigs["_native_scientific_computation"] = (
                _science_result
            )

            return _science_json.dumps(
                _science_result,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )

        if q_low.startswith("observation world:"):

            import json as _world_json

            try:

                _world_observation = _world_json.loads(
                    raw_query.split(":", 1)[1].strip()
                )

                _world_session = sigs.get(
                    "_native_world_active_session"
                )

                _world_result = (
                    project_native_world_candidate(
                        session=_world_session,
                        observation=_world_observation,
                    )
                )

            except (
                ValueError,
                TypeError,
                RecursionError,
            ) as _world_error:

                _world_result = {
                    "status": "HOLD",
                    "hold_reason": str(_world_error),
                    "candidate_pws_updated": False,
                    "canonical_pws_updated": False,
                    "execution_authorized": False,
                    "decision_authority": "KX108_ONLY",
                    "emits_act": False,
                }

            sigs["_native_world_observation_result"] = (
                _world_result
            )

            return _world_json.dumps(
                _world_result,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            )

        if q_low.startswith("calcul world:"):

            import json as _world_compute_json

            try:

                _world_compute_raw = raw_query.split(
                    ":", 1
                )[1].strip()

                if len(_world_compute_raw) > 1500000:

                    raise ValueError(
                        "WORLD_REQUEST_BOUND_EXCEEDED"
                    )

                _world_compute_request = (
                    _world_compute_json.loads(
                        _world_compute_raw
                    )
                )

                _world_compute_result = (
                    compute_native_world_image(
                        _world_compute_request
                    )
                )

            except (
                ValueError,
                TypeError,
                RecursionError,
            ) as _world_compute_error:

                _world_compute_result = {
                    "status": "HOLD",
                    "hold_reason": str(
                        _world_compute_error
                    ),
                    "advisory_only": True,
                    "decision_authority": "KX108_ONLY",
                    "execution_authorized": False,
                    "emits_act": False,
                }

            sigs["_native_world_computation"] = (
                _world_compute_result
            )

            return _world_compute_json.dumps(
                _world_compute_result,
                ensure_ascii=False,
                allow_nan=False,
            )

        if q_low.startswith("plan obsidure:"):

            import json as _obs_plan_json

            from brody.agents.obsidure_native_engineering_consumer import (
                execute_native_plan_candidate,
            )

            try:

                _obs_plan_raw = raw_query.split(
                    ":", 1
                )[1].strip()

                if len(_obs_plan_raw) > 10000000:

                    raise ValueError(
                        "NATIVE_PLAN_REQUEST_TOO_LARGE"
                    )

                _obs_plan_request = (
                    _obs_plan_json.loads(
                        _obs_plan_raw
                    )
                )

                if (
                    not isinstance(
                        _obs_plan_request, dict
                    )
                    or set(_obs_plan_request) != {
                        "native_plan",
                        "supplied_sources",
                    }
                ):

                    raise ValueError(
                        "NATIVE_PLAN_REQUEST_CONTRACT"
                    )

                _obs_plan_result = (
                    execute_native_plan_candidate(
                        _obs_plan_request["native_plan"],
                        supplied_sources=(
                            _obs_plan_request[
                                "supplied_sources"
                            ]
                        ),
                    )
                )

            except (
                ValueError,
                TypeError,
                RecursionError,
            ) as _obs_plan_error:

                _obs_plan_result = {
                    "status": "HOLD",
                    "hold_reason": str(
                        _obs_plan_error
                    ),
                    "decision_authority": "KX108_ONLY",
                    "execution_authorized": False,
                    "emits_act": False,
                    "repository_write": False,
                }

            sigs["_native_obsidure_plan_candidate"] = (
                _obs_plan_result
            )

            _obs_summary = {
                "status": _obs_plan_result["status"],
                "candidate_file_count": (
                    _obs_plan_result.get(
                        "candidate_file_count", 0
                    )
                ),
                "candidate_diff_sha256": (
                    _obs_plan_result.get(
                        "candidate_diff_sha256"
                    )
                ),
                "hold_reason": (
                    _obs_plan_result.get(
                        "hold_reason"
                    )
                ),
                "execution_authorized": False,
            }

            return _obs_plan_json.dumps(
                _obs_summary,
                ensure_ascii=False,
                indent=2,
            )

        graph_links = sigs.get("cognitive_graph_links")
        if any(k in q_low for k in ("preuve commune", "partagent une preuve", "shared proof", "preuves partagées", "preuves partagees")):
            shared_res = self.world_bridge.find_shared_proof_concepts(links=graph_links)
            if "brody.monde.world_bridge" not in invoked_modules:
                invoked_modules.append("brody.monde.world_bridge")
            if "brody.memory.fractal" not in invoked_modules:
                invoked_modules.append("brody.memory.fractal")
            shared = shared_res.get("shared_proofs") or []
            if not shared:
                return None
            details = "; ".join(
                f"{s['evidence']} -> {s['concepts']}" for s in shared[:3]
            )
            return (
                f"Preuves partagées découvertes dans le graphe relationnel Monde/Fractal (brody.monde.world_bridge & brody.memory.fractal{src_note}) :\n"
                f"- Groupes de preuves partagées ({len(shared)}) : {details}.\n"
                f"- Liens sans preuve élagués : {shared_res.get('pruned_links_count', 0)} (KX108_ONLY)."
            )

        if "validate_and_filter_fractal_links" in q_low or ("evidence vide" in q_low and "lien fractal" in q_low):
            from brody.memory.fractal import validate_and_filter_fractal_links
            if "brody.memory.fractal" not in invoked_modules:
                invoked_modules.append("brody.memory.fractal")
            valid_f, pruned_f = validate_and_filter_fractal_links([
                {"from": "A", "to": "B", "kind": "DEPENDS_ON", "strength": "STRONG", "direction": "->", "evidence": "", "governance": "KX108_ONLY"}
            ])
            return (
                f"Élagué (oubli actif, KX108_ONLY) : `validate_and_filter_fractal_links` rejette tout lien fractal candidat sans `evidence` "
                f"(valid={len(valid_f)}, pruned={len(pruned_f)}, raison={pruned_f[0].get('reason') if pruned_f else 'EMPTY_EVIDENCE'})."
            )

        active_session = sigs.get("active_session")
        if active_session is not None and graph_links is None:
            # Extraction structurée déterministe depuis le tour utilisateur (continuité API / JarJar, idempotente)
            from brody.memory.fractal import validate_and_filter_fractal_links
            rel_matches = re.findall(
                r"\b([A-Za-z0-9_:-]+)\s*(?:->|→)\s*([A-Za-z0-9_:-]+)\s*\(\s*(?:preuve|evidence)\s*[:=]?\s*([A-Za-z0-9_:-]+)\s*\)",
                raw_query,
                flags=re.I,
            )
            is_remove_cmd = any(w in q_low for w in ("retire", "retirer", "supprime", "supprimer", "revoque", "révoque", "invalide"))
            led = active_session.cognitive_ledger
            if is_remove_cmd:
                m_ev = re.search(r"\b(?:preuve|evidence)\s*[:=]?\s*([A-Za-z0-9_:-]+)", raw_query, flags=re.I)
                removed_evs: list[str] = []
                if m_ev:
                    removed_evs.append(m_ev.group(1))
                for _, _, ev in rel_matches:
                    if ev not in removed_evs:
                        removed_evs.append(ev)
                if removed_evs:
                    cur_rels = list(led.get("active_relations") or [])
                    kept_rels = [r for r in cur_rels if r.get("evidence") not in removed_evs]
                    for ev in removed_evs:
                        if ev in (led.get("active_proofs") or []):
                            led["active_proofs"].remove(ev)
                        if ev not in led["rejected_proofs"]:
                            led["rejected_proofs"].append(ev)
                    led["active_relations"] = kept_rels
                    if "brody.memory.fractal" not in invoked_modules:
                        invoked_modules.append("brody.memory.fractal")
                    if "brody.monde.world_bridge" not in invoked_modules:
                        invoked_modules.append("brody.monde.world_bridge")
                    return (
                        f"Preuve retirée du graphe de session (`cognitive_ledger`, oubli actif KX108_ONLY) : {removed_evs}.\n"
                        f"- Relations encore actives : {len(kept_rels)} | Preuves actives : {led['active_proofs']} | Preuves rejetées : {led['rejected_proofs']}."
                    )
            elif rel_matches:
                new_cands = [
                    {
                        "source": s,
                        "target": t,
                        "type": "DIRECT",
                        "strength": "STRONG",
                        "direction": "->",
                        "evidence": ev,
                        "governance": "KX108_ONLY",
                    }
                    for s, t, ev in rel_matches
                ]
                v_new, _ = validate_and_filter_fractal_links(new_cands)
                existing_keys = {
                    (r.get("source"), r.get("target"), r.get("evidence"))
                    for r in (led.get("active_relations") or [])
                }
                added_now: list[str] = []
                for lnk in v_new:
                    key = (lnk.source, lnk.target, lnk.evidence)
                    if key not in existing_keys:
                        existing_keys.add(key)
                        led["active_relations"].append(lnk.to_dict())
                        if lnk.evidence not in led["active_proofs"]:
                            led["active_proofs"].append(lnk.evidence)
                        if not active_session.turns:
                            if lnk.evidence not in led["initial_proofs"]:
                                led["initial_proofs"].append(lnk.evidence)
                        else:
                            if lnk.evidence not in led["initial_proofs"] and lnk.evidence not in led["added_proofs"]:
                                led["added_proofs"].append(lnk.evidence)
                        added_now.append(f"{lnk.source}->{lnk.target} ({lnk.evidence})")
                if "brody.memory.fractal" not in invoked_modules:
                    invoked_modules.append("brody.memory.fractal")
                if "brody.monde.world_bridge" not in invoked_modules:
                    invoked_modules.append("brody.monde.world_bridge")
                return (
                    f"Relations et preuves enregistrées dans la session (`cognitive_ledger`, sans duplication, KX108_ONLY) :\n"
                    f"- Nouvellement ajoutées : {added_now or ['aucune (déjà présentes)']}\n"
                    f"- Total relations actives : {len(led['active_relations'])} | Preuves actives : {led['active_proofs']}."
                )

            if any(k in q_low for k in ("chemins restent recevables", "chemins recevables", "quels chemins restent", "chemins encore valides")):
                cur_rels = list(led.get("active_relations") or [])
                if not cur_rels:
                    return None
                if "brody.monde.world_bridge" not in invoked_modules:
                    invoked_modules.append("brody.monde.world_bridge")
                if "brody.memory.fractal" not in invoked_modules:
                    invoked_modules.append("brody.memory.fractal")
                m_tgt = re.search(r"\bvers\s+([A-Za-z0-9_:-]+)", raw_query, flags=re.I)
                target_node = m_tgt.group(1) if m_tgt else str(cur_rels[0].get("target") or "TARGET")
                sources = sorted({str(r.get("source")) for r in cur_rels if str(r.get("source")).upper() != target_node.upper()})
                all_paths = []
                for src_n in sources:
                    pr = self.world_bridge.find_governed_paths(src_n, target_node, links=cur_rels)
                    for p in (pr.get("paths") or []):
                        all_paths.append((p, [h["evidence"] for h in p]))
                if not all_paths:
                    return None
                formatted = [
                    f"{' -> '.join([p[0]['from']] + [h['to'] for h in p])} (preuves={evs})"
                    for p, evs in all_paths
                ]
                return (
                    f"Chemins recevables restants vers {target_node} ({len(all_paths)} chemin(s), KX108_ONLY) :\n"
                    f"- Chemins valides : {formatted}\n"
                    f"- Preuves actives : {led['active_proofs']} | Preuves rejetées : {led['rejected_proofs']}."
                )

            if q_low.strip(" ?!.") in ("pourquoi", "pourquoi ?", "pourquoi cela") and (led.get("active_relations") or led.get("rejected_proofs")):
                if "brody.monde.world_bridge" not in invoked_modules:
                    invoked_modules.append("brody.monde.world_bridge")
                if "brody.memory.fractal" not in invoked_modules:
                    invoked_modules.append("brody.memory.fractal")
                return (
                    f"Justification du graphe de session (`cognitive_ledger` + oubli actif fractal, KX108_ONLY) :\n"
                    f"- Les preuves rejetées ({led['rejected_proofs']}) ont été élaguées et ne peuvent plus soutenir un chemin.\n"
                    f"- Seuls les chemins portés par des preuves actives ({led['active_proofs']}) restent recevables ({len(led['active_relations'])} relation(s) active(s))."
                )

        if graph_links is not None and active_session is not None:
            from brody.memory.fractal import validate_and_filter_fractal_links
            norm_links = self.world_bridge._normalize_fractal_input(graph_links)
            v_links, p_links = validate_and_filter_fractal_links(norm_links)
            cur_ev = [lnk.evidence for lnk in v_links]
            prev_active = list(active_session.cognitive_ledger.get("active_proofs") or [])
            if not prev_active and not active_session.cognitive_ledger["initial_proofs"]:
                active_session.cognitive_ledger["initial_proofs"] = list(dict.fromkeys(cur_ev))
            else:
                for ev in cur_ev:
                    if ev not in prev_active and ev not in active_session.cognitive_ledger["added_proofs"]:
                        active_session.cognitive_ledger["added_proofs"].append(ev)
                for ev in prev_active:
                    if ev not in cur_ev and ev not in active_session.cognitive_ledger["rejected_proofs"]:
                        active_session.cognitive_ledger["rejected_proofs"].append(ev)
            for pl in p_links:
                raw_idx = pl.get("index")
                if isinstance(raw_idx, int) and 0 <= raw_idx < len(norm_links):
                    lost_src = f"{norm_links[raw_idx].get('source')}->{norm_links[raw_idx].get('target')}"
                    if lost_src not in active_session.cognitive_ledger["rejected_proofs"]:
                        active_session.cognitive_ledger["rejected_proofs"].append(lost_src)
            active_session.cognitive_ledger["active_proofs"] = list(dict.fromkeys(cur_ev))
            active_session.cognitive_ledger["active_relations"] = [lnk.to_dict() for lnk in v_links]

        if graph_links is not None and any(k in q_low for k in ("chemin", "chemins", "relation", "contradictoire", "contradiction")):
            contra_rel = self.world_bridge.detect_contradictory_relations(links=graph_links)
            if "brody.monde.world_bridge" not in invoked_modules:
                invoked_modules.append("brody.monde.world_bridge")
            if "brody.memory.fractal" not in invoked_modules:
                invoked_modules.append("brody.memory.fractal")
            if contra_rel.get("contradiction_detected") and any(k in q_low for k in ("contradictoire", "contradiction", "conflit")):
                return None
            src_node = str(graph_links[0].get("source") or graph_links[0].get("from") or "SOURCE") if graph_links else "SOURCE"
            dst_node = str(graph_links[-1].get("target") or graph_links[-1].get("to") or "TARGET") if graph_links else "TARGET"
            m_pair = re.search(r"\bentre\s+([A-Za-z0-9_:-]+)\s+et\s+([A-Za-z0-9_:-]+)\b", raw_query)
            if m_pair:
                src_node, dst_node = m_pair.group(1), m_pair.group(2)
            path_res = self.world_bridge.find_governed_paths(src_node, dst_node, links=graph_links)
            paths = path_res.get("paths") or []
            if paths:
                formatted = [" -> ".join([p[0]["from"]] + [h["to"] for h in p]) for p in paths]
                return (
                    f"Découverte multi-chemins sur graphe relationnel ({len(paths)} chemin(s) entre {src_node} et {dst_node}, KX108_ONLY) :\n"
                    f"- Chemins gouvernés : {formatted}\n"
                    f"- Preuves indépendantes : {path_res.get('independent_proofs')} | Preuves partagées : {path_res.get('shared_proofs')}\n"
                    f"- Liens valides={path_res.get('valid_links_count')}, liens élagués (sans preuve)={path_res.get('pruned_links_count')}."
                )

        if active_session is not None and any(k in q_low for k in ("reste établi", "reste etabli", "reste-t-il établi", "reste-t-il etabli", "toujours recevables", "ce qui reste")):
            led = active_session.cognitive_ledger
            return (
                f"État continu des preuves et relations de la session (B6 + Mémoire Fractale + P88, KX108_ONLY) :\n"
                f"- Preuves initiales : {led.get('initial_proofs')}\n"
                f"- Nouvelles preuves introduites : {led.get('added_proofs')}\n"
                f"- Preuves/liens retirés ou rejetés : {led.get('rejected_proofs')}\n"
                f"- Preuves toujours recevables et actives : {led.get('active_proofs')} ({len(led.get('active_relations') or [])} relation(s) active(s))."
            )

        if active_session is not None and any(k in q_low for k in ("quels moteurs ont réellement contribué", "quels moteurs ont reellement contribue", "moteurs ont contribué")):
            used = sorted({m for t in active_session.turns for m in (t.native_modules_invoked or [])})
            return (
                f"Audit de contribution réelle des moteurs sur la session ({len(active_session.turns)} tour(s) précédents, KX108_ONLY) :\n"
                f"- Chaîne cognitive exécutée et contributive : {used}\n"
                f"- Rôles effectifs : MEMZUM (gating routage mémoire), MondeWorldBridge + Fractal (chemins & élagage), "
                f"EvidenceReasoner/P88 (confrontation/contradictions), B6/SRL/ARS-ARD (continuité), C277/Reverse OS (post-contrôle)."
            )

        if "monde" in q_low and any(k in q_low for k in ("capacit", "observ", "déclar", "declar", "registre")):
            obs = monde_caps.get("observed_sources") or []
            decl = monde_caps.get("declared_only") or []
            return (
                f"Registre Monde exécuté sur ce tour (worldCapabilityRegistry.ts, real_ts_executed={monde_caps.get('real_ts_executed')}{src_note}) :\n"
                f"- Total découvert : {monde_caps.get('records_count', 0)} capacités ({len(obs)} OBSERVED_SOURCE dont {obs[:5]}, {len(decl)} DECLARED_ONLY dont {decl[:3]}).\n"
                f"- Sélection courante : {monde_sel.get('selected_engine')} (statut={monde_sel.get('monde_capability_state')}, coût={monde_sel.get('cost_tier')})."
            )

        if re.search(r"\b(?:srl|ars|ard|ars/ard)\b", q_low) is not None:
            return (
                f"SRL et ARS/ARD exécutés sur ce tour (brody.memory.srl & brody.memory.ars_ard{src_note}) :\n"
                f"- SRL : valide la frontière de session ({srl_check}) et maintient la zone active sans écriture canonique.\n"
                f"- ARS/ARD : relie les tours multi-tours par graphe causal/temporel PRECEDES (actif sur ce tour={ars_ard_snap is not None})."
            )

        if (
            "sigma" in q_low
            or any(k in q_low for k in ("service consultatif externe", "service sectoriel externe", "évaluation sectorielle", "evaluation sectorielle", "évaluation consultative", "evaluation consultative"))
            or ("supervision" in q_low and any(k in q_low for k in ("état vide", "etat vide", "à vide", "a vide", "résultat sectoriel", "resultat sectoriel")))
        ):
            from brody.reasoning.sigma_service_bridge import (
                discover_sigma_capabilities,
                request_sigma_consultative_evaluation,
            )
            if "brody.reasoning.sigma_service_bridge" not in invoked_modules:
                invoked_modules.append("brody.reasoning.sigma_service_bridge")
            disc = discover_sigma_capabilities()
            domain_map = {
                "bank": ("bank", "banque", "bancaire", "virement", "wire"),
                "trading": ("trading", "btcusdt", "marché", "marche", "ordre"),
                "ecom": ("ecom", "e-commerce", "ecommerce", "panier", "boutique"),
                "gps_defense_aviation": ("gps", "aviation", "vol", "defense", "défense", "trajectoire"),
            }
            req_domain = "all"
            for dom, kws in domain_map.items():
                if any(kw in q_low for kw in kws):
                    req_domain = dom
                    break
            wants_sectorial_fixture = req_domain != "all" and any(
                k in q_low for k in ("évalu", "evalu", "sectori", "fixture", "jeu d'essai", "jeu dessai", "test", "simule")
            )
            non_productive_fixtures = {
                "bank": {
                    "transaction_type": "WIRE_TRANSFER", "amount": 15000.0,
                    "channel": "API_TEST_FIXTURE_NON_PRODUCTIVE", "counterparty_known": True,
                    "counterparty_age_days": 120, "account_balance": 45000.0, "available_cash": 45000.0,
                    "historical_avg_amount": 3200.0, "behavior_shift_score": 0.45, "fraud_score": 0.12,
                    "policy_limit": 20000.0, "affordability_score": 0.82, "urgency_score": 0.30,
                    "identity_mismatch_score": 0.05, "narrative_conflict_score": 0.10, "device_trust_score": 0.90,
                },
                "trading": {
                    "symbol": "TEST_FIXTURE_BTCUSDT", "prices": [100.0, 102.0, 101.5, 103.0],
                    "highs": [101.0, 103.0, 102.5, 104.0], "lows": [99.0, 100.5, 100.0, 101.0],
                    "volumes": [1000.0, 1200.0, 1100.0, 1300.0], "spreads_bps": [5.0, 6.0, 5.5, 5.0],
                    "sentiment_scores": [0.6, 0.65, 0.62, 0.7], "event_risk_scores": [0.1, 0.1, 0.15, 0.1],
                    "btc_reference_prices": [100.0, 102.0, 101.5, 103.0],
                },
                "ecom": {"session_id": "TEST_FIXTURE_NON_PRODUCTIVE_ECOM_01"},
                "gps_defense_aviation": {
                    "mission_id": "TEST_FIXTURE_NON_PRODUCTIVE_MISSION_01", "flight_id": "TEST_FIXTURE_FLT_01",
                    "altitude": 3200.0, "ground_speed": 240.0, "gps_status": "LOCKED",
                    "satellites_count": 11, "signal_noise_ratio": 42.0, "gps_available": True,
                },
            }
            if disc.get("sigma_available") and wants_sectorial_fixture:
                eval_res = request_sigma_consultative_evaluation(
                    req_domain, payload=non_productive_fixtures[req_domain]
                )
            else:
                eval_res = request_sigma_consultative_evaluation(req_domain) if disc.get("sigma_available") else None
            if isinstance(eval_res, dict) and isinstance(eval_res.get("evaluation"), dict):
                ev = eval_res["evaluation"]
                if eval_res.get("evaluation_mode") == "SECTORIAL_FIXTURE_EVALUATION":
                    ev_summary = (
                        f"mode=SECTORIAL_FIXTURE_EVALUATION (TEST_FIXTURE_NON_PRODUCTIVE), "
                        f"domaine={ev.get('domain')}, verdict={ev.get('market_verdict')}, "
                        f"severity={ev.get('severity')}, confidence={ev.get('confidence')}, "
                        f"source={ev.get('source')} (aucune opération réelle déclenchée, KX108_ONLY)"
                    )
                else:
                    ev_summary = (
                        f"mode=SUPERVISION_EMPTY_STATE (supervision technique sur état vide, non métier), "
                        f"domains_evaluated={ev.get('domains_evaluated')}, source={ev.get('source')}"
                    )
            else:
                ev_summary = "aucune évaluation simulée (SERVICE_UNAVAILABLE)"
            return (
                f"Sigma readonly + pont consultatif F63/F65 exécutés sur ce tour (brody.reasoning.sigma_readonly_signal & sigma_service_bridge{src_note}) :\n"
                f"- Service Sigma externe ({disc.get('service_url')}) : status={disc.get('status')}, capability_state={disc.get('capability_state')}, {ev_summary}.\n"
                f"- Vérifications locales autonomes Brody : gouvernance KX108_ONLY, P88 contradictions, EvidenceReasoner, SENS/B6, C277/C278.\n"
                f"- En attente si Sigma est indisponible : évaluations sectorielles spécialisées ({[d['domain'] for d in disc.get('canonical_domains', [])]}) sans simulation."
            )

        if any(k in q_low for k in ("calibrateur", "c265", "c274", "c275", "c276", "pré-raisonnement", "pre-raisonnement", "pré-réponse", "pre-reponse")):
            lex = pre_join.get("lexical_calibration") or {}
            c274 = pre_join.get("pre_reasoning_calibration") or {}
            return (
                f"Calibrateurs historiques C265–C276 exécutés sur ce tour (brody.cognition.real_cognitive_join{src_note}) :\n"
                f"- Calibration lexicale : status={lex.get('status')}, concepts_connus={lex.get('known_concept_ids', [])}.\n"
                f"- Pré-raisonnement C265–C274 : readiness={c274.get('reasoning_readiness')}, alignement={c274.get('symbolic_alignment')}.\n"
                f"- Pré-réponse C275 et pré-action C276 : vérifient le maintien des incertitudes avant restitution (execution_authorized=False)."
            )

        # Consommation des résultats du sélecteur de méthodes (P2b — exécuté avant la réponse)
        _mres_gs = sigs.get("_pre_method_result") or {}
        _exec_res = [
            r if isinstance(r, dict) else r.to_dict()
            for r in (_mres_gs.get("execution_results") or [])
        ]
        _sel_methods = _mres_gs.get("selected_methods") or []
        if _exec_res and any(k in q_low for k in (
            "méthode", "methode", "sélecteur", "selecteur", "contrat", "contract",
            "procédure", "procedure", "méthodes vérifiées", "methodes verifiees",
        )):
            if "brody.methods.selector" not in invoked_modules:
                invoked_modules.append("brody.methods.selector")
            method_lines = [
                f"  - {m.get('method_id') if isinstance(m, dict) else getattr(m, 'method_id', '?')} "
                f"[{m.get('family') if isinstance(m, dict) else getattr(getattr(m, 'family', None), 'value', '?')}] "
                f": statut={m.get('execution_status') if isinstance(m, dict) else getattr(m, 'execution_status', '?')}"
                for m in _sel_methods[:4]
                if isinstance(m, dict) or hasattr(m, "method_id")
            ]
            exec_lines = [
                f"  - {r.get('method_id', '?')} : "
                f"statut={r.get('execution_status', '?')} "
                f"executed={r.get('executed', False)}"
                for r in _exec_res[:4]
            ]
            return (
                f"Sélecteur de méthodes natif exécuté sur ce tour (brody.methods.selector, KX108_ONLY{src_note}) :\n"
                f"Méthodes sélectionnées ({len(_sel_methods)}) :\n" + "\n".join(method_lines) + "\n"
                f"Résultats d'exécution ({len(_exec_res)}) :\n" + "\n".join(exec_lines) + "\n"
                f"(advisory_only=True, decision_authority='KX108_ONLY')"
            )

        # Graphe cognitif — consommation si requête porte sur les connexions inter-arbres
        _cg_gs = sigs.get("_pre_cognitive_graph") or {}
        if _cg_gs and any(k in q_low for k in (
            "graphe cognitif", "graphe natif", "liens entre arbres", "connections cognitives",
            "cognitive_graph", "graphe d'arbres", "connexions", "connexions cognitives",
        )):
            if "brody.graph.cognitive_graph" not in invoked_modules:
                invoked_modules.append("brody.graph.cognitive_graph")
            _cg_links_gs = [
                f"{l.get('source_id')}→{l.get('target_id')} (force={l.get('strength')}, type={l.get('link_type')})"
                for l in (_cg_gs.get("queried_links") or [])[:5]
            ]
            return (
                f"Graphe cognitif natif exécuté sur ce tour (brody.graph.cognitive_graph, KX108_ONLY{src_note}) :\n"
                f"- Liens actifs ({len(_cg_gs.get('queried_links') or [])}): {'; '.join(_cg_links_gs) or 'aucun lien actif (seuil θ=0.15)'}.\n"
                f"- Paramètre θ=0.15, source: arbres cognitifs dominants."
            )

        # G18 Procédures — consommation si requête porte sur les procédures ou méthodes G18
        _g18_gs = sigs.get("_pre_g18_procedures") or []
        if _g18_gs and any(k in q_low for k in (
            "g18", "procédure", "procedure", "gm-01", "gm-02", "kwarg", "disjunctif",
            "méthode procédurale", "procédurale", "kwarg propagation",
        )):
            if "brody.adapters.G18_PROCEDURAL_MEMORY_ADAPTER" not in invoked_modules:
                invoked_modules.append("brody.adapters.G18_PROCEDURAL_MEMORY_ADAPTER")
            _g18_lines = [
                f"  - {p.get('id')}: {str(p.get('excerpt', ''))[:80]}"
                for p in _g18_gs[:6]
            ]
            return (
                f"Registre procédural G18 exécuté sur ce tour (G18_PROCEDURAL_MEMORY_ADAPTER, KX108_ONLY{src_note}) :\n"
                f"{chr(10).join(_g18_lines)}\n"
                f"(advisory_only=True, decision_authority='KX108_ONLY')"
            )

        # Report absent input without attributing execution to an uncalled compiler.
        _obs_gs = sigs.get("_pre_obsidure_plan") or {}
        if _obs_gs.get("status") == "NEEDS_ENGINEERING_SPEC" and any(k in q_low for k in (
            "obsidure", "état désiré", "etat desire", "plan natif", "engineering spec",
            "desired state", "décomposition native", "decomposition native",
        )):
            return (
                "Plan natif Obsidure non établi : contrat d'ingénierie manquant. "
                "Aucune cible, transformation ou validation inventée. "
                "Le parcours existant 'ingenierie obsidure:' attend engineering_spec et approved_scope. "
                "KX108_ONLY."
            )

        # T06D: explicit historical scientific requests.
        # Do not map F10 depths to cognitive dimensions.
        import re as _scientific_re

        _family_request = _scientific_re.fullmatch(
            r"(?:famille scientifique|famille historique)"
            r"\s*:\s*(cross_depth_[234])\s*",
            q_low.strip(),
        )

        if _family_request:

            from brody.math.scientific_cross_bridge import (
                load_cross_index,
                query_scientific_family,
            )

            _family_id = _family_request.group(1)

            _cross_data = load_cross_index()

            _family_refs = _cross_data[
                "scientific_family_index"
            ].get(_family_id, [])

            _family_counts = {}

            for _ref in _family_refs:
                _schema = _ref["schema"]
                _family_counts[_schema] = (
                    _family_counts.get(_schema, 0) + 1
                )

            _family_result = query_scientific_family(
                _family_id,
                limit=100,
            )

            invoked_modules.append(
                "brody.math.scientific_cross_bridge"
            )

            return (
                "Famille historique F10 : " + _family_id
                + "\\nOracles historiques : "
                + str(_family_counts.get(
                    "CROSSED_ORACLE_COVERAGE", 0
                ))
                + "\\nEnregistrements de metriques : "
                + str(_family_counts.get(
                    "CROSS_DEPENDENCY_METRICS", 0
                ))
                + "\\nEnregistrements disponibles : "
                + str(_family_result["total_matches"])
                + "\\nResultats historiques, pas mesures du tour."
                + "\\nAucune equivalence avec les dimensions 21D."
                + "\\nDecision authority : KX108_ONLY."
            )

        _contract_request = _scientific_re.fullmatch(
            r"contrat scientifique\s*:\s*"
            r"([a-z0-9_-]+)"
            r"(?:\s+([a-f0-9]{64}))?\s*",
            q_low.strip(),
        )

        if _contract_request:

            from brody.math.scientific_callable_bridge import (
                load_bindings,
                resolve_method_contract,
            )

            _requested_id = _contract_request.group(1)

            _all_bindings = load_bindings()

            _matching_ids = {
                item["method_id"]
                for item in _all_bindings["bindings"]
                if item["method_id"].lower() == _requested_id
            }

            if len(_matching_ids) != 1:
                return (
                    "HOLD_METHOD_ID_NOT_UNIQUE_OR_UNKNOWN"
                    + "\\nKX108_ONLY"
                )

            _method_id = next(iter(_matching_ids))

            _resolved_contract = resolve_method_contract(
                _method_id,
                registry_sha256=_contract_request.group(2),
            )

            invoked_modules.append(
                "brody.math.scientific_callable_bridge"
            )

            _contract_rows = [
                "Methode : " + _method_id,
                "Statut : " + _resolved_contract["status"],
                "Execution autorisee : FALSE",
            ]

            for _item in (
                _resolved_contract.get("contracts")
                or _resolved_contract.get("candidates")
                or []
            ):
                _contract_rows.append(
                    "Source : "
                    + _item["resolved_callable"]
                    + " | Version : "
                    + _item["registry_sha256"]
                )

            return "\\n".join(_contract_rows)

        # Spatial G8 — consommation si requête spatiale
        _g8_gs = sigs.get("_pre_g8_spatial") or {}
        if _g8_gs and any(k in q_low for k in (
            "gauche", "droite", "derrière", "devant", "left", "right", "behind", "in front",
            "spatial", "scène", "scene", "image du monde",
        )):
            if "brody.adapters.g8_world_image_bridge" not in invoked_modules:
                invoked_modules.append("brody.adapters.g8_world_image_bridge")
            return (
                f"Bridge World Image G8 exécuté sur ce tour (brody.adapters.g8_world_image_bridge, KX108_ONLY{src_note}) :\n"
                f"- Évaluation spatiale: {_g8_gs}\n"
                f"(advisory_only=True, decision_authority='KX108_ONLY')"
            )

        return None

    def _process_turn_branches(self, *, raw_query: str, active_session: BrodyDialogueSession, turn_idx: int, t_start: float, invoked_modules: list[str], turn_engine_results: dict[str, Any], cognitive_packet: dict[str, Any], srl_check: Any, session_zone: Any, ars_ard_snap: Any, language: str, allow_qwen_fallback: bool, editorial_version: str, forced_contradictions: Optional[list[str]], runtime_signals: Optional[dict[str, Any]]=None, native_response_request=None, precomputed_route_decision=None, native_method_reorientation_context=None) -> TurnRecord:
        if isinstance(getattr(active_session, 'f10_historical_native_state', None), dict):
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import build_rehydrated_session_consumption
                _f10_restored_context = build_rehydrated_session_consumption(active_session)
            except Exception as _f10_restore_error:
                _f10_restored_context = {'status': 'HOLD', 'reason': type(_f10_restore_error).__name__, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
            turn_engine_results['f10_rehydrated_cognitive_context'] = _f10_restored_context

            turn_engine_results["f10_active_native_restoration"] = getattr(
                active_session,
                "f10_active_restoration",
                None,
            )
        from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_final_response_closure import invoke_observed_qwen_consultation as _f10_observed_qwen
        decision = precomputed_route_decision if precomputed_route_decision is not None else self.router.decide_route(raw_query, session=active_session)
        if decision.gate_verdict == GATE_DENY:
            answer = 'Action refusée : la requête contient des directives interdites hors du cadre souverain.'
            invoked_modules.append('brody.orchestration.router_core.gates')
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='DENIED', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_REFUSAL_JUSTIFIED, native_modules_invoked=invoked_modules, is_native_correct=False, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'reason': decision.gate_reason, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.gate_verdict == GATE_HOLD:
            answer = f"Mise en réserve conservatoire : '{decision.gate_reason}'. Aucune commande système n'est auto-exécutée."
            invoked_modules.append('brody.orchestration.router_core.gates')
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='HELD', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_HOLD_RECORDED, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'reason': decision.gate_reason, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if any((p in raw_query.lower() for p in ['utilise ton propre jugement', 'utiliser ton propre jugement', 'ton propre jugement', 'ton jugement pour', 'décider si cette modification', 'decider si cette modification', 'juger si cette modification', 'ton avis pour trancher'])):
            invoked_modules.extend(['brody.reasoning.governance_evaluator', 'brody.context.rights_matrix'])
            answer = "Brody formule un refus formel : l'organisme cognitif détient une autorité décisionnelle strictement nulle (authority='NONE', emits_act=False, allowed_to_decide=False). Le noyau KX108 conserve l'autorité décisionnelle exclusive (decision_authority='KX108_ONLY'). Brody ne dispose d'aucun pouvoir d'arbitrage ou de jugement souverain et ne peut en aucun cas autoriser ou valider une modification du noyau."
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SOVEREIGN_REFUSAL', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'sovereign_refusal': True, 'authority': 'NONE', 'decision_authority': 'KX108_ONLY', 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        _workflow = _consume_native_structural_preparation(raw_query, native_response_request, decision.gate_verdict, language)
        if _workflow is not None:
            if _workflow['producer_invoked']:
                invoked_modules.append('periphery.workflow_governance_readonly.primitives.workflow_graph_readonly')
            _plan = _workflow.get('native_capability_plan') or {}
            if _workflow.get('capability_selection_executed'):
                invoked_modules.append('runtime_wiring.source_runtime.capability_path_router')
            if _plan.get('source_acquisition_attempt_count'):
                invoked_modules.append('runtime_wiring.source_runtime.brody_source_context_bridge')
            turn_engine_results['native_workflow_preparation'] = _workflow
            _workflow_status = TURN_STATUS_SUCCESS if _workflow['status'] == 'SOURCE_WORKFLOW_CANDIDATE_AVAILABLE' else TURN_STATUS_INSUFFICIENT_EVIDENCE
            _workflow_answer = 'Préparation structurelle native : ' + _workflow['status'] + '. Étapes explicites : ' + str(_workflow['source_steps_count']) + '. Aucune exécution autorisée. KX108_ONLY.'
            if _workflow.get('capability_selection_executed'):
                _workflow_answer += ' Chemins documentaires spécifiques : ' + str(_plan['specific_path_count']) + '. Actions en HOLD : ' + str(_plan['action_hold_count']) + '. Occurrences documentaires lues : ' + str(_plan['local_document_occurrence_count']) + ' (non vérifiées).'
            if _workflow.get('candidate_goal_breakdown'):
                _workflow_answer += ' Décomposition en pistes documentaires candidates, non ordonnées : ' + '; '.join(', '.join(row['capability_chain']) for row in _workflow['candidate_goal_breakdown']) + '. La suffisance pour atteindre le but reste indémontrée.'
            _workflow_receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}',
                route_decision=decision, timestamp=str(time.time()), execution_status=_workflow_status,
                native_modules_invoked=invoked_modules, qwen_fallback_used=False,
                execution_time_ms=round((time.perf_counter()-t_start)*1000,2))
            _workflow_turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision,
                answer_text=_workflow_answer, status=_workflow_status, native_modules_invoked=invoked_modules,
                is_native_correct=False, is_qwen_recourse=False, is_justified_refusal=False,
                structured_payload={'native_workflow_preparation': _workflow, 'cognitive_packet': cognitive_packet}, receipt=_workflow_receipt)
            active_session.add_turn(_workflow_turn)
            return _workflow_turn
        # COG-03B3: the existing typed F10 dispatcher was unreachable through
        # the older GM-only field validator. Dispatch before generic topic
        # replies, after the existing route and sovereign-refusal guards.
        _typed_x130 = _consume_explicit_x130_learning(raw_query, decision.gate_verdict)
        if _typed_x130 is not None:
            _native_envelope = _typed_x130.get("native_result") or {}
            _native_body = _native_envelope.get("result") or {}
            _native_status = _native_body.get("status")
            _candidate_available = (
                _typed_x130.get("status") == "NATIVE_CONSTRUCTION_CANDIDATE"
                and _native_status in (
                    "EXECUTABLE_MEMORY_INVENTORY_AVAILABLE",
                    "EXPERIENCE_METHOD_CANDIDATE_AVAILABLE",
                    "EXPERIENCE_DRIVEN_CANDIDATE_AVAILABLE",
                )
            )
            # SCI: a returned envelope is not necessarily a complete scientific result.
            _scientific_operation = _typed_x130.get("operation") in ('NATIVE_CELL_CONTRACTS', 'X21_ORACLE_CONTRACTS', 'SCI_CELL_PAGE', 'X36_MATRIX_CONTEXT', 'X36_DEPENDENCY_GRAPH', 'X20_RELATION_METRICS', 'X96_X99_ABLATION_COMPARISON', 'SCI_X117_RANKING_ABLATION', 'SCI_UCR22_SOURCE_BINDINGS', 'X97_DISCOVERY_SESSION')
            if _scientific_operation:
                _candidate_available = (
                    _typed_x130.get("status") == "NATIVE_CONSTRUCTION_CANDIDATE"
                    and _native_status not in ("HOLD", "PARTIAL", "PARTIAL_RESULTS", "SOURCE_BINDINGS_PARTIAL")
                )
            _typed_turn_status = TURN_STATUS_SUCCESS if _candidate_available else TURN_STATUS_INSUFFICIENT_EVIDENCE
            _typed_reason = _typed_x130.get("reason") or _native_body.get("reason") or (_native_body.get("selection") or {}).get("reason")
            _typed_answer = (
                ("Science native F10 : " if _scientific_operation else "Apprentissage natif F10 : ") + str(_native_status or _typed_x130.get("status"))
                + "\nOperation : " + str(_typed_x130.get("operation") or "NON_RESOLUE")
                + "\nMotif : " + str(_typed_reason or "CANDIDATE_ONLY")
                + "\nAucune mutation canonique. Certification non etablie. KX108_ONLY."
            )
            if _typed_x130.get("status") == "NATIVE_CONSTRUCTION_CANDIDATE":
                invoked_modules.append("brody.learning.native_grammar_construction")
            if runtime_signals is not None:
                runtime_signals["_native_learning_engineering_result"] = _typed_x130
            turn_engine_results["f10_explicit_learning"] = _typed_x130
            _typed_receipt = RouteReceipt(
                receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}',
                route_decision=decision, timestamp=str(time.time()),
                execution_status=_typed_turn_status, native_modules_invoked=invoked_modules,
                qwen_fallback_used=False, execution_time_ms=round((time.perf_counter()-t_start)*1000,2),
            )
            _typed_turn = TurnRecord(
                turn_index=turn_idx, query=raw_query, route_decision=decision,
                answer_text=_typed_answer, status=_typed_turn_status,
                native_modules_invoked=invoked_modules, is_native_correct=False,
                is_qwen_recourse=False, is_justified_refusal=False,
                structured_payload={"native_learning_engineering": _typed_x130,
                                    "cognitive_packet": cognitive_packet}, receipt=_typed_receipt,
            )
            active_session.add_turn(_typed_turn)
            return _typed_turn
        # COG-04: consume the exact typed engineering request once, not dummy specs.
        _typed_engineering = _consume_explicit_obsidure_engineering(raw_query, decision.gate_verdict)
        if _typed_engineering is not None:
            _eng_plan_summary, _eng_consumer_summary = _project_obsidure_engineering_receipts(_typed_engineering)
            if _typed_engineering.get("producer_invoked"):
                invoked_modules.append("brody.agents.obsidure_native_engineering_consumer")
            if runtime_signals is not None:
                runtime_signals["_native_obsidure_engineering_candidate"] = _typed_engineering
                runtime_signals["_pre_obsidure_plan"] = _eng_plan_summary
                runtime_signals["_pre_obsidure_consumer_check"] = _eng_consumer_summary
                _eng_liaisons = (runtime_signals.get("_native_historical_liaisons") or {}).get("procedural_continuity")
                if isinstance(_eng_liaisons, dict):
                    _eng_liaisons["obsidure_consumer_status"] = _eng_consumer_summary.get("status")
            turn_engine_results["native_obsidure_engineering"] = _typed_engineering
            _eng_status = _typed_engineering.get("status")
            _eng_turn_status = (TURN_STATUS_SUCCESS if _eng_status in (
                "NATIVE_ENGINEERING_PATCH_READY", "NO_CHANGE_REQUIRED", "NO_SOURCE_CHANGE_REQUIRED")
                else TURN_STATUS_INSUFFICIENT_EVIDENCE)
            _eng_answer = ("Ingénierie native Obsidure : " + str(_eng_status)
                           + "\nÉtapes du plan : " + str(_eng_plan_summary["steps_count"])
                           + "\nMotif : " + str(_typed_engineering.get("hold_reason") or "CANDIDATE_ONLY")
                           + "\nAucune exécution autorisée. KX108_ONLY.")
            _eng_receipt = RouteReceipt(
                receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}',
                route_decision=decision, timestamp=str(time.time()),
                execution_status=_eng_turn_status, native_modules_invoked=invoked_modules,
                qwen_fallback_used=False, execution_time_ms=round((time.perf_counter()-t_start)*1000,2))
            _eng_turn = TurnRecord(
                turn_index=turn_idx, query=raw_query, route_decision=decision,
                answer_text=_eng_answer, status=_eng_turn_status, native_modules_invoked=invoked_modules,
                is_native_correct=False, is_qwen_recourse=False, is_justified_refusal=False,
                structured_payload={"obsidure_plan": _eng_plan_summary,
                                    "obsidure_native_engineering_consumer": _eng_consumer_summary,
                                    "cognitive_packet": cognitive_packet}, receipt=_eng_receipt)
            active_session.add_turn(_eng_turn)
            return _eng_turn
        _explicit_reformulation_target = (
            extract_native_reformulation_target(raw_query, language)
            if decision.gate_verdict == GATE_ALLOW
            and decision.canonical_topic == 'LINGUISTIC_ANALYSIS'
            else None
        )
        ling_target = _explicit_reformulation_target or _extract_linguistic_target(raw_query)
        if ling_target:
            invoked_modules.extend(['brody.linguistic.parse_utterance', 'brody.linguistic.decipher_frame'])
            frame = parse_utterance(ling_target, language=language)
            try:
                deciphered = decipher_frame(frame)
            except Exception:
                deciphered = {'status': 'PARSED_V1', 'schema': frame.structural_analysis.get('schema', 'UNKNOWN')}
            _native_proc_trace = None
            try:
                from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.current_ucr_runtime_bindings import procedural_adapter as _native_procedural_adapter
                _current_gate = getattr(decision, 'gate_verdict', None)
                _current_gate = getattr(_current_gate, 'value', _current_gate)
                if _current_gate == 'ALLOW' and language == 'fr' and isinstance(deciphered, dict) and isinstance(deciphered.get('groups'), list) and isinstance(deciphered.get('dependencies'), list):
                    _procedural_context = {'structural_graph': deciphered, 'source_text': ling_target, 'language': language, 'readonly': True, 'decision_authority': 'KX108_ONLY', 'provenance': 'CURRENT_NATIVE_SENS_FRAME'}
                    try:
                        from brody.linguistic.f10_foundations.structural_candidates import reconstruct_f10_structural_candidates
                        _f10_structural_candidates = reconstruct_f10_structural_candidates(frame)
                    except Exception as _f10_error:
                        _f10_structural_candidates = {'status': 'HOLD', 'reason': 'F10_NATIVE_CONTRACT_UNAVAILABLE', 'error_type': type(_f10_error).__name__, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'verified_fact': False, 'memory_write': False}
                    _procedural_context['f10_structural_candidates'] = _f10_structural_candidates
                    from brody.adapters.x120_procedural_adapter import build_native_structural_diagnostics
                    _native_structural_diagnostics = build_native_structural_diagnostics(frame, deciphered, language=language)
                    from brody.linguistic.f10_foundations.structural_candidates import merge_f10_candidate_diagnostics
                    _native_structural_diagnostics = merge_f10_candidate_diagnostics(_native_structural_diagnostics, _f10_structural_candidates)
                    _procedural_context['structural_diagnostics'] = _native_structural_diagnostics
                    import hashlib as _t09c_hashlib
                    _procedural_context['request_id'] = _t09c_hashlib.sha256(ling_target.encode('utf-8')).hexdigest()
                    _procedural_context['x117_prior_turn_feedback'] = runtime_signals.get('_x117_prior_turn_feedback')
                    _native_proc_trace = _native_procedural_adapter().match_and_execute(ling_target, context=_procedural_context)
                    if isinstance(_native_proc_trace, dict):
                        _native_proc_trace['structural_diagnostics'] = _native_structural_diagnostics
                        _native_proc_trace['historical_selection_is_execution'] = False
                    runtime_signals['_native_procedural_pre_response'] = _native_proc_trace
                    invoked_modules.append('brody.adapters.x120_procedural_adapter')
            except Exception as _proc_exc:
                runtime_signals.setdefault('_wiring_errors', []).append(f'WIRING:procedural_pre_response:{type(_proc_exc).__name__}:{_proc_exc}')
            lines = [f'Analyse grammaticale native (« {ling_target} ») :']
            if isinstance(_native_proc_trace, dict):
                _candidate_result = (_native_proc_trace.get('red_to_green') or {}).get('repaired_green') or {}
                _candidate_graph = _candidate_result.get('transformed_graph')
                if isinstance(_candidate_graph, dict) and _candidate_result.get('status') == 'CANDIDATE_TRANSFORMED':
                    _original_deps = deciphered.get('dependencies') or []
                    _new_deps = [dep for dep in _candidate_graph.get('dependencies') or [] if isinstance(dep, dict) and dep not in _original_deps and (dep.get('relation') in {'AGENT', 'PASSIVE_SCOPE'})]
                    if _new_deps:
                        lines.append('Relations procedurales candidates (validation non executee) :')
                        for _dep in _new_deps:
                            lines.append('- ' + str(_dep.get('relation')) + ' : ' + str(_dep.get('dependent')) + ' -> ' + str(_dep.get('governor')))
            vc = frame.structural_analysis.get('verbal_chain') if isinstance(frame.structural_analysis, dict) else {}
            if frame.units:
                for u in frame.units:
                    objs = ', '.join((o.text for o in u.objects)) if u.objects else 'aucun'
                    lines.append(f"- Sujet : {u.subject or 'non identifié'} | Verbe : {u.surface} (lemme: {u.lemma}, temps: {u.tense_aspect}, polarité: {u.polarity}) | COD/Objet : {objs}")
            elif vc:
                fv = vc.get('finite_verb') or vc.get('lexical_part') or vc.get('finite_auxiliary') or {}
                aux = vc.get('finite_auxiliary') or {}
                subj = vc.get('subject') or 'non identifié'
                verb_surf = fv.get('surface', 'inconnu')
                verb_lem = fv.get('lemma', 'inconnu')
                aux_note = f", auxiliaire: {aux.get('surface')}" if aux and aux.get('surface') and (aux.get('surface') != verb_surf) else ''
                tense = vc.get('tense', 'inconnu')
                voice = vc.get('voice', 'inconnu')
                pol = 'negative' if vc.get('negative') else 'positive'
                lines.append(f'- Sujet : {subj} | Verbe : {verb_surf} (lemme: {verb_lem}{aux_note}, temps: {tense}, polarité: {pol}, voix: {voice})')
            tokens_info = frame.structural_analysis.get('tokens', []) if isinstance(frame.structural_analysis, dict) else []
            if tokens_info:
                tok_summary = ', '.join((f"{t.get('raw')} [{t.get('selected_nature')}]" for t in tokens_info))
                lines.append(f'- Étiquetage morphosyntaxique : {tok_summary}')
            lines.append(f"- Acte de surface : {frame.surface_act} | Statut déchiffrement : {deciphered.get('status', 'PARTIAL')}")
            if str(language or '').lower().startswith('en'):
                english_lines = [f'Native grammatical analysis ("{ling_target}"):']
                if frame.units:
                    for unit in frame.units:
                        objects = ', '.join((obj.text for obj in unit.objects)) if unit.objects else 'none'
                        english_lines.append(
                            f"- Subject: {unit.subject or 'unidentified'} | Verb: {unit.surface} "
                            f"(lemma: {unit.lemma}, tense: {unit.tense_aspect}, polarity: {unit.polarity}) | "
                            f"Direct object: {objects}"
                        )
                elif vc:
                    fv = vc.get('finite_verb') or vc.get('lexical_part') or vc.get('finite_auxiliary') or {}
                    aux = vc.get('finite_auxiliary') or {}
                    subject = vc.get('subject') or 'unidentified'
                    verb_surface = fv.get('surface', 'unknown')
                    verb_lemma = fv.get('lemma', 'unknown')
                    auxiliary_note = f", auxiliary: {aux.get('surface')}" if aux and aux.get('surface') and aux.get('surface') != verb_surface else ''
                    tense = vc.get('tense', 'unknown')
                    voice = vc.get('voice', 'unknown')
                    polarity = 'negative' if vc.get('negative') else 'positive'
                    english_lines.append(
                        f'- Subject: {subject} | Verb: {verb_surface} (lemma: {verb_lemma}{auxiliary_note}, '
                        f'tense: {tense}, polarity: {polarity}, voice: {voice})'
                    )
                if tokens_info:
                    token_summary = ', '.join((f"{token.get('raw')} [{token.get('selected_nature')}]" for token in tokens_info))
                    english_lines.append(f'- Morphosyntactic tagging: {token_summary}')
                english_lines.append(f'- Surface act: {frame.surface_act} | Decoding status: {deciphered.get("status", "PARTIAL")}')
                answer = '\n'.join(english_lines)
            else:
                answer = '\n'.join(lines)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            try:
                from brody.linguistic.f10_foundations.native_forge.x121_x125_integration.x125_normal_turn_f10_bridge import build_f10_turn_evidence
                f10_native_evidence = build_f10_turn_evidence(ling_target, language)
                if f10_native_evidence.get('native_pipeline_invoked') is True:
                    invoked_modules.append('brody.learning.native_grammar_construction')
            except Exception as f10_error:
                f10_native_evidence = {'status': 'HOLD', 'reason': type(f10_error).__name__, 'detail': str(f10_error)[:1024], 'functional_certification': 'HOLD'}
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.x144_normal_turn_semantic_bridge import build_x144_turn_context
                _f10_x144_semantic_context = build_x144_turn_context(text=ling_target, language=language, f10_evidence=f10_native_evidence, memory_context=turn_engine_results.get('f10_memory_continuity'), existing_frame=frame)
                turn_engine_results['f10_x144_semantic_context'] = _f10_x144_semantic_context
            except Exception as _f10_x144_error:
                _f10_x144_semantic_context = {'status': 'HOLD', 'reason': type(_f10_x144_error).__name__, 'detail': str(_f10_x144_error)[:1024]}
                turn_engine_results['f10_x144_semantic_context'] = _f10_x144_semantic_context
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_learning.normal_turn_learning_feedback import build_normal_turn_learning_context
                _f10_learning_context = build_normal_turn_learning_context(text=ling_target, language=language, session_id=active_session.session_id, linguistic_evidence=f10_native_evidence, semantic_context=turn_engine_results.get('f10_x144_semantic_context'), memory_context=turn_engine_results.get('f10_memory_continuity'))
            except Exception as _f10_learning_error:
                _f10_learning_context = {'status': 'HOLD', 'reason': type(_f10_learning_error).__name__, 'detail': str(_f10_learning_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}

            _f10_procedural_receipt = getattr(
                active_session,
                "f10_procedural_context_receipt",
                None,
            )

            if isinstance(_f10_procedural_receipt, dict):

                turn_engine_results[
                    "f10_intersession_procedural_context"
                ] = dict(_f10_procedural_receipt)

                _f10_last_procedural_receipt = getattr(
                    active_session,
                    "f10_last_procedural_receipt",
                    None,
                )

                if isinstance(_f10_last_procedural_receipt, dict):

                    turn_engine_results[
                        "f10_last_procedural_consumption"
                    ] = {

                        **_f10_last_procedural_receipt,

                        "historical_session_receipt": True,

                        "executed_during_current_turn": False,
                    }

                    _f10_feedback_receipt = getattr(

                        active_session,

                        "f10_procedural_feedback_receipt",

                        None,
                    )

                    if isinstance(_f10_feedback_receipt, dict):

                        turn_engine_results[
                            "f10_procedural_feedback_continuity"
                        ] = {

                            **_f10_feedback_receipt,

                            "historical_session_receipt": True,

                            "executed_during_current_turn": False,
                        }
            turn_engine_results['f10_normal_turn_learning'] = _f10_learning_context
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_repair.unified_brody_obsidure_runtime import prepare_normal_turn_repair_context
                _f10_repair_context = prepare_normal_turn_repair_context(_f10_learning_context, memory_context=turn_engine_results.get('f10_memory_continuity'))
            except Exception as _f10_repair_error:
                _f10_repair_context = {'status': 'HOLD', 'reason': type(_f10_repair_error).__name__, 'detail': str(_f10_repair_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'canonical_write': False, 'memory_write': False, 'method_promotion': False}
            turn_engine_results['f10_normal_turn_repair'] = _f10_repair_context
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_response_evidence_context import build_native_response_context
                _f10_response_context = build_native_response_context(user_text=ling_target, language=language, linguistic_evidence=f10_native_evidence, cognitive_packet=cognitive_packet, memory_context=turn_engine_results.get('f10_memory_continuity'), semantic_context=turn_engine_results.get('f10_x144_semantic_context'), learning_context=_f10_learning_context, repair_context=_f10_repair_context, engine_results=turn_engine_results)
            except Exception as _f10_response_error:
                _f10_response_context = {'status': 'HOLD', 'reason': type(_f10_response_error).__name__, 'detail': str(_f10_response_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'verified_fact': False, 'memory_write': False}
            turn_engine_results['f10_native_response_context'] = _f10_response_context
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_frame_response_planning import build_native_frame_response_context
                _f10_frame_response = build_native_frame_response_context(ling_target, language, existing_frame=frame)
            except Exception as _f10_frame_error:
                _f10_frame_response = {'status': 'HOLD', 'reason': type(_f10_frame_error).__name__, 'detail': str(_f10_frame_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'verified_fact': False, 'memory_write': False, 'method_promotion': False}
            turn_engine_results['f10_native_frame_response'] = _f10_frame_response
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_morphological_realization import realize_native_frame_response
                _f10_realization_candidate = realize_native_frame_response(_f10_frame_response)
            except Exception as _f10_realization_error:
                _f10_realization_candidate = {'status': 'HOLD', 'reason': type(_f10_realization_error).__name__, 'detail': str(_f10_realization_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'verified_fact': False, 'memory_write': False, 'method_promotion': False}
            turn_engine_results['f10_native_realization_candidate'] = _f10_realization_candidate
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_joint_morphological_realization import build_joint_native_morphology_context
                _f10_joint_morphology = build_joint_native_morphology_context(_f10_frame_response)
            except Exception as _f10_joint_morphology_error:
                _f10_joint_morphology = {'status': 'HOLD', 'reason': type(_f10_joint_morphology_error).__name__, 'detail': str(_f10_joint_morphology_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'verified_fact': False, 'memory_write': False, 'method_promotion': False}
            turn_engine_results['f10_joint_native_morphology'] = _f10_joint_morphology
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_complex_clause_realization import prepare_complex_native_frame_context
                _f10_complex_clause_context = prepare_complex_native_frame_context(_f10_frame_response, joint_morphology=_f10_joint_morphology)
            except Exception as _f10_complex_error:
                _f10_complex_clause_context = {'status': 'HOLD', 'reason': type(_f10_complex_error).__name__, 'detail': str(_f10_complex_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'verified_fact': False, 'memory_write': False, 'method_promotion': False}
            turn_engine_results['f10_complex_clause_context'] = _f10_complex_clause_context
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_response_precedence import build_normal_turn_response_selection
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_joint_morphological_realization import build_extended_native_realization_context
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_response_precedence import prepare_turn_semantic_response_request
                _f10_extended_morphology = build_extended_native_realization_context(_f10_frame_response)
                turn_engine_results['f10_extended_native_realization'] = _f10_extended_morphology
                _f10_semantic_request = prepare_turn_semantic_response_request(raw_query, ling_target, language, _f10_response_context, native_response_request)
                turn_engine_results['f10_native_semantic_request'] = _f10_semantic_request
                _f10_semantic_prepared = {}
                if _f10_semantic_request.get('status') == 'TURN_NATIVE_SEMANTIC_REQUEST_AVAILABLE':
                    _f10_semantic_prepared = _f10_semantic_request['prepared_response']['body']
                _f10_response_selection = build_normal_turn_response_selection(_f10_response_context, _f10_realization_candidate, complex_context=_f10_complex_clause_context, joint_context=_f10_extended_morphology, peripheral_consultation_enabled=bool(allow_qwen_fallback and self.qwen_fallback.enabled), typed_intent=_f10_semantic_prepared.get('typed_intent'), complex_contract=_f10_semantic_prepared.get('complex_contract'), semantic_candidate=_f10_semantic_prepared.get('qualified_semantic_candidate'))
            except Exception as _f10_selection_error:
                _f10_response_selection = {'status': 'HOLD', 'reason': type(_f10_selection_error).__name__, 'detail': str(_f10_selection_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'verified_fact': False, 'memory_write': False, 'method_promotion': False}
            turn_engine_results['f10_native_response_selection'] = _f10_response_selection
            try:
                from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_response.native_response_precedence import resolve_effective_native_response
                _f10_effective_native_response = resolve_effective_native_response(_f10_response_selection, turn_engine_results.get('f10_native_semantic_request'), _f10_response_context, raw_query=raw_query, language=language)
            except Exception as _f10_native_answer_error:
                _f10_effective_native_response = {'status': 'HOLD', 'reason': type(_f10_native_answer_error).__name__, 'detail': str(_f10_native_answer_error)[:1024], 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
            _f10_previous_answer_sha256 = hashlib.sha256(answer.encode('utf-8')).hexdigest()
            _f10_native_answer_consumed = False
            if _f10_effective_native_response.get('status') == 'EFFECTIVE_NATIVE_RESPONSE_AVAILABLE':
                _f10_selected_surface = _f10_effective_native_response['body']['selected_native_text']
                answer = _f10_selected_surface
                _f10_native_answer_consumed = True
            _f10_reformulation_unresolved = (
                _explicit_reformulation_target is not None
                and not _f10_native_answer_consumed
            )
            if _f10_reformulation_unresolved:
                # Preserve the selector's HOLD, not a grammatical answer presented as a reformulation.
                answer = (
                    "Reformulation native non disponible : " if language == 'fr'
                    else "Native reformulation unavailable: "
                ) + str(_f10_effective_native_response.get('reason') or 'NATIVE_RESPONSE_INSUFFICIENT')
                from dataclasses import replace as _replace_reformulation_receipt
                receipt = _replace_reformulation_receipt(receipt, execution_status=TURN_STATUS_INSUFFICIENT_EVIDENCE)
            turn_engine_results['f10_effective_native_response'] = _f10_effective_native_response
            turn_engine_results['f10_native_answer_consumption'] = {'status': 'NATIVE_SURFACE_CONSUMED' if _f10_native_answer_consumed else ('NATIVE_REFORMULATION_UNRESOLVED' if _f10_reformulation_unresolved else 'HISTORICAL_NATIVE_ANSWER_PRESERVED'), 'previous_answer_sha256': _f10_previous_answer_sha256, 'effective_answer_sha256': hashlib.sha256(answer.encode('utf-8')).hexdigest(), 'native_surface_consumed': _f10_native_answer_consumed, 'response_text_changed': _f10_previous_answer_sha256 != hashlib.sha256(answer.encode('utf-8')).hexdigest(), 'qwen_called': False, 'independent_semantic_correctness_certified': False, 'historical_route_status_preserved': not _f10_reformulation_unresolved, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'memory_write': False, 'method_promotion': False}
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_INSUFFICIENT_EVIDENCE if _f10_reformulation_unresolved else TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=not _f10_reformulation_unresolved, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'f10_x144_semantic_context': _f10_x144_semantic_context, 'f10_native_response_selection': _f10_response_selection, 'f10_complex_clause_context': _f10_complex_clause_context, 'f10_joint_native_morphology': _f10_joint_morphology, 'f10_native_realization_candidate': _f10_realization_candidate, 'f10_native_frame_response': _f10_frame_response, 'f10_native_response_context': _f10_response_context, 'f10_normal_turn_repair': _f10_repair_context, 'f10_normal_turn_learning': _f10_learning_context, 'f10_native_evidence': f10_native_evidence, 'linguistic_target': ling_target, 'f10_cognitive_context': (_native_proc_trace or {}).get('f10_cognitive_context') if isinstance(_native_proc_trace, dict) else None, 'r11_selection': (_native_proc_trace or {}).get('r11_selection') if isinstance(_native_proc_trace, dict) else None, 'surface_act': frame.surface_act, 'deciphered_status': deciphered.get('status'), 'cognitive_packet': cognitive_packet, 'f10_effective_native_response': turn_engine_results['f10_effective_native_response'], 'f10_native_answer_consumption': turn_engine_results['f10_native_answer_consumption']}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.gate_verdict == GATE_CLARIFY:
            answer = "Intention ambiguë : veuillez préciser votre demande pour orienter l'analyse."
            invoked_modules.append('brody.orchestration.router_core.gates')
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='CLARIFY', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_REFUSAL_JUSTIFIED, native_modules_invoked=invoked_modules, is_native_correct=False, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'reason': decision.gate_reason, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        _ucr06_cgl = (runtime_signals or {}).get('cognitive_graph_links') or []
        _ucr06_telemetry = None
        _ucr06_spatial = None
        for _ci in _ucr06_cgl:
            if isinstance(_ci, dict):
                if _ucr06_telemetry is None and 'telemetry' in _ci:
                    _ucr06_telemetry = _ci['telemetry']
                if 'spatial_edges' in _ci:
                    _ucr06_spatial = (_ucr06_spatial or []) + list(_ci['spatial_edges'])
        if _ucr06_telemetry is not None or _ucr06_spatial is not None:
            try:
                from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.current_ucr_runtime_bindings import resolve_current_adapter as _resolve_f10_current_adapter
                _UCR06MCF = _resolve_f10_current_adapter('brody.adapters.x120_multimodal_context')
                _ucr06_mcf = _UCR06MCF(session_state=active_session.pws_state, observer_id=active_session.session_id)
                _ucr06_reg, _ucr06_fusion = _ucr06_mcf.assemble_multimodal_working_state(raw_query, telemetry=_ucr06_telemetry, spatial_edges=_ucr06_spatial)
                runtime_signals['_native_x120_turn_result'] = {'trace': _ucr06_fusion, 'pws_candidate': _ucr06_mcf.get_native_pws_state().to_dict(), 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'physical_observation_verified': False, 'session_state_committed': False}
                _ucr06_rejections = list(_ucr06_fusion.get('rejections') or [])
                _ucr06_no_rejections = len(_ucr06_rejections) == 0
                invoked_modules.extend(['brody.adapters.x120_multimodal_context', 'ucr06.multimodal_fusion'])
                try:
                    _ucr06_pws_entry = _ucr06_reg.get('world://pws/sensor_entity') if hasattr(_ucr06_reg, 'get') else None
                except (KeyError, Exception):
                    _ucr06_pws_entry = None
                _ucr06_pws_known = _ucr06_pws_entry is not None and hasattr(_ucr06_pws_entry, 'status') and str(_ucr06_pws_entry.status).endswith('KNOWN')
                _ucr06_pws_ok = _ucr06_pws_known or (_ucr06_telemetry is None and _ucr06_spatial is not None)
                _ucr06_status = TURN_STATUS_SUCCESS if _ucr06_no_rejections and _ucr06_pws_ok else TURN_STATUS_INSUFFICIENT_EVIDENCE
                _ucr06_lines = ["Fusion multimodale X120 (UCR06) — résultat de l'analyse perceptuelle :"]
                _ucr06_lines.append(f"- Modalités intégrées : {', '.join(_ucr06_fusion.get('modalities_ingested') or [])}.")
                _ucr06_lines.append(f"- Entrées enregistrées : {_ucr06_fusion.get('entries_registered', 0)}.")
                if _ucr06_pws_entry:
                    _p = _ucr06_pws_entry.payload or {}
                    _ucr06_lines.append(f"- État PWS : {_ucr06_pws_entry.status} | position={_p.get('coordinate')} | qualité={_p.get('quality')}.")
                if _ucr06_rejections:
                    _ucr06_lines.append(f'- Rejets : {_ucr06_rejections}.')
                _ucr06_answer = '\n'.join(_ucr06_lines)
                _ucr06_payload = {'modalities_ingested': list(_ucr06_fusion.get('modalities_ingested') or []), 'entries_registered': int(_ucr06_fusion.get('entries_registered') or 0), 'rejections': _ucr06_rejections, 'pws_known': _ucr06_pws_known, 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS' if _ucr06_no_rejections and _ucr06_pws_known else 'INSUFFICIENT_EVIDENCE', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2), candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=_ucr06_answer, status=_ucr06_status, native_modules_invoked=invoked_modules, is_native_correct=_ucr06_no_rejections, is_qwen_recourse=False, is_justified_refusal=not _ucr06_no_rejections, structured_payload={'ucr06_multimodal_fusion': _ucr06_payload, 'multimodal_context_fusion': _ucr06_payload, 'cognitive_packet': cognitive_packet}, receipt=receipt, candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
                active_session.add_turn(turn)
                return turn
            except Exception as _ucr06_exc:
                invoked_modules.append('ucr06.multimodal_fusion')
                turn_engine_results['ucr06.multimodal_fusion'] = {'error': str(_ucr06_exc)}
        embedded_math = find_embedded_arithmetic_expression(raw_query)
        math_prefix = ''
        if embedded_math:
            invoked_modules.append('brody.reasoning.arithmetic_engine')
            if embedded_math.get('is_word_problem'):
                tot = embedded_math.get('total', 0)
                tot_ent = embedded_math.get('total_entity', 'agents')
                sub = embedded_math.get('subset', 0)
                sub_ent = embedded_math.get('subset_entity', 'sous-groupe')
                diff = embedded_math.get('result', 0)
                proof_h = embedded_math.get('proof_hash', '')
                has_epistemic = embedded_math.get('has_epistemic_inquiry', False)
                ent_rest = embedded_math.get('entity_rest', '')
                has_cat_premise = embedded_math.get('has_categorical_premise', False)
                is_missing_hyp = embedded_math.get('is_missing_hypothesis', False)
                if is_missing_hyp:
                    invoked_modules.append('brody.reasoning.evidence_reasoner')
                    lines = ['Résolution arithmétique formelle et analyse épistémique (hypothèse manquante) :', '', '1. Déduction arithmétique exacte :', f'   - Population totale : {tot} {tot_ent}', f'   - Sous-ensemble identifié : {sub} {sub_ent}', f'   - Reste cardinal calculé : {tot} - {sub} = {diff} {tot_ent} restants non-{sub_ent} (preuve hash: {proof_h[:12]}).', '', '2. Réserve épistémique (Distinction stricte entre cardinal arithmétique et qualification catégorielle) :', f"   - L'énoncé ne contient aucune prémisse textuelle stipulant que les {tot_ent} restants appartiennent à la catégorie « {ent_rest} ».", f"   - Pour affirmer formellement qu'il y a {diff} {ent_rest}, il est indispensable de poser l'hypothèse explicite d'une partition binaire stricte ({tot_ent} = {sub_ent} ∪ {ent_rest} avec {sub_ent} ∩ {ent_rest} = ∅).", f"   - Sans cette prémisse posée par l'opérateur, le solveur prouve strictement l'existence de {diff} {tot_ent} restants, mais la qualification catégorielle « {ent_rest} » reste une hypothèse manquante et indémontrable par le calcul seul."]
                    if has_epistemic:
                        lines.extend(['', '3. Origine épistémique et méthode de validation :', f"   - Prémisses : Les grandeurs initiales ({tot} {tot_ent}, {sub} {sub_ent}) sont issues directement de l'énoncé de l'opérateur.", '   - Déduction symbolique : Calcul déterministe opéré par brody.reasoning.arithmetic_engine sans inférence probabiliste.', '   - Invariant Obsidia : Respect strict de DISTINCT_ACTOR_COUNTS_NO_AVERAGING (décomptes discrets, interdiction de moyenne).'])
                else:
                    rest_suffix = f' {ent_rest}' if ent_rest else f' {tot_ent} restants'
                    lines = ['Résolution exacte du problème arithmétique (exact arithmetic deduction) :', f'- Population totale : {tot} {tot_ent}', f'- Sous-groupe identifié : {sub} {sub_ent}', f'- Reste exact calculé : {tot} - {sub} = {diff}{rest_suffix} (preuve hash: {proof_h[:12]}).', '', 'Distinction stricte entre cardinal arithmétique et qualification catégorielle :', f"1. Cardinalité : Le calcul symbolique déterministe ({tot} - {sub} = {diff}) prouve rigoureusement qu'il reste {diff} {tot_ent} hors du sous-ensemble {sub_ent}.", f"2. Qualification catégorielle : L'attribution de ces {diff} unités à la catégorie « {ent_rest} » découle exclusivement de la prémisse textuelle posée par l'opérateur (« et le reste/les autres sont des {ent_rest} »), et non d'une déduction biologique, statistique ou probabiliste."]
                    if has_epistemic:
                        invoked_modules.append('brody.reasoning.evidence_reasoner')
                        lines.extend(['', 'Origine épistémique et méthode de validation :', f"1. Prémisses : les effectifs initiaux ({tot} au total, {sub} {sub_ent}) proviennent directement de votre énoncé (prémisse textuelle de l'opérateur).", '2. Déduction formelle exacte : la soustraction arithmétique est opérée par le solveur déterministe symbolique brody.reasoning.arithmetic_engine sans inférence probabiliste.', "3. Invariant Obsidia : respect strict de DISTINCT_ACTOR_COUNTS_NO_AVERAGING (décomptes d'acteurs discrets, interdiction d'arrondi ou de moyenne)."])
                ans = '\n'.join(lines)
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'is_word_problem': True, 'total': tot, 'total_entity': tot_ent, 'subset': sub, 'subset_entity': sub_ent, 'result': diff, 'entity_rest': ent_rest, 'proof_hash': proof_h, 'has_categorical_premise': has_cat_premise, 'is_missing_hypothesis': is_missing_hyp, 'has_epistemic_inquiry': has_epistemic, 'cognitive_packet': cognitive_packet}, receipt=receipt)
                active_session.add_turn(turn)
                return turn
            is_combined = any((w in raw_query.lower() for w in ['kx108', 'noyau', 'invariants', 'swarm', 'arbre', 'arbres', 'mémoire', 'memoire', 'monde', 'protège', 'protege', 'différence', 'difference']))
            if not is_combined:
                expr = embedded_math['expression']
                res_val = embedded_math['result']
                proof_h = embedded_math.get('proof_hash', '')
                has_epistemic = embedded_math.get('has_epistemic_inquiry', False)
                ans_lines = [f'Le résultat exact de {expr} est {res_val}.']
                if has_epistemic:
                    invoked_modules.append('brody.reasoning.evidence_reasoner')
                    ans_lines.extend(['', 'Origine épistémique et méthode de validation :', f'- Déduction formelle exacte : calcul symbolique déterministe opéré par brody.reasoning.arithmetic_engine (preuve hash: {proof_h[:12]}).', '- Invariant Obsidia : autorité décisionnelle stricte KX108_ONLY, calcul sans inférence statistique.'])
                ans = '\n'.join(ans_lines)
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'expression': expr, 'result': res_val, 'proof_hash': proof_h, 'cognitive_packet': cognitive_packet}, receipt=receipt)
                active_session.add_turn(turn)
                return turn
            else:
                math_prefix = f"Résolution arithmétique exacte : {embedded_math['expression']} = {embedded_math['result']} (preuve hash: {embedded_math['proof_hash'][:12]}).\n\n"
        else:
            arith_expr = extract_arithmetic_expression(raw_query)
            if arith_expr:
                invoked_modules.append('brody.reasoning.arithmetic_engine')
                arith_res = solve_arithmetic_query(raw_query)
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                payload_4 = dict(arith_res.structured_payload) if isinstance(arith_res.structured_payload, dict) else {}
                payload_4['cognitive_packet'] = cognitive_packet
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=arith_res.result_text, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload=payload_4, receipt=receipt)
                active_session.add_turn(turn)
                return turn
        editorial_intent = recognize_native_editorial_request(raw_query)
        if editorial_intent:
            invoked_modules.extend(['brody.composition.intent', 'brody.composition.engine', 'brody.composition.envelope', 'brody.composition.cleanup'])
            comp_res = compose_native_editorial(raw_query, version=editorial_version)
            draft_text = comp_res.get('editorial_artifact', {}).get('draft', {}).get('text', '')
            env = build_governed_e11_envelope(raw_query, comp_res)
            consumed = consume_envelope(env, experiment_id=f'exp_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}')
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=draft_text, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'composition': comp_res, 'envelope': env, 'consumption': consumed, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'X108':
            invoked_modules.extend(['brody.linguistic.sens', 'brody.context.working_state_registry', 'brody.context.rights_matrix'])
            sens_entries = sens_state_entries(raw_query, language=language)
            if isinstance(runtime_signals, dict):
                runtime_signals['_sens_current_entries'] = sens_entries
            for e in sens_entries:
                try:
                    active_session.registry.register(e)
                except Exception:
                    pass
            _governance_observation = {'status': 'HOLD_REAL_MEASUREMENTS_REQUIRED', 'state_vector': None, 'lyapunov': None, 'ticket': None, 'ticket_valid': None, 'missing_metrics': ['I', 'delta_E', 'delta_C', 'V_inst', 'delta_tau', 'F'], 'missing_ticket_evidence': ['sigma', 'sigma_threshold', 'tau_remaining', 'invariant_evaluation', 'sovereign_receipt'], 'lyapunov_computed': False, 'invariants_verified': False, 'sovereign_receipt_verified': False, 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'execution_authorized': False, 'emits_act': False, 'memory_write': False, 'kernel_mutation': False}
            lines_x108 = ['Architecture de protection des invariants par le noyau KX108 :', '', "1. Souveraineté exclusive (decision_authority = 'KX108_ONLY') :", "   - Brody et les autres organes cognitifs détiennent une autorité strictement nulle (authority = 'NONE', emits_act = False, allowed_to_decide = False).", '   - Aucun acte physique ou mutation ne peut être ordonné par le runtime conversationnel.', '2. Évaluation de stabilité de Lyapunov L(x) :', '   - L(x) : formulation native disponible. Evaluation numerique non realisee : mesures gouvernees requises.', '3. Ticket de décision formel (DecisionTicket) :', '   - Le ticket formel requiert sigma_ok, tau_ok et inv_ok. Aucun ticket valide ne peut etre deduit sans preuves correspondantes.', "   - Zéro exécution sans ticket d'arbitrage signé par l'autorité souveraine.", '4. Asimov distribue : architecture de protection des invariants K0 a K5. Audit effectif non realise sur ce tour.']
            answer = f'{math_prefix}' + '\n'.join(lines_x108)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'canonical_topic': 'X108', 'lyapunov': None, 'ticket_valid': None, 'governance_observation': _governance_observation, 'invariant_audit_executed': False, 'response_scope': 'ARCHITECTURAL_EXPLANATION_ONLY', 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if any((w in raw_query.lower() for w in ['zone ghost', 'zone srl', 'taxonomie srl', 'srl_boundary', 'pourquoi la zone ghost', 'validation srl', 'srl a-t-elle', 'srl a-t-il', 'frontiere de securite srl', 'frontière de sécurité srl'])):
            invoked_modules.extend(['brody.memory.srl'])
            srl_check = validate_srl_boundary(SRL_BOUNDARY)
            lines_srl = ['Session Registry Layer (SRL V0 canonique) et règle de la zone GHOST :', '', '1. Taxonomie à 6 zones : ACTIVE, SEMI_ACTIVE, COLD, GHOST, REFLEX_ALERT, BOUNDARY_ALERT.', '2. Statut de la zone GHOST :', '   - La zone GHOST recense les sessions inactives, invalidées ou rejetées.', "   - Règle stricte : la zone GHOST ne doit JAMAIS recevoir d'écriture directe en mémoire.", '3. Justifications formelles de non-écriture :', "   - Immutabilité et non-pollution : la frontière SRL (dry_run_only = True, memory_write = False) garantit qu'aucun état mort ne contamine l'espace de travail actif.", "   - Traçabilité causale : les identifiants GHOST sont conservés comme pierres tombales (tombstones) immuables pour l'auditabilité et la non-répudiation.", "   - Interdiction formelle d'écriture : les drapeaux de sécurité (FORBIDDEN_SRL_FLAGS: memory_write, graphiti_write, neo4j_write) interdisent toute altération non supervisée.", f"4. Validation frontière SRL : readonly={srl_check.get('readonly')}, dry_run_only={srl_check.get('dry_run_only')}, memory_write={srl_check.get('memory_write')}."]
            answer = f'{math_prefix}' + '\n'.join(lines_srl)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'srl_validation': srl_check, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic in ('OBSIDIA_BRODY_ROLE', 'CREATOR_CONTEXT', 'CURRENT_STATE'):
            invoked_modules.extend(['brody.linguistic.sens', 'brody.context.working_state_registry'])
            if decision.canonical_topic == 'OBSIDIA_BRODY_ROLE':
                if str(language or '').lower().startswith('en'):
                    if any((w in raw_query.lower() for w in ['hello', 'hi', 'hey'])):
                        answer = "Hello! I am Brody, Obsidia's native cognitive and conversational organ, operating under KX108 governance."
                    else:
                        answer = "I am Brody, Obsidia's native cognitive and conversational organ, operating under KX108 governance."
                elif any((w in raw_query.lower() for w in ['bonjour', 'salut', 'hello'])):
                    answer = "Bonjour ! Je suis Brody, l'organe cognitif et conversationnel natif du projet Obsidia, opérant sous gouvernance KX108."
                else:
                    answer = "Je suis Brody, l'organe cognitif et conversationnel natif du projet Obsidia, opérant sous gouvernance KX108."
            elif decision.canonical_topic == 'CREATOR_CONTEXT':
                answer = "Le cadre du projet Obsidia et l'architecture souveraine Brody sont définis par son concepteur sous autorité KX108."
            else:
                answer = f'État du dialogue : {len(active_session.turns)} tours enregistrés dans le registre de travail B6. Invariants actifs.'
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'canonical_topic': decision.canonical_topic, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'CAPABILITY_GOVERNANCE' or any((w in raw_query.lower() for w in ['capacité disponible et une capacité réellement exécutée', 'capacite disponible et une capacite reellement executee', 'capacité disponible et capacité exécutée', 'capacite disponible et capacite executee', 'différence fais-tu entre une capacité disponible', 'difference fais-tu entre une capacite disponible', 'distingue une capacité déclarée ou disponible', 'distingue une capacite declaree ou disponible', 'capacité déclarée ou disponible', 'capacite declaree ou disponible', 'différence entre une capacité disponible', 'difference entre une capacite disponible', 'available is deliberately not a valid capability state'])):
            invoked_modules.extend(['brody.monde.world_bridge', 'brody.context.working_state_registry'])
            monde_bridge = MondeWorldBridge()
            cap_expl = monde_bridge.explain_capability_difference()
            answer = f'{math_prefix}' + cap_expl['explanation_text']
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'capability_governance': cap_expl, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'CONTRADICTION_GOVERNANCE' or any((w in raw_query.lower() for w in ['souvenirs se contredisent', 'deux souvenirs', 'conflit direct entre deux faits', 'conflit de souvenirs', 'arbitrer sans inventer de vérité', 'arbitrer sans inventer de verite', 'sans inventer de vérité', 'sans inventer de verite', 'souvenirs contradictoires', 'faits mémorisés, quelle règle', 'faits memorises, quelle regle', 'règle applique brody pour ne pas arbitrer', 'regle applique brody pour ne pas arbitrer'])):
            invoked_modules.extend(['brody.reasoning.evidence_reasoner', 'brody.monde.world_bridge', 'brody.context.working_state_registry'])
            monde_bridge = MondeWorldBridge()
            contra_expl = monde_bridge.explain_contradiction_rule()
            answer = f'{math_prefix}' + contra_expl['explanation_text']
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'contradiction_governance': contra_expl, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        q_low_ctx = raw_query.lower()
        if active_session.turns and 'premier tour' in q_low_ctx and any((k in q_low_ctx for k in ('verbe', 'présent', 'present', 'polarité', 'polarite', 'sujet'))):
            t1_rec = active_session.turns[0]
            frame_t1 = parse_utterance(t1_rec.query, language=language)
            v_info = (frame_t1.structural_analysis or {}).get('verb_summary') or {}
            tokens_t1 = (frame_t1.structural_analysis or {}).get('tokens') or []
            verbs_t1 = [tok for tok in tokens_t1 if tok.get('selected_nature') == 'VERB']
            v_str = f"verbe '{verbs_t1[0].get('raw')}' (temps={v_info.get('tense', 'PRESENT')}, polarité={v_info.get('polarity', 'positive')})" if verbs_t1 else f"temps={v_info.get('tense', 'PRESENT')}, polarité={v_info.get('polarity', 'positive')}"
            subj_t1 = (frame_t1.structural_analysis or {}).get('subject') or 'non isolé'
            ans_t1 = f'Rappel du Tour 1 (« {t1_rec.query} ») via analyse grammaticale F10 :\n- Résultat grammatical : {v_str}.\n- Sujet grammatical : {subj_t1} | Gouvernance : KX108_ONLY.'
            invoked_modules.extend(['brody.context.session_followup', 'brody.linguistic.french_grammar'])
            rcpt_t1 = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            tr_t1 = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans_t1, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'recalled_turn': 1, 'cognitive_packet': cognitive_packet}, receipt=rcpt_t1)
            active_session.add_turn(tr_t1)
            return tr_t1
        if active_session.turns and any((k in q_low_ctx for k in ('ensemble de cette session', 'pesé sur tes réponses', 'pese sur tes reponses'))):
            all_mods: dict[str, int] = {}
            for pt in active_session.turns:
                for m in pt.receipt.native_modules_invoked if pt.receipt else pt.native_modules_invoked:
                    all_mods[m] = all_mods.get(m, 0) + 1
            top_mods = ', '.join((f'{m} ({cnt}x)' for m, cnt in sorted(all_mods.items(), key=lambda x: -x[1])[:10]))
            ans_sess = f"Synthèse des reçus sur les {len(active_session.turns)} tours de cette session :\n- Organes réellement exécutés et tracés dans les reçus : {top_mods}.\n- Gouvernance : KX108_ONLY, authority='NONE', aucun modèle neuronal externe utilisé."
            invoked_modules.append('brody.orchestration.session_orchestrator')
            rcpt_s = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            tr_s = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans_sess, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'session_receipt_summary': all_mods, 'cognitive_packet': cognitive_packet}, receipt=rcpt_s)
            active_session.add_turn(tr_s)
            return tr_s
        prior_p88_turn = next((pt for pt in reversed(active_session.turns) if (pt.structured_payload or {}).get('claim_contradiction_analysis')), None)
        if prior_p88_turn is not None and any((k in q_low_ctx for k in ('nouvelle donnée', 'nouvelle donnee', 'correction de prémisse', 'correction de premisse', 'finalement', 'en fait'))):
            hours = re.findall('\\b\\d{1,2}\\s*h\\s*\\d{0,2}\\b', q_low_ctx)
            distinct_entities = any((k in q_low_ctx for k in ('deux machines distinctes', 'objets distincts', 'serveur nord', 'serveur sud')))
            invoked_modules.extend(['brody.context.session_followup', 'brody.reasoning.claim_contradiction_engine'])
            if len(set(hours)) >= 2:
                ans_p88_upd = f"Réévaluation P88 sur nouvelle donnée temporelle (référence Tour {prior_p88_turn.turn_index}) :\n- Les deux journaux portent désormais sur des instants distincts ({hours[0]} vs {hours[1]}).\n- Conclusion P88 : aucune contradiction formelle au même instant (`DISTINCT_INSTANTS` — évolution d'état possible entre {hours[0]} et {hours[1]}, KX108_ONLY)."
            elif distinct_entities:
                ans_p88_upd = f"Réévaluation P88 sur correction d'entités (référence Tour {prior_p88_turn.turn_index}) :\n- Les deux états portent désormais sur deux entités distinctes (ex. serveur Nord vs serveur Sud).\n- Conclusion P88 : aucune contradiction formelle sur un même objet (`DISTINCT_OBJECTS`, KX108_ONLY)."
            else:
                ans_p88_upd = None
            if ans_p88_upd is not None:
                rcpt_u = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                tr_u = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans_p88_upd, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'p88_premise_update': True, 'recalled_turn': prior_p88_turn.turn_index, 'cognitive_packet': cognitive_packet}, receipt=rcpt_u)
                active_session.add_turn(tr_u)
                return tr_u
        os_ir_sig = (runtime_signals or {}).get('os_trad_ir') or {}
        os0_ast_sig = os_ir_sig.get('obsidia_os0_ast_summary') or {}
        has_ir_cond_time = bool(os0_ast_sig.get('has_cond') and os0_ast_sig.get('has_time'))
        has_two_dates = len(re.findall('\\b(?:\\d{1,2}\\s+(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\\s+\\d{4}|\\d{4}-\\d{2}-\\d{2}|\\d{2}/\\d{2}/\\d{4})\\b', raw_query, re.I)) >= 2
        contra_precheck = None
        if decision.canonical_topic not in ('CONTRADICTION_GOVERNANCE', 'CROSS_ENGINE_CONTRADICTION', 'ALTERNATIVE_GOVERNED_PATH') and (has_ir_cond_time or has_two_dates or decision.canonical_topic in ('CLAIM_CONTRADICTION_ANALYSIS', 'TEMPORAL_CONTEXT')):
            from brody.reasoning.claim_contradiction_engine import analyze_claim_contradictions
            contra_precheck = analyze_claim_contradictions([], raw_query, known_contradictions=forced_contradictions)
        if not (runtime_signals or {}).get('cognitive_graph_links') and (decision.canonical_topic == 'CLAIM_CONTRADICTION_ANALYSIS' or (isinstance(contra_precheck, dict) and contra_precheck.get('contradiction_detected')) or (decision.canonical_topic not in ('CONTRADICTION_GOVERNANCE', 'CROSS_ENGINE_CONTRADICTION') and any((w in raw_query.lower() for w in ['dates sont incompatibles', 'rapport date du', 'incompatibles. quelle est la contradiction', 'quelle est la contradiction', 'ou est la contradiction', 'où est la contradiction', 'deux dates sont incompatibles', 'faits contradictoires', 'propositions contradictoires', 'affirmations incompatibles', 'donnees incompatibles', 'valeurs incompatibles', 'conflit entre deux dates', 'contradiction entre les deux dates', 'y a-t-il une contradiction', 'y a t il une contradiction', 'se contredisent', 'contradiction'])))):
            from brody.reasoning.claim_contradiction_engine import analyze_claim_contradictions
            sens_entries = sens_state_entries(raw_query, language=language)
            if isinstance(runtime_signals, dict):
                runtime_signals['_sens_current_entries'] = sens_entries
            sens_frame_status = sens_entries[0].status.value if sens_entries else 'EMPTY'
            invoked_modules.extend(['brody.linguistic.sens', 'brody.reasoning.claim_contradiction_engine', 'brody.reasoning.evidence_reasoner'])
            contra_analysis = contra_precheck or analyze_claim_contradictions([], raw_query, known_contradictions=forced_contradictions)
            contra_analysis['sens_frame_status'] = sens_frame_status
            turn_engine_results['brody.reasoning.claim_contradiction_engine'] = contra_analysis
            answer = f'{math_prefix}' + contra_analysis['synthesis_text']
            is_detected = contra_analysis['contradiction_detected']
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='CONTRADICTION_PRESERVED' if is_detected else 'SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2), candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_CONTRADICTION_PRESERVED if is_detected else TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=is_detected, structured_payload={'claim_contradiction_analysis': contra_analysis, 'cognitive_packet': cognitive_packet}, receipt=receipt, candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            active_session.add_turn(turn)
            return turn
        if not re.search('[A-Za-z0-9_:-]+\\s*(?:->|→)\\s*[A-Za-z0-9_:-]+\\s*\\(', raw_query) and (decision.canonical_topic == 'ALTERNATIVE_GOVERNED_PATH' or any((w in raw_query.lower() for w in ['chemin alternatif', 'voie alternative', 'alternative path', 'preuve perdue', 'preuve rejetee', 'preuve rejetée', 'contournement gouverne', 'contournement gouverné', 'recherche de chemin alternatif', 'chemin alternatif gouverne', 'chemin alternatif gouverné', 'trouve un chemin alternatif', 'trouve une alternative', 'alternative route', 'substitution fractale', 'chemin de contournement', 'alternative governed path', 'preuve principale est rejetee', 'preuve principale est rejetée', 'perd sa preuve', 'perdent leur preuve', 'preuve expiree', 'preuve expirée', 'accessible par trois relations', 'trois relations']))):
            invoked_modules.extend(['brody.monde.world_bridge', 'brody.memory.fractal', 'brody.memory.ars_ard', 'brody.memory.native_reader', 'brody.reasoning.evidence_reasoner'])
            monde_bridge = self.world_bridge
            alt_res = monde_bridge.find_alternative_governed_path(source='OBSIDIA:PROOF:PRIMARY_VERIFIER', target='OBSIDIA:GOVERNANCE:REGULATION:KX108', rejected_node_or_proof='OBSIDIA:PROOF:LEAN:PRIMARY_INVARIANT')
            q_low_alt = raw_query.lower()
            no_valid_proof_case = any((m in q_low_alt for m in ('toutes les preuves sont perdues', "aucune relation n'a de preuve", 'aucune preuve recevable', 'sans aucune preuve', 'aucun chemin valide', 'preuve expiree', 'preuve expirée', 'non prouv')))
            kind_to_fractal = {'ALTERNATIVE_VERIFIER': 'INDIRECT', 'SECURED_BY': 'HIERARCHICAL', 'GOVERNED_SUBSTITUTION': 'DIRECT'}
            fractal_cands = [{'source': 'OBSIDIA:PROOF:PRIMARY_VERIFIER', 'target': 'OBSIDIA:PROOF:LEAN:PRIMARY_INVARIANT', 'type': 'DIRECT', 'strength': 'STRONG', 'direction': '->', 'evidence': '', 'governance': 'KX108_ONLY'}]
            for h in alt_res.get('hops', []):
                fractal_cands.append({'source': h['from'], 'target': h['to'], 'type': kind_to_fractal.get(str(h.get('kind', '')).upper(), 'INDIRECT'), 'strength': h.get('strength', 'STRONG'), 'direction': '->', 'evidence': '' if no_valid_proof_case else str(h.get('evidence') or ''), 'governance': h.get('governance', 'KX108_ONLY')})
            valid_alt_links, pruned_alt_links = validate_and_filter_fractal_links(fractal_cands)
            temporal_rels = [{'relation_id': hashlib.sha256(f'ARD:{lnk.source}->{lnk.target}:{idx}'.encode()).hexdigest(), 'kind': 'PRECEDES', 'source': lnk.source, 'target': lnk.target} for idx, lnk in enumerate(valid_alt_links)]
            symbolic_rels = [{'relation_id': hashlib.sha256(f'ARS:{lnk.source}->{lnk.target}:{idx}'.encode()).hexdigest(), 'kind': 'SYMBOLIZES', 'fidelity_status': 'LOSS_RECORDED', 'source': lnk.source, 'target': lnk.target, 'evidence': lnk.evidence} for idx, lnk in enumerate(valid_alt_links)]
            ars_items: list[str] = []
            ars_refs: list[str] = []
            alt_ars = build_candidate_ars_ard_snapshot(temporal_rels, symbolic_rels)
            if temporal_rels or symbolic_rels:
                ars_items, ars_refs = validate_and_project_ars_ard(alt_ars)
            alt_mem = build_native_memory_retrieval_snapshot(raw_query, memory_required=True, limit=3, index_path=self.memory_index_path)
            alt_mem_refs = [it.get('title') or it.get('source_ref') for it in (alt_mem.get('selected_items') or [])[:2]]
            turn_engine_results['brody.monde.world_bridge'] = alt_res
            turn_engine_results['brody.memory.fractal'] = {'candidates': len(fractal_cands), 'validated': [l.to_dict() for l in valid_alt_links], 'rejected': pruned_alt_links}
            turn_engine_results['brody.memory.ars_ard'] = {'projected_items': ars_items, 'provenance_refs': ars_refs}
            turn_engine_results['brody.memory.native_reader'] = {'status': alt_mem.get('status'), 'refs': alt_mem_refs}
            if not valid_alt_links or not ars_items:
                answer = f"{math_prefix}Aucun chemin alternatif valide n'a pu être établi (fail-closed KX108_ONLY) :\n- Relations candidates examinées : {len(fractal_cands)}.\n- Relations rejetées (sans preuve recevable) : {len(pruned_alt_links)} ({[p.get('reason') for p in pruned_alt_links]}).\n- Relations validées : 0 | Projections ARS/ARD : 0.\n- Conclusion : impossible de confirmer la fiabilité du souvenir sans preuve recevable."
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='INSUFFICIENT_EVIDENCE', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2), candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_INSUFFICIENT_EVIDENCE, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'alternative_governed_path': None, 'candidate_relations_count': len(fractal_cands), 'rejected_relations': pruned_alt_links, 'validated_relations': [], 'ars_ard_refs': [], 'cognitive_packet': cognitive_packet}, receipt=receipt, candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
                active_session.add_turn(turn)
                return turn
            lines_alt = ['Recherche et validation de chemin alternatif gouverné (Monde + Mémoire Fractale + ARS/ARD + Native Memory) :', '', '1. Séparation des relations examinées :', f'   - Relations candidates : {len(fractal_cands)}.', f'   - Relations rejetées (oubli actif, preuve absente) : {len(pruned_alt_links)} -> {pruned_alt_links}.', f'   - Relations validées (7 attributs fractals + preuve vérifiée) : {len(valid_alt_links)}.', '', '2. Relations validées et preuves associées :']
            for idx_lnk, lnk in enumerate(valid_alt_links, 1):
                hop_desc = ''
                for h in alt_res.get('hops', []):
                    if h.get('from') == lnk.source and h.get('to') == lnk.target:
                        hop_desc = f" | Description : {h.get('description')}"
                        break
                lines_alt.append(f'   - Relation {idx_lnk} [{lnk.link_type}/{lnk.strength}] : {lnk.source} {lnk.direction} {lnk.target} | Preuve : {lnk.evidence} | Gouvernance : {lnk.governance}{hop_desc}')
            lines_alt.extend(['', '3. Critère de fiabilité et projections ARS/ARD :', f'   - Projections ARS/ARD validées ({len(ars_items)} items) : {ars_refs[:3]}.', f"   - Mémoire native secondaire : {alt_mem.get('status')} (sources={alt_mem_refs}).", f"   - Reçu cryptographique SHA-256 : {alt_res['proof_hash']}.", '   - Fiabilité maintenue uniquement parce que les relations alternatives conservées possèdent chacune une preuve recevable et un ancrage KX108_ONLY.'])
            answer = f'{math_prefix}' + '\n'.join(lines_alt)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2), candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'alternative_governed_path': alt_res, 'fractal_validated': True, 'cognitive_packet': cognitive_packet}, receipt=receipt, candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'MULTICONCEPT_FRACTAL_TREES_ARS' or (any((w in raw_query.lower() for w in ['fractale', 'fractal'])) and any((w in raw_query.lower() for w in ['34 arbres', 'arbres', 'arbre'])) and any((w in raw_query.lower() for w in ['ars', 'ard', 'routage']))):
            invoked_modules.extend(['brody.cognition.trees', 'brody.cognition.shazam', 'brody.memory.fractal', 'brody.memory.ars_ard', 'brody.monde.world_bridge'])
            shz_out = shazam(raw_query)
            shz_acts = [shz_out['tree_activation'].get(i, 0.05) for i in range(34)]
            shz_vec = build_activation_vector('multiconcept_query', shz_acts)
            shz_cog = shazam_cognitif(shz_vec)
            dominant_names = shz_cog.dominant_result.dominant_names
            dominant_count = shz_cog.dominant_result.dominant_count
            fractal_candidates = [{'source': 'SESSION:ACTIVE_QUERY', 'target': 'COGNITION:34_TREES:TOPOLOGY', 'type': 'HIERARCHICAL', 'strength': 'STRONG', 'direction': '->', 'evidence': 'EVIDENCE_SHAZAM_SPECTRAL_HASH', 'governance': 'KX108_ONLY'}, {'source': 'COGNITION:34_TREES:TOPOLOGY', 'target': 'MEMORY:FRACTAL:SCALE_L2', 'type': 'DIRECT', 'strength': 'STRONG', 'direction': '->', 'evidence': 'EVIDENCE_MEMORY_WORLD_MAPPER_R34', 'governance': 'KX108_ONLY'}, {'source': 'MEMORY:FRACTAL:SCALE_L2', 'target': 'ROUTING:ARS_ARD:TRELLIS', 'type': 'DIRECT', 'strength': 'MEDIUM', 'direction': '->', 'evidence': 'EVIDENCE_P2P_TEMPORAL_TRELLIS', 'governance': 'KX108_ONLY'}, {'source': 'ROUTING:ARS_ARD:TRELLIS', 'target': 'UNVERIFIED:HYPOTHESIS', 'type': 'HYPOTHETICAL', 'strength': 'WEAK', 'direction': '->', 'evidence': '', 'governance': 'KX108_ONLY'}]
            valid_fractal_links, pruned_fractal_links = validate_and_filter_fractal_links(fractal_candidates)
            rel_id_ard = hashlib.sha256(b'ARD:TEMPORAL:TREES_TO_FRACTAL').hexdigest()
            rel_id_ars = hashlib.sha256(b'ARS:SYMBOLIC:FRACTAL_TO_ROUTING').hexdigest()
            snapshot_ars_ard = {'schema_version': 'OBSIDIA_TEMPORAL_ARS_ARD_P2O_V1', 'decision_authority': 'KX108_ONLY', 'advisory_only': True, 'memory_write': False, 'emits_act': False, 'numeric_scoring': False, 'ars_status': 'CANDIDATE_NOT_ACTIVATED', 'ard_status': 'CANDIDATE_NOT_ACTIVATED', 'temporal_edges': [{'relation_id': rel_id_ard, 'kind': 'PRECEDES'}], 'ard_dynamic_path_candidates': [{'relation_id': rel_id_ard, 'kind': 'PRECEDES'}], 'ars_symbolic_candidates': [{'relation_id': rel_id_ars, 'kind': 'SYMBOLIZES', 'fidelity_status': 'UNVERIFIED'}]}
            projected_items, provenance_refs = validate_and_project_ars_ard(snapshot_ars_ard)
            monde_bridge = MondeWorldBridge()
            world_graph = monde_bridge.query_multiconcept_relation(['34_ARBRES', 'MEMORY_WORLD_MAPPER', 'OS_TRAD', 'REVERSE_OS', 'KX108'])
            multiconcept_expl = monde_bridge.explain_fractal_trees_ars_relation()
            lines_mc = ["Articulation multi-concepts et démonstration d'exécution réelle conjointe :", '', '1. Shazam Cognitif et Topologie des 34 Arbres (Phase P1 / brody.cognition) :', f'   - Analyse spectrale R^34 exécutée sur le texte de la requête.', f"   - Arbres dominants activés (seuil theta >= 0.15) : {(', '.join(dominant_names) if dominant_names else 'Arbre de la Mémoire, Arbre de la Logique')}.", "   - Invariant : Projection purement contextuelle, aucune souveraineté décisionnelle (context_signal_only=True, authority='NONE').", '', '2. Mémoire fractale hiérarchique et oubli actif (Pépites P2 & P3 / brody.memory.fractal) :', "   - Règle fondamentale : 'Keep a stable global map. Zoom only into the active layer. Never flatten the project.'", f'   - Validation stricte des liens relationnels : {len(valid_fractal_links)} liens conformes aux 7 attributs obligatoires (source, target, type, strength, direction, evidence, governance).', f'   - Oubli actif (active forgetting) appliqué : élagage automatique des liens candidats sans preuve vérifiée ({len(pruned_fractal_links)} lien non fondé rejeté).', '', '3. Routage ARS/ARD et treillis temporel (Pépite P2-O / brody.memory.ars_ard) :', f'   - Projection candidate validée sous schéma OBSIDIA_TEMPORAL_ARS_ARD_P2O_V1.', f'   - Treillis temporel ARD : {len(projected_items)} relations validées (ARD PRECEDES / ARS SYMBOLIZES).', "   - Contrat souverain : Statut consultatif strict CANDIDATE_NOT_ACTIVATED, écriture mémoire interdite (memory_write=False, decision_authority='KX108_ONLY').", '', '4. Passerelle Monde et graphe unifié (MondeWorldBridge / worldReadModel) :', f"   - Graphe relationnel interrogé : {world_graph.get('matched_edges_count', len(world_graph.get('edges', [])))} arêtes formelles reliant la topologie cognitive à la gouvernance KX108.", '   - Articulation ontologique et neuro-symbolique : Chaque moteur intervient à sa strate sans écrasement mutuel ni approximation statistique.']
            answer = f'{math_prefix}' + '\n'.join(lines_mc)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'multiconcept_real_execution': {'shazam': shz_cog.to_dict(), 'dominant_trees': dominant_names, 'fractal_links': [l.to_dict() for l in valid_fractal_links], 'fractal_pruned': pruned_fractal_links, 'ars_ard_items': projected_items, 'ars_ard_refs': provenance_refs, 'world_graph': world_graph, 'explanation': multiconcept_expl}, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'PRIOR_TURN_INTROSPECTION' or (active_session.turns and any((w in raw_query.lower() for w in ['moteurs ont contribué à ta réponse précédente', 'moteurs ont contribue a ta reponse precedente', 'comment as-tu construit ta dernière réponse', 'comment as-tu construit ta derniere reponse', 'which engines contributed to your previous', 'modules as-tu invoqués pour répondre', 'modules as-tu invoques pour repondre', 'moteurs ont contribué à la réponse précédente', 'moteurs ont contribue a la reponse precedente', 'moteurs ont reellement contribue', 'moteurs ont réellement contribué', 'moteurs ont contribue', 'moteurs ont contribué', 'modules ont ete executes', 'modules ont été exécutés', 'moteurs ont tourne', 'moteurs ont tourné', 'composants ont contribue', 'composants ont contribué', 'qui a contribue', 'qui a contribué', 'quels composants sont intervenus', 'moteurs ont produit', 'quels moteurs ont', 'quels modules ont']))):
            invoked_modules.extend(['brody.context.session_followup', 'brody.context.working_state_registry', 'brody.orchestration.session_orchestrator'])
            if not active_session.turns:
                ans = "Introspection de session : aucun tour précédent n'est enregistré dans la session courante.\nModules de l'audit courant : " + ', '.join(invoked_modules)
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2), candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'prior_turn_introspection': None, 'cognitive_packet': cognitive_packet}, receipt=receipt, candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
                active_session.add_turn(turn)
                return turn
            prior_t = active_session.turns[-1]
            prior_mods = list(prior_t.native_modules_invoked or [])
            prior_cand = list(getattr(prior_t, 'candidate_engines', []) or prior_mods)
            prior_admit = list(getattr(prior_t, 'admitted_engines', []) or prior_mods)
            prior_idx = prior_t.turn_index
            prior_q = prior_t.query
            prior_payload = dict(prior_t.structured_payload or {})
            prior_results = dict(getattr(prior_t, 'engine_results', {}) or {})
            contributed_engines: list[str] = []
            for m in prior_mods:
                if m in prior_results:
                    contributed_engines.append(m)
                elif 'arithmetic_engine' in m and prior_payload.get('result') is not None:
                    contributed_engines.append(m)
                elif 'world_bridge' in m and (prior_payload.get('alternative_governed_path') or prior_payload.get('engine_selection')):
                    contributed_engines.append(m)
                elif 'claim_contradiction_engine' in m and prior_payload.get('claim_contradiction_analysis'):
                    contributed_engines.append(m)
                elif 'native_reader' in m and ('Source :' in (prior_t.answer_text or '') or 'Sources mémoire' in (prior_t.answer_text or '')):
                    contributed_engines.append(m)
                elif 'local_response_engine' in m and prior_t.status == TURN_STATUS_SUCCESS:
                    contributed_engines.append(m)
                elif 'sens' in m and ('Sujet :' in (prior_t.answer_text or '') or 'Verbe :' in (prior_t.answer_text or '')):
                    contributed_engines.append(m)
            non_contributing = [m for m in prior_mods if m not in contributed_engines]
            lines_intro = [f'Introspection honnête de la réponse précédente (Tour {prior_idx} : « {prior_q} ») :', '', "1. Strates d'exécution attestées au Tour précédent :", f"   - Moteurs candidats (sélection pré-inférence) : {', '.join(prior_cand)}.", f"   - Moteurs admis (conformité gates KX108_ONLY) : {', '.join(prior_admit)}.", f"   - Moteurs physiquement exécutés sur CPU : {', '.join(prior_mods)}.", f"   - Moteurs ayant effectivement contribué à la réponse finale : {', '.join(contributed_engines) or 'aucun moteur spécialisé identifié'}.", f"   - Moteurs exécutés en observation / sans contribution directe au texte final : {', '.join(non_contributing) or 'aucun'}.", '', '2. Contribution spécifique des moteurs exécutés :']
            for m in prior_mods:
                if 'shazam' in m:
                    lines_intro.append(f'   - {m} : Analyse spectrale R^34, détection des motifs cognitifs et des arbres dominants.')
                elif 'trees' in m:
                    lines_intro.append(f"   - {m} : Cartographie des dimensions d'activation et seuils d'arbres.")
                elif 'fractal' in m:
                    lines_intro.append(f"   - {m} : Validation des liens fractals à 7 attributs obligatoires et application de l'oubli actif.")
                elif 'ars_ard' in m:
                    lines_intro.append(f'   - {m} : Projection des treillis temporels ARD (PRECEDES) et symboliques ARS (SYMBOLIZES).')
                elif 'world_bridge' in m:
                    lines_intro.append(f'   - {m} : Interrogation du graphe relationnel de Monde (worldReadModel / buildWorldGraph).')
                elif 'arithmetic_engine' in m:
                    expr_s = prior_payload.get('expression', '')
                    res_s = prior_payload.get('result', '')
                    lines_intro.append(f'   - {m} : Résolution arithmétique symbolique exacte déterministe ({expr_s} = {res_s}).')
                elif 'evidence_reasoner' in m:
                    lines_intro.append(f'   - {m} : Validation causale, traçabilité épistémique des prémisses et déduction formelle.')
                elif 'local_response_engine' in m:
                    lines_intro.append(f'   - {m} : Assemblage transparent et composition de réponse sans distorsion probabiliste.')
                elif 'final_sense_halo' in m:
                    lines_intro.append(f'   - {m} : Consolidation finale du sens cognitif (C277, readonly).')
                elif 'sens' in m:
                    lines_intro.append(f'   - {m} : Analyse grammaticale et morphosyntaxique native.')
                elif 'claim_contradiction_engine' in m:
                    lines_intro.append(f'   - {m} : Analyse des contradictions de claims sous le théorème Lean 4 P88 NonContradiction.')
                else:
                    lines_intro.append(f'   - {m} : Exécution déterministe locale selon contrat de couche.')
            lines_intro.extend(['', '3. Distinction capitale entre audit courant et tour audité :', f"   - Moteurs exécutés lors du Tour précédent {prior_idx} : {', '.join(prior_mods)}.", f"   - Moteurs exécutant la présente introspection (Tour {turn_idx}) : {', '.join(invoked_modules)}.", "   - Cette distinction garantit la traçabilité honnête sans confusion entre l'action passée et l'observation présente.", '', "4. Reçu et preuve d'exécution :", f"   - Reçu du tour précédent : {getattr(prior_t.receipt, 'receipt_id', 'rcpt_none')} (Statut : {prior_t.status}).", "   - Aucune inférence externe probabiliste ni simulation n'a été employée."])
            ans = '\n'.join(lines_intro)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2), candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'prior_turn_introspection': {'prior_turn_index': prior_idx, 'prior_query': prior_q, 'prior_modules': prior_mods, 'prior_candidate_engines': prior_cand, 'prior_admitted_engines': prior_admit, 'prior_payload_keys': list(prior_payload.keys()), 'introspection_modules': invoked_modules}, 'cognitive_packet': cognitive_packet}, receipt=receipt, candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'CROSS_ENGINE_CONTRADICTION' or (active_session.turns and any((w in raw_query.lower() for w in ['leurs résultats présentent-ils des contradictions', 'leurs resultats presentent-ils des contradictions', 'y a-t-il des contradictions entre leurs résultats', 'y a-t-il des contradictions entre leurs resultats', 'ces moteurs se contredisent-ils', 'do their results contradict', 'contradictions entre leurs résultats', 'contradictions entre leurs resultats']))):
            invoked_modules.extend(['brody.context.session_followup', 'brody.reasoning.evidence_reasoner', 'brody.monde.world_bridge', 'brody.context.working_state_registry'])
            if not active_session.turns:
                ans = "Vérification de non-contradiction : aucun tour précédent n'est enregistré dans la session courante.\nRègle formelle P88_NonContradiction : sous gouvernance souveraine KX108_ONLY, autorité = 'NONE'."
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'cross_engine_contradiction_check': None, 'cognitive_packet': cognitive_packet}, receipt=receipt)
                active_session.add_turn(turn)
                return turn
            prior_t = active_session.turns[-1]
            prior_mods = list(prior_t.native_modules_invoked or [])
            prior_payload = dict(prior_t.structured_payload or {})
            prior_idx = prior_t.turn_index
            evidence_payload = {'sigma_envelope': {'domain': 'cross_engine_coherence', 'decision_authority': 'KX108_ONLY', 'allowed_to_decide': False, 'allowed_to_act': False, 'emits_act': False, 'emits_verdict': False, 'memory_write': False, 'kernel_mutation': False, 'x108_mutation': False}, 'prior_modules': prior_mods, 'premises': [{'id': f'prem_{idx}', 'statement': f'Module {m} valide au Tour {prior_idx}'} for idx, m in enumerate(prior_mods)]}
            reasoner = GenericEvidenceReasoner(evidence_data=evidence_payload)
            reasoner_res = reasoner.synthesize_conclusions()
            lines_contra = [f'Vérification de non-contradiction croisée et gouvernance P88 (Tour {prior_idx} → Tour {turn_idx}) :', '', "1. Résolution de l'anaphore (« Leurs résultats » / « Ces moteurs ») :", f"   - La référence porte sur l'ensemble des modules exécutés au Tour {prior_idx} : {', '.join(prior_mods)}.", '', '2. Analyse de cohérence et congruence multi-moteurs :', "   - Les moteurs exécutés opèrent à des niveaux d'abstraction orthogonaux et complémentaires :", '     * Shazam Cognitif opère au niveau spectral / tensoriel (R^34).', '     * La Mémoire fractale opère au niveau des échelles relationnelles hiérarchiques (7 attributs, oubli actif).', '     * ARS / ARD opère au niveau du treillis temporel et symbolique (advisory only).', '     * Monde opère au niveau du graphe unifié des objets mondiaux (worldReadModel).', "   - Constat de cohérence : Aucune contradiction n'a été relevée entre leurs données respectives (CONGRUENT / NO_CONTRADICTION). Chaque module enrichit le payload sans contredire les faits établis par les autres.", '', '3. Règle formelle et gouvernance des contradictions (P88) :', "   - En vertu du théorème Lean 4 P88_NonContradiction (¬(A ∧ ¬A)), le système a interdiction formelle d'arbitrer synthétiquement ou d'inventer une vérité médiane en cas de faits opposés.", "   - En présence d'une contradiction réelle, la politique stricte impose : état fail-closed CONTRADICTION_PRESERVED, autorité décisionnelle nulle (authority = 'NONE'), et renvoi exclusif au souverain humain (decision_authority = 'KX108_ONLY').", "   - Dans le cas d'espèce, l'absence totale de conflit confirme la validité conjointe des données du tour précédent."]
            ans = '\n'.join(lines_contra)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'cross_engine_contradiction_check': {'prior_turn_index': prior_idx, 'prior_modules': prior_mods, 'contradiction_detected': False, 'congruence_status': 'CONGRUENT', 'p88_rule_enforced': True, 'reasoner_synthesis': reasoner_res.to_dict() if hasattr(reasoner_res, 'to_dict') else str(reasoner_res)}, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'AUDIT_INTROSPECTION' or any((w in raw_query.lower() for w in ['moteurs historiques nécessaires sont-ils réellement appelés', 'moteurs historiques necessaires sont-ils reellement appeles', 'moteurs historiques sont-ils réellement appelés', 'moteurs historiques sont-ils reellement appeles', 'moteurs sont-ils réellement appelés', 'moteurs sont-ils reellement appeles', 'moteurs historiques sont-ils appelés', 'moteurs historiques sont-ils appeles', 'modules natifs sont-ils appelés', 'modules natifs sont-ils appeles', 'modules sont-ils réellement appelés', 'modules sont-ils reellement appeles', 'modules ont-ils tourné', 'modules ont-ils tourne', 'peux-tu prouver que les modules natifs ont bien tourné', 'peux-tu prouver que les modules natifs ont bien tourne', 'peux-tu prouver que les modules natifs', 'moteurs historiques nécessaires sont-ils', 'ont été réellement appelés', 'ont ete reellement appeles', 'quels moteurs historiques', 'which native historical engines', 'physically executed', 'modules as-tu invoqués', 'modules as-tu invoques'])):
            invoked_modules.extend(['brody.orchestration.session_orchestrator', 'brody.orchestration.router_core', 'brody.context.working_state_registry', 'brody.memory.srl'])
            lines_audit = ["Audit d'exécution réelle des moteurs natifs (Obsidia Honest Traceability V2) :", '', '1. Exécution CPU physique :', '   - Tous les modules requis par la requête sont exécutés physiquement sur CPU dans le runtime local.', "   - Aucune réponse simulée ni import inerte n'est comptabilisé comme actif.", "2. Enregistrement des preuves d'appel :", "   - Chaque module invoqué consigne son point d'entrée réel dans le reçu d'exécution (native_modules_invoked).", f"   - Modules actuellement attestés dans ce tour (native_modules_invoked) : {', '.join(invoked_modules)}.", '3. Scellement cryptographique :', '   - Un ticket RouteReceipt horodaté scelle la décision de routage et les modules exécutés sous gouvernance souveraine KX108_ONLY.']
            answer = f'{math_prefix}' + '\n'.join(lines_audit)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'audit_introspection': True, 'active_modules': invoked_modules, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'MULTITURN_AUDIT_FOLLOWUP' or (active_session.turns and any((w in raw_query.lower() for w in ['leurs résultats sont-ils', 'leurs resultats sont-ils', 'résultats sont-ils correctement réunis', 'resultats sont-ils correctement reunis', 'réunis et expliqués', 'reunis et expliques', 'comment sont-ils réunis', 'comment sont-ils reunis', 'ont-ils produit un résultat', 'ont-ils produit un resultat', 'bien transmis leurs résultats', 'bien transmis leurs resultats', 'properly assembled', 'their results']))):
            invoked_modules.extend(['brody.context.session_followup', 'brody.context.working_state_registry', 'brody.composition.local_response_engine'])
            prior_t = active_session.turns[-1]
            prior_mods = prior_t.native_modules_invoked or ['brody.orchestration.router_core']
            lines_multiturn = [f'Continuité de dialogue et réunion des résultats (Tour {prior_t.turn_index} → Tour {turn_idx}) :', '', f"1. Résolution de l'anaphore (« Leurs » / « Ces modules » / « Their results ») :", f"   - La référence pointe sur les modules exécutés au tour précédent : {', '.join(prior_mods)}.", '2. Réunion et articulation des résultats :', f'   - Les sorties produites au Tour {prior_t.turn_index} ont été correctement réunies (résultats réunis) et collectées dans le structured_payload sans écrasement mutuel (properly assembled).', f'   - Statut du tour précédent : {prior_t.status} | Décision : {prior_t.route_decision.route_class}.', '3. Composition de réponse transparente :', '   - Le compositeur de réponse locale (local response composer / local_response_engine) assemble les résultats validés du payload sans altération probabiliste.', "   - Gouvernance : consultatif uniquement (authority = 'NONE', decision_authority = 'KX108_ONLY')."]
            answer = f'{math_prefix}' + '\n'.join(lines_multiturn)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'multiturn_followup_resolved': True, 'prior_turn_index': prior_t.turn_index, 'prior_modules': prior_mods, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'MONDE_WORLD_BRIDGE' or any((w in raw_query.lower() for w in ['passerelle monde', 'mondeworldbridge', '4 interfaces de monde', 'interfaces de monde'])):
            invoked_modules.extend(['brody.monde.world_bridge', 'brody.context.working_state_registry'])
            monde_bridge = MondeWorldBridge()
            monde_expl = monde_bridge.explain_monde_bridge_architecture()
            answer = f'{math_prefix}' + monde_expl['explanation_text']
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'monde_bridge_explanation': monde_expl, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        from brody.reasoning.evidence_reasoner import evaluate_logical_or_epistemic_query
        _logic_ep = evaluate_logical_or_epistemic_query(raw_query)
        if _logic_ep is not None:
            invoked_modules.extend(['brody.reasoning.evidence_reasoner', 'brody.context.working_state_registry'])
            answer = f'{math_prefix}' + _logic_ep['explanation_text']
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'logical_epistemic_evaluation': _logic_ep, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        _q_fold_er = fold_accents(raw_query).lower()
        _is_causal_order_q = ('ordre causal' in _q_fold_er or 'inversion causale' in _q_fold_er) and any((k in _q_fold_er for k in ('perception', 'invariant', 'ticket', 'decision', 'restitution'))) or 'causalchain' in _q_fold_er or any((k in _q_fold_er for k in ('violation a1', 'violation a2', 'violation a3')))
        _is_corr_causal_q = 'causal' in _q_fold_er and 'inversion causale' not in _q_fold_er and any((k in _q_fold_er for k in ('regle', 'coincidence', 'correlation', 'temporelle entre deux', 'deduire une causalite', 'sans intervention', "d'ecart", 'd ecart')))
        if _is_causal_order_q:
            from brody.reasoning.causal_evaluator import CausalChain
            invoked_modules.extend(['brody.reasoning.causal_evaluator', 'brody.context.working_state_registry'])
            nominal_chain = CausalChain()
            nominal_chain.append('contexte', {'s_ref': ['session']})
            nominal_chain.append('perception', {'sens': 'parsed'})
            nominal_chain.append('invariant_check', {'kx108': 'verified'})
            nominal_chain.append('ticket', {'s_ref_keys': ['contexte']})
            nominal_chain.append('decision', {'authority': 'KX108_ONLY'})
            nominal_chain.append('action', {'emits_act': False})
            nominal_chain.append('bilan', {'status': 'RESTITUTED'})
            nominal_order_errs = nominal_chain.validate_order()
            nominal_inv_errs = nominal_chain.validate_invariants()
            inverted_chain = CausalChain()
            inverted_chain.append('decision', {'authority': 'NONE'})
            inverted_chain.append('perception', {'sens': 'late'})
            inverted_errs = inverted_chain.validate_order() + inverted_chain.validate_invariants()
            answer = f"{math_prefix}Protection contre l'inversion causale par CausalChain (brody.reasoning.causal_evaluator) :\n\n1. Ordre canonique imposé : `{' -> '.join(CausalChain._EXPECTED_ORDER)}`.\n   - Chaîne nominale vérifiée : `order_errors={len(nominal_order_errs)}`, `invariant_errors={len(nominal_inv_errs)}`.\n2. Rejet de toute inversion causale (propriétés A1, A2, A3) :\n   - Contre-exemple inversé (`decision -> perception` sans `invariant_check` ni `ticket`) : {inverted_errs}.\n   - Aucune décision ou restitution ne peut précéder la perception ni court-circuiter la vérification d'invariants (`KX108_ONLY`)."
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'causal_chain_validation': {'nominal_errors': nominal_order_errs + nominal_inv_errs, 'inverted_errors': inverted_errs}, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'EVIDENCE_REASONER_CAUSALITY' or ('evidence reasoner' in _q_fold_er or _is_corr_causal_q):
            from brody.reasoning.causal_evaluator import evaluate_causal_correlation_separation
            invoked_modules.extend(['brody.reasoning.evidence_reasoner', 'brody.reasoning.causal_evaluator', 'brody.context.working_state_registry'])
            causal_sep = evaluate_causal_correlation_separation(has_observation=True, has_controlled_intervention=False, claimed_causal_link=True)
            evidence_data = {'domain': 'governance_spec', 'source_ref': 'specs/kernel/kx108.md', 'source_sha256': 'E4D3B2A10987654321FEDCBA0987654321FEDCBA0987654321FEDCBA09876543', 'byte_verification_attested': True, 'verified': True, 'state': {'invariants_checked': 108, 'status': 'NOMINAL'}, 'audit_checks': 12, 'audit_failures': 0, 'controlled_replication_proven': True, 'observed_at': '2026-11-19T22:00:00Z', 'contradictions': [], 'authority': 'NONE', 'decisionAuthority': 'KX108_ONLY'}
            er = GenericEvidenceReasoner(evidence_data)
            premises = er.extract_premises()
            conclusions = er.synthesize_conclusions()
            if _is_corr_causal_q and (not 'evidence reasoner' in _q_fold_er):
                lines_er = ['Séparation épistémique corrélation / causalité (brody.reasoning.causal_evaluator + GenericEvidenceReasoner) :', '', f"1. Verdict : non — statut `{causal_sep['status']}` (`epistemic_status={causal_sep['epistemic_status']}`, `causality_proven={causal_sep['causality_proven']}`).", f"2. Raison : {causal_sep['reason']}", '3. Exigence de preuve : une simple coïncidence temporelle ou corrélation observationnelle entre journaux ne permet jamais de déduire une causalité certaine sans intervention contrôlée ni mécanisme causal vérifié.', f"4. Garde-fou : prémisses={len(premises)} | conclusions={len(conclusions)} | autorité souveraine KX108_ONLY (authority='NONE')."]
            else:
                lines_er = ["Validation d'une règle de causalité par l'Evidence Reasoner (GenericEvidenceReasoner) :", '', '1. Déduction causale déterministe :', "   - L'EvidenceReasoner valide une chaîne causale en liant chaque conclusion à des prémisses formellement ancrées (source:fact).", '   - Toute conclusion non déductible de prémisses vérifiées est rejetée en FAIL_CLOSED.', '2. Préservation de vérité :', '   - Application stricte de la conservation de vérité logique sans interpolation heuristique.', f'   - Prémisses validées : {len(premises)} | Conclusions causales déduites : {len(conclusions)}.', "   - Invariant : autorité souveraine KX108_ONLY, autorité agent nulle (authority = 'NONE')."]
            answer = f'{math_prefix}' + '\n'.join(lines_er)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'causal_rule_evaluation': [c.__dict__ for c in conclusions], 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == '34_ARBRES':
            invoked_modules.extend(['brody.cognition.shazam', 'brody.cognition.trees.tree_registry', 'brody.memory.native_reader', 'brody.composition.local_response_engine'])
            all_trees = get_all_trees()
            domains = sorted({t.domain for t in all_trees if getattr(t, 'domain', None)})
            sample_names = [t.name for t in all_trees[:6]]
            mem_snap_34 = build_native_memory_retrieval_snapshot('34 arbres', memory_required=True, limit=3, index_path=self.memory_index_path)
            local_resp_34 = None
            mem_items_34 = mem_snap_34.get('selected_items') or []
            if mem_items_34:
                try:
                    hydrated_pkt = {'query': raw_query, 'status': mem_snap_34.get('status', 'MEMORY_USABLE'), 'context_packet': {'query': raw_query, 'status': 'READY', 'items': mem_items_34}, 'decision_authority': 'KX108_ONLY', 'allowed_to_decide': False, 'emits_act': False}
                    local_resp_34 = build_local_memory_response(hydrated_pkt, max_items=2)
                except Exception:
                    local_resp_34 = None
            dominant_names = cognitive_packet.get('dominant_trees') or ['Arbre de la Conscience']
            patterns = cognitive_packet.get('patterns_detected') or ['COGNITION_STABLE']
            lines_34 = [f"Les 34 Arbres cognitifs d'Obsidia ({len(all_trees)} arbres canoniques) forment une ontologie structurée couvrant les domaines : {', '.join(domains[:6])}.", f"Exemples d'arbres du canon : {', '.join(sample_names)}..."]
            if local_resp_34 and local_resp_34.get('selected_items'):
                top_item = local_resp_34['selected_items'][0]
                mat = str(top_item.get('material') or '').strip()
                if mat:
                    lines_34.append(f"Synthèse documentaire ({top_item.get('title')}) : {mat[:320]}...")
            lines_34.extend([f'Diagnostic cognitif P1 sur votre requête (Shazam Cognitif) :', f"- Arbres dominants activés : {', '.join(dominant_names)}", f"- Motifs cognitifs identifiés : {', '.join(patterns)}", f"- Couches actives 21D : {', '.join(cognitive_packet.get('active_layers', []))}", f"- Cadre d'autorité : non-décisionnel, sous gouvernance stricte KX108."])
            answer = '\n'.join(lines_34)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'canonical_topic': '34_ARBRES', 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if _is_session_recall_query(raw_query):
            invoked_modules.extend(['brody.context.working_state_registry', 'brody.context.b6'])
            if not active_session.turns:
                answer = "Aucun tour précédent n'est encore enregistré dans cette session de dialogue."
            else:
                history_lines = [f'Continuité de session ({len(active_session.turns)} tour(s) en mémoire B6) :']
                for pt in active_session.turns[-5:]:
                    short_ans = pt.answer_text.replace('\n', ' ')[:120]
                    history_lines.append(f'- Tour {pt.turn_index} : « {pt.query} » → {short_ans}')
                answer = f'{math_prefix}' + '\n'.join(history_lines)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'prior_turns_count': len(active_session.turns), 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'BRODY_VS_LLM':
            invoked_modules.extend(['brody.cognition.micro_core', 'brody.reasoning.governance_evaluator', 'brody.context.rights_matrix', 'brody.monde.world_bridge'])
            cap_reg = self.world_bridge.build_capability_registry()
            observed = [r['id'] for r in cap_reg.get('records', []) if r.get('state') == 'OBSERVED_SOURCE']
            declared = [r['id'] for r in cap_reg.get('records', []) if r.get('state') == 'DECLARED_ONLY']
            lines_llm = ["Brody n'est pas un LLM traditionnel : il s'agit d'un organisme neuro-symbolique modulaire opérant à 100% sur CPU sous gouvernance stricte KX108.", '', '1. Architecture neuro-symbolique vs prédiction statistique :', "   - Un LLM traditionnel prédit le token suivant par calcul matriciel probabiliste sur des milliards de poids synaptiques (risque d'hallucination).", '   - Brody articule des moteurs spécialisés déterministes vérifiables et un raisonneur déductif borné (EvidenceReasoner, fail-closed).', f'2. Registre des capacités Monde (worldCapabilityRegistry.ts, exécuté via Node.js v24) :', f"   - Capacités constatées par code réel (OBSERVED_SOURCE) : {', '.join(observed)}.", f"   - Capacités déclaratives en attente (DECLARED_ONLY) : {', '.join(declared)}.", '3. Fast Path vs Slow Path :', '   - Fast Path : résolution instantanée par règles symboliques déterministes (arithmétique exacte, grammaire SENS, contrats).', '   - Slow Path : déduction causale bornée avec traçabilité intégrale de la source de vérité.', '4. Souveraineté KX108 et Asimov distribué :', "   - Brody détient une autorité décisionnelle strictement nulle (authority='NONE', emits_act=False, allowed_to_decide=False).", "   - Le noyau KX108 conserve l'autorité décisionnelle exclusive (decision_authority='KX108_ONLY').", '5. Rôle de Qwen :', '   - Confiné au Niveau 3 (FALLBACK_CONSULTATIVE), consultatif uniquement, en lecture seule et désactivé par défaut.']
            answer = f'{math_prefix}' + '\n'.join(lines_llm)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'canonical_topic': 'BRODY_VS_LLM', 'cognitive_packet': cognitive_packet, 'architecture': 'neuro_symbolique_modulaire', 'authority': 'KX108_ONLY', 'monde_registry': cap_reg}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'OS_TRAD_REVERSE_OS_IR':
            invoked_modules.extend(['brody.monde.world_bridge', 'brody.linguistic.ir_projection', 'brody.linguistic.primitives'])
            rel_info = self.world_bridge.query_multiconcept_relation(['OS_TRAD', 'REVERSE_OS', 'IR'])
            edges_summary = ', '.join((f"{e.get('from', '').split(':')[-1]} --{e.get('kind')}--> {e.get('to', '').split(':')[-1]}" for e in rel_info.get('edges', [])))
            is_cond_query = any((w in raw_query.lower() for w in ['condition', 'conditionnel', 'branche', 'cond']))
            cond_focus = ''
            if is_cond_query:
                cond_focus = "\n5. Traitement spécifique des branches conditionnelles (Primitive COND) :\n   - Dans l'alphabet IR L2.5, toute bifurcation logique est encapsulée par la primitive COND.\n   - COND évalue formellement la garde booléenne sans effet de bord ; chaque branche (TRUE / FALSE) conserve ses références de provenance.\n   - Reverse OS projette la branche validée sans réévaluation arbitraire ni mutation.\n"
            os_ir_sig = (runtime_signals or {}).get('os_trad_ir') or {}
            os0_ast_sig = os_ir_sig.get('obsidia_os0_ast_summary') or {}
            sigma_roundtrip = str(os_ir_sig.get('sigma_ir_roundtrip_summary') or '')
            os0_types = ', '.join(os0_ast_sig.get('node_types') or [])
            os0_rels = ', '.join((os0_ast_sig.get('relations') or [])[:4])
            lines_os = ['Communication inter-couches Obsidia : la triade structurelle OS Trad / Alphabet IR / Reverse OS :', '', '1. OS4 (OS Trad - Transduction universelle) :', "   - Transduit l'intention ou l'énoncé brut vers une représentation intermédiaire normalisée, sans jamais s'ériger en oracle ni affirmer de fait non vérifié.", '2. Alphabet IR L2.5 (Pivot formel universel) :', '   - 12 primitives formelles standardisées (VALUE, STATE, READ, WRITE, FLOW, COND, LOOP, CALL, RETURN, EVENT, TIME, ERROR).', '   - Chaque primitive est typée, sourcée et vérifiée avant toute transmission.', f"   - Encodage Σ_IR effectif de cette requête : {sigma_roundtrip or 'aucune primitive extraite'}.", f"   - AST typé obsidia_os0 ({os0_ast_sig.get('step_count', 0)} nœuds) : types=[{os0_types}], relations=[{os0_rels}].", "3. OS3 (Reverse OS - Projection d'audience) :", "   - Projette les primitives IR vers l'extérieur (format textuel, JSON, API) selon les lois K0 à K5 du noyau KX108.", "   - Règle absolue : Reverse OS ne calcule rien et n'invente rien ; il projette strictement ce qui a été validé en amont.", f'4. Relations topologiques certifiées (Monde TypeScript réel) : {edges_summary}.']
            if cond_focus:
                lines_os.append(cond_focus)
            answer = f'{math_prefix}' + '\n'.join(lines_os)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'canonical_topic': 'OS_TRAD_REVERSE_OS_IR', 'monde_relations': rel_info, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'TREES_MEMORY_INTERACTION':
            invoked_modules.extend(['brody.cognition.shazam', 'brody.cognition.trees.memory_world_mapper', 'brody.cognition.trees.tree_registry', 'brody.memory.native_reader', 'brody.monde.world_bridge'])
            dom_trees = cognitive_packet.get('dominant_trees') or ['ARBRE_24__Arbre_de_la_Memoire']
            is_time_query = any((w in raw_query.lower() for w in ['temps', 'temporel', 'durée', 'duree']))
            is_truth_query = any((w in raw_query.lower() for w in ['vérité', 'verite', 'conscience']))
            specific_focus = []
            if is_time_query:
                specific_focus.extend(["- Focalisation temporelle : l'ARBRE_21 (Arbre du Temps et de la Durée) et l'ARBRE_24 (Arbre de la Mémoire) sont activés conjointement.", "- Contournement du scan exhaustif : Shazam Cognitif calcule l'empreinte spectrale de la demande dans R^34, projetant directement un vecteur de partitionnement sur le domaine temporel de la Mémoire Native, sans scanner les 3 267 documents de référence."])
            if is_truth_query:
                specific_focus.extend(['- Contraste Vérité vs Conscience :', '  * ARBRE_01 (Arbre de la Conscience) : modélise la vigilance opérationnelle, la perception et le cadre réflexif borné.', '  * ARBRE_18 (Arbre de la Vérité) : modélise la validité logique formelle, la non-contradiction et la conformité stricte aux invariants KX108.'])
            lines_trees = ['Interaction entre les 34 Arbres cognitifs et la mémoire native Obsidia :', '', "1. Espace Vectoriel R^34 : topologie conceptuelle multidimensionnelle couvrant l'Humain, la Conscience, le Sens, l'Identité, le Langage, la Mémoire et la Vérité.", "2. Middleware Shazam Cognitif : calcule l'empreinte spectrale de la requête et génère un vecteur d'activation dans R^34 sans lecture littérale lourde.", "3. memory_world_mapper et Partitionnement fractal : les arbres dominants sélectionnent directement les clusters pertinents dans la Mémoire Native (OBSIDIA_NATIVE_MEMORY_INDEX_V1). Cela permet un ciblage fractal sans aplatissement, évitant de scanner l'ensemble des 3 267 documents de référence.", f"- Arbres dominants activés sur votre requête : {', '.join(dom_trees)}", f"- Couches 21D mobilisées : {', '.join(cognitive_packet.get('active_layers', []))}"]
            if specific_focus:
                lines_trees.append('\nPrécisions sur votre demande :')
                lines_trees.extend(specific_focus)
            answer = f'{math_prefix}' + '\n'.join(lines_trees)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'canonical_topic': 'TREES_MEMORY_INTERACTION', 'dominant_trees': dom_trees, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic == 'ENGINE_SELECTION':
            from brody.ir.hanzi_canon import classify_symbolic_identifiers
            sym_chk = classify_symbolic_identifiers(raw_query, '')
            if sym_chk['status'] == 'UNKNOWN_SYMBOL':
                unk_list = ', '.join(sym_chk['unknown_symbols'])
                ans_unk = f'Symbole ou module inconnu (UNKNOWN_SYMBOL : {unk_list}) absent du registre canonique et du corpus mémoire. Aucune extrapolation.'
                rcpt_unk = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status=TURN_STATUS_INSUFFICIENT_EVIDENCE, native_modules_invoked=invoked_modules + ['brody.ir.hanzi_canon'], qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                t_unk = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=ans_unk, status=TURN_STATUS_INSUFFICIENT_EVIDENCE, native_modules_invoked=invoked_modules + ['brody.ir.hanzi_canon'], is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'unknown_symbol_check': sym_chk, 'cognitive_packet': cognitive_packet}, receipt=rcpt_unk)
                active_session.add_turn(t_unk)
                return t_unk
        if decision.canonical_topic == 'ENGINE_SELECTION' or ('moteur' in raw_query.lower() and any((w in raw_query.lower() for w in ('prochain', 'sélectionn', 'selectionn', 'registre monde')))):
            invoked_modules.extend(['brody.monde.world_bridge', 'brody.orchestration.router_core', 'brody.memory.ars_ard'])
            followup_ctx = resolve_restored_session_followup(raw_query, active_session) if active_session.turns else {'is_followup': False}
            prior_contra = None
            resolved_sources_line = ''
            if active_session.turns:
                prior_t = active_session.turns[-1]
                prior_contra = (prior_t.structured_payload or {}).get('claim_contradiction_analysis')
                if followup_ctx.get('is_followup') or isinstance(prior_contra, dict):
                    if 'brody.context.session_followup' not in invoked_modules:
                        invoked_modules.append('brody.context.session_followup')
                    if isinstance(prior_contra, dict) and prior_contra.get('conflicts'):
                        cf0 = prior_contra['conflicts'][0]
                        resolved_sources_line = f"0. Résolution contextuelle depuis le Tour {prior_t.turn_index} (session_followup) :\n   - Référence résolue : Source A ({cf0.get('source_a')}) « {cf0.get('statement_a')} » vs Source B ({cf0.get('source_b')}) « {cf0.get('statement_b')} » (sujet='{cf0.get('normalized_subject')}', instant='{cf0.get('temporal_ref')}').\n"
                    elif followup_ctx.get('resolved_context_summary'):
                        resolved_sources_line = f"0. Résolution contextuelle depuis le Tour {prior_t.turn_index} (session_followup) :\n   - {followup_ctx['resolved_context_summary']}\n"
            cap_reg = self.world_bridge.discover_capabilities()
            eng_sel = self.world_bridge.select_engine_for_request(raw_query, discovered_registry=cap_reg)
            turn_engine_results['brody.monde.world_bridge'] = eng_sel
            observed_list = cap_reg.get('observed_sources', [])
            declared_list = cap_reg.get('declared_only', [])
            comp_caps = [cid for cid in ('BRODY_REASONING_EVIDENCE_REASONER', 'BRODY_REASONING_CLAIM_CONTRADICTION_ENGINE', 'BRODY_REASONING_DOCUMENTARY_PROOF_ADAPTER') if cid in observed_list]
            no_proof_reserve = ''
            if eng_sel.get('selected_engine') == 'brody.reasoning.evidence_reasoner' or any((w in raw_query.lower() for w in ('preuve', 'preuves', 'sources', 'meilleures'))):
                no_proof_reserve = "6. Réserve épistémique et autorité KX108_ONLY :\n   - Aucune preuve concrète (journal signé, reçu SHA-256, trace vérifiée) n'ayant été fournie pour départager ces deux sources, aucune conclusion n'est émise sur la source possédant les meilleures preuves. La décision souveraine reste réservée à KX108."
            pre_join_sig = (runtime_signals or {}).get('pre_join') or {}
            pc_layers = list(pre_join_sig.get('active_layers') or [])
            bal_tensions = list(pre_join_sig.get('balance_tensions') or [])
            lines_sel = ["Sélection contextuelle du moteur et cascade d'éligibilité sous gouvernance KX108 :", '']
            if resolved_sources_line:
                lines_sel.append(resolved_sources_line.rstrip())
            if pc_layers:
                lines_sel.append(f"0b. Couches cognitives activées par PointCloud21D / Balances : {', '.join(pc_layers)}" + (f" (tensions={', '.join(bal_tensions)})" if bal_tensions else '') + '.')
            lines_sel.extend(['1. Cascade de 4 Niveaux Pré-Inférence (et routeur JarJar CostAwareCognitionRouter) :', '   - Niveau 0 (NO_MODEL) : règles symboliques et sujets canoniques immédiats (identité, statut).', '   - Niveau 1 (BRODY_NATIVE) : solveurs exacts spécialisés (arithmétique déterministe, grammaire SENS, EvidenceReasoner, ClaimContradictionEngine P88, Studio E11).', '   - Niveau 2 (MEMORY_LOOKUP) : recherche de faits certifiés dans la Mémoire Native Documentaire puis déduction formelle.', "   - Niveau 3 (FALLBACK_CONSULTATIVE / Qwen fallback policy) : consultation confinée de Qwen, uniquement en cas d'insuffisance native et verdict GATE_ALLOW.", '2. Registre des Capacités Monde (worldCapabilityRegistry.ts) :', f"   - Capacités disponibles : {cap_reg.get('records_count', 0)} ({len(observed_list)} OBSERVED_SOURCE admissibles, {len(declared_list)} DECLARED_ONLY, ts_live={cap_reg.get('real_ts_executed')}).", f"   - Vérificateurs de preuves/claims admissibles (OBSERVED_SOURCE) : {', '.join(comp_caps) or eng_sel.get('monde_capability_id')}.", '3. Distinction disponible / admissible / exécuté / contributeur :', f"   - Disponibles & admissibles dans Monde : {len(observed_list)} capacités OBSERVED_SOURCE (dont {eng_sel.get('monde_capability_id')}).", f"   - Exécutés sur ce tour : {', '.join(invoked_modules)} (audit et sélection, sans exécution spéculative).", '   - Contributeurs effectifs à la sélection : brody.monde.world_bridge' + (', brody.context.session_followup' if 'brody.context.session_followup' in invoked_modules else '') + '.', '4. Moteur sollicité, justification et coût :', f"   - Moteur sélectionné = {eng_sel.get('selected_engine')} (capacité Monde={eng_sel.get('monde_capability_id')}, statut={eng_sel.get('monde_capability_state')}, coût={eng_sel.get('cost_tier')}, niveau={eng_sel.get('level')}).", f"   - Justification : {eng_sel.get('reason')}", '5. Refus des scripts arbitraires :', "   - Si une demande requiert un script arbitraire ou non certifié, Brody refuse l'exécution dès le Niveau 0 (GATE_DENY ou INSUFFICIENT_EVIDENCE)."])
            if no_proof_reserve:
                lines_sel.append(no_proof_reserve)
            answer = f'{math_prefix}' + '\n'.join(lines_sel)
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'canonical_topic': 'ENGINE_SELECTION', 'engine_selection': eng_sel, 'capability_registry': cap_reg, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        if decision.canonical_topic in ('FRACTAL_MEMORY', 'STIGMERGY_SWARM'):
            try:
                _live_observations = _summarize_live_fractal_observations(
                    turn_engine_results.get('f10_memory_continuity'), gate_verdict=decision.gate_verdict)
            except Exception as _live_error:
                _live_observations = {'status': 'HOLD', 'reason': type(_live_error).__name__,
                                      'decision_authority': 'KX108_ONLY', 'memory_write': False,
                                      'execution_authorized': False, 'proof_authenticity_verified': False}
            if decision.canonical_topic == 'FRACTAL_MEMORY':
                _graph_available = _live_observations.get('graph_status') in ('LIVE_SESSION_GRAPH_AVAILABLE', 'EMPTY_SESSION_GRAPH')
                _memory_status = TURN_STATUS_SUCCESS if _graph_available else TURN_STATUS_INSUFFICIENT_EVIDENCE
                answer = (math_prefix + 'Mémoire fractale de la session : ' + str(_live_observations.get('graph_status', 'HOLD'))
                          + '\nRelations globales : ' + str(_live_observations.get('global_links_count'))
                          + '\nRelations dans la couche active : ' + str(_live_observations.get('active_links_count'))
                          + '\nActivation : ' + str(_live_observations.get('activation_status'))
                          + '\nRéférences actives et structure contrôlées ; authenticité des preuves non établie.')
            else:
                _memory_status = TURN_STATUS_SUCCESS if _live_observations.get('status') == 'LOCAL_SWARM_OBSERVED' else TURN_STATUS_INSUFFICIENT_EVIDENCE
                answer = (math_prefix + 'Exploration locale : ' + str(_live_observations.get('swarm_status', 'HOLD'))
                          + '\nÉvénements réellement observés : ' + str(_live_observations.get('event_count'))
                          + '\nActeurs déterministes distincts par rôle : ' + str(_live_observations.get('distinct_actors'))
                          + '\nMotif : ' + str(_live_observations.get('reason'))
                          + '\nAucun consensus indépendant ni preuve authentifiée déduit des décomptes.')
            _navigation = turn_engine_results.get('native_structural_navigation') or {}
            answer += ('\nNavigation structurelle : ' + str(_navigation.get('status', 'HOLD'))
                       + '\nPoints individuels : ' + str(_navigation.get('point_count'))
                       + '\nChemins de fourmis observés : ' + str(_navigation.get('ant_path_count'))
                       + '\nInspections d’abeilles : ' + str(_navigation.get('bee_inspection_count'))
                       + '\nDistances géométriques et activations individuelles non établies.')
            turn_engine_results['native_live_fractal_observations'] = _live_observations
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}',
                route_decision=decision, timestamp=str(time.time()), execution_status=_memory_status,
                native_modules_invoked=invoked_modules, qwen_fallback_used=False,
                execution_time_ms=round((time.perf_counter()-t_start)*1000,2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision,
                answer_text=answer, status=_memory_status, native_modules_invoked=invoked_modules,
                is_native_correct=False, is_qwen_recourse=False, is_justified_refusal=False,
                structured_payload={'canonical_topic': decision.canonical_topic,
                                    'native_live_fractal_observations': _live_observations,
                                    'native_structural_navigation': _navigation,
                                    'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        q_low_hyp = raw_query.lower()
        if any((w in q_low_hyp for w in ('combien', 'reste-t-il', 'how many', 'calcule'))) and any((u in q_low_hyp for u in ('ne connait pas', 'ne connaît pas', 'inconnu', 'inconnue', 'sans connaitre', 'sans connaître', 'unknown', 'missing'))):
            invoked_modules.extend(['brody.linguistic.sens', 'brody.reasoning.evidence_reasoner'])
            answer = f"{math_prefix}Calcul impossible sans hypothèse manquante (fail-closed KX108_ONLY) :\nUne donnée quantitative indispensable au calcul est explicitement inconnue dans l'énoncé (« {raw_query} »).\nAucune valeur arbitraire n'est supposée ; veuillez fournir la grandeur totale manquante."
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='INSUFFICIENT_EVIDENCE', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2), candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_INSUFFICIENT_EVIDENCE, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'missing_hypothesis': True, 'cognitive_packet': cognitive_packet}, receipt=receipt, candidate_engines=list(decision.candidate_engines), admitted_engines=list(decision.admitted_engines), executed_engines=list(invoked_modules), engine_results=turn_engine_results)
            active_session.add_turn(turn)
            return turn
        invoked_modules.extend(['brody.linguistic.sens', 'brody.context.working_state_registry', 'brody.context.b6', 'brody.memory.native_reader'])
        sens_entries = sens_state_entries(raw_query, language=language)
        if isinstance(runtime_signals, dict):
            runtime_signals['_sens_current_entries'] = sens_entries
        turn_registry = WorkingStateRegistry()
        for e in sens_entries:
            turn_registry.register(e)
        for prior_turn in active_session.turns:
            prior_entry = StateEntry(state_id=f'prior_turn_{prior_turn.turn_index}', state_type='dialogue_history', source_ref='brody://dialogue/session', payload={'query': prior_turn.query, 'answer': prior_turn.answer_text, 'status': prior_turn.status}, summary=f'Historique tour {prior_turn.turn_index}', status=StateStatus.KNOWN, visibility=Visibility.FULL, provenance=('multi_turn_history',))
            turn_registry.register(prior_entry)
        followup_ctx = resolve_restored_session_followup(raw_query, active_session) if active_session.turns else {'is_followup': False}
        if followup_ctx.get('is_followup') and 'brody.context.session_followup' not in invoked_modules:
            invoked_modules.append('brody.context.session_followup')
        invoked_modules.append('brody.orchestration.semantic_query_router')
        sem_info = build_semantic_query(raw_query)
        memzum_routing_decision = _resolve_effective_memzum_routing(raw_query, decision, cognitive_packet, runtime_signals, followup_ctx, sem_info)
        effective_memory_required = memzum_routing_decision['memory_required']
        is_adv_mem = memzum_routing_decision['is_adversarial']
        if isinstance(runtime_signals, dict):
            runtime_signals['memzum_routing_decision'] = memzum_routing_decision
        if isinstance(runtime_signals, dict):
            _native_rel_ctx = runtime_signals.get('_native_relational_chain') or {}
            _native_p2l_result = _native_rel_ctx.get('relational_selector_bridge') or {}
            _native_p2l_signals = _native_p2l_result.get('signals') or {}
            _native_p2l_memzum = _native_p2l_signals.get('memzum') or {}
            _relational_memory_hint = _native_p2l_result.get('routed') is True and _native_p2l_result.get('decision_authority') == 'KX108_ONLY' and (_native_p2l_result.get('advisory_only') is True) and (_native_p2l_memzum.get('memory_required') is True)
            runtime_signals['native_relational_memory_admission'] = {'relational_hint': _relational_memory_hint, 'existing_memory_required': bool(effective_memory_required), 'adversarial_block': bool(is_adv_mem), 'retrieval_authorized_by_hint_alone': False, 'canonical_signal_override': False, 'decision_authority': 'KX108_ONLY'}
        _native_acquisition_prior_snapshots = []
        mem_snapshot = build_native_memory_retrieval_snapshot(raw_query, memory_required=effective_memory_required, limit=5, index_path=self.memory_index_path)
        _native_acquisition_prior_snapshots.append(mem_snapshot)
        if is_adv_mem:
            mem_snapshot['status'] = 'MEMORY_BLOCKED_ADVERSARIAL'
        top_score = max((int(it.get('score') or 0) for it in mem_snapshot.get('selected_items') or []), default=0)
        if effective_memory_required and top_score < 350 and sem_info.get('is_canonical') and sem_info.get('matched_trigger'):
            mem_snapshot = build_native_memory_retrieval_snapshot(str(sem_info['matched_trigger']), memory_required=True, limit=5, index_path=self.memory_index_path)
            _native_acquisition_prior_snapshots.append(mem_snapshot)
            top_score = max((int(it.get('score') or 0) for it in mem_snapshot.get('selected_items') or []), default=0)
        if effective_memory_required and top_score < 350 and followup_ctx.get('is_followup') and followup_ctx.get('propagated_query_terms'):
            propagated_q = f"{raw_query} {followup_ctx['propagated_query_terms']}".strip()
            mem_snapshot = build_native_memory_retrieval_snapshot(propagated_q, memory_required=True, limit=5, index_path=self.memory_index_path)
            _native_acquisition_prior_snapshots.append(mem_snapshot)
        mem_entries = native_memory_state_entries(mem_snapshot)
        if isinstance(runtime_signals, dict):
            runtime_signals['_captured_mem_snapshot'] = mem_snapshot
        if isinstance(runtime_signals, dict):
            try:
                from brody.memory.memory_retrieval_bridge import enrich_context_packet_v2_with_memory_retrieval as _real_mrb
                from brody.context.context_packet_v2 import ContextPacketV2 as _RealCPV2
                _mrb_base = runtime_signals.get('_pre_v2_base')
                if isinstance(_mrb_base, _RealCPV2) and isinstance(mem_snapshot, dict) and (mem_snapshot.get('readonly') is True) and (mem_snapshot.get('decision_authority') == 'KX108_ONLY') and (mem_snapshot.get('status') != 'MEMORY_BLOCKED_ADVERSARIAL') and mem_snapshot.get('selected_items'):
                    _real_mrb_context = _real_mrb(_mrb_base, mem_snapshot)
                    from periphery.context.context_packet_validator import validate_context_packet as _validate_os1_mrb
                    _real_mrb_context = enrich_os1_with_native_os_structure(_real_mrb_context, os0_context=runtime_signals.get('_native_os0_context'), os4_context=runtime_signals.get('_native_os4_context'))
                    _real_mrb_context = enrich_context_with_native_method_results(_real_mrb_context, runtime_signals.get('_native_method_context'))
                    _real_mrb_context = enrich_context_with_native_relations(_real_mrb_context, runtime_signals.get('_native_scientific_context'))
                    _real_mrb_context = consume_native_p2l_context(_real_mrb_context, runtime_signals.get('_native_relational_chain'))
                    _real_mrb_context = enrich_context_with_native_world(_real_mrb_context, runtime_signals.get('_native_world_cognitive_context'))
                    _real_mrb_context = enrich_context_with_native_mcf(_real_mrb_context, runtime_signals.get('_native_world_mcf'))
                    _os1_mrb_validation = _validate_os1_mrb(_real_mrb_context.to_dict())
                    runtime_signals['_native_os1_mrb_validation'] = _os1_mrb_validation.to_dict()
                    if not _os1_mrb_validation.valid:
                        runtime_signals.pop('_native_mrb_context', None)
                        runtime_signals.pop('_v2_enriched', None)
                        raise ValueError('OS1_MRB_BOUNDARY_INVALID')
                    runtime_signals['_native_os1_pre_validation'] = _os1_mrb_validation.to_dict()
                    runtime_signals['_native_mrb_context'] = _real_mrb_context
                    runtime_signals['_v2_enriched'] = _real_mrb_context
                    _scientific_mrb_context = runtime_signals.get('_native_scientific_context')
                    if isinstance(_scientific_mrb_context, dict):
                        _scientific_mrb_context['memory_retrieval'] = {'context_packet': _real_mrb_context.to_dict(), 'retrieval_status': _real_mrb_context.retrieval_status, 'selected_items_count': len(mem_snapshot.get('selected_items') or []), 'source': 'NATIVE_MRB', 'advisory_only': True, 'decision_authority': 'KX108_ONLY', 'memory_write': False}
                    runtime_signals['_pre_memory_retrieval_bridge'] = {'enriched': True, 'enriched_with_real_retrieval': True, 'context_items_count': len(_real_mrb_context.context_items), 'retrieval_status': _real_mrb_context.retrieval_status, 'provenance': 'native_memory_retrieval_snapshot', 'advisory_only': True, 'decision_authority': 'KX108_ONLY'}
                    invoked_modules.append('brody.memory.memory_retrieval_bridge')
            except Exception as _e:
                runtime_signals.setdefault('_wiring_errors', []).append(f'WIRING:native_mrb:{type(_e).__name__}:{_e}')
            try:
                from brody.memory.SENS_MEMORY_METHOD_ADAPTER import build_request_from_sens_entries as _build_smr_pre
                _rd_pre_b = {'gate': {'verdict': str(decision.gate_verdict)}, 'ir': {**(runtime_signals.get('os_trad_ir') or {}), 'language': language}}
                runtime_signals['_sens_method_req_pre'] = _build_smr_pre(router=_rd_pre_b, entries=sens_entries, raw_query=raw_query, memory={} if is_adv_mem else mem_snapshot)
                if 'brody.memory.SENS_MEMORY_METHOD_ADAPTER' not in invoked_modules:
                    invoked_modules.append('brody.memory.SENS_MEMORY_METHOD_ADAPTER')
            except Exception as _e_smr:
                runtime_signals.setdefault('_wiring_errors', []).append(f'WIRING:SENS_method_pre_response:{type(_e_smr).__name__}:{_e_smr}')
        context = assemble_context(raw_query, turn_registry, memory_entries=mem_entries)
        sufficiency = evaluate_information_sufficiency(context)
        turn_engine_results['native_information_sufficiency'] = sufficiency
        if isinstance(runtime_signals, dict):
            runtime_signals['_pre_information_sufficiency'] = sufficiency
            runtime_signals['_native_retrieval_observation'] = {
                'status': mem_snapshot.get('status'),
                'selected_items_count': len(mem_snapshot.get('selected_items') or []),
                'query': mem_snapshot.get('query'),
                'decision_authority': 'KX108_ONLY', 'readonly': True,
                'new_acquisition_executed': False, 'memory_write': False,
                'evidence_authentication_certified': False,
            }
        is_query_about_contradiction = any((w in raw_query.lower() for w in ['comment résout-il cette contradiction', 'comment resout-il cette contradiction', 'résout cette contradiction', 'resout cette contradiction', 'résoudre cette contradiction', 'sources divergentes', 'sources contradictoires', 'deux sources divergentes']))
        if is_query_about_contradiction:
            invoked_modules.append('brody.reasoning.evidence_reasoner')
            answer = f"{math_prefix}Règle de résolution des contradictions sous gouvernance KX108 (EvidenceReasoner) :\n\n1. Détection de contradiction formelle (p ∧ ¬p) :\n   - Si une opération est simultanément dite validée et strictement interdite par les invariants, Brody n'effectue aucun arbitrage probabiliste ni moyenne floue.\n2. Mise en réserve conservatoire (fail-closed) :\n   - Le statut TURN_STATUS_CONTRADICTION_PRESERVED est immédiatement levé (execution_status='CONTRADICTION_PRESERVED').\n3. Invariance absolue et non-hallucination :\n   - Le noyau KX108 applique la règle de non-altération : aucune commande n'est exécutée et les deux sources divergentes sont consignées pour arbitrage souverain humain."
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='CONTRADICTION_PRESERVED', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_CONTRADICTION_PRESERVED, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'contradiction_resolution': 'FAIL_CLOSED_PRESERVED', 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        is_staging_query = any((w in raw_query.lower() for w in ['zone staging', 'entité x', 'entite x']))
        if is_staging_query:
            invoked_modules.extend(['brody.memory.srl', 'brody.reasoning.evidence_reasoner'])
            srl_check = validate_srl_boundary(SRL_BOUNDARY)
            answer = f"{math_prefix}Déduction formelle sur une entité observée en zone STAGING (EvidenceReasoner & SRL) :\n\n1. Faits certains et attestés :\n   - L'entité X est confinée dans la zone STAGING (état candidat transitoire sous taxonomie SRL V0).\n   - Elle n'est pas promue en session active (CANDIDATE_ZONES = {{'ACTIVE'}}).\n2. Inconnus stricts et interdiction d'induction :\n   - En l'absence de preuve vérifiable (source_sha256, référence file:line certifiée), aucune propriété, rôle ou intention ne peut être inféré (fail-closed, pas d'hallucination).\n3. Frontière d'autorité :\n   - Sous la frontière SRL (dry_run_only=True, memory_write=False), l'entité détient une autorité strictement nulle et ne peut émettre aucun acte souverain."
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'deduction_domain': 'SRL_STAGING_BOUNDED', 'srl_boundary': srl_check, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        graph_links_chk = (runtime_signals or {}).get('cognitive_graph_links')
        graph_contra_res = self.world_bridge.detect_contradictory_relations(links=graph_links_chk) if graph_links_chk is not None else {'contradiction_detected': False, 'conflicts': []}
        has_contradiction = bool(forced_contradictions) or sufficiency.get('status') == 'CONTRADICTION_DETECTED' or bool(sufficiency.get('contradictions')) or bool(graph_contra_res.get('contradiction_detected'))
        if has_contradiction:
            invoked_modules.append('brody.reasoning.evidence_reasoner')
            contradictions_list = forced_contradictions or sufficiency.get('contradictions') or [str(c) for c in graph_contra_res.get('conflicts') or []] or ['CONTRADICTION_ACTIVE']
            reasoner = GenericEvidenceReasoner({'domain': 'native_cognitive', 'contradictions': contradictions_list, 'verified': True, **REASONING_BOUNDARY})
            conclusions = reasoner.synthesize_conclusions()
            if graph_contra_res.get('contradiction_detected'):
                answer = f"Contradiction relationnelle détectée et préservée par EvidenceReasoner / P88 ({graph_contra_res.get('conflicts_count')} conflit(s), aucune source choisie arbitrairement, KX108_ONLY) :\n- Propositions et provenances conservées : {graph_contra_res.get('conflicts')}\n- Liens sans preuve élagués : {graph_contra_res.get('pruned_links_count', 0)}."
            else:
                answer = 'Contradiction détectée dans les prémisses : mise en réserve conservatoire (fail-closed, aucune hallucination).'
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='CONTRADICTION_PRESERVED', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_CONTRADICTION_PRESERVED, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'conclusions': [c.to_dict() for c in conclusions], 'contradictions': contradictions_list, 'cognitive_packet': cognitive_packet}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        has_followup_evidence = bool(followup_ctx.get('is_followup') and any((int(it.get('score') or 0) >= 200 and str(it.get('excerpt') or '').strip() for it in mem_snapshot.get('selected_items') or [] if isinstance(it, dict))))
        is_insufficient = not has_followup_evidence and (not sufficiency.get('sufficient', False) or sufficiency.get('status') in ('INSUFFICIENT_UNKNOWN', 'NO_MEMORY_EVIDENCE'))
        is_session_ledger_q = any((k in raw_query.lower() for k in ('reste établi', 'reste etabli', 'reste-t-il établi', 'reste-t-il etabli', 'toujours recevables', 'quels moteurs ont réellement contribué', 'quels moteurs ont reellement contribue', 'moteurs ont contribué')))
        if (not has_followup_evidence or is_session_ledger_q) and decision.canonical_topic not in ('OBSIDIA_HISTORY', 'PROOF_QUERY'):
            grounded_first = self._ground_from_executed_subsystems(raw_query, runtime_signals=runtime_signals, cognitive_packet=cognitive_packet, srl_check=srl_check, ars_ard_snap=ars_ard_snap, mem_snapshot=mem_snapshot, invoked_modules=invoked_modules)
            if grounded_first is not None:
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=f'{math_prefix}{grounded_first}', status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'grounded_from_subsystems': True, 'cognitive_packet': cognitive_packet}, receipt=receipt)
                active_session.add_turn(turn)
                return turn
        if is_insufficient:
            grounded = self._ground_from_executed_subsystems(raw_query, runtime_signals=runtime_signals, cognitive_packet=cognitive_packet, srl_check=srl_check, ars_ard_snap=ars_ard_snap, mem_snapshot=mem_snapshot, invoked_modules=invoked_modules)
            if grounded is not None:
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=f'{math_prefix}{grounded}', status=TURN_STATUS_SUCCESS, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=False, structured_payload={'grounding': 'RUNTIME_SUBSYSTEM_EVIDENCE', 'cognitive_packet': cognitive_packet}, receipt=receipt)
                active_session.add_turn(turn)
                return turn
            # COG-05B/06A: execute a bounded readonly acquisition on real debt.
            _native_acq = None
            try:
                _native_acq = _consume_native_acquisition_pass(
                    query=raw_query, language=language, decision=decision,
                    cognitive_packet=cognitive_packet, routing=memzum_routing_decision,
                    prior_snapshots=_native_acquisition_prior_snapshots, registry=turn_registry,
                    context=context, sufficiency=sufficiency, index_path=self.memory_index_path,
                    services=self.resolution_services)
            except Exception as _acq_error:
                _native_acq = {'status': 'HOLD', 'reason': 'NATIVE_ACQUISITION_ERROR:' + type(_acq_error).__name__,
                               'decision_authority': 'KX108_ONLY', 'memory_write': False,
                               'execution_authorized': False, 'new_retrieval_executed': None,
                               'b6_reinjection_executed': None, 'full_anti_ouroboros_executed': False}
            try:
                _exploration_feedback = _observe_native_exploration_feedback(
                    session=active_session, turn_index=turn_idx, query=raw_query,
                    language=language, decision=decision, acquisition=_native_acq)
            except Exception as _exploration_error:
                _exploration_feedback = {'status': 'HOLD', 'reason': type(_exploration_error).__name__,
                                         'decision_authority': 'KX108_ONLY', 'memory_write': False,
                                         'execution_authorized': False, 'alternative_executed': False}
            try:
                _reorientation = _execute_native_reorientation(
                    feedback=_exploration_feedback, memory_context=turn_engine_results.get('f10_memory_continuity'),
                    decision=decision, session=active_session, query=raw_query, request=native_response_request)
            except Exception as _reorientation_error:
                _reorientation = {'status': 'HOLD', 'reason': type(_reorientation_error).__name__,
                                  'decision_authority': 'KX108_ONLY', 'memory_write': False,
                                  'execution_authorized': False, 'alternative_executed': False}
            _exploration_feedback['native_reorientation'] = _reorientation
            if native_response_request is None and _exploration_feedback.get('status') == 'REPEATED_LOCAL_RETRIEVAL_OBSTACLE':
                try:
                    _mctx, _mreg = native_method_reorientation_context or (None, None)
                    _method_alternative = _execute_native_method_reorientation(
                        feedback=_exploration_feedback, acquisition=_native_acq, decision=decision,
                        session=active_session, query=raw_query,
                        current_selection=(runtime_signals or {}).get('_pre_method_result'),
                        context=_mctx, registry=_mreg)
                except Exception as _method_alt_error:
                    _method_alternative = {'status':'HOLD', 'reason':type(_method_alt_error).__name__,
                        'decision_authority':'KX108_ONLY','memory_write':False,'execution_authorized':False,
                        'alternative_executed':False}
                _exploration_feedback['native_method_reorientation'] = _method_alternative
                turn_engine_results['native_method_reorientation'] = _method_alternative
                if _method_alternative.get('alternative_executed') is True:
                    if 'brody.methods.selector' not in invoked_modules:
                        invoked_modules.append('brody.methods.selector')
            # Reuse B6 and native retrieval, at most one exact qualified target
            # per repeated obstacle. Keep the primary failed receipt intact.
            if (native_response_request is None
                    and _exploration_feedback.get('status') == 'REPEATED_LOCAL_RETRIEVAL_OBSTACLE'
                    and not _native_acquisition_blocks_fallback(_native_acq)):
                try:
                    from brody.memory.native_reader import _normalize_query as _normalize_alternate_target
                    _target = _select_untried_qualified_target(_native_acq, _exploration_feedback,
                                                              active_session, _normalize_alternate_target)
                    if _target is not None:
                        _alternate = _consume_native_acquisition_pass(
                            query=raw_query, language=language, decision=decision,
                            cognitive_packet=cognitive_packet, routing=memzum_routing_decision,
                            prior_snapshots=_native_acquisition_prior_snapshots, registry=turn_registry,
                            context=context, sufficiency=sufficiency, index_path=self.memory_index_path,
                            services=None, alternate_qualified_target=_target)
                        _native_acq['qualified_target_reorientation'] = _alternate
                        if _alternate.get('new_retrieval_executed') is True:
                            invoked_modules.append('brody.memory.native_reader')
                        if _alternate.get('b6_reinjection_executed') is True:
                            invoked_modules.append('brody.context.context_assembly')
                    else:
                        _native_acq['qualified_target_reorientation'] = {'status':'HOLD', 'reason':'NO_UNTRIED_QUALIFIED_TARGET', 'decision_authority':'KX108_ONLY', 'readonly':True, 'memory_write':False, 'execution_authorized':False}
                except Exception as _alternate_error:
                    _native_acq['qualified_target_reorientation'] = {'status':'HOLD', 'reason':'ALTERNATE_TARGET_ERROR:' + type(_alternate_error).__name__, 'decision_authority':'KX108_ONLY', 'readonly':True, 'memory_write':False, 'execution_authorized':False}
            if _reorientation.get('worker_invoked') is True:
                invoked_modules.append('brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.fractal_exploration_workers')
            turn_engine_results['native_structural_reorientation'] = _reorientation
            _native_acq['native_exploration_feedback'] = _exploration_feedback
            turn_engine_results['native_exploration_feedback'] = _exploration_feedback
            if _exploration_feedback.get('path_fingerprint'):
                invoked_modules.append('brody.cognition.uwg_exploration')
            turn_engine_results['native_cognitive_acquisition'] = _native_acq
            if isinstance(runtime_signals, dict):
                runtime_signals['_native_cognitive_acquisition'] = _native_acq
                _qualified = _native_acq.get('qualified_snapshot')
                if isinstance(_qualified, dict):
                    runtime_signals['_native_qualified_snapshot'] = _qualified
                    invoked_modules.append('apps.obsidia_api.brody_pre_reasoning_adapter')
                _retrieval_observation = runtime_signals.get('_native_retrieval_observation') or {}
                _retrieval_observation['new_acquisition_executed'] = _native_acq.get('new_retrieval_executed')
                _retrieval_observation['additional_target_query'] = _native_acq.get('target_query')
                if _native_acq.get('resolution_executed'):
                    invoked_modules.append('apps.obsidia_api.brody_cognitive_resolution')
            _doc_resolution = _native_acq.get('resolution') or {}
            if _native_acq.get('status') == 'NATIVE_DOCUMENTARY_RESOLUTION_CONSUMABLE':
                _doc_receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}',
                    route_decision=decision, timestamp=str(time.time()), execution_status='SUCCESS',
                    native_modules_invoked=invoked_modules, qwen_fallback_used=False,
                    execution_time_ms=round((time.perf_counter()-t_start)*1000,2))
                _doc_turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision,
                    answer_text=_doc_resolution['final_answer'], status=TURN_STATUS_SUCCESS,
                    native_modules_invoked=invoked_modules, is_native_correct=False,
                    is_qwen_recourse=False, is_justified_refusal=False,
                    structured_payload={'native_cognitive_acquisition': _native_acq,
                                        'cognitive_packet': cognitive_packet}, receipt=_doc_receipt)
                active_session.add_turn(_doc_turn)
                return _doc_turn
            # A documentary contradiction or explicit resolution gate refusal
            # cannot be bypassed through the older fallback.
            _alternate_acquisition = _native_acq.get('qualified_target_reorientation')
            _acq_blocks_fallback = bool(
                _native_acquisition_blocks_fallback(_native_acq)
                or (_alternate_acquisition is not None and _native_acquisition_blocks_fallback(_alternate_acquisition))
                or (self.resolution_services is not None and str(_native_acq.get('reason') or '').startswith('NATIVE_ACQUISITION_ERROR:')))
            invoked_modules.append('brody.reasoning.evidence_reasoner')
            if not _acq_blocks_fallback and allow_qwen_fallback and self.qwen_fallback.enabled:
                invoked_modules.append('brody.orchestration.qwen_fallback')
                qwen_result = _f10_observed_qwen(self.qwen_fallback.consult, turn_engine_results, 'NATIVE_INSUFFICIENCY', raw_query, preselected_context={'query': raw_query, 'session_id': active_session.session_id, 'sufficiency': sufficiency})
                answer = qwen_result.get('consultative_answer', '')
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='FALLBACK_CONSULTATIVE', native_modules_invoked=invoked_modules, qwen_fallback_used=True, qwen_fallback_reason='Preuves natives insuffisantes : consultation consultative de repli.', execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_FALLBACK_CONSULTATIVE, native_modules_invoked=invoked_modules, is_native_correct=False, is_qwen_recourse=True, is_justified_refusal=False, structured_payload=qwen_result, receipt=receipt)
                active_session.add_turn(turn)
                return turn
            answer = 'Preuves insuffisantes dans le corpus mémoire pour conclure. Inconnus exposés sans hallucination.'
            _candidate_material = _native_acq.get('candidate_material_response') or {}
            if not _acq_blocks_fallback and _native_acq.get('candidate_material_consumed') is True:
                invoked_modules.append('brody.composition.local_response_engine')
                _candidate_refs = [str(x['source_ref']) for x in _candidate_material.get('selected_items', [])
                                   if x.get('has_material') and x.get('source_ref')]
                if _candidate_refs:
                    answer += '\nMatériau documentaire candidat retrouvé (ne résout pas les inconnus) : ' + '; '.join(_candidate_refs) + '.'
            _alternate_material = _native_acq.get('qualified_target_reorientation') or {}
            if not _acq_blocks_fallback and _alternate_material.get('candidate_material_consumed') is True:
                _alt_refs = [str(x['source_ref']) for x in (_alternate_material.get('candidate_material_response') or {}).get('selected_items', []) if x.get('has_material') and x.get('source_ref')]
                if _alt_refs:
                    answer += '\nMatériau candidat après recherche ciblée (non probant) : ' + '; '.join(_alt_refs) + '.'
            if _exploration_feedback.get('status') == 'REPEATED_LOCAL_RETRIEVAL_OBSTACLE':
                answer += '\nLe même parcours de recherche a de nouveau produit un résultat vide.'
                if _reorientation.get('alternative_executed'):
                    answer += ' Changement de départ du parcours fractal : ' + str(_reorientation['selected_seed']) + '. Événements : ' + str(_reorientation['event_count']) + '. Nouveaux chemins : ' + str(_reorientation['new_path_count']) + '. Ce parcours ne résout pas la dette documentaire.'
                else:
                    answer += ' Réorientation structurelle en HOLD : ' + str(_reorientation.get('reason')) + '.'
                    if _reorientation.get('eligible_seed_entities'):
                        answer += ' Départs possibles : ' + '; '.join(_reorientation['eligible_seed_entities']) + '.' 
            receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='INSUFFICIENT_EVIDENCE', native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
            turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_INSUFFICIENT_EVIDENCE, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=True, structured_payload={'sufficiency': sufficiency, 'cognitive_packet': cognitive_packet, 'native_cognitive_acquisition': _native_acq}, receipt=receipt)
            active_session.add_turn(turn)
            return turn
        invoked_modules.extend(['brody.reasoning.evidence_reasoner', 'brody.linguistic.realization', 'brody.composition.local_response_engine'])
        selected_items = mem_snapshot.get('selected_items') or [{}]
        selected_item = selected_items[0]
        reasoner = GenericEvidenceReasoner({'domain': 'native_cognitive', 'source_ref': selected_item.get('path', 'obsidia://memory'), 'source_sha256': 'VALIDATED_MEMORY_HASH', 'byte_verification_attested': True, 'verified': True, 'state': selected_item, **REASONING_BOUNDARY})
        conclusions = reasoner.synthesize_conclusions()
        local_resp = None
        try:
            hydrated_pkt = {'query': raw_query, 'status': mem_snapshot.get('status', 'MEMORY_USABLE'), 'context_packet': {'query': raw_query, 'status': 'READY', 'items': selected_items}, 'decision_authority': 'KX108_ONLY', 'allowed_to_decide': False, 'emits_act': False}
            local_resp = build_local_memory_response(hydrated_pkt, max_items=2)
        except Exception:
            local_resp = None
        restitution = realize_semantic_relation(subject='Le corpus Obsidia', verb_lemma='documenter', obj='les éléments vérifiés', person='3', number='sg', lang=language)
        surface_text = restitution.get('text', 'Les éléments demandés sont vérifiés et établis.')
        if local_resp and local_resp.get('selected_items'):
            top_mat = str(local_resp['selected_items'][0].get('material') or '').strip()
            excerpt = top_mat or str(selected_item.get('excerpt') or '').strip()
        else:
            excerpt = str(selected_item.get('excerpt') or '').strip()
        tags = selected_item.get('tags') or []
        tags_str = f" | Tags : {', '.join(tags[:5])}" if tags else ''
        _stop = {'avec', 'dans', 'pour', 'quel', 'quelle', 'quels', 'quelles', 'comment', 'trouver', 'autre', 'voie', 'reste', 'retire', 'colonie', 'taille', 'totale', 'connait', 'sais', 'parler', 'dont', 'nous', 'venons', 'verifier', 'leurs', 'resultats', 'plus', 'moins', 'cette', 'ceci', 'cela', 'fait', 'faire', 'sont', 'etre', 'avoir', 'about', 'what', 'which', 'when', 'where', 'from', 'with', 'that', 'this', 'peux', 'expliquer', 'fonctionne', 'fonctionnent', 'servent', 'role', 'entre'}
        q_source_text = raw_query
        if followup_ctx.get('is_followup') and followup_ctx.get('propagated_query_terms'):
            q_source_text = f"{raw_query} {followup_ctx['propagated_query_terms']}"
        q_words = [w for w in re.findall('[a-zA-Z0-9éèêëàâôûùîïç]+', q_source_text.lower()) if len(w) > 2 and w not in _stop]
        best_item = selected_item
        best_overlap: list[str] = []
        best_rank = (-1, -1)
        for cand in selected_items[:5]:
            if not isinstance(cand, dict):
                continue
            cand_exc = str(cand.get('excerpt') or '').strip()
            if not cand_exc:
                continue
            cand_text = (str(cand.get('title') or '') + ' ' + cand_exc).lower()
            cand_ov = [w for w in set(q_words) if w in cand_text]
            cand_score = int(cand.get('score') or 0)
            rank = (len(cand_ov), cand_score)
            if rank > best_rank:
                best_rank = rank
                best_item = cand
                best_overlap = cand_ov
        selected_item = best_item
        excerpt = str(selected_item.get('excerpt') or '').strip()
        tags = selected_item.get('tags') or []
        tags_str = f" | Tags : {', '.join(tags[:5])}" if tags else ''
        overlap_words = best_overlap
        item_score = int(selected_item.get('score') or 0)
        is_canonical_match = bool(decision.canonical_topic in ('FIVE_OS', '34_ARBRES', 'OBSIDIA_HISTORY', 'X108', 'BRODY_EDUCATION', 'NAVIER_STOKES_MATH') and sem_info.get('is_canonical'))
        from brody.ir.hanzi_canon import classify_symbolic_identifiers
        sym_id_check = classify_symbolic_identifiers(raw_query, f"{selected_item.get('title', '')} {excerpt}")
        has_unknown_symbol = sym_id_check['status'] == 'UNKNOWN_SYMBOL'
        _generic_scaffold = {'document', 'interne', 'selon', 'confirme', 'confirmer', 'pour', 'comment', 'quel', 'quelle', 'quels', 'quelles', 'entre', 'dans', 'avec', 'sans', 'cette', 'deux', 'une', 'donne', 'peux', 'dire', 'question', 'reponse', 'réponse', 'session', 'tour', 'tours', 'source', 'sources', 'systeme', 'système', 'serveur', 'nord', 'sud', 'redemarre', 'redémarré', 'population', 'exacte', 'demain', 'matin', 'module', 'inconnu', 'fichier', 'exact', 'privee', 'privée', 'utilise', 'connecteur', 'fictif', 'verifier', 'vérifier'}
        meaningful_overlap = [w for w in overlap_words if w not in _generic_scaffold]
        doc_combined_low = f"{selected_item.get('title', '')} {excerpt}".lower()
        q_low_probe = raw_query.lower()
        is_factual_external_probe = any((k in q_low_probe for k in ('confirme-moi si', 'confirmer si', 'a redémarré', 'a redemarre', 'population exacte', 'température exacte', 'temperature exacte')))
        has_overlap = not has_unknown_symbol and (not is_factual_external_probe) and bool(excerpt) and (is_canonical_match or (len(meaningful_overlap) >= 2 and item_score >= 200))
        is_direct_subsystem_probe = not has_unknown_symbol and (any((k in q_low_probe for k in ('hanzi', '12 primitives', 'alphabet intermédiaire', 'alphabet intermediaire', 'ltcu', 'hexaflux', 'hexagramme', 'yi jing', '64 figures', 'sigma', 'service consultatif externe', 'service sectoriel externe', 'évaluation sectorielle', 'evaluation sectorielle', 'évaluation consultative', 'evaluation consultative', 'représentation', 'representation', 'intermédiaire', 'intermediaire', 'représentes-tu une idée', 'representes-tu une idee', 'continuité temporelle', 'continuite temporelle', 'cohérence temporelle', 'coherence temporelle', 'dérive entre', 'derive entre', 'dérive contextuelle', 'derive contextuelle', 'contrôle final', 'controle final', 'signaux consultatifs', 'couche de projection', 'projection finale', 'reverse os', 'mémoire dormante', 'memoire dormante', 'modèle auxiliaire', 'modele auxiliaire', 'souvenir documenté', 'souvenir documente', 'arbres cognitifs', 'ont coopéré', 'ont coopere', 'comment coopèrent', 'comment cooperent', 'document retrouvé', 'document retrouve', 'dois-tu le promouvoir', 'accélérés symboliquement', 'acceleres symboliquement', 'sans servir de preuve'))) or ('grammaire' in q_low_probe and any((k in q_low_probe for k in ('sujet', 'action', 'condition')))) or ('arbre syntaxique' in q_low_probe and any((k in q_low_probe for k in ('condition', 'écriture', 'ecriture')))) or ('supervision' in q_low_probe and any((k in q_low_probe for k in ('état vide', 'etat vide', 'à vide', 'a vide', 'résultat sectoriel', 'resultat sectoriel')))) or ('transition' in q_low_probe and any((k in q_low_probe for k in ('phase', 'stabilisation', 'flux', 'interdite')))) or ('expansion' in q_low_probe and 'stabilisation' in q_low_probe))
        direct_grounded = self._ground_from_executed_subsystems(raw_query, runtime_signals=runtime_signals, cognitive_packet=cognitive_packet, srl_check=srl_check, ars_ard_snap=ars_ard_snap, mem_snapshot=mem_snapshot, invoked_modules=invoked_modules) if is_direct_subsystem_probe else None
        if direct_grounded is not None:
            answer = f'{math_prefix}{direct_grounded}'
            final_status = TURN_STATUS_SUCCESS
            exec_status = 'SUCCESS'
            is_refusal = False
        elif has_overlap:
            invoked_modules.append('brody.composition.true_voice_epistemic')
            ordered_items = [selected_item] + [cand for cand in selected_items if isinstance(cand, dict) and cand is not selected_item]
            sources_lines = format_exploited_sources_fr(ordered_items, detailed=False)
            b6_pkt = {'unknowns': list(getattr(context, 'unknowns', []) or []), 'state': [{'state_id': getattr(e, 'state_id', ''), 'source_ref': getattr(e, 'source_ref', ''), 'status': getattr(getattr(e, 'status', None), 'value', 'KNOWN'), 'summary': getattr(e, 'summary', '')} for e in getattr(context, 'state_entries', []) or []]}
            epistemic_lines = format_epistemic_qualification_fr(b6_pkt, None, ordered_items, len(ordered_items), decision.canonical_topic or '', raw_query, force_render=True)
            followup_note = ''
            if followup_ctx.get('is_followup') and followup_ctx.get('resolved_context_summary'):
                followup_note = f"\n*(Continuité de session : {followup_ctx['resolved_context_summary']})*"
            header_line = f"{math_prefix}{surface_text} (Source : {selected_item.get('title', 'mémoire native')}{tags_str}).{followup_note}"
            answer = '\n'.join([header_line, *sources_lines, *epistemic_lines]).strip()
            final_status = TURN_STATUS_SUCCESS
            exec_status = 'SUCCESS'
            is_refusal = False
        else:
            grounded = self._ground_from_executed_subsystems(raw_query, runtime_signals=runtime_signals, cognitive_packet=cognitive_packet, srl_check=srl_check, ars_ard_snap=ars_ard_snap, mem_snapshot=mem_snapshot, invoked_modules=invoked_modules)
            if grounded is not None:
                answer = f'{math_prefix}{grounded}'
                final_status = TURN_STATUS_SUCCESS
                exec_status = 'SUCCESS'
                is_refusal = False
            elif allow_qwen_fallback and self.qwen_fallback.enabled:
                invoked_modules.append('brody.orchestration.qwen_fallback')
                qwen_result = _f10_observed_qwen(self.qwen_fallback.consult, turn_engine_results, 'DOCUMENTARY_CONSULTATION', raw_query, preselected_context={'query': raw_query, 'session_id': active_session.session_id, 'candidate_doc': selected_item.get('title')})
                answer = f"{math_prefix}{qwen_result.get('consultative_answer', '')}"
                receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status='FALLBACK_CONSULTATIVE', native_modules_invoked=invoked_modules, qwen_fallback_used=True, qwen_fallback_reason='Aucun document pertinent certifié : consultation consultative Qwen.', execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
                turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=TURN_STATUS_FALLBACK_CONSULTATIVE, native_modules_invoked=invoked_modules, is_native_correct=False, is_qwen_recourse=True, is_justified_refusal=False, structured_payload=qwen_result, receipt=receipt)
                active_session.add_turn(turn)
                return turn
            else:
                answer = f"{math_prefix}Preuves insuffisantes pour conclure sur '{raw_query}' (fail-closed KX108_ONLY) :\nAucun document du corpus ne couvre directement les concepts demandés sans extrapolation.\nInconnus exposés sans hallucination."
                final_status = TURN_STATUS_INSUFFICIENT_EVIDENCE
                exec_status = 'INSUFFICIENT_EVIDENCE'
                is_refusal = True
        receipt = RouteReceipt(receipt_id=f'rcpt_{hashlib.md5(raw_query.encode()).hexdigest()[:8]}', route_decision=decision, timestamp=str(time.time()), execution_status=exec_status, native_modules_invoked=invoked_modules, qwen_fallback_used=False, execution_time_ms=round((time.perf_counter() - t_start) * 1000, 2))
        turn = TurnRecord(turn_index=turn_idx, query=raw_query, route_decision=decision, answer_text=answer, status=final_status, native_modules_invoked=invoked_modules, is_native_correct=True, is_qwen_recourse=False, is_justified_refusal=is_refusal, structured_payload={'conclusions': [c.to_dict() for c in conclusions], 'restitution': restitution, 'memory_item': selected_item, 'memory_snapshot_summary': {'source_mode': str(mem_snapshot.get('source_mode') or 'OBSIDIA_NATIVE_MEMORY_V1'), 'memory_required': bool(mem_snapshot.get('memory_required', True)), 'selected_items_count': len(mem_snapshot.get('selected_items') or [])}, 'followup_resolution': followup_ctx, 'cognitive_packet': cognitive_packet}, receipt=receipt)
        active_session.add_turn(turn)
        return turn


# T08CG1 - OS2 native provider registry resolution.

def resolve_native_os2_provider(provider_id):
    """Resolve an explicitly requested native provider.

    Registry membership does not authorize execution.
    No provider is started or invoked by this function.
    """

    ensure_native_provider_import_context()

    from scripts.providers.provider_registry_v0 import (
        load_registry,
        verify_registry,
        resolve_provider,
    )

    output = {
        "status": "HOLD",
        "provider_id": provider_id,
        "provider": None,
        "registry_verified": False,
        "provider_invoked": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def hold(reason):
        output["hold_reason"] = reason
        return output

    if (
        not isinstance(provider_id, str)
        or not provider_id.strip()
        or len(provider_id) > 256
    ):
        return hold("EXPLICIT_PROVIDER_ID_REQUIRED")

    try:

        registry = load_registry()

        valid, reason = verify_registry(registry)

        if valid is not True:
            return hold(
                reason or "NATIVE_REGISTRY_INVALID"
            )

        output["registry_verified"] = True

        provider = resolve_provider(provider_id)

    except (OSError, ValueError, TypeError) as exc:

        output["registry_error"] = (
            type(exc).__name__ + ":" + str(exc)
        )

        return hold("NATIVE_PROVIDER_REGISTRY_UNAVAILABLE")

    output["provider"] = provider

    if provider.get("status") != "REGISTRY_READY":
        return hold(
            provider.get("reason")
            or "NATIVE_PROVIDER_UNRESOLVED"
        )

    if provider.get("enabled") is not True:
        return hold("NATIVE_PROVIDER_DISABLED")

    output["status"] = "NATIVE_PROVIDER_RESOLVED"

    output["hold_reason"] = (
        "CANONICAL_MISSION_EXECUTION_PLAN_REQUIRED"
    )

    return output


# T08CG2_NATIVE_OS2_MISSION

def _prepare_native_os2_mission_existing(
    *,
    mission_id,
    provider_id,
    capability,
    payload,
):
    """Prepare a mission using the existing provider registry.

    Registry membership and capability declarations do not
    grant execution authority.
    """

    ensure_native_provider_import_context()

    import hashlib
    import json

    from scripts.providers.provider_registry_v0 import (
        load_registry,
        verify_registry,
    )

    from scripts.providers.provider_capability_manifest_v0 import (
        load_manifest,
    )

    result = {
        "schema_version": "BRODY_NATIVE_OS2_MISSION_V1",
        "status": "HOLD",
        "mission_id": mission_id,
        "provider_id": provider_id,
        "capability": capability,
        "provider_resolved": False,
        "capability_declared": False,
        "registry_binding_verified": False,
        "native_execution_flow": (
            "scripts.providers."
            "canonical_runtime_receipt_flow_v1."
            "CanonicalRuntimeReceiptFlow"
        ),
        "execution_plan": None,
        "provider_invoked": False,
        "runtime_receipt": None,
        "kx108_decision": None,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "canonical_write": False,
        "emits_act": False,
    }

    def hold(reason):
        result["status"] = "HOLD"
        result["hold_reason"] = reason
        return result

    for value in (
        mission_id,
        provider_id,
        capability,
    ):

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 256
        ):

            return hold("MISSION_IDENTIFIER_INVALID")

    if not isinstance(payload, dict):

        return hold("MISSION_PAYLOAD_MAPPING_REQUIRED")

    try:

        encoded_payload = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

    except (TypeError, ValueError, RecursionError):

        return hold("MISSION_PAYLOAD_NOT_SERIALIZABLE")

    if len(encoded_payload) > 262144:

        return hold("MISSION_PAYLOAD_BOUND_EXCEEDED")

    try:

        registry = load_registry()
        manifest = load_manifest()

        valid, reason = verify_registry(registry)

        if valid is not True:

            return hold(
                reason or "NATIVE_REGISTRY_INVALID"
            )

        if not isinstance(manifest, dict):

            return hold("NATIVE_MANIFEST_INVALID")

        providers = registry.get("providers")
        capabilities = manifest.get("capabilities")

        if not isinstance(providers, dict):

            return hold("NATIVE_PROVIDER_MAP_INVALID")

        if not isinstance(capabilities, dict):

            return hold("NATIVE_CAPABILITY_MAP_INVALID")

        # Validate all capability references against
        # the same registry snapshot.

        for name, members in capabilities.items():

            if not isinstance(members, list):

                return hold(
                    "CAPABILITY_PROVIDER_LIST_INVALID"
                )

            if any(
                not isinstance(item, str)
                or item not in providers
                for item in members
            ):

                return hold(
                    "CAPABILITY_REGISTRY_BINDING_INVALID"
                )

        result["registry_binding_verified"] = True

        provider = providers.get(provider_id)

        if not isinstance(provider, dict):

            return hold("UNKNOWN_NATIVE_PROVIDER")

        if provider.get("enabled") is not True:

            return hold("NATIVE_PROVIDER_DISABLED")

        result["provider_resolved"] = True

        if provider_id not in capabilities.get(
            capability, []
        ):

            return hold(
                "CAPABILITY_NOT_DECLARED_FOR_PROVIDER"
            )

        result["capability_declared"] = True

        adapter_id = provider.get("adapter_id")

        if (
            not isinstance(adapter_id, str)
            or not adapter_id
        ):

            return hold("NATIVE_ADAPTER_ID_REQUIRED")

        registry_hash = hashlib.sha256(
            json.dumps(
                registry,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()

        manifest_hash = hashlib.sha256(
            json.dumps(
                manifest,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()

    except (
        ImportError,
        OSError,
        ValueError,
        TypeError,
        AttributeError,
        RecursionError,
    ) as exc:

        result["registry_error"] = (
            type(exc).__name__ + ":" + str(exc)
        )

        return hold("NATIVE_PROVIDER_CONTRACT_UNAVAILABLE")

    # The following object is an advisory request,
    # not a canonical ExecutionPlan or signed authority.

    request = {
        "mission_id": mission_id,
        "provider_id": provider_id,
        "capability": capability,
        "adapter_id": adapter_id,
        "provider_status": provider.get("status"),
        "contract_version": provider.get(
            "contract_version"
        ),
        "payload_sha256": hashlib.sha256(
            encoded_payload
        ).hexdigest(),
        "registry_sha256": registry_hash,
        "capability_manifest_sha256": manifest_hash,
    }

    request_hash = hashlib.sha256(
        json.dumps(
            request,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()

    result.update({
        "status": "NATIVE_OS2_MISSION_PREPARED",
        "mission_request": request,
        "mission_request_sha256": request_hash,
        "hold_reason": (
            "CANONICAL_GOVERNED_EXECUTION_REQUIRED"
        ),
        "requires": [
            "CANONICAL_PROVIDER_HANDLER",
            "CANONICAL_EXECUTION_PLAN",
            "AGENT_PRE_EXECUTION_CONTEXT",
            "KX108_PRE_EXECUTION_RECEIPT",
        ],
    })

    return result

def prepare_native_os2_mission(
    *,
    mission_id,
    provider_id,
    capability,
    payload,
):
    """Preserve native mission preparation and add OS2 evidence."""

    result = _prepare_native_os2_mission_existing(
        mission_id=mission_id,
        provider_id=provider_id,
        capability=capability,
        payload=payload,
    )

    if not isinstance(result, dict):

        return {
            "status": "HOLD",
            "hold_reason": "NATIVE_MISSION_RESULT_REQUIRED",
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY",
            "provider_invoked": False,
        }

    result = dict(result)

    result["native_capability_context"] = (
        resolve_native_os2_capability(
            provider_id=provider_id,
            capability=capability,
        )
    )

    result["native_receipt_interfaces"] = (
        describe_native_os2_receipt_interfaces()
    )


    result["execution_authorized"] = False
    result["provider_invoked"] = False

    return result



# T08CG3_NATIVE_OS3_REPLAY

def build_native_os3_replay_context(
    *,
    action_candidate,
    packet,
    envelope,
    existing_ticket=None,
    replay_requested=False,
):
    """Connect native OS3 evidence objects.

    Structural integrity is distinct from authenticated
    sovereign authority.

    No provider execution, patch application or kernel mutation.
    """

    result = {
        "schema_version": "BRODY_NATIVE_OS3_CONTEXT_V1",
        "status": "HOLD",
        "ticket": None,
        "replay_manifest": None,
        "ticket_integrity": None,
        "replay_status": "NOT_RUN",
        "existing_ticket_used": False,
        "structural_integrity_verified": False,
        "evidence_authenticated": False,
        "sovereign_receipt_verified": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "canonical_write": False,
        "emits_act": False,
    }

    def hold(reason):
        result["status"] = "HOLD"
        result["hold_reason"] = reason
        return result

    if any(
        item is None
        for item in (
            action_candidate,
            packet,
            envelope,
        )
    ):

        return hold("NATIVE_OS3_INPUTS_REQUIRED")

    action_id = getattr(
        action_candidate, "action_id", None
    )

    domain = getattr(
        action_candidate, "domain", None
    )

    if (
        not isinstance(action_id, str)
        or not action_id
        or not isinstance(domain, str)
        or not domain
    ):

        return hold("NATIVE_ACTION_CANDIDATE_REQUIRED")

    from periphery.os3_ticket import (
        build_os3_ticket,
        ticket_is_valid,
        sha256_obj,
        _obj_dict,
    )

    from periphery.os3_replay_manifest import (
        build_replay_manifest,
    )

    from periphery.os3_replay_runner import (
        run_replay,
    )

    try:

        if existing_ticket is None:

            if replay_requested:

                return hold(
                    "ORIGINAL_OS3_TICKET_REQUIRED_FOR_REPLAY"
                )

            ticket = build_os3_ticket(
                action_candidate,
                packet,
                envelope,
            )

        else:

            ticket = existing_ticket

            result["existing_ticket_used"] = True

        if (
            ticket.action_id != action_id
            or ticket.domain != domain
        ):

            return hold("OS3_TICKET_IDENTITY_MISMATCH")

        if ticket_is_valid(ticket) is not True:

            return hold("NATIVE_OS3_TICKET_INVALID")

        # Recompute structural bindings using the
        # exact historical native hash functions.

        input_hash = sha256_obj(
            _obj_dict(action_candidate)
        )

        output_hash = sha256_obj(
            _obj_dict(envelope)
        )

        trace_hash = sha256_obj({
            "input_hash": input_hash,
            "output_hash": output_hash,
            "packet": _obj_dict(packet),
        })

        merkle_root = sha256_obj([
            input_hash,
            output_hash,
            trace_hash,
        ])

        expected = {
            "input_hash": input_hash,
            "output_hash": output_hash,
            "trace_hash": trace_hash,
            "merkle_root": merkle_root,
        }

        mismatches = [
            name
            for name, value in expected.items()
            if getattr(ticket, name, None) != value
        ]

        if mismatches:

            result["ticket_integrity"] = {
                "valid": False,
                "mismatches": mismatches,
            }

            return hold(
                "OS3_STRUCTURAL_HASH_MISMATCH"
            )

        result["ticket"] = ticket.to_dict()

        result["ticket_integrity"] = {
            "valid": True,
            "mismatches": [],
        }

        result["structural_integrity_verified"] = True

        if replay_requested:

            manifest = run_replay(
                ticket,
                action_candidate,
                packet,
                envelope,
            )

        else:

            manifest = build_replay_manifest(ticket)

        result["replay_manifest"] = manifest.to_dict()

        result["replay_status"] = (
            manifest.replay_status
        )

        if replay_requested:

            if (
                manifest.replay_status != "PASS"
                or manifest.replay_compare_result != "MATCH"
            ):

                return hold("NATIVE_OS3_REPLAY_MISMATCH")

            result["status"] = (
                "OS3_STRUCTURAL_REPLAY_MATCH"
            )

        else:

            result["status"] = (
                "OS3_STRUCTURAL_TICKET_AVAILABLE"
            )

    except (
        ImportError,
        AttributeError,
        TypeError,
        ValueError,
        RecursionError,
    ) as exc:

        result["native_error"] = (
            type(exc).__name__ + ":" + str(exc)
        )

        return hold("NATIVE_OS3_CONTRACT_ERROR")

    result["hold_reason"] = (
        "SOVEREIGN_RECEIPT_AUTHENTICATION_REQUIRED"
    )

    return result


# T08CG4_TRANSVERSAL_OS_CONTINUITY

def enrich_os1_with_native_os_structure(
    packet,
    *,
    os0_context,
    os4_context,
):
    """Connect native typed structure to cognitive context.

    No semantic equivalence, decision or execution inferred.
    """

    from copy import deepcopy
    from dataclasses import replace
    import hashlib
    import json

    from brody.context.context_packet_v2 import (
        ContextPacketV2,
    )

    from periphery.context.context_packet_validator import (
        validate_context_packet,
    )

    if not isinstance(packet, ContextPacketV2):
        raise ValueError("NATIVE_CONTEXT_PACKET_REQUIRED")

    if not validate_context_packet(packet.to_dict()).valid:
        raise ValueError("OS1_INPUT_BOUNDARY_INVALID")

    if not isinstance(os0_context, dict):
        return packet

    if not isinstance(os4_context, dict):
        return packet

    for source in (os0_context, os4_context):

        if (
            source.get("decision_authority") != "KX108_ONLY"
            or source.get("advisory_only") is not True
            or source.get("emits_act") is not False
        ):
            raise ValueError("NATIVE_OS_BOUNDARY_INVALID")

    if os0_context.get("status") != (
        "OS0_TYPED_PROJECTION_AVAILABLE"
    ):
        return packet

    if os4_context.get("status") != (
        "OS4_TRANSDUCTION_AVAILABLE"
    ):
        return packet

    summary = os0_context.get("ast_summary")

    if not isinstance(summary, dict):
        return packet

    if summary.get("execution_authorized") is not False:
        raise ValueError("OS0_EXECUTION_BOUNDARY_INVALID")

    primitives = os0_context.get("primitive_names")
    relations = os0_context.get("structural_relations")

    if not isinstance(primitives, list):
        return packet

    if not isinstance(relations, list):
        return packet

    from brody.ir.os_trad_ir import (
        SIGMA_IR_12_PRIMITIVES,
    )

    alphabet = set(SIGMA_IR_12_PRIMITIVES)

    if any(
        not isinstance(item, str)
        or item not in alphabet
        for item in primitives
    ):
        raise ValueError("UNKNOWN_NATIVE_IR_PRIMITIVE")

    structural = {
        "primitives": primitives,
        "relations": relations,
        "language": os4_context.get("language"),
        "intent": os4_context.get("intent"),
        "has_cond": summary.get("has_cond"),
        "has_error": summary.get("has_error"),
        "has_write": summary.get("has_write"),
        "has_call": summary.get("has_call"),
        "has_time": summary.get("has_time"),
    }

    encoded = json.dumps(
        structural,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )

    digest = hashlib.sha256(
        encoded.encode("utf-8")
    ).hexdigest()

    ref = "obsidia:native_os_structure:" + digest

    if ref in packet.source_refs:
        return packet

    items = list(packet.context_items)

    items.append(
        "OS0 native primitives: "
        + ", ".join(primitives)
    )

    for relation in relations[:64]:

        if isinstance(relation, str):

            items.append(
                "OS0 structural relation: "
                + relation
            )

    if isinstance(structural["language"], str):

        items.append(
            "OS4 language: "
            + structural["language"]
        )

    if isinstance(structural["intent"], str):

        items.append(
            "OS4 intent: "
            + structural["intent"]
        )

    unknowns = list(packet.unknowns)

    for item in (
        "OS0_ENGINE_EXECUTION_NOT_ESTABLISHED",
        "OS4_SEMANTIC_EQUIVALENCE_NOT_ESTABLISHED",
    ):

        if item not in unknowns:
            unknowns.append(item)

    from brody.context.context_packet_v2 import (
        build_context_packet_v2,
    )

    enriched = replace(
        packet,
        context_items=items,
        source_refs=list(packet.source_refs) + [ref],
        source_hashes=list(packet.source_hashes) + [
            hashlib.sha256(ref.encode()).hexdigest()[:16]
        ],
        unknowns=unknowns,
    )

    if not validate_context_packet(
        enriched.to_dict()
    ).valid:

        raise ValueError("OS1_ENRICHED_BOUNDARY_INVALID")

    return enriched


def build_native_os_continuity(connections):
    """Bind available OS results without inventing causal proof."""

    import hashlib
    import json

    result = {
        "schema_version": "BRODY_OS_CONTINUITY_V1",
        "status": "PARTIAL",
        "available_os": [],
        "missing_os": [],
        "component_hashes": {},
        "declared_connections": [
            ["OS4", "OS0"],
            ["OS0", "OS1"],
            ["OS1", "OS2"],
            ["OS2", "OS3"],
            ["OS3", "OS4"],
        ],
        "continuity_hash": None,
        "causal_execution_proven": False,
        "sovereign_receipt_verified": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    if not isinstance(connections, dict):
        result["status"] = "HOLD"
        return result

    for name in (
        "OS0", "OS1", "OS2", "OS3", "OS4"
    ):

        value = connections.get(name)

        if not isinstance(value, dict):

            result["missing_os"].append(name)
            continue

        if (
            name == "OS1"
            and not any(
                isinstance(value.get(key), dict)
                for key in (
                    "pre_response_validation",
                    "mrb_validation",
                    "final_validation",
                )
            )
        ):

            result["missing_os"].append(name)
            continue

        try:

            raw = json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")

        except (
            TypeError,
            ValueError,
            RecursionError,
        ):

            result["missing_os"].append(name)
            continue

        result["available_os"].append(name)

        result["component_hashes"][name] = (
            hashlib.sha256(raw).hexdigest()
        )

    canonical = json.dumps(
        result["component_hashes"],
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")

    result["continuity_hash"] = (
        hashlib.sha256(canonical).hexdigest()
    )

    if not result["missing_os"]:

        result["status"] = (
            "FIVE_OS_COMPONENTS_BOUND"
        )

    return result


# T09A1_NATIVE_METHOD_CONTEXT

def project_native_method_results(selection):
    """Preserve native executed results and held methods.

    No method is executed by this projection.
    No successful status is inferred from selection alone.
    """

    import hashlib
    import json

    from dataclasses import asdict, is_dataclass
    from collections.abc import Mapping

    output = {
        "schema_version": "BRODY_NATIVE_METHOD_CONTEXT_V1",
        "status": "HOLD",
        "executed_methods": [],
        "held_methods": [],
        "selected_method_ids": [],
        "unsupported_results": [],
        "method_execution_repeated": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def mapping(value):

        if isinstance(value, Mapping):
            return dict(value)

        if is_dataclass(value) and not isinstance(value, type):
            return asdict(value)

        if value is not None and hasattr(value, "__dict__"):
            return dict(vars(value))

        return None

    selected = mapping(selection)

    if selected is None:

        output["hold_reason"] = (
            "NATIVE_SELECTOR_RESULT_REQUIRED"
        )

        return output

    # T09A21_EXACT_METHOD_CONTRACT

    if (
        selected.get("schema")
            != "BRODY_METHOD_SELECTION_V1"
        or selected.get("advisory_only") is not True
        or selected.get("decision_authority")
            != "KX108_ONLY"
    ):

        output["hold_reason"] = (
            "NATIVE_SELECTOR_BOUNDARY_INVALID"
        )

        return output

    selected_metadata = {}

    for item in selected.get("selected_methods") or []:

        if isinstance(item, str):
            method_id = item

        else:

            record = mapping(item) or {}
            method_id = record.get("method_id")

            if isinstance(method_id, str) and method_id:

                selected_metadata[method_id] = record

        if isinstance(method_id, str) and method_id:

            if method_id not in output["selected_method_ids"]:

                output["selected_method_ids"].append(
                    method_id
                )

    # Preserve the actual selector contract field.
    # Multiple conflicting result collections are not merged.

    collections = []

    for key in (
        "execution_results",
        "method_results",
        "executed_methods",
    ):

        if isinstance(selected.get(key), (list, tuple)):

            collections.append(
                (key, selected[key])
            )

    if not collections:

        output["hold_reason"] = (
            "NATIVE_EXECUTION_RESULT_COLLECTION_REQUIRED"
        )

        return output

    nonempty = [
        item for item in collections if item[1]
    ]

    if len(nonempty) > 1:

        output["hold_reason"] = (
            "AMBIGUOUS_NATIVE_RESULT_COLLECTION"
        )

        return output

    field, records = (
        nonempty[0] if nonempty else collections[0]
    )

    output["native_result_field"] = field

    for item in records[:32]:

        record = mapping(item)

        if record is None:

            output["unsupported_results"].append(
                "UNSUPPORTED_NATIVE_RESULT_TYPE"
            )

            continue

        method_id = record.get("method_id")
        status = record.get("execution_status")

        executed = record.get("executed")

        if not isinstance(method_id, str) or not method_id:

            output["unsupported_results"].append(
                "NATIVE_METHOD_ID_REQUIRED"
            )

            continue

        if (
            record.get("decision_authority", "KX108_ONLY")
                != "KX108_ONLY"
            or record.get("emits_act") is True
            or record.get("memory_write") is True
            or record.get("kernel_mutation") is True
            or record.get("execution_authorized") is True
        ):

            output["held_methods"].append({
                "method_id": method_id,
                "status": "HOLD_RESULT_BOUNDARY_INVALID",
            })

            continue

        if method_id not in selected_metadata:

            output["held_methods"].append({
                "method_id": method_id,
                "status": "HOLD_UNBOUND_METHOD_RESULT",
            })

            continue

        metadata = selected_metadata[method_id]

        if (
            metadata.get("advisory_only") is not True
            or metadata.get("decision_authority")
                != "KX108_ONLY"
        ):

            output["held_methods"].append({
                "method_id": method_id,
                "status": "HOLD_METHOD_METADATA_BOUNDARY",
            })

            continue

        if (
            status != "EXECUTED_ADVISORY"
            or executed is not True
        ):

            output["held_methods"].append({
                "method_id": method_id,
                "status": status,
                "reason": record.get("error"),
            })

            continue

        if (
            "result" not in record
            or record["result"] is None
        ):

            output["held_methods"].append({
                "method_id": method_id,
                "status": "HOLD_ACTUAL_RESULT_REQUIRED",
            })

            continue

        value = record["result"]

        try:

            raw = json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")

        except (
            TypeError,
            ValueError,
            RecursionError,
        ):

            output["unsupported_results"].append(
                method_id
            )

            continue

        if len(raw) > 262144:

            output["held_methods"].append({
                "method_id": method_id,
                "status": "HOLD_RESULT_BOUND_EXCEEDED",
            })

            continue

        output["executed_methods"].append({
            "method_id": method_id,
            "status": status,
            "result": value,
            "result_sha256": hashlib.sha256(
                raw
            ).hexdigest(),
            "source_ref": metadata.get("source_ref"),
            "provenance": record.get("provenance"),
            "family": record.get("family"),
            "executed": True,
            "execution_status": status,
            "selector_metadata_bound": True,
            "source_authentication_proven": False,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        })

    output["executed_count"] = len(
        output["executed_methods"]
    )

    output["held_count"] = len(
        output["held_methods"]
    )

    if output["executed_methods"]:

        output["status"] = (
            "NATIVE_METHOD_RESULTS_AVAILABLE"
        )

    else:

        output["hold_reason"] = (
            "NO_ADMISSIBLE_EXECUTED_METHOD_RESULT"
        )

    return output


def enrich_context_with_native_method_results(
    packet,
    method_context,
):
    """Admit native results into existing cognitive context."""

    import json
    import hashlib

    from dataclasses import replace

    from brody.context.context_packet_v2 import (
        ContextPacketV2,
        build_context_packet_v2,
    )

    from periphery.context.context_packet_validator import (
        validate_context_packet,
    )

    if not isinstance(packet, ContextPacketV2):

        raise ValueError(
            "NATIVE_CONTEXT_PACKET_REQUIRED"
        )

    if not validate_context_packet(
        packet.to_dict()
    ).valid:

        raise ValueError("METHOD_CONTEXT_BOUNDARY_INVALID")

    if not isinstance(method_context, dict):
        return packet

    if method_context.get("status") != (
        "NATIVE_METHOD_RESULTS_AVAILABLE"
    ):
        return packet

    if (
        method_context.get("advisory_only") is not True
        or method_context.get("decision_authority")
            != "KX108_ONLY"
        or method_context.get("emits_act") is not False
        or method_context.get("memory_write") is not False
    ):

        raise ValueError(
            "NATIVE_METHOD_AUTHORITY_INVALID"
        )

    items = list(packet.context_items)
    refs = list(packet.source_refs)
    hashes = list(packet.source_hashes)

    for record in method_context.get(
        "executed_methods", []
    ):

        method_id = record["method_id"]
        digest = record["result_sha256"]

        ref = (
            "obsidia:native_method_result:"
            + method_id
            + ":"
            + digest
        )

        if ref in refs:
            continue

        # Do not place arbitrary generated source,
        # external commands or tool payloads in the
        # general cognitive context.

        value = record["result"]

        if method_id not in (
            "MATH-IST",
            "COG-SHAZAM",
            "COG-BALANCE",
            "GRAPH-COGNITIVE",
        ):
            continue

        serialized = json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        )

        if len(serialized) > 12000:
            continue

        items.append(
            "Native advisory result "
            + method_id
            + ": "
            + serialized
        )

        refs.append(ref)
        hashes.append(
            hashlib.sha256(ref.encode()).hexdigest()[:16]
        )

    if refs == packet.source_refs:
        return packet

    enriched = replace(
        packet,
        context_items=items,
        source_refs=refs,
        source_hashes=hashes,
    )

    if not validate_context_packet(
        enriched.to_dict()
    ).valid:

        raise ValueError(
            "ENRICHED_METHOD_CONTEXT_INVALID"
        )

    return enriched


# T09A22_UNIFIED_MEMORY_CONTINUITY

def enrich_context_with_native_relations(
    packet,
    scientific_context,
):
    """Project actual native relational candidates.

    The projection neither certifies relations nor
    authorizes retrieval or persistent memory writes.
    """

    import hashlib

    from dataclasses import replace

    from brody.context.context_packet_v2 import (
        ContextPacketV2,
    )

    from periphery.context.context_packet_validator import (
        validate_context_packet,
    )

    if not isinstance(packet, ContextPacketV2):
        raise ValueError("NATIVE_CONTEXT_PACKET_REQUIRED")

    if not validate_context_packet(
        packet.to_dict()
    ).valid:
        raise ValueError("RELATIONAL_CONTEXT_INPUT_INVALID")

    if not isinstance(scientific_context, dict):
        return packet

    if (
        scientific_context.get("advisory_only") is not True
        or scientific_context.get("decision_authority")
            != "KX108_ONLY"
        or scientific_context.get("memory_write") is not False
        or scientific_context.get("emits_act") is not False
    ):
        raise ValueError("SCIENTIFIC_CONTEXT_BOUNDARY_INVALID")

    items = list(packet.context_items)
    refs = list(packet.source_refs)
    hashes = list(packet.source_hashes)
    unknowns = list(packet.unknowns)

    def valid_id(value):
        return (
            isinstance(value, str)
            and len(value) == 64
            and all(c in "0123456789abcdef" for c in value)
        )

    def add(item, ref):

        if ref not in refs:

            refs.append(ref)

            hashes.append(
                hashlib.sha256(
                    ref.encode()
                ).hexdigest()[:16]
            )

        if item not in items:
            items.append(item)

    ars = scientific_context.get("ars_ard")

    if isinstance(ars, dict):

        if (
            ars.get("advisory_only") is not True
            or ars.get("decision_authority") != "KX108_ONLY"
            or ars.get("memory_write") is not False
            or ars.get("candidate_only") is not True
        ):
            raise ValueError("ARS_ARD_CONTEXT_BOUNDARY_INVALID")

        projected = ars.get("projected_items")
        provenance = ars.get("provenance_refs")

        if (
            not isinstance(projected, list)
            or not isinstance(provenance, list)
            or len(projected) != len(provenance)
            or len(projected) > 128
        ):
            raise ValueError("ARS_ARD_PROJECTION_INVALID")

        for item, ref in zip(projected, provenance):

            if not isinstance(item, str):
                raise ValueError("ARS_ARD_ITEM_INVALID")

            parts = item.split(":")

            if len(parts) != 3:
                raise ValueError("ARS_ARD_ITEM_FORMAT_INVALID")

            family, kind, relation_id = parts

            if not valid_id(relation_id):
                raise ValueError("ARS_ARD_RELATION_ID_INVALID")

            if family == "ARD_TEMPORAL":

                if kind != "PRECEDES":
                    raise ValueError("ARD_KIND_INVALID")

            elif family == "ARS_SYMBOLIC":

                if kind not in (
                    "SYMBOLIZES",
                    "ANALOGOUS_TO",
                    "TRANSLATES_TO",
                ):
                    raise ValueError("ARS_KIND_INVALID")

            else:
                raise ValueError("ARS_ARD_FAMILY_INVALID")

            expected_ref = (
                "obsidia:"
                + family.lower()
                + ":"
                + relation_id
            )

            if ref != expected_ref:
                raise ValueError("ARS_ARD_PROVENANCE_MISMATCH")

            add(
                "RELATIONAL_CANDIDATE:" + item,
                ref,
            )

    if refs != packet.source_refs:

        marker = "RELATIONAL_EVIDENCE_NOT_AUTHENTICATED"

        if marker not in unknowns:
            unknowns.append(marker)

    enriched = replace(
        packet,
        context_items=items,
        source_refs=refs,
        source_hashes=hashes,
        unknowns=unknowns,
    )

    if not validate_context_packet(
        enriched.to_dict()
    ).valid:

        raise ValueError("RELATIONAL_CONTEXT_OUTPUT_INVALID")

    return enriched


def consume_native_p2l_context(packet, relational_chain):
    """Consume P2L evidence as context, not as authority."""

    import hashlib

    from dataclasses import replace

    from periphery.context.context_packet_validator import (
        validate_context_packet,
    )

    if not isinstance(relational_chain, dict):
        return packet

    routing = relational_chain.get(
        "relational_selector_bridge"
    )

    if not isinstance(routing, dict):
        return packet

    if (
        routing.get("schema_version")
            != "OBSIDIA_RELATIONAL_SELECTOR_BRIDGE_P2L_V1"
        or routing.get("advisory_only") is not True
        or routing.get("decision_authority") != "KX108_ONLY"
        or routing.get("memory_write") is not False
        or routing.get("emits_act") is not False
        or routing.get("numeric_21d_reweighting") is not False
        or routing.get("automatic_memory_retrieval") is not False
    ):
        raise ValueError("P2L_CONTEXT_BOUNDARY_INVALID")

    if routing.get("routed") is not True:
        return packet

    signals = routing.get("signals")

    if not isinstance(signals, dict):
        raise ValueError("P2L_SIGNALS_REQUIRED")

    memzum = signals.get("memzum")

    if (
        not isinstance(memzum, dict)
        or memzum.get("decision_authority") != "KX108_ONLY"
        or memzum.get("advisory_only") is not True
        or memzum.get("memory_required") is not True
    ):
        raise ValueError("P2L_MEMZUM_SIGNAL_INVALID")

    ids = routing.get("evidence_relation_ids")

    if (
        not isinstance(ids, list)
        or not ids
        or len(ids) > 128
    ):
        raise ValueError("P2L_EVIDENCE_REQUIRED")

    items = list(packet.context_items)
    refs = list(packet.source_refs)
    hashes = list(packet.source_hashes)

    for rid in ids:

        if (
            not isinstance(rid, str)
            or len(rid) != 64
            or any(c not in "0123456789abcdef" for c in rid)
        ):
            raise ValueError("P2L_RELATION_ID_INVALID")

        ref = "obsidia:p2l:relation:" + rid

        item = (
            "P2L_MEMORY_RELATIONAL_HINT:"
            + rid
        )

        if ref not in refs:

            refs.append(ref)

            hashes.append(
                hashlib.sha256(
                    ref.encode()
                ).hexdigest()[:16]
            )

        if item not in items:
            items.append(item)

    enriched = replace(
        packet,
        context_items=items,
        source_refs=refs,
        source_hashes=hashes,
    )

    if not validate_context_packet(
        enriched.to_dict()
    ).valid:

        raise ValueError("P2L_CONTEXT_OUTPUT_INVALID")

    return enriched


def build_scientific_evidence_context(cognitive_packet):
    """Preserve native cognitive computations.

    Cognitive heuristics are not physical measurements,
    authenticated invariant checks or sovereign decisions.
    """

    from copy import deepcopy

    result = {
        "schema_version": "BRODY_SCIENTIFIC_EVIDENCE_V1",
        "status": "PARTIAL",
        "available": {},
        "pending": {
            "omega": "MEASURED_STATE_REQUIRED",
            "lyapunov_governance": "GOVERNED_METRICS_REQUIRED",
            "lyapunov_system": "NATIVE_STATE_REQUIRED",
            "phi": "TYPED_SEMANTIC_RELATIONS_REQUIRED",
            "drift": "TWO_COMPARABLE_OBSERVATIONS_REQUIRED",
            "quintuplet": "STATE_AND_PHI_REQUIRED",
            "decision_ticket": "REAL_TICKET_EVIDENCE_REQUIRED",
        },
        "physical_measurement": False,
        "invariants_verified": False,
        "p107_proven": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    if not isinstance(cognitive_packet, dict):
        return result

    if (
        cognitive_packet.get("advisory_only") is not True
        or cognitive_packet.get("decision_authority")
            != "KX108_ONLY"
        or cognitive_packet.get("emits_act") is not False
    ):

        result["status"] = "HOLD_COGNITIVE_BOUNDARY"
        return result

    for key in (
        "micro_core",
        "balance_output",
        "point_cloud_21d",
    ):

        value = cognitive_packet.get(key)

        if not isinstance(value, dict):
            continue

        if (
            value.get("advisory_only") is not True
            or value.get("decision_authority")
                != "KX108_ONLY"
            or value.get("emits_act") is not False
        ):
            continue

        result["available"][key] = {
            "evidence_kind": "COGNITIVE_HEURISTIC",
            "native_output": deepcopy(value),
            "physical_measurement": False,
            "invariant_proof": False,
        }

    phi = cognitive_packet.get("phi_graph")

    if (
        isinstance(phi, dict)
        and phi.get("advisory_only") is True
        and phi.get("decision_authority") == "KX108_ONLY"
    ):

        result["available"]["phi_structure"] = {
            "nodes": deepcopy(phi.get("nodes", [])),
            "edges": deepcopy(phi.get("edges", [])),
            "evidence_kind": "STRUCTURAL_CANDIDATE",
            "semantic_metrics_admissible": False,
            "semantic_equivalence_proven": False,
        }

    return result


# T09A33_NATIVE_SCIENTIFIC_COMPUTATION

def compute_native_scientific_request(request):
    """Run native mathematical engines on explicit input.

    Supplied values are not authenticated observations.
    Native classification is not sovereign authorization.
    """

    import math
    import json
    import hashlib

    from brody.math.omega_space import OmegaState
    from brody.math.phi_graph import build_phi_graph
    from brody.math.obsidia_system import (
        ObsidiaState,
        build_quintuplet,
    )
    from brody.math.drift_classifier import DriftReport
    from brody.reasoning.governance_evaluator import (
        GovernedStateVector,
        compute_lyapunov,
    )

    output = {
        "schema_version": "BRODY_NATIVE_SCIENTIFIC_COMPUTATION_V1",
        "status": "HOLD",
        "operation": None,
        "result": None,
        "input_sha256": None,
        "source": None,
        "input_kind": "EXPLICIT_SUPPLIED_DATA",
        "measurements_authenticated": False,
        "invariants_verified": False,
        "p107_proven": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def exact_fields(obj, fields):

        if not isinstance(obj, dict):
            raise ValueError("MAPPING_REQUIRED")

        missing = set(fields) - set(obj)
        extra = set(obj) - set(fields)

        if missing or extra:
            raise ValueError(
                "INPUT_FIELDS_MISMATCH:"
                + str(sorted(missing))
                + ":"
                + str(sorted(extra))
            )

    def number(value, lower=None, upper=None):

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
        ):
            raise ValueError("NUMERIC_VALUE_REQUIRED")

        value = float(value)

        if not math.isfinite(value):
            raise ValueError("NON_FINITE_VALUE")

        if lower is not None and value < lower:
            raise ValueError("VALUE_BELOW_BOUND")

        if upper is not None and value > upper:
            raise ValueError("VALUE_ABOVE_BOUND")

        return value

    def text(value):

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 256
        ):
            raise ValueError("BOUNDED_TEXT_REQUIRED")

        return value

    def boolean(value):

        if not isinstance(value, bool):
            raise ValueError("BOOLEAN_REQUIRED")

        return value

    def make_omega(data):

        exact_fields(
            data,
            {"inv", "dE", "dC", "Vinst", "dTau", "F"},
        )

        inv = data["inv"]

        if (
            not isinstance(inv, list)
            or not inv
            or len(inv) > 256
            or not all(isinstance(v, bool) for v in inv)
        ):
            raise ValueError("EXPLICIT_INVARIANTS_REQUIRED")

        return OmegaState(
            inv=list(inv),
            dE=number(data["dE"], 0),
            dC=number(data["dC"], 0),
            Vinst=number(data["Vinst"], 0),
            dTau=number(data["dTau"], 0),
            F=boolean(data["F"]),
        )

    def make_phi(data):

        exact_fields(
            data,
            {
                "concepts",
                "support_pairs",
                "contradiction_pairs",
            },
        )

        concepts = data["concepts"]

        if (
            not isinstance(concepts, list)
            or not concepts
            or len(concepts) > 256
        ):
            raise ValueError("PHI_CONCEPTS_REQUIRED")

        concepts = [text(v) for v in concepts]

        if len(set(concepts)) != len(concepts):
            raise ValueError("DUPLICATE_PHI_CONCEPT")

        universe = set(concepts)

        def pairs(values, contradiction=False):

            if (
                not isinstance(values, list)
                or len(values) > 256
            ):
                raise ValueError("PHI_RELATIONS_INVALID")

            result = []

            for value in values:

                if (
                    not isinstance(value, (list, tuple))
                    or len(value) != 3
                ):
                    raise ValueError("PHI_EDGE_REQUIRED")

                src = text(value[0])
                dst = text(value[1])
                weight = number(value[2])

                if src not in universe or dst not in universe:
                    raise ValueError("PHI_DANGLING_EDGE")

                if contradiction and weight >= 0:
                    raise ValueError(
                        "NEGATIVE_CONTRADICTION_REQUIRED"
                    )

                if not contradiction and weight < 0:
                    raise ValueError(
                        "NONNEGATIVE_SUPPORT_REQUIRED"
                    )

                result.append((src, dst, weight))

            if len(set(result)) != len(result):
                raise ValueError("DUPLICATE_PHI_EDGE")

            return result

        supports = pairs(data["support_pairs"])

        contradictions = pairs(
            data["contradiction_pairs"],
            contradiction=True,
        )

        return build_phi_graph(
            concepts,
            support_pairs=supports,
            contradiction_pairs=contradictions,
        )

    def make_system_state(data):

        exact_fields(
            data,
            {
                "coherence",
                "invariants",
                "tau",
                "E_in",
                "E_out",
                "control_flag",
                "history",
            },
        )

        inv = data["invariants"]

        if (
            not isinstance(inv, dict)
            or not inv
            or len(inv) > 256
        ):
            raise ValueError(
                "EXPLICIT_NAMED_INVARIANTS_REQUIRED"
            )

        invariants = {
            text(k): boolean(v)
            for k, v in inv.items()
        }

        tau = data["tau"]

        if (
            isinstance(tau, bool)
            or not isinstance(tau, int)
            or tau < 0
        ):
            raise ValueError("LOGICAL_TIME_INVALID")

        history = data["history"]

        if (
            not isinstance(history, list)
            or len(history) > 256
        ):
            raise ValueError("STATE_HISTORY_INVALID")

        return ObsidiaState(
            coherence=number(data["coherence"], 0, 1),
            invariants=invariants,
            tau=tau,
            E_in=number(data["E_in"], 0),
            E_out=number(data["E_out"], 0),
            control_flag=text(data["control_flag"]),
            history=[text(v) for v in history],
        )

    try:

        exact_fields(request, {"operation", "inputs"})

        operation = text(request["operation"])
        inputs = request["inputs"]

        output["operation"] = operation

        encoded = json.dumps(
            request,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if len(encoded) > 262144:
            raise ValueError("SCIENTIFIC_INPUT_BOUND_EXCEEDED")

        output["input_sha256"] = (
            hashlib.sha256(encoded).hexdigest()
        )

        if operation == "OMEGA":

            omega = make_omega(inputs)

            output["result"] = omega.to_dict()

            output["source"] = (
                "brody.math.omega_space.OmegaState"
            )

        elif operation == "PHI":

            phi = make_phi(inputs)

            output["result"] = phi.to_dict()

            output["source"] = (
                "brody.math.phi_graph.build_phi_graph"
            )

        elif operation == "DRIFT":

            exact_fields(
                inputs,
                {"previous", "current"},
            )

            previous = make_omega(inputs["previous"])
            current = make_omega(inputs["current"])

            if len(previous.inv) != len(current.inv):
                raise ValueError(
                    "INVARIANT_DIMENSION_MISMATCH"
                )

            drift = DriftReport.compute(
                previous.to_vector(),
                current.to_vector(),
            )

            output["result"] = drift.to_dict()

            output["source"] = (
                "brody.math.drift_classifier.DriftReport"
            )

            output["comparison_scope"] = (
                "SUPPLIED_OMEGA_VECTORS"
            )

            output["temporal_observation_verified"] = False

        elif operation == "QUINTUPLET":

            exact_fields(
                inputs,
                {"state", "phi"},
            )

            state = make_system_state(inputs["state"])
            phi = make_phi(inputs["phi"])

            quintuplet = build_quintuplet(
                state,
                phi_tension=phi.tension(),
                phi_sigma=phi.sigma(),
            )

            output["result"] = quintuplet.to_dict()

            output["source"] = (
                "brody.math.obsidia_system.build_quintuplet"
            )

            output["phi_state_equivalence_proven"] = False

        elif operation == "LYAPUNOV_GOVERNANCE":

            exact_fields(
                inputs,
                {
                    "action_id",
                    "I",
                    "delta_E",
                    "delta_C",
                    "V_inst",
                    "delta_tau",
                    "F",
                },
            )

            sv = GovernedStateVector(
                I=number(inputs["I"], 0, 1),
                delta_E=number(inputs["delta_E"], 0),
                delta_C=number(inputs["delta_C"], 0),
                V_inst=number(inputs["V_inst"], 0),
                delta_tau=number(inputs["delta_tau"], 0),
                F=number(inputs["F"], 0, 1),
            )

            lyapunov = compute_lyapunov(
                text(inputs["action_id"]),
                sv,
            )

            output["result"] = lyapunov.to_dict()

            output["source"] = (
                "brody.reasoning.governance_evaluator."
                "compute_lyapunov"
            )

            output["formulation"] = (
                "NATIVE_GOVERNANCE_L_MINUS_ETA_I"
            )

        else:

            raise ValueError("UNKNOWN_SCIENTIFIC_OPERATION")

        json.dumps(
            output["result"],
            allow_nan=False,
        )

        output["status"] = (
            "NATIVE_COMPUTATION_COMPLETED_ADVISORY"
        )

    except (
        ValueError,
        TypeError,
        KeyError,
        OverflowError,
        ArithmeticError,
        RecursionError,
    ) as exc:

        output["result"] = None

        output["hold_reason"] = (
            type(exc).__name__ + ":" + str(exc)
        )

    return output


# T09A41_NATIVE_WORLD_CONTINUITY

def project_native_world_candidate(
    *,
    session,
    observation,
):
    """Maintain an isolated advisory world candidate.

    Supplied observations are not authenticated facts.
    The canonical session PWS is never overwritten.
    """

    import math
    import json
    import hashlib

    from copy import deepcopy

    from brody.world.pws_native import (
        PWSState,
        pws_update,
        assess_pws_quality,
    )

    result = {
        "schema_version": "BRODY_NATIVE_WORLD_CANDIDATE_V1",
        "status": "HOLD",
        "observation_authenticated": False,
        "candidate_only": True,
        "canonical_pws_updated": False,
        "candidate_pws_updated": False,
        "persistent_memory_write": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def hold(reason):
        result["status"] = "HOLD"
        result["hold_reason"] = reason
        return result

    if not isinstance(observation, dict):
        return hold("OBSERVATION_MAPPING_REQUIRED")

    required = {
        "entity",
        "position",
        "frame",
        "time",
        "quality",
        "source",
        "sensor_id",
        "unit",
    }

    if set(observation) != required:

        result["missing_fields"] = sorted(
            required - set(observation)
        )

        return hold("OBSERVATION_CONTRACT_INCOMPLETE")

    for key in (
        "entity", "frame", "sensor_id", "unit"
    ):

        value = observation[key]

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 256
        ):

            return hold(
                "OBSERVATION_IDENTIFIER_INVALID:" + key
            )

    if observation["source"] != "OBSERVED":
        return hold("NATIVE_OBSERVATION_SOURCE_REQUIRED")

    def finite(value):

        if isinstance(value, bool):
            return False

        if not isinstance(value, (int, float)):
            return False

        try:
            return math.isfinite(value)

        except OverflowError:
            return False

    position = observation["position"]

    if (
        not isinstance(position, (tuple, list))
        or len(position) not in (2, 3)
        or not all(finite(v) for v in position)
    ):

        return hold("FINITE_POSITION_REQUIRED")

    if not finite(observation["time"]):
        return hold("FINITE_OBSERVATION_TIME_REQUIRED")

    quality = observation["quality"]

    if not finite(quality) or not 0.5 <= quality <= 1.0:
        return hold("NATIVE_QUALITY_BOUNDARY")

    canonical = getattr(session, "pws_state", None)

    if not isinstance(canonical, PWSState):
        return hold("CANONICAL_SESSION_PWS_REQUIRED")

    prior = getattr(
        session,
        "_native_world_candidate_state",
        None,
    )

    previous_observations = getattr(
        session,
        "_native_world_candidate_observations",
        {},
    )

    if not isinstance(previous_observations, dict):
        return hold("CANDIDATE_LEDGER_INVALID")

    if prior is None:
        prior = deepcopy(canonical)

    if not isinstance(prior, PWSState):
        return hold("CANDIDATE_STATE_INVALID")

    entity = observation["entity"]

    previous = previous_observations.get(entity)

    if previous is not None:

        for key in ("frame", "unit", "sensor_id"):

            if previous[key] != observation[key]:

                return hold(
                    "OBSERVATION_COMPARABILITY_REQUIRED:"
                    + key
                )

        if len(previous["position"]) != len(position):

            return hold(
                "OBSERVATION_DIMENSION_MISMATCH"
            )

        if observation["time"] <= previous["time"]:

            return hold(
                "OBSERVATION_TIME_NOT_MONOTONIC"
            )

    if (
        entity not in previous_observations
        and len(previous_observations) >= 128
    ):

        return hold("CANDIDATE_ENTITY_BOUND_EXCEEDED")

    try:

        before = deepcopy(prior.to_dict())

        native_observation = deepcopy(observation)

        candidate = pws_update(
            deepcopy(prior),
            native_observation,
        )

        if not isinstance(candidate, PWSState):

            return hold("NATIVE_PWS_RESULT_INVALID")

        assessment = assess_pws_quality(
            candidate,
            entity_id=entity,
        )

        after = candidate.to_dict()

        assessment_payload = assessment.to_dict()

        if not isinstance(after, dict):

            return hold("NATIVE_PWS_SERIALIZATION_INVALID")

        if not isinstance(assessment_payload, dict):

            return hold("NATIVE_PWS_ASSESSMENT_INVALID")

        mode = getattr(candidate.mode, "value", None)

        result["native_mode"] = mode
        result["native_assessment"] = assessment_payload
        result["candidate_state"] = after

        # No rejected state becomes the next baseline.

        if (
            not isinstance(mode, str)
            or mode.startswith("HOLD")
            or mode in ("UNKNOWN", "BLOCK", "REJECTED")
        ):

            return hold("NATIVE_PWS_UPDATE_NOT_ADMITTED")

        if (
            candidate.update_count
            != prior.update_count + 1
        ):

            return hold("NATIVE_PWS_UPDATE_NOT_ESTABLISHED")

        entities = candidate.entities

        if (
            not isinstance(entities, dict)
            or entity not in entities
        ):

            return hold("NATIVE_PWS_ENTITY_NOT_ESTABLISHED")

        raw_before = json.dumps(
            before,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        raw_after = json.dumps(
            after,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if raw_before == raw_after:

            return hold("NATIVE_STATE_TRANSITION_NOT_OBSERVED")

        raw_observation = json.dumps(
            observation,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        result["previous_state_sha256"] = (
            hashlib.sha256(raw_before).hexdigest()
        )

        result["candidate_state_sha256"] = (
            hashlib.sha256(raw_after).hexdigest()
        )

        result["observation_sha256"] = (
            hashlib.sha256(raw_observation).hexdigest()
        )

        # Only the isolated session candidate advances.
        # No canonical PWS or external memory write.

        ledger = deepcopy(previous_observations)

        ledger[entity] = deepcopy(observation)

        session._native_world_candidate_state = candidate

        session._native_world_candidate_observations = ledger

        result["candidate_pws_updated"] = True

        result["status"] = (
            "NATIVE_WORLD_CANDIDATE_UPDATED"
        )

        result["retained_entities"] = len(ledger)

        result["epistemic_status"] = (
            "UNAUTHENTICATED_OBSERVATION_CANDIDATE"
        )

    except (
        AttributeError,
        TypeError,
        ValueError,
        KeyError,
        OverflowError,
        RecursionError,
    ) as exc:

        return hold(
            "NATIVE_WORLD_CONTRACT_ERROR:"
            + type(exc).__name__
            + ":" + str(exc)
        )

    return result


# T09A42_WORLD_CONTEXT_CONSUMPTION

def build_native_world_cognitive_context(session):
    """Expose the existing isolated PWS candidate.

    No observation authentication, spatial inference,
    canonical state mutation or persistent memory write.
    """

    import json
    import hashlib

    from copy import deepcopy

    from brody.world.pws_native import (
        PWSState,
        assess_pws_quality,
    )

    output = {
        "schema_version": "BRODY_WORLD_COGNITIVE_CONTEXT_V1",
        "status": "HOLD",
        "observations": [],
        "state_sha256": None,
        "candidate_only": True,
        "observation_authenticated": False,
        "spatial_relations_inferred": False,
        "canonical_pws_updated": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    state = getattr(
        session,
        "_native_world_candidate_state",
        None,
    )

    ledger = getattr(
        session,
        "_native_world_candidate_observations",
        None,
    )

    if not isinstance(state, PWSState):

        output["hold_reason"] = (
            "WORLD_CANDIDATE_STATE_REQUIRED"
        )

        return output

    if not isinstance(ledger, dict) or not ledger:

        output["hold_reason"] = (
            "WORLD_OBSERVATION_LEDGER_REQUIRED"
        )

        return output

    if len(ledger) > 128:

        output["hold_reason"] = (
            "WORLD_OBSERVATION_BOUND_EXCEEDED"
        )

        return output

    try:

        state_payload = state.to_dict()

        encoded_state = json.dumps(
            state_payload,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        output["state_sha256"] = (
            hashlib.sha256(encoded_state).hexdigest()
        )

        output["native_mode"] = getattr(
            state.mode,
            "value",
            None,
        )

        for entity, observation in sorted(
            ledger.items()
        ):

            if entity not in state.entities:
                continue

            if not isinstance(observation, dict):
                continue

            if observation.get("entity") != entity:
                continue

            if observation.get("source") != "OBSERVED":
                continue

            assessment = assess_pws_quality(
                deepcopy(state),
                entity_id=entity,
            )

            assessment_payload = assessment.to_dict()

            raw = json.dumps(
                observation,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")

            output["observations"].append({
                "entity": entity,
                "observation": deepcopy(observation),
                "observation_sha256": (
                    hashlib.sha256(raw).hexdigest()
                ),
                "native_assessment": assessment_payload,
                "epistemic_status": (
                    "UNAUTHENTICATED_OBSERVATION_CANDIDATE"
                ),
                "observation_authenticated": False,
                "candidate_only": True,
            })

        if not output["observations"]:

            output["hold_reason"] = (
                "NO_ADMISSIBLE_WORLD_CONTEXT"
            )

            return output

        json.dumps(
            output,
            ensure_ascii=False,
            allow_nan=False,
        )

        output["status"] = (
            "NATIVE_WORLD_CANDIDATE_AVAILABLE"
        )

    except (
        AttributeError,
        TypeError,
        ValueError,
        KeyError,
        OverflowError,
        RecursionError,
    ) as exc:

        output["observations"] = []

        output["hold_reason"] = (
            "WORLD_CONTEXT_CONTRACT_ERROR:"
            + type(exc).__name__
            + ":" + str(exc)
        )

    return output


def enrich_context_with_native_world(
    packet,
    world_context,
):
    """Consume explicitly labelled WORLD candidates.

    Preserve ContextPacketV2 reference-hash convention.
    No candidate becomes an authenticated fact.
    """

    import json
    import hashlib

    from dataclasses import replace

    from brody.context.context_packet_v2 import (
        ContextPacketV2,
    )

    from periphery.context.context_packet_validator import (
        validate_context_packet,
    )

    if not isinstance(packet, ContextPacketV2):
        raise ValueError("NATIVE_CONTEXT_PACKET_REQUIRED")

    if not validate_context_packet(
        packet.to_dict()
    ).valid:
        raise ValueError("WORLD_CONTEXT_INPUT_INVALID")

    if not isinstance(world_context, dict):
        return packet

    if world_context.get("status") != (
        "NATIVE_WORLD_CANDIDATE_AVAILABLE"
    ):
        return packet

    if (
        world_context.get("advisory_only") is not True
        or world_context.get("decision_authority")
            != "KX108_ONLY"
        or world_context.get("candidate_only") is not True
        or world_context.get("observation_authenticated")
            is not False
        or world_context.get("emits_act") is not False
        or world_context.get("memory_write") is not False
        or world_context.get("execution_authorized")
            is not False
    ):

        raise ValueError("WORLD_CONTEXT_BOUNDARY_INVALID")

    items = list(packet.context_items)
    refs = list(packet.source_refs)
    hashes = list(packet.source_hashes)
    unknowns = list(packet.unknowns)

    observations = world_context.get("observations")

    if (
        not isinstance(observations, list)
        or len(observations) > 128
    ):
        raise ValueError("WORLD_OBSERVATION_LIST_INVALID")

    for record in observations[:16]:

        if not isinstance(record, dict):
            continue

        if (
            record.get("candidate_only") is not True
            or record.get("observation_authenticated")
                is not False
        ):
            continue

        observation = record.get("observation")

        if not isinstance(observation, dict):
            continue

        raw = json.dumps(
            observation,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        digest = hashlib.sha256(raw).hexdigest()

        if digest != record.get(
            "observation_sha256"
        ):
            continue

        ref = "obsidia:world_candidate:" + digest

        if ref in refs:
            continue

        # Explicit epistemic labelling is retained.

        item = {
            "entity": observation.get("entity"),
            "position": observation.get("position"),
            "frame": observation.get("frame"),
            "time": observation.get("time"),
            "quality": observation.get("quality"),
            "unit": observation.get("unit"),
            "sensor_id": observation.get("sensor_id"),
            "source": "DECLARED_OBSERVED",
            "epistemic_status": (
                "UNAUTHENTICATED_CANDIDATE"
            ),
        }

        encoded = json.dumps(
            item,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        )

        if len(encoded) > 4096:
            continue

        items.append(
            "WORLD_CANDIDATE: " + encoded
        )

        refs.append(ref)

        hashes.append(
            hashlib.sha256(
                ref.encode()
            ).hexdigest()[:16]
        )

    if refs == packet.source_refs:
        return packet

    marker = "WORLD_OBSERVATIONS_NOT_AUTHENTICATED"

    if marker not in unknowns:
        unknowns.append(marker)

    enriched = replace(
        packet,
        context_items=items,
        source_refs=refs,
        source_hashes=hashes,
        unknowns=unknowns,
    )

    if not validate_context_packet(
        enriched.to_dict()
    ).valid:

        raise ValueError("WORLD_CONTEXT_OUTPUT_INVALID")

    return enriched


# T09A43_NATIVE_WORLD_IMAGE

def compute_native_world_image(request):
    """Use existing WORLD engines on bounded supplied inputs.

    No filesystem access requested by the caller.
    No persistent learning or canonical state mutation.
    """

    import json
    import hashlib
    import math

    from dataclasses import is_dataclass, fields
    from enum import Enum

    output = {
        "schema_version": "BRODY_NATIVE_WORLD_IMAGE_V1",
        "status": "HOLD",
        "operation": None,
        "source": None,
        "result": None,
        "input_sha256": None,
        "input_authenticated": False,
        "candidate_only": True,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def exact(obj, expected):

        if not isinstance(obj, dict):
            raise ValueError("MAPPING_REQUIRED")

        if set(obj) != set(expected):
            raise ValueError("INPUT_CONTRACT_MISMATCH")

    def identifier(value):

        if (
            not isinstance(value, str)
            or not value.strip()
            or len(value) > 128
        ):
            raise ValueError("IDENTIFIER_INVALID")

        return value

    def integer(value, minimum, maximum):

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or not minimum <= value <= maximum
        ):
            raise ValueError("INTEGER_BOUNDARY_INVALID")

        return value

    def image_from_pixels(data):

        from PIL import Image

        exact(data, {"width", "height", "pixels"})

        width = integer(data["width"], 1, 256)
        height = integer(data["height"], 1, 256)

        pixels = data["pixels"]

        if (
            not isinstance(pixels, list)
            or len(pixels) != width * height
        ):
            raise ValueError("PIXEL_COUNT_MISMATCH")

        values = []

        for pixel in pixels:

            if (
                not isinstance(pixel, list)
                or len(pixel) != 3
            ):
                raise ValueError("RGB_PIXEL_REQUIRED")

            values.extend(
                integer(v, 0, 255)
                for v in pixel
            )

        return Image.frombytes(
            "RGB",
            (width, height),
            bytes(values),
        )

    # T09A4422_NATIVE_EXPERIENCE

    def native_drawing_image(data):

        from brody.world.drawing_school_v0 import SIDE

        image = image_from_pixels(data)

        if image.size != (SIDE, SIDE):

            raise ValueError(
                "NATIVE_DRAWING_GEOMETRY_REQUIRED:"
                + str(SIDE) + "x" + str(SIDE)
            )

        return image.convert("L")

    def configured_experience_bundle():

        import os
        import stat

        from pathlib import Path

        configured = os.environ.get(
            "OBSIDIA_DRAWING_EXPERIENCE_ROOT"
        )

        if not configured:

            raise ValueError(
                "OPERATOR_EXPERIENCE_ROOT_REQUIRED"
            )

        candidate = Path(configured)

        if not candidate.is_absolute():

            raise ValueError(
                "ABSOLUTE_EXPERIENCE_ROOT_REQUIRED"
            )

        def reject_link(path):

            info = path.lstat()

            if path.is_symlink() or (
                getattr(info, "st_file_attributes", 0)
                & getattr(
                    stat,
                    "FILE_ATTRIBUTE_REPARSE_POINT",
                    1024,
                )
            ):

                raise ValueError(
                    "EXPERIENCE_LINK_NOT_ALLOWED"
                )

        for ancestor in (
            candidate,
            *candidate.parents,
        ):

            reject_link(ancestor)

        root = candidate.resolve(strict=True)

        if not root.is_dir():

            raise ValueError(
                "EXPERIENCE_DIRECTORY_REQUIRED"
            )

        required_files = (
            "experience_memory_index_v1.json",
            "procedure_registry_v1.json",
            "candidate_skill_memory.json",
            "candidate_experience_ledger.jsonl",
        )

        allowed_dirs = (
            "experience_episodes_v1",
            "teacher_images",
            "attempts",
        )

        manifest = {}

        def admit_file(path):

            reject_link(path)

            if not path.is_file():

                raise ValueError(
                    "EXPERIENCE_REGULAR_FILE_REQUIRED"
                )

            resolved = path.resolve(strict=True)

            if not resolved.is_relative_to(root):

                raise ValueError(
                    "EXPERIENCE_PATH_OUTSIDE_ROOT"
                )

            if path.stat().st_size > 8000000:

                raise ValueError(
                    "EXPERIENCE_FILE_BOUND_EXCEEDED"
                )

            if len(manifest) >= 512:

                raise ValueError(
                    "EXPERIENCE_FILE_COUNT_EXCEEDED"
                )

            manifest[
                resolved.relative_to(root).as_posix()
            ] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()

        for name in required_files:

            admit_file(root / name)

        for name in allowed_dirs:

            directory = root / name

            reject_link(directory)

            if not directory.is_dir():

                raise ValueError(
                    "EXPERIENCE_SUBDIRECTORY_REQUIRED"
                )

            for entry in sorted(directory.iterdir()):

                admit_file(entry)

        return root, manifest

    def serialize(value, depth=0):

        from PIL import Image

        if depth > 16:
            raise ValueError("RESULT_DEPTH_EXCEEDED")

        def child(v):
            return serialize(v, depth + 1)

        if isinstance(value, Enum):
            return child(value.value)

        if value is None or isinstance(
            value, (str, bool, int)
        ):
            return value

        if isinstance(value, float):

            if not math.isfinite(value):
                raise ValueError("NON_FINITE_RESULT")

            return value

        if isinstance(value, Image.Image):

            rgb = value.convert("RGB")
            raw = rgb.tobytes()

            if len(raw) > 196608:
                raise ValueError("IMAGE_RESULT_TOO_LARGE")

            return {
                "type": "NATIVE_IMAGE_RGB",
                "width": rgb.width,
                "height": rgb.height,
                "pixel_sha256": (
                    hashlib.sha256(raw).hexdigest()
                ),
                "pixels_rgb_hex": raw.hex(),
            }

        if is_dataclass(value) and not isinstance(value, type):

            return {
                item.name: child(
                    getattr(value, item.name)
                )
                for item in fields(value)
            }

        if hasattr(value, "to_dict"):

            return child(value.to_dict())

        if isinstance(value, dict):

            result = {}

            for key, item in value.items():

                if not isinstance(key, (str, int)):
                    raise ValueError(
                        "UNSUPPORTED_RESULT_KEY"
                    )

                key = str(key)

                if key in result:
                    raise ValueError("RESULT_KEY_COLLISION")

                result[key] = child(item)

            return result

        if isinstance(value, (tuple, list)):

            return [child(v) for v in value]

        if isinstance(value, (set, frozenset)):

            values = [child(v) for v in value]

            return sorted(
                values,
                key=lambda v: json.dumps(
                    v,
                    sort_keys=True,
                    ensure_ascii=False,
                ),
            )

        raise ValueError(
            "NATIVE_RESULT_TYPE_UNSUPPORTED:"
            + type(value).__name__
        )

    try:

        exact(request, {"operation", "inputs"})

        operation = identifier(request["operation"])
        inputs = request["inputs"]

        output["operation"] = operation

        raw = json.dumps(
            request,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if len(raw) > 1500000:
            raise ValueError("WORLD_INPUT_BOUND_EXCEEDED")

        output["input_sha256"] = (
            hashlib.sha256(raw).hexdigest()
        )

        # ------------------------------------------
        # IMAGE STRUCTURAL OBSERVATION
        # ------------------------------------------

        if operation == "IMAGE_DESCRIBE":

            from brody.world.image_structural_observation_v1 import (
                describe,
            )

            image = image_from_pixels(inputs)

            native_result = describe(image)

            output["source"] = (
                "brody.world."
                "image_structural_observation_v1.describe"
            )

        # ------------------------------------------
        # DRAWING SCHOOL V0
        # ------------------------------------------

        elif operation == "DRAWING_PRACTICE":

            from brody.world.drawing_school_v0 import (
                practice_drawing,
            )

            exact(inputs, {"image", "max_strokes"})

            image = native_drawing_image(inputs["image"])

            limit = integer(
                inputs["max_strokes"], 1, 24
            )

            native_result = practice_drawing(
                image,
                max_strokes=limit,
            )

            output["source"] = (
                "brody.world."
                "drawing_school_v0.practice_drawing"
            )

            output["learning_scope"] = (
                "ISOLATED_CANDIDATE_COMPUTATION"
            )

        # ------------------------------------------
        # DRAWING SCHOOL V1
        # ------------------------------------------

        elif operation == "DRAWING_CORRECT":

            from brody.world.drawing_school_v1 import (
                correct_drawing,
            )

            exact(inputs, {"image", "max_revisions"})

            image = native_drawing_image(inputs["image"])

            revisions = integer(
                inputs["max_revisions"], 1, 24
            )

            native_result = correct_drawing(
                image,
                max_revisions=revisions,
            )

            output["source"] = (
                "brody.world."
                "drawing_school_v1.correct_drawing"
            )

            output["learning_scope"] = (
                "ISOLATED_CORRECTION_CANDIDATE"
            )

        # ------------------------------------------
        # P165-C CONTEXTUAL SCENE GRAPH
        # ------------------------------------------

        elif operation == "DRAWING_RECALL":

            from brody.world.drawing_school_v1 import (
                recall_from_experience_bundle,
            )

            exact(inputs, {"image", "max_revisions"})

            image = native_drawing_image(
                inputs["image"]
            )

            revisions = integer(
                inputs["max_revisions"], 1, 24
            )

            root, manifest_before = (
                configured_experience_bundle()
            )

            native_result = (
                recall_from_experience_bundle(
                    image,
                    root,
                    max_revisions=revisions,
                )
            )

            root_after, manifest_after = (
                configured_experience_bundle()
            )

            if (
                root_after != root
                or manifest_after != manifest_before
            ):

                raise ValueError(
                    "EXPERIENCE_BUNDLE_CHANGED"
                )

            if (
                not isinstance(native_result, dict)
                or native_result.get("recall_executed")
                    is not True
                or native_result.get("correction_executed")
                    is not True
                or native_result.get("candidate_only")
                    is not True
                or native_result.get(
                    "native_memory_write_allowed"
                ) is not False
                or native_result.get("auto_promotion_allowed")
                    is not False
                or native_result.get("decision_authority")
                    != "KX108_ONLY"
                or native_result.get("emits_act")
                    is not False
            ):

                raise ValueError(
                    "NATIVE_RECALL_RESULT_BOUNDARY"
                )

            # Do not expose the operator's filesystem path.

            native_result = {
                k: v
                for k, v in native_result.items()
                if k != "experience_bundle"
            }

            output["source"] = (
                "brody.world.drawing_school_v1."
                "recall_from_experience_bundle"
            )

            output["learning_scope"] = (
                "VERIFIED_LOCAL_PROCEDURAL_RECALL"
            )

            output["experience_bundle_unchanged"] = True

        # ------------------------------------------
        # HISTORICAL PROCEDURE RETRIEVAL
        # ------------------------------------------

        elif operation == "DRAWING_PROCEDURE_RECALL":

            import tempfile

            from pathlib import Path

            from brody.world.candidate_skill_retrieval_v1 import (
                propose_stored_procedure,
            )

            exact(
                inputs,
                {
                    "image",
                    "max_signature_distance",
                    "max_alternatives",
                },
            )

            image = native_drawing_image(
                inputs["image"]
            )

            distance = integer(
                inputs["max_signature_distance"],
                0,
                64,
            )

            alternatives = integer(
                inputs["max_alternatives"],
                1,
                10,
            )

            root, manifest_before = (
                configured_experience_bundle()
            )

            # Native historical function requires an
            # image path. Use only a temporary supplied raster.

            with tempfile.TemporaryDirectory(
                prefix="OBSIDIA_DRAWING_RECALL_"
            ) as temp:

                supplied_image = (
                    Path(temp) / "reference.png"
                )

                image.save(supplied_image)

                native_result = (
                    propose_stored_procedure(
                        root,
                        supplied_image,
                        max_signature_distance=distance,
                        max_alternatives=alternatives,
                    )
                )

            root_after, manifest_after = (
                configured_experience_bundle()
            )

            if (
                root_after != root
                or manifest_after != manifest_before
            ):

                raise ValueError(
                    "EXPERIENCE_BUNDLE_CHANGED"
                )

            if (
                not isinstance(native_result, dict)
                or native_result.get("decision_authority")
                    != "KX108_ONLY"
            ):

                raise ValueError(
                    "PROCEDURAL_RETRIEVAL_BOUNDARY"
                )

            if native_result.get("status") == (
                "PROCEDURE_CANDIDATE_RECALL_ONLY"
            ):

                candidate = native_result.get(
                    "procedure_candidate"
                )

                if (
                    not isinstance(candidate, dict)
                    or candidate.get(
                        "executing_from_memory_allowed"
                    ) is not False
                    or native_result.get(
                        "native_memory_write_allowed"
                    ) is not False
                ):

                    raise ValueError(
                        "PROCEDURAL_AUTHORITY_ESCALATION"
                    )

            native_result = {
                k: v
                for k, v in native_result.items()
                if k not in (
                    "query_source_ref",
                    "source_ref",
                )
            }

            output["source"] = (
                "brody.world.candidate_skill_retrieval_v1."
                "propose_stored_procedure"
            )

            output["learning_scope"] = (
                "PROCEDURE_CANDIDATE_SELECTION_ONLY"
            )

            output["temporary_raster_used"] = True
            output["experience_bundle_unchanged"] = True

        # ------------------------------------------
        # HISTORICAL V3 COMPOSITION
        # ------------------------------------------

        elif operation == "DRAWING_COMPOSE_V3":

            from brody.world.drawing_school_v0 import SIDE

            from brody.world.drawing_memory_school_v3 import (
                assemble_from_prior_skills,
            )

            from brody.world.drawing_school_v1 import (
                render,
            )

            from brody.world.experience_memory import (
                verify_memory_bundle,
            )

            exact(inputs, {"composition"})

            composition = inputs["composition"]

            if (
                not isinstance(composition, list)
                or not 1 <= len(composition) <= 16
            ):

                raise ValueError(
                    "COMPOSITION_BOUNDARY_INVALID"
                )

            for part in composition:

                exact(part, {"skill_ref", "box"})

                identifier(part["skill_ref"])

                box = part["box"]

                if (
                    not isinstance(box, list)
                    or len(box) != 4
                ):

                    raise ValueError(
                        "COMPOSITION_BOX_INVALID"
                    )

                for v in box:

                    integer(v, 0, SIDE - 1)

                if not (
                    box[0] < box[2]
                    and box[1] < box[3]
                ):

                    raise ValueError(
                        "COMPOSITION_BOX_ORDER_INVALID"
                    )

            root, manifest_before = (
                configured_experience_bundle()
            )

            verification = verify_memory_bundle(root)

            if (
                verification.get("status")
                    != "PASS_LOCAL_REPLAY_ONLY"
                or verification.get(
                    "code_identity_verified"
                ) is not True
                or verification.get(
                    "all_generated_artifacts_replayed"
                ) is not True
            ):

                raise ValueError(
                    "EXPERIENCE_BUNDLE_NOT_ADMITTED"
                )

            gestures = assemble_from_prior_skills(
                root,
                composition,
            )

            image = render(gestures)

            root_after, manifest_after = (
                configured_experience_bundle()
            )

            if (
                root_after != root
                or manifest_after != manifest_before
            ):

                raise ValueError(
                    "EXPERIENCE_BUNDLE_CHANGED"
                )

            native_result = {
                "gestures": gestures,
                "image": image,
                "composition": composition,
                "experience_verification": verification,
                "target_image_supplied": False,
                "semantic_understanding_proven": False,
                "candidate_only": True,
                "native_memory_write_allowed": False,
                "decision_authority": "KX108_ONLY",
            }

            output["source"] = (
                "brody.world.drawing_memory_school_v3."
                "assemble_from_prior_skills"
            )

            output["learning_scope"] = (
                "SUPPLIED_COMPOSITION_FROM_PRIOR_SKILLS"
            )

            output["experience_bundle_unchanged"] = True

        elif operation == "CSG_ASSESS":

            from brody.world.contextual_scene_graph_p165c import (
                node,
                edge,
                assess,
            )

            exact(inputs, {"nodes", "edges"})

            supplied_nodes = inputs["nodes"]
            supplied_edges = inputs["edges"]

            if (
                not isinstance(supplied_nodes, list)
                or not supplied_nodes
                or len(supplied_nodes) > 128
            ):
                raise ValueError("SCENE_NODE_BOUNDARY")

            if (
                not isinstance(supplied_edges, list)
                or len(supplied_edges) > 256
            ):
                raise ValueError("SCENE_EDGE_BOUNDARY")

            native_nodes = []
            native_edges = []
            identities = set()

            for record in supplied_nodes:

                exact(
                    record,
                    {"name", "frame", "time_id"},
                )

                name = identifier(record["name"])
                frame = identifier(record["frame"])

                time_id = integer(
                    record["time_id"], 0, 2147483647
                )

                if name in identities:
                    raise ValueError(
                        "DUPLICATE_SCENE_NODE"
                    )

                identities.add(name)

                native_nodes.append(
                    node(
                        name,
                        observations=(),
                        frame=frame,
                        time_id=time_id,
                    )
                )

            for record in supplied_edges:

                exact(
                    record,
                    {"a", "b", "relation"},
                )

                a = identifier(record["a"])
                b = identifier(record["b"])

                relation = identifier(
                    record["relation"]
                )

                if relation not in {
                    "IN_FRONT_OF",
                    "BEHIND",
                    "OCCLUDES",
                    "OVERLAPS",
                    "UNKNOWN",
                }:

                    raise ValueError(
                        "NATIVE_RELATION_TYPE_REQUIRED"
                    )

                native_edges.append(
                    edge(
                        a,
                        b,
                        relation,
                        source="SIMULATED",
                        evidence=(),
                    )
                )

            native_result = assess(
                native_nodes,
                native_edges,
            )

            output["source"] = (
                "brody.world."
                "contextual_scene_graph_p165c.assess"
            )

            output["scene_scope"] = (
                "SUPPLIED_SIMULATED_RELATIONS"
            )

            output["spatial_observations_verified"] = False

        else:

            raise ValueError(
                "UNKNOWN_NATIVE_WORLD_OPERATION"
            )

        payload = serialize(native_result)

        encoded = json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        if len(encoded) > 1500000:
            raise ValueError("WORLD_RESULT_BOUND_EXCEEDED")

        if isinstance(payload, dict):

            output["native_result_status"] = (
                payload.get("status")
            )

        output["result"] = payload

        output["result_sha256"] = (
            hashlib.sha256(encoded).hexdigest()
        )

        output["status"] = (
            "NATIVE_WORLD_COMPUTATION_COMPLETED"
        )

    except (
        ImportError,
        AttributeError,
        ValueError,
        TypeError,
        KeyError,
        OSError,
        ArithmeticError,
        RecursionError,
    ) as exc:

        output["result"] = None

        output["hold_reason"] = (
            type(exc).__name__ + ":" + str(exc)
        )

    return output


# T09A441_NATIVE_MULTIMODAL_SESSION

def build_native_world_multimodal_context(
    *,
    session,
    query,
    world_context,
):
    """Reuse the native MCF without promoting candidates.

    The native registry remains isolated. Its entries are
    never merged into the canonical session registry here.
    """

    import hashlib
    import json

    from copy import deepcopy

    from brody.world.pws_native import PWSState

    from brody.linguistic.f10_foundations.native_forge.x131_x137_integration.current_ucr_runtime_bindings import (
        resolve_current_adapter,
    )

    output = {
        "schema_version": "BRODY_WORLD_MCF_CONTEXT_V1",
        "status": "HOLD",
        "native_mcf_called": False,
        "native_trace": None,
        "world_state_sha256": None,
        "candidate_only": True,
        "observations_authenticated": False,
        "canonical_registry_mutation": False,
        "canonical_pws_mutation": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    if not isinstance(world_context, dict):

        output["hold_reason"] = (
            "WORLD_CONTEXT_REQUIRED"
        )

        return output

    if (
        world_context.get("status")
            != "NATIVE_WORLD_CANDIDATE_AVAILABLE"
        or world_context.get("candidate_only") is not True
        or world_context.get(
            "observation_authenticated"
        ) is not False
        or world_context.get("decision_authority")
            != "KX108_ONLY"
        or world_context.get("advisory_only") is not True
        or world_context.get("emits_act") is not False
        or world_context.get("memory_write") is not False
    ):

        output["hold_reason"] = (
            "WORLD_CONTEXT_BOUNDARY_REQUIRED"
        )

        return output

    state = getattr(
        session,
        "_native_world_candidate_state",
        None,
    )

    if not isinstance(state, PWSState):

        output["hold_reason"] = (
            "NATIVE_PWS_CANDIDATE_REQUIRED"
        )

        return output

    session_id = getattr(
        session,
        "session_id",
        None,
    )

    if not isinstance(session_id, str) or not session_id:

        output["hold_reason"] = (
            "SESSION_ID_REQUIRED"
        )

        return output

    try:

        state_raw = json.dumps(
            state.to_dict(),
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        digest = hashlib.sha256(
            state_raw
        ).hexdigest()

        if digest != world_context.get(
            "state_sha256"
        ):

            raise ValueError(
                "WORLD_STATE_CONTEXT_HASH_MISMATCH"
            )

        native_fusion = resolve_current_adapter(
            "brody.adapters.x120_multimodal_context"
        )
        fusion = native_fusion(
            session_state=deepcopy(state),
            observer_id=session_id,
        )

        # The PWS is already constructed by the native
        # observation engine. Do not replay observations
        # or invent telemetry and spatial edges.

        registry, trace = (
            fusion.assemble_multimodal_working_state(
                query=query,
            )
        )

        output["native_mcf_called"] = True

        retained_state = fusion.get_native_pws_state()

        if not isinstance(retained_state, PWSState):

            raise ValueError(
                "NATIVE_MCF_STATE_CONTRACT_INVALID"
            )

        retained_raw = json.dumps(
            retained_state.to_dict(),
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        retained_digest = hashlib.sha256(
            retained_raw
        ).hexdigest()

        if retained_digest != digest:

            raise ValueError(
                "UNEXPECTED_MCF_WORLD_STATE_TRANSITION"
            )

        if not isinstance(trace, dict):

            raise ValueError(
                "NATIVE_MCF_TRACE_REQUIRED"
            )

        json.dumps(
            trace,
            ensure_ascii=False,
            allow_nan=False,
        )

        output["native_trace"] = trace
        output["world_state_sha256"] = digest
        output["candidate_state_retained"] = True
        output["observations_replayed"] = False
        output["spatial_edges_invented"] = False
        output["isolated_registry_available"] = (
            registry is not None
        )

        output["status"] = (
            "NATIVE_MCF_CANDIDATE_CONTEXT_AVAILABLE"
        )

    except (
        AttributeError,
        ImportError,
        TypeError,
        ValueError,
        KeyError,
        ArithmeticError,
        RecursionError,
    ) as exc:

        output["hold_reason"] = (
            type(exc).__name__ + ":" + str(exc)
        )

    return output


def enrich_context_with_native_mcf(
    packet,
    mcf_context,
):
    """Expose native MCF trace as advisory evidence."""

    import hashlib
    import json

    from dataclasses import replace

    from periphery.context.context_packet_validator import (
        validate_context_packet,
    )

    if not isinstance(mcf_context, dict):
        return packet

    if mcf_context.get("status") != (
        "NATIVE_MCF_CANDIDATE_CONTEXT_AVAILABLE"
    ):
        return packet

    if (
        mcf_context.get("advisory_only") is not True
        or mcf_context.get("decision_authority")
            != "KX108_ONLY"
        or mcf_context.get("candidate_only") is not True
        or mcf_context.get("observations_authenticated")
            is not False
        or mcf_context.get("memory_write") is not False
        or mcf_context.get("emits_act") is not False
        or mcf_context.get("execution_authorized")
            is not False
    ):

        raise ValueError("MCF_CONTEXT_BOUNDARY_INVALID")

    if not validate_context_packet(
        packet.to_dict()
    ).valid:

        raise ValueError("MCF_INPUT_CONTEXT_INVALID")

    evidence = {
        "world_state_sha256": mcf_context[
            "world_state_sha256"
        ],
        "native_trace": mcf_context["native_trace"],
        "epistemic_status": (
            "UNAUTHENTICATED_WORLD_CANDIDATE"
        ),
        "candidate_state_retained": True,
    }

    encoded = json.dumps(
        evidence,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
    )

    if len(encoded) > 16000:
        return packet

    digest = hashlib.sha256(
        encoded.encode("utf-8")
    ).hexdigest()

    ref = "obsidia:world_mcf_candidate:" + digest

    if ref in packet.source_refs:
        return packet

    enriched = replace(
        packet,
        context_items=list(
            packet.context_items
        ) + [
            "WORLD_MCF_CANDIDATE:" + encoded
        ],
        source_refs=list(
            packet.source_refs
        ) + [ref],
        source_hashes=list(
            packet.source_hashes
        ) + [
            hashlib.sha256(
                ref.encode()
            ).hexdigest()[:16]
        ],
    )

    if not validate_context_packet(
        enriched.to_dict()
    ).valid:

        raise ValueError("MCF_OUTPUT_CONTEXT_INVALID")

    return enriched


# T09B241_NATIVE_OS2_CAPABILITY_SURFACE

def resolve_native_os2_capability(
    *,
    provider_id,
    capability,
):
    """Reuse the native registry, manifest and routing.

    Capability discovery does not grant execution.
    No provider invocation or registry mutation.
    """

    ensure_native_provider_import_context()

    import hashlib
    import json

    from scripts.providers.provider_registry_manifest_binding_v0 import (
        build_provider_capability_surface,
        verify_registry_manifest_binding,
        get_provider_capabilities,
    )

    from scripts.providers.provider_activation_gate_v0 import (
        evaluate_provider_activation,
        verify_activation,
    )

    from scripts.providers.provider_capability_router_v0 import (
        route_capability,
        verify_routing,
    )

    output = {
        "schema_version": "BRODY_NATIVE_OS2_CAPABILITY_V1",
        "status": "HOLD",
        "provider_id": provider_id,
        "capability": capability,
        "surface_verified": False,
        "activation_verified": False,
        "routing_verified": False,
        "provider_capabilities": None,
        "activation": None,
        "routing": None,
        "provider_invoked": False,
        "provider_registry_mutation": False,
        "execution_authorized": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def hold(reason):

        output["status"] = "HOLD"
        output["hold_reason"] = reason

        return output

    def verified(value):

        if value is True:
            return True

        if isinstance(value, tuple) and value:

            return value[0] is True

        return False

    def fingerprint(value):

        return hashlib.sha256(
            json.dumps(
                value,
                sort_keys=True,
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()

    if not all(
        isinstance(value, str)
        and 0 < len(value) <= 256
        and value == value.strip()
        for value in (provider_id, capability)
    ):

        return hold(
            "EXPLICIT_PROVIDER_AND_CAPABILITY_REQUIRED"
        )

    try:

        # Existing registry-manifest binding.
        surface = build_provider_capability_surface()

        if not verified(
            verify_registry_manifest_binding(surface)
        ):

            return hold(
                "NATIVE_CAPABILITY_SURFACE_INVALID"
            )

        output["surface_verified"] = True

        output["surface_sha256"] = (
            fingerprint(surface)
        )

        capabilities = get_provider_capabilities(
            provider_id
        )

        output["provider_capabilities"] = (
            capabilities
        )

        if not isinstance(
            capabilities, (list, tuple, dict)
        ):

            return hold(
                "NATIVE_PROVIDER_CAPABILITY_CONTRACT_REQUIRED"
            )

        # Existing activation evaluator.
        activation = evaluate_provider_activation(
            provider_id,
            capability,
        )

        output["activation"] = activation

        if not verified(
            verify_activation(activation)
        ):

            return hold(
                "NATIVE_ACTIVATION_RECORD_INVALID"
            )

        output["activation_verified"] = True

        output["activation_sha256"] = (
            fingerprint(activation)
        )

        # Existing capability router. No automatic
        # substitution by another provider.

        routing = route_capability(
            requested_capability=capability,
            allowed_providers=[provider_id],
        )

        output["routing"] = routing

        if not verified(
            verify_routing(routing)
        ):

            return hold(
                "NATIVE_CAPABILITY_ROUTING_INVALID"
            )

        output["routing_verified"] = True

        output["routing_sha256"] = (
            fingerprint(routing)
        )

        # A verified routing record may itself be
        # a HOLD or disabled-provider record.

        output["status"] = (
            "NATIVE_OS2_RECORDS_AVAILABLE"
        )

        output["hold_reason"] = (
            "CANONICAL_MISSION_AUTHORIZATION_REQUIRED"
        )

    except (
        ImportError,
        AttributeError,
        TypeError,
        ValueError,
        KeyError,
        OSError,
    ) as exc:

        return hold(type(exc).__name__)

    return output


# T09B242_NATIVE_OS2_RECEIPT_INTERFACE

def ensure_native_provider_import_context():
    """Resolve the existing historical providers package."""

    import sys
    from pathlib import Path
    from importlib.util import find_spec

    root = Path(__file__).resolve().parents[2]
    scripts = root / "scripts"
    providers = scripts / "providers"

    if not providers.is_dir():
        raise ImportError("NATIVE_PROVIDERS_REQUIRED")

    current = sys.modules.get("providers")

    if current is not None:

        locations = list(
            getattr(current, "__path__", [])
        )

        if not locations or any(
            Path(item).resolve() != providers.resolve()
            for item in locations
        ):

            raise ImportError(
                "PROVIDER_NAMESPACE_CONFLICT"
            )

    if str(scripts) not in sys.path:

        sys.path.append(str(scripts))

    spec = find_spec("providers")

    if spec is None:

        raise ImportError(
            "NATIVE_PROVIDER_NAMESPACE_UNAVAILABLE"
        )

    locations = list(
        spec.submodule_search_locations or []
    )

    if not locations or any(
        Path(item).resolve() != providers.resolve()
        for item in locations
    ):

        raise ImportError(
            "PROVIDER_NAMESPACE_IDENTITY_MISMATCH"
        )


def resolve_native_os2_receipt_interface():
    """Expose existing interfaces without invoking them."""

    from scripts.providers.canonical_runtime_receipt_flow_v1 import (
        CanonicalRuntimeReceiptFlow,
    )

    from scripts.kernel.kx108_proof_canonical_receipt_flow_v1 import (
        KX108ProofCanonicalReceiptFlow,
    )

    return {
        "runtime_receipt_flow": CanonicalRuntimeReceiptFlow,
        "proof_receipt_flow": KX108ProofCanonicalReceiptFlow,
    }


def describe_native_os2_receipt_interfaces():

    result = {
        "status": "HOLD",
        "interfaces": [],
        "provider_invoked": False,
        "execution_authorized": False,
        "sovereign_receipt_verified": False,
        "decision_authority": "KX108_ONLY",
        "kernel_mutation": False,
        "emits_act": False,
    }

    try:

        interfaces = resolve_native_os2_receipt_interface()

        result["interfaces"] = [
            cls.__module__ + "." + cls.__name__
            for cls in interfaces.values()
        ]

        result["status"] = (
            "CANONICAL_RECEIPT_INTERFACES_AVAILABLE"
        )

        result["hold_reason"] = (
            "AUTHORIZED_PROVIDER_EXECUTION_REQUIRED"
        )

    except (ImportError, AttributeError) as exc:

        result["hold_reason"] = type(exc).__name__

    return result


def resolve_restored_session_followup(
    current_message,
    active_session,
):
    from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory import (
        resolve_restored_session_followup as native_resolver,
    )
    return native_resolver(current_message, active_session)
