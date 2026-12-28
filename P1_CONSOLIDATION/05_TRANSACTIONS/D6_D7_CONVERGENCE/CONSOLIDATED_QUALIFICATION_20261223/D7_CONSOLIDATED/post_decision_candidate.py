"""
obsidia_kx108_decision_store.py
=================================
CLOSE_KX108_DECISION_PERSISTENCE_GAP_V0 — persistance canonique,
immuable, append-only, hors dépôt, d'un CanonicalDecisionEnvelope réel
produit par sigma/protocols.py::run_tooling_build_pipeline.

Ce module ne DÉCIDE rien : il ne fait que sérialiser sans perte,
lier aux identités d'évidence pré-KX108, et publier atomiquement une
décision KX108 déjà rendue. decision_authority reste KX108_ONLY —
GuardX108.decide() est la seule source du champ souverain x108_gate.

Distinction préservée explicitement :
  - x108_gate               -> résultat SOUVERAIN (GuardX108.decide)
  - raw_engine.consensus.*  -> surface non-souveraine ("aggregate4"),
                                authority=PROOF_SURFACE_ONLY, ne
                                remplace jamais x108_gate.

Le primitif de production run_and_persist_kx108_decision() invoque
run_tooling_build_pipeline EXACTEMENT UNE FOIS par appel et ne
persiste jamais une décision fournie par l'appelant.
"""

from __future__ import annotations

import dataclasses
import datetime
import hashlib
import hmac
import json
import os
import re
import sys
from pathlib import Path
from typing import Optional

SCHEMA_VERSION = 1
DECISION_AUTHORITY = "KX108_ONLY"

VALID_X108_GATES = ("ALLOW", "HOLD", "BLOCK")

STATUS_STORED = "STORED"
STATUS_IDEMPOTENT_EXISTING_IDENTICAL = "IDEMPOTENT_EXISTING_IDENTICAL"
STATUS_IMMUTABILITY_VIOLATION = "IMMUTABILITY_VIOLATION"
STATUS_INVALID_DECISION_RECORD_ID = "INVALID_DECISION_RECORD_ID"

KX108_DECISION_DIR = Path(os.environ.get("LOCALAPPDATA", "")) / "Obsidia" / "kx108_decisions"

_DECISION_RECORD_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")

_BINDING_CONTEXT_FIELDS = (
    "batch_execution_id", "child_execution_id", "execution_authority_hash",
    "approval_id", "test_contract_hash", "test_result_id",
    "test_result_record_hash", "kx108_input_translation_hash",
)

_RECORD_BOUND_FIELDS = (
    "decision_record_schema_version", "decision_record_id", "created_at",
    "batch_execution_id", "child_execution_id", "execution_authority_hash",
    "approval_id", "test_contract_hash", "test_result_id",
    "test_result_record_hash", "kx108_input_translation_hash",
    "decision_id", "trace_id", "domain",
    "x108_gate", "reason_code", "severity", "market_verdict",
    "contradictions", "unknowns", "risk_flags",
    "decision_authority", "canonical_envelope",
)

_IDENTITY_SEED_FIELDS = _BINDING_CONTEXT_FIELDS + ("canonical_envelope",)

# ── TWO_PHASE_KX108_PRE_EXECUTION_CHECKPOINT_A_V0 — support additif de phase ──
#
# decision_phase distingue une décision KX108 rendue AVANT toute mutation
# de cible (PRE_EXECUTION, évidence purement pré-action) d'une décision
# rendue APRÈS mutation + tests (POST_EXECUTION, chemin historique).
#
# Rétro-compatibilité STRICTE : un enregistrement historique n'a pas de
# clé "decision_phase" ; compute_kx108_decision_record_hash et
# verify_kx108_decision_record retombent alors EXACTEMENT sur le jeu de
# champs POST d'origine (_RECORD_BOUND_FIELDS) — hash et vérification
# byte-identiques à avant ce changement. Aucun record existant n'est lu,
# migré ni réécrit. run_and_persist_kx108_decision (POST) est INCHANGÉE.
#
# Ordre canonique gelé : ExecutionEnvelope -> HumanApproval -> KX108_PRE
# -> Guarded Apply. Une décision PRE_EXECUTION est donc rendue APRÈS une
# HumanApproval déjà validée : elle PORTE approval_id (l'artefact
# d'approbation est chargé + vérifié + validé contre l'enveloppe par
# l'adaptateur canonique AVANT soumission au kernel). Elle ne porte
# JAMAIS test_result_id / test_result_record_hash (ces preuves post-apply
# n'existent pas encore). Jeu de liaison dédié (_PRE_BINDING_CONTEXT_
# FIELDS) + validateur dédié (_validate_pre_binding_context).
PRE_DECISION_PHASE = "PRE_EXECUTION"
POST_DECISION_PHASE = "POST_EXECUTION"

_PRE_BINDING_CONTEXT_FIELDS = (
    "batch_execution_id", "child_execution_id", "execution_authority_hash",
    "approval_id",
    "pre_execution_context_id", "pre_execution_context_record_hash",
    "test_contract_hash", "kx108_input_translation_hash",
)

_PRE_RECORD_BOUND_FIELDS = (
    "decision_record_schema_version", "decision_record_id", "created_at",
    "decision_phase",
    "batch_execution_id", "child_execution_id", "execution_authority_hash",
    "approval_id",
    "pre_execution_context_id", "pre_execution_context_record_hash",
    "test_contract_hash", "kx108_input_translation_hash",
    "decision_id", "trace_id", "domain",
    "x108_gate", "reason_code", "severity", "market_verdict",
    "contradictions", "unknowns", "risk_flags",
    "decision_authority", "canonical_envelope",
)

_PRE_IDENTITY_SEED_FIELDS = _PRE_BINDING_CONTEXT_FIELDS + ("decision_phase", "canonical_envelope")

# ── KX108_POST_PRE_BINDING_D1_V0 — décision POST liée à la décision PRE exacte ──
#
# Un enregistrement POST-LIÉ porte decision_phase == POST_EXECUTION ET
# référence la décision KX108_PRE exacte par (kx108_pre_decision_record_id,
# kx108_pre_decision_record_hash). Le hash PRE n'est JAMAIS fourni par
# l'appelant : il est dérivé du record PRE canonique rechargé et vérifié.
#
# Rétro-compatibilité STRICTE : un enregistrement POST historique n'a NI
# clé decision_phase NI kx108_pre_decision_record_id ->
# _record_bound_fields_for retombe sur _RECORD_BOUND_FIELDS d'origine
# (hash + vérification byte-identiques). run_and_persist_kx108_decision
# (POST legacy) reste INCHANGÉE. Aucun record existant n'est lu / migré /
# réécrit.
_POST_PRE_LINK_FIELDS = (
    "kx108_pre_decision_record_id", "kx108_pre_decision_record_hash",
)

_POST_PRE_LINKED_RECORD_BOUND_FIELDS = _RECORD_BOUND_FIELDS + ("decision_phase",) + _POST_PRE_LINK_FIELDS

_POST_PRE_LINKED_IDENTITY_SEED_FIELDS = (
    _BINDING_CONTEXT_FIELDS + _POST_PRE_LINK_FIELDS + ("decision_phase", "canonical_envelope")
)

# ── C2_D_ATOMIC_PRODUCTION_ACTIVATION_V1 — lien d'évidence SCELLÉE ──────────
#
# Un enregistrement POST-lié C2 porte EN PLUS les id/hash EXACTS des deux
# artefacts d'évidence scellée (SealedApplyReceipt, SealedRollbackEvidence).
# Ces 4 champs sont AUSSI couverts, transitivement, par
# kx108_input_translation_hash (l'adaptateur les injecte dans `provenance`
# avant de le calculer) — d'où un DOUBLE liage : via le hash de traduction
# ET via des champs de record immuables explicites.
#
# Rétro-compatibilité STRICTE : un record sans clé sealed_apply_receipt_id
# -> _record_bound_fields_for retombe sur le jeu POST-lié (ou POST legacy)
# d'origine. Aucun record PRE / POST legacy / D1-POST-sans-sealed n'est
# affecté (hash + vérification byte-identiques).
_POST_SEALED_EVIDENCE_LINK_FIELDS = (
    "sealed_apply_receipt_id", "sealed_apply_receipt_hash",
    "sealed_rollback_evidence_id", "sealed_rollback_evidence_hash",
)

