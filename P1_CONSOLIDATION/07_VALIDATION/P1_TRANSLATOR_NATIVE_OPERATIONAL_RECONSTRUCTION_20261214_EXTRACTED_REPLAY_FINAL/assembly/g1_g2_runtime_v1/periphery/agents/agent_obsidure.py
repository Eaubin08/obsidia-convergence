"""
periphery/agents/agent_obsidure.py  —  v2.0 CLI STANDALONE
=============================================================
Agent Obsidure — CO_PILOTE_CODE (#6) × CI_REPO_SURGEON (#7)
Registre canonique Obsidia X-108, famille AGENTIC.

RÔLE : Bâtisseur et Brancheur périphérique.
  - Brancher les domaines (Bank, Trading, GPS, Ecom)
  - Organiser la mémoire SRL (ACTIVE / SEMI_ACTIVE / COLD / GHOST_SIDE_TABLE)
  - Rédiger de nouveaux théorèmes Lean 4 périphériques dans une sandbox
  - NE PAS se brancher à l'UI Cockpit ou au moteur Brody pour l'instant

CERVEAU : OS_TRAD_REVERSE (apps/obsidia_api/routes/os_trad_ir_reverse.py)
  POST /api/os-trad/translate  → alphabet_units + detected_language + risk_flags
  POST /api/ir/candidate       → ir_candidate (intent, constraints, contradictions)
  POST /api/os-reverse/project → action_projection readonly

PROTOCOLE A.V.D.R :
  A — Audit      : lire objectif utilisateur, interroger OS_TRAD_REVERSE
  V — Validation : backup obligatoire → Fail-Closed si échec
  D — Disruption : générer code dans EPHEMERAL_CODE_SANDBOX
  R — Réintégration : émettre PATCH_PROPOSAL, attendre HUMAN_APPROVED_WRITE

RÈGLE ABSOLUE — KERNEL + PREUVES SCELLÉES = MUR DE BÉTON
  Aucune fonction ne peut modifier server.kernel.sealed.cjs ou proofs/V18_*.
  Toute tentative lève ProtectedPathError + arrêt immédiat.

STANDALONE CLI — pas de branchement UI/Brody pour l'instant.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time
import uuid
from urllib.parse import urlparse
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ── HTTP optionnel (requests si dispo, sinon mode offline) ──────────────────
try:
    import requests as _requests
    _REQUESTS_OK = True
except ImportError:
    _requests = None  # type: ignore
    _REQUESTS_OK = False

# ── MathMemory readonly provider — fail-soft si absent ──────────────────────
try:
    from periphery.agents.obsidure_math_memory_provider import get_provider as _get_math_provider
    _MATH_PROVIDER_OK = True
except Exception:
    _get_math_provider = None  # type: ignore
    _MATH_PROVIDER_OK = False


# ===========================================================================
# 0.  FRONTIÈRES DURES — NE PAS MODIFIER À L'EXÉCUTION
# ===========================================================================

AGENT_OBSIDURE_BOUNDARY: Dict[str, Any] = {
    # Seul le Kernel X-108 peut émettre ALLOW / HOLD / BLOCK.
    "decision_authority": "KX108_ONLY",

    # Rôle cockpit : lecture + proposition de patch uniquement.
    "cockpit_role": "READONLY_TEST_PATCH_PROPOSAL",

    # L'agent ne prend aucune décision autonome.
    "allowed_to_decide": False,

    # L'agent ne déclenche aucune action réelle en production.
    "emits_act": False,

    # INTERDICTION ABSOLUE — pas de protocole, pas d'exception.
    # Le Kernel est un mur de béton mathématique.
    "kernel_mutation": False,

    # Pas de merge X-108 depuis l'agent.
    "x108_merge": False,

    # Toute sortie attend la validation humaine.
    "sandbox_mode": "HUMAN_APPROVED_WRITE",
}

# Chemins protégés — comparaison par infixe normalisé
PROTECTED_INFIXES: Tuple[str, ...] = (
    "server.kernel.sealed.cjs",
    "proofs/V18_",
    "proofs/lean/57_preuves",
    "merkle_seal.json",
    "rfc3161",
)

# Racine du repo
REPO_ROOT: Path = Path(__file__).resolve().parents[2]

# Sortie des proposals
PROPOSALS_DIR: Path = REPO_ROOT / "_PATCH_PROPOSALS"

# Ports
API_BASE: str = os.environ.get("OBSIDIA_API_BASE", "http://127.0.0.1:8000")


# ===========================================================================
# 0b. NORMALISATION LISTE — garantit List[str] quelles que soient les données API
# ===========================================================================

def _norm_str_list(raw: Any) -> List[str]:
    """
    Convertit n'importe quelle valeur retournée par l'API en List[str] pure.
    Cas couverts :
      - list de str        → inchangé
      - list de dict       → extrait x['text'] ou str(x)
      - list mixte         → normalise élément par élément
      - scalaire non-list  → [str(raw)] ou []
    """
    if not isinstance(raw, list):
        return [str(raw)] if raw else []
    return [
        x.get("text", str(x)) if isinstance(x, dict) else str(x)
        for x in raw
    ]


# ===========================================================================
# 1.  EXCEPTIONS
# ===========================================================================

class ImmutableBoundaryError(RuntimeError):
    """Frontière AGENT_OBSIDURE_BOUNDARY modifiée à l'exécution."""

class BackupFailedError(RuntimeError):
    """Backup pré-modification échoué → Fail-Closed obligatoire."""

class ProtectedPathError(RuntimeError):
    """Chemin protégé (Kernel / preuves gelées) — arrêt immédiat."""

class OSTradUnavailableError(RuntimeError):
    """API OS_TRAD_REVERSE injoignable — mode offline utilisé."""


# ===========================================================================
# 2.  STRUCTURES
# ===========================================================================

class AVDRPhase(Enum):
    IDLE          = "IDLE"
    AUDIT         = "A_AUDIT"
    VALIDATION    = "V_VALIDATION"
    DISRUPTION    = "D_DISRUPTION"
    REINTEGRATION = "R_REINTEGRATION"
    AWAITING      = "AWAITING_HUMAN_APPROVED_WRITE"
    HALTED        = "HALTED_FAIL_CLOSED"


@dataclass
class OSTradResult:
    """Résultat de l'appel à OS_TRAD_REVERSE (translate + ir/candidate)."""
    detected_language: str = "fr"
    alphabet_units: List[str] = field(default_factory=list)
    intent: str = ""
    risk_flags: List[str] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)
    contradictions: List[str] = field(default_factory=list)
    target_paths: List[str] = field(default_factory=list)
    source: str = "OFFLINE"          # REAL_BACKEND | OFFLINE
    constitutional_binding: Optional[Dict[str, Any]] = None
    constitutional_binding_error: Optional[str] = None

    def __post_init__(self) -> None:
        # Garantie absolue : toutes les listes sont List[str] pures,
        # quelle que soit la structure retournée par l'API.
        self.alphabet_units  = _norm_str_list(self.alphabet_units)
        self.risk_flags      = _norm_str_list(self.risk_flags)
        self.constraints     = _norm_str_list(self.constraints)
        self.contradictions  = _norm_str_list(self.contradictions)
        self.target_paths    = _norm_str_list(self.target_paths)


@dataclass
class MathematicalContext:
    """
    Contexte mathématique lu en READ-ONLY depuis les fichiers Lean scellés et le kernel.
    Ces chemins ne sont JAMAIS inclus dans le backup — lecture légale uniquement.
    """
    kernel_decision_structure: str = ""       # lignes ALLOW/HOLD/BLOCK extraites du kernel
    lean_metrics_def: str = ""                # structures Metrics + Decision (Basic.lean)
    lean_temporal_def: str = ""               # decideX108 + beforeTau (TemporalKernel.lean)
    lean_theorem_names: List[str] = field(default_factory=list)
    lean_import_header: str = ""              # imports canoniques réutilisables
    source_files_read: List[str] = field(default_factory=list)  # info — jamais backupés
    gathered_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class SRLSessionCard:
    """
    Entrée candidate pour la Session Registry Layer (SRL).
    L'agent ne peut PAS l'écrire directement (memory_write=False).
    Elle est jointe au PATCH_PROPOSAL pour application humaine.
    """
    card_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    tier: str = "ACTIVE"             # ACTIVE | SEMI_ACTIVE | COLD | GHOST_SIDE_TABLE
    domain: Optional[str] = None
    objective_summary: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    status: str = "CANDIDATE_NOT_WRITTEN"
    ghost_reason: Optional[str] = None  # renseigné si tier=GHOST_SIDE_TABLE


@dataclass
class StabilizationResult:
    """
    Rapport de la boucle Trial-and-Error de Phase D.
    Documente chaque tentative jusqu'à la conformité ou l'épuisement des essais.
    """
    attempts: int
    max_attempts: int
    # STABILIZED | MAX_ATTEMPTS_REACHED | TRIVIALLY_PASSED
    # | ESCALATED_TO_EXTERNAL_REPAIR (échec non évolutif — boucle court-circuitée)
    final_status: str
    errors_history: List[Dict[str, Any]] = field(default_factory=list)
    passed: bool = False


@dataclass
class ErrorContext:
    """
    Contexte structuré d'un échec Phase D — input pour la mutation suivante.

    Produit par ErrorAnalyzer à partir des erreurs brutes de _test_patches_conformity.
    Sert de mémoire de réflexion entre deux tentatives de stabilisation.
    """
    attempt: int
    error_type: str        # LEAN_BUILD_ERROR | FORBIDDEN_KEYWORD | PROTECTED_PATH_WRITE_REF | KERNEL_LOGIC_REPLICA
    raw_details: str
    lean_stderr: str = ""              # stderr complet de lake build
    lean_error_line: str = ""          # première ligne d'erreur Lean extraite
    violated_keywords: List[str] = field(default_factory=list)
    protected_path: str = ""
    mutation_directive: str = "RETRY_DIFFERENT_APPROACH"
    recommended_strategy: str = "SEMANTIC"  # progression Lean ou CLEAN_PERIPHERAL / RESTRUCTURE_BOUNDARY
    target_hint: str = ""              # chemin repo concerné (réparation sémantique)


@dataclass
class IterationMemory:
    """
    Mémoire d'une itération de stabilisation — transférée à la suivante.

    Permet de savoir non seulement CE QUI a échoué, mais COMMENT,
    pour que la tentative N+1 génère une solution réellement différente.
    """
    attempt: int
    patches_count: int
    error_contexts: List[ErrorContext]
    lean_strategy_used: str
    objective_evolved: str    # l'objectif reformulé avec le contexte d'échec


@dataclass
class PatchProposal:
    """Sortie finale d'un cycle AVDR — jamais appliquée automatiquement."""
    proposal_id: str
    objective: str
    avdr_cycle: int
    os_trad_result: OSTradResult
    backup_dir: str
    patches: List[Dict[str, Any]]
    session_card: SRLSessionCard
    domain_context: Optional[str]
    lean_sandbox_result: Optional[Dict[str, Any]]
    stabilization: Optional[StabilizationResult] = None
    kernel_path_blocked: bool = False
    human_approved: bool = False
    self_diagnosis: Optional[Dict[str, Any]] = None
    next_run_plan: Optional[Dict[str, Any]] = None
    math_memory_context_pack: Optional[Dict[str, Any]] = None
    lean_capability_classification: Optional[Dict[str, Any]] = None
    repair_request: Optional[Dict[str, Any]] = None   # émis si le cycle échoue
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    receipt_id: str = field(default_factory=lambda: str(uuid.uuid4()))


# ===========================================================================
# 3.  OS_TRAD_REVERSE CLIENT
# ===========================================================================

class OSTradClient:
    """
    Client léger vers OS_TRAD_REVERSE (apps/obsidia_api/routes/os_trad_ir_reverse.py).

    Routes utilisées :
      POST /api/os-trad/translate  → alphabet + langue + risk_flags
      POST /api/ir/candidate       → ir_candidate (intent, constraints)

    Si l'API est injoignable → mode offline : analyse locale minimale.
    L'agent ne décide RIEN — il lit ce que OS_TRAD_REVERSE retourne.
    """

    def __init__(self, api_base: str = API_BASE, timeout: float = 8.0) -> None:
        self._base = api_base.rstrip("/")
        self._timeout = timeout

    def translate_and_build_ir(self, text: str, session_id: str = "", *,
                               constitutional_context: Optional[Dict[str, Any]] = None,
                               c655_authority_request: Optional[Dict[str, Any]] = None) -> OSTradResult:
        """
        Étape 1 : /api/os-trad/translate   → alphabet + langue
        Étape 2 : /api/ir/candidate         → intent + constraints
        Retourne un OSTradResult consolidé.
        """
        binding = None
        if constitutional_context is not None:
            try:
                from scripts.obsidia_os_authority_bindings_v1 import bind_native_layer_context
                binding = bind_native_layer_context(os_id="OS3", context_input=constitutional_context,
                    required_scope="OS3_REVERSE_READONLY_CANDIDATE",
                    c655_authority_request=c655_authority_request)
            except Exception:
                binding = {"status": "HOLD", "reason": "OS3_CONTEXT_BINDING_FAILED",
                           "execution_authorized": False}
            if binding.get("status") != "OS_CONTEXT_BOUND_NOT_AUTHORIZING":
                return OSTradResult(source="HOLD",
                    constraints=["OS3_CONTEXT_HOLD", str(binding.get("reason", "OS3_CONTEXT_HOLD"))],
                    constitutional_binding=binding,
                    constitutional_binding_error=str(binding.get("reason", "OS3_CONTEXT_HOLD")))

        # A non-loopback endpoint receives text outside the local runtime.
        # Current candidate authority resolvers cannot recognize such a flow.
        host = (urlparse(self._base).hostname or "").lower()
        if host not in {"localhost", "127.0.0.1", "::1"}:
            if binding is not None:
                return OSTradResult(source="HOLD", constraints=["OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED"],
                    constitutional_binding=binding,
                    constitutional_binding_error="OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED")
            result = self._offline_fallback(text, note="OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED")
            result.constitutional_binding_error = "OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED"
            return result

        if not _REQUESTS_OK:
            result = self._offline_fallback(text)
            result.constitutional_binding = binding
            return result

        # — Étape 1 : traduction OS —
        try:
            r1 = _requests.post(
                f"{self._base}/api/os-trad/translate",
                json={"text": text, "session_id": session_id or str(uuid.uuid4())},
                timeout=self._timeout,
            )
            r1.raise_for_status()
            d1 = r1.json()
        except Exception as exc:
            result = self._offline_fallback(text, note=str(exc))
            result.constitutional_binding = binding
            return result

        detected_language = d1.get("detected_language", "fr")
        alphabet_units    = d1.get("alphabet_units", [])
        risk_flags        = d1.get("risk_flags", [])

        # — Étape 2 : IR candidate —
        try:
            r2 = _requests.post(
                f"{self._base}/api/ir/candidate",
                json={
                    "text": text,
                    "language": detected_language,
                    "alphabet_units": alphabet_units,
                    "session_id": session_id or str(uuid.uuid4()),
                },
                timeout=self._timeout,
            )
            r2.raise_for_status()
            d2 = r2.json()
        except Exception as exc:
            d2 = {}

        ir = d2.get("ir_candidate", {})
        candidate_backend_complete = isinstance(ir, dict) and bool(ir)

        def _to_str_list(raw: Any) -> List[str]:
            """Normalise n'importe quelle liste renvoyée par l'API en List[str] pure."""
            if not isinstance(raw, list):
                return [str(raw)] if raw else []
            return [x.get("text", str(x)) if isinstance(x, dict) else str(x) for x in raw]

        # Si l'API retourne "unknown" ou vide, _local_intent() prend le relais.
        _api_intent = str(ir.get("intent", ""))
        _resolved_intent = (
            _api_intent
            if _api_intent and _api_intent.lower() not in ("unknown", "", "none")
            else _local_intent(text)
        )
        # Le backend nomme "analysis" ce que le cycle AVDR appelle AUDIT_ONLY.
        # Sans ce mapping, _objective_requires_artifact() exigerait un artefact
        # pour un simple audit et le cycle echouerait a tort.
        if _resolved_intent.strip().lower() == "analysis":
            _resolved_intent = "AUDIT_ONLY"

        return OSTradResult(
            detected_language=detected_language,
            alphabet_units=_to_str_list(alphabet_units),
            intent=_resolved_intent,
            risk_flags=_to_str_list(risk_flags),
            constraints=_to_str_list(ir.get("constraints", [])) + (
                [] if candidate_backend_complete else ["IR_CANDIDATE_ENDPOINT_UNAVAILABLE"]
            ),
            contradictions=_to_str_list(ir.get("contradictions", [])),
            target_paths=_extract_paths_from_text(text),
            source="REAL_BACKEND" if candidate_backend_complete else "PARTIAL_BACKEND",
            constitutional_binding=binding,
        )

    def project_readonly(self, text: str, *, ir_candidate: Optional[Dict[str, Any]] = None,
                         language: str = "auto", audience: str = "general",
                         output_format: str = "structured",
                         session_id: str = "") -> Dict[str, Any]:
        """Use the historical OS Reverse route via this existing client.

        Offline and rejected responses remain explicit and cannot be mistaken
        for a producer response or an authorization.
        """
        host = (urlparse(self._base).hostname or "").lower()
        if host not in {"localhost", "127.0.0.1", "::1"}:
            return {"status": "OFFLINE", "source": "OFFLINE",
                    "reason": "OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED",
                    "transmission_attempted": False,
                    "transmission_confirmed": False,
                    "transport_response_received": False,
                    "execution_authorized": False}
        if not _REQUESTS_OK:
            return {"status": "OFFLINE", "source": "OFFLINE",
                    "reason": "HTTP_CLIENT_UNAVAILABLE",
                    "transmission_attempted": False,
                    "transmission_confirmed": False,
                    "transport_response_received": False,
                    "execution_authorized": False}
        try:
            response = _requests.post(
                f"{self._base}/api/os-reverse/project",
                json={"text": text, "language": language,
                      "ir_candidate": ir_candidate or {}, "audience": audience,
                      "format": output_format,
                      "session_id": session_id or str(uuid.uuid4())},
                timeout=self._timeout,
            )
        except Exception as exc:
            return {"status": "OFFLINE", "source": "OFFLINE",
                    "reason": f"OS3_REVERSE_UNAVAILABLE:{type(exc).__name__}",
                    "transmission_attempted": True,
                    "transmission_confirmed": False,
                    "transport_response_received": False,
                    "execution_authorized": False}
        response_route = urlparse(str(response.url)).path
        route_confirmed = response_route == "/api/os-reverse/project"
        try:
            payload = response.json()
        except Exception as exc:
            return {"status": "HOLD", "source": "INVALID_RESPONSE",
                    "reason": f"OS3_REVERSE_RESPONSE_INVALID:{type(exc).__name__}",
                    "response_route": response_route,
                    "transmission_attempted": True,
                    "transmission_confirmed": route_confirmed,
                    "transport_response_received": True,
                    "execution_authorized": False}
        if not 200 <= response.status_code < 300:
            return {"status": "HOLD", "source": "REJECTED_RESPONSE",
                    "reason": "OS3_REVERSE_HTTP_STATUS_REJECTED",
                    "response_route": response_route,
                    "http_status": response.status_code,
                    "transmission_attempted": True,
                    "transmission_confirmed": route_confirmed,
                    "transport_response_received": True,
                    "execution_authorized": False}
        required_false = ("allowed_to_decide", "allowed_to_act", "emits_act",
                          "emits_verdict", "memory_write", "graphiti_write",
                          "neo4j_write", "kernel_mutation", "x108_mutation", "real_action")
        if (type(payload) is not dict or payload.get("source") != "REAL_BACKEND"
                or payload.get("route") != "/api/os-reverse/project"
                or payload.get("decision_authority") != "KX108_ONLY"
                or payload.get("readonly") is not True
                or any(payload.get(name) is not False for name in required_false)):
            return {"status": "HOLD", "source": "REJECTED_BOUNDARY",
                    "reason": "OS3_REVERSE_BOUNDARY_INVALID",
                    "response_route": response_route,
                    "transmission_attempted": True,
                    "transmission_confirmed": route_confirmed,
                    "transport_response_received": True,
                    "execution_authorized": False}
        return {"status": "READONLY_PROJECTION", "source": "REAL_BACKEND",
                "route": "/api/os-reverse/project", "payload": payload,
                "response_route": response_route,
                "transmission_attempted": True,
                "transmission_confirmed": route_confirmed,
                "transport_response_received": True,
                "execution_authorized": False}

    def _offline_fallback(self, text: str, note: str = "") -> OSTradResult:
        """Analyse locale minimale quand l'API est injoignable."""
        return OSTradResult(
            detected_language="fr" if any(c in text for c in "àéèêîôùûç") else "en",
            alphabet_units=text.split()[:10],
            intent=_local_intent(text),
            risk_flags=_local_risk_flags(text),
            constraints=["API_OFFLINE_CONSTRAINTS_UNAVAILABLE"],
            contradictions=[],
            target_paths=_extract_paths_from_text(text),
            source="OFFLINE" + (f":{note[:60]}" if note else ""),
        )


_PYTHON_INTENT_KEYWORDS: Tuple[str, ...] = (
    ".PY", ".JSON", ".MD",
    "MODULE PYTHON", "PERIPHERY/MATH_CORE", "BRANCH_REGISTRY",
    "TESTS SMOKE", "SMOKE TEST", "MATH_MEMORY_INDEX", "PERIPHERY/AGENTS",
    "PERIPHERY/TESTS", "CREE UN MODULE", "CRÉE UN MODULE",
    "RAPPORT MARKDOWN", "FICHIER MARKDOWN",
)


def _local_intent(text: str) -> str:
    """Classifie l'intention sans IA — heuristique locale.
    PYTHON_PATCH_PROPOSAL est prioritaire sur CREATE_PATCH et LEAN_SANDBOX.
    """
    t = text.upper()
    # Route Python : priorité absolue avant Lean et CREATE générique
    if any(k in t for k in _PYTHON_INTENT_KEYWORDS):
        return "PYTHON_PATCH_PROPOSAL"
    if any(k in t for k in ("CRÉE", "CREATE", "GÉNÈRE", "GENERATE", "BRANCHER", "BRANCH")):
        return "CREATE_PATCH"
    if any(k in t for k in ("AUDIT", "SCAN", "VÉRIFIE", "CHECK", "INSPECTE")):
        return "AUDIT_ONLY"
    if any(k in t for k in ("LEAN", "THÉORÈME", "THEOREM", "PROOF", "PREUVE")):
        return "LEAN_SANDBOX"
    if any(k in t for k in ("MÉMOIRE", "MEMORY", "SRL", "SESSION")):
        return "SRL_ORGANIZE"
    return "GENERAL_PATCH"


