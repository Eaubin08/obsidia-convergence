"""État de METADATA-05 et dossier final de la réunification : assemble des résultats ENREGISTRÉS, sans en inventer. Lecture seule en dehors de `ecrire`.

Mesuré une fois (long) : MESURES. Recalculable à l'identique : `construire`.
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

import obsidia_p1_metadata04_state_v1 as M4
import obsidia_p1_reunification_state_v1 as S

DOSSIER = S.REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_05"
P = "P1_CONSOLIDATION/07_VALIDATION/"
MESURES = ("CANDIDAT_LABORATOIRE.json", "MISSION_CONJOINTE.json", "PROFONDEUR_FONCTIONS.json", "GOBJECT_EXPOSITION.json", *(f"EPREUVE_{x}/RESULTAT.json" for x in ("REJEU_R8", "FINALITE_NEGATIVE", "F06", "ANALYSEUR_CODEX2", "OBSIDURE", "GOBJECT")))
ATTENTE = "OUVERT : décision du Fondateur non prise"

# fonction → (entrées, sorties, dépendances, limites, conditions d'exploitation)
FICHES = {
    1: ("fichier ou objet JSON, code source", "IR L2 et graphe typé, relus à l'identique", "Codex 1", "4096 nœuds par document (découpage vérifié au-delà)", "aucun outil externe"),
    2: ("demande produit, contrat de domaine, contexte", "contrat canonique candidat, observation OS4", "Codex 1, OS4", "domaines déclarés seulement ; aucune compréhension libre du langage naturel", "un contrat de domaine par métier"),
    3: ("source et format cible", "traduction, chemin suivi, pertes déclarées", "Codex 1, outils du poste", "équivalence de sens non affirmée ; cinq passes LLVM refusées", "WSL pour les chemins LLVM, WebAssembly, GObject"),
    4: ("organisation déclarée, transitions", "vues, complétude, évolution vérifiée", "Codex 3 (BUILD01-03)", "déclarations, pas de preuve d'identité", "stockage local"),
    5: ("affectations, casquettes, actions demandées", "droit candidat ou refus motivé", "juridictions, article 33, article 53", "ne donne aucun droit réel", "familles d'acteurs déclarées"),
    6: ("missions, tâches, délégations", "dossiers de relecture, tâches bloquées", "Codex 3 (BUILD04, BUILD07)", "aucune délégation n'est accordée", "organisation cohérente"),
    7: ("graphe de tâches, besoins, observations de ressources", "ordre, plan proposé, conflits, révision", "Codex 3 (BUILD11), planification nouvelle", "aucun déclenchement réel ; plan glouton", "durées estimées et capacités observées"),
    8: ("faits de la chaîne, isolation Git", "avis de quatre agents, signalements", "Sigma", "consultatif : n'arrête ni n'autorise", "un dépôt de travail isolé"),
    9: ("besoin, contrat, mandat, cas d'essai", "candidat qualifié en bac à sable", "Codex 1, 2, 3, Obsidure", "jamais appliqué ; qualité bornée par les cas fournis", "WSL (refus sinon)"),
    10: ("format, domaine, mandat", "capacité candidate ou manque nommé", "Codex 3", "sélection, pas d'appel d'exécuteur", "mandat en cours de validité"),
    11: ("candidat, cible, contexte", "enveloppe liée, contrôle PRE, reçu relu", "binder, C132, journal d'intention", "s'arrête à APPROVAL_ID_ABSENT", "approbation humaine et ticket natif"),
    12: ("commande CLI", "texte, sortie scellée, code retour", "toutes les zones", "CLI seulement ; aucune API client", "Python 3.13"),
    13: ("mission suspendue, point de reprise", "reprise acceptée ou refusée", "BUILD07, missions bornées", "la décision humaine n'est jamais supposée", "point de reprise scellé"),
    14: ("résultats, perspectives liées", "restitution contrôlée, omissions signalées", "Brody (article 11)", "neutralité, pas vérité", "au moins deux perspectives"),
    15: ("preuves, transitions, témoin", "historique chaîné, preuves conservées", "BUILD07, C26", "témoin de laboratoire : aucune indépendance", "témoin exploité hors du poste"),
}


def lire(nom: str) -> dict:
    return S._lire(DOSSIER / nom)


def _chaines_saines() -> list[dict]:
    m03 = M4.S.REPO / (P + "P1_METADATA_03")
    r = [S._lire(m03 / f"CHAINE_{n}.json") for n in ("OPTIMISER", "CONSTRUIRE")]
    return [{"etapes": [{"etape": e["etape"], "conforme": e.get("conforme", True)} for e in c.get("candidate", c)["etapes"]]} for c in r] + [{"etapes": [{"etape": e, "conforme": True} for e in c["etapes_conformes"]]} for c in M4.lire("COMPOSITIONS_CONSTRUIRE.json")["compositions"]]


def matrice() -> dict:
    """Même règle que METADATA-04. Les nouvelles épreuves s'ajoutent ; aucune ancienne n'est retirée, aucun seuil n'est changé."""
    import obsidia_p1_functional_matrix_v1 as F
    prof, ep = lire("PROFONDEUR_FONCTIONS.json"), S._lire(S.REPO / (P + "P1_METADATA_03/EPREUVES_ORGANES.json"))
    ep = ep.get("candidate", ep)
    preuves = {k: (v[0], (*v[1], *(("C.pre",) if k == "C07" else ()), *(x["epreuve"] for x in prof["epreuves"] if k in x["vise"])), v[2], v[3]) for k, v in F.PREUVES.items()}
    m = F.matrice(S._lire(S.REPO / (P + "P1_METADATA_03/COUVERTURE_15_27_105.json")), {"epreuves": [*ep["epreuves"], *prof["epreuves"]]}, M4.lire("CAMPAGNE_GOUVERNER.json"), _chaines_saines(), preuves)
    m["schema"], m["avant"] = "P1_METADATA_05_FUNCTIONAL_MATRIX_V1", M4.lire("MATRICE_15_27.json")["bilan"]
    for x in m["fonctions"]:
        x["fiche"] = dict(zip(("entrees", "sorties", "dependances", "limites", "conditions_d_exploitation"), FICHES[x["id"]]))
    return m


