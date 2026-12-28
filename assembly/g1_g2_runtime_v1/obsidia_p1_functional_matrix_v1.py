"""Matrice des 15 fonctions commerciales et des 27 capacités (P1-METADATA-04), huit dimensions, calculée à partir de résultats enregistrés.

Une fonction exercée une fois n'est PAS qualifiée. Le niveau est calculé par une règle fixe :
  EXERCEE       : appelée par une chaîne, sans contre-épreuve
  EPROUVEE      : une altération au moins change le résultat
  APPROFONDIE   : deux altérations au moins ET plusieurs contextes sains distincts (périodes de la campagne ou compositions)
Aucun niveau ne vaut qualification commerciale, ni autorisation.
"""
from __future__ import annotations

# identifiant → (étapes de chaîne, épreuves d'organe METADATA-03, altérations de campagne METADATA-04, garantie tenue)
G, O, C = "GOUVERNER", "OPTIMISER", "CONSTRUIRE"
SOCLE = ("CONTEXTE KX108 (lecture seule)", "PORTE KX108")
PREUVES = {
    1: (("OBSERVER", "REPRESENTER", "EXPRIMER ET TRADUIRE", "TRADUIRE LA STRUCTURE"), (), (), "entrée relue et représentée à l'identique par deux encodeurs"),
    2: (("CANONICALISER LA DEMANDE", "TRADUIRE LE DOMAINE"), ("C.traduction",), (), "demande contradictoire refusée"),
    3: (("COMPOSER LA TRADUCTION", "TRADUIRE LA STRUCTURE"), ("C.composition",), (), "aucun chemin inventé entre représentations"),
    4: (("DROITS ET RESPONSABILITES", "MISSIONS ET DELEGATIONS", "EVOLUTION DE L'ORGANISATION"), ("G.missions",), ("changement-non-declare", "service-ferme", "transitions-concurrentes"), "aucun changement d'organisation sans transition déclarée"),
    5: (("DROITS ET RESPONSABILITES", "JURIDICTION", "SEPARATION DES POUVOIRS", "DECISION INTERNE"), ("G.juridiction", "G.separation"), ("separation-rompue", "agent-suspendu-actif", "hors-juridiction"), "un droit vient d'une affectation active et compétente"),
    6: (("MISSIONS ET DELEGATIONS", "DOSSIERS DE MISSION", "CONTRATS DE MISSION"), ("G.missions", "G.contrat"), ("responsable-absent", "delegation-orpheline"), "une délégation suit ses parties et ne survit pas à leur départ"),
    7: (("WORKFLOW", "RESSOURCES", "PLANIFIER LA CAPACITE"), ("G.workflow", "C.workflow", "G.ressource"), ("capacite-depassee",), "ordre respecté ; ressource jamais allouée"),
    8: (("AVIS SIGMA",), ("G.sigma",), (), "avis consultatif, sans autorisation"),
    9: (("CONSTRUIRE LE CANDIDAT", "QUALIFIER", "ANALYSER LE CANDIDAT"), (), (), "candidat confiné, jamais appliqué"),
    10: (("COMPOSER LES CAPACITES", "RESSOURCES"), ("C.ressource",), (), "capacité indisponible refusée"),
    11: (("PREPARER L'EXECUTION GOUVERNEE", "CONTROLE PRE", "BINDER ET RECU"), ("C.enveloppe", "C.pre", "C.binder"), (), "cible, autorité et reçu liés ; aucune exécution sans ALLOW natif"),
    12: (("OBSERVER", "EXPRIMER ET TRADUIRE"), (), (), "CLI seulement ; aucune API client"),
    13: (("ATTENTE ET REPRISE", "CONTINUITE (point de reprise)"), ("G.attente", "G.reprise"), (), "reprise refusée si l'état a changé"),
    14: (("RESTITUER ET PROUVER", "NEUTRALITE DE LA RESTITUTION", "EXAMEN CONTRADICTOIRE"), ("G.neutralite",), ("restitution-partiale", "partie-non-entendue"), "restitution neutre et parties entendues"),
    15: (("RESTITUER ET PROUVER", "ANCRAGE ANTI-RETOUR", "CONSERVATION DES PREUVES"), ("G.ancrage", "G.conservation"), ("preuve-perdue", "histoire-reecrite"), "aucune preuve connue ne disparaît, le passé ne se réécrit pas"),
    "C01": (("CONSTITUTION", "CONTINUITE DES OBLIGATIONS"), ("G.constitution", "C.constitution"), ("obligation-perdue",), "disposition inexistante refusée ; obligation conservée"),
    "C02": (("SEPARATION DES POUVOIRS",), ("G.separation",), ("separation-rompue",), "aucun agent ne cumule proposition et exécution"),
    "C03": (("FAMILLES D'AUTORITE",), ("G.familles",), (), "acteur non classé refusé"),
    "C04": (("CONTROLE PRE", *SOCLE), ("C.pre",), (), "HOLD par défaut"),
    "C05": (("SEPARATION PRE / ACT / POST",), ("C.journal",), (), "effet hors autorisation détecté"),
    "C06": (("AVIS SIGMA",), ("G.sigma",), (), "consultatif"),
    "C07": (("PREPARER L'EXECUTION GOUVERNEE", "CONTROLE PRE"), ("C.enveloppe",), (), "préconditions lues, HOLD conservé"),
    "C08": (("DROITS ET RESPONSABILITES", "JURIDICTION"), ("G.juridiction",), ("agent-suspendu-actif",), "la casquette active porte la compétence"),
    "C09": (("MISSIONS ET DELEGATIONS", "EVOLUTION DE L'ORGANISATION"), ("G.missions",), ("delegation-orpheline", "responsable-absent"), "délégation bornée et révocable"),
    "C10": (("JURIDICTION", "DECISION INTERNE"), ("G.juridiction",), ("hors-juridiction",), "décision hors juridiction refusée"),
    "C11": (("DROITS ET RESPONSABILITES", "EVOLUTION DE L'ORGANISATION"), ("G.missions",), ("changement-non-declare", "service-ferme"), "histoire de l'organisation vérifiable"),
    "C12": (("DROITS ET RESPONSABILITES", "RESPONSABILITES CAUSALES"), ("G.responsabilites",), ("agent-suspendu-actif", "cause-sans-preuve"), "responsabilité appuyée par une preuve"),
    "C13": (("SEPARATION DES POUVOIRS", "INTERFACES D'ECRITURE"), ("G.separation", "G.interfaces"), ("separation-rompue",), "agents non souverains"),
    "C14": (("CONSTRUIRE LE CANDIDAT", "ANALYSER LE CANDIDAT"), (), (), "proposition confinée"),
    "C15": (("NEUTRALITE DE LA RESTITUTION", "EXAMEN CONTRADICTOIRE"), ("G.neutralite",), ("restitution-partiale",), "omission détectée"),
    "C16": (("MEMOIRE FRACTALE",), ("G.memoire",), (), "relation falsifiée refusée à la relecture"),
    "C17": (("COUCHES OS0-OS4",), ("G.os",), (), "unité non prévue refusée"),
    "C18": (("INTERFACES D'ECRITURE", "FAMILLES D'AUTORITE", "INCIDENT"), ("G.interfaces", "G.familles"), ("cause-sans-preuve",), "source gouvernée manquante détectée"),
    "C19": (("COMPRENDRE (forme des missions)", "MESURER", "MESURER L'EXECUTION", "PLANIFIER LA CAPACITE"), ("O.mesure",), ("capacite-depassee",), "gain observé, jamais supposé"),
    "C20": (("CONSTRUIRE LE CANDIDAT", "QUALIFIER", "GOUVERNER LE MANDAT"), ("C.enveloppe",), (), "construction en laboratoire seulement"),
    "C21": (("REMONTEE EXTERNE",), ("G.remontee",), (), "source inconnue refusée"),
    "C22": (("OFFRE",), ("G.offre",), (), "aucune offre validée sans décision"),
    "C23": (("CONSERVER LES PROJETS", "CONSERVATION DES PREUVES"), ("G.conservation",), ("preuve-perdue",), "source protégée inchangée"),
    "C24": (SOCLE, (), (), "frontière de contexte en lecture seule"),
    "C25": (("REPRESENTER", "TRADUIRE LA STRUCTURE", "COMPOSER LA TRADUCTION"), ("C.composition",), (), "borne native de l'IR conservée"),
    "C26": (("ANCRAGE ANTI-RETOUR",), ("G.ancrage",), ("histoire-reecrite",), "retour en arrière détecté par un témoin de laboratoire"),
    "C27": ((), (), (), "aucune : actes humains et externes"),
}