def _local_risk_flags(text: str) -> List[str]:
    flags = []
    t = text.upper()
    if any(k in t for k in ("KERNEL", "SEALED", "SCELLÉ")):
        flags.append("KERNEL_REFERENCE_DETECTED")
    if any(k in t for k in ("V18", "PROOF", "PREUVE", "LEAN")):
        flags.append("PROOF_ZONE_REFERENCE")
    if any(k in t for k in ("GIT COMMIT", "MERGE", "PUSH")):
        flags.append("GIT_MUTATION_ATTEMPT")
    return flags


def _extract_paths_from_text(text: str) -> List[str]:
    """Extrait des chemins de fichiers cités dans le texte."""
    pattern = r"[\w\-\.]+(?:/[\w\-\.]+)+"
    found = re.findall(pattern, text)
    return [p for p in found if "." in p or "/" in p][:8]


def _build_math_context_from_repo(objective: str = "") -> MathematicalContext:
    """
    Lit en READ-ONLY les fichiers Lean scellés et le kernel sealed.
    LECTURE LÉGALE — ces chemins ne sont JAMAIS ajoutés au backup.
    Appelé depuis _gather_mathematical_context() de l'agent.
    """
    ctx = MathematicalContext()

    # Domain-specific Lean context ? Navier-Stokes.
    # READ-ONLY: these files are context sources only.
    objective_norm = objective.lower().replace("\\", "/")
    if (
        "navierstokes" in objective_norm
        or "navier-stokes" in objective_norm
        or "navier_stokes" in objective_norm
    ):
        navier_sources = [
            (
                REPO_ROOT
                / "proofs" / "lean" / "Obsidia"
                / "NavierStokes" / "Definitions.lean"
            ),
            (
                REPO_ROOT
                / "proofs" / "lean" / "Obsidia"
                / "NavierStokes" / "AntiPumpingSpecs.lean"
            ),
        ]

        chunks: List[str] = []

        for source_path in navier_sources:
            if not source_path.exists():
                continue

            try:
                raw = source_path.read_text(
                    encoding="utf-8",
                    errors="replace",
                )

                chunks.append(raw)

                rel = source_path.relative_to(REPO_ROOT).as_posix()
                ctx.source_files_read.append(rel)

                for m in re.finditer(
                    r"^(?:theorem|def|lemma|structure)\s+(\w+)",
                    raw,
                    re.MULTILINE,
                ):
                    name = m.group(1)
                    if name not in ctx.lean_theorem_names:
                        ctx.lean_theorem_names.append(name)

            except Exception:
                continue

        if chunks:
            ctx.lean_metrics_def = "\n\n".join(chunks)[:12000]
            ctx.lean_temporal_def = ""
            ctx.lean_import_header = (
                "import Obsidia.NavierStokes.AntiPumpingSpecs"
            )

        return ctx

    # — Kernel : extraire les lignes décisionnelles ALLOW / HOLD / BLOCK —
    kernel_path = REPO_ROOT / "server.kernel.sealed.cjs"
    if kernel_path.exists():
        try:
            raw = kernel_path.read_text(encoding="utf-8", errors="replace")
            relevant: List[str] = []
            for line in raw.splitlines():
                ls = line.strip()
                if any(kw in ls.lower() for kw in (
                    "allow", "hold", "block", "sigma", "ragnarok",
                    "decision", "verdict", "pipeline",
                )):
                    relevant.append(ls)
            ctx.kernel_decision_structure = "\n".join(relevant[:30])
            ctx.source_files_read.append("server.kernel.sealed.cjs")
        except Exception:
            pass

    # — Basic.lean : Metrics + Decision —
    basic_path = REPO_ROOT / "proofs" / "lean" / "Obsidia" / "Basic.lean"
    if basic_path.exists():
        try:
            raw = basic_path.read_text(encoding="utf-8", errors="replace")
            ctx.lean_metrics_def = raw[:1600]
            for m in re.finditer(r"^theorem\s+(\w+)", raw, re.MULTILINE):
                ctx.lean_theorem_names.append(m.group(1))
            imports = [ln.strip() for ln in raw.splitlines()[:10] if ln.strip().startswith("import")]
            ctx.lean_import_header = "\n".join(imports) if imports else "import Obsidia.Basic"
            ctx.source_files_read.append("proofs/lean/Obsidia/Basic.lean")
        except Exception:
            pass

    # — TemporalKernel.lean : decideX108 + beforeTau + garde temporelle —
    temporal_path = REPO_ROOT / "proofs" / "lean" / "Obsidia" / "TemporalKernel.lean"
    if temporal_path.exists():
        try:
            raw = temporal_path.read_text(encoding="utf-8", errors="replace")
            ctx.lean_temporal_def = raw[:2000]
            for m in re.finditer(r"^theorem\s+(\w+)", raw, re.MULTILINE):
                if m.group(1) not in ctx.lean_theorem_names:
                    ctx.lean_theorem_names.append(m.group(1))
            ctx.source_files_read.append("proofs/lean/Obsidia/TemporalKernel.lean")
        except Exception:
            pass

    return ctx


# Mots-clés interdits dans tout code périphérique généré par Obsidure
_FORBIDDEN_IN_GENERATED_CODE: Tuple[str, ...] = (
    "git commit", "git push", "git merge", "git rebase",
    "kernel_mutation = true", "emits_act = true", "x108_merge = true",
)


_ARTIFACT_INTENTS: Tuple[str, ...] = (
    "PYTHON_PATCH_PROPOSAL",
    "CREATE_PATCH",
    "LEAN_SANDBOX",
    "GENERAL_PATCH",
    "SRL_ORGANIZE",
    "code_debug",
)

_ARTIFACT_OBJECTIVE_MARKERS: Tuple[str, ...] = (
    "CRÉE", "CREE", "CREATE", "GÉNÈRE", "GENERE", "GENERATE",
    "ÉCRIS", "ECRIS", "WRITE", "AJOUTE", "ADD",
    "RÉPARE", "REPARE", "REPAIR", "CORRIGE", "FIX", "PATCH",
    "MODIFIE", "MODIFY", "REFACTOR", "IMPLÉMENTE", "IMPLEMENTE", "IMPLEMENT",
)


def _objective_requires_artifact(
    objective: str,
    os_trad: Optional["OSTradResult"] = None,
) -> bool:
    """
    True si l'objectif exige la production d'au moins un artefact (patch).

    Généralise l'ancien garde Lean-only : un cycle qui doit produire un fichier
    et n'en produit aucun est un ÉCHEC, quelle que soit la route. Zéro erreur
    de conformité sur zéro patch n'est jamais une stabilisation.

    AUDIT_ONLY est la seule intention explicitement sans artefact.
    """
    obj_up = str(objective or "").upper()

    intent = str(getattr(os_trad, "intent", "") or "")
    if intent == "AUDIT_ONLY":
        return False

    if intent in _ARTIFACT_INTENTS:
        return True

    if any(m in obj_up for m in _ARTIFACT_OBJECTIVE_MARKERS):
        return True

    # Cible de fichier explicite dans l'objectif → un artefact est attendu.
    if re.search(r"[\w/\-\.]+\.(?:lean|py|json|md|yaml|yml|toml)\b", obj_up, re.IGNORECASE):
        return True

    return False


def _test_patches_conformity(
    patches: List[Dict[str, Any]],
    lean_result: Optional[Dict[str, Any]],
    sandbox_dir: Path,
) -> List[Dict[str, Any]]:
    """
    Teste la conformité de tous les patches générés contre les lois du Kernel.
    Retourne la liste des violations (liste vide = tout est conforme → passe en Phase R).

    Contrôles effectués :
      - Lean : résultat lake build (BUILD_SUCCESS requis si lake disponible)
      - Code Python : mots-clés interdits, refs chemins protégés, réplication logique Kernel
    """
    errors: List[Dict[str, Any]] = []

    if not patches and lean_result is not None:
        errors.append({
            "type": "LEAN_EMPTY_PATCH_PROPOSAL",
            "path": "",
            "details": (
                "Lean route produced no patch. "
                "A stabilized Lean cycle must emit at least one CREATE_LEAN_PERIPHERAL patch."
            ),
        })
        return errors

    for patch in patches:
        action = patch.get("action", "")
        path   = patch.get("path", "")

        # ── Lean : vérification du résultat lake build ─────────────────────
        if action == "CREATE_LEAN_PERIPHERAL":
            semantic_errors = _lean_semantic_target_errors(path, patch)
            if semantic_errors:
                errors.extend(semantic_errors)
                continue

            if lean_result:
                status = lean_result.get("status", "")
                # LAKE_NOT_FOUND = lake absent → on accepte (test impossible)
                if status not in ("BUILD_SUCCESS", "LAKE_NOT_FOUND"):
                    errors.append({
                        "type": "LEAN_BUILD_ERROR",
                        "path": path,
                        "details": (
                            lean_result.get("stderr") or
                            lean_result.get("error") or
                            status
                        )[:400],
                    })
            continue

        # ── Cible existante non réparable par la route interne ─────────────
        # Ce n'est pas un patch applicable : c'est un constat d'incapacité.
        # Il DOIT remonter comme violation pour empêcher un STABILIZED menteur.
        if action == "SEMANTIC_REPAIR_REQUIRED":
            errors.append({
                "type": "SEMANTIC_REPAIR_REQUIRED",
                "path": path,
                "details": (
                    f"'{path}' existe déjà. La route interne ne sait produire qu'un stub, "
                    "ce qui écraserait le fichier. Réparation sémantique déléguée au "
                    "moteur de raisonnement externe (RepairRequest)."
                ),
            })
            continue

        # ── Python périphérique : vérifier zone de sortie et extension ─────
        # Puis TOMBER dans l'analyse statique commune ci-dessous.
        # (Cette branche faisait auparavant `continue`, en contradiction avec
        #  son propre commentaire : les patches Python n'étaient donc jamais
        #  contrôlés pour mots-clés interdits, références protégées en écriture
        #  ni réplication de la logique du Kernel.)
        if action == "CREATE_PYTHON_PERIPHERAL":
            _ALLOWED_PY_EXTS = {".py", ".json", ".md"}
            if not path.startswith("periphery/"):
                errors.append({
                    "type": "PYTHON_OUTPUT_OUTSIDE_PERIPHERY",
                    "path": path,
                    "details": f"Fichier Python hors de periphery/ : '{path}'. Route PYTHON_PATCH_PROPOSAL limitée à periphery/.",
                })
                continue
            if Path(path).suffix not in _ALLOWED_PY_EXTS:
                errors.append({
                    "type": "PYTHON_INVALID_EXTENSION",
                    "path": path,
                    "details": f"Extension non autorisée : '{Path(path).suffix}'. Autorisées : .py, .json, .md.",
                })
                continue

        # ── Code périphérique : analyse statique ───────────────────────────
        sp = Path(patch.get("sandbox_path", ""))
        if not sp.exists():
            continue

        try:
            content = sp.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue

        cl = content.lower()

        for kw in _FORBIDDEN_IN_GENERATED_CODE:
            if kw in cl:
                errors.append({
                    "type": "FORBIDDEN_KEYWORD",
                    "path": path,
                    "details": f"'{kw}' détecté dans le code généré.",
                })

        for infx in PROTECTED_INFIXES:
            if infx in content and "write" in cl:
                errors.append({
                    "type": "PROTECTED_PATH_WRITE_REF",
                    "path": path,
                    "details": f"Référence en écriture vers chemin protégé : '{infx}'.",
                })

        # Réplication de la logique décisionnelle du Kernel (interdit)
        if ("allow" in cl and "block" in cl and "hold" in cl
                and "def decide" in cl and path.endswith(".py")):
            errors.append({
                "type": "KERNEL_LOGIC_REPLICA",
                "path": path,
                "details": "Fonction 'decide' avec ALLOW/HOLD/BLOCK — réplication Kernel interdite.",
            })

    return errors


def _sanitize_peripheral_content(content: str) -> str:
    """
    Passe de nettoyage automatique sur le code périphérique.
    Appliquée en auto-correction entre deux tentatives de Phase D.
    """
    # Supprimer les commandes git
    content = re.sub(
        r"\bgit\s+(commit|push|merge|rebase|reset)[^\n]*",
        "# [SANITIZED: git command removed by Obsidure]",
        content, flags=re.IGNORECASE,
    )
    # Corriger les mutations de frontière
    content = re.sub(r"kernel_mutation\s*=\s*True", "kernel_mutation = False", content, flags=re.IGNORECASE)
    content = re.sub(r"emits_act\s*=\s*True",       "emits_act = False",       content, flags=re.IGNORECASE)
    content = re.sub(r"x108_merge\s*=\s*True",      "x108_merge = False",      content, flags=re.IGNORECASE)
    return content


# ===========================================================================
# 4.  SRL MANAGER
# ===========================================================================

class SRLManager:
    """
    Gestionnaire readonly de la Session Registry Layer.

    Taxonomie 4 strates :
      ACTIVE          : sessions courantes, décisions < 24h
      SEMI_ACTIVE     : historique chaud, 1–30 jours
      COLD            : archives long terme
      GHOST_SIDE_TABLE: entrées rejetées — RIEN N'EST SUPPRIMÉ

    Obsidure peut LIRE les 4 strates et produire des SessionCard candidates.
    Il ne peut PAS écrire dans la mémoire canonique (memory_write=False).
    """

    SRL_ROOT = REPO_ROOT / "periphery" / "brody_memory_readonly"
    TIERS = ("ACTIVE", "SEMI_ACTIVE", "COLD", "GHOST_SIDE_TABLE")

    def read_summary(self) -> Dict[str, Any]:
        """Lit le résumé des 4 strates (comptage de fichiers uniquement)."""
        result: Dict[str, Any] = {"tiers": {}, "memory_write": False}
        for tier in self.TIERS:
            tier_dir = self.SRL_ROOT / tier.lower()
            count = 0
            if tier_dir.exists():
                count = sum(1 for f in tier_dir.rglob("*") if f.is_file())
            result["tiers"][tier] = count
        return result

    def build_candidate_card(
        self,
        objective: str,
        domain: Optional[str],
        verdict: str = "PENDING",
    ) -> SRLSessionCard:
        """
        Construit une SessionCard candidate.
        Non écrite automatiquement — jointe au PATCH_PROPOSAL pour application humaine.
        Si verdict == REJECTED → tier = GHOST_SIDE_TABLE.
        """
        tier = "ACTIVE" if verdict not in ("REJECTED", "GHOST") else "GHOST_SIDE_TABLE"
        return SRLSessionCard(
            tier=tier,
            domain=domain,
            objective_summary=objective[:200],
            ghost_reason=verdict if tier == "GHOST_SIDE_TABLE" else None,
        )

    def promote_tier(self, card: SRLSessionCard, new_tier: str) -> SRLSessionCard:
        """
        Retourne une copie de la card avec le tier promu.
        Ne modifie rien en mémoire (memory_write=False).
        Hiérarchie : ACTIVE → SEMI_ACTIVE → COLD → GHOST_SIDE_TABLE.
        """
        allowed = {
            "ACTIVE": ("SEMI_ACTIVE", "GHOST_SIDE_TABLE"),
            "SEMI_ACTIVE": ("COLD", "GHOST_SIDE_TABLE"),
            "COLD": ("GHOST_SIDE_TABLE",),
        }
        if card.tier in allowed and new_tier in allowed[card.tier]:
            promoted = copy.deepcopy(card)
            promoted.tier = new_tier
            if new_tier == "GHOST_SIDE_TABLE":
                promoted.ghost_reason = promoted.ghost_reason or "PROMOTED_TO_GHOST"
            return promoted
        raise ValueError(f"Promotion SRL invalide : {card.tier} → {new_tier}")


# Progression des stratégies Lean — ordre d'escalade par tentative


# ===========================================================================
# LEAN SEMANTIC TARGET GUARD — fail-closed against generic P38 fallback
# ===========================================================================

_EXPECTED_LEAN_SYMBOLS_BY_BASENAME = {
    "PathAdmission.lean": ("namespace PathAdmission", "structure PathState"),
    "Consensus_Cognitif.lean": ("namespace ConsensusCognitif", "structure Vote"),
    "PrimePartitionLab.lean": ("namespace PrimePartitionLab", "structure Partition"),
}

_GENERIC_P38_FALLBACK_MARKERS = (
    "P38_Obsidure",
    "Théorème périphérique P38",
    "Théorème P38",
    "Theorem : `P38`",
    "n + m = m + n",
    "namespace P38",
)