def _essai(d: str) -> dict:
    r = lire(f"EPREUVE_{d}/RESULTAT.json")
    return {"actuel": [r["versions"]["actuel"]["reussis"], r["versions"]["actuel"]["echecs"]], "candidat": [r["versions"]["candidat"]["reussis"], r["versions"]["candidat"]["echecs"]], "suites_natives": r["suites_natives"]["candidat"], "changements_des_suites": len(r["suites_natives"]["changements"]), "regressions": r["regressions_du_candidat"]}


def correctifs() -> list[dict]:
    import obsidia_p1_lab_candidate_v1 as L
    cmd = {c["correctif"]: c for c in L.commandes()}
    lab = lire("CANDIDAT_LABORATOIRE.json")
    epingles = {"finalite": "manifestes de la qualification consolidée du 23/12 (S35, D6, D7) : à rejouer, K1 compris, par le Fondateur", "analyseur": "candidate/codex2_tinygrad_reverse/MANIFEST_SHA256.json : empreinte à renouveler",
                "rejeu": "aucun manifeste d'exécution ; SOURCE_MANIFEST (inventaire) le cite", "grammaire": "aucun manifeste d'exécution ; SOURCE_MANIFEST (inventaire) le cite"}
    effets = {"rejeu": "un reçu qui déclare un effet sans autorisation applicable (absente, d'une autre demande, périmée, postérieure) n'est plus jamais VERIFIED", "finalite": "le reçu scellé d'annulation est produit et rejouable ; l'opération suivante n'est plus bloquée",
              "grammaire": "une invocation seulement disponible, ou seulement déclarée, est refusée ; le programme rejoint le modèle Lean sur les 20 cas", "analyseur": "une lambda passée en argument est relue exactement ; rien n'est exécuté de plus"}
    limites = {"rejeu": "aucun producteur réel de reçu V2 n'existe dans P1 ; l'heure d'exécution n'est pas portée par le reçu : dans ce cas le verdict est INCOMPLETE", "finalite": "clé et montage de laboratoire ; K1 non rejoué", "grammaire": "tableau fini comparé : pas une preuve du programme ; l'obligation d'origine reste ouverte",
               "analyseur": "du code auparavant mis en HOLD atteint désormais le bac à sable confiné, dont les règles ne changent pas"}
    return [{"id": k, **cmd[k], "effet": effets[k], "limite": limites[k], "epingle_par": epingles[k], "essais": _essai(d), "empreintes": lab["empreintes"][k], "etat": "CANDIDAT EPROUVE, NON APPLIQUE"} for k, d in (("rejeu", "REJEU_R8"), ("finalite", "FINALITE_NEGATIVE"), ("grammaire", "F06"), ("analyseur", "ANALYSEUR_CODEX2"))]


