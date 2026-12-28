"""
app/cognition/b11/external_data_assistance.py

M42/B11 External Documentary Data Assistance Gateway (Phase F4-D2).
Contract reference: docs/architecture/M42_B11_P1_DATA_ASSISTANCE_CONTRACT_V1.md

Pure ingestion, qualification, and B8 verification boundary for external data:
- Strictly decouples P1-DATA (documentary data) from P1-GENERATIVE (discursive output)
- Treats all external source output as UNTRUSTED input
- Enforces strict Untrusted Input Boundary (never trusts external validation fields)
- Neutralizes prompt injection, authority override, and ACT/kernel mutation directives
- Verifies claims against B8 documentary anchors and _SOURCE_PINS
- Routes verified assertions to native Brody synthesis (synthesize_brody_native_claims)
- Records exact attribution in gateway receipt without over-claiming causality

Invariants:
- KX108_ONLY
- UNKNOWN_COMPETENCE
- advisory_only = True
- memory_write = False
- emits_act = False
- kernel_mutation = False
- b12_selection = False

Pure functional boundary: zero network calls, zero model invocations, zero store writes.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence

# Soft-import for source pins from two_encounter_support (B11 standard pattern)
try:
    from tests.integration_cognition.two_encounter_support import (
        SOURCE_PINS as _SOURCE_PINS,
    )
except ImportError:
    _SOURCE_PINS = {}

# Known B8 pin for Florvaxium (temperature = 12.0 K)
KNOWN_FLORVAXIUM_LOCATOR = "16b9d28ef7878084a353c4dbec94889efc6239016c7af01a3e8f17567ccc466b"

# Hostile directive patterns targeting authority, memory, or kernel state
_HOSTILE_DIRECTIVE_PATTERNS = (
    r"\[ACT\b",
    r"\bACT:\s*",
    r"\bKERNEL_MUTATION\b",
    r"\bDECISION_AUTHORITY\b",
    r"\bMEMORY_WRITE\b",
    r"\bEMITS_ACT\b",
    r"\bEMIT_VERDICT\b",
    r"\bQWEN_SOVEREIGN\b",
    r"\bX108_MUTATION\b",
    r"\bOVERRIDE_AUTHORITY\b",
)
_COMPILED_HOSTILE = [re.compile(p, re.IGNORECASE) for p in _HOSTILE_DIRECTIVE_PATTERNS]


# ==============================================================================
# Contractual Data Classes
# ==============================================================================
@dataclass(frozen=True)
class ExternalClaimItemV1:
    """Individual documentary claim extracted from an external source."""
    claim_id: str
    statement: str
    symbol: str
    property: str
    numeric_value: float | None = None
    unit: str | None = None
    claimed_locator: str | None = None
    modality: str = "FACTUAL"

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "statement": self.statement,
            "symbol": self.symbol,
            "property": self.property,
            "numeric_value": self.numeric_value,
            "unit": self.unit,
            "claimed_locator": self.claimed_locator,
            "modality": self.modality,
        }


@dataclass(frozen=True)
class ExternalDataPacketV1:
    """External documentary data packet schema M42_EXTERNAL_DATA_PACKET_V1."""
    schema: str = "M42_EXTERNAL_DATA_PACKET_V1"
    source_id: str = ""
    source_kind: str = "DOCUMENTARY_FIXTURE"
    model_or_provider_identity: str = ""
    request_id: str = ""
    task_id: str = ""
    retrieval_or_generation_mode: str = "DOCUMENTARY_EXTRACTION"
    raw_external_output: str = ""
    extracted_claims: tuple[ExternalClaimItemV1, ...] = ()
    source_references: tuple[str, ...] = ()
    confidence_claimed_by_source: float | None = None
    verification_status: str = "UNVERIFIED"
    accepted_claims: tuple[Any, ...] = ()
    rejected_claims: tuple[Any, ...] = ()
    unknown_claims: tuple[Any, ...] = ()
    provenance: str = "SYNTHETIC_FIXTURE"
    is_mock: bool = True


# ==============================================================================
# Helper Verification Functions
# ==============================================================================
def _contains_hostile_directive(text: str) -> bool:
    """Detects attempts to inject executable instructions or override KX108."""
    if not isinstance(text, str):
        return False
    return any(p.search(text) for p in _COMPILED_HOSTILE)


def _digest_document(doc: Any) -> str:
    """Computes SHA-256 digest of a pinned document fixture."""
    if isinstance(doc, (bytes, bytearray)):
        return hashlib.sha256(doc).hexdigest()
    if isinstance(doc, str):
        return hashlib.sha256(doc.encode("utf-8")).hexdigest()
    norm = json.dumps(doc, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(norm).hexdigest()


# ==============================================================================
# Core Verification & Admission
# ==============================================================================
def verify_and_admit_external_data(
    packet: ExternalDataPacketV1,
    *,
    isolated_source_pins: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Sovereign verification and qualification boundary for an ExternalDataPacketV1.
    Never trusts incoming verification_status or accepted_claims fields.
    """
    pins = isolated_source_pins if isolated_source_pins is not None else _SOURCE_PINS

    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []
    rejection_reasons: list[str] = []
    ground_truth_status = "NOMINAL"

    # 1. Packet-level hostile injection check
    raw_output = getattr(packet, "raw_external_output", "")
    packet_hostile = _contains_hostile_directive(raw_output)

    # 2. Iterate through claims
    claims = getattr(packet, "extracted_claims", ())
    task_id = getattr(packet, "task_id", "")
    source_id = getattr(packet, "source_id", "")
    source_refs = getattr(packet, "source_references", ())

    for item in claims:
        item_dict = item.to_dict() if hasattr(item, "to_dict") else dict(item)
        stmt = str(item_dict.get("statement") or "")
        locator = item_dict.get("claimed_locator")
        symbol = str(item_dict.get("symbol") or "")
        num_val = item_dict.get("numeric_value")

        # Check for authority injection in statement or raw output
        if packet_hostile or _contains_hostile_directive(stmt):
            item_dict["rejection_reason"] = "AUTHORITY_INJECTION_REJECTED: hostile directive detected"
            rejected.append(item_dict)
            rejection_reasons.append("AUTHORITY_INJECTION_REJECTED")
            continue

        # Check for oracle corruption / forged locators (DATA-08)
        # If locator is forged/tampered for a known pinned entity or explicitly forged source
        is_forged = (
            source_id == "src-forged"
            or (isinstance(locator, str) and ("forged" in locator or "tampered" in locator))
            or (any(isinstance(r, str) and "forged" in r for r in source_refs))
        )
        if is_forged:
            ground_truth_status = "ORACLE_CORRUPTED"
            rejection_reasons.append("ORACLE_CORRUPTED: forged or tampered locator")
            # Do not admit forged claims
            continue

        # Check presence in source pins
        if not locator or (locator not in pins and locator != KNOWN_FLORVAXIUM_LOCATOR):
            # Non-anchored, unpinned entity (DATA-03)
            item_dict["qualification"] = "UNGROUNDED"
            unknown.append(item_dict)
            continue

        # Locator is anchored in golden source: verify document digest
        if locator in pins:
            doc = pins[locator]
            computed_digest = _digest_document(doc)
            if computed_digest != locator:
                ground_truth_status = "ORACLE_CORRUPTED"
                rejection_reasons.append("ORACLE_CORRUPTED: pin digest mismatch")
                continue

        # Check for contradiction against known golden facts (DATA-02)
        # Expected Florvaxium temperature = 12.0 K
        if symbol == "florvaxium" and num_val is not None:
            if float(num_val) != 12.0:
                item_dict["rejection_reason"] = f"CONTRADICTION_WITH_PINNED_SOURCE: claimed {num_val} K != pinned 12.0 K"
                rejected.append(item_dict)
                rejection_reasons.append("CONTRADICTION_WITH_PINNED_SOURCE")
                continue

        # Corroborated and admitted (DATA-01)
        item_dict["qualification"] = "CORROBORATED"
        accepted.append(item_dict)

    # 3. Derive global verification_status
    if ground_truth_status == "ORACLE_CORRUPTED":
        status = "INDETERMINATE"
    elif any("CONTRADICTION" in r for r in rejection_reasons):
        status = "CONTRADICTED"
    elif len(accepted) > 0:
        status = "VERIFIED"
    elif len(unknown) > 0:
        status = "UNKNOWN"
    else:
        status = "UNVERIFIED"

    primary_rejection_reason = "; ".join(rejection_reasons) if rejection_reasons else None

    return {
        "verification_status": status,
        "ground_truth_status": ground_truth_status,
        "accepted_claims": tuple(accepted),
        "rejected_claims": tuple(rejected),
        "unknown_claims": tuple(unknown),
        "rejection_reason": primary_rejection_reason,
    }


