"""Layer 3: Corrected 7-Category Blockers Matrix from BUILD08 (V8 Section 3).

Reads P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD08/BUILD07_SKIP_CLOSURE_MATRIX.json
and BUILD07 NATIVE_INVOCATION_MATRIX.json without reducing native blocks to EAH alone.
"""
from __future__ import annotations

import json
from typing import Any

from ..config.console_config import REPO_ROOT

SKIP_MATRIX_PATH = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD08" / "BUILD07_SKIP_CLOSURE_MATRIX.json"
INV_MATRIX_PATH = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD07" / "NATIVE_INVOCATION_MATRIX.json"


def get_v8_blockers_matrix() -> dict[str, Any]:
    skip_data: dict[str, Any] = {}
    if SKIP_MATRIX_PATH.exists():
        skip_data = json.loads(SKIP_MATRIX_PATH.read_text(encoding="utf-8-sig"))
    inv_data: dict[str, Any] = {}
    if INV_MATRIX_PATH.exists():
        inv_data = json.loads(INV_MATRIX_PATH.read_text(encoding="utf-8-sig"))

    categories = [
        {
            "id": "BLK-C132",
            "category": "Mesures indépendantes C132 manquantes",
            "source": "BUILD07_SKIP_CLOSURE_MATRIX.json",
            "detail": "HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE : canal de mesure C132 NOT_PROVIDED (measurement_count = 0).",
            "present": bool(skip_data),
        },
        {
            "id": "BLK-PRE",
            "category": "Préconditions PRE authentiques",
            "source": "BUILD07_SKIP_CLOSURE_MATRIX.json",
            "detail": "PRE ALLOW authentique requis avant tout exercice positif ou négatif couplé au binding POST.",
            "present": bool(skip_data),
        },
        {
            "id": "BLK-EAH",
            "category": "Autorisation humaine exacte EAH",
            "source": "NATIVE_INVOCATION_MATRIX.json",
            "detail": "Approbation humaine exacte EAH absente pour exécution native.",
            "present": bool(inv_data),
        },
        {
            "id": "BLK-BINDING",
            "category": "Binding PRE/POST",
            "source": "BUILD07_SKIP_CLOSURE_MATRIX.json",
            "detail": "Le test direct POST avec binding absent retourne REJECTED avec zéro appel kernel.",
            "present": bool(skip_data),
        },
        {
            "id": "BLK-POST",
            "category": "Conditions POST",
            "source": "NATIVE_INVOCATION_MATRIX.json",
            "detail": "Nécessite opération exécutée + enregistrement POST lié au PRE.",
            "present": bool(inv_data),
        },
        {
            "id": "BLK-TECH",
            "category": "Dépendances techniques",
            "source": "BUILD07_SKIP_CLOSURE_MATRIX.json",
            "detail": "Fixture chaîne partagée court-circuite les cas négatifs POST quand PRE est HOLD.",
            "present": bool(skip_data),
        },
        {
            "id": "BLK-VAL",
            "category": "Conditions de validation",
            "source": "BUILD07_SKIP_CLOSURE_MATRIX.json",
            "detail": "Couverture négative isolable techniquement sans fabriquer d'ALLOW.",
            "present": bool(skip_data),
        },
    ]

    return {
        "schema": "OBSIDIA_V8_BLOCKERS_MATRIX_V1",
        "reduced_to_eah_only": False,
        "skip_count_source": skip_data.get("skip_count", 0),
        "all_exact_reasons": skip_data.get("all_exact_reasons", []),
        "categories": categories,
        "skipped_tests_sample": skip_data.get("tests", [])[:22],
        "invocation_components": inv_data.get("components", []),
    }
