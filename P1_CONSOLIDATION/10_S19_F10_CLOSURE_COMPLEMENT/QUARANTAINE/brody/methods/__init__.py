"""brody/methods — Moteur de méthodes scientifiques natifs Obsidia.

Familles couvertes :
  MATH      : Φ-graphe, Ω-espace, IST, dérive, ticket, POG, chaîne causale
  COGNITIVE : Shazam, 34 arbres, balances, micro-core, 21D
  MEMORY    : Fractale, ARS/ARD, Memzum, SRL, LTCU+
  LINGUISTIC: Grammaire native FR/EN, correction, réalisation
  GOVERNANCE: Lyapunov, gouvernance ex-ante, partition BLOCK/HOLD/ALLOW

Principe : SOURCE HISTORIQUE → DÉFINITION EXACTE → CODE NATIF → RACCORDEMENT.
Lecture seule. Non-décisionnel. KX108_ONLY.
"""
from __future__ import annotations

from brody.methods.registry import (
    MethodFamily,
    NativeMethod,
    NativeMethodRegistry,
    get_method_registry,
    select_methods_for_context,
)
from brody.methods.selector import (
    MethodSelectionContext,
    select_and_execute,
)

__all__ = [
    "MethodFamily",
    "NativeMethod",
    "NativeMethodRegistry",
    "get_method_registry",
    "select_methods_for_context",
    "MethodSelectionContext",
    "select_and_execute",
]