def lots() -> dict:
    """Les neuf lots restants, regroupés en quatre décisions. Documenter une décision ne ferme pas un lot."""
    import obsidia_p1_decision_options_v1 as O
    m4 = M4.lire("FERMETURE_DES_LOTS.json")
    ouverts = {x["lot"]: x["module"] for x in m4["lots"] if x["fermeture"] == "OUVERT"}
    c = {x["id"]: x for x in correctifs()}
    ob, gi, ex, obs = lire("EPREUVE_OBSIDURE/RESULTAT.json"), lire("EPREUVE_GOBJECT/RESULTAT.json"), lire("GOBJECT_EXPOSITION.json"), O.obsidure()
    chargees = sorted({b for e in ex["espaces"] for b in e["bibliotheques_de_plus_que_le_socle"]})
    n = lambda r, v: sum(x == "REUSSI" for x in r["versions"][v]["epreuve"].values())  # noqa: E731
    d = [
        {"decision": "FINALITE_NEGATIVE", "lots": ["LOT-8ea191487e", "LOT-1714b3b0be", "LOT-96cb24266d"], "probleme": "Après un refus POST, P1 rétablit bien le fichier, mais le module actuel ne produit pas le reçu scellé d'annulation : le journal reste ouvert et bloque l'écriture gouvernée suivante.",
         "options": [{"option": "APPLIQUER le correctif", "consequence": "reçu d'annulation produit, rejouable ; opérations suivantes possibles", "garanties": "aucune retirée ; la qualification du 23/12 est à rejouer", "commande": c["finalite"]["appliquer"]}, {"option": "NE RIEN CHANGER", "consequence": "après chaque refus POST, une intervention manuelle est nécessaire", "garanties": "continuité non assurée", "commande": None}],
         "essais": c["finalite"]["essais"], "recommandation": "APPLIQUER, puis rejouer vous-même la qualification du 23/12 (K1 compris)"},
        {"decision": "OBSIDURE", "lots": ["LOT-cde5d937f9", "LOT-2b03d60a22"], "probleme": "Le manifeste attend une version d'Obsidure antérieure à celle qui est présente ; la portabilité reste en HOLD.",
         "options": [{"option": "RECONNAITRE la version présente", "consequence": "Obsidure passe à AVAILABLE_PINNED ; le HOLD global reste, à cause d'Ecom", "garanties": "conserve : " + ", ".join(obs["garanties_perdues_en_restaurant"]), "commande": ob["commande"], "essai_natif_a_adapter": ob["essais_natifs_a_adapter"]}, {"option": "RESTAURER la version attendue", "consequence": "empreinte conforme", "garanties": "perdues : " + ", ".join(obs["garanties_perdues_en_restaurant"]), "commande": None}, {"option": "NE RIEN CHANGER", "consequence": "HOLD maintenu", "garanties": "inchangées", "commande": None}],
         "essais": {"epreuve": [n(ob, "candidat"), len(ob["versions"]["candidat"]["epreuve"])], "conforme": ob["candidat_conforme"]}, "recommandation": "RECONNAITRE : aucune fonction ni signature perdue"},
        {"decision": "GOBJECT", "lots": ["LOT-1539dde4f5", "LOT-96f21de074", "LOT-31e8c9d47a"], "probleme": f"L'ancienne version ne lisait que quatre espaces de noms ; P1 en lit {ex['nombre']}. Lire un espace charge ses bibliothèques natives dans WSL : jusqu'à {len(chargees)} de plus que le socle.",
         "options": [{"option": "LISTE DECLAREE", "consequence": "quatre espaces par défaut ; tout autre doit être nommé à chaque appel ; le catalogue liste encore les noms", "garanties": "aucun chargement natif sans demande explicite", "commande": gi["commande"], "essai_natif_a_adapter": gi["essais_natifs_a_adapter"]}, {"option": "TOUT LIRE (actuel)", "consequence": "couverture maximale", "garanties": "l'élargissement reste implicite", "commande": None}],
         "essais": {"epreuve": [n(gi, "candidat"), len(gi["versions"]["candidat"]["epreuve"])], "conforme": gi["candidat_conforme"]}, "exposition": {"espaces": ex["nombre"], "bibliotheques_en_plus": chargees}, "recommandation": "LISTE DECLAREE"},
        {"decision": "RELATIONS_DE_CONTROLE", "lots": ["LOT-681701c80a"], "probleme": "L'ancien registre conclut à une SUCCESSION par composition ; le moteur actuel conclut à une ATTEIGNABILITE. Ce sont deux contrats différents.",
         "options": [{"option": "GARDER la divergence consignée", "consequence": "le registre reste une archive ; les trois relations sont employées séparément", "garanties": "aucune succession n'est inventée", "commande": None}, {"option": "MARQUER le registre remplacé", "consequence": "ferme le lot", "garanties": "affirmerait une équivalence qui n'existe pas", "commande": None}],
         "essais": "voir RELATIONS_DE_CONTROLE.json : comparaison avec l'arbre de domination de LLVM", "recommandation": "GARDER la divergence, et accepter que ce lot soit clos comme archive"}]
    vus = [l for x in d for l in x["lots"]]
    for x in d:
        x["etat"], x["sources"] = ATTENTE, [ouverts[l] for l in x["lots"]]
    assert sorted(vus) == sorted(ouverts)
    return {"schema": "P1_METADATA_05_OPEN_LOTS_V1", "total": m4["total"], "clotures": m4["total"] - len(ouverts), "ouverts": len(ouverts), "decisions": d, "fermes_par_cette_campagne": 0, "motif": "tout ce qui est technique est éprouvé ; ce qui reste est un choix qui appartient au Fondateur"}


