"""brody/memory — Mémoire native et continuité cognitive Brody V1.

Ce package intègre :
  - Le lecteur de mémoire native déterministe (native_reader)
  - L'évaluateur de suffisance mémorielle (sufficiency)
  - La continuité de session conversationnelle et ledger (continuity)
  - Le pont temporel ARS / ARD (ars_ard)
  - La mémoire d'essaim et observation stigmergique (swarm)
  - La taxonomie de session SRL et frontières (srl)
  - La mémoire fractale hiérarchique et oubli actif (fractal)

Zéro écriture mémoire automatique, zéro RAG vectoriel opaque, autoritÃ© KX108_ONLY.
"""
from __future__ import annotations

import sys

from brody.memory.native_reader import (
    NATIVE_MEMORY_BOUNDARY,
    build_native_memory_retrieval_snapshot,
    load_native_memory_index,
    query_native_memory,
    get_native_memory_index_path,
)
from brody.memory.sufficiency import (
    evaluate_information_sufficiency,
)
from brody.memory.continuity import (
    DialogueTurn,
    SessionContinuityLedger,
)
from brody.memory.ars_ard import (
    validate_and_project_ars_ard,
    build_candidate_ars_ard_snapshot,
    SCHEMA_VERSION as ARS_ARD_SCHEMA_VERSION,
)
from brody.memory.swarm import (
    validate_and_project_swarm,
    build_candidate_swarm_snapshot,
    SCHEMA_GRAPH_VERSION as SWARM_GRAPH_SCHEMA,
    SCHEMA_MEMORY_VERSION as SWARM_MEMORY_SCHEMA,
)
from brody.memory.srl import (
    SRL_ZONES,
    SRL_BOUNDARY,
    canonical_zone,
    is_active_session_candidate,
    is_alert_zone,
    validate_srl_boundary,
)
from brody.memory.fractal import (
    StructuredFractalLink,
    validate_and_filter_fractal_links,
)

# Shims de rétrocompatibilité pour les appels aux modules historiques
_self = sys.modules[__name__]
sys.modules.setdefault("apps.obsidia_api.brody_obsidia_native_memory", sys.modules["brody.memory.native_reader"])

__all__ = [
    "load_native_memory_index",
    "query_native_memory",
    "build_native_memory_retrieval_snapshot",
    "NATIVE_MEMORY_BOUNDARY",
    "get_native_memory_index_path",
    "evaluate_information_sufficiency",
    "DialogueTurn",
    "SessionContinuityLedger",
    "validate_and_project_ars_ard",
    "build_candidate_ars_ard_snapshot",
    "ARS_ARD_SCHEMA_VERSION",
    "validate_and_project_swarm",
    "build_candidate_swarm_snapshot",
    "SWARM_GRAPH_SCHEMA",
    "SWARM_MEMORY_SCHEMA",
    "SRL_ZONES",
    "SRL_BOUNDARY",
    "canonical_zone",
    "is_active_session_candidate",
    "is_alert_zone",
    "validate_srl_boundary",
    "StructuredFractalLink",
    "validate_and_filter_fractal_links",
]
