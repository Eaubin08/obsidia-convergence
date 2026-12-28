"""État de METADATA-04 : assemble les résultats enregistrés et recalcule les synthèses. Lecture seule en dehors de `ecrire`.

Résultats MESURÉS (longs, enregistrés une fois) : MESURES. Synthèses RECALCULABLES à l'identique : `construire`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import obsidia_p1_reunification_state_v1 as S

DOSSIER = S.REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_04"
MESURES = ("CAMPAGNE_GOUVERNER.json", "PROPOSITIONS_OPTIMISER.json", "COMPOSITIONS_CONSTRUIRE.json", "DIFFERENTIEL.json", "REPRISE_AU_CALME.json", "GOBJECT_SONDAGE.json", "EPREUVE_FINALITE_NEGATIVE/RESULTAT.json", "EPREUVE_REJEU_R8_R12/RESULTAT.json", "EPREUVE_F06/RESULTAT.json")


def lire(nom: str) -> dict:
    return S._lire(DOSSIER / nom)


def f06() -> dict:
    """Le tableau imprimé par Lean contre le programme : contrôle exhaustif sur 10 statuts × 2 natures, pas une preuve du programme."""
    import obsidia_p1_structural_obligations_v1 as Q
    m = {a: (b == "true", c == "true") for a, b, c in re.findall(r"CASE Statut\.(\w+) (true|false) (true|false)", (DOSSIER / "EPREUVE_F06/LEAN_SORTIE.txt").read_text(encoding="utf-8"))}
    p = {k: (v["declaration"] == "ACCEPTEE", v["invocation"] == "ACCEPTEE") for k, v in Q.conformite_des_phases()["matrice"].items()}
    ecarts = sorted(k for k in set(m) | set(p) if m.get(k) != p.get(k))
    e = lire("EPREUVE_F06/RESULTAT.json")
    return {"id": "F-06", "obligation_originale": "INCHANGEE", "modele": {"fichiers": ["IR_APPLICATION_GRAMMAR_CANDIDATE_V1.lean (inchangé)", "EPREUVE_F06/PHASES_ET_NATURES.lean (complément)"], "lean": "4.36.0, sortie 0, avertissements en erreurs", "axiomes": ["propext"], "ajout": "la phase « disponible » est désormais couverte"},
            "implementation": {"cases": 2 * len(m), "statuts_en_ecart": ecarts, "conforme_au_modele": not ecarts}, "candidat": {"conforme": e["candidat_conforme"], "corriges": e["corriges_par_le_candidat"], "applique": False},
            "lecture": "Le modèle est prouvé ; le programme actuel s'en écarte sur les statuts listés ; le correctif candidat les ferme sans être appliqué. Un tableau fini comparé n'est pas une preuve du programme."}


def construire() -> dict:
    import obsidia_p1_control_relations_v1 as R
    import obsidia_p1_decision_options_v1 as O
    import obsidia_p1_functional_matrix_v1 as M
    import obsidia_p1_lots_closure_v1 as L
    m03 = L.M03
    d = O.dossier()
    d["portabilite"][2]["sondage"] = lire("GOBJECT_SONDAGE.json")
    ep = S._lire(m03 / "EPREUVES_ORGANES.json")
    chaines = [S._lire(m03 / f"CHAINE_{n}.json") for n in ("OPTIMISER", "CONSTRUIRE")]
    chaines = [{"etapes": [{"etape": e["etape"], "conforme": e.get("conforme", True)} for e in c.get("candidate", c)["etapes"]]} for c in chaines] + [{"etapes": [{"etape": e, "conforme": True} for e in c["etapes_conformes"]]} for c in lire("COMPOSITIONS_CONSTRUIRE.json")["compositions"]]
    return {"FERMETURE_DES_LOTS.json": L.fermer(lire("DIFFERENTIEL.json"), lire("REPRISE_AU_CALME.json")), "MATRICE_15_27.json": M.matrice(S._lire(m03 / "COUVERTURE_15_27_105.json"), ep.get("candidate", ep), lire("CAMPAGNE_GOUVERNER.json"), chaines),
            "RELATIONS_DE_CONTROLE.json": R.etude(), "OPTIONS_DE_DECISION.json": d, "F06.json": f06()}


def ecrire(dossier: Path = DOSSIER) -> dict:
    d = construire()
    for nom, x in d.items():
        (dossier / nom).write_text(json.dumps(x, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return d


if __name__ == "__main__":
    r = ecrire()
    print(json.dumps({"lots": {k: r["FERMETURE_DES_LOTS.json"][k] for k in ("fermes", "ouverts", "sorts")}, "matrice": r["MATRICE_15_27.json"]["bilan"], "defauts": r["MATRICE_15_27.json"]["defauts"], "f06": r["F06.json"]["implementation"], "controle": r["RELATIONS_DE_CONTROLE.json"]["conforme"]}, ensure_ascii=False, indent=1))
