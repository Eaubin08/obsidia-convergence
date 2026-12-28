"""brody/cognition — Sous-système de cognition native et représentations multidimensionnelles.

Rassemble et unifie les capacités cognitives fondamentales d'Obsidia :
  1. Shazam Cognitif et hachage spectral.
  2. Ontologie des 34 Arbres, vecteur d'activation R^34 et signaux de contexte.
  3. Nuages de points 21D et moteur transversal des 11 balances.
  4. Mécanismes bio-animaux (fourmis / abeilles), cohérence de trajectoire et stigmergie.
  5. Détection des signaux faibles et évitement des impasses cognitives (dead paths).

Frontière stricte : 100% CPU, non-décisionnel, non-autorisant, sans ACT, autorité KX108_ONLY.
"""
from __future__ import annotations

import time
from typing import Any, Mapping, Optional

from brody.cognition.micro_core import run_micro_core
from brody.cognition.balance_engine import BrodyBalanceEngine
from brody.cognition.point_cloud_21d import BrodyPointCloud21DSelector
from brody.graph.cognitive_graph import build_cognitive_graph, CognitiveGraphSnapshot
from brody.math.ist import classify_intent, IntentionToken
from brody.math.phi_graph import build_phi_graph, PhiGraph
from brody.math.drift_classifier import DriftReport, classify_drift
from brody.methods import MethodSelectionContext, select_and_execute as _select_methods_native
from brody.cognition.shazam import (
    extract_features,
    cosine_similarity,
    filter_dominant,
    shazam,
    shazam_full_packet,
)
from brody.cognition.trees import (
    TreeEntry,
    get_all_trees,
    get_tree_by_id,
    get_trees_by_domain,
    get_tree_provenance,
    TreeActivationVector,
    build_activation_vector,
    uniform_activation,
    N_TREES,
    DEFAULT_THETA,
    DominantTreeResult,
    find_dominant_trees,
    ShazamCognitifResult,
    shazam_cognitif,
    MemoryWorldContext,
    map_memory_world,
    TreeSignalPacket,
    build_tree_signal_packet,
)

__all__ = [
    # Micro-Core & Stigmergie
    "run_micro_core",
    # Moteur de Balance
    "BrodyBalanceEngine",
    # Nuages de points 21D
    "BrodyPointCloud21DSelector",
    # Shazam Cognitif
    "extract_features",
    "cosine_similarity",
    "filter_dominant",
    "shazam",
    "shazam_full_packet",
    # Ontologie 34 Arbres
    "TreeEntry",
    "get_all_trees",
    "get_tree_by_id",
    "get_trees_by_domain",
    "get_tree_provenance",
    "TreeActivationVector",
    "build_activation_vector",
    "uniform_activation",
    "N_TREES",
    "DEFAULT_THETA",
    "DominantTreeResult",
    "find_dominant_trees",
    "ShazamCognitifResult",
    "shazam_cognitif",
    "MemoryWorldContext",
    "map_memory_world",
    "TreeSignalPacket",
    "build_tree_signal_packet",
    # Graphe cognitif natif
    "build_cognitive_graph",
    "CognitiveGraphSnapshot",
    # Noyau mathématique natif
    "classify_intent", "IntentionToken",
    "build_phi_graph", "PhiGraph",
    "DriftReport", "classify_drift",
    # Pipeline Cognitif Unifié
    "run_cognitive_pipeline",
]


