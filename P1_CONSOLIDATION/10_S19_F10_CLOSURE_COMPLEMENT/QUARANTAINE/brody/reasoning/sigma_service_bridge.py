"""Sigma Service Discovery & Consultative Bridge (V6, KX108_ONLY).

Historical contract: obsidia-brody/apps/obsidia_api/bus/sigma_bridge.py (F65)
and obsidia-brody/sigma/registry.py (F60).

Strict organ separation:
- Sectorial Sigma engines (bank, trading, ecom, gps_defense_aviation) are NOT moved into Brody.
- Discovers canonical domain descriptors and probes the external Sigma service when configured.
- If the external Sigma service is unreachable, reports SERVICE_UNAVAILABLE / AVAILABLE_NOT_CONNECTED
  and NEVER simulates an evaluation or executes a business action.
"""
from __future__ import annotations

import json
import os
from typing import Any
from urllib import error, request

SIGMA_DOMAIN_CATALOG: tuple[dict[str, str], ...] = (
    {
        "domain": "bank",
        "display_name": "Bank / Risk / Transaction Safety",
        "historical_source": "obsidia-brody/sigma/domains/bank_agents.py",
    },
    {
        "domain": "trading",
        "display_name": "Trading / Market / Execution Safety",
        "historical_source": "obsidia-brody/sigma/domains/trading_agents.py",
    },
    {
        "domain": "ecom",
        "display_name": "E-Commerce / Basket / Offer Safety",
        "historical_source": "obsidia-brody/sigma/domains/ecom_agents.py",
    },
    {
        "domain": "gps_defense_aviation",
        "display_name": "GPS / Defense / Aviation Safety",
        "historical_source": "obsidia-brody/sigma/domains/gps_defense_aviation_agents.py",
    },
)

SIGMA_BRIDGE_BOUNDARY: dict[str, Any] = {
    "decision_authority": "KX108_ONLY",
    "readonly": True,
    "advisory_only": True,
    "allowed_to_decide": False,
    "emits_act": False,
    "emits_verdict": False,
    "kernel_mutation": False,
    "x108_mutation": False,
    "memory_write": False,
    "business_action_executed": False,
}


_DOMAIN_SLUGS: dict[str, str] = {
    "bank": "bank",
    "trading": "trading",
    "ecom": "ecom",
    "gps_defense_aviation": "gps-defense-aviation",
}


def discover_sigma_capabilities(
    *,
    service_url: str | None = None,
    timeout_seconds: float = 0.45,
) -> dict[str, Any]:
    """Discover Sigma sectorial domains and probe the real external Sigma F63 service."""
    base_url = (service_url or os.getenv("OBSIDIA_SIGMA_URL", "http://127.0.0.1:8090")).rstrip("/")
    domains_url = f"{base_url}/api/periphery/monitoring/sigma/domains"
    service_reachable = False
    live_domains: list[str] = []
    probe_error = ""

    try:
        req = request.Request(domains_url, method="GET")
        with request.urlopen(req, timeout=timeout_seconds) as resp:
            if int(getattr(resp, "status", 0) or 0) == 200:
                payload = json.loads(resp.read().decode("utf-8"))
                if payload.get("decision_authority") == "KX108_ONLY":
                    service_reachable = True
                    live_domains = [str(d) for d in (payload.get("domains") or [])]
    except (error.URLError, error.HTTPError, TimeoutError, OSError, ValueError) as exc:
        probe_error = f"{type(exc).__name__}: {exc}"
        service_reachable = False

    return {
        "bridge_version": "F65_V7_F63_MONITORING",
        "service_url": base_url,
        "domains_endpoint": domains_url,
        "sigma_available": service_reachable,
        "status": "SERVICE_AVAILABLE" if service_reachable else "SERVICE_UNAVAILABLE",
        "capability_state": "OBSERVED_SOURCE" if service_reachable else "AVAILABLE_NOT_CONNECTED",
        "probe_error": probe_error if not service_reachable else None,
        "live_domains": live_domains,
        "canonical_domains": [dict(d) for d in SIGMA_DOMAIN_CATALOG],
        "domain_count": len(live_domains) if live_domains else len(SIGMA_DOMAIN_CATALOG),
        "simulated_evaluation": False,
        **SIGMA_BRIDGE_BOUNDARY,
    }