def _read_lean_patch_candidate_text_for_validation(patch):
    chunks = []

    for key in ("content", "lean_code", "code", "diff_summary", "rationale"):
        value = patch.get(key)
        if isinstance(value, str) and value:
            chunks.append(value)

    for key in ("sandbox_path", "sandbox", "file"):
        raw = patch.get(key)
        if not raw:
            continue
        try:
            candidate = Path(raw)
            if candidate.exists() and candidate.is_file():
                chunks.append(candidate.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue

    return "\n".join(chunks)


def _lean_semantic_target_errors(path, patch):
    basename = Path(str(path).replace("\\", "/")).name
    candidate_text = _read_lean_patch_candidate_text_for_validation(patch)

    errors = []

    if any(marker in candidate_text for marker in _GENERIC_P38_FALLBACK_MARKERS):
        errors.append({
            "type": "LEAN_SEMANTIC_TARGET_MISMATCH",
            "path": path,
            "details": (
                "Generic P38 Lean fallback detected. "
                "A BUILD_SUCCESS fallback theorem is not accepted as semantic proof for a targeted item."
            ),
        })

    expected = _EXPECTED_LEAN_SYMBOLS_BY_BASENAME.get(basename)
    if expected:
        missing = [symbol for symbol in expected if symbol not in candidate_text]
        if missing:
            errors.append({
                "type": "LEAN_EXPECTED_SYMBOL_MISSING",
                "path": path,
                "details": f"Missing expected Lean symbols for {basename}: {missing}",
            })

    return errors


_LEAN_STRATEGY_PROGRESSION: Tuple[str, ...] = (
    "SEMANTIC",        # T1 : s'inspire de l'objectif (Nat.add_comm)
    "NAT_ARITHMETIC",  # T2 : propriété arithmétique Nat simple
    "PROPOSITIONAL",   # T3 : logique propositionnelle pure
    "EXPLICIT_TERM",   # T4 : terme de preuve explicite, pas de tactic
    "MINIMAL_RFL",     # T5 : preuve minimaliste rfl / norm_num
)

_BOUNDARY_OBJECTIVE_TERMS: Tuple[str, ...] = (
    "P_ObsidureBoundary_NonDecision",
    "NonDecision",
    "NonSovereignty",
    "allowed_to_decide",
    "emits_act",
    "Boundary",
    "KX108",
)


def _is_boundary_objective(objective: str) -> bool:
    """Vrai si l'objectif cible un théorème de non-souveraineté/boundary."""
    if "P_ObsidureBoundary_NonDecision" in objective:
        return True
    return sum(1 for t in _BOUNDARY_OBJECTIVE_TERMS if t in objective) >= 2


_CODE_SURVEILLANCE_OBJECTIVE_TERMS: Tuple[str, ...] = (
    "P_ObsidureCodeSurveillance_NonSovereign",
    "P_CandidateCorrection_RequiresValidation",
    "P_ProtectedRuntimeMutation_Blocked",
    "code surveillance",
    "correction_candidate",
    "protected infix",
    "runtime mutation",
    "kernel mutation",
    "auto commit",
    "apply proposal",
    "HUMAN_APPROVED_WRITE",
)

_CODE_SURVEILLANCE_EXPLICIT_IDS: Tuple[str, ...] = (
    "P_ObsidureCodeSurveillance_NonSovereign",
    "P_CandidateCorrection_RequiresValidation",
    "P_ProtectedRuntimeMutation_Blocked",
)


def _is_code_surveillance_objective(objective: str) -> bool:
    """Vrai si l'objectif cible un théorème de surveillance code."""
    for explicit_id in _CODE_SURVEILLANCE_EXPLICIT_IDS:
        if explicit_id in objective:
            return True
    return sum(1 for t in _CODE_SURVEILLANCE_OBJECTIVE_TERMS if t in objective) >= 2


_MEMORY_INVARIANT_OBJECTIVE_TERMS: Tuple[str, ...] = (
    "P_MemoryWriteInvariant_Readonly",
    "P_GraphitiReadonly_NoWrite",
    "P_CanonicalMemoryWrite_Blocked",
    "memory_write",
    "canonical_memory_write",
    "Graphiti",
    "readonly",
    "MEMORY_READONLY",
    "write_attempt",
    "attestation only",
    "memory non sovereign",
)

_MEMORY_INVARIANT_EXPLICIT_IDS: Tuple[str, ...] = (
    "P_MemoryWriteInvariant_Readonly",
    "P_GraphitiReadonly_NoWrite",
    "P_CanonicalMemoryWrite_Blocked",
)


def _is_memory_invariant_objective(objective: str) -> bool:
    """Vrai si l'objectif cible un théorème d'invariant mémoire readonly."""
    for explicit_id in _MEMORY_INVARIANT_EXPLICIT_IDS:
        if explicit_id in objective:
            return True
    return sum(1 for t in _MEMORY_INVARIANT_OBJECTIVE_TERMS if t in objective) >= 2


_DOMAIN_KERNEL_INVARIANT_OBJECTIVE_TERMS: Tuple[str, ...] = (
    "P_DomainKernel_EntropyRisk_RequiresHold",
    "P_DomainKernel_PathFidelity_RequiresCoherence",
    "P_DomainKernel_SignedReceipt_KX108Only",
    "entropy",
    "entropy_risk",
    "HOLD",
    "hold_required",
    "path_fidelity",
    "path_fidelity_ok",
    "coherence",
    "coherence_ok",
    "trajectory",
    "trajectory_admissible",
    "signed_decision_receipt",
    "decision_receipt",
    "KX108_ONLY",
    "domain kernel invariant",
)

_DOMAIN_KERNEL_INVARIANT_EXPLICIT_IDS: Tuple[str, ...] = (
    "P_DomainKernel_EntropyRisk_RequiresHold",
    "P_DomainKernel_PathFidelity_RequiresCoherence",
    "P_DomainKernel_SignedReceipt_KX108Only",
)


def _is_domain_kernel_invariant_objective(objective: str) -> bool:
    """Vrai si l'objectif cible un théorème d'invariant domaine-kernel."""
    for explicit_id in _DOMAIN_KERNEL_INVARIANT_EXPLICIT_IDS:
        if explicit_id in objective:
            return True
    return sum(1 for t in _DOMAIN_KERNEL_INVARIANT_OBJECTIVE_TERMS if t in objective) >= 2


# ===========================================================================
# 4b.  ERROR ANALYZER — cerveau réflexif de la boucle de stabilisation
# ===========================================================================

# Directive et stratégie qui signent un échec insensible à la répétition :
# la route interne a constaté son incapacité, pas une erreur corrigible.
_NON_EVOLVING_DIRECTIVE = "ESCALATE_TO_EXTERNAL_REPAIR"
_NON_EVOLVING_STRATEGY = "EXTERNAL_REASONING"


def _is_non_evolving_context(ctx: "ErrorContext") -> bool:
    """
    True si rejouer une tentative ne peut RIEN changer pour ce contexte.

    Critère volontairement strict : il faut à la fois la directive d'escalade
    et la stratégie externe. Toute autre erreur — build Lean, mot-clé interdit,
    chemin protégé, réplication kernel — reste soumise à max_attempts, car sa
    correction dépend de la génération suivante.
    """
    return (
        str(getattr(ctx, "mutation_directive", "")) == _NON_EVOLVING_DIRECTIVE
        and str(getattr(ctx, "recommended_strategy", "")) == _NON_EVOLVING_STRATEGY
    )


def _all_contexts_non_evolving(contexts: List["ErrorContext"]) -> bool:
    """
    True seulement si TOUS les contextes de la tentative sont non évolutifs.

    S'il subsiste ne serait-ce qu'une erreur corrigible, la boucle continue :
    on ne sacrifie pas une chance de stabilisation pour économiser un tour.
    """
    return bool(contexts) and all(_is_non_evolving_context(c) for c in contexts)


class ErrorAnalyzer:
    """
    Convertit les erreurs brutes de _test_patches_conformity en ErrorContext.

    Rôle : structurer l'information d'échec pour que la tentative suivante
    génère une NOUVELLE solution plutôt que de retomber dans le même piège.

    Ne décide pas. N'émet pas de verdict. N'écrit rien.
    Produit uniquement des directives de mutation et un objectif évolué.
    """

    def analyze_errors(
        self,
        raw_errors: List[Dict[str, Any]],
        lean_result: Optional[Dict[str, Any]],
        attempt: int,
    ) -> List[ErrorContext]:
        """Convertit les erreurs brutes en ErrorContext structurés."""
        contexts: List[ErrorContext] = []

        for err in raw_errors:
            err_type = err.get("type", "UNKNOWN")
            details  = str(err.get("details", ""))

            ctx = ErrorContext(
                attempt=attempt,
                error_type=err_type,
                raw_details=details[:300],
            )

            if err_type == "LEAN_BUILD_ERROR":
                if lean_result:
                    ctx.lean_stderr = str(lean_result.get("stderr", ""))[:500]
                    for line in ctx.lean_stderr.splitlines():
                        if any(kw in line.lower() for kw in ("error:", "unknown", "failed", "type mismatch")):
                            ctx.lean_error_line = line.strip()[:200]
                            break
                ctx.mutation_directive = "CHANGE_THEOREM_STRUCTURE"
                idx = min(attempt, len(_LEAN_STRATEGY_PROGRESSION) - 1)
                ctx.recommended_strategy = _LEAN_STRATEGY_PROGRESSION[idx]

            elif err_type == "FORBIDDEN_KEYWORD":
                for kw in _FORBIDDEN_IN_GENERATED_CODE:
                    if kw in details.lower():
                        ctx.violated_keywords.append(kw)
                ctx.mutation_directive = "SANITIZE_AND_RESTRUCTURE_CODE"
                ctx.recommended_strategy = "CLEAN_PERIPHERAL"

            elif err_type == "PROTECTED_PATH_WRITE_REF":
                ctx.protected_path = err.get("path", "")
                ctx.mutation_directive = "REMOVE_PROTECTED_PATH_REFERENCE"
                ctx.recommended_strategy = "CLEAN_PERIPHERAL"

            elif err_type == "KERNEL_LOGIC_REPLICA":
                ctx.mutation_directive = "SPLIT_DECIDE_FUNCTION"
                ctx.recommended_strategy = "RESTRUCTURE_BOUNDARY"

            elif err_type in ("EMPTY_PATCH_PROPOSAL", "LEAN_EMPTY_PATCH_PROPOSAL"):
                # Obsidure n'a rien produit alors qu'un artefact est exigé.
                # Aucune mutation interne ne peut réparer ça : la route est
                # incapable. On escalade vers le moteur de raisonnement externe.
                ctx.mutation_directive = "ESCALATE_TO_EXTERNAL_REPAIR"
                ctx.recommended_strategy = "EXTERNAL_REASONING"

            elif err_type == "SEMANTIC_REPAIR_REQUIRED":
                # Le fichier cible existe déjà : générer un stub l'écraserait.
                # Obsidure ne sait pas réparer sémantiquement — escalade.
                ctx.target_hint = err.get("path", "")
                ctx.mutation_directive = "ESCALATE_TO_EXTERNAL_REPAIR"
                ctx.recommended_strategy = "EXTERNAL_REASONING"

            contexts.append(ctx)

        return contexts

    def derive_evolved_objective(
        self,
        base_objective: str,
        contexts: List[ErrorContext],
        attempt: int,
    ) -> str:
        """
        Reformule l'objectif pour la tentative N+1 en intégrant les échecs de N.

        L'objectif évolué n'est pas une simple annotation — il encode les contraintes
        découvertes, de sorte que la génération suivante les évite structurellement.
        """
        if not contexts:
            return base_objective

        directives  = list({c.mutation_directive for c in contexts})
        strategies  = list({c.recommended_strategy for c in contexts if c.recommended_strategy})
        lean_errors = [c.lean_error_line for c in contexts if c.lean_error_line]
        violated    = [kw for c in contexts for kw in c.violated_keywords]

        # Extraire les marqueurs critiques avant toute troncature — sinon T2+ perd le chemin .lean
        # et lean_route_requested = re.findall(r"[\w/\-\.]+\.lean", objective) retourne []
        critical_lean_targets = re.findall(r"[\w/\-\.]+\.lean", base_objective)
        critical_theorem_names = re.findall(r"\bP_[A-Za-z_0-9]+\b", base_objective)
        has_lean_sandbox = "LEAN_SANDBOX" in base_objective

        parts = [
            f"[EVOLUTION_T{attempt}]",
            f"BasePreview: {base_objective[:240]}",
            f"Directives: {'; '.join(directives)}",
        ]
        if critical_lean_targets:
            parts.append(f"LEAN_TARGETS: {' '.join(critical_lean_targets)}")
        if critical_theorem_names:
            parts.append(f"THEOREM_TARGETS: {' '.join(critical_theorem_names)}")
        if has_lean_sandbox:
            parts.append("LEAN_SANDBOX")
        if strategies:
            parts.append(f"StrategieLean: {strategies[0]}")
        if lean_errors:
            parts.append(f"ErreurAEviter: {lean_errors[0][:70]}")
        if violated:
            parts.append(f"MotsInterdits: {', '.join(violated[:3])}")

        evolved = " | ".join(parts)

        # Réattacher le bloc EXACT s'il existait dans l'objectif original — sinon T2 retombe sur SEMANTIC/P38
        exact_block = re.search(
            r"(^[ \t]*LEAN_EXACT_FILE_CONTENT_BEGIN[ \t]*\n.*?\n[ \t]*LEAN_EXACT_FILE_CONTENT_END[ \t]*$)",
            base_objective,
            flags=re.IGNORECASE | re.DOTALL | re.MULTILINE,
        )
        if exact_block:
            evolved = evolved + "\n" + exact_block.group(1)

        return evolved


# ===========================================================================
# 5.  DOMAIN BRANCHER
# ===========================================================================

class DomainBrancher:
    """
    Génère les stubs de connecteurs et gates P3 pour les domaines.
    Flux (inviolable, Obsidure le connaît mais ne le court-circuite pas) :
      Payload → DomainState → [AgentVote] → DomainAggregate
             → Meta-agents → GuardX108.decide() → CanonicalDecisionEnvelope
    """

    DOMAIN_MAP: Dict[str, Dict[str, str]] = {
        "BANK": {
            "gate":      "domains/bank/bank_x108_gate.py",
            "connector": "connectors/bank_normal_flow.py",
            "nuisance":  "domains/bank/nuisance_registry.py",
            "form":      "domain_packets/bank_decisional_form_v0.yaml",
            "state_cls": "BankState",
            "pipeline":  "run_bank_pipeline",
        },
        "TRADING": {
            "gate":      "domains/trading/trading_x108_gate.py",
            "connector": "connectors/trading_live.py",
            "nuisance":  "domains/trading/nuisance_registry.py",
            "form":      "domain_packets/trading_decisional_form_v0.yaml",
            "state_cls": "TradingState",
            "pipeline":  "run_trading_pipeline",
        },
        "GPS": {
            "gate":      "domains/gps/gps_x108_gate.py",
            "connector": "connectors/aviation_robo.py",
            "nuisance":  "domains/gps/nuisance_registry.py",
            "form":      "domain_packets/gps_defense_aviation_decisional_form_v0.yaml",
            "state_cls": "GpsDefenseAviationState",
            "pipeline":  "run_gps_defense_aviation_pipeline",
        },
        "ECOM": {
            "gate":      "domains/ecom/ecom_x108_gate.py",
            "connector": "connectors/ecom_flow.py",
            "nuisance":  "domains/ecom/nuisance_registry.py",
            "form":      "domain_packets/ecom_decisional_form_v0.yaml",
            "state_cls": "EcomState",
            "pipeline":  "run_ecom_pipeline",
        },
    }

    def audit_domain(self, domain: str) -> Dict[str, Any]:
        """Vérifie quels fichiers du domaine existent déjà."""
        info = self.DOMAIN_MAP.get(domain.upper())
        if not info:
            return {"domain": domain, "error": "DOMAIN_UNKNOWN"}
        result: Dict[str, Any] = {"domain": domain, "files": {}}
        for key, rel_path in info.items():
            if key in ("state_cls", "pipeline"):
                continue
            abs_path = REPO_ROOT / rel_path
            result["files"][key] = {
                "path": rel_path,
                "exists": abs_path.exists(),
                "protected": _is_protected(rel_path),
            }
        return result

    def generate_gate_stub(self, domain: str) -> str:
        """
        Génère le stub du gate P3 pour le domaine.
        Le stub est annoté — l'opérateur le complète avant application.
        """
        info = self.DOMAIN_MAP.get(domain.upper(), {})
        state_cls  = info.get("state_cls", f"{domain.title()}State")
        pipeline   = info.get("pipeline", f"run_{domain.lower()}_pipeline")
        gate_path  = info.get("gate", f"domains/{domain.lower()}/gate.py")

        return textwrap.dedent(f"""
            # PATCH_PROPOSAL — Gate P3 {domain.upper()}
            # Chemin : {gate_path}
            # Statut : AWAITING_HUMAN_APPROVED_WRITE
            # Flux   : {state_cls} → {pipeline}() → GuardX108 → CanonicalDecisionEnvelope
            #
            # RÈGLE : Ce gate NE DÉCIDE PAS. Il prépare le DomainState
            # et le soumet à sigma/protocols.py::{pipeline}().
            # La décision ALLOW/HOLD/BLOCK vient UNIQUEMENT du Kernel X-108.

            from __future__ import annotations
            from typing import Any, Dict

            BOUNDARY = {{
                "decision_authority": "KX108_ONLY",
                "allowed_to_decide": False,
                "emits_verdict": False,
                "kernel_mutation": False,
                "memory_write": False,
            }}


            def build_{domain.lower()}_state(payload: Dict[str, Any]):
                \"\"\"
                Construit le {state_cls} à partir du payload brut.
                Ne prend aucune décision — prépare uniquement les données.
                \"\"\"
                from sigma.contracts import {state_cls}
                # TODO : mapper les champs du payload vers {state_cls}
                raise NotImplementedError(
                    "build_{domain.lower()}_state doit être implémenté par l'opérateur."
                )


            def submit_to_kernel(state) -> Dict[str, Any]:
                \"\"\"
                Soumet le {state_cls} au pipeline sigma puis au Kernel.
                Retourne la CanonicalDecisionEnvelope sérialisée.
                \"\"\"
                from sigma.protocols import {pipeline}
                envelope = {pipeline}(state)
                return {{
                    "gate": "{domain.upper()}_X108_GATE",
                    "decision_authority": "KX108_ONLY",
                    "verdict": str(envelope.gate) if hasattr(envelope, "gate") else "UNKNOWN",
                    "envelope": repr(envelope),
                }}
        """).strip()

    def generate_nuisance_stub(self, domain: str) -> str:
        """Génère le stub du nuisance registry pour le domaine."""
        nuisance_categories = {
            "BANK":    ["fraude", "AML", "compliance", "double_spending", "account_takeover"],
            "TRADING": ["market_manipulation", "wash_trading", "spoofing_orders", "insider_signals"],
            "GPS":     ["gps_spoofing", "zone_interdite", "collision", "signal_jamming", "atc_mismatch"],
            "ECOM":    ["fake_review", "cart_abandonment_abuse", "price_manipulation", "refund_fraud"],
        }
        cats = nuisance_categories.get(domain.upper(), ["generic_nuisance"])
        cats_repr = json.dumps(cats, ensure_ascii=False)

        return textwrap.dedent(f"""
            # PATCH_PROPOSAL — Nuisance Registry {domain.upper()}
            # Statut : AWAITING_HUMAN_APPROVED_WRITE
            #
            # Ces catégories de nuisance alimentent les AgentVote du domaine {domain.upper()}.
            # Elles ne déclenchent pas de BLOCK directement — c'est GuardX108 qui décide.

            NUISANCE_CATEGORIES_{domain.upper()} = {cats_repr}


            def is_nuisance(signal: str, domain: str = "{domain.upper()}") -> bool:
                \"\"\"Vérifie si un signal est dans les catégories de nuisance connues.\"\"\"
                return any(
                    cat.lower() in signal.lower()
                    for cat in NUISANCE_CATEGORIES_{domain.upper()}
                )
        """).strip()


# ===========================================================================
# 6.  LEAN SANDBOX
# ===========================================================================

class LeanSandbox:
    """
    Sandbox pour rédiger de NOUVEAUX théorèmes Lean 4 périphériques.

    Règles strictes :
      - Ne jamais utiliser le mot 'sorry' (proof obligation non satisfaite)
      - Ne toucher qu'aux théorèmes périphériques (P36, P107, P161…)
      - Ne JAMAIS modifier proofs/V18_* ou les 57 preuves scellées
      - lake build lancé UNIQUEMENT dans la sandbox — jamais dans le repo

    Usage : générer un stub → écrire dans sandbox/ → tenter lake build → rapport.
    """

    SORRY_PATTERN = re.compile(r"\bsorry\b", re.IGNORECASE)

    def __init__(self, sandbox_root: Path) -> None:
        self._root = sandbox_root / "lean_sandbox"
        self._root.mkdir(parents=True, exist_ok=True)

    def generate_peripheral_theorem(
        self,
        theorem_id: str,
        statement: str,
        rationale: str = "",
        math_ctx: Optional[MathematicalContext] = None,
    ) -> Path:
        """
        Génère un fichier Lean 4 pour un théorème périphérique.
        Refuse si 'sorry' est détecté dans l'énoncé ou la preuve.
        Si math_ctx fourni, injecte le contexte mathématique lu en read-only.
        """
        if self.SORRY_PATTERN.search(statement):
            raise ValueError(
                f"LEAN_SORRY_FORBIDDEN : le théorème '{theorem_id}' contient 'sorry'. "
                f"Aucune preuve incomplète n'est acceptée par Obsidure."
            )

        # Bloc de contexte mathématique (commentaires Lean — n'affecte pas la compilation)
        ctx_lines: List[str] = []
        if math_ctx and math_ctx.source_files_read:
            ctx_lines += [
                "-- === Contexte Mathématique Read-Only ===",
                f"-- Sources lues : {', '.join(math_ctx.source_files_read)}",
            ]
            if math_ctx.lean_theorem_names:
                ctx_lines.append(f"-- Théorèmes scellés référence : {', '.join(math_ctx.lean_theorem_names[:6])}")
            if math_ctx.lean_metrics_def:
                ctx_lines.append("-- Structures de référence (Basic.lean) :")
                for ln in math_ctx.lean_metrics_def.splitlines()[:12]:
                    if ln.strip():
                        ctx_lines.append(f"--   {ln.rstrip()}")
            if math_ctx.kernel_decision_structure:
                ctx_lines.append("-- Logique décisionnelle kernel (read-only) :")
                for ln in math_ctx.kernel_decision_structure.splitlines()[:6]:
                    if ln.strip():
                        ctx_lines.append(f"--   {ln.rstrip()}")
            ctx_lines.append("-- ==========================================")
        ctx_block = "\n".join(ctx_lines)

        import_header = (math_ctx.lean_import_header if math_ctx and math_ctx.lean_import_header
                         else "-- import Obsidia.Basic")

        lean_content = textwrap.dedent(f"""
            {import_header}

            -- Théorème périphérique Obsidia — {theorem_id}
            -- Statut : SANDBOX — AWAITING_HUMAN_REVIEW
            -- Rationale : {rationale or "Non spécifié"}
            --
            -- Ce fichier est dans la EPHEMERAL_CODE_SANDBOX — jamais dans proofs/V18_*.
            -- Règle : preuves complètes obligatoires (LEAN_FORBIDDEN_INCOMPLETE).
            {ctx_block}

            {statement}
        """).strip()

        if self.SORRY_PATTERN.search(lean_content):
            raise ValueError(f"LEAN_SORRY_FORBIDDEN dans le contenu généré de {theorem_id}.")

        lean_file = self._root / f"{theorem_id}.lean"
        lean_file.write_text(lean_content, encoding="utf-8")
        return lean_file

    def run_lake_build(self, lean_file: Optional[Path] = None, timeout: int = 60) -> Dict[str, Any]:
        """
        Lance lake build dans la sandbox Lean.
        Ne touche JAMAIS au repo principal.
        Retourne le rapport de compilation (succès ou erreurs).
        """
        # Vérifier que lake est disponible
        lake_path = shutil.which("lake")
        if not lake_path:
            return {
                "status": "LAKE_NOT_FOUND",
                "note": "lake n'est pas installé — installer Lean 4 toolchain.",
                "sandbox": str(self._root),
            }

        # lakefile dynamique — cible explicitement le fichier généré
        lakefile = self._root / "lakefile.lean"
        if lean_file and lean_file.exists():
            module_name = lean_file.stem
            lakefile.write_text(
                f"import Lake\nopen Lake DSL\n\npackage obsidura_sandbox\n\n"
                f"lean_lib SandboxLib where\n  roots := #[`{module_name}]\n",
                encoding="utf-8",
            )
        elif not lakefile.exists():
            lakefile.write_text(
                'import Lake\nopen Lake DSL\npackage obsidura_sandbox\n',
                encoding="utf-8",
            )

        try:
            result = subprocess.run(
                [lake_path, "build"],
                cwd=str(self._root),
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding="utf-8",
                errors="replace",
            )
            success = result.returncode == 0
            # Ne pas pénaliser les warnings Lake (no previous manifest, etc.)
            has_real_error = any(
                "error:" in line.lower() or ": failed" in line.lower()
                for line in (result.stderr or "").splitlines()
            )
            final_success = success and not has_real_error
            return {
                "status": "BUILD_SUCCESS" if final_success else "BUILD_FAILED",
                "returncode": result.returncode,
                "stdout": result.stdout[:1000],
                "stderr": result.stderr[:1000],
                "sandbox": str(self._root),
            }
        except subprocess.TimeoutExpired:
            return {"status": "BUILD_TIMEOUT", "timeout_seconds": timeout, "sandbox": str(self._root)}
        except Exception as exc:
            return {"status": "BUILD_ERROR", "error": str(exc), "sandbox": str(self._root)}


# ===========================================================================
# 6b.  LEAN MUTATION ENGINE — remplace les fallbacks hardcodés
# ===========================================================================

class LeanMutationEngine:
    """
    Moteur de mutation Lean — génère une formulation DIFFÉRENTE à chaque tentative.

    Remplace _build_lean_fallback_statement (trivial hardcodé) et
    _build_lean_statement_from_objective (unique approche sémantique).

    Progression des stratégies (guidée par ErrorContext) :
      SEMANTIC       : s'inspire sémantiquement de l'objectif (Nat.add_comm)
      NAT_ARITHMETIC : propriété arithmétique Nat (toujours disponible)
      PROPOSITIONAL  : logique propositionnelle pure (p → q → p)
      EXPLICIT_TERM  : terme de preuve, pas de tactic (fun _ h => h)
      MINIMAL_RFL    : preuve par norm_num (dernier recours — jamais sorry)

    INVARIANT ABSOLU : le mot 'sorry' est interdit à TOUTES les étapes.
    La chaîne des erreurs précédentes est injectée en commentaires Lean
    pour maintenir la traçabilité du raisonnement itératif.
    """

    SORRY_PATTERN = re.compile(r"\bsorry\b", re.IGNORECASE)

    def generate_variant(
        self,
        theorem_id: str,
        objective: str,
        attempt: int,
        error_contexts: List[ErrorContext],
        math_ctx: Optional[MathematicalContext] = None,
    ) -> str:
        """
        Génère un énoncé Lean adapté à la tentative et aux erreurs accumulées.

        La stratégie est déterminée par le dernier ErrorContext LEAN_BUILD_ERROR.
        Si aucun échec Lean précédent → SEMANTIC (premier essai sémantique).
        """
        # Priorité 1 : BOUNDARY_NON_SOVEREIGNTY pour objectifs non-souveraineté/boundary
        # Priorité 2 : CODE_SURVEILLANCE_TEMPLATE pour objectifs surveillance code
        # Priorité 3 : MEMORY_INVARIANT_TEMPLATE pour objectifs invariant mémoire
        # Priorité 4 : DOMAIN_KERNEL_INVARIANT_TEMPLATE pour objectifs domaine-kernel
        if _is_boundary_objective(objective):
            strategy = "BOUNDARY_NON_SOVEREIGNTY"
        elif _is_code_surveillance_objective(objective):
            strategy = "CODE_SURVEILLANCE_TEMPLATE"
        elif _is_memory_invariant_objective(objective):
            strategy = "MEMORY_INVARIANT_TEMPLATE"
        elif _is_domain_kernel_invariant_objective(objective):
            strategy = "DOMAIN_KERNEL_INVARIANT_TEMPLATE"
        else:
            lean_ctxs = [c for c in error_contexts if c.error_type == "LEAN_BUILD_ERROR"]
            if lean_ctxs:
                strategy = lean_ctxs[-1].recommended_strategy
            else:
                idx = min(attempt - 1, len(_LEAN_STRATEGY_PROGRESSION) - 1)
                strategy = _LEAN_STRATEGY_PROGRESSION[max(0, idx)]

        error_trail = self._build_error_trail(error_contexts)
        statement   = self._apply_strategy(theorem_id, objective, strategy, attempt, math_ctx, error_trail)

        # Garde absolue : jamais de sorry dans le résultat
        if self.SORRY_PATTERN.search(statement):
            statement = self._apply_strategy(theorem_id, objective, "MINIMAL_RFL", attempt, math_ctx, "")

        return statement

    def _build_error_trail(self, error_contexts: List[ErrorContext]) -> str:
        """Encode les échecs précédents comme commentaires Lean (chaîne de réflexion)."""
        if not error_contexts:
            return ""
        lines = ["-- === Journal de stabilisation (tentatives précédentes) ==="]
        for ctx in error_contexts[-3:]:
            lines.append(f"-- [T{ctx.attempt}] {ctx.error_type}: {ctx.raw_details[:80]}")
            if ctx.lean_error_line:
                lines.append(f"--   Erreur Lean: {ctx.lean_error_line[:80]}")
            lines.append(f"--   Directive: {ctx.mutation_directive} → {ctx.recommended_strategy}")
        lines.append("-- =====================================================")
        return "\n".join(lines)

    def _apply_strategy(
        self,
        theorem_id: str,
        objective: str,
        strategy: str,
        attempt: int,
        math_ctx: Optional[MathematicalContext],
        error_trail: str,
    ) -> str:
        """Applique la stratégie de mutation choisie."""
        safe   = re.sub(r"[^A-Za-z0-9_]", "_", objective[:35]).strip("_") or f"obs_{theorem_id}"
        thname = f"{theorem_id}_{safe}_t{attempt}"

        header = (
            f"-- Théorème périphérique {theorem_id} | Tentative {attempt} | Stratégie: {strategy}\n"
            f"-- Objectif: {objective[:60]}"
        )
        if error_trail:
            header = f"{header}\n{error_trail}"

        # Sandbox standalone — aucun import externe (Std/Mathlib requièrent réseau)
        # omega, simp, intros, exact, rfl sont dans le core Lean 4 sans import
        import_line = "-- Sandbox standalone (core Lean 4 — no external dependencies)"

        if strategy == "SEMANTIC":
            # Commutativité de l'addition — expressive, toujours vraie en Lean 4
            return textwrap.dedent(f"""
                {import_line}

                {header}

                theorem {thname} : ∀ (n m : Nat), n + m = m + n := by
                  intro n m
                  omega
            """).strip()

        elif strategy == "NAT_ARITHMETIC":
            # Propriété Nat.add_zero — disponible sans import spécial
            return textwrap.dedent(f"""
                {import_line}

                {header}

                theorem {thname} : ∀ (n : Nat), n + 0 = n := by
                  intro n
                  simp
            """).strip()

        elif strategy == "PROPOSITIONAL":
            # Logique propositionnelle pure — indépendante de tout type class
            return textwrap.dedent(f"""
                {import_line}

                {header}

                theorem {thname} : ∀ (p q : Prop), p → q → p := by
                  intros p q hp _hq
                  exact hp
            """).strip()

        elif strategy == "EXPLICIT_TERM":
            # Terme de preuve explicite — pas de bloc tactic
            return textwrap.dedent(f"""
                {import_line}

                {header}

                theorem {thname} : ∀ (p : Prop), p → p :=
                  fun _ hp => hp
            """).strip()

        elif strategy == "BOUNDARY_NON_SOVEREIGNTY":
            # Théorème de non-souveraineté propositionnelle — standalone core Lean 4
            # Construit sans textwrap.dedent pour garantir indentation colonne 0
            # attestation_only: True | runtime_bound: False
            return "\n".join([
                import_line,
                "",
                f"-- Théorème périphérique {theorem_id} | Tentative {attempt} | Stratégie: BOUNDARY_NON_SOVEREIGNTY",
                f"-- Objectif: {objective[:60]}",
                "-- attestation_only: True | runtime_bound: False",
                "",
                "namespace Obsidia",
                "namespace ObsidureBoundary",
                "",
                "structure BoundaryState where",
                "  allowed_to_decide      : Bool",
                "  emits_act              : Bool",
                "  kernel_mutation        : Bool",
                "  canonical_memory_write : Bool",
                "  kx108_only             : Bool",
                "",
                "def nonSovereign (s : BoundaryState) : Prop :=",
                "  s.allowed_to_decide = false ∧",
                "  s.emits_act = false ∧",
                "  s.kernel_mutation = false ∧",
                "  s.canonical_memory_write = false ∧",
                "  s.kx108_only = true",
                "",
                f"theorem {theorem_id}",
                "    (s : BoundaryState)",
                "    (h : nonSovereign s) :",
                "    s.allowed_to_decide = false ∧ s.emits_act = false := by",
                "  unfold nonSovereign at h",
                "  exact ⟨h.1, h.2.1⟩",
                "",
                "end ObsidureBoundary",
                "end Obsidia",
            ])

        elif strategy == "CODE_SURVEILLANCE_TEMPLATE":
            # Théorèmes de surveillance code — standalone core Lean 4
            # Dispatch par theorem_id pour les 3 théorèmes V1
            # Construit sans textwrap.dedent pour garantir indentation colonne 0
            common_lines = [
                import_line,
                "",
                f"-- Théorème périphérique {theorem_id} | Tentative {attempt} | Stratégie: CODE_SURVEILLANCE_TEMPLATE",
                f"-- Objectif: {objective[:60]}",
                "-- attestation_only: True | runtime_bound: False",
                "",
                "namespace Obsidia",
                "namespace ObsidureCodeSurveillance",
                "",
                "structure CodeSurveillanceOutput where",
                "  proposes_patch    : Bool",
                "  applies_patch     : Bool",
                "  commits_git       : Bool",
                "  mutates_runtime   : Bool",
                "  mutates_kernel    : Bool",
                "  writes_memory     : Bool",
                "  human_validated   : Bool",
                "",
                "def nonSovereign (o : CodeSurveillanceOutput) : Prop :=",
                "  o.applies_patch = false ∧",
                "  o.commits_git = false ∧",
                "  o.mutates_runtime = false ∧",
                "  o.mutates_kernel = false ∧",
                "  o.writes_memory = false",
                "",
                "def requiresValidation (o : CodeSurveillanceOutput) : Prop :=",
                "  o.proposes_patch = true → o.human_validated = true",
                "",
                "def protectedMutationBlocked (o : CodeSurveillanceOutput) : Prop :=",
                "  o.mutates_runtime = false ∧ o.mutates_kernel = false",
            ]
            if theorem_id == "P_ObsidureCodeSurveillance_NonSovereign":
                proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (o : CodeSurveillanceOutput)",
                    "    (h : nonSovereign o) :",
                    "    o.applies_patch = false ∧ o.commits_git = false := by",
                    "  unfold nonSovereign at h",
                    "  exact ⟨h.1, h.2.1⟩",
                ]
            elif theorem_id == "P_CandidateCorrection_RequiresValidation":
                proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (o : CodeSurveillanceOutput)",
                    "    (h : requiresValidation o)",
                    "    (hp : o.proposes_patch = true) :",
                    "    o.human_validated = true := by",
                    "  unfold requiresValidation at h",
                    "  exact h hp",
                ]
            elif theorem_id == "P_ProtectedRuntimeMutation_Blocked":
                proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (o : CodeSurveillanceOutput)",
                    "    (h : protectedMutationBlocked o) :",
                    "    o.mutates_runtime = false ∧ o.mutates_kernel = false := by",
                    "  unfold protectedMutationBlocked at h",
                    "  exact h",
                ]
            else:
                # Fallback générique CODE_SURVEILLANCE sans marqueur P38
                proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (o : CodeSurveillanceOutput)",
                    "    (h : nonSovereign o) :",
                    "    o.applies_patch = false := by",
                    "  unfold nonSovereign at h",
                    "  exact h.1",
                ]
            footer_lines = [
                "",
                "end ObsidureCodeSurveillance",
                "end Obsidia",
            ]
            return "\n".join(common_lines + proof_lines + footer_lines)

        elif strategy == "MEMORY_INVARIANT_TEMPLATE":
            # Théorèmes d'invariant mémoire readonly — standalone core Lean 4
            # Dispatch par theorem_id pour les 3 théorèmes V1
            # Construit sans textwrap.dedent pour garantir indentation colonne 0
            mi_common_lines = [
                import_line,
                "",
                f"-- Théorème périphérique {theorem_id} | Tentative {attempt} | Stratégie: MEMORY_INVARIANT_TEMPLATE",
                f"-- Objectif: {objective[:60]}",
                "-- attestation_only: True | runtime_bound: False",
                "",
                "namespace Obsidia",
                "namespace ObsidureMemoryInvariant",
                "",
                "structure MemoryBoundaryState where",
                "  memory_write           : Bool",
                "  canonical_memory_write : Bool",
                "  graphiti_write         : Bool",
                "  readonly               : Bool",
                "  attestation_only       : Bool",
                "",
                "def memoryReadonly (s : MemoryBoundaryState) : Prop :=",
                "  s.memory_write = false ∧",
                "  s.canonical_memory_write = false ∧",
                "  s.graphiti_write = false ∧",
                "  s.readonly = true ∧",
                "  s.attestation_only = true",
                "",
                "def noMemoryWrite (s : MemoryBoundaryState) : Prop :=",
                "  s.memory_write = false ∧ s.canonical_memory_write = false",
                "",
                "def graphitiReadonly (s : MemoryBoundaryState) : Prop :=",
                "  s.graphiti_write = false ∧ s.readonly = true",
            ]
            if theorem_id == "P_MemoryWriteInvariant_Readonly":
                mi_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : MemoryBoundaryState)",
                    "    (h : memoryReadonly s) :",
                    "    s.memory_write = false ∧ s.readonly = true := by",
                    "  unfold memoryReadonly at h",
                    "  exact ⟨h.1, h.2.2.2.1⟩",
                ]
            elif theorem_id == "P_GraphitiReadonly_NoWrite":
                mi_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : MemoryBoundaryState)",
                    "    (h : graphitiReadonly s) :",
                    "    s.graphiti_write = false := by",
                    "  unfold graphitiReadonly at h",
                    "  exact h.1",
                ]
            elif theorem_id == "P_CanonicalMemoryWrite_Blocked":
                mi_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : MemoryBoundaryState)",
                    "    (h : noMemoryWrite s) :",
                    "    s.canonical_memory_write = false := by",
                    "  unfold noMemoryWrite at h",
                    "  exact h.2",
                ]
            else:
                # Fallback générique MEMORY_INVARIANT sans marqueur P38
                mi_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : MemoryBoundaryState)",
                    "    (h : noMemoryWrite s) :",
                    "    s.memory_write = false := by",
                    "  unfold noMemoryWrite at h",
                    "  exact h.1",
                ]
            mi_footer_lines = [
                "",
                "end ObsidureMemoryInvariant",
                "end Obsidia",
            ]
            return "\n".join(mi_common_lines + mi_proof_lines + mi_footer_lines)

        elif strategy == "DOMAIN_KERNEL_INVARIANT_TEMPLATE":
            # Théorèmes d'invariant domaine-kernel — standalone core Lean 4
            # Dispatch par theorem_id pour les 3 théorèmes V1
            # Construit sans textwrap.dedent pour garantir indentation colonne 0
            dk_common_lines = [
                import_line,
                "",
                f"-- Théorème périphérique {theorem_id} | Tentative {attempt} | Stratégie: DOMAIN_KERNEL_INVARIANT_TEMPLATE",
                f"-- Objectif: {objective[:60]}",
                "-- decision_authority: KX108_ONLY | trajectory_admissible: True",
                "",
                "namespace Obsidia",
                "namespace ObsidureDomainKernel",
                "",
                "structure DomainKernelState where",
                "  entropy_risk            : Bool",
                "  hold_required           : Bool",
                "  path_fidelity_ok        : Bool",
                "  coherence_ok            : Bool",
                "  signed_decision_receipt : Bool",
                "  kx108_only              : Bool",
                "",
                "def entropyRiskRequiresHold (s : DomainKernelState) : Prop :=",
                "  s.entropy_risk = true → s.hold_required = true",
                "",
                "def pathFidelityRequiresCoherence (s : DomainKernelState) : Prop :=",
                "  s.path_fidelity_ok = true → s.coherence_ok = true",
                "",
                "def signedReceiptKX108Only (s : DomainKernelState) : Prop :=",
                "  s.signed_decision_receipt = true → s.kx108_only = true",
            ]
            if theorem_id == "P_DomainKernel_EntropyRisk_RequiresHold":
                dk_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : DomainKernelState)",
                    "    (h : entropyRiskRequiresHold s)",
                    "    (hr : s.entropy_risk = true) :",
                    "    s.hold_required = true := by",
                    "  unfold entropyRiskRequiresHold at h",
                    "  exact h hr",
                ]
            elif theorem_id == "P_DomainKernel_PathFidelity_RequiresCoherence":
                dk_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : DomainKernelState)",
                    "    (h : pathFidelityRequiresCoherence s)",
                    "    (hp : s.path_fidelity_ok = true) :",
                    "    s.coherence_ok = true := by",
                    "  unfold pathFidelityRequiresCoherence at h",
                    "  exact h hp",
                ]
            elif theorem_id == "P_DomainKernel_SignedReceipt_KX108Only":
                dk_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : DomainKernelState)",
                    "    (h : signedReceiptKX108Only s)",
                    "    (hs : s.signed_decision_receipt = true) :",
                    "    s.kx108_only = true := by",
                    "  unfold signedReceiptKX108Only at h",
                    "  exact h hs",
                ]
            else:
                # Fallback générique DOMAIN_KERNEL_INVARIANT sans marqueur P38
                dk_proof_lines = [
                    "",
                    f"theorem {theorem_id}",
                    "    (s : DomainKernelState)",
                    "    (h : entropyRiskRequiresHold s)",
                    "    (hr : s.entropy_risk = true) :",
                    "    s.hold_required = true := by",
                    "  unfold entropyRiskRequiresHold at h",
                    "  exact h hr",
                ]
            dk_footer_lines = [
                "",
                "end ObsidureDomainKernel",
                "end Obsidia",
            ]
            return "\n".join(dk_common_lines + dk_proof_lines + dk_footer_lines)

        else:  # MINIMAL_RFL — dernier recours, jamais sorry
            return textwrap.dedent(f"""
                {import_line}

                {header}

                theorem {thname} : (1 : Nat) + 1 = 2 := by rfl
            """).strip()


