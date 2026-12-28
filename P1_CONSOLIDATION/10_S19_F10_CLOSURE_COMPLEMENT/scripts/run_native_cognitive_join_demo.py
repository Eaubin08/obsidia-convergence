from __future__ import annotations

import json
from dataclasses import asdict

from brody.cognition.real_cognitive_join import build_pre_turn_cognitive_join
from brody.cognition.trees.tree_signal_packet import build_tree_signal_packet
from brody.memory.memzum import evaluate_memzum_activation
from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory import (
    memory_native_cognitive_join as native_join,
)


def main() -> None:
    baseline = [0.1] * 34
    influenced = list(baseline)
    influenced[12] = 0.9
    off_signal = asdict(build_tree_signal_packet(
        signal_id="S19-SYNTHETIC-MEMORY-OFF",
        activations=baseline,
        theta=0.15,
    ))
    on_signal = asdict(build_tree_signal_packet(
        signal_id="S19-SYNTHETIC-MEMORY-ON",
        activations=influenced,
        theta=0.15,
    ))
    cognitive_packet = {
        "dominant_trees": [],
        "tree_activation_vector": baseline,
        "balance_state": {},
        "point_cloud_21d": {},
    }
    os_trad_ir = {"intent": "synthetic_memory_continuity", "objective": "lab_only"}
    canonical = build_pre_turn_cognitive_join(
        user_message="synthetic memory continuity",
        language="fr",
        os_trad_ir=os_trad_ir,
        cognitive_packet=cognitive_packet,
    )
    activation = evaluate_memzum_activation(
        point_cloud={
            "memory_packet_required": True,
            "axis_13_memory": 0.9,
            "memory_relevance_signal": 0.9,
            "advisory_only": True,
        }
    )
    digest = native_join._digest
    tree_context = {
        "schema": "F10_MEMORY_INFLUENCED_TREE_CONTEXT_V1",
        "status": "MEMORY_INFLUENCED_TREE_SIGNAL_AVAILABLE",
        "baseline_vector": baseline,
        "memory_enriched_vector": influenced,
        "baseline_vector_sha256": digest(baseline),
        "enriched_vector_sha256": digest(influenced),
        "memory_off_signal_packet": off_signal,
        "memory_on_signal_packet": on_signal,
        "tree_associations": [{
            "entity": "synthetic:memory-point",
            "tree_id": 13,
            "evidence_ref": "S19-SYNTHETIC-EVIDENCE-002",
            "proof_authenticity_verified": False,
        }],
        "proof_authenticity_verified": False,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "memory_write": False,
        "automatic_knowledge_admission": False,
    }
    result = native_join.build_memory_influenced_native_join(
        user_message="synthetic memory continuity",
        language="fr",
        os_trad_ir=os_trad_ir,
        cognitive_packet=cognitive_packet,
        canonical_pre_join=canonical,
        memory_context={
            "memzum_activation": activation,
            "memory_influenced_tree_context": tree_context,
        },
    )
    print(json.dumps({
        "memzum_activation": activation.get("status"),
        "memory_required": activation.get("memory_required"),
        "native_tree_signal_off_count": off_signal.get("dominant_count"),
        "native_tree_signal_on_count": on_signal.get("dominant_count"),
        "native_join_status": result.get("status"),
        "native_pre_turn_join_invoked": result.get("native_pre_turn_join_invoked"),
        "native_dominant_trees_consumed": result.get("native_dominant_trees_consumed"),
        "changed_join_fields": result.get("changed_join_fields"),
        "memory_cognitive_delta": result.get("memory_cognitive_delta"),
        "memory_influenced_final_answer_certified": result.get("memory_influenced_final_answer_certified"),
        "proof_authenticity_verified": False,
        "knowledge_admission": False,
        "execution_authorized": False,
        "decision_authority": result.get("decision_authority"),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
