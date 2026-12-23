"""brody/memory/ars_ard.py — Pont de projection ARS / ARD et treillis temporel.

Issu de l'architecture historique Obsidia P2-P (obsidia-x108-proofs, commit 3e5f3dd) :
  - ARS : Agents-Routes-Systèmes / Arbre de Représentation Symbolique (formalisation Lean 4)
  - ARD : Agents-Routes-Dynamiques / Arbre de Routage Dynamique (chemins temporels synchronisés)

Gouvernance : non-décisionnel, advisory_only=True, memory_write=False, KX108_ONLY.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

SCHEMA_VERSION = "OBSIDIA_TEMPORAL_ARS_ARD_P2O_V1"
ARS_ARD_SCHEMA_VERSION = SCHEMA_VERSION

ALLOWED_SYMBOLIC_KINDS = frozenset({"SYMBOLIZES", "ANALOGOUS_TO", "TRANSLATES_TO"})
ALLOWED_FIDELITY = frozenset({"UNVERIFIED", "LOSS_RECORDED"})


def validate_and_project_ars_ard(snapshot: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """Valide et projette les candidats temporels ARD et symboliques ARS.

    Retourne:
      (items_projetés, refs_provenance)

    Lève ValueError si le contrat de sécurité KX108 ou la cohérence temporelle est violée.
    """
    if not isinstance(snapshot, Mapping):
        raise TypeError("ARS_ARD_SNAPSHOT_MAPPING_REQUIRED")

    if (
        snapshot.get("schema_version") != SCHEMA_VERSION
        or snapshot.get("decision_authority") != "KX108_ONLY"
        or snapshot.get("advisory_only") is not True
        or snapshot.get("memory_write") is not False
        or snapshot.get("emits_act") is not False
        or snapshot.get("numeric_scoring") is not False
        or snapshot.get("ars_status") != "CANDIDATE_NOT_ACTIVATED"
        or snapshot.get("ard_status") != "CANDIDATE_NOT_ACTIVATED"
    ):
        raise ValueError("P2P_AUTHORITY_CONTRACT_INVALID")

    temporal = snapshot.get("temporal_edges")
    symbolic = snapshot.get("ars_symbolic_candidates")
    dynamic = snapshot.get("ard_dynamic_path_candidates")

    if (
        not all(isinstance(v, Sequence) for v in (temporal, symbolic, dynamic))
        or len(temporal) + len(symbolic) > 128
    ):
        raise ValueError("P2P_BOUNDS_INVALID")

    if list(dynamic) != list(temporal):
        raise ValueError("P2P_ARD_TEMPORAL_INCONSISTENT")

    refs: list[str] = []
    items: list[str] = []

    for family, edges in (("ARD_TEMPORAL", temporal), ("ARS_SYMBOLIC", symbolic)):
        for edge in edges:
            if not isinstance(edge, Mapping):
                raise ValueError("P2P_EDGE_INVALID")
            rid = str(edge.get("relation_id") or "")
            kind = str(edge.get("kind") or "")

            if (
                len(rid) != 64
                or any(c not in "0123456789abcdef" for c in rid)
                or kind != kind.upper()
            ):
                raise ValueError("P2P_EDGE_REFERENCE_INVALID")

            if family == "ARD_TEMPORAL" and kind != "PRECEDES":
                raise ValueError("P2P_TEMPORAL_KIND_INVALID")

            if family == "ARS_SYMBOLIC" and (
                kind not in ALLOWED_SYMBOLIC_KINDS
                or edge.get("fidelity_status") not in ALLOWED_FIDELITY
            ):
                raise ValueError("P2P_SYMBOLIC_FIDELITY_INVALID")

            ref = f"obsidia:{family.lower()}:{rid}"
            refs.append(ref)
            items.append(f"{family}:{kind}:{rid}")

    if len(set(refs)) != len(refs):
        raise ValueError("P2P_DUPLICATE_EDGES")

    return items, refs


def build_candidate_ars_ard_snapshot(
    temporal_relations: Sequence[Mapping[str, Any]],
    symbolic_relations: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Construit un snapshot conforme au contrat P2-O pour projection sécurisée."""
    temporal_list = list(temporal_relations)
    return {
        "schema_version": SCHEMA_VERSION,
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "memory_write": False,
        "emits_act": False,
        "numeric_scoring": False,
        "ars_status": "CANDIDATE_NOT_ACTIVATED",
        "ard_status": "CANDIDATE_NOT_ACTIVATED",
        "temporal_edges": temporal_list,
        "ard_dynamic_path_candidates": list(temporal_list),
        "ars_symbolic_candidates": list(symbolic_relations),
    }
