"""brody/learning — Native learning capabilities ported from F10-G14 archives.

Sources:
  R11: Autonomous method selection
  R12: Autonomous generalization (parametric guard derivation)
  R13: Autonomous derivation discovery
  R15: Native hypothesis generation (bounded structural search)

All modules: advisory_only=True, decision_authority=KX108_ONLY, NO_NATIVE_DERIVATION_PROVEN.
"""
from __future__ import annotations

from brody.learning.generalization import (
    GeneralizationResult,
    derive_parametric_guard,
    generalization_self_check,
)
from brody.learning.derivation_discovery import (
    DerivationCandidate,
    DerivationDiscoveryResult,
    discover_derivations,
    discovery_self_check,
)
from brody.learning.hypothesis_generation import (
    HypothesisCandidate,
    HypothesisEngineResult,
    generate_hypotheses,
    hypothesis_engine_self_check,
)
from brody.learning.method_selection import (
    SelectionContext,
    SelectionResult,
    select_methods_for_context,
    selection_self_check,
)

__all__ = [
    # generalization
    "GeneralizationResult",
    "derive_parametric_guard",
    "generalization_self_check",
    # derivation_discovery
    "DerivationCandidate",
    "DerivationDiscoveryResult",
    "discover_derivations",
    "discovery_self_check",
    # hypothesis_generation
    "HypothesisCandidate",
    "HypothesisEngineResult",
    "generate_hypotheses",
    "hypothesis_engine_self_check",
    # method_selection
    "SelectionContext",
    "SelectionResult",
    "select_methods_for_context",
    "selection_self_check",
]