_POST_PRE_LINKED_SEALED_RECORD_BOUND_FIELDS = (
    _POST_PRE_LINKED_RECORD_BOUND_FIELDS + _POST_SEALED_EVIDENCE_LINK_FIELDS
)

_POST_PRE_LINKED_SEALED_IDENTITY_SEED_FIELDS = (
    _POST_PRE_LINKED_IDENTITY_SEED_FIELDS + _POST_SEALED_EVIDENCE_LINK_FIELDS
)


# ── AGENT_RUNTIME_PRE_EXECUTION_DECISION_V1 — support additif de phase ──────
#
# Une décision AGENT_PRE_EXECUTION est rendue AVANT l'invocation d'un
# provider interne borné, dans un cycle agent -> ContextPacket -> provider.
# Elle n'a NI HumanApproval, NI execution_authority_hash de contenu, NI
# isolation Git, NI test contract : ces artefacts appartiennent au rail de
# remédiation et n'existent pas pour un cycle agent. Fabriquer ces champs
# reviendrait à détourner une autorisation accordée pour autre chose, ce
# qui est interdit — d'où un jeu de liaison DÉDIÉ, qui lie ce que le cycle
# agent possède réellement : son contexte pré-exécution figé et le digest
# du plan d'exécution sur lequel KX108 se prononce.
#
# Rétro-compatibilité STRICTE : aucun record existant ne porte cette
# phase, donc _record_bound_fields_for retombe exactement comme avant pour
# PRE / POST-lié / POST legacy. Le rail de remédiation est INCHANGÉ :
# aucun de ses champs n'est rendu optionnel, ici ou ailleurs.
AGENT_PRE_DECISION_PHASE = "AGENT_PRE_EXECUTION"

_AGENT_PRE_BINDING_CONTEXT_FIELDS = (
    "agent_pre_execution_context_id", "agent_pre_execution_context_record_hash",
    "agent_execution_plan_digest", "agent_execution_scope",
    "agent_id", "action_id", "context_packet_id",
)

_AGENT_PRE_RECORD_BOUND_FIELDS = (
    "decision_record_schema_version", "decision_record_id", "created_at",
    "decision_phase",
    "agent_pre_execution_context_id", "agent_pre_execution_context_record_hash",
    "agent_execution_plan_digest", "agent_execution_scope",
    "agent_id", "action_id", "context_packet_id",
    "decision_id", "trace_id", "domain",
    "x108_gate", "reason_code", "severity", "market_verdict",
    "contradictions", "unknowns", "risk_flags",
    "decision_authority", "canonical_envelope",
)

_AGENT_PRE_IDENTITY_SEED_FIELDS = (
    _AGENT_PRE_BINDING_CONTEXT_FIELDS + ("decision_phase", "canonical_envelope")
)

# G1/G2 : rail WORLD_ACTION issu de V01 C1, ajoute sans remplacer K1.
# Ce rail persiste uniquement une preuve structurelle. Une dataclass reçue
# de l'appelant ne prouve pas, à elle seule, une décision du noyau.
# Jamais un producteur de ticket souverain, ni une permission d'egress.
WORLD_ACTION_PRE_DECISION_PHASE = "WORLD_ACTION_PRE_EXECUTION"

_WORLD_ACTION_PRE_BINDING_CONTEXT_FIELDS = (
    "world_action_pre_context_id",
    "world_action_pre_context_record_hash",
    "world_action_request_hash",
    "connector_call_hash",
    "human_approval_hash",
    "target_prestate_hash",
    "required_scope",
    "idempotency_key",
    "source_domain",
    "action_id",
)

_WORLD_ACTION_PRE_RECORD_BOUND_FIELDS = (
    "decision_record_schema_version", "decision_record_id", "created_at",
    "decision_phase",
    "world_action_pre_context_id",
    "world_action_pre_context_record_hash",
    "world_action_request_hash",
    "connector_call_hash",
    "human_approval_hash",
    "target_prestate_hash",
    "required_scope",
    "idempotency_key",
    "source_domain",
    "action_id",
    "decision_id", "trace_id", "domain",
    "x108_gate", "reason_code", "severity", "market_verdict",
    "contradictions", "unknowns", "risk_flags",
    "decision_authority", "canonical_envelope",
)

_WORLD_ACTION_PRE_IDENTITY_SEED_FIELDS = (
    _WORLD_ACTION_PRE_BINDING_CONTEXT_FIELDS
    + ("decision_phase", "canonical_envelope")
)


def decision_phase_of(record: "Optional[dict]") -> str:
    """Phase d'un enregistrement de décision KX108.

    Clé absente (schéma historique) => POST_EXECUTION. Ne lève jamais.
    """
    if not record:
        return POST_DECISION_PHASE
    return record.get("decision_phase") or POST_DECISION_PHASE


