"""P1 fonctionnalité 10 : sélection des capacités et exécuteurs, par mandat, contexte, domaine et restrictions.

Réutilise le registre natif allowlisté du routeur structurel (CAPABILITIES) : aucune capacité n'est inventée.
Ajoute ce que la matrice P1 déclarait manquant : le RÉSOLVEUR (mandat / domaine / restrictions) et l'état de SANTÉ réel
(l'adaptateur est-il réellement installé ?). NON SOUVERAIN : une sélection est un candidat, jamais une autorisation ;
aucun exécuteur n'est invoqué, aucun ticket n'est émis. Sans mandat, aucune sélection.
"""
from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from typing import Any

from obsidia_product_structural_router_v1 import CAPABILITIES

# dépendances Python réelles de chaque adaptateur (sondées à l'appel, jamais supposées)
ADAPTER_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "PANDAS_TABULAR_FAMILY_V1": ("pandas",),
    "PANDAS_OPENPYXL_FAMILY_V1": ("pandas", "openpyxl"),
    "PYTHON_DOCX_FAMILY_V1": ("docx",),
    "PYPDF_TEXT_EXTRACTION_FAMILY_V1": ("pypdf",),
    "PYARROW_IPC_FAMILY_V1": ("pyarrow",),
    "PILLOW_DISCOVERED_IMAGE_FORMAT_FAMILY_V1": ("PIL",),
}
FORMAT_EXTRA_DEPENDENCIES: dict[str, tuple[str, ...]] = {"HTML_TEXT": ("lxml",)}

_AUTH = {"decision_authority": "KX108_ONLY", "execution_authorized": False, "action_ticket_issued": False,
         "executor_invoked": False, "target_mutated": False, "authority": "NON_SOVEREIGN"}


def probe_health(source_format: str) -> dict[str, Any]:
    """Santé réelle de la capacité : dépendances effectivement importables sur cette machine."""
    cap = CAPABILITIES.get(source_format)
    if cap is None and source_format.startswith("IMAGE_BYTES:"):
        cap = {"adapter": "PILLOW_DISCOVERED_IMAGE_FORMAT_FAMILY_V1"}
    if cap is None:
        return {"status": "UNKNOWN_CAPABILITY", "missing": []}
    deps = ADAPTER_DEPENDENCIES.get(cap["adapter"], ()) + FORMAT_EXTRA_DEPENDENCIES.get(source_format, ())
    missing = [d for d in deps if importlib.util.find_spec(d) is None]
    return {"status": "HEALTHY" if not missing else "UNHEALTHY", "checked_dependencies": list(deps), "missing": missing}


def list_capabilities() -> list[dict[str, Any]]:
    rows = []
    for name, cap in sorted(CAPABILITIES.items()):
        rows.append({"format": name, "adapter": cap["adapter"], "read_only": cap["read_only"], "health": probe_health(name)})
    return rows


def _hold(reason: str, **extra: Any) -> dict[str, Any]:
    return {"status": "HOLD", "reason": reason, **_AUTH, **extra}


def resolve_capability(*, source_format: str, mandate: dict[str, Any] | None, domain: str | None = None,
                       restrictions: dict[str, Any] | None = None, target_format: str | None = None,
                       requested_write: bool = False, required_resources: list[str] | None = None,
                       now: datetime | None = None) -> dict[str, Any]:
    """Sélectionne la capacité exacte pour un format, uniquement dans les limites du mandat fourni.

    Une demande d'écriture n'est qu'un CRITÈRE : elle n'accorde rien. Les restrictions ne se desserrent jamais : la lecture seule est
    toujours imposée, et toute tentative de la lever est refusée et signalée.
    """
    restrictions = dict(restrictions or {})
    if restrictions.get("read_only") is False:
        return _hold("RESTRICTION_BYPASS_REFUSED_READ_ONLY_CANNOT_BE_RELAXED")
    if not isinstance(mandate, dict) or not isinstance(mandate.get("allowed_formats"), list) or not mandate["allowed_formats"]:
        return _hold("MANDATE_REQUIRED_NO_SELECTION_WITHOUT_MANDATE")
    expiry = mandate.get("expires_at")
    if expiry is not None:
        try:
            limit = datetime.fromisoformat(str(expiry).replace("Z", "+00:00"))
            if limit.tzinfo is None:
                return _hold("MANDATE_EXPIRY_TIMEZONE_REQUIRED")
        except ValueError:
            return _hold("MANDATE_EXPIRY_INVALID")
        if (now or datetime.now(timezone.utc)) >= limit:
            return _hold("MANDATE_EXPIRED")
    if domain is not None and mandate.get("domains") and domain not in mandate["domains"]:
        return _hold("DOMAIN_OUTSIDE_MANDATE", domain=domain)
    if source_format not in mandate["allowed_formats"]:
        return _hold("FORMAT_OUTSIDE_MANDATE", source_format=source_format)
    rights = mandate.get("rights", ["READ"])
    if "READ" not in rights:
        return _hold("INSUFFICIENT_RIGHTS_READ_REQUIRED", rights=rights)
    cap = CAPABILITIES.get(source_format)
    dynamic_image = source_format.startswith("IMAGE_BYTES:")
    if cap is None and not dynamic_image:
        return _hold("TRANSLATION_CAPABILITY_UNAVAILABLE", source_format=source_format)
    if dynamic_image and not target_format:
        return _hold("DISCOVERED_IMAGE_TARGET_REQUIRED")
    adapter = (cap or {"adapter": "PILLOW_DISCOVERED_IMAGE_FORMAT_FAMILY_V1", "read_only": True})
    if requested_write:
        if "WRITE" not in rights:
            return _hold("INSUFFICIENT_RIGHTS_WRITE_NOT_GRANTED_BY_MANDATE", rights=rights)
        if adapter["read_only"]:
            return _hold("NO_WRITE_CAPABILITY_INSTALLED_FOR_FORMAT", adapter=adapter["adapter"])
    allowed_adapters = restrictions.get("allowed_adapters")
    if allowed_adapters and adapter["adapter"] not in allowed_adapters:
        return _hold("ADAPTER_EXCLUDED_BY_RESTRICTION", adapter=adapter["adapter"])
    if required_resources:
        declared = set(mandate.get("resources", []))
        missing = [r for r in required_resources if r not in declared]
        if missing:
            return _hold("RESOURCE_UNAVAILABLE_OR_NOT_COVERED_BY_MANDATE", missing_resources=missing)
    health = probe_health(source_format)
    if health["status"] != "HEALTHY":
        return _hold("CAPABILITY_NOT_INSTALLED_OR_UNHEALTHY", health=health, adapter=adapter["adapter"])
    return {"status": "CAPABILITY_SELECTION_CANDIDATE", "reason": "EXACT_ALLOWLIST_MATCH_WITHIN_MANDATE",
            "selected": {"format": source_format, "adapter": adapter["adapter"], "read_only": adapter["read_only"]},
            "target_format": target_format, "domain": domain, "mandate_ref": mandate.get("mandate_id"),
            "write_requested": bool(requested_write), "write_granted": False, "health": health,
            "selection_basis": "ALLOWLIST+MANDATE+RIGHTS+RESOURCES+RESTRICTIONS+HEALTH",
            "note": "Sélection = candidat ; jamais une autorisation d'agir.", **_AUTH}