def attestation() -> dict:
    """Ecom : périmètre, provenance, contrat, préconditions. HOLD conservé."""
    import obsidia_p1_decision_options_v1 as O
    a = O.attestation()
    return {**a, "schema": "P1_METADATA_05_ECOM_ATTESTATION_V1", "consommateurs": {"sigma/domains/ecom_agents.py": "agents Ecom : lisent l'état attesté", "sigma/registry.py et sigma/protocols.py": "inscrivent ces agents dans Sigma"}, "portee": "signaux marchands entrants ; aucune autre voie de P1 ne lit ce module",
            "preconditions_pour_lever_le_HOLD": ["décision du Fondateur d'ouvrir la voie Ecom", "empreinte épinglée après relecture", "une clé par source, remise hors du dépôt", "registre de nonces et de révocations durable", "identité de clé versionnée : aujourd'hui k1 pour toutes les sources"], "HOLD": "CONSERVE", "epingle": False}


def constitution() -> dict:
    from obsidia_p1_native_organs_v1 import DISPOSITIONS
    d = json.loads(DISPOSITIONS.read_text(encoding="utf-8-sig"))
    return {"entrees": len(d["entries"]), "statuts_conserves": dict(sorted(collections.Counter(e["status"] for e in d["entries"]).items())), "modifiees": 0, "ratifiee": False, "preuve_formelle_ajoutee": 0, "lecture": "statuts repris de BUILD10, non relevés par cette campagne"}


def contrats() -> dict:
    j = lire("MISSION_CONJOINTE.json")
    n = {k: v["etapes"] for k, v in j["mission"]["chaines"].items()}
    d = j["dependances_observees"]
    return {"GOUVERNER": {"entree": "organisation déclarée, contexte, période précédente", "sortie": "dossier de relecture, plan de capacité, preuves à conserver", "arret": "tout organe bloquant qui refuse", "etapes": n["GOUVERNER"], "depend_de": d["GOUVERNER"]},
            "CONSTRUIRE": {"entree": "besoin, mandat, cas d'essai", "sortie": "candidat qualifié, jamais appliqué", "arret": "capacité, mandat, spécification, essai ou préparation refusés", "etapes": n["CONSTRUIRE"], "depend_de": d["CONSTRUIRE"]},
            "OPTIMISER": {"entree": "deux versions, fonctions à préserver, cas", "sortie": "mesures, verdict de préservation, candidat", "arret": "une fonction ni identique, ni prouvée, ni essayée", "etapes": n["OPTIMISER"], "depend_de": d["OPTIMISER"]},
            "commun": "dernière étape : porte KX108, réponse HOLD ; aucune autorisation, aucun ticket"}


ACQUIS = {"Codex 1": ["IR L2, grammaire et algèbre", "routeur structurel et composition de traductions", "projection LLVM textuelle récupérée, désormais complétée (switch, invoke)", "43 registres rejoués, 14 programmes S35 retrouvés"],
          "Codex 2": ["analyse Python, Java, TypeScript", "équivalences prouvées sur entiers, booléens et bits", "lois binaires confrontées à Codex 1"],
          "Codex 3": ["administration, missions et délégations", "optimisation structurelle, projets d'ingénierie", "exécution gouvernée, admission des ressources, convergence constitutionnelle"],
          "NOUVEAU (non historique)": ["planification, comparaison et révision de capacité (METADATA-04 et 05)"]}
