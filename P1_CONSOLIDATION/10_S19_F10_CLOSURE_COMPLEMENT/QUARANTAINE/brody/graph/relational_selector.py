"""P2-L: explicit, non-sovereign routing of P2-K memory hint to C1 signals."""
from __future__ import annotations

from copy import deepcopy
from typing import Any


def route_relational_hint_to_cognitive_signals(
    activation: dict[str, Any],
    *, balance: dict[str, Any], point_cloud: dict[str, Any], memzum: dict[str, Any],
) -> dict[str, Any]:
    if (not isinstance(activation, dict)
            or activation.get("schema_version") != "OBSIDIA_RELATIONAL_MEMORY_ACTIVATION_P2K_V1"
            or activation.get("decision_authority") != "KX108_ONLY"
            or activation.get("advisory_only") is not True
            or activation.get("numeric_21d_reweighting") is not False
            or activation.get("memory_write") is not False
            or activation.get("emits_act") is not False):
        raise ValueError("P2L_ACTIVATION_CONTRACT_INVALID")
    if not all(isinstance(x, dict) for x in (balance, point_cloud, memzum)):
        raise ValueError("P2L_COGNITIVE_INPUT_REQUIRED")
    for name, item in (("BALANCE", balance), ("21D", point_cloud), ("MEMZUM", memzum)):
        if item.get("decision_authority") != "KX108_ONLY" or item.get("advisory_only") is not True:
            raise ValueError("P2L_" + name + "_AUTHORITY_INVALID")
    enabled = activation.get("memory_packet_required_hint")
    if not isinstance(enabled, bool):
        raise ValueError("P2L_ACTIVATION_HINT_INVALID")
    if activation.get("activation_status") != (
        "PROPOSE_MEMORY_RELATIONAL_LAYER" if enabled else "NO_RELATIONAL_ACTIVATION"
    ):
        raise ValueError("P2L_ACTIVATION_STATUS_INCONSISTENT")
    output = {"balance": deepcopy(balance), "point_cloud": deepcopy(point_cloud),
              "memzum": deepcopy(memzum)}
    if enabled:
        coord = output["balance"].get("coordinator")
        if not isinstance(coord, dict):
            raise ValueError("P2L_COORDINATOR_REQUIRED")
        if (coord.get("hold_required") is True
                or "memory_selector_layer" in coord.get("layers_to_avoid", ())
                or "memory_selector_layer" in output["point_cloud"].get("forbidden_layers", ())):
            raise ValueError("P2L_MEMORY_LAYER_HOLD_OR_FORBIDDEN")
        for obj, key in ((coord, "layers_to_activate"),
                         (output["point_cloud"], "active_layers")):
            layers = obj.get(key)
            if not isinstance(layers, list):
                raise ValueError("P2L_LAYERS_REQUIRED")
            if "memory_selector_layer" not in layers:
                layers.append("memory_selector_layer")
        output["point_cloud"]["memory_packet_required"] = True
        output["memzum"]["memory_required"] = True
        basis = output["memzum"].get("activation_basis")
        if not isinstance(basis, dict):
            raise ValueError("P2L_MEMZUM_BASIS_REQUIRED")
        basis["memory_packet_required"] = True
        if memzum.get("memory_required") is not True:
            output["memzum"]["reason"] = "MEMORY_REQUIRED_RELATIONAL_EVIDENCE_HINT"
    return {
        "schema_version": "OBSIDIA_RELATIONAL_SELECTOR_BRIDGE_P2L_V1",
        "routed": enabled,
        "evidence_relation_ids": list(activation.get("evidence_relation_ids", [])),
        "signals": output,
        "numeric_21d_reweighting": False,
        "automatic_memory_retrieval": False,
        "memory_write": False,
        "emits_act": False,
        "advisory_only": True,
        "decision_authority": "KX108_ONLY",
    }