def matrice(couverture: dict, epreuves: dict, campagne: dict, constructions: list[dict], preuves: dict | None = None) -> dict:
    """`constructions` : résultats de CONSTRUIRE et d'OPTIMISER. Chaque preuve citée est recherchée dans les résultats ; une preuve absente est signalée."""
    influents = {x["epreuve"] for x in epreuves["epreuves"] if x["influent"]}
    arretees = {x["alteration"]: x["arret"] for x in campagne["alterations"]}
    periodes = [set(p["etapes_conformes"]) for p in campagne["periodes"]]
    autres = [{e["etape"] for e in r["etapes"] if e["conforme"]} for r in constructions]
    lignes, defauts = [], []
    for x in couverture["fonctions_commerciales"] + couverture["capacites_techniques"]:
        etapes, ep, alt, garantie = (preuves or PREUVES)[x["id"]]
        r = x["reponses"]
        vues = [sum(e in p for p in periodes) for e in etapes]
        contextes = sum(any(e in p for e in etapes) for p in periodes) + sum(any(e in a for e in etapes) for a in autres)
        defauts += [f"{x['id']}:ETAPE_JAMAIS_CONFORME:{e}" for e in etapes if not any(e in p for p in periodes + autres)] + [f"{x['id']}:EPREUVE_NON_INFLUENTE:{e}" for e in ep if e not in influents] + [f"{x['id']}:ALTERATION_NON_ARRETEE:{a}" for a in alt if not arretees.get(a)]
        nb = len(ep) + len(alt)
        niveau = "NON_EXERCEE" if not contextes else "EXERCEE" if not nb else "APPROFONDIE" if nb >= 2 and contextes >= 2 else "EPROUVEE"
        manque = r["manque_reellement"]
        lignes.append({"id": x["id"], "nom": x["nom"], "presence": bool(r["existe"]), "raccordement": r["fonctionne_conjointement"], "influence": {"demontree": bool(nb), "contre_epreuves": [*ep, *alt]}, "execution": {"contextes_sains": contextes, "etapes": list(etapes)},
                       "qualification_fonctionnelle": {"niveau": niveau, "integrale": False, "reste": manque if not manque.startswith("rien") else "qualification hors laboratoire"}, "continuite": {"periodes": max(vues, default=0), "sur": len(periodes)} if any(vues) else "NON_EVALUEE_DANS_LA_DUREE",
                       "garantie": garantie, "autorisation": "AUCUNE (KX108 : HOLD)"})
    n = lambda ls, k: sum(l["qualification_fonctionnelle"]["niveau"] == k for l in ls)  # noqa: E731
    f, c = lignes[:15], lignes[15:]
    return {"schema": "P1_METADATA_04_FUNCTIONAL_MATRIX_V1", "regle": __doc__.split("Le niveau", 1)[1].strip(), "bilan": {q: {k: n(ls, k) for k in ("APPROFONDIE", "EPROUVEE", "EXERCEE", "NON_EXERCEE")} for q, ls in (("fonctions_15", f), ("capacites_27", c))},
            "integralement_qualifiees": 0, "autorisees": 0, "defauts": sorted(set(defauts)), "fonctions": f, "capacites": c}
