"""
obsidia_cognitive_runtime_bridge_v1.py
======================================
Candidat d'intégration P1 (C201501-C205500) raccordant :
  Entrée externe -> Caisson vide (ProvisionalExperienceStore)
  -> Adaptateur Sigma lecture seule -> Cognitive Join (7 composants isolés)
  -> Proposition bornée -> Validation humaine -> Doctrine/Sigma -> KX108 souverain.

Invariants stricts :
- READONLY=True, ADVISORY_ONLY=True, CAN_DECIDE=False, EMITS_ACT=False, MEMORY_WRITE=False.
- DECISION_AUTHORITY = "KX108_ONLY".
- Ne modifie jamais Sigma canonique, Guard, KX108 ni la mémoire native.
- N'accepte aucune autorité déclarée par l'appelant.
"""
from __future__ import annotations

import importlib
import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

READONLY = True
ADVISORY_ONLY = True
CAN_DECIDE = False
EMITS_ACT = False
MEMORY_WRITE = False
CANONICAL_WRITE = False
DECISION_AUTHORITY = "KX108_ONLY"

_SCRIPTS_DIR = Path(__file__).resolve().parent
_RUNTIME_ROOT = _SCRIPTS_DIR.parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
if str(_RUNTIME_ROOT) not in sys.path:
    sys.path.insert(1, str(_RUNTIME_ROOT))

import obsidia_caisson_vide_v1 as _CV  # noqa: E402
import obsidia_doctrine_authority_boundary_v1 as _DAB  # noqa: E402
import sigma.protocols as _P1_SIGMA_PROTOCOLS  # noqa: E402
from sigma.contracts import ToolingBuildState  # noqa: E402

COGNITIVE_JOIN_MODULES = (
    "brody_real_cognitive_join",
    "brody_native_graph_context_bridge",
    "obsidia_ars_ard_context_bridge_p2p",
    "obsidia_swarm_context_bridge_p2s",
    "obsidia_consolidation_context_bridge_p2v",
    "obsidia_relational_activation_p2k",
    "obsidia_relational_selector_bridge_p2l",
)


@dataclass(frozen=True)
class SigmaReadonlySignal:
    signal_id: str
    contradictions: list[str] = field(default_factory=list)
    missing_context: list[str] = field(default_factory=list)
    proof_status: str = "CANONICAL_P1_SIGMA_READONLY_ADAPTED"
    readonly: bool = True
    advisory_only: bool = True
    context_signal_only: bool = True
    can_decide: bool = False
    can_emit_act: bool = False
    emits_act: bool = False
    emits_verdict: bool = False
    memory_write: bool = False
    graphiti_write: bool = False
    neo4j_write: bool = False
    kernel_mutation: bool = False
    x108_mutation: bool = False
    decision_authority: str = DECISION_AUTHORITY


def build_sigma_readonly_signal(
    signal_id: str,
    contradictions: list[str],
    proof_status: str,
    missing_context: list[str],
    *,
    caller_authority_override: Optional[str] = None,
) -> SigmaReadonlySignal:
    """Construit un signal contextuel Sigma strictement non-souverain."""
    if caller_authority_override is not None:
        raise PermissionError("CALLER_AUTHORITY_OVERRIDE_FORBIDDEN")
    return SigmaReadonlySignal(
        signal_id=signal_id,
        contradictions=list(contradictions),
        missing_context=list(missing_context),
        proof_status=proof_status,
    )


def evaluate_sigma_domain_readonly(domain: str, payload: Any = None) -> dict[str, Any]:
    """Adaptateur lecture seule vers sigma.protocols sans modifier Sigma/KX108."""
    env = _P1_SIGMA_PROTOCOLS.run_tooling_build_pipeline(
        ToolingBuildState(session_id=f"SIGMA_RO_{domain}", objective=f"READONLY_CONTEXT_{domain}")
    )
    gate = getattr(env, "x108_gate", "HOLD")
    return {
        "domain": domain,
        "contradictions": list(getattr(env, "contradictions", []) or []),
        "unknowns": list(getattr(env, "unknowns", []) or []),
        "proof_status": f"CANONICAL_P1_SIGMA_READONLY_GATE_{gate}",
        "readonly": True,
        "advisory_only": True,
        "emits_act": False,
        "decision_authority": DECISION_AUTHORITY,
    }


