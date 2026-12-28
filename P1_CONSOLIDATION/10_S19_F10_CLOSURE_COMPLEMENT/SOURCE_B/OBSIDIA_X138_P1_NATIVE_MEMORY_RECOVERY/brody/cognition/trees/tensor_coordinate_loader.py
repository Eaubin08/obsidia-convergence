"""
34-arbre tensor coordinate loader.

Source: OBSIDIA_MMONDE_REVERSE_OS_34ARBRES_AGENTS_P2PLUS_V1 (archive historique).
Each tree has a 34-dimensional basis vector (standard basis unit vector).
Tree T_i has coordinate 1.0 at position i-1, 0.0 elsewhere.
non_decision=True: these are observational coordinates only, not verdicts.

KX108_ONLY — readonly — no mutation — no act.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

_DATA_DIR = Path(__file__).parent / "tensor_coordinates"
_INDEX_PATH = _DATA_DIR / "index.json"

_TREE_NAMES = {
    1: "Arbre_de_l_Humain",
    2: "Arbre_de_la_Conscience",
    3: "Arbre_de_la_Perception",
    4: "Arbre_du_Sens",
    5: "Arbre_de_l_Identite",
    6: "Arbre_de_la_Comprehension",
    7: "Arbre_de_l_Organisation",
    8: "Arbre_de_la_Pensee",
    9: "Arbre_de_l_Intelligence",
    10: "Arbre_du_Langage",
    11: "Arbre_de_la_Science",
    12: "Arbre_de_la_Technique",
    13: "Arbre_de_l_Art",
    14: "Arbre_de_la_Philosophie",
    15: "Arbre_de_la_Spiritualite",
    16: "Arbre_de_la_Relation",
    17: "Arbre_du_Collectif",
    18: "Arbre_de_la_Transmission",
    19: "Arbre_de_la_Culture",
    20: "Arbre_de_l_Action",
    21: "Arbre_de_la_Creation",
    22: "Arbre_de_la_Transformation",
    23: "Arbre_du_Temps",
    24: "Arbre_de_la_Memoire",
    25: "Arbre_de_l_Histoire",
    26: "Arbre_de_la_Coherence",
    27: "Arbre_de_la_Verite",
    28: "Arbre_de_la_Valeur",
    29: "Arbre_de_la_Finalite",
    30: "Arbre_Cognitif_Global",
    31: "Arbre_des_Flux",
    32: "Arbre_des_Connexions",
    33: "Arbre_de_l_Optimisation",
    34: "Arbre_de_la_Stabilite",
}

TENSOR_BOUNDARY: dict = {
    "readonly": True,
    "non_decision": True,
    "memory_write": False,
    "emits_act": False,
    "kernel_mutation": False,
    "decision_authority": "KX108_ONLY",
}


def _standard_basis_vector(tree_id: int, dimensions: int = 34) -> list[float]:
    vec = [0.0] * dimensions
    if 1 <= tree_id <= dimensions:
        vec[tree_id - 1] = 1.0
    return vec


def load_tensor_coordinates(tree_id: int) -> Optional[dict]:
    """Load tensor coordinates for a given tree_id (1-34).
    Returns dict with tree_id, dimensions, basis_vector, non_decision; or None.
    """
    if not (1 <= tree_id <= 34):
        return None
    safe = _TREE_NAMES.get(tree_id, f"arbre_{tree_id:02d}").replace("'", "_").replace(" ", "_").lower()
    fname = f"arbre_{tree_id:02d}_{safe}.json"
    path = _DATA_DIR / fname
    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["non_decision"] = True
            return data
        except (OSError, json.JSONDecodeError):
            pass
    # Fallback: compute standard basis vector (always deterministic)
    return {
        "tree_id": str(tree_id).zfill(2),
        "dimensions": 34,
        "basis_vector": _standard_basis_vector(tree_id),
        "non_decision": True,
        "source": "computed_fallback",
    }


def load_all_tensor_coordinates() -> dict[int, dict]:
    """Load all 34 tree tensor coordinate dicts, keyed by tree_id (int)."""
    result = {}
    for tid in range(1, 35):
        coord = load_tensor_coordinates(tid)
        if coord is not None:
            result[tid] = coord
    return result


def tree_name(tree_id: int) -> str:
    return _TREE_NAMES.get(tree_id, f"ARBRE_{tree_id:02d}")


__all__ = [
    "TENSOR_BOUNDARY",
    "load_tensor_coordinates",
    "load_all_tensor_coordinates",
    "tree_name",
]