def _record_bound_fields_for(record: dict) -> tuple:
    """AGENT_PRE => _AGENT_PRE_RECORD_BOUND_FIELDS ;
    PRE => _PRE_RECORD_BOUND_FIELDS ;
    POST explicitement lié à une décision PRE => _POST_PRE_LINKED_RECORD_BOUND_FIELDS ;
    sinon (schéma POST historique, decision_phase absent) => _RECORD_BOUND_FIELDS d'origine."""
    phase = record.get("decision_phase")
    if phase == WORLD_ACTION_PRE_DECISION_PHASE:
        return _WORLD_ACTION_PRE_RECORD_BOUND_FIELDS
    if phase == AGENT_PRE_DECISION_PHASE:
        return _AGENT_PRE_RECORD_BOUND_FIELDS
    if phase == PRE_DECISION_PHASE:
        if "pre_c132_evidence" in record:
            return _PRE_RECORD_BOUND_FIELDS + ("pre_c132_evidence",)
        return _PRE_RECORD_BOUND_FIELDS
    if phase == POST_DECISION_PHASE and record.get("kx108_pre_decision_record_id"):
        if record.get("sealed_apply_receipt_id"):
            return _POST_PRE_LINKED_SEALED_RECORD_BOUND_FIELDS
        return _POST_PRE_LINKED_RECORD_BOUND_FIELDS
    return _RECORD_BOUND_FIELDS


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def compute_kx108_decision_record_hash(record: dict) -> str:
    """
    SHA256 COMPLET (64 hex). Sérialisation canonique (sort_keys). Exclut
    uniquement decision_record_hash lui-même — toute mutation d'une
    autorité liée, d'une identité d'évidence, ou d'un seul champ de
    l'enveloppe canonique change ce hash.
    """
    payload = json.dumps(
        {k: record.get(k) for k in _record_bound_fields_for(record)},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _compute_decision_record_identity(seed: dict) -> str:
    """
    Identité CONTENU, pas un UUID aléatoire — une tentative
    d'évaluation réellement identique (même contexte de liaison, même
    enveloppe canonique) republie de façon idempotente ; une tentative
    différente (même un second run réel sur le même child) produit une
    identité distincte et COEXISTE, sans jamais écraser la précédente
    (APPEND_ONLY, cf. mandat §5).
    """
    payload = json.dumps(
        {k: seed.get(k) for k in _IDENTITY_SEED_FIELDS},
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"kxd-{digest[:32]}"


def _decision_record_path(decision_record_id: "str | None", store_dir: Optional[Path] = None) -> Path:
    """Validation purement lexicale (jamais .resolve()) — même modèle que _result_path."""
    if not decision_record_id or not _DECISION_RECORD_ID_RE.match(decision_record_id):
        raise ValueError("INVALID_DECISION_RECORD_ID")
    d = store_dir or KX108_DECISION_DIR
    return d / f"{decision_record_id}.json"


def store_kx108_decision_record(record: dict, store_dir: Optional[Path] = None) -> dict:
    """
    Publication STRICTE, append-only, ATOMIQUE — même modèle que
    store_approval_artifact / store_test_contract_result : fichier
    temporaire complet puis publication via os.link (échoue si la
    cible existe déjà), jamais de fichier partiel visible.
    """
    decision_record_id = record.get("decision_record_id")
    try:
        p = _decision_record_path(decision_record_id, store_dir)
    except ValueError:
        return {"status": STATUS_INVALID_DECISION_RECORD_ID, "decision_record_id": decision_record_id}

    payload = json.dumps(record, ensure_ascii=False, indent=2)
    p.parent.mkdir(parents=True, exist_ok=True)

    tmp_name = f".{p.name}.{os.getpid()}.{hashlib.sha256((payload + str(id(record))).encode('utf-8')).hexdigest()[:16]}.tmp"
    tmp = p.parent / tmp_name
    tmp.write_text(payload, encoding="utf-8")
    try:
        os.link(tmp, p)
        return {"status": STATUS_STORED, "decision_record_id": decision_record_id}
    except FileExistsError:
        existing = p.read_text(encoding="utf-8")
        if existing == payload:
            return {"status": STATUS_IDEMPOTENT_EXISTING_IDENTICAL, "decision_record_id": decision_record_id}
        return {"status": STATUS_IMMUTABILITY_VIOLATION, "decision_record_id": decision_record_id}
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def load_kx108_decision_record(decision_record_id: str, store_dir: Optional[Path] = None) -> Optional[dict]:
    """Charge une décision KX108 stockée — jamais reconstruite à la volée."""
    try:
        p = _decision_record_path(decision_record_id, store_dir)
    except ValueError:
        return None
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def verify_kx108_decision_record(record: Optional[dict]) -> "tuple[bool, Optional[str]]":
    """
    Intégrité STRUCTURELLE : schéma supporté, champs liés présents,
    hash stocké == recalculé, decision_authority == KX108_ONLY,
    x108_gate dans l'énumération valide.
    """
    if record is None:
        return False, "DECISION_RECORD_MISSING"
    if record.get("decision_record_schema_version") != SCHEMA_VERSION:
        return False, "DECISION_RECORD_SCHEMA_UNSUPPORTED"
    for f in _record_bound_fields_for(record):
        if f not in record:
            return False, f"DECISION_RECORD_FIELD_MISSING:{f}"
    if record.get("decision_authority") != DECISION_AUTHORITY:
        return False, "DECISION_AUTHORITY_NOT_KX108_ONLY"
    if record.get("x108_gate") not in VALID_X108_GATES:
        return False, "X108_GATE_INVALID"
    expected_hash = compute_kx108_decision_record_hash(record)
    if record.get("decision_record_hash") != expected_hash:
        return False, "DECISION_RECORD_HASH_MISMATCH"
    return True, None


# ── KX108-K1 — authentification des enregistrements ─────────────────────────
#
# Le hash structurel n'est pas un secret : n'importe qui peut forger un
# enregistrement cohérent puis recalculer son hash. L'authentificateur ci-dessous
# est un HMAC de la clé du noyau (periphery.world_calls.sovereign_ticket.
# get_kernel_key : secret d'environnement obligatoire en production, aucune clé
# de repli) posé UNIQUEMENT par les producteurs qui viennent d'invoquer eux-mêmes
# sigma.protocols.run_tooling_build_pipeline. Il atteste qu'un détenteur de la clé
# a publié l'enregistrement par ce chemin ; il ne remplace pas la vérification de
# cohérence avec l'enveloppe canonique rendue par GuardX108, faite en plus.
# Le rail agent (persist_kx108_agent_pre_execution_decision) reçoit son enveloppe
# de l'appelant : ses enregistrements ne sont pas authentifiés par K1.
DECISION_RECORD_AUTH_VERSION = "obsidia.kx108.decision_record_auth.v1"
DECISION_RECORD_KEY_ID = "kx108-k1"
TICKET_ELIGIBLE_PRODUCERS = (
    "run_and_persist_kx108_decision",
    "run_and_persist_kx108_pre_execution_decision",
)
_RECORD_AUTH_DOMAIN = b"OBSIDIA_KX108_DECISION_RECORD_AUTH_V1\x00"
_RECORD_AUTH_FIELDS = (
    "decision_record_id", "decision_record_hash", "decision_record_producer",
    "decision_record_auth_version", "decision_record_key_id",
)
_ENVELOPE_COHERENCE_FIELDS = ("x108_gate", "decision_id", "domain", "reason_code")


def _kernel_key(key_id: str) -> bytes:
    """Clé du noyau via le seul mécanisme de secrets autorisé (aucun repli local)."""
    repo_root = str(Path(__file__).resolve().parents[1])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from periphery.world_calls.sovereign_ticket import get_kernel_key
    return get_kernel_key(key_id)


def _record_auth_message(record: dict) -> bytes:
    body = {k: record.get(k) for k in _RECORD_AUTH_FIELDS}
    return _RECORD_AUTH_DOMAIN + json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _authenticate_decision_record(record: dict, producer: str) -> None:
    """Pose l'authentificateur ; réservé aux producteurs qui viennent d'invoquer GuardX108.
    Hors des champs liés : le hash structurel et l'identité de l'enregistrement sont inchangés.
    Lève si la clé du noyau est indisponible (fail-closed : rien n'est publié)."""
    record["decision_record_producer"] = producer
    record["decision_record_auth_version"] = DECISION_RECORD_AUTH_VERSION
    record["decision_record_key_id"] = DECISION_RECORD_KEY_ID
    record["decision_record_authenticator"] = hmac.new(
        _kernel_key(DECISION_RECORD_KEY_ID), _record_auth_message(record), hashlib.sha256
    ).hexdigest()


def verify_kx108_decision_record_authenticity(record: Optional[dict]) -> "tuple[bool, Optional[str]]":
    """
    Intégrité structurelle (verify_kx108_decision_record) + authentificateur du
    noyau + cohérence des champs souverains avec l'enveloppe canonique de GuardX108.
    Un enregistrement hérité sans authentificateur est refusé, jamais promu.
    """
    ok, reason = verify_kx108_decision_record(record)
    if not ok:
        return False, reason
    authenticator = record.get("decision_record_authenticator")
    if record.get("decision_record_auth_version") != DECISION_RECORD_AUTH_VERSION or not isinstance(authenticator, str) \
            or not authenticator:
        return False, "DECISION_RECORD_NOT_AUTHENTICATED"
    try:
        key = _kernel_key(str(record.get("decision_record_key_id") or ""))
    except Exception:
        return False, "DECISION_RECORD_KERNEL_KEY_UNAVAILABLE"
    expected = hmac.new(key, _record_auth_message(record), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, authenticator):
        return False, "DECISION_RECORD_AUTHENTICATOR_INVALID"
    envelope = record.get("canonical_envelope") if isinstance(record.get("canonical_envelope"), dict) else {}
    for f in _ENVELOPE_COHERENCE_FIELDS:
        if envelope.get(f) != record.get(f):
            return False, f"DECISION_RECORD_ENVELOPE_MISMATCH:{f}"
    return True, None


def _validate_binding_context(binding_context: dict) -> Optional[str]:
    for f in _BINDING_CONTEXT_FIELDS:
        if not binding_context.get(f):
            return f"BINDING_CONTEXT_FIELD_MISSING:{f}"
    return None


def run_and_persist_kx108_decision(
    tooling_build_state_kwargs: dict,
    binding_context: dict,
    store_dir: Optional[Path] = None,
) -> dict:
    """
    Chemin de production UNIQUE reliant une ToolingBuildState exacte,
    déjà revue, à une décision KX108 canonique persistée :

      1. valide le contexte de liaison (identités d'évidence pré-KX108)
      2. invoke run_tooling_build_pipeline EXACTEMENT UNE FOIS
      3. reçoit le CanonicalDecisionEnvelope réel (jamais fabriqué)
      4. le sérialise sans perte (canonical_envelope)
      5. le lie aux identités d'évidence exactes
      6. calcule le hash d'enregistrement de décision
      7. publie atomiquement
      8. recharge
      9. vérifie
      10. retourne la référence à l'enregistrement persisté

    N'accepte JAMAIS x108_gate/reason_code/contradictions/etc. fournis
    par l'appelant en lieu et place d'une invocation réelle. Un échec
    de persistance NE réinvoque JAMAIS KX108 (l'invocation a déjà eu
    lieu et son résultat est déjà en main au moment de l'échec).
    """
    binding_error = _validate_binding_context(binding_context)
    if binding_error:
        return {"status": "REJECTED", "reason": binding_error}

    from sigma.contracts import ToolingBuildState
    from sigma.protocols import run_tooling_build_pipeline

    state = ToolingBuildState(**tooling_build_state_kwargs)
    decision = run_tooling_build_pipeline(state)  # EXACTEMENT UNE FOIS
    envelope = dataclasses.asdict(decision)

    created_at = _now()
    record: dict = {
        "decision_record_schema_version": SCHEMA_VERSION,
        "created_at": created_at,
        **{k: binding_context[k] for k in _BINDING_CONTEXT_FIELDS},
        "decision_id": envelope.get("decision_id"),
        "trace_id": envelope.get("trace_id"),
        "domain": envelope.get("domain"),
        "x108_gate": envelope.get("x108_gate"),
        "reason_code": envelope.get("reason_code"),
        "severity": envelope.get("severity"),
        "market_verdict": envelope.get("market_verdict"),
        "contradictions": list(envelope.get("contradictions") or []),
        "unknowns": list(envelope.get("unknowns") or []),
        "risk_flags": list(envelope.get("risk_flags") or []),
        "decision_authority": DECISION_AUTHORITY,
        "canonical_envelope": envelope,
    }

    identity_seed = {k: record[k] for k in _BINDING_CONTEXT_FIELDS}
    identity_seed["canonical_envelope"] = envelope
    record["decision_record_id"] = _compute_decision_record_identity(identity_seed)
    record["decision_record_hash"] = compute_kx108_decision_record_hash(record)
    _authenticate_decision_record(record, "run_and_persist_kx108_decision")  # K1 : GuardX108 vient d'être invoqué

    store_result = store_kx108_decision_record(record, store_dir)
    reloaded = load_kx108_decision_record(record["decision_record_id"], store_dir)
    verify_ok, verify_reason = verify_kx108_decision_record_authenticity(reloaded)

    return {
        "decision_record_id": record["decision_record_id"],
        "store_result": store_result,
        "record": reloaded,
        "verify_ok": verify_ok,
        "verify_reason": verify_reason,
    }


# ── PRE-EXECUTION (phase 1) ──────────────────────────────────────────────────

def _compute_pre_decision_record_identity(seed: dict) -> str:
    """Identité CONTENU d'une décision PRE — préfixe distinct (kxpre-) de la
    décision POST (kxd-), aucune collision d'ID possible entre phases."""
    payload = json.dumps(
        {k: seed.get(k) for k in _PRE_IDENTITY_SEED_FIELDS},
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"kxpre-{digest[:32]}"


def _validate_pre_binding_context(binding_context: dict) -> Optional[str]:
    """Jeu de liaison PRE — exige approval_id (HumanApproval précède KX108_PRE
    dans l'ordre canonique) mais JAMAIS test_result_id / test_result_record_hash
    (preuves post-apply inexistantes). Fail-closed sur tout champ absent."""
    for f in _PRE_BINDING_CONTEXT_FIELDS:
        if not binding_context.get(f):
            return f"PRE_BINDING_CONTEXT_FIELD_MISSING:{f}"
    return None


def run_and_persist_kx108_pre_execution_decision(
    pre_tooling_build_state_kwargs: dict,
    pre_binding_context: dict,
    store_dir: Optional[Path] = None,
    *,
    execution_dir: Optional[Path] = None,
    pre_execution_context_dir: Optional[Path] = None,
    repo_root: Optional[Path] = None,
    derived_authority_context=None,
    rule_measurements=None,
    expected_measurement_bindings=None,
    c132_replay_store=None,
    c132_expected_policy_sha256=None,
    c132_policy_predecessors=None,
) -> dict:
    """
    Chemin de production PRE-EXECUTION — phase 1 du gate KX108 deux phases.

    Relie une ToolingBuildState PRÉ-ACTION (aucune évidence post-apply :
    aucun apply receipt, aucun TestContractResult, aucun target_post_sha256)
    à une décision KX108 canonique persistée avec decision_phase=PRE_EXECUTION.
    Ordre canonique : HumanApproval déjà validée -> KX108_PRE. Le contexte
    de liaison PORTE donc approval_id ; il ne porte jamais test_result_*.

      1. valide le contexte de liaison PRE (approval_id requis ; aucun test_result_*)
      2. invoke sigma.protocols.run_tooling_build_pipeline EXACTEMENT UNE FOIS
         (kernel souverain INCHANGÉ — c'est l'évidence qui change de phase,
          pas le moteur de décision)
      3. reçoit le CanonicalDecisionEnvelope réel (jamais fabriqué)
      4. persiste un enregistrement immuable decision_phase=PRE_EXECUTION
      5. recharge + vérifie (jamais une seconde invocation KX108 :
         la vérification porte sur les octets stockés / le hash)

    N'accepte JAMAIS x108_gate fourni par l'appelant. Aucune HumanApproval.
    Aucune mutation de cible. Aucun TestContractResult. Seul
    x108_gate == "ALLOW" autorise la progression (interprétation appelante) ;
    "HOLD"/"BLOCK" arrêtent.
    """
    binding_error = _validate_pre_binding_context(pre_binding_context)
    if binding_error:
        return {"status": "REJECTED", "classification": "REFUSED_BEFORE_KERNEL",
                "reason": binding_error, "kx108_kernel_call_count": 0,
                "native_authenticated_verdict": False, "decision_record_persisted": False}

    # Freeze the supplied C132 translation inputs before any native evaluation.
    # The receipt binds this exact JSON value in addition to the translation hash.
    pre_c132_evidence = None
    if rule_measurements:
        try:
            if not isinstance(rule_measurements, (list, tuple)) or not isinstance(expected_measurement_bindings, dict):
                raise ValueError("C132_INPUT_SHAPE")
            rows = [dataclasses.asdict(v) if dataclasses.is_dataclass(v) else v for v in rule_measurements]
            if not all(isinstance(v, dict) for v in rows):
                raise ValueError("C132_ROW_SHAPE")
            encoded = json.dumps({"measurements": rows, "bindings": expected_measurement_bindings},
                                 sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > 2 * 1024 * 1024:
                raise ValueError("C132_EVIDENCE_SIZE")
            pre_c132_evidence = json.loads(encoded)
            pipeline_inputs = json.loads(encoded)
            rule_measurements = pipeline_inputs["measurements"]
            expected_measurement_bindings = pipeline_inputs["bindings"]
        except (TypeError, ValueError, OverflowError, RecursionError):
            return {"status": "REJECTED", "classification": "REFUSED_BEFORE_KERNEL",
                    "reason": "PRE_C132_EVIDENCE_NOT_SERIALIZABLE", "kx108_kernel_call_count": 0,
                    "native_authenticated_verdict": False, "decision_record_persisted": False}

    # P0: only canonical, reloaded and verified PRE evidence is admissible.
    # No caller-provided approval flag or synthetic binding is sufficient.
    try:
        from scripts.obsidia_kx108_pre_execution_evidence_adapter_v0 import (
            translate_pre_execution_evidence_to_tooling_build_state,
        )
        verified = translate_pre_execution_evidence_to_tooling_build_state(
            batch_execution_id=pre_binding_context["batch_execution_id"],
            child_execution_id=pre_binding_context["child_execution_id"],
            approval_id=pre_binding_context["approval_id"],
            execution_dir=execution_dir,
            pre_execution_context_dir=pre_execution_context_dir,
            repo_root=repo_root,
            derived_authority_context=derived_authority_context,
            rule_measurements=rule_measurements,
            expected_measurement_bindings=expected_measurement_bindings,
        )
    except Exception as exc:
        return {
            "status": "REJECTED",
            "classification": "REFUSED_BEFORE_KERNEL",
            "reason": "PRE_EVIDENCE_VERIFICATION_UNAVAILABLE:"
                      + type(exc).__name__,
            "kx108_kernel_call_count": 0,
            "native_authenticated_verdict": False,
            "decision_record_persisted": False,
        }

    if verified.get("status") != "READY_FOR_KX108_PRE_SUBMISSION":
        return {
            "status": "REJECTED",
            "classification": "REFUSED_BEFORE_KERNEL",
            "reason": "PRE_EVIDENCE_NOT_READY:"
                      + str(verified.get("reason")),
            "kx108_kernel_call_count": 0,
            "native_authenticated_verdict": False,
            "decision_record_persisted": False,
        }

    if verified.get("pre_binding_context") != pre_binding_context:
        return {
            "status": "REJECTED",
            "classification": "REFUSED_BEFORE_KERNEL",
            "reason": "PRE_EVIDENCE_BINDING_MISMATCH",
            "kx108_kernel_call_count": 0,
            "native_authenticated_verdict": False,
            "decision_record_persisted": False,
        }

    if verified.get("pre_tooling_build_state_kwargs") != pre_tooling_build_state_kwargs:
        return {
            "status": "REJECTED",
            "classification": "REFUSED_BEFORE_KERNEL",
            "reason": "PRE_EVIDENCE_STATE_MISMATCH",
            "kx108_kernel_call_count": 0,
            "native_authenticated_verdict": False,
            "decision_record_persisted": False,
        }

    if pre_c132_evidence is not None:
        from scripts.obsidia_tooling_build_phase_contract_v2 import review_pre_definition
        E = _batch_execution_module()
        phase_review = review_pre_definition(E._load_execution(pre_binding_context["batch_execution_id"], execution_dir),
                                             pre_binding_context, pre_tooling_build_state_kwargs)
        if phase_review.get("status") != "CANDIDATE_REVIEW_READY":
            return {"status": "REJECTED", "classification": "REFUSED_BEFORE_KERNEL",
                    "reason": "PRE_PHASE_CONTRACT:" + phase_review["reason"], "kx108_kernel_call_count": 0,
                    "native_authenticated_verdict": False, "decision_record_persisted": False}

    from sigma.contracts import ToolingBuildState
    from sigma.protocols import run_tooling_build_pipeline

    state = ToolingBuildState(**pre_tooling_build_state_kwargs)
    # The host owns the durable store and policy selection. No implicit
    # creation/reset, no path selected from the measurement or PRE payload.
    c132_kwargs = {}
    if any(v is not None for v in (c132_replay_store, c132_expected_policy_sha256, c132_policy_predecessors)):
        c132_kwargs = dict(c132_replay_store=c132_replay_store,
            c132_expected_policy_sha256=c132_expected_policy_sha256,
            c132_policy_predecessors=c132_policy_predecessors)
    if pre_c132_evidence is not None:
        from scripts.obsidia_tooling_build_phase_rules_v2 import uses_phase_version, expected_observation, build_context
        if uses_phase_version(rule_measurements):
            try:
                observed = expected_observation(pre_tooling_build_state_kwargs, pre_binding_context,
                                                phase_review, phase=PRE_DECISION_PHASE)
                c132_kwargs["phase_rule_context"] = build_context(observed, rule_measurements)
            except (TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):
                return {"status":"REJECTED", "classification":"REFUSED_BEFORE_KERNEL",
                        "reason":"PRE_PHASE_RULE_CONTEXT_INVALID", "kx108_kernel_call_count":0,
                        "native_authenticated_verdict":False, "decision_record_persisted":False}
    decision = run_tooling_build_pipeline(
        state, rule_measurements=rule_measurements,
        expected_measurement_bindings=expected_measurement_bindings,
        **c132_kwargs,
    )  # EXACTEMENT UNE FOIS
    envelope = dataclasses.asdict(decision)

    record: dict = {
        "decision_record_schema_version": SCHEMA_VERSION,
        "created_at": _now(),
        "decision_phase": PRE_DECISION_PHASE,
        **{k: pre_binding_context[k] for k in _PRE_BINDING_CONTEXT_FIELDS},
        "decision_id": envelope.get("decision_id"),
        "trace_id": envelope.get("trace_id"),
        "domain": envelope.get("domain"),
        "x108_gate": envelope.get("x108_gate"),
        "reason_code": envelope.get("reason_code"),
        "severity": envelope.get("severity"),
        "market_verdict": envelope.get("market_verdict"),
        "contradictions": list(envelope.get("contradictions") or []),
        "unknowns": list(envelope.get("unknowns") or []),
        "risk_flags": list(envelope.get("risk_flags") or []),
        "decision_authority": DECISION_AUTHORITY,
        "canonical_envelope": envelope,
    }

    if pre_c132_evidence is not None:
        record["pre_c132_evidence"] = pre_c132_evidence

    identity_seed = {k: record[k] for k in _PRE_BINDING_CONTEXT_FIELDS}
    identity_seed["decision_phase"] = PRE_DECISION_PHASE
    identity_seed["canonical_envelope"] = envelope
    record["decision_record_id"] = _compute_pre_decision_record_identity(identity_seed)
    record["decision_record_hash"] = compute_kx108_decision_record_hash(record)
    _authenticate_decision_record(record, "run_and_persist_kx108_pre_execution_decision")  # K1 : GuardX108 invoqué

    store_result = store_kx108_decision_record(record, store_dir)
    reloaded = load_kx108_decision_record(record["decision_record_id"], store_dir)
    verify_ok, verify_reason = verify_kx108_decision_record_authenticity(reloaded)
    # Authenticity verification already performs structural/hash validation
    # before checking the kernel authenticator and canonical-envelope binding.
    native_authenticated_verdict = bool(verify_ok)

    return {
        "classification": "AUTHENTICATED_NATIVE_VERDICT" if native_authenticated_verdict
                          else "NATIVE_RESULT_NOT_AUTHENTICATED",
        "kx108_kernel_call_count": 1,
        "native_authenticated_verdict": native_authenticated_verdict,
        "decision_record_persisted": bool(reloaded),
        "decision_record_id": record["decision_record_id"],
        "decision_phase": PRE_DECISION_PHASE,
        "x108_gate": record["x108_gate"],
        "store_result": store_result,
        "record": reloaded,
        "verify_ok": verify_ok,
        "verify_reason": verify_reason,
    }


# ── AGENT_PRE_EXECUTION (cycle agent interne borné) ─────────────────────────

def _compute_agent_pre_decision_record_identity(seed: dict) -> str:
    """Identité CONTENU d'une décision agent — préfixe distinct (kxagent-)
    de PRE (kxpre-), POST legacy (kxd-) et POST-lié (kxpost-)."""
    payload = json.dumps(
        {k: seed.get(k) for k in _AGENT_PRE_IDENTITY_SEED_FIELDS},
        sort_keys=True,
        default=str,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"kxagent-{digest[:32]}"


def _validate_agent_pre_binding_context(binding_context: dict) -> Optional[str]:
    """Jeu de liaison agent — n'exige JAMAIS approval_id / execution_authority_hash
    / test_contract_hash : ces artefacts appartiennent au rail de remédiation.
    Fail-closed sur tout champ absent."""
    for f in _AGENT_PRE_BINDING_CONTEXT_FIELDS:
        if not binding_context.get(f):
            return f"AGENT_PRE_BINDING_CONTEXT_FIELD_MISSING:{f}"
    return None


def persist_kx108_agent_pre_execution_decision(
    decision_envelope,
    agent_pre_binding_context: dict,
    store_dir: Optional[Path] = None,
) -> dict:
    """
    Sérialise sans perte une décision KX108 DÉJÀ RENDUE sur un cycle agent,
    la lie au contexte pré-exécution figé et au digest du plan d'exécution,
    publie atomiquement, recharge et vérifie.

    Ce module ne décide RIEN : `decision_envelope` DOIT être l'objet
    CanonicalDecisionEnvelope réellement produit par sigma.guard.GuardX108
    .decide() — il est accepté comme dataclass, jamais comme dict d'appelant,
    précisément pour qu'un x108_gate ne puisse pas être fabriqué en chemin.
    L'appelant ne fournit aucun champ souverain : gate, reason_code,
    severity, contradictions, unknowns, risk_flags et l'enveloppe complète
    sont lus depuis l'objet du kernel.

    Portée : exécution INTERNE bornée. Ce chemin ne dit rien d'une actuation
    monde externe ni d'une opération irréversible.
    """
    if dataclasses.is_dataclass(decision_envelope) and not isinstance(decision_envelope, type):
        envelope = dataclasses.asdict(decision_envelope)
    else:
        return {"status": "REJECTED", "reason": "DECISION_ENVELOPE_NOT_A_KERNEL_DATACLASS"}

    binding_error = _validate_agent_pre_binding_context(agent_pre_binding_context)
    if binding_error:
        return {"status": "REJECTED", "reason": binding_error}

    if envelope.get("x108_gate") not in VALID_X108_GATES:
        return {"status": "REJECTED", "reason": "X108_GATE_INVALID"}

    record: dict = {
        "decision_record_schema_version": SCHEMA_VERSION,
        "created_at": _now(),
        "decision_phase": AGENT_PRE_DECISION_PHASE,
        **{k: agent_pre_binding_context[k] for k in _AGENT_PRE_BINDING_CONTEXT_FIELDS},
        "decision_id": envelope.get("decision_id"),
        "trace_id": envelope.get("trace_id"),
        "domain": envelope.get("domain"),
        "x108_gate": envelope.get("x108_gate"),
        "reason_code": envelope.get("reason_code"),
        "severity": envelope.get("severity"),
        "market_verdict": envelope.get("market_verdict"),
        "contradictions": list(envelope.get("contradictions") or []),
        "unknowns": list(envelope.get("unknowns") or []),
        "risk_flags": list(envelope.get("risk_flags") or []),
        "decision_authority": DECISION_AUTHORITY,
        "canonical_envelope": envelope,
    }

    identity_seed = {k: record[k] for k in _AGENT_PRE_BINDING_CONTEXT_FIELDS}
    identity_seed["decision_phase"] = AGENT_PRE_DECISION_PHASE
    identity_seed["canonical_envelope"] = envelope
    record["decision_record_id"] = _compute_agent_pre_decision_record_identity(identity_seed)
    record["decision_record_hash"] = compute_kx108_decision_record_hash(record)

    store_result = store_kx108_decision_record(record, store_dir)
    reloaded = load_kx108_decision_record(record["decision_record_id"], store_dir)
    verify_ok, verify_reason = verify_kx108_decision_record(reloaded)

    return {
        "decision_record_id": record["decision_record_id"],
        "decision_phase": AGENT_PRE_DECISION_PHASE,
        "x108_gate": record["x108_gate"],
        "store_result": store_result,
        "record": reloaded,
        "verify_ok": verify_ok,
        "verify_reason": verify_reason,
    }


# ── G1/G2 — WORLD_ACTION_PRE, preuve seule ; PAS d'autorisation externe ───

def _compute_world_action_pre_decision_record_identity(seed: dict) -> str:
    payload = json.dumps(
        {k: seed.get(k) for k in _WORLD_ACTION_PRE_IDENTITY_SEED_FIELDS},
        sort_keys=True,
        default=str,
    )
    return f"kxworld-{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:32]}"


def _validate_world_action_pre_binding_context(binding_context: dict) -> Optional[str]:
    if not isinstance(binding_context, dict):
        return "WORLD_ACTION_PRE_BINDING_CONTEXT_INVALID"
    for field in _WORLD_ACTION_PRE_BINDING_CONTEXT_FIELDS:
        if not binding_context.get(field):
            return f"WORLD_ACTION_PRE_BINDING_CONTEXT_FIELD_MISSING:{field}"
    return None


def persist_kx108_world_action_pre_execution_decision(
    decision_envelope,
    world_action_pre_binding_context: dict,
    store_dir: Optional[Path] = None,
) -> dict:
    """Portage additif V01 C1 / G1-G2 : journal d'évidence, sans droit d'ACT.

    Une dataclass peut être fabriquée par un appelant : sa présence n'atteste
    donc PAS une invocation de GuardX108. Aucun HMAC de producteur K1 n'est
    posé et le rail reste inéligible aux tickets, même si x108_gate == ALLOW.
    """
    if not dataclasses.is_dataclass(decision_envelope) or isinstance(decision_envelope, type):
        return {"status": "REJECTED", "reason": "DECISION_ENVELOPE_NOT_A_KERNEL_DATACLASS"}
    try:
        # L'identité doit comparer exactement la représentation stockée
        # (tuple -> liste JSON), y compris lors d'un rejeu idempotent.
        envelope = json.loads(json.dumps(dataclasses.asdict(decision_envelope), ensure_ascii=False))
    except (TypeError, ValueError):
        return {"status": "REJECTED", "reason": "DECISION_ENVELOPE_NOT_JSON_CANONICAL"}

    error = _validate_world_action_pre_binding_context(world_action_pre_binding_context)
    if error:
        return {"status": "REJECTED", "reason": error}
    if envelope.get("x108_gate") not in VALID_X108_GATES:
        return {"status": "REJECTED", "reason": "X108_GATE_INVALID"}

    record = {
        "decision_record_schema_version": SCHEMA_VERSION,
        "created_at": _now(),
        "decision_phase": WORLD_ACTION_PRE_DECISION_PHASE,
        **{
            field: world_action_pre_binding_context[field]
            for field in _WORLD_ACTION_PRE_BINDING_CONTEXT_FIELDS
        },
        "decision_id": envelope.get("decision_id"),
        "trace_id": envelope.get("trace_id"),
        "domain": envelope.get("domain"),
        "x108_gate": envelope.get("x108_gate"),
        "reason_code": envelope.get("reason_code"),
        "severity": envelope.get("severity"),
        "market_verdict": envelope.get("market_verdict"),
        "contradictions": list(envelope.get("contradictions") or []),
        "unknowns": list(envelope.get("unknowns") or []),
        "risk_flags": list(envelope.get("risk_flags") or []),
        "decision_authority": DECISION_AUTHORITY,
        "canonical_envelope": envelope,
    }
    seed = {field: record[field] for field in _WORLD_ACTION_PRE_BINDING_CONTEXT_FIELDS}
    seed["decision_phase"] = WORLD_ACTION_PRE_DECISION_PHASE
    seed["canonical_envelope"] = envelope
    record["decision_record_id"] = _compute_world_action_pre_decision_record_identity(seed)
    record["decision_record_hash"] = compute_kx108_decision_record_hash(record)

    result = store_kx108_decision_record(record, store_dir)
    if result.get("status") == STATUS_IMMUTABILITY_VIOLATION:
        # La même identité d'action peut être réexaminée plus tard : seule
        # created_at change alors. Réutiliser l'évidence déjà publiée après
        # vérification, jamais réécrire le record append-only.
        prior = load_kx108_decision_record(record["decision_record_id"], store_dir)
        prior_ok, _ = verify_kx108_decision_record(prior)
        same_action = prior_ok and all(
            prior.get(field) == record.get(field)
            for field in _WORLD_ACTION_PRE_RECORD_BOUND_FIELDS
            if field != "created_at"
        )
        if same_action:
            result = {
                "status": STATUS_IDEMPOTENT_EXISTING_IDENTICAL,
                "decision_record_id": record["decision_record_id"],
            }
        else:
            return {
                "status": "REJECTED",
                "reason": STATUS_IMMUTABILITY_VIOLATION,
                "execution_authorized": False,
            }
    if result.get("status") not in (STATUS_STORED, STATUS_IDEMPOTENT_EXISTING_IDENTICAL):
        return {"status": "REJECTED", "reason": result.get("status"), "execution_authorized": False}
    reloaded = load_kx108_decision_record(record["decision_record_id"], store_dir)
    verify_ok, verify_reason = verify_kx108_decision_record(reloaded)
    if not verify_ok:
        return {"status": "REJECTED", "reason": verify_reason, "execution_authorized": False}
    return {
        "status": "EVIDENCE_ONLY",
        "decision_record_id": record["decision_record_id"],
        "decision_phase": WORLD_ACTION_PRE_DECISION_PHASE,
        "x108_gate": record["x108_gate"],
        "store_result": result,
        "record": reloaded,
        "verify_ok": verify_ok,
        "verify_reason": verify_reason,
        "execution_authorized": False,
    }


# ── POST-EXECUTION lié à PRE (phase 2, D1) ──────────────────────────────────

def _compute_post_pre_linked_decision_record_identity(seed: dict) -> str:
    """Identité CONTENU d'une décision POST liée — préfixe distinct (kxpost-)
    des décisions PRE (kxpre-) et POST legacy (kxd-). Si le seed porte les
    champs d'évidence scellée C2, ils entrent dans l'identité (jamais pour
    un POST-lié D1 historique sans évidence scellée)."""
    fields = _POST_PRE_LINKED_IDENTITY_SEED_FIELDS
    if seed.get("sealed_apply_receipt_id"):
        fields = _POST_PRE_LINKED_SEALED_IDENTITY_SEED_FIELDS
    payload = json.dumps(
        {k: seed.get(k) for k in fields},
        sort_keys=True,
    )
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"kxpost-{digest[:32]}"


def _batch_execution_module():
    import sys as _sys
    _scripts = str(Path(__file__).resolve().parent)
    if _scripts not in _sys.path:
        _sys.path.insert(0, _scripts)
    import obsidia_batch_execution as _mod
    return _mod


def run_and_persist_kx108_post_execution_decision(
    tooling_build_state_kwargs: dict,
    binding_context: dict,
    kx108_pre_decision_record_id: str,
    execution_dir: Optional[Path] = None,
    pre_decision_store_dir: Optional[Path] = None,
    post_decision_store_dir: Optional[Path] = None,
    sealed_evidence_link: Optional[dict] = None,
    *, qualification=None, rule_measurements=None, expected_measurement_bindings=None,
    c132_replay_store=None, c132_expected_policy_sha256=None,
    c132_policy_predecessors=None, phase_result_dir: Optional[Path] = None,
) -> dict:
    """
    Chemin de production POST-EXECUTION lié à la décision KX108_PRE exacte (D1).

    AVANT toute invocation du kernel KX108_POST, prouve :
      1. binding_context POST complet (_validate_binding_context)
      2. record PRE chargé canoniquement par id + verify_kx108_decision_record OK
      3. decision_phase_of(pre) == PRE_EXECUTION
      4. pre.x108_gate == ALLOW
      5. pre.approval_id == binding_context.approval_id
      6. ExecutionEnvelope canonique chargée + integrity_verified
      7. current_eah = compute_execution_authority_hash(envelope) == envelope.execution_authority_hash
      8. pre.execution_authority_hash == current_eah
      9. binding_context.execution_authority_hash == current_eah
    Tout échec -> {"status": "REJECTED", ..., "kx108_kernel_call_count": 0} ;
    le kernel KX108_POST n'est PAS invoqué.

    Le hash du record PRE est dérivé du record RECHARGÉ (jamais fourni par
    l'appelant) et persisté avec l'id dans l'enregistrement POST lié.

    Aucune écriture de cible. Aucun rollback. Aucune closure.
    """
    binding_error = _validate_binding_context(binding_context)
    if binding_error:
        return {"status": "REJECTED", "reason": binding_error, "kx108_kernel_call_count": 0}

    sealed_link: Optional[dict] = None
    if sealed_evidence_link is not None:
        if not isinstance(sealed_evidence_link, dict) or not all(
            isinstance(sealed_evidence_link.get(k), str) and sealed_evidence_link.get(k)
            for k in _POST_SEALED_EVIDENCE_LINK_FIELDS
        ):
            return {"status": "REJECTED", "reason": "SEALED_EVIDENCE_LINK_INCOMPLETE",
                    "kx108_kernel_call_count": 0}
        sealed_link = {k: sealed_evidence_link[k] for k in _POST_SEALED_EVIDENCE_LINK_FIELDS}

    if not (isinstance(kx108_pre_decision_record_id, str) and kx108_pre_decision_record_id.strip()):
        return {"status": "REJECTED", "reason": "KX108_PRE_DECISION_RECORD_ID_MISSING",
                "kx108_kernel_call_count": 0}
    kx108_pre_decision_record_id = kx108_pre_decision_record_id.strip()

    # --- PRE record : chargé + vérifié canoniquement ---
    pre = load_kx108_decision_record(kx108_pre_decision_record_id, pre_decision_store_dir)
    if pre is None:
        return {"status": "REJECTED", "reason": "KX108_PRE_DECISION_NOT_FOUND",
                "kx108_kernel_call_count": 0}
    ok_pre, reason_pre = verify_kx108_decision_record_authenticity(pre)
    if not ok_pre:
        return {"status": "REJECTED", "reason": f"KX108_PRE_DECISION_INVALID:{reason_pre}",
                "kx108_kernel_call_count": 0}
    if decision_phase_of(pre) != PRE_DECISION_PHASE:
        return {"status": "REJECTED", "reason": "KX108_PRE_DECISION_NOT_PRE_EXECUTION_PHASE",
                "kx108_kernel_call_count": 0}
    if pre.get("x108_gate") != "ALLOW":
        return {"status": "REJECTED", "reason": "KX108_PRE_GATE_NOT_ALLOW",
                "pre_x108_gate": pre.get("x108_gate"), "kx108_kernel_call_count": 0}
    if pre.get("approval_id") != binding_context.get("approval_id"):
        return {"status": "REJECTED", "reason": "KX108_PRE_APPROVAL_ID_MISMATCH",
                "kx108_kernel_call_count": 0}

    # --- ExecutionEnvelope canonique + EAH recalculé MAINTENANT ---
    E = _batch_execution_module()
    envelope = E._load_execution(binding_context.get("batch_execution_id"), execution_dir)
    if envelope is None:
        return {"status": "REJECTED", "reason": "EXECUTION_ENVELOPE_NOT_FOUND",
                "kx108_kernel_call_count": 0}
    if not envelope.get("integrity_verified"):
        return {"status": "REJECTED", "reason": "EXECUTION_ENVELOPE_INTEGRITY_NOT_VERIFIED",
                "kx108_kernel_call_count": 0}
    current_eah = E.compute_execution_authority_hash(envelope)
    if current_eah != envelope.get("execution_authority_hash"):
        return {"status": "REJECTED", "reason": "EXECUTION_AUTHORITY_HASH_DRIFT",
                "kx108_kernel_call_count": 0}
    if pre.get("execution_authority_hash") != current_eah:
        return {"status": "REJECTED", "reason": "KX108_PRE_EXECUTION_AUTHORITY_HASH_MISMATCH",
                "kx108_kernel_call_count": 0}
    if binding_context.get("execution_authority_hash") != current_eah:
        return {"status": "REJECTED", "reason": "POST_BINDING_EXECUTION_AUTHORITY_HASH_MISMATCH",
                "kx108_kernel_call_count": 0}

    # Bind the same PRE action and test obligation, not just its envelope.
    for field, reason in (
        ("batch_execution_id", "KX108_PRE_BATCH_ID_MISMATCH"),
        ("child_execution_id", "KX108_PRE_CHILD_ID_MISMATCH"),
        ("test_contract_hash", "KX108_PRE_TEST_CONTRACT_HASH_MISMATCH"),
    ):
        if pre.get(field) != binding_context.get(field):
            return {"status": "REJECTED", "reason": reason,
                    "kx108_kernel_call_count": 0}
    if envelope.get("test_contract_hash") != binding_context.get("test_contract_hash"):
        return {"status": "REJECTED", "reason": "POST_BINDING_TEST_CONTRACT_HASH_MISMATCH",
                "kx108_kernel_call_count": 0}

    # Hash PRE dérivé du record RECHARGÉ — jamais de l'appelant.
    kx108_pre_decision_record_hash = pre["decision_record_hash"]

    # --- Kernel KX108_POST : EXACTEMENT UNE FOIS ---
    from sigma.contracts import ToolingBuildState
    from sigma.protocols import run_tooling_build_pipeline

    # Detached experiment: require a verified phase-specific profile before forwarding evidence.
    from s34_qualification_profile import ACTIVE
    from post_profile import PostQualification
    if not isinstance(qualification, PostQualification) or ACTIVE.get() is not qualification:
        return {"status":"REJECTED","reason":"POST_LAB_PROFILE_REQUIRED","kx108_kernel_call_count":0}
    try:
        _, expected_state, _, expected_binding = qualification.inputs()
        if (expected_state != tooling_build_state_kwargs or expected_binding != binding_context
                or qualification.pre_id != kx108_pre_decision_record_id
                or qualification.pre_dir.resolve() != Path(pre_decision_store_dir).resolve()
                or Path(execution_dir).resolve() != Path(qualification.kw['execution_dir']).resolve()
                or not Path(post_decision_store_dir).resolve().is_relative_to(qualification.lab_root)
                or sealed_link != getattr(qualification, "link", None)):
            raise ValueError('POST_BINDING')
    except (ValueError,TypeError,KeyError,OSError,AttributeError,StopIteration):
        return {"status":"REJECTED","reason":"POST_LAB_EVIDENCE_INVALID","kx108_kernel_call_count":0}
    state = ToolingBuildState(**tooling_build_state_kwargs)
    if qualification is not None:  # S34 : détachement de laboratoire, sans autorité ; alimente les paramètres C132 natifs
        c132_replay_store = qualification.replay_store
        c132_expected_policy_sha256 = qualification.pin
        c132_policy_predecessors = qualification.predecessors
    # Optional evidence transport only: the native Guard retains all authority.
    # No detached qualification profile, no default trust root or replay store.
    evidence = (rule_measurements, expected_measurement_bindings,
                c132_replay_store, c132_expected_policy_sha256, c132_policy_predecessors)
    if all(value is None for value in evidence):
        decision = run_tooling_build_pipeline(state)  # EXACTEMENT UNE FOIS
    else:
        if (not isinstance(rule_measurements, (list, tuple)) or not rule_measurements
                or not isinstance(expected_measurement_bindings, dict)
                or expected_measurement_bindings.get("batch_execution_id") != binding_context["batch_execution_id"]
                or c132_replay_store is None
                or not isinstance(c132_expected_policy_sha256, str)
                or not re.fullmatch(r"[0-9a-f]{64}", c132_expected_policy_sha256)
                or not isinstance(c132_policy_predecessors, (list, tuple))):
            return {"status": "REJECTED", "reason": "POST_C132_CONTEXT_INCOMPLETE_OR_MISMATCHED",
                    "kx108_kernel_call_count": 0}
        from scripts.obsidia_tooling_build_phase_contract_v2 import review_measured_post
        phase_review = review_measured_post(envelope, binding_context, pre,
                                             tooling_build_state_kwargs, phase_result_dir)
        if phase_review.get("structural_valid") is not True:
            return {"status": "REJECTED", "reason": "POST_PHASE_CONTRACT:" + phase_review["reason"],
                    "kx108_kernel_call_count": 0}
        from scripts.obsidia_tooling_build_phase_rules_v2 import uses_phase_version, expected_observation, build_context
        phase_kwargs = {}
        if uses_phase_version(rule_measurements):
            try:
                from scripts.obsidia_tooling_build_phase_rules_v2 import freeze_lot
                rule_measurements = freeze_lot(rule_measurements)
                observed = expected_observation(tooling_build_state_kwargs, binding_context,
                                                phase_review, phase=POST_DECISION_PHASE,
                                                pre=pre, sealed_link=sealed_link)
                phase_kwargs["phase_rule_context"] = build_context(observed, rule_measurements)
            except (TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):
                return {"status":"REJECTED", "reason":"POST_PHASE_RULE_CONTEXT_INVALID",
                        "kx108_kernel_call_count":0}
        decision = run_tooling_build_pipeline(
            state, rule_measurements=rule_measurements,
            expected_measurement_bindings=expected_measurement_bindings,
            c132_replay_store=c132_replay_store,
            c132_expected_policy_sha256=c132_expected_policy_sha256,
            c132_policy_predecessors=c132_policy_predecessors,
            **phase_kwargs,
        )  # EXACTEMENT UNE FOIS
    envelope_dec = dataclasses.asdict(decision)

    record: dict = {
        "decision_record_schema_version": SCHEMA_VERSION,
        "created_at": _now(),
        "decision_phase": POST_DECISION_PHASE,
        **{k: binding_context[k] for k in _BINDING_CONTEXT_FIELDS},
        "kx108_pre_decision_record_id": kx108_pre_decision_record_id,
        "kx108_pre_decision_record_hash": kx108_pre_decision_record_hash,
        "decision_id": envelope_dec.get("decision_id"),
        "trace_id": envelope_dec.get("trace_id"),
        "domain": envelope_dec.get("domain"),
        "x108_gate": envelope_dec.get("x108_gate"),
        "reason_code": envelope_dec.get("reason_code"),
        "severity": envelope_dec.get("severity"),
        "market_verdict": envelope_dec.get("market_verdict"),
        "contradictions": list(envelope_dec.get("contradictions") or []),
        "unknowns": list(envelope_dec.get("unknowns") or []),
        "risk_flags": list(envelope_dec.get("risk_flags") or []),
        "decision_authority": DECISION_AUTHORITY,
        "canonical_envelope": envelope_dec,
    }
    if sealed_link is not None:
        record.update(sealed_link)

    identity_seed = {k: record[k] for k in _BINDING_CONTEXT_FIELDS}
    identity_seed["kx108_pre_decision_record_id"] = kx108_pre_decision_record_id
    identity_seed["kx108_pre_decision_record_hash"] = kx108_pre_decision_record_hash
    identity_seed["decision_phase"] = POST_DECISION_PHASE
    identity_seed["canonical_envelope"] = envelope_dec
    if sealed_link is not None:
        identity_seed.update(sealed_link)
    record["decision_record_id"] = _compute_post_pre_linked_decision_record_identity(identity_seed)
    record["decision_record_hash"] = compute_kx108_decision_record_hash(record)
    _authenticate_decision_record(record, "run_and_persist_kx108_post_execution_decision")

    store_result = store_kx108_decision_record(record, post_decision_store_dir)
    reloaded = load_kx108_decision_record(record["decision_record_id"], post_decision_store_dir)
    verify_ok, verify_reason = verify_kx108_decision_record_authenticity(reloaded)

    return {
        "status": "STORED" if verify_ok else "VERIFY_FAILED",
        "decision_record_id": record["decision_record_id"],
        "decision_phase": POST_DECISION_PHASE,
        "x108_gate": record["x108_gate"],
        "kx108_pre_decision_record_id": kx108_pre_decision_record_id,
        "kx108_pre_decision_record_hash": kx108_pre_decision_record_hash,
        "execution_authority_hash": current_eah,
        "store_result": store_result,
        "record": reloaded,
        "verify_ok": verify_ok,
        "verify_reason": verify_reason,
        "kx108_kernel_call_count": 1,
    }