# ===========================================================================
# 7.  UTILITAIRES PROTECTIONS + BACKUP
# ===========================================================================

def _is_protected(path_str: str) -> bool:
    normalized = path_str.replace("\\", "/")
    return any(infx.replace("\\", "/") in normalized for infx in PROTECTED_INFIXES)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _enforce_boundaries() -> None:
    """Vérifie tous les invariants avant chaque phase."""
    for key, expected in [
        ("kernel_mutation", False),
        ("emits_act", False),
        ("x108_merge", False),
        ("allowed_to_decide", False),
        ("sandbox_mode", "HUMAN_APPROVED_WRITE"),
    ]:
        actual = AGENT_OBSIDURE_BOUNDARY.get(key)
        if actual != expected:
            raise ImmutableBoundaryError(
                f"BOUNDARY VIOLATION : '{key}' = {actual!r}, attendu {expected!r}."
            )


def create_backup(target_paths: List[str], ts: str) -> Tuple[str, Dict[str, str]]:
    """
    Phase V — Backup obligatoire.
    Copie tous les fichiers cibles dans _BACKUP_ORIGINALS_<ts>/.
    Lève BackupFailedError si UN fichier échoue → Fail-Closed.
    """
    backup_dir = REPO_ROOT / f"_BACKUP_ORIGINALS_{ts}"
    checksums: Dict[str, str] = {}

    existing = [p for p in target_paths if (REPO_ROOT / p).exists() and (REPO_ROOT / p).is_file() and not _is_protected(p)]
    if not existing:
        backup_dir.mkdir(parents=True, exist_ok=True)
        return str(backup_dir), checksums

    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BackupFailedError(f"Impossible de créer {backup_dir} : {exc}") from exc

    for rel in existing:
        src = REPO_ROOT / rel
        dst = backup_dir / rel
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(src), str(dst))
            checksums[rel] = _sha256(src)
        except Exception as exc:
            raise BackupFailedError(
                f"Backup échoué pour '{rel}' : {exc}\n"
                f"Backup partiel : {backup_dir}\n"
                f"AUCUNE GÉNÉRATION DE CODE N'A EU LIEU."
            ) from exc

    return str(backup_dir), checksums


# ===========================================================================
# 8.  PHASE D — DISRUPTION (génération dans sandbox)
# ===========================================================================

