"""P1-FUNCTIONAL-01 : ce que les décisions du Fondateur ont changé dans les constats des dossiers METADATA.

Les dossiers METADATA sont des constats datés : ils ne sont pas réécrits. Ce module recalcule les mêmes synthèses sur le runtime actuel et relève chaque
valeur qui diffère. Une différence que le registre ne contient pas est une régression, jamais une évolution.
"""
from __future__ import annotations

import json
from pathlib import Path

import obsidia_p1_reunification_state_v1 as S

DOSSIER = S.REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_FUNCTIONAL_01"
REGISTRE = DOSSIER / "EVOLUTION_DES_CONSTATS.json"


def differences(avant, apres, chemin: str = "") -> dict[str, list]:
    if isinstance(avant, dict) and isinstance(apres, dict):
        r = {}
        for k in sorted({*avant, *apres}):
            r |= differences(avant.get(k, "<absent>"), apres.get(k, "<absent>"), f"{chemin}/{k}")
        return r
    if isinstance(avant, list) and isinstance(apres, list) and len(avant) == len(apres):
        r = {}
        for i, (a, b) in enumerate(zip(avant, apres)):
            r |= differences(a, b, f"{chemin}/{i}")
        return r
    return {} if avant == apres else {chemin: [avant, apres]}


def relever(dossier: Path, recalcul: dict) -> dict:
    out = {}
    for nom, x in recalcul.items():
        d = differences(S._lire(dossier / nom), json.loads(json.dumps(x)))
        if d:
            out[nom] = d
    return out


def registre(cle: str) -> dict:
    return S._lire(REGISTRE)["constats"][cle]["differences"]


def decisions() -> dict:
    return {d["decision"]: d for d in S._lire(DOSSIER / "DECISIONS_FONDATEUR.json")["decisions"]}