def run_cognitive_pipeline(
    query: str,
    *,
    session_id: str = "session_cognition",
    language: str = "fr",
    balance_engine: Optional[BrodyBalanceEngine] = None,
    point_cloud_selector: Optional[BrodyPointCloud21DSelector] = None,
    theta: float = DEFAULT_THETA,
) -> dict[str, Any]:
    """
    Exécute le pipeline cognitif natif unifié sur une requête utilisateur.
    
    Combine :
      1. Micro-core (14 signaux permanents, stigmergie, détection impasses / signaux faibles)
      2. 11 Balances transversales & coordinateur
      3. Sélecteur 21D (axes dominants, couches actives/interdites, budget)
      4. Shazam Cognitif & 34 Arbres (hachage spectral, motifs de gouvernance)
      5. Cartographie mémoire vs monde
      
    Garantit l'absence d'IO externe, l'absence de décision autonome (KX108_ONLY)
    et une exécution déterministe en quelques millisecondes sur CPU.
    """
    t0 = time.perf_counter()
    be = balance_engine or BrodyBalanceEngine()
    pc = point_cloud_selector or BrodyPointCloud21DSelector()

    # 1. Micro-core cognitif (14 signaux permanents)
    micro_core_output = run_micro_core(query, session_id=session_id, language=language)

    # 2. Transversal Balance Engine (11 tensions)
    balance_output = be.compute_balances(query, micro_core_output)

    # 3. Sélecteur de nuage de points 21D
    point_cloud_output = pc.compute_vector(query, micro_core_output, balance_output)

    # 4. Shazam Cognitif & Arbres 34
    tree_packet = shazam_full_packet(
        query,
        signal_id=f"tree_{session_id}_{int(time.time() * 1000) % 1000000}",
        threshold=theta,
    )

    # 5. Graphe cognitif natif (CO_ACTIVATION entre arbres dominants)
    raw_shazam = shazam(query)
    cognitive_graph: CognitiveGraphSnapshot = build_cognitive_graph(
        raw_shazam.get("tree_activation", {}), theta=theta
    )

    # 6. IST — détection d'intention native (advisory)
    intent_token = classify_intent(query)

    # 7. Φ-graphe de sens (tension structurelle à partir des concepts dominants)
    dominant_tree_names = [
        f"ARBRE_{tid:02d}"
        for tid in cognitive_graph.dominant_tree_ids
    ]

    # Co-activation does not prove semantic support.
    phi_graph = build_phi_graph(dominant_tree_names)

    phi_relation_status = (
        "HOLD_TYPED_SEMANTIC_RELATIONS_REQUIRED"
    )

    cognitive_graph_evidence = cognitive_graph.to_dict()

    # 8. Native method selection
    q_words = [w.lower() for w in query.split() if len(w) > 3]
    try:
        # T03C_NATIVE_COGNITIVE_INPUTS
        _native_inputs = {}

        def _add_input(mid, args, kwargs, provenance):
            _native_inputs[mid] = {
                "args": args,
                "kwargs": kwargs,
                "provenance": provenance,
                "preconditions_satisfied": True,
            }

        if isinstance(query, str) and query.strip():
            _add_input(
                "MATH-IST",
                (query,),
                {},
                "run_cognitive_pipeline.query",
            )

            _add_input(
                "COG-SHAZAM",
                (query,),
                {"threshold": theta},
                "run_cognitive_pipeline.query",
            )

        _tree_map = raw_shazam.get("tree_activation")

        if isinstance(_tree_map, dict) and _tree_map:
            _add_input(
                "GRAPH-COGNITIVE",
                (_tree_map,),
                {"theta": theta},
                "shazam.tree_activation",
            )

        _mc_required = {
            "reversibility_signal": {
                "irreversibility_score",
                "hold_required",
            },
            "bio_animal_signal": {
                "path_coherence_score",
                "energy_cost_estimate",
                "terrain_fit_score",
                "memory_relevance_signal",
                "adaptive_route_suggestion",
                "weak_signal_detection",
            },
            "reflex_signal": {
                "reflex_triggered",
            },
            "os_reverse_signal": {
                "causal_depth_score",
                "os_reverse_recommended",
            },
            "symbolic_signal": {
                "symbolic_density",
                "symbolic_layer_recommended",
            },
            "projection_not_prediction_signal": {
                "projection_allowed",
                "is_prediction_claim",
            },
        }

        _mc_complete = (
            isinstance(micro_core_output, dict)
            and {
                "is_adversarial",
                "survival_risk_flag",
                "memory_relevant",
            }.issubset(micro_core_output)
            and all(
                isinstance(micro_core_output.get(k), dict)
                and fields.issubset(micro_core_output[k])
                for k, fields in _mc_required.items()
            )
        )

        if _mc_complete:
            _add_input(
                "COG-BALANCE",
                (query, micro_core_output),
                {"point_cloud": point_cloud_output},
                "run_micro_core+compute_vector",
            )

        _msel_ctx = MethodSelectionContext(
            query=query,
            intent=intent_token.family.value,
            dominant_tree_ids=cognitive_graph.dominant_tree_ids,
            keywords=q_words,
            method_inputs=_native_inputs,
        )
        native_methods_selected = _select_methods_native(_msel_ctx)
    except Exception as exc:
        native_methods_selected = {
            "execution_status": "HOLD_EXECUTION_ERROR",
            "error": f"{type(exc).__name__}:{exc}",
            "schema": "BRODY_METHOD_SELECTION_V1",
            "selected_count": 0,
            "selected_methods": [],
            "execution_results": [],
            "executed_count": 0,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }

    t_elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    return {
        "pipeline_version": "BRODY_COGNITION_P1_V1",
        "query": query,
        "execution_time_ms": t_elapsed_ms,
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "emits_act": False,
        "can_decide": False,
        # 1. Micro-Core & Stigmergie
        "micro_core": micro_core_output,
        "bio_animal_signal": micro_core_output.get("bio_animal_signal", {}),
        "weak_signals": micro_core_output.get("bio_animal_signal", {}).get("weak_signal_detection", []),
        "dead_paths": micro_core_output.get("bio_animal_signal", {}).get("dead_path_detection", []),
        "survival_risk_flag": micro_core_output.get("survival_risk_flag", False),
        # 2. Balances transversales
        "balance_output": balance_output,
        "balances": balance_output.get("balances", {}),
        "balance_coordinator": balance_output.get("coordinator", {}),
        # 3. 21D Point Cloud
        "point_cloud_21d": point_cloud_output,
        "dominant_axes": point_cloud_output.get("dominant_axes", []),
        "active_layers": point_cloud_output.get("active_layers", []),
        "forbidden_layers": point_cloud_output.get("forbidden_layers", []),
        "budget_estimate": point_cloud_output.get("budget_estimate", 1792),
        # 4. Shazam & 34 Arbres
        "shazam_output": raw_shazam,
        "tree_signal_packet": tree_packet.to_dict(),
        "dominant_trees": tree_packet.dominant_trees,
        "patterns_detected": tree_packet.patterns_detected,
        "memory_relevance": tree_packet.memory_relevance,
        "world_relevance": tree_packet.world_relevance,
        # 5. Graphe cognitif natif (CO_ACTIVATION)
        "cognitive_graph_snapshot": cognitive_graph.to_dict(),
        # 6. IST — intention native
        "intent_token": intent_token.to_dict(),
        # 7. Φ-graphe de sens
        "phi_graph": phi_graph.to_dict(),
        "phi_relation_status": phi_relation_status,
        "phi_relation_metrics_admissible": False,
        "phi_source_graph": cognitive_graph_evidence,
        # 8. Méthodes natives sélectionnées
        "native_methods_selected": native_methods_selected,
    }