def request_sigma_consultative_evaluation(
    domain: str,
    payload: dict[str, Any] | None = None,
    *,
    service_url: str | None = None,
    timeout_seconds: float = 0.6,
) -> dict[str, Any]:
    """Request a readonly consultative evaluation from Sigma F63 if its service is available.

    Never simulates a domain evaluation when Sigma is unavailable.
    """
    valid_domains = set(_DOMAIN_SLUGS.keys()) | {"all"}
    if domain not in valid_domains:
        return {
            "status": "INVALID_SIGMA_DOMAIN",
            "capability_state": "CONTRACT_INCOMPATIBLE",
            "domain": domain,
            "simulated_evaluation": False,
            **SIGMA_BRIDGE_BOUNDARY,
        }

    discovery = discover_sigma_capabilities(service_url=service_url, timeout_seconds=timeout_seconds)
    if not discovery["sigma_available"]:
        return {
            "status": "SERVICE_UNAVAILABLE",
            "capability_state": "AVAILABLE_NOT_CONNECTED",
            "domain": domain,
            "service_url": discovery["service_url"],
            "reason": "External Sigma F63 service unreachable; no simulated evaluation performed.",
            "simulated_evaluation": False,
            **SIGMA_BRIDGE_BOUNDARY,
        }

    if payload is not None:
        eval_url = f"{discovery['service_url']}/api/periphery/monitoring/sigma/evaluate-fixture"
        body = json.dumps({"domain": domain, "payload": dict(payload), "readonly": True}).encode("utf-8")
        req = request.Request(eval_url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        eval_mode = "SECTORIAL_FIXTURE_EVALUATION"
    else:
        route_suffix = "evaluate" if domain == "all" else _DOMAIN_SLUGS[domain]
        eval_url = f"{discovery['service_url']}/api/periphery/monitoring/sigma/{route_suffix}"
        req = request.Request(eval_url, method="GET")
        eval_mode = "SUPERVISION_EMPTY_STATE"
    try:
        with request.urlopen(req, timeout=timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {
            "status": "CONSULTATIVE_EVALUATION_RECEIVED",
            "capability_state": "OBSERVED_SOURCE",
            "evaluation_mode": eval_mode,
            "domain": domain,
            "endpoint": eval_url,
            "evaluation": {
                "mode": data.get("mode"),
                "source": data.get("source"),
                "domain": data.get("domain", domain),
                "severity": data.get("severity"),
                "reason_code": data.get("reason_code"),
                "confidence": data.get("confidence"),
                "market_verdict": data.get("market_verdict"),
                "metrics": data.get("metrics"),
                "contradictions": data.get("contradictions", []),
                "unknowns": data.get("unknowns", []),
                "risk_flags": data.get("risk_flags", []),
                "domains_evaluated": data.get("domains_evaluated"),
                "decision_authority": data.get("decision_authority"),
            },
            "simulated_evaluation": False,
            **SIGMA_BRIDGE_BOUNDARY,
        }
    except (error.URLError, error.HTTPError, TimeoutError, OSError, ValueError) as exc:
        return {
            "status": "SERVICE_UNAVAILABLE",
            "capability_state": "AVAILABLE_NOT_CONNECTED",
            "domain": domain,
            "service_url": discovery["service_url"],
            "reason": f"Sigma F63 request failed ({type(exc).__name__}); no simulation.",
            "simulated_evaluation": False,
            **SIGMA_BRIDGE_BOUNDARY,
        }


__all__ = [
    "SIGMA_DOMAIN_CATALOG",
    "SIGMA_BRIDGE_BOUNDARY",
    "discover_sigma_capabilities",
    "request_sigma_consultative_evaluation",
]
