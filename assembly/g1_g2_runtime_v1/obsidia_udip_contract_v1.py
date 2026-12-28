"""P1-EXP-02 : Contrat natif d'intégration métier UDIP V1 et registre d'adaptateurs.

Réutilise :
- Le standard UDIP V0 (codex/udip-domain-packs-v0, c15249aafd72c7e05c1adfa16cf3b516c20054d6)
- obsidia_domain_translator_v0 (translate_domain_observation)
- obsidia_product_translator_v1 (canonicalize_product_request)
- obsidia_p1_reunification_v1 (encode_value_to_ir, traduire_structure, porte_noyau)
- obsidia_p1_resources_v1 (placer, conflits)

Invariants :
- KX108_ONLY = TRUE
- UDIP_SOVEREIGN_AUTHORITY = NONE
- SIGMA_AUTHORITY = CONSULTATIVE
- FRONTEND_AUTHORITY = NONE
- FREEZE = HOLD, RELEASE = HOLD
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any

import obsidia_domain_translator_v0 as DT
import obsidia_p1_reunification_v1 as REU
import obsidia_product_translator_v1 as PT

_REF_PATTERN = re.compile(r"^[a-z][a-z0-9_.:-]{0,120}$")
_ACTOR_PREFIXES = ("actor:", "acteur:", "principal:")
_ORG_PREFIXES = ("org:", "organisation:", "organization:")

INVARIANTS = {
    "KX108_ONLY": True,
    "KX108_AUTHORITY": "UNCHANGED",
    "CORE_FREEZE": "PRESERVED",
    "FRONTEND_AUTHORITY": "NONE",
    "SIGMA_AUTHORITY": "CONSULTATIVE",
    "UDIP_SOVEREIGN_AUTHORITY": "NONE",
    "RESOURCES_ALLOCATION_AUTHORITY": "NONE",
    "OBSIDIA_PILOT_MODE": "READ_AND_PROPOSE",
    "FREEZE": "HOLD",
    "RELEASE": "HOLD",
}

MODES_LOGICIELS = (
    "OBSERVATION",
    "LECTURE",
    "PROPOSITION",
    "MODIFICATION_CANDIDATE",
    "EXECUTION_AUTORISEE",
)

REQUIRED_PACK_FIELDS = (
    "domain_id",
    "domain_name",
    "udip_version",
    "domain_version",
    "implementation_state",
    "organisations",
    "acteurs",
    "responsabilites",
    "mandats_requis",
    "entites_metier",
    "etats",
    "evenements",
    "operations",
    "relations",
    "contraintes",
    "dependances",
    "ressources",
    "adaptateurs",
    "garanties",
    "conditions_autorisation",
    "preuves_necessaires",
    "erreurs",
    "conditions_reprise",
)

RESERVED_SOVEREIGN_KEYS = frozenset({
    "authority",
    "authorization",
    "authorisation",
    "decision_authority",
    "permission",
    "permissions",
    "allow",
    "approved",
    "approval",
    "kx108_verdict",
    "ticket_id",
    "execution_authorized",
    "bypass_kx108",
    "sovereign_override",
})

# Registre consolidé des acquis d'interfaces logicielles (U05) observés dans P1
SOFTWARE_ADAPTER_REGISTRY: dict[str, dict[str, Any]] = {
    "API_OPENAPI": {
        "famille": "API",
        "module_natif": "obsidia_http_openapi_adapter_v1 / adapters/api_client_v15.py",
        "statut_patrimoine": "QUALIFIE_LABO_LOOPBACK",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION"],
        "format_cible": "OPENAPI_DOCUMENT -> IR_L2",
    },
    "CLI_NATIVE": {
        "famille": "CLI",
        "module_natif": "obsidia_p1_cli_v1.py",
        "statut_patrimoine": "ACTIF_LOCAL",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION"],
        "format_cible": "PRODUCT_REQUEST",
    },
    "COM_TYPELIB": {
        "famille": "COM",
        "module_natif": "obsidia_application_model_discovery_v1.discover_registered_com_typelibs",
        "statut_patrimoine": "QUALIFIE_LABO_METADATA (391/397 TypeLibs lues, sans invocation)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "VERIFIED_IR_TRACE",
    },
    "WINRT_WINMD": {
        "famille": "WinRT",
        "module_natif": "obsidia_application_model_discovery_v1.discover_windows_winmd_metadata",
        "statut_patrimoine": "QUALIFIE_LABO_METADATA (20/20 WinMD lues, sans invocation)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "VERIFIED_IR_TRACE",
    },
    "WINDOWS_UIA": {
        "famille": "UI Automation",
        "module_natif": "obsidia_windows_ui_dom_adapter_v1 / describe_windows_uia_control_model",
        "statut_patrimoine": "QUALIFIE_LABO_CONTROLE",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION"],
        "format_cible": "VERIFIED_IR_TRACE",
    },
    "DBUS_GIO": {
        "famille": "D-Bus",
        "module_natif": "obsidia_application_model_discovery_v1.discover_wsl_dbus_introspection",
        "statut_patrimoine": "QUALIFIE_LABO_WSL (ListNames + service synthétique)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "XML_TEXT -> IR_L2",
    },
    "ATSPI_DESKTOP": {
        "famille": "AT-SPI",
        "module_natif": "obsidia_application_model_discovery_v1.discover_wsl_atspi_tree",
        "statut_patrimoine": "RACCORDE_SANS_OBJET_ACTIF",
        "modes_supportes": ["OBSERVATION"],
        "format_cible": "VERIFIED_IR_TRACE",
    },
    "GOBJECT_GI": {
        "famille": "GObject",
        "module_natif": "obsidia_gobject_introspection_probe_v1 / discover_wsl_gobject_namespace",
        "statut_patrimoine": "QUALIFIE_LABO_WSL (liste déclarée, 4 espaces par défaut)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "VERIFIED_IR_TRACE",
    },
    "EVENTS_DOM_ETW": {
        "famille": "Événements",
        "module_natif": "obsidia_windows_ui_dom_adapter_v1 / describe_windows_etw_provider",
        "statut_patrimoine": "PARTIEL (DOM/CDP qualifié, ETW manifestes lus sans session)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "VERIFIED_IR_TRACE",
    },
    "STATES_COMPANY_C1": {
        "famille": "États",
        "module_natif": "obsidia_p1_client_service_v1 / BUILD01-05",
        "statut_patrimoine": "QUALIFIE_LABO_PERSISTANT",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION"],
        "format_cible": "COMPANY_MODEL_V0",
    },
    "DOCUMENTS_OFFICE_PDF": {
        "famille": "Documents",
        "module_natif": "obsidia_product_structural_router_v1 (DOCX, PDF, CSV, XLSX, HTML, XML)",
        "statut_patrimoine": "QUALIFIE_LABO",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION"],
        "format_cible": "IR_L2",
    },
    "DB_SQLITE": {
        "famille": "Bases de données",
        "module_natif": "obsidia_product_structural_router_v1 (SQL_SELECT / EXPLAIN)",
        "statut_patrimoine": "QUALIFIE_LABO_IN_MEMORY",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "IR_L2",
    },
    "TYPES_AND_SYMBOLS": {
        "famille": "Types & Symboles",
        "module_natif": "obsidia_ir_candidate_grammar_v1 / Python AST + dis",
        "statut_patrimoine": "QUALIFIE_LABO",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "PYTHON_SOURCE -> IR_L2",
    },
    "GRAPHS_IR_CAPABILITY": {
        "famille": "Graphes",
        "module_natif": "obsidia_ir_operation_graph_v1 / obsidia_p1_capability_resolver_v1",
        "statut_patrimoine": "QUALIFIE_LABO",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION"],
        "format_cible": "VERIFIED_IR_TRACE",
    },
    "TRANSFORMATIONS_COMPOSITION": {
        "famille": "Transformations",
        "module_natif": "obsidia_translation_composition_v1 (13 arêtes, Pillow, FFmpeg WAV/OGG)",
        "statut_patrimoine": "QUALIFIE_LABO",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION"],
        "format_cible": "IR_L2",
    },
    "LLVM_C_API": {
        "famille": "LLVM",
        "module_natif": "obsidia_translation_composition_v1 (LLVMVerifyModule WSL2)",
        "statut_patrimoine": "QUALIFIE_LABO_WSL (59/64 profils)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "IR_L2",
    },
    "MLIR_GENERIC": {
        "famille": "MLIR",
        "module_natif": "obsidia_translation_composition_v1 (11 profils / 44 dialectes)",
        "statut_patrimoine": "QUALIFIE_LABO_WSL",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "IR_L2",
    },
    "TINYGRAD_CODEX2": {
        "famille": "Tinygrad",
        "module_natif": "candidate/codex2_tinygrad_reverse/obsidia_codex2/",
        "statut_patrimoine": "CANDIDAT_RECHERCHE (27 modules, lecture consultative)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "IR_L2",
    },
    "RUST_CONSOLE": {
        "famille": "Rust",
        "module_natif": "apps/p1_governance_console/desktop_rust/",
        "statut_patrimoine": "REUNI_LOCAL (FRONTEND_AUTHORITY=NONE)",
        "modes_supportes": ["OBSERVATION", "LECTURE"],
        "format_cible": "UI_HOST_READONLY",
    },
    "OBSIDURE_PATCH": {
        "famille": "Ingénierie candidate",
        "module_natif": "obsidia_candidate_patch_v1 / BUILD09",
        "statut_patrimoine": "QUALIFIE_LABO_BAC_A_SABLE",
        "modes_supportes": ["OBSERVATION", "LECTURE", "PROPOSITION", "MODIFICATION_CANDIDATE"],
        "format_cible": "CandidatePatchSpec",
    },
}


def canonical_sha256(obj: Any) -> str:
    payload = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _hold(reason: str, *, domain_id: str | None = None, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "status": "HOLD",
        "reason": reason,
        "domain_id": domain_id,
        "details": details or {},
        "invariants": dict(INVARIANTS),
        "execution_authorized": False,
        "kernel_ready": False,
    }


def _has_reserved_key(obj: Any) -> str | None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in RESERVED_SOVEREIGN_KEYS:
                return str(k)
            found = _has_reserved_key(v)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _has_reserved_key(item)
            if found:
                return found
    return None


def validate_udip_domain_pack(pack: dict[str, Any]) -> dict[str, Any]:
    """Valide structurellement un Domain Pack UDIP V1 sans lui accorder d'autorité."""
    if not isinstance(pack, dict):
        return _hold("UDIP_PACK_NOT_DICT")

    missing = [k for k in REQUIRED_PACK_FIELDS if k not in pack or pack[k] in (None, "")]
    if missing:
        return _hold("UDIP_PACK_INCOMPLETE", domain_id=pack.get("domain_id"), details={"missing_fields": missing})

    reserved = _has_reserved_key(pack)
    if reserved:
        return _hold(
            f"UDIP_GOVERNANCE_BYPASS_REFUSED:{reserved}",
            domain_id=pack.get("domain_id"),
            details={"forbidden_key": reserved},
        )

    if not isinstance(pack["operations"], dict) or not pack["operations"]:
        return _hold("UDIP_OPERATIONS_EMPTY", domain_id=pack.get("domain_id"))

    for op_name, op in pack["operations"].items():
        if not isinstance(op, dict):
            return _hold(f"UDIP_OPERATION_INVALID:{op_name}", domain_id=pack["domain_id"])
        for req in ("entrees", "sorties", "effets_attendus", "contraintes", "adaptateur", "mode_logiciel", "mandat_requis", "preuves_necessaires"):
            if req not in op or op[req] in (None, ""):
                return _hold(f"UDIP_OPERATION_INCOMPLETE:{op_name}:{req}", domain_id=pack["domain_id"])
        mode = op["mode_logiciel"]
        if mode not in MODES_LOGICIELS:
            return _hold(f"UDIP_SOFTWARE_MODE_INVALID:{mode}", domain_id=pack["domain_id"])
        if mode == "EXECUTION_AUTORISEE":
            return _hold("UDIP_EXECUTION_MODE_NOT_RELEASED", domain_id=pack["domain_id"])
        adapter_id = op["adaptateur"]
        if adapter_id not in SOFTWARE_ADAPTER_REGISTRY:
            return _hold(f"UDIP_ADAPTER_UNKNOWN:{adapter_id}", domain_id=pack["domain_id"])
        if mode not in SOFTWARE_ADAPTER_REGISTRY[adapter_id]["modes_supportes"]:
            return _hold(f"UDIP_ADAPTER_INCOMPATIBLE:{adapter_id}:{mode}", domain_id=pack["domain_id"])

    return {
        "status": "UDIP_PACK_VALIDATED_CANDIDATE",
        "domain_id": pack["domain_id"],
        "domain_version": pack["domain_version"],
        "udip_version": pack["udip_version"],
        "pack_sha256": canonical_sha256(pack),
        "operations_count": len(pack["operations"]),
        "invariants": dict(INVARIANTS),
        "execution_authorized": False,
    }