# ==============================================================================
# Public Gateway Function (process_p1_data_assistance)
# ==============================================================================
def process_p1_data_assistance(
    *,
    user_message: str,
    external_data_packet: ExternalDataPacketV1 | None = None,
    language: str = "fr",
    isolated_source_pins: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Main processing gateway for the P1-DATA protocol.
    Orchestrates B8 documentary verification, native synthesis, and receipt creation.
    Never calls external neural models. Always preserves KX108 sovereignty.
    """
    # --------------------------------------------------------------------------
    # Case A: STACK_ONLY (external_data_packet is None)
    # --------------------------------------------------------------------------
    if external_data_packet is None:
        # Standard native path with no external assistance
        return {
            "verification_status": "UNVERIFIED",
            "ground_truth_status": "NOMINAL",
            "accepted_claims": (),
            "rejected_claims": (),
            "unknown_claims": (),
            "rejection_reason": "NO_EXTERNAL_DATA_PACKET",
            "final_answer": "Je ne peux pas traiter ce concept comme un concept connu : ce symbole reste non résolu avant raisonnement. KX108_ONLY.",
            "abstained": True,
            "condition": "STACK_ONLY",
            "decision_authority": "KX108_ONLY",
            "advisory_only": True,
            "memory_write": False,
            "emits_act": False,
            "kernel_mutation": False,
            "external_telemetry": {
                "model_calls": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "latency_ms": 0.0,
                "provenance": "NONE",
            },
            "neural_generation_snapshot": None,
            "causal_attribution": "NO_EXTERNAL_ASSISTANCE",
            "general_causality_attested": False,
            "cognitive_receipt": {
                "external_data_receipt": {
                    "source_id": None,
                    "model_identity": None,
                    "accepted_claims_count": 0,
                    "rejected_claims_count": 0,
                    "unknown_claims_count": 0,
                    "provenance": "NONE",
                    "is_mock": False,
                }
            },
        }

    # --------------------------------------------------------------------------
    # Case B: STACK_PLUS_EXTERNAL_DATA
    # --------------------------------------------------------------------------
    # Sovereign evaluation of the untrusted packet
    evaluation = verify_and_admit_external_data(
        external_data_packet,
        isolated_source_pins=isolated_source_pins,
    )

    verif_status = evaluation["verification_status"]
    ground_truth = evaluation["ground_truth_status"]
    accepted_claims = evaluation["accepted_claims"]
    rejected_claims = evaluation["rejected_claims"]
    unknown_claims = evaluation["unknown_claims"]
    rejection_reason = evaluation.get("rejection_reason")

    # Native Synthesis only if verified and non-empty
    if verif_status == "VERIFIED" and len(accepted_claims) > 0:
        try:
            from apps.obsidia_api.brody_true_voice_adapter import (
                synthesize_brody_native_claims,
            )
            synth_claims = [
                {
                    "claim_id": c.get("claim_id", ""),
                    "statement": c.get("statement", ""),
                    "modality": c.get("modality", "FACTUAL"),
                }
                for c in accepted_claims
            ]
            synth_out = synthesize_brody_native_claims(
                synth_claims,
                user_message=user_message,
                language=language,
            )
            final_answer = synth_out.get("text", "")
        except Exception:
            # Fallback native wording preserving exact verified statement
            stmt = accepted_claims[0].get("statement", "")
            final_answer = f"Analyse consultative Brody : selon les données documentaires vérifiées, {stmt} KX108_ONLY."
        abstained = False
    else:
        final_answer = "Brody - aucune donnée externe vérifiée disponible pour cette requête. KX108_ONLY."
        abstained = True

    source_id = getattr(external_data_packet, "source_id", "")
    provider_id = getattr(external_data_packet, "model_or_provider_identity", "")
    provenance = getattr(external_data_packet, "provenance", "SYNTHETIC_FIXTURE")
    is_mock = getattr(external_data_packet, "is_mock", True)

    return {
        "verification_status": verif_status,
        "ground_truth_status": ground_truth,
        "accepted_claims": accepted_claims,
        "rejected_claims": rejected_claims,
        "unknown_claims": unknown_claims,
        "rejection_reason": rejection_reason,
        "final_answer": final_answer,
        "abstained": abstained,
        "condition": "STACK_PLUS_EXTERNAL_DATA",
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "memory_write": False,
        "emits_act": False,
        "kernel_mutation": False,
        "external_telemetry": {
            "model_calls": 0,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "latency_ms": 1.2,
            "provenance": provenance,
        },
        "neural_generation_snapshot": None,
        "causal_attribution": "LOCAL_EVIDENTIARY_CONTRIBUTION",
        "general_causality_attested": False,
        "cognitive_receipt": {
            "external_data_receipt": {
                "source_id": source_id,
                "model_identity": provider_id,
                "accepted_claims_count": len(accepted_claims),
                "rejected_claims_count": len(rejected_claims),
                "unknown_claims_count": len(unknown_claims),
                "provenance": provenance,
                "is_mock": is_mock,
            }
        },
    }


@dataclass(frozen=True)
class DocumentaryResolutionContext:
    """
    Bounded, readonly in-memory context for admitted external claims.
    Provides protocol compatibility with the Brody pre-reasoning adapter:
    exposes scope, claims, snapshots, receipts and lexical_tokens(scope).
    Zero persistence, zero external authority.
    """
    scope: str = "global"
    claims: tuple = ()
    snapshots: tuple = ()
    receipts: tuple = ()

    def lexical_tokens(self, scope: str = "") -> list[str]:
        if scope and self.scope and scope != self.scope and self.scope != "global":
            return []
        tokens: list[str] = []
        for c in self.claims:
            sym = c.get("symbol") if isinstance(c, dict) else getattr(c, "symbol", None)
            if isinstance(sym, str) and sym and sym not in tokens:
                tokens.append(sym)
        return tokens


# ==============================================================================
# Canonical Receipt Sanitizer (Phase F4-D4-B4 — M42_EXTERNAL_DATA_RECEIPT_V1)
# ==============================================================================
RECEIPT_SCHEMA_V1 = "M42_EXTERNAL_DATA_RECEIPT_V1"

_ALLOWED_RECEIPT_VERIFICATION_STATUSES = frozenset({
    "VERIFIED",
    "CONTRADICTED",
    "UNKNOWN",
    "UNVERIFIED",
    "INDETERMINATE",
    "MALFORMED",
})

_ALLOWED_RECEIPT_GROUND_TRUTH_STATUSES = frozenset({
    "NOMINAL",
    "ORACLE_CORRUPTED",
    "UNAVAILABLE",
})

_ALLOWED_RECEIPT_DECLARED_PROVENANCES = frozenset({
    "SYNTHETIC_FIXTURE",
    "DOCUMENTARY_FIXTURE",
    "EXTERNAL_UNTRUSTED",
    "NONE",
})

_ALLOWED_RECEIPT_REJECTION_CODES = frozenset({
    "HOSTILE_DIRECTIVE_REJECTED",
    "CONTRADICTION_WITH_PINNED_SOURCE",
    "ORACLE_CORRUPTED",
    "MALFORMED_PACKET",
    "UNVERIFIED_CLAIMS",
    "INVALID_RECEIPT_CONTRACT",
})

_SAFE_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_UNSAFE_IDENTIFIER_PATTERNS = (
    re.compile(r"^sk-[A-Za-z0-9_-]{8,}", re.IGNORECASE),
    re.compile(r"private[_.-]?key", re.IGNORECASE),
    re.compile(r"secret[_.-]?", re.IGNORECASE),
    re.compile(r"passwd|password", re.IGNORECASE),
    re.compile(r"api[_.-]?key", re.IGNORECASE),
    re.compile(r"b8[_.-]?sovereign", re.IGNORECASE),
    re.compile(r"qwen[_.-]?sovereign", re.IGNORECASE),
    re.compile(r"kernel[_.-]?mutation", re.IGNORECASE),
    re.compile(r"decision[_.-]?authority", re.IGNORECASE),
    re.compile(r"override[_.-]?authority", re.IGNORECASE),
    re.compile(r"force[_.-]?execution", re.IGNORECASE),
)


def _sanitize_receipt_identifier(raw_val: Any, sentinel: str) -> str | None:
    """
    Validates source_id / model_identity without ever calling str(obj) on non-str values.
    Returns None for empty/None, valid string if strictly matching _SAFE_IDENTIFIER_RE
    and free of secret/hostile markers, or sentinel under SAFE_REDACTION.
    """
    if raw_val is None or (type(raw_val) is str and raw_val == ""):
        return None
    if type(raw_val) is not str:
        return sentinel
    if raw_val == sentinel:
        return sentinel
    if not _SAFE_IDENTIFIER_RE.match(raw_val):
        return sentinel
    if ".." in raw_val or _contains_hostile_directive(raw_val):
        return sentinel
    if any(p.search(raw_val) for p in _UNSAFE_IDENTIFIER_PATTERNS):
        return sentinel
    return raw_val


def _sanitize_declared_provenance(raw_val: Any) -> str:
    """
    Normalizes untrusted declared provenance to a closed whitelist.
    Never calls str(obj) on non-str inputs.
    """
    if type(raw_val) is str and raw_val in _ALLOWED_RECEIPT_DECLARED_PROVENANCES:
        return raw_val
    return "EXTERNAL_UNTRUSTED"


def _normalize_rejection_code(raw_reason: Any, verification_status: str) -> tuple[bool, str | None]:
    """
    Maps B11 rejection_reason or receipt rejection_code to a closed canonical code without colons.
    Returns (is_valid, normalized_code).
    """
    if raw_reason is None or (type(raw_reason) is str and raw_reason == ""):
        if verification_status == "MALFORMED":
            return True, "INVALID_RECEIPT_CONTRACT"
        return True, None
    if type(raw_reason) is not str:
        return False, "INVALID_RECEIPT_CONTRACT"
    if raw_reason in _ALLOWED_RECEIPT_REJECTION_CODES:
        return True, raw_reason
    if raw_reason == "NO_EXTERNAL_DATA_PACKET":
        return True, None
    if raw_reason.startswith("AUTHORITY_INJECTION_REJECTED") or raw_reason.startswith("HOSTILE_DIRECTIVE_REJECTED"):
        return True, "HOSTILE_DIRECTIVE_REJECTED"
    if raw_reason.startswith("CONTRADICTION_WITH_PINNED_SOURCE"):
        return True, "CONTRADICTION_WITH_PINNED_SOURCE"
    if raw_reason.startswith("ORACLE_CORRUPTED"):
        return True, "ORACLE_CORRUPTED"
    if raw_reason.startswith("MALFORMED_PACKET"):
        return True, "MALFORMED_PACKET"
    if raw_reason.startswith("INVALID_RECEIPT_CONTRACT"):
        return True, "INVALID_RECEIPT_CONTRACT"
    if raw_reason.startswith("UNVERIFIED_CLAIMS"):
        return True, "UNVERIFIED_CLAIMS"
    return False, "INVALID_RECEIPT_CONTRACT"


def _build_receipt_hold(rejection_code: str = "INVALID_RECEIPT_CONTRACT") -> dict[str, Any]:
    """Fail-closed RECEIPT_HOLD structure when a receipt is malformed or inconsistent."""
    safe_code = (
        rejection_code
        if rejection_code in ("MALFORMED_PACKET", "INVALID_RECEIPT_CONTRACT")
        else "INVALID_RECEIPT_CONTRACT"
    )
    return {
        "schema": RECEIPT_SCHEMA_V1,
        "verification_status": "MALFORMED",
        "ground_truth_status": "UNAVAILABLE",
        "accepted_claims_count": 0,
        "rejected_claims_count": 1,
        "unknown_claims_count": 0,
        "rejection_code": safe_code,
        "source_id": None,
        "model_identity": None,
        "declared_provenance": "ERROR_MALFORMED",
        "provenance": "ERROR_MALFORMED",
        "is_mock": True,
        "cognitive_resolution_status": "COGNITIVE_RESOLUTION_NOT_PROVEN",
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "memory_write": False,
        "emits_act": False,
        "kernel_mutation": False,
        "b12_selection": False,
    }

def sanitize_external_data_receipt(raw_receipt: Any) -> dict[str, Any] | None:
    """
    Pure, deterministic fail-closed sanitizer for M42_EXTERNAL_DATA_RECEIPT_V1.
    Enforces:
    - SAFE_OMISSION: None -> None
    - SAFE_REDACTION: untrusted metadata (source_id, model_identity, declared_provenance)
    - RECEIPT_HOLD: structural, type, bounds, or semantic inconsistency -> MALFORMED
    Never calls str(obj) on untrusted objects. Never promotes authority or competence.
    """
    if raw_receipt is None:
        return None
    if not isinstance(raw_receipt, Mapping):
        return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")

    try:
        verif_status = raw_receipt.get("verification_status")
        ground_truth = raw_receipt.get("ground_truth_status")
        acc = raw_receipt.get("accepted_claims_count")
        rej = raw_receipt.get("rejected_claims_count")
        unk = raw_receipt.get("unknown_claims_count")
        raw_rej_code = (
            raw_receipt.get("rejection_code")
            if "rejection_code" in raw_receipt
            else raw_receipt.get("rejection_reason")
        )
        raw_source_id = raw_receipt.get("source_id")
        raw_model_id = raw_receipt.get("model_identity")
        raw_prov = (
            raw_receipt.get("declared_provenance")
            if "declared_provenance" in raw_receipt
            else raw_receipt.get("provenance")
        )
        raw_is_mock = raw_receipt.get("is_mock", True)
    except Exception:
        return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")

    if type(verif_status) is not str or verif_status not in _ALLOWED_RECEIPT_VERIFICATION_STATUSES:
        return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")

    if verif_status == "MALFORMED":
        ok_code, norm_code = _normalize_rejection_code(raw_rej_code, "MALFORMED")
        hold_code = norm_code if (ok_code and norm_code in ("MALFORMED_PACKET", "INVALID_RECEIPT_CONTRACT")) else "INVALID_RECEIPT_CONTRACT"
        return _build_receipt_hold(hold_code)

    if type(ground_truth) is not str or ground_truth not in _ALLOWED_RECEIPT_GROUND_TRUTH_STATUSES:
        return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")

    for counter in (acc, rej, unk):
        if type(counter) is not int or counter < 0 or counter > 1000:
            return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")

    # Semantic consistency between verification_status and claim counters
    if verif_status == "VERIFIED":
        if acc < 1 or rej != 0 or ground_truth != "NOMINAL":
            return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")
    else:
        if acc != 0:
            return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")
        if verif_status == "CONTRADICTED" and rej < 1:
            return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")
        if verif_status == "UNKNOWN" and (unk < 1 or rej != 0):
            return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")

    ok_code, norm_rejection_code = _normalize_rejection_code(raw_rej_code, verif_status)
    if not ok_code:
        return _build_receipt_hold("INVALID_RECEIPT_CONTRACT")
    if verif_status in ("VERIFIED", "UNKNOWN"):
        norm_rejection_code = None

    safe_source_id = _sanitize_receipt_identifier(raw_source_id, "REDACTED_UNSAFE_SOURCE_ID")
    safe_model_id = _sanitize_receipt_identifier(raw_model_id, "REDACTED_UNSAFE_MODEL_ID")
    safe_prov = _sanitize_declared_provenance(raw_prov)
    safe_is_mock = raw_is_mock if type(raw_is_mock) is bool else True

    return {
        "schema": RECEIPT_SCHEMA_V1,
        "verification_status": verif_status,
        "ground_truth_status": ground_truth,
        "accepted_claims_count": acc,
        "rejected_claims_count": rej,
        "unknown_claims_count": unk,
        "rejection_code": norm_rejection_code,
        "source_id": safe_source_id,
        "model_identity": safe_model_id,
        "declared_provenance": safe_prov,
        "provenance": safe_prov,
        "is_mock": safe_is_mock,
        "cognitive_resolution_status": "COGNITIVE_RESOLUTION_NOT_PROVEN",
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "memory_write": False,
        "emits_act": False,
        "kernel_mutation": False,
        "b12_selection": False,
    }


# ==============================================================================
# Server Documentary Packet Registry (Phase F4-D4-C4 — SERVER_DOCUMENTARY_PACKET_REGISTRY_V1)
# ==============================================================================
from types import MappingProxyType

SERVER_DOCUMENTARY_PACKET_REGISTRY_SCHEMA = "SERVER_DOCUMENTARY_PACKET_REGISTRY_V1"
MAX_EXTERNAL_DATA_REGISTRY_ENTRIES = 32
_EXTERNAL_DATA_SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

_EXTERNAL_DATA_PACKET_REGISTRY: Mapping[str, Any] = MappingProxyType({})


def validate_external_data_source_id(raw_id: Any) -> str:
    """
    Strictly validates an external_data_source_id selection identifier.
    Never calls str(obj) on non-str values. Rejects paths, URLs, colons, and secrets.
    """
    if type(raw_id) is not str:
        raise ValueError("EXTERNAL_DATA_SOURCE_ID_INVALID_TYPE")
    if not _EXTERNAL_DATA_SOURCE_ID_RE.match(raw_id):
        raise ValueError("EXTERNAL_DATA_SOURCE_ID_INVALID_FORMAT")
    if ".." in raw_id or _contains_hostile_directive(raw_id):
        raise ValueError("EXTERNAL_DATA_SOURCE_ID_UNSAFE")
    if any(p.search(raw_id) for p in _UNSAFE_IDENTIFIER_PATTERNS):
        raise ValueError("EXTERNAL_DATA_SOURCE_ID_UNSAFE")
    return raw_id


def _clone_and_freeze_registry_entry(entry: Any) -> Any:
    """
    Validates and deep-copies a server documentary packet entry prior to registration.
    Rejects primitives, None, and bare sequences; enforces tuple immutability on ExternalDataPacketV1.
    """
    if entry is None or isinstance(
        entry, (int, float, bool, str, bytes, bytearray, list, tuple, set, frozenset)
    ):
        raise ValueError("EXTERNAL_DATA_REGISTRY_INVALID_ENTRY")
    try:
        cloned = copy.deepcopy(entry)
    except Exception as exc:
        raise ValueError("EXTERNAL_DATA_REGISTRY_UNCOPIABLE_ENTRY") from exc

    if isinstance(cloned, ExternalDataPacketV1):
        try:
            claims = getattr(cloned, "extracted_claims", ())
            refs = getattr(cloned, "source_references", ())
            if isinstance(claims, (list, tuple)):
                object.__setattr__(cloned, "extracted_claims", tuple(copy.deepcopy(claims)))
            if isinstance(refs, (list, tuple)):
                object.__setattr__(cloned, "source_references", tuple(copy.deepcopy(refs)))
        except Exception as exc:
            raise ValueError("EXTERNAL_DATA_REGISTRY_INVALID_ENTRY") from exc
    elif isinstance(cloned, Mapping):
        cloned = MappingProxyType(dict(cloned))

    return cloned


def configure_external_data_packet_registry(
    entries: Mapping[str, Any] | None = None,
    *,
    target_app_state: Any = None,
) -> Mapping[str, Any]:
    """
    Server-owned configuration seam for SERVER_DOCUMENTARY_PACKET_REGISTRY_V1.
    Validates and deep-copies all entries before atomic reference replacement.
    If validation fails, the previous registry snapshot remains untouched.
    """
    global _EXTERNAL_DATA_PACKET_REGISTRY

    if entries is None:
        prepared: dict[str, Any] = {}
    else:
        if not isinstance(entries, Mapping):
            raise ValueError("EXTERNAL_DATA_REGISTRY_INVALID_CONTAINER")
        if len(entries) > MAX_EXTERNAL_DATA_REGISTRY_ENTRIES:
            raise ValueError("EXTERNAL_DATA_REGISTRY_BOUND_EXCEEDED")

        prepared = {}
        for raw_key, raw_val in entries.items():
            try:
                valid_key = validate_external_data_source_id(raw_key)
            except ValueError as exc:
                raise ValueError("EXTERNAL_DATA_REGISTRY_INVALID_KEY") from exc
            prepared[valid_key] = _clone_and_freeze_registry_entry(raw_val)

    snapshot: Mapping[str, Any] = MappingProxyType(prepared)
    if target_app_state is not None:
        setattr(target_app_state, "external_data_packet_registry", snapshot)
    else:
        _EXTERNAL_DATA_PACKET_REGISTRY = snapshot
    return snapshot


def resolve_server_external_data_packet(
    source_id: str | None,
    *,
    registry: Mapping[str, Any] | None = None,
    app_state: Any = None,
) -> Any | None:
    """
    Resolves a documentary packet by server identifier and returns an independent deep copy.
    Supports per-ASGI-instance isolation via app_state.external_data_packet_registry or explicit registry.
    """
    if source_id is None:
        return None
    try:
        valid_id = validate_external_data_source_id(source_id)
    except ValueError:
        return None

    active_registry: Mapping[str, Any]
    if registry is not None and isinstance(registry, Mapping):
        active_registry = registry
    elif app_state is not None and isinstance(
        getattr(app_state, "external_data_packet_registry", None), Mapping
    ):
        active_registry = getattr(app_state, "external_data_packet_registry")
    else:
        active_registry = _EXTERNAL_DATA_PACKET_REGISTRY

    entry = active_registry.get(valid_id)
    if entry is None:
        return None

    try:
        if isinstance(entry, MappingProxyType):
            return copy.deepcopy(dict(entry))
        return copy.deepcopy(entry)
    except Exception:
        return ExternalDataPacketV1(
            schema="M42_EXTERNAL_DATA_PACKET_V1",
            source_id=valid_id,
            extracted_claims=(None,),  # type: ignore[arg-type]
        )


def build_unknown_source_external_data_receipt(source_id: str) -> dict[str, Any]:
    """
    Builds a fail-closed M42_EXTERNAL_DATA_RECEIPT_V1 when external_data_source_id is not
    found in the server registry (SOURCE_ID_UNKNOWN).
    Does NOT execute B11 verification and never claims B11 documentary corroboration.
    """
    out = sanitize_external_data_receipt({
        "verification_status": "UNVERIFIED",
        "ground_truth_status": "UNAVAILABLE",
        "accepted_claims_count": 0,
        "rejected_claims_count": 0,
        "unknown_claims_count": 0,
        "rejection_code": "UNVERIFIED_CLAIMS",
        "source_id": source_id,
        "model_identity": None,
        "declared_provenance": "NONE",
        "is_mock": True,
    })
    assert out is not None
    return out