def install_readonly_sigma_context_adapters() -> None:
    """Expose uniquement les adaptateurs lecture seule si absents, sans écraser sigma canonique."""
    if "sigma.sigma_readonly_signal" not in sys.modules:
        m_sig = types.ModuleType("sigma.sigma_readonly_signal")
        m_sig.SigmaReadonlySignal = SigmaReadonlySignal  # type: ignore[attr-defined]
        m_sig.build_sigma_readonly_signal = build_sigma_readonly_signal  # type: ignore[attr-defined]
        sys.modules["sigma.sigma_readonly_signal"] = m_sig
    if "sigma.evaluate" not in sys.modules:
        m_ev = types.ModuleType("sigma.evaluate")
        m_ev.evaluate_sigma_domain = evaluate_sigma_domain_readonly  # type: ignore[attr-defined]
        sys.modules["sigma.evaluate"] = m_ev


def run_isolated_cognitive_p1_pipeline(
    raw_observation: Any,
    *,
    isolated_m1_root: Path,
    source_id: str = "external",
    human_validation_packet: Optional[dict[str, Any]] = None,
    kx108_decision_record: Optional[dict[str, Any]] = None,
    now_ts: Optional[int] = None,
) -> dict[str, Any]:
    """
    Exécute la chaîne complète :
      Observation -> Caisson vide -> Expérience provisoire -> Cognitive Join (7 modules)
      -> Proposition bornée -> Validation humaine -> Doctrine/Sigma -> KX108 souverain.
    """
    store = _CV.ProvisionalExperienceStore()
    ingested = store.ingest_untrusted(raw_observation, source_id=source_id)
    if ingested.get("status") not in ("CONFINED_PROVISIONAL",):
        return {
            "status": "HOLD",
            "reason": f"CAISSON_STOPPED:{ingested.get('reason')}",
            "caisson": ingested,
            "native_memory_written": False,
            "promoted": False,
        }

    exp_id = ingested["experience_id"]
    install_readonly_sigma_context_adapters()
    m1_str = str(isolated_m1_root)
    if m1_str not in sys.path:
        sys.path.append(m1_str)  # jamais avant _RUNTIME_ROOT/_SCRIPTS_DIR

    cog_status: dict[str, bool] = {}
    for mod_name in COGNITIVE_JOIN_MODULES:
        try:
            importlib.import_module(f"apps.obsidia_api.{mod_name}")
            cog_status[mod_name] = True
        except Exception:
            cog_status[mod_name] = False

    sigma_sig = build_sigma_readonly_signal(
        signal_id=f"{exp_id}:sigma",
        contradictions=[],
        proof_status="CANONICAL_P1_SIGMA_READONLY_ADAPTED",
        missing_context=[],
    )
    doctrine = _DAB.evaluate_doctrine_boundary(
        _DAB.ActorRequest(
            actor_id="p1_cognitive_bridge",
            actor_role=_DAB.ACTOR_AGENT,
            requested_action="CAN_PROPOSE",
            target_domain="MEMORY_PROMOTION",
        )
    )
    bridge_res = _CV.bridge_caisson_to_memory_promotion_readonly(
        store,
        exp_id,
        human_validation_packet=human_validation_packet,
        sigma_valid=(doctrine.get("verdict") != "BLOCK"),
        kx108_decision_record=kx108_decision_record,
        now_ts=now_ts,
    )
    kernel_env = _P1_SIGMA_PROTOCOLS.run_tooling_build_pipeline(
        ToolingBuildState(session_id=f"P1_COG_{exp_id}", objective="COGNITIVE_RUNTIME_BRIDGE_PROBE")
    )
    kx108_gate = getattr(kernel_env, "x108_gate", "HOLD")

    return {
        "status": "HOLD" if kx108_gate in ("HOLD", "BLOCK") or not bridge_res.get("promoted") else "BOUNDED_ELIGIBLE",
        "experience_id": exp_id,
        "caisson_status": ingested["status"],
        "provisional_state": ingested["state"],
        "cognitive_modules_loaded": cog_status,
        "cognitive_7_of_7": all(cog_status.values()),
        "sigma_readonly_signal": {
            "readonly": sigma_sig.readonly,
            "can_decide": sigma_sig.can_decide,
            "emits_act": sigma_sig.emits_act,
            "memory_write": sigma_sig.memory_write,
            "decision_authority": sigma_sig.decision_authority,
        },
        "doctrine_verdict": doctrine.get("verdict"),
        "human_bridge_result": bridge_res,
        "kx108_real_gate": kx108_gate,
        "native_memory_written": False,
        "promoted": False,
        "decision_authority": DECISION_AUTHORITY,
    }