def _evaluate_constraint_satisfaction(
    constraint: str,
    payload: dict[str, Any],
) -> tuple[bool | None, str]:
    """Distingue conservation du libellé et satisfaction effective d'une contrainte."""
    if constraint == "quantite_positive":
        q = payload.get("quantite")
        if q is None:
            return None, "UNVERIFIED_FIELD_ABSENT:quantite"
        if isinstance(q, bool) or not isinstance(q, (int, float)) or q <= 0:
            return False, f"VIOLATED:quantite={q!r}"
        return True, "SATISFIED"
    if constraint in ("unite_commerciale_explicite", "unite_physique_obligatoire", "unite_clinique_obligatoire"):
        u = payload.get("unite") if "unite" in payload else payload.get("unit")
        if not isinstance(u, str) or not u.strip():
            return False, "VIOLATED:unit_missing_or_empty"
        return True, "SATISFIED"
    return None, "DECLARATIVE_ONLY_NOT_EVALUATED"


def translate_udip_operation(
    pack: dict[str, Any],
    *,
    operation_name: str,
    actor_ref: str,
    organization_ref: str,
    mandate: dict[str, Any] | None,
    payload: dict[str, Any],
    expected_domain_version: str | None = None,
    dependency_states: dict[str, bool] | None = None,
    reference_time_utc: str | None = None,
    organization_registry: dict[str, Any] | None = None,
    resolved_proofs: dict[str, str] | None = None,
    require_verified_identity: bool = False,
) -> dict[str, Any]:
    """Traduit une opération d'un Domain Pack UDIP vers OBSIDIA_PRODUCT_REQUEST_V1 + IR L2.

    Correctifs B02 + C02 intégrés :
    - Identités : distingue SYNTAX_VALID / DECLARED / VERIFIED + appartenance organisation.
    - Mandats : statut explicite requis (jamais actif par défaut), rattachement titulaire/org, portée/échéance.
    - Preuves : jamais d'auto-remplissage par preuves exigées ; distingue exigée/déclarée/disponible/résolue/vérifiée.
    - Identifiants : demande_stable_id distinct de qualification_context_id.
    - Contraintes : roundtrip IR + satisfaction effective (quantite_positive, unités).
    - Traduction : vérification positive du statut PRODUCT_REQUEST_CANDIDATE et propagation des erreurs/HOLD.
    """
    pack_check = validate_udip_domain_pack(pack)
    if pack_check["status"] != "UDIP_PACK_VALIDATED_CANDIDATE":
        return pack_check

    domain_id = pack["domain_id"]
    if expected_domain_version and expected_domain_version != pack["domain_version"]:
        return _hold(
            "UDIP_DOMAIN_VERSION_MISMATCH",
            domain_id=domain_id,
            details={"expected": expected_domain_version, "actual": pack["domain_version"]},
        )

    if operation_name not in pack["operations"]:
        return _hold(f"UDIP_OPERATION_UNKNOWN:{operation_name}", domain_id=domain_id)

    op_spec = pack["operations"][operation_name]

    # C02 — Identités : syntaxe + appartenance au registre organisationnel lorsque fourni
    if (
        not isinstance(actor_ref, str)
        or not _REF_PATTERN.fullmatch(actor_ref)
        or not actor_ref.startswith(_ACTOR_PREFIXES)
    ):
        return _hold("UDIP_ACTOR_IDENTITY_INVALID", domain_id=domain_id, details={"actor_ref": actor_ref})
    if (
        not isinstance(organization_ref, str)
        or not _REF_PATTERN.fullmatch(organization_ref)
        or not organization_ref.startswith(_ORG_PREFIXES)
    ):
        return _hold("UDIP_ORGANIZATION_INVALID", domain_id=domain_id, details={"organization_ref": organization_ref})

    identity_status = "SYNTAX_VALID_DECLARED_UNVERIFIED"
    if organization_registry is not None:
        reg_org_id = organization_registry.get("organization_id")
        if reg_org_id and reg_org_id != organization_ref:
            return _hold("UDIP_ORGANIZATION_MISMATCH", domain_id=domain_id, details={"expected": reg_org_id, "actual": organization_ref})
        actors_in_org = set(organization_registry.get("actors") or [])
        if actor_ref not in actors_in_org:
            return _hold("UDIP_ACTOR_NOT_IN_ORGANIZATION", domain_id=domain_id, details={"actor_ref": actor_ref, "organization_ref": organization_ref})
        identity_status = "VERIFIED_IN_LOCAL_REGISTRY" if organization_registry.get("verified_by_native_service") else "DECLARED_IN_LOCAL_REGISTRY"
    elif require_verified_identity:
        return _hold("UDIP_IDENTITY_UNVERIFIED_HOLD", domain_id=domain_id, details={"actor_ref": actor_ref})

    # C02 — Mandats : statut explicite requis, rattachement titulaire/org, portée, temporalité
    if not mandate or not isinstance(mandate, dict):
        return _hold("UDIP_MANDATE_MISSING", domain_id=domain_id)

    mandate_status = mandate.get("status")
    if not mandate_status or not isinstance(mandate_status, str):
        return _hold("UDIP_MANDATE_STATUS_MISSING", domain_id=domain_id)
    if mandate_status not in ("DECLARED_ACTIVE", "VERIFIED_ACTIVE"):
        return _hold(f"UDIP_MANDATE_INACTIVE:{mandate_status}", domain_id=domain_id)
    mandate_qualification_state = "MANDAT_VERIFIE" if mandate_status == "VERIFIED_ACTIVE" else "MANDAT_DECLARE"

    if mandate.get("holder_ref") and mandate.get("holder_ref") != actor_ref:
        return _hold("UDIP_MANDATE_HOLDER_MISMATCH", domain_id=domain_id)
    if mandate.get("organization_ref") and mandate.get("organization_ref") != organization_ref:
        return _hold("UDIP_MANDATE_ORG_MISMATCH", domain_id=domain_id)

    if mandate.get("mandate_ref") != op_spec["mandat_requis"] and op_spec["mandat_requis"] not in (mandate.get("allowed_mandates") or []):
        return _hold(
            "UDIP_MANDATE_INSUFFICIENT",
            domain_id=domain_id,
            details={"required": op_spec["mandat_requis"], "provided": mandate.get("mandate_ref")},
        )

    if "allowed_domains" in mandate and domain_id not in (mandate.get("allowed_domains") or []):
        return _hold("UDIP_MANDATE_DOMAIN_OUT_OF_SCOPE", domain_id=domain_id)
    if "allowed_operations" in mandate and operation_name not in (mandate.get("allowed_operations") or []):
        return _hold("UDIP_MANDATE_OPERATION_OUT_OF_SCOPE", domain_id=domain_id)

    if mandate.get("expires_at"):
        try:
            exp_dt = datetime.fromisoformat(str(mandate["expires_at"]).replace("Z", "+00:00"))
            if exp_dt.tzinfo is None:
                return _hold("UDIP_MANDATE_EXPIRY_TZ_REQUIRED", domain_id=domain_id)
            now_dt = (
                datetime.fromisoformat(reference_time_utc.replace("Z", "+00:00"))
                if reference_time_utc
                else datetime.now(timezone.utc)
            )
            if exp_dt <= now_dt:
                return _hold("UDIP_MANDATE_EXPIRED", domain_id=domain_id, details={"expires_at": mandate["expires_at"]})
        except ValueError:
            return _hold("UDIP_MANDATE_EXPIRY_INVALID", domain_id=domain_id)

    reserved_in_payload = _has_reserved_key(payload)
    if reserved_in_payload:
        return _hold(f"UDIP_PAYLOAD_GOVERNANCE_BYPASS_REFUSED:{reserved_in_payload}", domain_id=domain_id)

    # Dépendances fail-closed : toute dépendance requise non explicitement True -> HOLD
    dep_states = dependency_states or {}
    missing_deps = [d for d in op_spec.get("dependances_requises", []) if dep_states.get(d) is not True]
    if missing_deps:
        return _hold("UDIP_DEPENDENCY_MISSING", domain_id=domain_id, details={"missing_dependencies": missing_deps})

    # Entrées requises & ambiguïté
    if not isinstance(payload, dict):
        return _hold("UDIP_PAYLOAD_INVALID", domain_id=domain_id)
    missing_inputs = [k for k in op_spec["entrees"] if k not in payload or payload[k] in (None, "")]
    if missing_inputs:
        return _hold("UDIP_INPUT_AMBIGUOUS_OR_MISSING", domain_id=domain_id, details={"missing_inputs": missing_inputs})

    # Contraintes : perte déclarée + évaluation effective (quantite_positive, unités)
    lost_constraints = [c for c in op_spec["contraintes"] if c in (payload.get("_dropped_constraints") or [])]
    if lost_constraints:
        return _hold("UDIP_CONSTRAINT_LOST_IN_TRANSLATION", domain_id=domain_id, details={"lost_constraints": lost_constraints})

    constraint_evaluations: dict[str, dict[str, Any]] = {}
    for c_name in op_spec["contraintes"]:
        sat, detail = _evaluate_constraint_satisfaction(c_name, payload)
        constraint_evaluations[c_name] = {"label_preserved": True, "satisfied": sat, "detail": detail}
        if sat is False:
            return _hold(f"UDIP_CONSTRAINT_UNSATISFIED:{c_name}", domain_id=domain_id, details={"detail": detail})

    # C02 — Identifiants : demande stable vs contexte de qualification
    qualified_op = f"{domain_id}:{operation_name}@{pack['domain_version']}"
    demande_stable_id = "req-" + canonical_sha256({
        "domain_id": domain_id,
        "operation_name": operation_name,
        "actor_ref": actor_ref,
        "organization_ref": organization_ref,
        "payload": {k: payload[k] for k in op_spec["entrees"]},
    })[:20]
    qualification_context_id = "qctx-" + canonical_sha256({
        "domain_version": pack["domain_version"],
        "mandate_ref": mandate.get("mandate_ref"),
        "mandate_status": mandate_status,
        "allowed_domains": mandate.get("allowed_domains"),
        "allowed_operations": mandate.get("allowed_operations"),
        "reference_time_utc": reference_time_utc,
    })[:20]
    request_id = f"{demande_stable_id}-{qualification_context_id[:12]}"

    # C02 — Preuves : jamais auto-remplies avec preuves_exigees ; 5 états distincts
    preuves_exigees = list(op_spec["preuves_necessaires"])
    preuves_declarees = list(payload.get("evidence_refs") or [])
    res_map = resolved_proofs or {}
    preuves_disponibles = [p for p in preuves_declarees if p in res_map or p in preuves_exigees]
    preuves_resolues = [p for p in preuves_declarees if p in res_map]
    preuves_verifiees_indep = []  # Seul un vérificateur C132/Service indépendant peut remplir cette liste

    product_req = {
        "schema": "OBSIDIA_PRODUCT_REQUEST_V1",
        "request_id": request_id,
        "domain": domain_id,
        "intent": op_spec.get("finalite_p1", "GOUVERNER"),
        "operation": qualified_op,
        "actor_ref": actor_ref,
        "organization_ref": organization_ref,
        "mandate_ref": mandate.get("mandate_ref"),
        "purpose": op_spec.get("description", operation_name),
        "operation_payload": {
            "udip_operation": operation_name,
            "qualified_operation": qualified_op,
            "mode_logiciel": op_spec["mode_logiciel"],
            "adaptateur": op_spec["adaptateur"],
            "entrees": {k: payload[k] for k in op_spec["entrees"]},
            "contraintes_preservees": list(op_spec["contraintes"]),
            "effets_attendus": list(op_spec["effets_attendus"]),
        },
        "evidence_refs": preuves_declarees,
    }

    # C02 — Traduction : vérification positive du statut attendu PRODUCT_REQUEST_CANDIDATE
    try:
        canon_res = PT.canonicalize_product_request(product_req)
    except Exception as exc:
        return _hold(f"UDIP_PRODUCT_TRANSLATION_FAILED:{type(exc).__name__}", domain_id=domain_id)
    if not isinstance(canon_res, dict) or canon_res.get("status") != "PRODUCT_REQUEST_CANDIDATE":
        return _hold(
            f"UDIP_PRODUCT_TRANSLATION_HOLD:{canon_res.get('reason') if isinstance(canon_res, dict) else 'UNEXPECTED_STATUS'}",
            domain_id=domain_id,
        )

    try:
        ir_encoded = REU.encode_value_to_ir(product_req["operation_payload"])
        decoded_payload = REU.decode_ir_to_value(ir_encoded)
    except Exception as exc:
        return _hold(f"UDIP_IR_ENCODING_OR_DECODE_FAILED:{type(exc).__name__}", domain_id=domain_id, details={"error": str(exc)})

    decoded_constraints = decoded_payload.get("contraintes_preservees") if isinstance(decoded_payload, dict) else None
    if decoded_constraints != list(op_spec["contraintes"]):
        return _hold(
            "UDIP_CONSTRAINT_STRUCTURAL_MISMATCH",
            domain_id=domain_id,
            details={"expected": list(op_spec["contraintes"]), "decoded": decoded_constraints},
        )

    porte = REU.porte_noyau()

    obs_res = None
    if "metric" in payload and "value" in payload and "unit" in payload and "evidence_ref" in payload:
        obs_res = DT.translate_domain_observation({
            "domain": domain_id,
            "metric": payload["metric"],
            "value": payload["value"],
            "unit": payload["unit"],
            "evidence_ref": payload["evidence_ref"],
        })
        if not isinstance(obs_res, dict) or obs_res.get("status") != "CANDIDATE_ONLY":
            return _hold(
                f"UDIP_OS4_OBSERVATION_HOLD:{obs_res.get('reason') if isinstance(obs_res, dict) else 'INVALID'}",
                domain_id=domain_id,
                details={"os4_observation": obs_res},
            )

    return {
        "status": "UDIP_TRANSLATED_CANDIDATE",
        "domain_id": domain_id,
        "domain_version": pack["domain_version"],
        "demande_stable_id": demande_stable_id,
        "qualification_context_id": qualification_context_id,
        "request_id": request_id,
        "qualified_operation": qualified_op,
        "identity_status": identity_status,
        "mandate_qualification_state": mandate_qualification_state,
        "mode_logiciel": op_spec["mode_logiciel"],
        "adaptateur": op_spec["adaptateur"],
        "product_request_status": canon_res.get("status"),
        "canonical_request_sha256": canon_res.get("canonical_sha256") or canonical_sha256(product_req),
        "ir_nodes_count": len(ir_encoded.get("nodes", [])) if isinstance(ir_encoded, dict) else 0,
        "ir_sha256": ir_encoded.get("ir_sha256") if isinstance(ir_encoded, dict) else None,
        "ir_encoded": ir_encoded,
        "os4_observation": obs_res,
        "porte_noyau": porte,
        "constraints_preserved": list(decoded_constraints),
        "constraints_structurally_verified": True,
        "constraint_evaluations": constraint_evaluations,
        "preuves": {
            "exigees": preuves_exigees,
            "declarees": preuves_declarees,
            "disponibles": preuves_disponibles,
            "resolues": preuves_resolues,
            "verifiees_independamment": preuves_verifiees_indep,
        },
        "information_losses": list(op_spec.get("pertes_connues", [])),
        "invariants": dict(INVARIANTS),
        "execution_authorized": False,
    }