LIMITES = ["Laboratoire et données fictives : aucune organisation réelle.", "Aucune fonction n'est qualifiée intégralement ni commercialement.", "Aucun effet réel : le contrôle PRE s'arrête faute d'approbation humaine.", "Les quatre correctifs ne sont pas appliqués : le runtime actuel garde leurs défauts.",
           "Aucune API client, aucun compte, aucun stockage partagé : la CLI seulement.", "Le témoin externe (C26) est une clé de laboratoire.", "La construction et les mesures exigent WSL."]
DECISIONS = ["Appliquer ou non chacun des quatre correctifs", "Obsidure : reconnaître, restaurer ou laisser en HOLD", "GObject : liste déclarée ou lecture de tout", "Relations de contrôle : clore l'ancien registre comme archive", "Ecom : ouvrir ou non cette voie", "F-06 : scinder l'obligation en modèle et programme",
             "Resources : adopter ou non cette acquisition nouvelle", "Constitution : ratification (C27)", "Offres : contenu, prix, conditions", "Témoin externe : qui l'exploite"]


def dossier_final() -> dict:
    l, m, j, c = lots(), matrice(), lire("MISSION_CONJOINTE.json"), lire("CANDIDAT_LABORATOIRE.json")
    meta = S._lire(S.RUNTIME / "apps/p1_governance_console/reference/P1_FUNCTION_METADATA_V1.json")
    cles = sorted({k for k in _noms(meta) if k.startswith("reunification ")})
    return {"schema": "P1_REUNIFICATION_FINAL_DOSSIER_V1", "lots": {k: l[k] for k in ("total", "clotures", "ouverts")}, "symboles": M4.lire("FERMETURE_DES_LOTS.json")["symboles"], "acquisitions": ACQUIS, "correctifs": [{k: x[k] for k in ("id", "fichier", "effet", "limite", "essais", "etat", "appliquer")} for x in correctifs()],
            "matrice": {"avant": m["avant"], "apres": m["bilan"], "integralement_qualifiees": 0, "autorisees": 0, "defauts": m["defauts"]}, "constitution": constitution(), "contrats_des_chaines": contrats(), "commandes_cli": cles,
            "mission_conjointe": {"conforme": j["conforme"], "liaisons": j["mission"]["liaisons"], "alterations_arretees": sum(j["alterations_arretees_au_bon_endroit"].values()), "alterations": len(j["alterations"]), "autorisations": j["autorisations"]},
            "candidat_de_laboratoire": {"bilan": c["bilan"], "regressions_fonctionnelles": c["regressions_fonctionnelles"]}, "garanties": sorted({x["garantie"] for x in m["fonctions"]}), "limites": LIMITES, "decisions_humaines": DECISIONS,
            "serie_metadata": "TERMINEE sur le plan technique ; suite : P1-FUNCTIONAL (PLAN_P1_FUNCTIONAL.md)", "decision_authority": "KX108_ONLY", "FREEZE": "HOLD", "RELEASE": "HOLD", "VOIE_B": "HOLD"}


def _noms(v):
    if isinstance(v, dict):
        for k, x in v.items():
            yield str(k)
            yield from _noms(x)
    elif isinstance(v, list):
        for x in v:
            yield from _noms(x)


def construire() -> dict:
    import obsidia_p1_control_relations_v1 as R
    import obsidia_p1_resources_v1 as K
    return {"MATRICE_15_27.json": matrice(), "LOTS_ET_DECISIONS.json": lots(), "CORRECTIFS.json": {"schema": "P1_METADATA_05_FIXES_V1", "correctifs": correctifs(), "appliques": 0}, "ATTESTATION_ECOM.json": attestation(), "RELATIONS_DE_CONTROLE.json": R.etude_reelle(), "RESSOURCES.json": K.etude(), "DOSSIER_FINAL_REUNIFICATION.json": dossier_final()}


def ecrire(dossier: Path = DOSSIER) -> dict:
    d = construire()
    for n, x in d.items():
        (dossier / n).write_text(json.dumps(x, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return d


if __name__ == "__main__":
    r = ecrire()
    print(json.dumps({"matrice": r["MATRICE_15_27.json"]["bilan"], "defauts": r["MATRICE_15_27.json"]["defauts"], "lots": r["DOSSIER_FINAL_REUNIFICATION.json"]["lots"], "commandes": len(r["DOSSIER_FINAL_REUNIFICATION.json"]["commandes_cli"])}, ensure_ascii=False))