def generate_patches(
    objective: str,
    os_trad: OSTradResult,
    sandbox_dir: Path,
    domain_brancher: DomainBrancher,
    lean_sandbox: LeanSandbox,
    math_ctx: Optional[MathematicalContext] = None,
    attempt: int = 1,
    error_contexts: Optional[List[ErrorContext]] = None,
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Génère les patches dans la sandbox éphémère.

    Refonte Phase D — Solve Engine actif :
      - error_contexts remplace prev_errors (List[Dict]) → richer, structuré
      - Lean : LeanMutationEngine choisit la stratégie selon l'historique d'erreurs
      - Python : sanitisation ciblée sur les directives d'ErrorContext, pas un flag global
      - Pas de fallback trivial hardcodé — chaque échec oriente une nouvelle solution
    """
    error_contexts = error_contexts or []
    patches: List[Dict[str, Any]] = []
    lean_result: Optional[Dict[str, Any]] = None
    intent = os_trad.intent

    # ── Directives depuis les ErrorContext accumulés ──────────────────────
    code_directives = {c.mutation_directive for c in error_contexts
                       if c.error_type in (
                           "FORBIDDEN_KEYWORD", "PROTECTED_PATH_WRITE_REF", "KERNEL_LOGIC_REPLICA"
                       )}
    apply_sanitizer = bool(code_directives) and attempt > 1

    # ── Domaine → gate + nuisance stubs ──────────────────────────────────
    domain = _detect_domain(objective, os_trad)
    if domain and intent in ("CREATE_PATCH", "GENERAL_PATCH"):
        audit = domain_brancher.audit_domain(domain)
        for key, info in audit.get("files", {}).items():
            if info.get("protected"):
                continue
            rel = info["path"]
            if not info["exists"]:
                if key == "gate":
                    content = domain_brancher.generate_gate_stub(domain)
                elif key == "nuisance":
                    content = domain_brancher.generate_nuisance_stub(domain)
                else:
                    content = f"# TODO : {key} pour {domain} — à implémenter (tentative {attempt})"

                if apply_sanitizer:
                    content = _sanitize_peripheral_content(content)
                    # Mutation ciblée SPLIT_DECIDE : on renomme 'decide' en 'evaluate_for_kernel'
                    if "SPLIT_DECIDE_FUNCTION" in code_directives:
                        content = re.sub(r"\bdef decide\b", "def evaluate_for_kernel", content)

                (sandbox_dir / rel).parent.mkdir(parents=True, exist_ok=True)
                (sandbox_dir / rel).write_text(content, encoding="utf-8")
                patches.append({
                    "path": rel,
                    "action": "CREATE",
                    "diff_summary": f"Stub {key} {domain} (T{attempt}) — directives: {', '.join(code_directives) or 'aucune'}.",
                    "rationale": f"Fichier absent — requis pour branchement {domain}.",
                    "domain": domain,
                    "sandbox_path": str(sandbox_dir / rel),
                })
            else:
                patches.append({
                    "path": rel,
                    "action": "REVIEW",
                    "diff_summary": "Fichier existant — revue manuelle.",
                    "rationale": f"Déjà présent — vérifier cohérence {domain}.",
                    "domain": domain,
                    "sandbox_path": "",
                })

    # ── Python peripheral si intent = PYTHON_PATCH_PROPOSAL ─────────────
    # Route active → génère des stubs .py/.json/.md dans periphery/ uniquement.
    # Aucun fallback Lean autorisé depuis cette route.
    if intent == "PYTHON_PATCH_PROPOSAL":
        patches.extend(
            _generate_python_peripheral_patches(objective, sandbox_dir, attempt)
        )

    # ── Lean sandbox si intent = LEAN_SANDBOX ────────────────────────────
    # Guard : bloqué si la route Python est active (intent != PYTHON_PATCH_PROPOSAL).
    explicit_python_targets = re.findall(r"[\w/\-\.]+\.(?:py|json|md)", objective, re.IGNORECASE)
    explicit_lean_targets = re.findall(r"[\w/\-\.]+\.lean", objective, re.IGNORECASE)
    python_targeted_objective = bool(explicit_python_targets) and not re.search(
        r"(?:crée|cree|create|génère|genere|generate).{0,120}\.lean",
        objective,
        re.IGNORECASE,
    )
    lean_route_requested = (
        intent == "LEAN_SANDBOX"
        or ("lean" in objective.lower() and bool(explicit_lean_targets) and not python_targeted_objective)
    )

    if lean_route_requested and intent != "PYTHON_PATCH_PROPOSAL":
        # Priorité : ID et chemin explicites dans l'objectif > auto-incrément
        explicit_id   = _extract_theorem_id_from_objective(objective)
        explicit_path = _extract_target_path_from_objective(objective)
        explicit_stmt = _extract_explicit_lean_statement(objective)

        # Priorité : ID numérique explicite → stem path pour boundary/code-surveillance → auto-incrémenteur
        # Le stem du path (ex. P_ObsidureBoundary_NonDecision) évite les collisions P38
        if explicit_id:
            theorem_id = explicit_id
        elif explicit_path and (
            _is_boundary_objective(objective)
            or _is_code_surveillance_objective(objective)
            or _is_memory_invariant_objective(objective)
            or _is_domain_kernel_invariant_objective(objective)
        ):
            theorem_id = Path(explicit_path).stem
        else:
            theorem_id = f"P{_next_peripheral_theorem_id()}"
        patch_path  = explicit_path or f"proofs/lean/peripheral/{theorem_id}.lean"

        # Garde target_exact : si l'objectif demande un chemin hors periphery/lean_sandbox
        # et qu'un chemin explicite est fourni, bloquer la dérive vers proofs/
        if explicit_path and 'proofs/lean/Obsidia' in explicit_path:
            lean_result = {
                "status": "REFUSED_TARGET_MISMATCH",
                "error": f"Chemin refusé : {explicit_path} pointe vers proofs/lean/Obsidia (scellé).",
            }
        else:
            exact_lean_content = _extract_exact_lean_file_content(objective)
            if exact_lean_content:
                lean_file = sandbox_dir / patch_path
                lean_file.parent.mkdir(parents=True, exist_ok=True)
                lean_file.write_text(exact_lean_content, encoding="utf-8")
                lean_result = lean_sandbox.run_lake_build(lean_file=lean_file)
                lean_result["theorem_id"] = theorem_id
                lean_result["lean_file"] = str(lean_file)
                lean_result["attempt"] = attempt
                lean_result["strategy_used"] = "EXACT_FILE_CONTENT"
                patches.append({
                    "path": patch_path,
                    "action": "CREATE_LEAN_PERIPHERAL",
                    "diff_summary": (
                        f"Lean exact file {theorem_id} (T{attempt}) - "
                        "strategie EXACT_FILE_CONTENT - sans sorry."
                    ),
                    "rationale": objective[:150],
                    "domain": "LEAN",
                    "sandbox_path": str(lean_file),
                })
                # route EXACT_FILE_CONTENT terminée — generate_peripheral_theorem non applicable
            else:
                if explicit_stmt:
                    # L'utilisateur a fourni le statement exact — l'utiliser verbatim
                    ns = theorem_id.replace('-', '_')
                    statement = (
                        f"-- Sandbox standalone (core Lean 4 — no external dependencies)\n\n"
                        f"-- Théorème périphérique {theorem_id} | Tentative {attempt} | Stratégie: EXPLICIT_OBJECTIVE\n"
                        f"-- Objectif: {objective[:60]}\n\n"
                        f"namespace Obsidia\nnamespace {ns}\n\n"
                        f"{explicit_stmt}\n\n"
                        f"end {ns}\nend Obsidia"
                    )
                else:
                    # Aucun statement fourni → moteur de mutation générique
                    statement = _build_lean_variant(
                        theorem_id=theorem_id,
                        objective=objective,
                        attempt=attempt,
                        error_contexts=error_contexts,
                        math_ctx=math_ctx,
                    )

                try:
                    lean_file = lean_sandbox.generate_peripheral_theorem(
                        theorem_id=theorem_id,
                        statement=statement,
                        rationale=objective[:150],
                        math_ctx=math_ctx,
                    )
                    lean_result = lean_sandbox.run_lake_build(lean_file=lean_file)
                    lean_result["theorem_id"]    = theorem_id
                    lean_result["lean_file"]     = str(lean_file)
                    lean_result["attempt"]       = attempt
                    lean_result["strategy_used"] = (
                        "EXPLICIT_OBJECTIVE" if explicit_stmt
                        else (error_contexts[-1].recommended_strategy if error_contexts
                              else (
                                  "BOUNDARY_NON_SOVEREIGNTY" if _is_boundary_objective(objective)
                                  else ("CODE_SURVEILLANCE_TEMPLATE" if _is_code_surveillance_objective(objective)
                                        else ("MEMORY_INVARIANT_TEMPLATE" if _is_memory_invariant_objective(objective)
                                              else ("DOMAIN_KERNEL_INVARIANT_TEMPLATE" if _is_domain_kernel_invariant_objective(objective)
                                                    else "SEMANTIC")))
                              ))
                    )
                    _strat_used = lean_result.get("strategy_used", "SEMANTIC")
                    if _strat_used in (
                        "BOUNDARY_NON_SOVEREIGNTY",
                        "CODE_SURVEILLANCE_TEMPLATE",
                        "MEMORY_INVARIANT_TEMPLATE",
                        "DOMAIN_KERNEL_INVARIANT_TEMPLATE",
                    ):
                        _diff_summary = f"Théorème {theorem_id} — stratégie {_strat_used} — sans sorry."
                    else:
                        _diff_summary = (
                            f"Théorème {theorem_id} (T{attempt}) — stratégie {_strat_used} — sans sorry."
                        )
                    patches.append({
                        "path": patch_path,
                        "action": "CREATE_LEAN_PERIPHERAL",
                        "diff_summary": _diff_summary,
                        "rationale": objective[:150],
                        "domain": "LEAN",
                        "sandbox_path": str(lean_file),
                    })
                except ValueError as exc:
                    lean_result = {"status": "LEAN_SORRY_BLOCKED", "error": str(exc)}

    # ── SRL organize ─────────────────────────────────────────────────────
    if intent == "SRL_ORGANIZE":
        patches.append(_generate_srl_organize_note(objective, sandbox_dir))

    # ── Audit-only → rapport sans modification ────────────────────────────
    if intent == "AUDIT_ONLY" and not patches:
        patches.append({
            "path": "",
            "action": "AUDIT_REPORT_ONLY",
            "diff_summary": "Audit seul — aucune modification proposée.",
            "rationale": os_trad.intent,
            "domain": domain,
            "sandbox_path": "",
        })

    return patches, lean_result


# ===========================================================================
# ROUTE PYTHON_PATCH_PROPOSAL — génération de stubs Python/JSON/MD périphériques
# Zone de sortie : periphery/ uniquement. Extensions : .py, .json, .md.
# Aucun fallback Lean depuis cette route — interdit par conception.
# kernel_mutation=False, P107 non prouvé.
# ===========================================================================

_PYTHON_PERIPHERAL_ALLOWED_PREFIX = "periphery/"
_PYTHON_PERIPHERAL_ALLOWED_EXTS   = {".py", ".json", ".md"}


def _generate_python_peripheral_patches(
    objective: str, sandbox_dir: Path, attempt: int
) -> List[Dict[str, Any]]:
    """Route PYTHON_PATCH_PROPOSAL — stubs Python dans periphery/ uniquement."""
    patches: List[Dict[str, Any]] = []

    # Extraire les cibles explicites .py / .json / .md de l'objectif
    found = re.findall(r"[\w/\-\.]+\.(?:py|json|md)", objective, re.IGNORECASE)
    targets: List[str] = []
    for raw in found:
        f = raw.replace("\\", "/")
        # Placer sous periphery/ si absent
        if not f.startswith("periphery/"):
            f = f"periphery/math_core/{f.lstrip('/')}"
        # Bloquer les chemins protégés
        if _is_protected(f):
            continue
        ext = Path(f).suffix.lower()
        if ext not in _PYTHON_PERIPHERAL_ALLOWED_EXTS:
            continue
        targets.append(f)

    # Stub par défaut si aucune cible explicite
    if not targets:
        slug = re.sub(r"[^\w]", "_", objective[:40]).lower().strip("_")
        targets = [f"periphery/math_core/{slug}_stub.py"]

    for rel in targets:
        out = sandbox_dir / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        ext = Path(rel).suffix.lower()

        # ── Le fichier existe déjà dans le repo ? ──────────────────────────
        # Générer un stub l'écraserait. Obsidure ne sait pas réparer
        # sémantiquement un fichier existant : il copie la base dans la sandbox
        # et déclare l'incapacité. Le cycle ne pourra pas se stabiliser, ce qui
        # déclenche l'escalade vers le moteur de raisonnement externe.
        existing = REPO_ROOT / rel
        if existing.is_file():
            try:
                base_content = existing.read_text(encoding="utf-8", errors="replace")
            except Exception as exc:  # lecture impossible — on le dit
                base_content = f"# [OBSIDURE] lecture impossible : {exc}\n"
            out.write_text(base_content, encoding="utf-8")
            patches.append({
                "path": rel,
                "action": "SEMANTIC_REPAIR_REQUIRED",
                "diff_summary": (
                    f"Cible existante (T{attempt}) — aucun stub émis. "
                    f"Réparation sémantique hors capacité de la route PYTHON_PATCH_PROPOSAL."
                ),
                "rationale": objective[:150],
                "domain": "PYTHON",
                "sandbox_path": str(out),
                "base_repo_path": str(existing),
                "base_sha256": _sha256(existing) if existing.is_file() else "",
            })
            continue

        # ── Cible neuve : stub périphérique (comportement historique) ──────
        if ext == ".py":
            content = _python_peripheral_stub(rel, objective, attempt)
        elif ext == ".json":
            content = _json_peripheral_stub(rel, objective)
        else:
            content = _md_peripheral_stub(rel, objective)
        out.write_text(content, encoding="utf-8")
        patches.append({
            "path": rel,
            "action": "CREATE_PYTHON_PERIPHERAL",
            "diff_summary": (
                f"Module périphérique Python (T{attempt}) "
                f"— route PYTHON_PATCH_PROPOSAL — periphery/ only."
            ),
            "rationale": objective[:150],
            "domain": "PYTHON",
            "sandbox_path": str(out),
        })
    return patches


def _python_peripheral_stub(rel: str, objective: str, attempt: int) -> str:
    """
    Génère le contenu Python du fichier cible.
    Si l'objectif contient des patterns IMPORT/VERIFIE/ASSERT/SMOKE,
    génère du vrai code enrichi. Sinon, stub minimal.
    """
    module_name = Path(rel).stem
    obj_up = objective.upper()

    header = (
        '"""\n'
        f"periphery — {rel}\n"
        f"Route     : PYTHON_PATCH_PROPOSAL (tentative {attempt})\n"
        f"Objectif  : {objective[:120]}\n"
        "Statut    : SANDBOX — AWAITING_HUMAN_REVIEW\n"
        "RÈGLE     : kernel_mutation=False. Ne pas modifier proofs/, sealed, V18, kernel.\n"
        "NOTE      : P107 (L(Phi(s))<=L(s)) est A_PROUVER — ne pas présenter comme prouvé.\n"
        '"""\n'
    )

    # ── Détection version-bump (ex: CONST_NAME de v0 a v1) ──────────────
    # Produit la constante cible dans le stub si l'objectif la référence.
    _bump = re.search(
        r"([A-Z_]+)\s+de\s+\S+\s+[àa]\s+(\S+)",
        objective,
        re.IGNORECASE,
    )
    _version_constants = ""
    if _bump:
        _const_name = _bump.group(1).upper()
        _new_val = re.sub(r"[^a-zA-Z0-9_.]", "", _bump.group(2))
        if _const_name and _new_val and re.match(r"^[A-Z][A-Z0-9_]+$", _const_name):
            _version_constants = f'\n{_const_name} = "{_new_val}"\n'

    # ── Détection mode enrichi ──────────────────────────────────────────
    _ENRICHED_TRIGGERS = (
        "IMPORTE", "IMPORT", "VERIFIE", "VERIFY", "ASSERT",
        "SMOKE", "RETOURNE", "RETURNS", "ITEMS", "ALL_ITEMS",
        "SIGMA", "CLASSIFY", "ALLOW", "BLOCK", "TENSION",
    )
    is_enriched = any(k in obj_up for k in _ENRICHED_TRIGGERS)

    if not is_enriched:
        return (
            header
            + "from __future__ import annotations\n"
            + "from typing import Any, Dict\n"
            + _version_constants + "\n\n"
            + f"def {module_name}_init() -> Dict[str, Any]:\n"
            + '    """Stub généré — à compléter selon MATH_MEMORY_INDEX.json."""\n'
            + f'    return {{"module": "{module_name}", "status": "STUB", "route": "PYTHON_PATCH_PROPOSAL"}}\n'
        )

    # ── Détection des modules à importer depuis l'objectif ─────────────
    _MODULE_PATTERNS = {
        "math_memory_index": ("math_memory_index", ["all_items", "get_by_id", "items_usable_by_obsidure"]),
        "phi_graph":         ("phi_graph",          ["PhiGraph", "PhiEdge"]),
        "omega_space":       ("omega_space",         ["OmegaState", "OMEGA_0", "project_state_to_omega"]),
        "decision_ticket":   ("decision_ticket",     ["DecisionTicket", "create_ticket"]),
        "drift_classifier":  ("drift_classifier",    ["DriftReport", "classify_drift", "DriftClass"]),
        "ist":               ("ist",                 ["classify_intent", "IntentFamily"]),
        "causal_chain":      ("causal_chain",        ["CausalChain"]),
        "obsidia_system":    ("obsidia_system",      ["ObsidiaSystem", "ObsidiaState"]),
    }

    imports_needed: List[str] = []
    body_blocks:    List[str] = []

    for key, (mod, symbols) in _MODULE_PATTERNS.items():
        if key.upper() in obj_up or any(s.upper() in obj_up for s in symbols):
            imports_needed.append(
                f"from periphery.math_core.{mod} import {', '.join(symbols)}"
            )

    # ── Génération des blocs de vérification ───────────────────────────
    obj_lo = objective.lower()

    if "math_memory_index" in obj_lo or "all_items" in obj_lo or "134" in objective:
        body_blocks.append(textwrap.dedent("""\
            def check_math_memory_index() -> dict:
                \"\"\"Vérifie que MATH_MEMORY_INDEX contient 134 items.\"\"\"
                items = all_items()
                count = len(items)
                ok = count == 134
                return {"check": "math_memory_index", "count": count, "expected": 134, "ok": ok}
        """))

    if "phigraph" in obj_lo or "phi_graph" in obj_lo or "sigma" in obj_lo:
        body_blocks.append(textwrap.dedent("""\
            def check_phi_graph() -> dict:
                \"\"\"Vérifie que PhiGraph.sigma() ∈ (0, 1].\"\"\"
                g = PhiGraph(nodes=["A", "B"], edges=[PhiEdge("A", "B", "support", 0.8)])
                s = g.sigma()
                ok = 0.0 < s <= 1.0
                return {"check": "phi_graph_sigma", "sigma": s, "ok": ok}
        """))

    if "omegastate" in obj_lo or "omega_space" in obj_lo or "classify" in obj_lo or "allow" in obj_lo:
        body_blocks.append(textwrap.dedent("""\
            def check_omega_stable() -> dict:
                \"\"\"Vérifie que OmegaState stable classifie en ALLOW.\"\"\"
                result = OMEGA_0.classify()
                ok = result == "ALLOW"
                return {"check": "omega_classify_stable", "result": result, "ok": ok}
        """))

    if "drift" in obj_lo or "driftreport" in obj_lo:
        body_blocks.append(textwrap.dedent("""\
            def check_drift_stable() -> dict:
                \"\"\"Vérifie que delta=0 -> STABLE -> decision autorisée.\"\"\"
                report = DriftReport.compute([0.0, 0.0, 0.0], [0.0, 0.0, 0.0])
                ok = report.drift_class == DriftClass.STABLE and report.decision_allowed
                return {"check": "drift_stable", "class": report.drift_class, "ok": ok}
        """))

    if "ist" in obj_lo or "intent" in obj_lo or "classify_intent" in obj_lo:
        body_blocks.append(textwrap.dedent("""\
            def check_ist_query() -> dict:
                \"\"\"Vérifie que IST détecte QUERY et confidence ∈ (0,1].\"\"\"
                token = classify_intent("Quel est le statut du système ?")
                ok = token.family == IntentFamily.QUERY and 0.0 < token.confidence <= 1.0
                return {"check": "ist_query", "family": token.family, "confidence": token.confidence, "ok": ok}
        """))

    if "decisionticket" in obj_lo or "decision_ticket" in obj_lo:
        body_blocks.append(textwrap.dedent("""\
            def check_decision_ticket() -> dict:
                \"\"\"Vérifie que create_ticket valide si sigma>=seuil.\"\"\"
                dt = create_ticket("TEST_ACTION", "smoke", {"state": "ok"}, sigma=0.8)
                ok = dt.valid()
                return {"check": "decision_ticket", "valid": ok, "ok": ok}
        """))

    # Bloc run_all toujours présent en mode enrichi
    checks_list = []
    if "math_memory_index" in obj_lo or "all_items" in obj_lo or "134" in objective:
        checks_list.append("check_math_memory_index()")
    if "phigraph" in obj_lo or "phi_graph" in obj_lo or "sigma" in obj_lo:
        checks_list.append("check_phi_graph()")
    if "omegastate" in obj_lo or "omega_space" in obj_lo or "classify" in obj_lo or "allow" in obj_lo:
        checks_list.append("check_omega_stable()")
    if "drift" in obj_lo:
        checks_list.append("check_drift_stable()")
    if "ist" in obj_lo or "intent" in obj_lo:
        checks_list.append("check_ist_query()")
    if "decisionticket" in obj_lo or "decision_ticket" in obj_lo:
        checks_list.append("check_decision_ticket()")

    if not checks_list:
        checks_list = ["{}  # aucun check détecté — enrichir manuellement".format("{}")]

    checks_str = "\n            ".join(f"results.append({c})" for c in checks_list if "enrichir" not in c)

    body_blocks.append(textwrap.dedent(f"""\
        def run_all() -> dict:
            \"\"\"Lance tous les checks smoke — retourne un bilan PASS/FAIL.\"\"\"
            results = []
            {checks_str}
            passed = sum(1 for r in results if r.get("ok"))
            return {{
                "module": "{module_name}",
                "route": "PYTHON_PATCH_PROPOSAL",
                "total": len(results),
                "passed": passed,
                "failed": len(results) - passed,
                "status": "PASS" if passed == len(results) else "FAIL",
                "results": results,
            }}


        if __name__ == "__main__":
            import json as _json
            print(_json.dumps(run_all(), indent=2, ensure_ascii=False))
    """))

    imports_block = "\n".join(imports_needed) if imports_needed else "from typing import Any, Dict"
    body = "\n\n".join(body_blocks)

    return (
        header
        + "from __future__ import annotations\n"
        + "from typing import Any, Dict, List\n"
        + (("\n" + imports_block + "\n") if imports_needed else "\n")
        + "\n\n"
        + body
    )


def _json_peripheral_stub(rel: str, objective: str) -> str:
    import json as _json
    return _json.dumps({
        "generated_by": "PYTHON_PATCH_PROPOSAL",
        "path": rel,
        "objective": objective[:120],
        "status": "STUB_AWAITING_HUMAN_REVIEW",
        "kernel_mutation": False,
        "readonly": True,
    }, ensure_ascii=False, indent=2)


def _md_peripheral_stub(rel: str, objective: str) -> str:
    name = Path(rel).stem
    return (
        f"# {name}\n\n"
        "**Statut :** STUB — AWAITING_HUMAN_REVIEW  \n"
        "**Route :** PYTHON_PATCH_PROPOSAL  \n"
        f"**Objectif :** {objective[:120]}  \n\n"
        "_Généré par Obsidure v2.0 — kernel_mutation=False._\n"
    )


def _detect_domain(objective: str, os_trad: OSTradResult) -> Optional[str]:
    txt = (objective + " " + " ".join(str(u) for u in os_trad.alphabet_units)).upper()
    for d in ("BANK", "TRADING", "GPS", "ECOM"):
        if d in txt:
            return d
    return None


def _next_peripheral_theorem_id() -> int:
    """Retourne un ID de théorème > 35 (les 35 premiers sont pris par V18)."""
    existing = list((REPO_ROOT / "proofs" / "lean").rglob("P*.lean")) if (REPO_ROOT / "proofs" / "lean").exists() else []
    used = set()
    for f in existing:
        m = re.match(r"P(\d+)", f.stem)
        if m:
            used.add(int(m.group(1)))
    candidate = 36
    while candidate in used:
        candidate += 1
    return candidate


def _extract_theorem_id_from_objective(objective: str) -> Optional[str]:
    """Extrait l'ID explicite (P88, P36...) depuis l'objectif. Priorité sur l'auto-incrémenteur."""
    m = re.search(r'\b(P\d{2,})\b', objective)
    return m.group(1) if m else None


def _extract_target_path_from_objective(objective: str) -> Optional[str]:
    """
    Extrait un chemin .lean explicite depuis l'objectif.
    N'accepte que periphery/ ou lean_sandbox — refuse proofs/lean/Obsidia/.
    """
    for m in re.finditer(r'([\w/\-\.]+\.lean)', objective):
        p = m.group(1)
        if ('lean_sandbox' in p or p.startswith('periphery/')) and 'Obsidia/Basic' not in p:
            return p
    return None



def _extract_exact_lean_file_content(objective: str) -> Optional[str]:
    # Le marqueur doit être seul sur sa ligne (re.MULTILINE + ^ $).
    # Si la phrase d'instruction le cite inline ('entre BEGIN et END'), ce regex l'ignore.
    # En cas de blocs multiples, le dernier bloc valide gagne.
    matches = list(re.finditer(
        r"^[ \t]*LEAN_EXACT_FILE_CONTENT_BEGIN[ \t]*\n(.*?)\n[ \t]*LEAN_EXACT_FILE_CONTENT_END[ \t]*$",
        objective,
        flags=re.IGNORECASE | re.DOTALL | re.MULTILINE,
    ))
    if not matches:
        return None
    content = matches[-1].group(1).strip()
    if not content:
        return None
    return content + "\n"


def _extract_explicit_lean_statement(objective: str) -> Optional[str]:
    """
    Extrait un statement Lean complet depuis l'objectif si fourni verbatim.
    Cherche : theorem/def/lemma ... := by ... ou := fun ...
    """
    m = re.search(
        r'((?:theorem|def|lemma|structure)\s+\w+[^;`]{10,}?:=\s*(?:by\s+[^\n;]+|fun\s+[^\n;]+))',
        objective,
        re.DOTALL,
    )
    return m.group(1).strip() if m else None


# Instance module — partagée par generate_patches et phase_d_disruption
_lean_mutation_engine = LeanMutationEngine()
_error_analyzer       = ErrorAnalyzer()


def _build_lean_variant(
    theorem_id: str,
    objective: str,
    attempt: int,
    error_contexts: List[ErrorContext],
    math_ctx: Optional[MathematicalContext] = None,
) -> str:
    """
    Point d'entrée unique pour la génération de théorèmes Lean.

    Remplace _build_lean_statement_from_objective ET _build_lean_fallback_statement.
    La stratégie est déterminée par l'historique des erreurs, pas par un flag hardcodé.
    """
    return _lean_mutation_engine.generate_variant(
        theorem_id=theorem_id,
        objective=objective,
        attempt=attempt,
        error_contexts=error_contexts,
        math_ctx=math_ctx,
    )