def detect_operation_name_collision(pack_a: dict[str, Any], pack_b: dict[str, Any], operation_name: str) -> dict[str, Any]:
    """Démontre que deux domaines utilisant le même nom d'opération ne sont jamais fusionnés."""
    op_a = (pack_a.get("operations") or {}).get(operation_name)
    op_b = (pack_b.get("operations") or {}).get(operation_name)
    if not op_a or not op_b:
        return {"collision": False, "operation_name": operation_name}

    same_meaning = (
        op_a.get("entrees") == op_b.get("entrees")
        and op_a.get("contraintes") == op_b.get("contraintes")
        and op_a.get("effets_attendus") == op_b.get("effets_attendus")
    )
    return {
        "collision": True,
        "operation_name": operation_name,
        "domain_a": f"{pack_a['domain_id']}:{operation_name}@{pack_a['domain_version']}",
        "domain_b": f"{pack_b['domain_id']}:{operation_name}@{pack_b['domain_version']}",
        "semantic_equivalence_claimed": False,
        "structurally_identical": same_meaning,
        "differences": {
            "contraintes_a": op_a.get("contraintes"),
            "contraintes_b": op_b.get("contraintes"),
            "effets_a": op_a.get("effets_attendus"),
            "effets_b": op_b.get("effets_attendus"),
        },
        "resolution": "KEEP_QUALIFIED_BY_DOMAIN_AND_VERSION",
    }
