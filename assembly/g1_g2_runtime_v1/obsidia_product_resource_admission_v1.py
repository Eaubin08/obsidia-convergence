"""BUILD11 check-only resource preflight for governed mission candidates.

This module denies undeclared/restricted resources and holds when native
mandate evidence is missing. It is an application seam, not OS isolation,
jurisdiction resolution, or an authorization oracle.
"""
from __future__ import annotations

from typing import Any

from obsidia_product_governed_execution_v1 import validate_mission_contract


def evaluate_resource_request(
    contract: Any,
    resource_id: Any,
    *,
    restricted_resources: list[str] | tuple[str, ...] = (),
    mandate_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a non-authorizing preflight result; never dispatch or touch a resource."""
    checked = validate_mission_contract(contract)
    if not checked["valid"]:
        return {"status": "REJECTED", "reason": checked["reason"], "effect": False,
                "authorizing": False, "control_layer": "APPLICATION_PREFLIGHT"}
    if not isinstance(resource_id, str) or not resource_id:
        return {"status": "REJECTED", "reason": "RESOURCE_REFERENCE_INVALID", "effect": False,
                "authorizing": False, "control_layer": "APPLICATION_PREFLIGHT"}
    declared = contract.get("resources")
    if not isinstance(declared, list) or not all(isinstance(x, str) for x in declared):
        return {"status": "HOLD", "reason": "RESOURCE_SET_MALFORMED_OR_UNKNOWN", "effect": False,
                "authorizing": False, "control_layer": "APPLICATION_PREFLIGHT"}
    if resource_id not in declared:
        return {"status": "REJECTED", "reason": "RESOURCE_OUTSIDE_MISSION_RESOURCE_SET", "effect": False,
                "authorizing": False, "resource_id": resource_id, "contract_sha256": checked["contract_sha256"],
                "control_layer": "APPLICATION_PREFLIGHT", "os_isolation_demonstrated": False}
    if resource_id in restricted_resources:
        return {"status": "REJECTED", "reason": "RESOURCE_EXPLICITLY_RESTRICTED", "effect": False,
                "authorizing": False, "resource_id": resource_id, "contract_sha256": checked["contract_sha256"],
                "control_layer": "APPLICATION_PREFLIGHT", "os_isolation_demonstrated": False}
    if not isinstance(mandate_evidence, dict) or mandate_evidence.get("native_resolution") != "VERIFIED":
        return {"status": "HOLD", "reason": "NATIVE_RESOURCE_MANDATE_NOT_VERIFIED", "effect": False,
                "authorizing": False, "resource_id": resource_id, "contract_sha256": checked["contract_sha256"],
                "control_layer": "APPLICATION_PREFLIGHT", "os_isolation_demonstrated": False}
    # Even a caller-supplied label cannot promote a candidate to an authorized action.
    return {"status": "HOLD", "reason": "NATIVE_KX108_DECISION_REQUIRED", "effect": False,
            "authorizing": False, "resource_id": resource_id, "contract_sha256": checked["contract_sha256"],
            "control_layer": "APPLICATION_PREFLIGHT", "os_isolation_demonstrated": False}