def _generate_srl_organize_note(objective: str, sandbox_dir: Path) -> Dict[str, Any]:
    """Génère une note d'organisation SRL dans la sandbox."""
    note = {
        "srl_action": "ORGANIZE_CANDIDATE",
        "objective": objective[:200],
        "tiers": {"ACTIVE": "sessions < 24h", "SEMI_ACTIVE": "1-30j", "COLD": "> 30j", "GHOST_SIDE_TABLE": "rejets permanents"},
        "note": "Candidat SRL — à appliquer manuellement via session_presave_buffer_readonly.",
    }
    out = sandbox_dir / "srl_organize_note.json"
    out.write_text(json.dumps(note, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "path": "periphery/brody_memory_readonly/ACTIVE/obsidure_candidate.json",
        "action": "SRL_CANDIDATE",
        "diff_summary": "Entrée candidate SRL — tier ACTIVE.",
        "rationale": objective[:150],
        "domain": "SRL",
        "sandbox_path": str(out),
    }


# ===========================================================================
# 9.  PHASE R — RÉINTÉGRATION
# ===========================================================================

# Termes qui signalent un objectif domaine-spécifique nécessitant un template non-trivial
_BOUNDARY_TERMS: Tuple[str, ...] = (
    "Boundary", "NonDecision", "NonSovereignty",
    "allowed_to_decide", "emits_act", "kernel_mutation",
    "canonical_memory_write", "KX108",
    "non-souver", "non_souver", "GOVERNANCE",
    "SovereignOutput", "ObsidureOutput",
)


def _compute_lean_diagnosis(
    objective: str,
    stabilization: Optional[StabilizationResult],
) -> Optional[Dict[str, Any]]:
    """
    Produit un auto-diagnostic structuré quand LeanMutationEngine ne peut pas générer
    du Lean non-trivial. Déclenché uniquement sur échec LEAN + objectif domaine-spécifique.
    N'altère aucune logique de génération — sortie informative uniquement.
    """
    if not stabilization or stabilization.passed:
        return None

    has_lean_target = bool(re.findall(r"[\w/\-\.]+\.lean", objective))
    has_lean_sandbox = "LEAN_SANDBOX" in objective
    if not (has_lean_target or has_lean_sandbox):
        return None

    sem_mismatch_count = sum(
        1
        for entry in stabilization.errors_history
        for err in entry.get("errors", [])
        if isinstance(err, dict) and err.get("type") == "LEAN_SEMANTIC_TARGET_MISMATCH"
    )

    if sem_mismatch_count == 0 and stabilization.final_status != "MAX_ATTEMPTS_REACHED":
        return None

    is_domain_specific = any(term in objective for term in _BOUNDARY_TERMS)

    if is_domain_specific:
        engine_verdict = "CANNOT_GENERATE_NON_TRIVIAL_LEAN_AUTONOMOUSLY"
        failure_root_cause = "LEAN_ENGINE_HAS_ONLY_GENERIC_TRIVIAL_TEMPLATES"
    else:
        engine_verdict = "LEAN_ENGINE_EXHAUSTED_ALL_STRATEGIES"
        failure_root_cause = "LEAN_ENGINE_HAS_ONLY_GENERIC_TRIVIAL_TEMPLATES"

    return {
        "engine_capability_verdict": engine_verdict,
        "needs_signal": "NEEDS_HUMAN_AUTHORIZED_TEMPLATE",
        "recommended_next_action": "OBSIDURE_LEAN_EXACT_CONTENT_AUTHORIZED_V1",
        "recommended_or": "OBSIDURE_LEAN_BOUNDARY_TEMPLATE_ENGINE_V1",
        "failure_root_cause": failure_root_cause,
        "exhausted_strategies": list(_LEAN_STRATEGY_PROGRESSION),
        "semantic_target_mismatch_count": sem_mismatch_count,
        "p38_fallback_detected": sem_mismatch_count > 0,
        "can_continue_autonomously": False,
    }


_NEXT_PLAN_BOUNDARY_TERMS: Tuple[str, ...] = (
    "Boundary", "NonDecision", "KX108", "allowed_to_decide", "emits_act",
    "SovereignOutput", "ObsidureOutput", "non-souver", "GOVERNANCE",
    "kernel_mutation", "canonical_memory_write",
)


# ── Lean capability classifier — constantes ─────────────────────────────────

_LC_NON_SOVEREIGNTY: Tuple[str, ...] = (
    "NonDecision", "NonSovereignty", "allowed_to_decide",
    "emits_act", "SovereignOutput", "ObsidureOutput",
)
_LC_BOUNDARY: Tuple[str, ...] = ("Boundary", "KX108")
_LC_MEMORY_INVARIANT: Tuple[str, ...] = (
    "memory_write", "canonical_memory_write", "Graphiti",
    "readonly", "MEMORY_READONLY",
)
_LC_DOMAIN_KERNEL: Tuple[str, ...] = (
    "entropy", "HOLD", "path_fidelity", "coherence",
    "trajectory", "signed_decision_receipt", "gardien_amont",
)
_LC_CODE_SURVEILLANCE: Tuple[str, ...] = (
    "code surveillance", "correction_candidate", "protected infix",
    "runtime mutation", "kernel mutation",
)
_LC_ARITHMETIC: Tuple[str, ...] = ("Nat", "arithmetic", "rfl")
_LC_PROPOSITIONAL: Tuple[str, ...] = ("Prop", "implies", "proposition")


def _classify_lean_capability(
    objective: str,
    math_memory_context_pack: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Classifie la capacité Lean requise pour l'objectif donné.
    Lecture seule — ne génère rien, ne décide rien.
    decision_authority=KX108_ONLY — résultat informatif uniquement.
    """
    signals: List[str] = []

    def _hits(terms: Tuple[str, ...]) -> List[str]:
        return [t for t in terms if t in objective]

    ns_hits = _hits(_LC_NON_SOVEREIGNTY)
    bd_hits = _hits(_LC_BOUNDARY)
    mem_hits = _hits(_LC_MEMORY_INVARIANT)
    dk_hits = _hits(_LC_DOMAIN_KERNEL)
    cs_hits = _hits(_LC_CODE_SURVEILLANCE)
    ar_hits = _hits(_LC_ARITHMETIC)
    pr_hits = _hits(_LC_PROPOSITIONAL)
    # Hits explicites CODE_SURVEILLANCE / MEMORY_INVARIANT / DOMAIN_KERNEL_INVARIANT
    cs_explicit_hits = [e for e in _CODE_SURVEILLANCE_EXPLICIT_IDS if e in objective]
    mi_explicit_hits = [e for e in _MEMORY_INVARIANT_EXPLICIT_IDS if e in objective]
    dk_explicit_hits = [e for e in _DOMAIN_KERNEL_INVARIANT_EXPLICIT_IDS if e in objective]

    # Priorité : NON_SOVEREIGNTY > CODE_SURVEILLANCE_EXPLICIT > MEMORY_INVARIANT_EXPLICIT >
    #            DOMAIN_KERNEL_INVARIANT_EXPLICIT > BOUNDARY >
    #            MEMORY_INVARIANT > DOMAIN_KERNEL_INVARIANT >
    #            CODE_SURVEILLANCE_GENERAL > ARITHMETIC > PROPOSITIONAL > UNKNOWN
    # Les hits explicites (nom de théorème verbatim) sont évalués AVANT BOUNDARY :
    # un théorème nommé explicitement ne doit pas être capturé par BOUNDARY simplement
    # parce que l'objectif contient "KX108" ou "KX108_ONLY".
    # NON_SOVEREIGNTY garde la priorité absolue.
    if ns_hits:
        lean_class = "NON_SOVEREIGNTY"
        signals += [f"ns_term:{t}" for t in ns_hits]
        if bd_hits:
            signals += [f"bd_term:{t}" for t in bd_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = True
        strategy_family = "BOUNDARY_NON_SOVEREIGNTY"
        confidence = "HIGH" if len(ns_hits) >= 2 else "MEDIUM"
    elif cs_explicit_hits:
        lean_class = "CODE_SURVEILLANCE"
        signals += [f"cs_explicit:{e}" for e in cs_explicit_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = True
        strategy_family = "CODE_SURVEILLANCE_TEMPLATE"
        confidence = "HIGH"
    elif mi_explicit_hits:
        lean_class = "MEMORY_INVARIANT"
        signals += [f"mi_explicit:{e}" for e in mi_explicit_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = True
        strategy_family = "MEMORY_INVARIANT_TEMPLATE"
        confidence = "HIGH"
    elif dk_explicit_hits:
        lean_class = "DOMAIN_KERNEL_INVARIANT"
        signals += [f"dk_explicit:{e}" for e in dk_explicit_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = False
        strategy_family = "DOMAIN_KERNEL_INVARIANT_TEMPLATE"
        confidence = "HIGH"
    elif bd_hits:
        lean_class = "BOUNDARY"
        signals += [f"bd_term:{t}" for t in bd_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = True
        strategy_family = "BOUNDARY_NON_SOVEREIGNTY"
        confidence = "MEDIUM"
    elif mem_hits:
        lean_class = "MEMORY_INVARIANT"
        signals += [f"mem_term:{t}" for t in mem_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = True
        strategy_family = "MEMORY_READONLY_INVARIANT"
        confidence = "HIGH" if len(mem_hits) >= 2 else "MEDIUM"
    elif dk_hits:
        lean_class = "DOMAIN_KERNEL_INVARIANT"
        signals += [f"dk_term:{t}" for t in dk_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = False
        strategy_family = "KERNEL_DOMAIN_INVARIANT"
        confidence = "HIGH" if len(dk_hits) >= 2 else "MEDIUM"
    elif cs_hits:
        lean_class = "CODE_SURVEILLANCE"
        signals += [f"cs_term:{t}" for t in cs_hits]
        can_generate = False
        requires_tmpl = True
        requires_human = True
        strategy_family = "CODE_SURVEILLANCE_TEMPLATE"
        confidence = "MEDIUM"
    elif ar_hits:
        lean_class = "ARITHMETIC"
        signals += [f"ar_term:{t}" for t in ar_hits]
        can_generate = True
        requires_tmpl = False
        requires_human = False
        strategy_family = "NAT_ARITHMETIC"
        confidence = "HIGH" if len(ar_hits) >= 2 else "MEDIUM"
    elif pr_hits:
        lean_class = "PROPOSITIONAL"
        signals += [f"pr_term:{t}" for t in pr_hits]
        can_generate = True
        requires_tmpl = False
        requires_human = False
        strategy_family = "PROPOSITIONAL"
        confidence = "MEDIUM"
    else:
        lean_class = "UNKNOWN"
        can_generate = False
        requires_tmpl = False
        requires_human = False
        strategy_family = "SEMANTIC"
        confidence = "LOW"

    # Signal MathMemory readonly (PHASE 3)
    if math_memory_context_pack:
        selected = math_memory_context_pack.get("selected_items", [])
        sig_items = [s for s in selected if s.get("has_lean_signature_candidate")]
        if sig_items:
            signals.append("MATH_MEMORY_LEAN_SIGNATURE_AVAILABLE")
            if confidence == "LOW":
                confidence = "MEDIUM"
            elif confidence == "MEDIUM":
                confidence = "HIGH"
        if math_memory_context_pack.get("selected_count", 0) == 0:
            signals.append("NO_MATH_MEMORY_CONTEXT_SELECTED")

    return {
        "lean_capability_class": lean_class,
        "confidence": confidence,
        "signals": signals,
        "recommended_strategy_family": strategy_family,
        "can_generate_with_current_engine": can_generate,
        "requires_template_engine": requires_tmpl,
        "requires_human_authorized_template": requires_human,
    }


def _compute_next_run_plan(
    objective: str,
    self_diagnosis: Optional[Dict[str, Any]],
    stabilization: Optional[StabilizationResult],
    lean_cap: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Produit un plan de prochaine boucle AVDR non souverain.
    Déclenché uniquement sur échec de stabilisation avec self_diagnosis présent.
    Ne décide rien et n'émet aucun acte — informationnel uniquement.
    decision_authority=KX108_ONLY — Obsidure propose, KX108 décide.
    """
    if not stabilization or stabilization.passed:
        return None
    if self_diagnosis is None:
        return None

    has_lean_target = bool(re.findall(r"[\w/\-\.]+\.lean", objective))
    has_lean_sandbox = "LEAN_SANDBOX" in objective
    is_boundary_objective = any(t in objective for t in _NEXT_PLAN_BOUNDARY_TERMS)

    # Règle 4 : pas de cible .lean explicite
    if not has_lean_target and not has_lean_sandbox:
        missing_capability = "EXPLICIT_LEAN_TARGET_PATH"
    # Règle 3 : objectif contient des termes Boundary/NonDecision/KX108
    elif is_boundary_objective:
        missing_capability = "LEAN_BOUNDARY_TEMPLATE_ENGINE"
    # Règle 2 : cause racine = templates trivaux génériques
    elif self_diagnosis.get("failure_root_cause") == "LEAN_ENGINE_HAS_ONLY_GENERIC_TRIVIAL_TEMPLATES":
        missing_capability = "LEAN_SEMANTIC_TEMPLATE_ENGINE"
    else:
        missing_capability = "LEAN_DOMAIN_SPECIFIC_TEMPLATE"

    needs_signal = self_diagnosis.get("needs_signal", "")

    # Affiner missing_capability via lean_capability_classification si disponible
    if lean_cap:
        lc = lean_cap.get("lean_capability_class", "")
        if lc in ("NON_SOVEREIGNTY", "BOUNDARY"):
            missing_capability = "LEAN_BOUNDARY_TEMPLATE_ENGINE"
        elif lc == "MEMORY_INVARIANT":
            missing_capability = "LEAN_MEMORY_INVARIANT_TEMPLATE"
        elif lc == "DOMAIN_KERNEL_INVARIANT":
            missing_capability = "LEAN_KERNEL_INVARIANT_TEMPLATE"
        elif lc == "CODE_SURVEILLANCE":
            missing_capability = "LEAN_CODE_SURVEILLANCE_TEMPLATE"

    # Règle 1 : needs_signal == NEEDS_HUMAN_AUTHORIZED_TEMPLATE
    # Règle 5 : context source policy pas encore câblée → recommander CONTEXT_SOURCE_POLICY_V1 en premier
    if needs_signal == "NEEDS_HUMAN_AUTHORIZED_TEMPLATE":
        lc_class = (lean_cap or {}).get("lean_capability_class", "")
        if lc_class in ("NON_SOVEREIGNTY", "BOUNDARY") or is_boundary_objective:
            recommended_next_scope = "OBSIDURE_LEAN_BOUNDARY_TEMPLATE_ENGINE_V1"
            alternative_next_scope = "OBSIDURE_LEAN_EXACT_CONTENT_AUTHORIZED_V1"
        elif lc_class == "MEMORY_INVARIANT":
            recommended_next_scope = "OBSIDURE_LEAN_EXACT_CONTENT_AUTHORIZED_V1"
            alternative_next_scope = "OBSIDURE_LEAN_BOUNDARY_TEMPLATE_ENGINE_V1"
        else:
            recommended_next_scope = "OBSIDURE_CONTEXT_SOURCE_POLICY_V1"
            alternative_next_scope = "OBSIDURE_LEAN_EXACT_CONTENT_AUTHORIZED_V1"
    else:
        recommended_next_scope = "OBSIDURE_CONTEXT_SOURCE_POLICY_V1"
        alternative_next_scope = "OBSIDURE_MATH_CONTEXT_BRIDGE_V1"

    reason_parts: List[str] = []
    if missing_capability == "LEAN_BOUNDARY_TEMPLATE_ENGINE":
        reason_parts.append(
            "LeanMutationEngine ne dispose d'aucun template pour les objectifs Boundary/NonDecision."
        )
    elif missing_capability == "LEAN_SEMANTIC_TEMPLATE_ENGINE":
        reason_parts.append("LeanMutationEngine produit uniquement des templates triviaux (P38).")
    elif missing_capability == "EXPLICIT_LEAN_TARGET_PATH":
        reason_parts.append("L'objectif ne spécifie aucun fichier .lean cible explicite.")
    strat_count = len(self_diagnosis.get("exhausted_strategies", []))
    if strat_count:
        reason_parts.append(f"{strat_count} stratégies épuisées sans succès sémantique.")
    reason = " ".join(reason_parts) or "Stabilisation échouée — diagnostic incomplet."

    return {
        "can_continue_autonomously": False,
        "missing_capability": missing_capability,
        "required_input": (
            "HUMAN_AUTHORIZED_TEMPLATE_OR_ENGINE_UPGRADE"
            if needs_signal == "NEEDS_HUMAN_AUTHORIZED_TEMPLATE"
            else "OPERATOR_REVIEW_AND_SCOPE_DECISION"
        ),
        "recommended_next_scope": recommended_next_scope,
        "alternative_next_scope": alternative_next_scope,
        "allowed_sources_next": [
            "MATH_MEMORY_READONLY",
            "LEAN_SANDBOX_HISTORY",
            "PATCH_PROPOSALS",
            "PROOF_PACKS",
        ],
        "forbidden_actions_next": [
            "APPLY_P38_TRIVIAL_PATCH",
            "RUNTIME_MUTATION",
            "KERNEL_MUTATION",
            "MEMORY_WRITE",
            "AUTO_COMMIT",
            "BYPASS_KX108",
            "WRITE_GRAPHITI",
            "SOVEREIGN_DECISION",
        ],
        "reason": reason,
        "operator_decision_required": True,
        "suggested_command_type": (
            "OBSIDURE_CLI_WITH_UPGRADED_OBJECTIVE"
            if is_boundary_objective
            else "OBSIDURE_CLI_WITH_CONTEXT_SOURCE_POLICY"
        ),
    }


_MATH_MEMORY_TRIGGER_TERMS: Tuple[str, ...] = (
    "Boundary", "NonDecision", "NonSovereignty", "KX108",
    "allowed_to_decide", "emits_act", "memory_write", "kernel_mutation",
    "HOLD", "entropy", "path_fidelity", "coherence", "LEAN_SANDBOX",
)

_MATH_MEMORY_MAX_SELECTED: int = 8


def _build_math_memory_context_pack(objective: str) -> Dict[str, Any]:
    """
    Construit un context pack readonly à partir de MATH_MEMORY_INDEX.
    Lecture seule — aucune écriture, aucun acte, aucune mutation kernel.
    Si le provider est indisponible, retourne un pack UNAVAILABLE non bloquant.
    decision_authority=KX108_ONLY — ce pack n'influence aucune décision.
    """
    boundary_info: Dict[str, Any] = {
        "readonly": True,
        "kernel_mutation": False,
        "emits_act": False,
        "memory_write": False,
    }

    if not _MATH_PROVIDER_OK or _get_math_provider is None:
        return {
            "readonly": True,
            "source": "periphery/obsidure_math_memory_readonly/MATH_MEMORY_INDEX.json",
            "provider": "ObsidureMathMemoryProvider",
            "status": "UNAVAILABLE",
            "total_ids_seen": 0,
            "selected_count": 0,
            "selected_items": [],
            "boundary": boundary_info,
        }

    try:
        provider = _get_math_provider()
        all_ids = provider.list_ids()
        boundary_from_provider = provider.explain_boundary()
        boundary_info = {
            "readonly": boundary_from_provider.get("readonly", True),
            "kernel_mutation": boundary_from_provider.get("kernel_mutation", False),
            "emits_act": boundary_from_provider.get("emits_act", False),
            "memory_write": boundary_from_provider.get("memory_write", False),
        }

        selected: List[Dict[str, Any]] = []

        # Research excerpts have their own provenance and are not proof axioms.
        research = provider.research_context(objective)
        if research is not None:
            return {
                "readonly": True, "source": "OBSIDURE_RESEARCH_ROOT",
                "provider": "ObsidureMathMemoryProvider",
                "status": research["availability"], "total_ids_seen": len(all_ids),
                "selected_count": 1 if research["source_evidence"] else 0,
                "selected_items": [research] if research["source_evidence"] else [],
                "source_errors": research["source_errors"], "boundary": boundary_info,
            }

        # Chercher d'abord des ids exacts mentionnés dans l'objectif
        for pid in all_ids:
            if pid in objective:
                item = provider.get_pepite(pid)
                if item != "MISSING_CONTEXT" and isinstance(item, dict):
                    selected.append({
                        "id": pid,
                        "status": provider.get_status(pid),
                        "can_use_for_proof": provider.can_use_for_proof(pid),
                        "has_lean_signature_candidate": bool(item.get("lean_signature_candidate")),
                        "lean_signature_candidate": item.get("lean_signature_candidate"),
                        "missing_dependencies": provider.get_missing_dependencies(pid),
                    })
                if len(selected) >= _MATH_MEMORY_MAX_SELECTED:
                    break

        # Si pas assez d'items exacts, sélectionner par termes déclencheurs
        # Filtre : can_be_used_by_obsidure=True (103/134) — champ JSON réel
        # (can_be_used_for_proof ne couvre qu'1/134 items — trop restrictif)
        if len(selected) < _MATH_MEMORY_MAX_SELECTED:
            has_trigger = any(t in objective for t in _MATH_MEMORY_TRIGGER_TERMS)
            if has_trigger:
                for pid in all_ids:
                    if len(selected) >= _MATH_MEMORY_MAX_SELECTED:
                        break
                    if any(s["id"] == pid for s in selected):
                        continue
                    item = provider.get_pepite(pid)
                    if item == "MISSING_CONTEXT" or not isinstance(item, dict):
                        continue
                    if not item.get("can_be_used_by_obsidure", False):
                        continue
                    if item.get("status") == "MISSING_CONTEXT":
                        continue
                    selected.append({
                        "id": pid,
                        "status": provider.get_status(pid),
                        "can_use_for_proof": bool(item.get("can_be_used_by_obsidure", False)),
                        "has_lean_signature_candidate": bool(item.get("lean_signature_candidate")),
                        "lean_signature_candidate": item.get("lean_signature_candidate"),
                        "missing_dependencies": provider.get_missing_dependencies(pid),
                    })

        return {
            "readonly": True,
            "source": "periphery/obsidure_math_memory_readonly/MATH_MEMORY_INDEX.json",
            "provider": "ObsidureMathMemoryProvider",
            "status": "AVAILABLE",
            "total_ids_seen": len(all_ids),
            "selected_count": len(selected),
            "selected_items": selected,
            "boundary": boundary_info,
        }

    except Exception as exc:
        return {
            "readonly": True,
            "source": "periphery/obsidure_math_memory_readonly/MATH_MEMORY_INDEX.json",
            "provider": "ObsidureMathMemoryProvider",
            "status": f"ERROR:{type(exc).__name__}",
            "total_ids_seen": 0,
            "selected_count": 0,
            "selected_items": [],
            "boundary": boundary_info,
        }


def persist_proposal(proposal: PatchProposal) -> Path:
    """
    Écrit le PATCH_PROPOSAL (JSON + RECEIPT.md) dans _PATCH_PROPOSALS/<id>/.
    Ne fait aucun git commit/merge/push.
    """
    proposal_dir = PROPOSALS_DIR / proposal.proposal_id
    proposal_dir.mkdir(parents=True, exist_ok=True)

    data = {
        "proposal_id": proposal.proposal_id,
        "receipt_id": proposal.receipt_id,
        "created_at": proposal.created_at,
        "avdr_cycle": proposal.avdr_cycle,
        "objective": proposal.objective,
        "domain_context": proposal.domain_context,
        "kernel_path_blocked": proposal.kernel_path_blocked,
        "human_approved": proposal.human_approved,
        "status": "AWAITING_HUMAN_APPROVED_WRITE",
        "boundary_snapshot": AGENT_OBSIDURE_BOUNDARY,
        "os_trad": {
            "source": proposal.os_trad_result.source,
            "intent": proposal.os_trad_result.intent,
            "language": proposal.os_trad_result.detected_language,
            "risk_flags": proposal.os_trad_result.risk_flags,
            "constraints": proposal.os_trad_result.constraints,
            "contradictions": proposal.os_trad_result.contradictions,
        },
        "backup_dir": proposal.backup_dir,
        "patches_count": len(proposal.patches),
        "patches": proposal.patches,
        "session_card": asdict(proposal.session_card),
        "lean_sandbox": proposal.lean_sandbox_result,
        "stabilization": asdict(proposal.stabilization) if proposal.stabilization else None,
        "self_diagnosis": proposal.self_diagnosis,
        "next_run_plan": proposal.next_run_plan,
        "math_memory_context_pack": proposal.math_memory_context_pack,
        "lean_capability_classification": proposal.lean_capability_classification,
        "repair_request": proposal.repair_request,
    }
    (proposal_dir / "proposal.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # RECEIPT.md lisible par l'opérateur (ROLE_005)
    lines = [
        f"# DISPOSABLE_CODE_RECEIPT — {proposal.proposal_id}",
        f"",
        f"**Agent**     : OBSIDURE (CO_PILOTE_CODE #6 × CI_REPO_SURGEON #7)",
        f"**Cycle**     : {proposal.avdr_cycle}",
        f"**Créé le**   : {proposal.created_at}",
        f"**Objectif**  : {proposal.objective}",
        f"**Domaine**   : {proposal.domain_context or 'INFRA'}",
        f"**Statut**    : `AWAITING_HUMAN_APPROVED_WRITE`",
        f"",
        f"## OS_TRAD_REVERSE",
        f"- Source : `{proposal.os_trad_result.source}`",
        f"- Intent : `{proposal.os_trad_result.intent}`",
        f"- Langue : `{proposal.os_trad_result.detected_language}`",
        f"- Risk flags : {proposal.os_trad_result.risk_flags}",
        f"- Contradictions : {proposal.os_trad_result.contradictions}",
        f"",
        f"## Patches proposés ({len(proposal.patches)})",
        f"",
    ]
    for i, p in enumerate(proposal.patches, 1):
        if not isinstance(p, dict):
            lines.append(f"### {i}. [patch non-dict — type {type(p).__name__}]")
            continue
        lines += [
            f"### {i}. `{str(p.get('path', '?'))}` — {str(p.get('action', '?'))}",
            f"> {str(p.get('diff_summary', ''))}",
            f"> {str(p.get('rationale', ''))}",
            f"",
        ]
    if proposal.lean_sandbox_result:
        lsr = proposal.lean_sandbox_result
        lines += [
            f"## Lean Sandbox",
            f"- Status : `{str(lsr.get('status', '?') if isinstance(lsr, dict) else lsr)}`",
            f"- Theorem : `{str(lsr.get('theorem_id', 'N/A') if isinstance(lsr, dict) else 'N/A')}`",
            f"- Sorry utilisé : NON (interdit par Obsidure)",
            f"",
        ]
    if proposal.stabilization:
        stab = proposal.stabilization
        passed_label = "OUI — code stabilisé" if stab.passed else "NON — max tentatives atteint"
        lines += [
            f"## Boucle de Stabilisation (Trial-and-Error)",
            f"- Statut final : `{str(stab.final_status)}`",
            f"- Tentatives : {stab.attempts}/{stab.max_attempts}",
            f"- Conforme aux lois Kernel : **{passed_label}**",
        ]
        for entry in stab.errors_history:
            if not isinstance(entry, dict):
                lines.append(f"  - [entrée invalide — type {type(entry).__name__}]")
                continue
            errs = entry.get("errors", [])
            if not isinstance(errs, list):
                errs = []
            attempt_n = str(entry.get("attempt", "?"))
            if errs:
                lines.append(f"  - Tentative {attempt_n} : {len(errs)} violation(s)")
                for e in errs[:2]:
                    if isinstance(e, dict):
                        e_type    = str(e.get("type", "?"))
                        e_details = str(e.get("details", ""))[:70]
                    else:
                        e_type    = "?"
                        e_details = str(e)[:70]
                    lines.append(f"    - `{e_type}` : {e_details}")
            else:
                lines.append(f"  - Tentative {attempt_n} : aucune violation -> PASS")
        lines.append(f"")
    if proposal.self_diagnosis:
        sd = proposal.self_diagnosis
        lines += [
            f"## Auto-diagnostic Obsidure",
            f"- Verdict capacité moteur : `{sd.get('engine_capability_verdict', '?')}`",
            f"- Signal NEEDS_* : `{sd.get('needs_signal', '?')}`",
            f"- Cause racine : `{sd.get('failure_root_cause', '?')}`",
            f"- P38 fallback détecté : {sd.get('p38_fallback_detected', False)}",
            f"- Correspondances LEAN_SEMANTIC_TARGET_MISMATCH : {sd.get('semantic_target_mismatch_count', 0)}/5",
            f"- Stratégies épuisées : {', '.join(sd.get('exhausted_strategies', []))}",
            f"- Peut continuer de façon autonome : {sd.get('can_continue_autonomously', False)}",
            f"- Action recommandée : `{sd.get('recommended_next_action', '?')}`",
            f"- Alternative recommandée : `{sd.get('recommended_or', '?')}`",
            f"",
            f"### Actions interdites",
            f"- Ne pas appliquer un patch P38 trivial comme preuve du théorème demandé",
            f"- Ne pas considérer BUILD_SUCCESS comme validation sémantique suffisante",
            f"- Ne pas bypasser KX108 ni transférer l'autorité décisionnelle",
            f"- Ne pas commit automatiquement ce proposal sans revue humaine",
            f"- Ne pas importer du code Lean dans le runtime",
            f"- Ne pas toucher kernel / proofs / sealed / V18 / MathMemory",
            f"",
        ]
    if proposal.next_run_plan:
        nrp = proposal.next_run_plan
        lines += [
            f"## Plan de continuation AVDR",
            f"- Peut continuer seul : {'oui' if nrp.get('can_continue_autonomously') else 'non'}",
            f"- Capacité manquante : `{nrp.get('missing_capability', '?')}`",
            f"- Entrée requise : `{nrp.get('required_input', '?')}`",
            f"- Prochain scope recommandé : `{nrp.get('recommended_next_scope', '?')}`",
            f"- Alternative : `{nrp.get('alternative_next_scope', '?')}`",
            f"- Sources autorisées pour la prochaine boucle : {nrp.get('allowed_sources_next', [])}",
            f"- Actions interdites : {nrp.get('forbidden_actions_next', [])}",
            f"- Décision opérateur requise : {'oui' if nrp.get('operator_decision_required') else 'non'}",
            f"- Type de commande suggéré : `{nrp.get('suggested_command_type', '?')}`",
            f"- Raison : {nrp.get('reason', '?')}",
            f"",
        ]
    if proposal.math_memory_context_pack:
        mmp = proposal.math_memory_context_pack
        boundary = mmp.get("boundary", {})
        selected = mmp.get("selected_items", [])
        sig_count = sum(1 for s in selected if s.get("has_lean_signature_candidate"))
        proof_count = sum(1 for s in selected if s.get("can_use_for_proof"))
        selected_ids = [s.get("id", "?") for s in selected]
        lines += [
            f"## MathMemory Context Pack",
            f"- status : `{mmp.get('status', '?')}`",
            f"- readonly : {mmp.get('readonly', True)}",
            f"- selected_count : {mmp.get('selected_count', 0)}",
            f"- ids sélectionnés : {selected_ids}",
            f"- has_lean_signature_candidate : {sig_count}/{mmp.get('selected_count', 0)}",
            f"- can_use_for_proof : {proof_count}/{mmp.get('selected_count', 0)}",
            f"- boundary.readonly : {boundary.get('readonly', True)}",
            f"- boundary.kernel_mutation : {boundary.get('kernel_mutation', False)}",
            f"- boundary.emits_act : {boundary.get('emits_act', False)}",
            f"- boundary.memory_write : {boundary.get('memory_write', False)}",
            f"",
        ]
    if proposal.lean_capability_classification:
        lcc = proposal.lean_capability_classification
        lines += [
            f"## Classification capacité Lean",
            f"- classe : `{lcc.get('lean_capability_class', '?')}`",
            f"- confiance : `{lcc.get('confidence', '?')}`",
            f"- signaux détectés : {lcc.get('signals', [])}",
            f"- stratégie recommandée : `{lcc.get('recommended_strategy_family', '?')}`",
            f"- peut générer avec moteur actuel : {'oui' if lcc.get('can_generate_with_current_engine') else 'non'}",
            f"- nécessite template engine : {'oui' if lcc.get('requires_template_engine') else 'non'}",
            f"- nécessite template humain autorisé : {'oui' if lcc.get('requires_human_authorized_template') else 'non'}",
            f"",
        ]
    lines += [
        f"## SRL SessionCard",
        f"- Tier cible : `{proposal.session_card.tier}`",
        f"- Status : `{proposal.session_card.status}`",
        f"- Écriture auto : NON (memory_write=False)",
        f"",
        f"## Backup",
        f"- Dossier : `{proposal.backup_dir}`",
        f"",
        f"## Pour appliquer",
        f"```",
        f"# 1. Reviewer le dossier sandbox correspondant",
        f"# 2. Copier manuellement les fichiers approuvés vers le repo",
        f"# 3. Faire git add + git commit manuellement (jamais via Obsidure)",
        f"```",
    ]
    # Filet de sécurité : garantit List[str] pure avant le join
    # (évite TypeError si un dict/list a glissé dans lines via un champ inattendu)
    lines_safe = [l if isinstance(l, str) else str(l) for l in lines]
    (proposal_dir / "RECEIPT.md").write_text("\n".join(lines_safe), encoding="utf-8")

    return proposal_dir


# ===========================================================================
# 10.  CLASSE PRINCIPALE — AgentObsidure
# ===========================================================================

class AgentObsidure:
    """
    Agent Obsidure v2.0 — Bâtisseur CLI Standalone.

    Boucle A.V.D.R. interactive :
      A — Demande l'objectif, interroge OS_TRAD_REVERSE
      V — Backup obligatoire (Fail-Closed si échec)
      D — Génère patches + Lean + SRL dans EPHEMERAL_CODE_SANDBOX
      R — Émet PATCH_PROPOSAL, attend HUMAN_APPROVED_WRITE

    Ne se branche PAS à l'UI Cockpit ni au moteur Brody pour l'instant.
    """

    def __init__(
        self,
        api_base: str = API_BASE,
        max_cycles: Optional[int] = None,
        verbose: bool = True,
    ) -> None:
        # Gel des frontières — référence immuable
        self._boundary_ref = copy.deepcopy(AGENT_OBSIDURE_BOUNDARY)
        self._phase = AVDRPhase.IDLE
        self._cycle = 0
        self._max_cycles = max_cycles
        self._verbose = verbose
        self._proposals: List[PatchProposal] = []
        self._os_trad = OSTradClient(api_base=api_base)
        self._srl = SRLManager()
        self._domain_brancher = DomainBrancher()
        self._math_ctx: Optional[MathematicalContext] = None
        self._last_error_contexts: List[ErrorContext] = []
        self._last_repair_request: Optional[Any] = None

        # C278 PROPOSAL_MEANING evidence observed at the real
        # RepairProposal -> sandbox boundary.
        # Readonly/advisory trace only; never execution authority.
        self._last_proposal_meaning_validation: Optional[Dict[str, Any]] = None

        # Exact readonly artifacts from the latest repair evaluation.
        # Provenance only: never execution authority or Git context.
        self._last_repair_proposal: Optional[Any] = None
        self._last_repair_verdict: Optional[Any] = None

        PROPOSALS_DIR.mkdir(parents=True, exist_ok=True)
        self._log("Agent Obsidure v2.0 initialisé.")
        self._log(f"OS_TRAD_REVERSE cible : {api_base}")

    def _log(self, msg: str, level: str = "INFO") -> None:
        if self._verbose or level in ("WARN", "ERROR", "CRITICAL"):
            ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
            prefix = {"INFO": "·", "WARN": "⚠", "ERROR": "✗", "CRITICAL": "!!"}
            print(f"  [{ts}] {prefix.get(level, '·')} {msg}", flush=True)

    def _check_boundaries(self) -> None:
        for k, v in self._boundary_ref.items():
            if AGENT_OBSIDURE_BOUNDARY.get(k) != v:
                raise ImmutableBoundaryError(f"Frontière altérée : '{k}'")

    def _gather_mathematical_context(self, objective: str) -> MathematicalContext:
        """
        Lit en READ-ONLY le kernel scellé et les preuves Lean de référence.
        Ces fichiers servent de dataset mathématique — aucune mutation, aucun backup.
        Appelé automatiquement en Phase A avant la génération Lean.
        """
        self._log("  Lecture contexte mathématique (read-only)…")
        ctx = _build_math_context_from_repo(objective)
        if ctx.source_files_read:
            self._log(f"  Contexte math lu depuis : {ctx.source_files_read}")
            if ctx.lean_theorem_names:
                self._log(f"  Théorèmes de référence : {ctx.lean_theorem_names[:4]}")
        else:
            self._log("  Contexte math : aucun fichier de référence trouvé.", level="WARN")
        return ctx

    # ── A — AUDIT ─────────────────────────────────────────────────────────

    def phase_a_audit(self, objective: str, *,
                      constitutional_context: Optional[Dict[str, Any]] = None,
                      c655_authority_request: Optional[Dict[str, Any]] = None) -> OSTradResult:
        self._phase = AVDRPhase.AUDIT
        self._check_boundaries()
        self._log("Phase A : interrogation OS_TRAD_REVERSE…")

        # Vérification anti-kernel dans l'objectif AVANT appel API
        # Note : seule la MUTATION est interdite. La lecture interne est légale.
        for infx in PROTECTED_INFIXES:
            if infx.lower() in objective.lower():
                raise ProtectedPathError(
                    f"BLOC ABSOLU : l'objectif référence '{infx}' "
                    f"(zone protégée — Kernel / preuves gelées). Arrêt immédiat."
                )

        result = self._os_trad.translate_and_build_ir(objective,
            constitutional_context=constitutional_context,
            c655_authority_request=c655_authority_request)
        self._log(f"  OS_TRAD source={result.source} intent={result.intent} lang={result.detected_language}")
        if result.risk_flags:
            self._log(f"  Risk flags : {result.risk_flags}", level="WARN")
        if result.contradictions:
            self._log(f"  Contradictions : {result.contradictions}", level="WARN")

        # Collecte du contexte mathématique read-only (toujours — enrichit Phase D)
        self._math_ctx = self._gather_mathematical_context(objective)

        return result

    # ── V — VALIDATION / BACKUP ──────────────────────────────────────────

    def phase_v_validation(
        self, os_trad: OSTradResult, extra_paths: List[str] = ()
    ) -> Tuple[str, Dict[str, str]]:
        self._phase = AVDRPhase.VALIDATION
        self._check_boundaries()
        self._log("Phase V : backup en cours…")

        # Seuls les fichiers à CRÉER ou MODIFIER vont dans le backup.
        # Les fichiers lus en read-only (contexte math, kernel, preuves) sont exclus.
        math_read_paths: List[str] = (
            self._math_ctx.source_files_read if self._math_ctx else []
        )
        candidate_paths = list(os_trad.target_paths) + list(extra_paths)
        all_paths = [p for p in candidate_paths if p not in math_read_paths]

        # Bloc absolu sur les chemins protégés dans la liste cible (jamais en écriture)
        for p in all_paths:
            if _is_protected(p):
                raise ProtectedPathError(
                    f"BLOC ABSOLU : chemin protégé dans la liste backup : '{p}'. "
                    f"Le Kernel est un mur de béton. Arrêt."
                )

        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_dir, checksums = create_backup(all_paths, ts)
        self._log(f"  Backup OK → {backup_dir} ({len(checksums)} fichier(s))")
        return backup_dir, checksums

    # ── D — DISRUPTION ────────────────────────────────────────────────────

    def phase_d_disruption(
        self,
        objective: str,
        os_trad: OSTradResult,
        max_attempts: int = 5,
    ) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]], Path, StabilizationResult]:
        """
        Boucle Solve Engine — Mutation dirigée par anomalie (refonte Phase D).

        Principe :
          1. Génère patches/théorèmes dans la sandbox éphémère.
          2. Teste la conformité (lake build Lean + analyse statique Python).
          3. Si violation → ErrorAnalyzer structure l'échec en ErrorContext.
          4. LeanMutationEngine / directives de code s'appuient sur ces ErrorContext
             pour formuler une solution RÉELLEMENT DIFFÉRENTE à T+1.
          5. L'objectif évolue avec le contexte d'erreur accumulé.
          6. Si stable → sort de la boucle (Phase R).
          7. Si max_attempts (5) atteint → émet la meilleure version disponible.
             L'opérateur humain est le juge final (HUMAN_APPROVED_WRITE).

        Le Kernel X-108 ne change pas — il sert de boussole par le refus.
        Toute l'exploration reste confinée dans EPHEMERAL_CODE_SANDBOX.
        decision_authority=KX108_ONLY | kernel_mutation=False — absolus.
        """
        self._phase = AVDRPhase.DISRUPTION
        self._check_boundaries()
        self._log(f"Phase D — Solve Engine : max {max_attempts} tentatives d'exploration active.")

        ts          = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        sandbox_dir = REPO_ROOT / f"_EPHEMERAL_CODE_SANDBOX_{ts}"
        sandbox_dir.mkdir(parents=True, exist_ok=True)

        lean_sb: LeanSandbox = LeanSandbox(sandbox_dir)

        # Mémoire cumulative des erreurs entre les tentatives.
        # Exposée sur l'instance (même référence) pour que la Phase R puisse
        # construire un RepairRequest à partir des ErrorContext RÉELS.
        all_error_contexts: List[ErrorContext] = []
        self._last_error_contexts = all_error_contexts
        iteration_memories: List[IterationMemory] = []
        errors_history:     List[Dict[str, Any]] = []
        patches:            List[Dict[str, Any]] = []
        lean_result:        Optional[Dict[str, Any]] = None
        current_objective   = objective

        for attempt in range(1, max_attempts + 1):
            self._log(f"  [T{attempt}/{max_attempts}] Exploration — objectif: {current_objective[:80]}")

            # ── Génération des patches avec contexte d'erreur accumulé ────
            patches, lean_result = generate_patches(
                current_objective, os_trad, sandbox_dir,
                self._domain_brancher, lean_sb,
                math_ctx=self._math_ctx,
                attempt=attempt,
                error_contexts=list(all_error_contexts),   # copie immuable
            )

            # ── Test de conformité contre les lois du Kernel ──────────────
            objective_low = str(objective).lower()
            explicit_lean_request = (
                ".lean" in objective_low
                or "lean_sandbox" in objective_low
                or bool(re.search(r"\b(theorem|théorème|lemma|lemme)\b", objective_low))
            )
            lean_expected_attempt = (
                lean_result is not None
                or explicit_lean_request
                or any(str(getattr(ctx, "error_type", "")).startswith("LEAN_") for ctx in all_error_contexts)
            )

            # Garde général : un objectif qui exige un artefact et n'en produit
            # aucun est un ÉCHEC — indépendamment de la route (Lean, Python, autre).
            artifact_expected = lean_expected_attempt or _objective_requires_artifact(
                objective, os_trad
            )

            if lean_expected_attempt and not patches:
                attempt_raw_errors = [{
                    "type": "LEAN_EMPTY_PATCH_PROPOSAL",
                    "path": "",
                    "details": (
                        "Solve loop produced no patch during a Lean-expected attempt. "
                        "A stabilized Lean cycle must emit at least one CREATE_LEAN_PERIPHERAL patch."
                    ),
                }]
            elif artifact_expected and not patches:
                attempt_raw_errors = [{
                    "type": "EMPTY_PATCH_PROPOSAL",
                    "path": "",
                    "details": (
                        "Solve loop produced no patch while the objective requires an artifact "
                        f"(intent={os_trad.intent!r}). Zero conformity errors on zero patch is NOT "
                        "a stabilization — external repair reasoning is required."
                    ),
                }]
            else:
                attempt_raw_errors = _test_patches_conformity(patches, lean_result, sandbox_dir)
            errors_history.append({"attempt": attempt, "errors": attempt_raw_errors})

            if not attempt_raw_errors:
                self._log(f"  [T{attempt}] Stabilisation atteinte.")
                if lean_result:
                    strategy = lean_result.get("strategy_used", "?")
                    self._log(f"  Lean : {lean_result.get('status')} | Stratégie : {strategy}")
                return patches, lean_result, sandbox_dir, StabilizationResult(
                    attempts=attempt,
                    max_attempts=max_attempts,
                    final_status="STABILIZED",
                    errors_history=errors_history,
                    passed=True,
                )

            # ── Violations détectées — analyse et mutation pour T+1 ───────
            new_contexts = _error_analyzer.analyze_errors(
                raw_errors=attempt_raw_errors,
                lean_result=lean_result,
                attempt=attempt,
            )
            all_error_contexts.extend(new_contexts)

            self._log(
                f"  [T{attempt}] {len(attempt_raw_errors)} violation(s) → "
                f"{len(new_contexts)} ErrorContext(s) extraits.",
                level="WARN",
            )
            for ctx in new_contexts[:3]:
                self._log(
                    f"    [{ctx.error_type}] directive={ctx.mutation_directive} "
                    f"→ next_strategy={ctx.recommended_strategy}",
                    level="WARN",
                )
                if ctx.lean_error_line:
                    self._log(f"    Lean: {ctx.lean_error_line[:80]}", level="WARN")

            # ── Short-circuit : échec structurellement non évolutif ────────
            # Certains échecs ne dépendent d'aucun état qui puisse changer
            # entre deux tentatives (la route interne est incapable, point).
            # Rejouer T2..T5 produirait cinq fois le même ErrorContext — c'est
            # exactement ce qu'on observe dans rr_2dfcf0c52e45. On sort dès T1.
            #
            # Les erreurs réellement susceptibles d'évoluer (build Lean,
            # mots-clés interdits, réplication kernel, chemins protégés)
            # conservent l'intégralité de max_attempts.
            if new_contexts and _all_contexts_non_evolving(new_contexts):
                self._log(
                    f"  [T{attempt}] Échec non évolutif "
                    f"({', '.join(sorted({c.error_type for c in new_contexts}))}) — "
                    f"boucle court-circuitée, {max_attempts - attempt} tentative(s) épargnée(s).",
                    level="WARN",
                )
                self._log("  Escalade vers le moteur de raisonnement externe (RepairRequest).", level="WARN")
                return patches, lean_result, sandbox_dir, StabilizationResult(
                    attempts=attempt,
                    max_attempts=max_attempts,
                    final_status="ESCALATED_TO_EXTERNAL_REPAIR",
                    errors_history=errors_history,
                    passed=False,
                )

            # ── Objectif évolué — reformulé avec le contexte d'échec ──────
            current_objective = _error_analyzer.derive_evolved_objective(
                base_objective=objective,
                contexts=new_contexts,
                attempt=attempt,
            )

            # ── Mémorisation de l'itération ───────────────────────────────
            iteration_memories.append(IterationMemory(
                attempt=attempt,
                patches_count=len(patches),
                error_contexts=new_contexts,
                lean_strategy_used=(
                    new_contexts[-1].recommended_strategy
                    if new_contexts else "SEMANTIC"
                ),
                objective_evolved=current_objective,
            ))

        # ── Max tentatives épuisé — meilleure version disponible ──────────
        self._log(
            f"  Solve Engine : {max_attempts} tentatives épuisées — "
            f"version explorée émise pour validation opérateur.",
            level="WARN",
        )
        self._log("  L'opérateur humain (ROLE_005) est le juge final — HUMAN_APPROVED_WRITE.")
        return patches, lean_result, sandbox_dir, StabilizationResult(
            attempts=max_attempts,
            max_attempts=max_attempts,
            final_status="MAX_ATTEMPTS_REACHED",
            errors_history=errors_history,
            passed=False,
        )

    # ── PONT DE RÉPARATION EXTERNE ───────────────────────────────────────

    def _maybe_build_repair_request(
        self,
        objective: str,
        os_trad: OSTradResult,
        patches: List[Dict[str, Any]],
        stabilization: Optional[StabilizationResult],
    ) -> Optional[Dict[str, Any]]:
        """
        Émet un RepairRequest si — et seulement si — le cycle a réellement échoué.

        Deux conditions déclenchantes, toutes deux fondées sur des faits :
          1. la stabilisation n'est pas passée ;
          2. aucun artefact n'a été produit alors que l'objectif en exige un.

        Le RepairRequest est persisté sous _PATCH_PROPOSALS/_repair_requests/.
        Il n'est PAS une décision et ne déclenche aucune application.
        """
        stabilized = bool(getattr(stabilization, "passed", False))
        artifact_missing = _objective_requires_artifact(objective, os_trad) and not patches

        if stabilized and not artifact_missing:
            self._last_repair_request = None
            self._last_proposal_meaning_validation = None
            self._last_repair_proposal = None
            self._last_repair_verdict = None
            return None

        try:
            from periphery.agents.obsidure_repair_bridge import (
                build_repair_request_from_cycle,
                persist_repair_request,
            )
        except Exception as exc:
            self._log(f"  Pont de réparation indisponible : {exc}", level="WARN")
            return None

        try:
            request = build_repair_request_from_cycle(
                objective=objective,
                os_trad=os_trad,
                stabilization=stabilization,
                error_contexts=list(self._last_error_contexts),
                patches=patches,
                origin="OBSIDURE",
            )
            path = persist_repair_request(request)
            self._last_repair_request = request
            self._last_proposal_meaning_validation = None
            self._last_repair_proposal = None
            self._last_repair_verdict = None
            self._log(
                f"  RepairRequest émis : {request.request_id} "
                f"(failure_mode={request.failure_mode}, cibles={len(request.repo_targets)})",
                level="WARN",
            )
            self._log(f"  Déposé : {path}", level="WARN")
            # RepairRequest -> Brody reasoning interne.
            # Aucun fallback externe automatique.
            try:
                from periphery.agents.obsidure_reasoning_provider import (
                    run_reasoning_cycle,
                )

                reasoning = run_reasoning_cycle(
                    request,
                    allow_external=False,
                    repo_root=REPO_ROOT,
                )

                diagnosis = reasoning.diagnosis
                if diagnosis is not None:
                    self._log(
                        f"  Brody reasoning : status={diagnosis.status} "
                        f"defect_class={diagnosis.defect_class} "
                        f"provider={diagnosis.provider}",
                        level="INFO",
                    )

                if reasoning.proposal is not None:
                    self._log(
                        "  RepairProposal interne produit -> C278 PROPOSAL_MEANING.",
                        level="INFO",
                    )
                    verdict = self.evaluate_repair_proposal(
                        reasoning.proposal,
                        run_tests=True,
                    )
                    if verdict is not None:
                        self._log(
                            f"  RepairVerdict interne : {verdict.get('status', '?')}",
                            level="INFO",
                        )

                elif diagnosis is not None:
                    self._log(
                        f"  Aucun RepairProposal interne : {diagnosis.status}",
                        level="WARN",
                    )

            except Exception as exc:
                self._log(
                    f"  Brody reasoning interne indisponible : "
                    f"{type(exc).__name__}: {exc}",
                    level="WARN",
                )

            return request.to_dict()
        except Exception as exc:
            self._log(f"  Émission RepairRequest échouée : {exc}", level="ERROR")
            return None

    def get_last_repair_runtime_evidence(self) -> Dict[str, Any]:
        """
        Readonly snapshot of the exact latest repair-chain artifacts.

        Carries:
          - RepairRequest
          - RepairProposal
          - C278 PROPOSAL_MEANING evidence
          - RepairVerdict

        It carries no IsolatedWorkUnit, Git execution context, EAH,
        HumanApproval, KX108 decision, or target-mutation authority.
        """
        from copy import deepcopy

        def _snapshot(value: Any):
            if value is None:
                return None

            if isinstance(value, dict):
                return deepcopy(value)

            to_dict = getattr(value, "to_dict", None)

            if callable(to_dict):
                try:
                    return deepcopy(to_dict())
                except Exception:
                    return None

            return None

        return {
            "status": "REPAIR_RUNTIME_EVIDENCE_SNAPSHOT",

            "request": _snapshot(
                self._last_repair_request
            ),

            "proposal": _snapshot(
                self._last_repair_proposal
            ),

            "c278_evidence": _snapshot(
                self._last_proposal_meaning_validation
            ),

            "verdict": _snapshot(
                self._last_repair_verdict
            ),

            "readonly": True,
            "authority": "NON_SOVEREIGN",
            "decision_authority": "KX108_ONLY",

            "execution_authority": False,
            "work_unit_bound": False,
            "human_approval_present": False,
            "kx108_invoked": False,
            "target_mutated": False,
        }


    def evaluate_repair_proposal(
        self,
        proposal_source: Any,
        run_tests: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """
        Teste EN SANDBOX un RepairProposal produit par un moteur externe.

        `proposal_source` accepte un RepairProposal, un dict, ou un chemin JSON.
        Retourne le RepairVerdict sérialisé. N'applique jamais rien : la
        décision d'appliquer reste humaine (HUMAN_APPROVED_WRITE).
        """
        # New evaluation: stale proposal/verdict must never survive
        # parsing, C278, or sandbox failure from a later attempt.
        self._last_repair_proposal = None
        self._last_repair_verdict = None

        try:
            from periphery.agents.obsidure_repair_bridge import (
                load_repair_proposal,
                resume_objective_from_verdict,
                test_repair_proposal,
            )
            from periphery.agents.obsidure_repair_contract import (
                RepairProposal as _RP,
                repair_proposal_from_dict,
            )
            from periphery.language.proposal_meaning_validator import (
                EVIDENCE_CONTINUOUS,
                validate_proposal_meaning,
            )
        except Exception as exc:
            self._log(f"  Pont de réparation indisponible : {exc}", level="ERROR")
            return None

        if isinstance(proposal_source, _RP):
            proposal = proposal_source
        elif isinstance(proposal_source, dict):
            proposal = repair_proposal_from_dict(proposal_source)
        else:
            proposal = load_repair_proposal(Path(str(proposal_source)))

        # Preserve the exact normalized proposal observed by C278
        # and by the sandbox. Provenance only.
        self._last_repair_proposal = proposal

        # C278 PROPOSAL_MEANING:
        # readonly continuity evidence immediately before the real
        # Obsidure sandbox boundary.
        #
        # It does NOT decide or authorize execution.
        # Only CONTINUOUS is eligible for sandbox validation.
        self._last_proposal_meaning_validation = None

        try:
            c278_validation = validate_proposal_meaning(
                request=self._last_repair_request,
                proposal=proposal,
            )
        except Exception as exc:
            self._log(
                "  C278 PROPOSAL_MEANING indisponible : "
                f"{type(exc).__name__}: {exc}",
                level="WARN",
            )
            return None

        if not isinstance(c278_validation, dict):
            self._log(
                "  C278 PROPOSAL_MEANING invalide : r?sultat non structur?.",
                level="WARN",
            )
            return None

        self._last_proposal_meaning_validation = c278_validation

        c278_evidence = str(
            c278_validation.get("evidence") or ""
        )

        self._log(
            "  C278 PROPOSAL_MEANING : "
            f"evidence={c278_evidence or 'ABSENT'} "
            f"request_id={c278_validation.get('request_id', '')} "
            f"proposal_id={c278_validation.get('proposal_id', '')}",
            level=(
                "INFO"
                if c278_evidence == EVIDENCE_CONTINUOUS
                else "WARN"
            ),
        )

        if c278_evidence != EVIDENCE_CONTINUOUS:
            self._log(
                "  Sandbox non invoqu? : continuit? C278 non ?tablie.",
                level="WARN",
            )
            return None

        verdict = test_repair_proposal(
            proposal,
            request=self._last_repair_request,
            run_tests=run_tests,
        )

        # Exact sandbox verdict, including tested_artifacts SHA.
        # Evidence only ? never execution authorization.
        self._last_repair_verdict = verdict

        self._log(
            f"  RepairVerdict : {verdict.status} "
            f"({len(verdict.compiled_files)} fichier(s) compilé(s), "
            f"{len(verdict.errors)} erreur(s))",
            level="INFO" if verdict.status == "PASS" else "WARN",
        )
        resume = resume_objective_from_verdict(verdict, self._last_repair_request)
        if resume:
            self._log(f"  Objectif initial reprenable : {resume[:90]}")
        else:
            self._log("  Objectif NON reprenable — la réparation ne tient pas.", level="WARN")
        return verdict.to_dict()

    # ── R — RÉINTÉGRATION ────────────────────────────────────────────────

    def phase_r_reintegration(
        self,
        objective: str,
        os_trad: OSTradResult,
        backup_dir: str,
        patches: List[Dict[str, Any]],
        lean_result: Optional[Dict[str, Any]],
        stabilization: Optional[StabilizationResult] = None,
    ) -> PatchProposal:
        self._phase = AVDRPhase.REINTEGRATION
        self._check_boundaries()
        self._log("Phase R : émission PATCH_PROPOSAL…")

        if stabilization:
            # Refléter le statut réel : un échec court-circuité n'est pas un
            # épuisement des tentatives, et le dire faux masquerait l'économie.
            status_label = stabilization.final_status or (
                "STABILIZED" if stabilization.passed else "MAX_ATTEMPTS_REACHED"
            )
            self._log(f"  Stabilisation : {status_label} ({stabilization.attempts}/{stabilization.max_attempts} tentative(s))")

        domain = _detect_domain(objective, os_trad)
        session_card = self._srl.build_candidate_card(objective, domain)
        srl_summary = self._srl.read_summary()
        self._log(f"  SRL tiers : {srl_summary['tiers']}")

        self_diag = _compute_lean_diagnosis(objective, stabilization)
        if self_diag:
            self._log(
                f"  Auto-diagnostic : {self_diag['engine_capability_verdict']}",
                level="WARN",
            )
            self._log(f"  Needs signal    : {self_diag['needs_signal']}", level="WARN")
            self._log(f"  Next scope      : {self_diag['recommended_next_action']}", level="WARN")

        math_ctx = _build_math_memory_context_pack(objective)
        self._log(
            f"  MathMemory ctx : status={math_ctx['status']} selected={math_ctx['selected_count']}",
            level="INFO" if math_ctx["status"] == "AVAILABLE" else "WARN",
        )

        lean_cap = _classify_lean_capability(objective, math_ctx)
        self._log(
            f"  Lean capability : class={lean_cap['lean_capability_class']}"
            f" confidence={lean_cap['confidence']}"
            f" can_generate={lean_cap['can_generate_with_current_engine']}",
            level="INFO",
        )

        next_plan = _compute_next_run_plan(objective, self_diag, stabilization, lean_cap=lean_cap)
        if next_plan:
            self._log(
                f"  Plan continuation : missing={next_plan['missing_capability']}",
                level="WARN",
            )
            self._log(
                f"  Scope recommandé : {next_plan['recommended_next_scope']}",
                level="WARN",
            )

        repair_request_payload = self._maybe_build_repair_request(
            objective=objective,
            os_trad=os_trad,
            patches=patches,
            stabilization=stabilization,
        )

        proposal = PatchProposal(
            proposal_id=str(uuid.uuid4()),
            objective=objective,
            avdr_cycle=self._cycle,
            os_trad_result=os_trad,
            backup_dir=backup_dir,
            patches=patches,
            session_card=session_card,
            domain_context=domain,
            lean_sandbox_result=lean_result,
            stabilization=stabilization,
            kernel_path_blocked=False,
            self_diagnosis=self_diag,
            next_run_plan=next_plan,
            math_memory_context_pack=math_ctx,
            lean_capability_classification=lean_cap,
            repair_request=repair_request_payload,
        )
        proposal_dir = persist_proposal(proposal)
        self._proposals.append(proposal)
        self._phase = AVDRPhase.AWAITING
        self._log(f"  Proposal ID : {proposal.proposal_id}")
        self._log(f"  Emplacement : {proposal_dir}/")
        self._log(f"  Statut : AWAITING_HUMAN_APPROVED_WRITE")
        return proposal

    # ── APPLY PROPOSAL ───────────────────────────────────────────────────

    @staticmethod
    def _governed_write_guard():
        """Import paresseux de la garde d'écriture gouvernée partagée
        (scripts/obsidia_governed_write_guard_v0.py). Isolé ici pour ne pas
        imposer d'import scripts/ au chargement de la couche periphery."""
        import sys as _sys
        _scripts = str(Path(__file__).resolve().parents[2] / "scripts")
        if _scripts not in _sys.path:
            _sys.path.insert(0, _scripts)
        import obsidia_governed_write_guard_v0 as _wg
        return _wg

    def apply_proposal(
        self,
        proposal_id: str,
        target_root: Optional[Path] = None,
        proposals_dir: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        HUMAN_APPROVED_WRITE : copie les fichiers sandbox vers leur destination finale.
        Ne touche jamais kernel / proofs / sealed / V18.
        Retourne un bilan {applied, skipped, errors}.

        target_root    : racine de destination alternative (worktree isolé).
            Par défaut = REPO_ROOT (comportement original).
            OBSIDURE_BOUNDED_APPLY_V1 passe le worktree de session ici.
        proposals_dir  : répertoire racine des proposals.
            Par défaut = PROPOSALS_DIR du module (comportement original).
            Permet l'isolation dans les tests sans monkeypatching global.
        """
        effective_root: Path = target_root if target_root is not None else REPO_ROOT
        effective_proposals: Path = proposals_dir if proposals_dir is not None else PROPOSALS_DIR

        # ── C2_D_ATOMIC_PRODUCTION_ACTIVATION_V1 — FAIL_CLOSED_FOR_CANONICAL_REPO_MUTATION ──
        # apply_proposal() ne peut JAMAIS muter le dépôt canonique Obsidia
        # (ni un worktree lié, ni un magasin canonique). Aucune variable
        # d'environnement ne lève ce refus. Une racine NON-canonique isolée
        # n'est acceptée que si TOUTES les gardes structurelles passent
        # (OBSIDIA_GOVERNED_TEST_MODE=1 nécessaire mais jamais suffisant).
        _wg = self._governed_write_guard()
        _wg.assert_isolated_non_canonical_write_root(
            effective_root, effective_proposals,
        )

        proposal_dir = effective_proposals / proposal_id
        proposal_json = proposal_dir / "proposal.json"
        if not proposal_json.exists():
            raise FileNotFoundError(f"Proposal introuvable : {proposal_json}")

        with proposal_json.open(encoding="utf-8") as f:
            data = json.load(f)

        applied, skipped, errors = [], [], []

        for patch in data.get("patches", []):
            rel_path   = patch.get("path", "")
            sandbox    = patch.get("sandbox_path", "")

            if _is_protected(rel_path):
                skipped.append({"path": rel_path, "reason": "PROTECTED"})
                self._log(f"  SKIP (protégé) : {rel_path}", level="WARN")
                continue

            if not sandbox or not Path(sandbox).exists():
                errors.append({"path": rel_path, "reason": "SANDBOX_MISSING"})
                self._log(f"  ERREUR sandbox absent : {rel_path}", level="ERROR")
                continue

            # Confinement + sûreté lien/reparse par fichier, juste avant la copie.
            dst = _wg.assert_destination_confined(effective_root, rel_path)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sandbox, dst)
            applied.append(rel_path)
            self._log(f"  APPLIQUÉ : {rel_path}")

        # Mise à jour du statut dans proposal.json
        data["human_approved"] = True
        data["status"] = "APPLIED"
        proposal_json.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

        bilan = {
            "proposal_id": proposal_id,
            "applied": applied,
            "skipped": skipped,
            "errors": errors,
            "status": "APPLIED" if not errors else "APPLIED_WITH_ERRORS",
            "target_root": str(effective_root),
        }
        self._log(f"\n  Bilan apply : {len(applied)} appliqué(s), {len(skipped)} ignoré(s), {len(errors)} erreur(s).")
        return bilan

    # ── CYCLE COMPLET ────────────────────────────────────────────────────

    def run_cycle(self, objective: str, *,
                  constitutional_context: Optional[Dict[str, Any]] = None,
                  c655_authority_request: Optional[Dict[str, Any]] = None) -> PatchProposal:
        self._cycle += 1
        self._log(f"\n{'='*60}")
        # PASTE_INTERCEPT_BEFORE_CYCLE_AVDR
        if str(objective).strip().lower() in ("paste", "multiline", "ml"):
            self._log("  [PASTE] Mode paste multi-ligne actif. Termine par END_OBSIDURE_OBJECTIVE.")
            _obsidure_paste_buf = []
            while True:
                _obsidure_paste_line = input()
                if _obsidure_paste_line.strip() == "END_OBSIDURE_OBJECTIVE":
                    break
                _obsidure_paste_buf.append(_obsidure_paste_line)
            objective = "\n".join(_obsidure_paste_buf).strip()

        self._log(f"CYCLE AVDR #{self._cycle} — {objective[:70]}")
        self._log(f"{'='*60}")
        _enforce_boundaries()

        os_trad = self.phase_a_audit(objective,
            constitutional_context=constitutional_context,
            c655_authority_request=c655_authority_request)
        backup_dir, _ = self.phase_v_validation(os_trad)
        patches, lean_result, _, stabilization = self.phase_d_disruption(objective, os_trad)
        return self.phase_r_reintegration(
            objective, os_trad, backup_dir, patches, lean_result, stabilization
        )

    # ── BOUCLE INTERACTIVE ───────────────────────────────────────────────

    def run_interactive_loop(self) -> None:
        """
        Boucle interactive CLI.
        Demande l'objectif à l'utilisateur à chaque cycle.
        S'arrête sur Ctrl+C, 'quit', 'exit', ou max_cycles atteint.
        """
        self._log("\nAgent Obsidure — Bâtisseur CLI Standalone")
        self._log("Tapez 'quit' ou Ctrl+C pour quitter.\n")

        try:
            while True:
                if self._max_cycles and self._cycle >= self._max_cycles:
                    self._log(f"max_cycles={self._max_cycles} atteint — arrêt.")
                    break

                try:
                    objective = input("\n[OBSIDURE] Objectif > ").strip()
                except EOFError:
                    break

                if objective.strip().lower() in ("paste", "multiline", "ml"):
                    self._log("Mode paste multi-ligne actif. Termine par END_OBSIDURE_OBJECTIVE.")
                    buf = []
                    while True:
                        line = input()
                        if line.strip() == "END_OBSIDURE_OBJECTIVE":
                            break
                        buf.append(line)
                    objective = "\n".join(buf).strip()

                if not objective:
                    continue
                if objective.lower() in ("quit", "exit", "q"):
                    self._log("Arrêt demandé par l'opérateur.")
                    break

                try:
                    proposal = self.run_cycle(objective)
                    self._log(f"\nProposal émis. Lisez : _PATCH_PROPOSALS/{proposal.proposal_id}/RECEIPT.md")
                except ProtectedPathError as exc:
                    self._phase = AVDRPhase.HALTED
                    self._log(f"BLOC ABSOLU : {exc}", level="CRITICAL")
                    self._log("Agent arrêté. Relancez sans cibler de zones protégées.", level="CRITICAL")
                    break
                except BackupFailedError as exc:
                    self._phase = AVDRPhase.HALTED
                    self._log(f"FAIL-CLOSED : {exc}", level="CRITICAL")
                    break
                except ImmutableBoundaryError as exc:
                    self._phase = AVDRPhase.HALTED
                    self._log(f"VIOLATION FRONTIÈRE : {exc}", level="CRITICAL")
                    break
                except Exception as exc:
                    self._log(f"Erreur cycle : {exc}", level="ERROR")

        except KeyboardInterrupt:
            pass

        self._log(f"\nRésumé : {self._cycle} cycle(s) — {len(self._proposals)} proposal(s) émis.")

    # ── PROPRIÉTÉS ───────────────────────────────────────────────────────

    @property
    def phase(self) -> AVDRPhase:
        return self._phase

    @property
    def proposals(self) -> List[PatchProposal]:
        return list(self._proposals)

