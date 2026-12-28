"""brody/methods/registry.py — Registre des méthodes scientifiques natives.

Chaque méthode native est raccordée à sa source historique (archive V36 / UCR27 / MATH_MEMORY_INDEX)
et peut être sélectionnée selon le contexte de la requête.

RULE : advisory_only=True, decision_authority=KX108_ONLY, memory_write=False.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Sequence


class MethodFamily(str, Enum):
    MATH        = "MATH"
    COGNITIVE   = "COGNITIVE"
    MEMORY      = "MEMORY"
    LINGUISTIC  = "LINGUISTIC"
    GOVERNANCE  = "GOVERNANCE"
    SPATIAL     = "SPATIAL"
    RELATIONAL  = "RELATIONAL"


@dataclass
class NativeMethod:
    method_id: str
    family: MethodFamily
    source_ref: str
    description: str
    keywords: List[str]
    callable_fn: Optional[Callable[..., Any]]
    execution_status: str  # EXECUTABLE_VERIFIED | DECLARED_ONLY | HOLD
    advisory_only: bool = True
    decision_authority: str = "KX108_ONLY"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method_id": self.method_id,
            "family": self.family.value,
            "source_ref": self.source_ref,
            "description": self.description,
            "execution_status": self.execution_status,
            "advisory_only": self.advisory_only,
            "decision_authority": self.decision_authority,
            "has_callable": self.callable_fn is not None,
        }


def _load_methods() -> List[NativeMethod]:
    methods: List[NativeMethod] = []

    # ── MATH : Noyau mathématique natif ──────────────────────────────────
    try:
        from brody.math.phi_graph import build_phi_graph
        methods.append(NativeMethod(
            method_id="MATH-PHI-GRAPH",
            family=MethodFamily.MATH,
            source_ref="periphery/math_core/phi_graph.py:MATH_MEMORY_INDEX[Phi_t_Structure_Formelle]",
            description="Phi(t)=(V,E,tau,w) graphe de sens. T_Phi=tension. Sigma=coherence.",
            keywords=["graphe", "sens", "tension", "coherence", "phi", "semantique"],
            callable_fn=build_phi_graph,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.math.omega_space import project_state_to_omega
        methods.append(NativeMethod(
            method_id="MATH-OMEGA-SPACE",
            family=MethodFamily.MATH,
            source_ref="periphery/math_core/omega_space.py:MATH_MEMORY_INDEX[Espace_Invariants_Omega]",
            description="Omega=espace invariants. J:S->Omega. ell(omega)=instabilite locale.",
            keywords=["omega", "invariant", "observation", "instabilite", "projection"],
            callable_fn=project_state_to_omega,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.math.ist import classify_intent
        methods.append(NativeMethod(
            method_id="MATH-IST",
            family=MethodFamily.MATH,
            source_ref="periphery/math_core/ist.py:MATH_MEMORY_INDEX[IST_Detecteur_Intention]",
            description="IST=Intention-State Transformer. Softmax regle-based. Familles: QUERY/MODIFY/PROBE/CONTROL/REPORT.",
            keywords=["intention", "ist", "query", "modify", "probe", "intent"],
            callable_fn=classify_intent,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.math.drift_classifier import DriftReport
        methods.append(NativeMethod(
            method_id="MATH-DRIFT",
            family=MethodFamily.MATH,
            source_ref="periphery/math_core/drift_classifier.py:MATH_MEMORY_INDEX[Classifieur_Derive]",
            description="delta(s,s')=||J(s')-J(s)||_Omega. STABLE<0.15, ALERT<0.40, BLOCK<0.70, CRISIS.",
            keywords=["derive", "drift", "delta", "stabilite", "classif"],
            callable_fn=DriftReport.compute,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.math.decision_ticket import create_ticket
        methods.append(NativeMethod(
            method_id="MATH-DECISION-TICKET",
            family=MethodFamily.GOVERNANCE,
            source_ref="periphery/math_core/decision_ticket.py:MATH_MEMORY_INDEX[DecisionTicket_Formel]",
            description="DT=(id,s_ref,action,reason,sigma_ok,tau_ok,I_ok,ts). DT-P: valid<=>sigma_ok AND tau_ok AND I_ok.",
            keywords=["ticket", "decision", "sigma", "invariant", "validite"],
            callable_fn=create_ticket,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.math.causal_chain import CausalChain
        methods.append(NativeMethod(
            method_id="MATH-CAUSAL-CHAIN",
            family=MethodFamily.MATH,
            source_ref="periphery/math_core/causal_chain.py:MATH_MEMORY_INDEX[Chaine_Causale_Complete]",
            description="Chaine causale A1/A2/A3. contexte->perception->invariant->ticket->decision->action->bilan.",
            keywords=["chaine", "causale", "causal", "audit", "tracabilite"],
            callable_fn=lambda: CausalChain(),
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.math.obsidia_system import build_quintuplet
        methods.append(NativeMethod(
            method_id="MATH-QUINTUPLET",
            family=MethodFamily.MATH,
            source_ref="periphery/math_core/obsidia_system.py:MATH_MEMORY_INDEX[Quintuplet_Formel_O]",
            description="O=(S,Phi,I,tau,L). Quintuplet formel du systeme Obsidia. P107 A_PROUVER.",
            keywords=["quintuplet", "systeme", "etat", "phi", "lyapunov"],
            callable_fn=build_quintuplet,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    # ── COGNITIVE : Pipeline natif ────────────────────────────────────────
    try:
        from brody.cognition.shazam import shazam
        methods.append(NativeMethod(
            method_id="COG-SHAZAM",
            family=MethodFamily.COGNITIVE,
            source_ref="brody/cognition/shazam.py:UCR27/CAP-OBS-005",
            description="Hachage spectral R^34. Projette texte sur 34 arbres cognitifs.",
            keywords=["shazam", "spectral", "hash", "arbres", "34"],
            callable_fn=shazam,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.cognition.balance_engine import BrodyBalanceEngine
        methods.append(NativeMethod(
            method_id="COG-BALANCE",
            family=MethodFamily.COGNITIVE,
            source_ref="brody/cognition/balance_engine.py:UCR27/CAP-OBS-004",
            description="11 balances transversales coordinatrices. Tensions cognitives.",
            keywords=["balance", "tension", "coordinateur", "cognitif"],
            callable_fn=BrodyBalanceEngine().compute_balances,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.reasoning.governance_evaluator import compute_lyapunov
        methods.append(NativeMethod(
            method_id="GOV-LYAPUNOV",
            family=MethodFamily.GOVERNANCE,
            source_ref="brody/reasoning/governance_evaluator.py:UCR27/CAP-OBS-013",
            description="L(x)=0.25*dE+0.20*dC+0.30*V+0.15*dt-0.10*I. Stable ssi |L|<0.05.",
            keywords=["lyapunov", "stabilite", "gouvernance", "energie"],
            callable_fn=compute_lyapunov,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    # ── MEMORY : Mécanismes de mémoire natifs ─────────────────────────────
    try:
        from brody.memory.fractal import validate_and_filter_fractal_links
        methods.append(NativeMethod(
            method_id="MEM-FRACTAL",
            family=MethodFamily.MEMORY,
            source_ref="brody/memory/fractal.py:UCR27/CAP-OBS-008",
            description="Mémoire fractale hiérarchique. 7 attributs obligatoires. Oubli actif.",
            keywords=["fractal", "memoire", "oubli", "lien", "hierarchique"],
            callable_fn=validate_and_filter_fractal_links,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.memory.ars_ard import validate_and_project_ars_ard
        methods.append(NativeMethod(
            method_id="MEM-ARS-ARD",
            family=MethodFamily.MEMORY,
            source_ref="brody/memory/ars_ard.py:UCR27/CAP-OBS-009",
            description="ARS/ARD routage symbolique/temporel. P2-O schéma. KX108_ONLY.",
            keywords=["ars", "ard", "routage", "temporel", "symbolique", "trellis"],
            callable_fn=validate_and_project_ars_ard,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    # ── SPATIAL : Graphes spatiaux ────────────────────────────────────────
    try:
        from brody.graph.native_csg import assess_scene
        methods.append(NativeMethod(
            method_id="SPATIAL-CSG",
            family=MethodFamily.SPATIAL,
            source_ref="brody/graph/native_csg.py:SOURCES_NATIVES/P165-C",
            description="Contextual Scene Graph P165-C. IN_FRONT_OF/BEHIND/OCCLUDES/OVERLAPS.",
            keywords=["scene", "spatial", "graphe", "csg", "topologie"],
            callable_fn=assess_scene,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.graph.cognitive_graph import build_cognitive_graph
        methods.append(NativeMethod(
            method_id="GRAPH-COGNITIVE",
            family=MethodFamily.RELATIONAL,
            source_ref="brody/graph/cognitive_graph.py:NEW/CO_ACTIVATION",
            description="Graphe CO_ACTIVATION entre arbres dominants. Liens fractals integres.",
            keywords=["graphe", "cognitif", "co_activation", "arbres", "liens"],
            callable_fn=build_cognitive_graph,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    try:
        from brody.graph.relational import propose_relational_activation
        methods.append(NativeMethod(
            method_id="GRAPH-RELATIONAL",
            family=MethodFamily.RELATIONAL,
            source_ref="brody/graph/relational.py:SOURCES_NATIVES/P2K",
            description="Activation relationnelle P2-K advisory. TRANSLATES_TO/SYMBOLIZES/PRECEDES...",
            keywords=["relationnel", "p2k", "activation", "symbolique", "precede"],
            callable_fn=propose_relational_activation,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except ImportError:
        pass

    # ── LINGUISTIC ────────────────────────────────────────────────────────
    try:
        from brody.linguistic.french_grammar import parse_utterance as parse_fr
        methods.append(NativeMethod(
            method_id="LING-FR-PARSE",
            family=MethodFamily.LINGUISTIC,
            source_ref="brody/linguistic/french_grammar.py",
            description="Analyse syntaxique FR native. Dépendances, rôles sémantiques.",
            keywords=["grammaire", "francais", "parse", "syntaxe", "dependance"],
            callable_fn=parse_fr,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except (ImportError, AttributeError):
        pass

    try:
        from brody.linguistic.lexical_calibrator import calibrate_lexical_signal
        methods.append(NativeMethod(
            method_id="LING-LEXICAL-CALIB",
            family=MethodFamily.LINGUISTIC,
            source_ref="brody/linguistic/lexical_calibrator.py",
            description="Calibration lexicale du signal IR. Registre, tonalite, formalite.",
            keywords=["lexical", "calibration", "registre", "tonalite", "signal"],
            callable_fn=calibrate_lexical_signal,
            execution_status="EXECUTABLE_VERIFIED",
        ))
    except (ImportError, AttributeError):
        pass

    # ── LINGUISTIC : Méthodes de transformation GM-01 à GM-06 ─────────────
    try:
        from brody.linguistic.grammar_methods import (
            gm01_kwarg_propagation,
            gm02_disjunctive_guard_extension,
            gm03_mood_set_relaxation,
            gm04_negative_agreement_guard,
            gm05_stack_relative_bracketing,
            gm06_ambiguity_kx108_preservation,
        )
        gm_methods = [
            ("GM-01-KWARG-PROPAGATION",          gm01_kwarg_propagation,
             "Propagation kwarg allow_ambiguous_number callee. NP ambigu sujet/passif.",
             ["kwarg", "propagation", "ambig", "nombre", "sujet"]),
            ("GM-02-DISJUNCTIVE-GUARD-EXTENSION", gm02_disjunctive_guard_extension,
             "Extension garde disjonctive. Token numerique ou verbe relatif non prevu.",
             ["garde", "disjonctive", "guard", "token", "numerique"]),
            ("GM-03-MOOD-SET-RELAXATION",         gm03_mood_set_relaxation,
             "Relaxation filtre mode morphologique singleton->ensemble.",
             ["mode", "mood", "filtre", "infinitif", "indicatif"]),
            ("GM-04-NEGATIVE-AGREEMENT-GUARD",    gm04_negative_agreement_guard,
             "Garde negative fail-closed accord sujet/verbe incompatible.",
             ["accord", "agreement", "guard", "incompatible", "passif"]),
            ("GM-05-STACK-RELATIVE-BRACKETING",   gm05_stack_relative_bracketing,
             "Pile relatives imbriquees/chainees. Object gap binder.",
             ["relative", "pile", "stack", "imbriquee", "enchainee"]),
            ("GM-06-AMBIGUITY-KX108-PRESERVATION", gm06_ambiguity_kx108_preservation,
             "Preservation ambiguites PP sous KX108_ONLY. Alternatives non selectionnees.",
             ["ambiguite", "ambiguity", "kx108", "hold", "alternatives"]),
        ]
        for mid, fn, desc, kws in gm_methods:
            methods.append(NativeMethod(
                method_id=mid,
                family=MethodFamily.LINGUISTIC,
                source_ref=f"brody/linguistic/grammar_methods.py:X115_GENERALIZED_METHOD_MEMORY.jsonl",
                description=desc,
                keywords=kws,
                callable_fn=fn,
                execution_status="EXECUTABLE_VERIFIED",
            ))
    except (ImportError, AttributeError):
        pass

    return methods


class NativeMethodRegistry:
    def __init__(self) -> None:
        self._methods: Dict[str, NativeMethod] = {}
        for m in _load_methods():
            self._methods[m.method_id] = m

    def all_methods(self) -> List[NativeMethod]:
        return list(self._methods.values())

    def by_family(self, family: MethodFamily) -> List[NativeMethod]:
        return [m for m in self._methods.values() if m.family == family]

    def by_keyword(self, keyword: str) -> List[NativeMethod]:
        kw = keyword.lower()
        return [m for m in self._methods.values() if any(kw in k for k in m.keywords)]

    def get(self, method_id: str) -> Optional[NativeMethod]:
        return self._methods.get(method_id)

    def summary(self) -> Dict[str, Any]:
        total = len(self._methods)
        verified = sum(1 for m in self._methods.values() if m.execution_status == "EXECUTABLE_VERIFIED")
        by_fam: Dict[str, int] = {}
        for m in self._methods.values():
            by_fam[m.family.value] = by_fam.get(m.family.value, 0) + 1
        return {
            "total": total,
            "executable_verified": verified,
            "declared_only": total - verified,
            "by_family": by_fam,
            "advisory_only": True,
            "decision_authority": "KX108_ONLY",
        }


def select_methods_for_context(
    keywords: Sequence[str],
    *,
    registry: Optional[NativeMethodRegistry] = None,
    max_results: int = 8,
) -> List[NativeMethod]:
    """Sélectionne les méthodes natives pertinentes pour un contexte donné."""
    reg = registry or get_method_registry()
    scores: Dict[str, int] = {}
    for kw in keywords:
        kw_low = kw.lower()
        for m in reg.all_methods():
            if any(kw_low in mk for mk in m.keywords):
                scores[m.method_id] = scores.get(m.method_id, 0) + 1
    ranked = sorted(scores.items(), key=lambda x: -x[1])
    return [reg.get(mid) for mid, _ in ranked[:max_results] if reg.get(mid) is not None]


_REGISTRY: Optional[NativeMethodRegistry] = None


def get_method_registry() -> NativeMethodRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = NativeMethodRegistry()
    return _REGISTRY
