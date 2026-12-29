"""P1-OPERATIONAL-01 : organisations FICTIVES d'essai pour l'accueil, le diagnostic, les paliers et le pilote externe. Aucune personne, aucun client, aucune mesure réels."""
from __future__ import annotations

import copy

import obsidia_p1_functional03_data_v1 as F

A0, FIN = "2026-12-15T10:00:00Z", "2027-12-31T00:00:00Z"
CAS = {
    "COMMERCE": {"org": "org:o1-librairie", "nom": "librairie fictive", "unites": ["unit:boutique", "unit:reserve"], "outils": [("software:caisse", "SOFTWARE", 1, "licence"), ("tool:poste", "TOOL", 2, "poste"), ("resource:stock", "OTHER", 40, "article")],
                 "processus": [("commander", "commercial", 5, [("relever-ventes", "actor:noe", "software:caisse", 1, []), ("choisir", "actor:ada", "tool:poste", 2, ["relever-ventes"]), ("verifier", "actor:lin", "tool:poste", 0.5, ["choisir"])]), ("inventorier", "logistique", 1, [("compter", "actor:noe", "tool:poste", 6, []), ("corriger", "actor:noe", "software:caisse", 2, ["compter"])])],
                 "incidents": [{"processus": "inventorier", "nombre": 4, "cause": None}], "optimisations": ["commercial", "logistique", "marketing", "financier", "strategique"], "outil": ("gestion", 0)},
    "INDUSTRIE": {"org": "org:o1-fonderie", "nom": "fonderie fictive", "unites": ["unit:atelier", "unit:controle"], "outils": [("tool:four", "TOOL", 1, "four"), ("tool:poste", "TOOL", 2, "poste"), ("software:mesure", "SOFTWARE", 1, "licence")],
                  "processus": [("couler", "operationnel", 10, [("preparer", "actor:noe", "tool:poste", 1, []), ("cuire", "actor:noe", "tool:four", 4, ["preparer"])]), ("controler", "qualite", 10, [("mesurer", "actor:lin", "software:mesure", 1, []), ("trancher", "actor:lin", "tool:poste", 0.5, ["mesurer"])])],
                  "incidents": [{"processus": "couler", "nombre": 3, "cause": "température instable"}], "optimisations": ["operationnel", "qualite", "energetique", "environnemental", "humain"], "outil": ("maintenance", 0)},
    "ADMINISTRATION": {"org": "org:o1-mairie", "nom": "service administratif fictif", "unites": ["unit:accueil", "unit:instruction"], "outils": [("tool:guichet", "TOOL", 2, "guichet"), ("software:dossiers", "SOFTWARE", 3, "licence"), ("tool:poste", "TOOL", 2, "poste")],
                       "processus": [("instruire", "organisationnel", 20, [("recevoir", "actor:noe", "tool:guichet", 0.5, []), ("instruire", "actor:ada", "software:dossiers", 1, ["recevoir"]), ("relire", "actor:lin", "software:dossiers", 0.5, ["instruire"])]), ("archiver", "informatique", 2, [("trier", "actor:noe", "software:dossiers", 2, ["ranger"]), ("ranger", "actor:noe", "tool:poste", 1, ["trier"])])],
                       "incidents": [], "optimisations": ["organisationnel", "informatique", "cognitif", "algorithmique"], "outil": ("gestion", 1)}}
OBJECTIFS = {"observer": "savoir ce qui existe", "diagnostiquer": "établir l'état initial", "proposer": "comparer des améliorations", "preparer": "préparer un outil", "qualifier": "essayer l'outil en laboratoire", "presenter": "remettre une proposition à l'autorité", "attendre": "demander sans exécuter"}
MISSIONS = {n: "mission:" + n for n in OBJECTIFS}
DROITS = {"actor:ada": ["LIRE", "ORGANISER", "PILOTER", "AVISER"], "actor:lin": ["LIRE", "PILOTER", "AVISER"], "actor:mia": ["LIRE", "APPROUVER", "AVISER"], "actor:noe": ["LIRE", "PILOTER"]}
DEUX = {"pilote": "actor:ada", "verificateur": "actor:lin"}


def declaration(cas: str, org: str | None = None) -> dict:
    c = CAS[cas]
    o, (u1, u2) = [x[0] for x in c["outils"]], c["unites"]
    aff = lambda a, f, u, r, m=(): {"acteur": a, "fonction": "function:" + f, "unite": u, "responsabilites": ["responsibility:" + x for x in r], "outils": o, "jusqu_a": FIN, "mandats": [{"mandat": x, "expire": FIN} for x in m]}  # noqa: E731
    return {"schema": "P1_ACCUEIL_ORGANISATION_V1", "organisation": org or c["org"], "nom": c["nom"], "a": A0, "unites": [{"ref": u, "nature": "SERVICE"} for u in c["unites"]],
            "acteurs": [{"ref": a, "genre": "NATURAL_PERSON", "droits": d} for a, d in DROITS.items()],
            "responsabilites": [{"ref": "responsibility:pilotage", "nature": "ORGANIZATIONAL"}, {"ref": "responsibility:controle", "nature": "VALIDATION"}, {"ref": "responsibility:exploitation", "nature": "OPERATIONAL"}, {"ref": "responsibility:donnees", "nature": "TECHNICAL"}],
            "affectations": [aff("actor:ada", "pilotage", u1, ["pilotage"], ["mandat:e02:crm_lecture"]), aff("actor:lin", "controle", u2, ["controle"], ["mandat:e02:reservation_stock"]), aff("actor:mia", "direction", u1, ["pilotage"]), aff("actor:noe", "exploitation", u2, ["exploitation"])],
            "delegations": [{"ref": "delegation:suppleance", "de": "actor:ada", "a": "actor:lin", "objectif": "objective:observer", "expire": FIN}],
            "objectifs": [{"ref": "objective:" + n, "texte": t, "unite": u1, "responsable": "actor:ada", "verificateur": "actor:lin", "participants": ["actor:noe"], "responsabilites": ["responsibility:pilotage"], "critere": {"mesure": "étapes terminées et relues", "cible": 1},
                           "taches": [{"ref": "travail", "acteurs": ["actor:ada"], "outils": ["tool:poste"]}, {"ref": "relecture", "nature": "VERIFY", "acteurs": ["actor:lin"], "outils": ["tool:poste"], "apres": ["travail"]}]} for n, t in OBJECTIFS.items()],
            "outils": [{"ref": r, "nature": n, "capacite": v, "unite": u} for r, n, v, u in c["outils"]], "donnees_confiees": [{"ref": "donnee:exports", "nature": "exports fictifs", "finalite": "diagnostic", "personnelles": False, "retrait": "suppression de la base de l'organisation"}],
            "contraintes": [{"ref": "contrainte:un-poste-libre", "texte": "garder un poste libre pour l'accueil", "outil": "tool:poste", "au_plus": 1}], "autorisations": [], "interdictions": [{"ref": "interdiction:connecteurs", "fonction": "connecteur.appeler", "motif": "aucun logiciel réel relié"}],
            "retrait": {"conditions": ["demande écrite de l'organisation", "fin de la période convenue"], "restitution": "export des missions, du journal et des propositions"}}


def etat_initial(cas: str) -> dict:
    c = CAS[cas]
    fam, i = c["outil"]
    m = F.FAMILLES[fam][i]
    return {"origine": "FICTIVE", "processus": [{"ref": r, "domaine": d, "fois_par_semaine": n, "etapes": [{"ref": e, "acteur": a, "outil": o, "duree_h": h, "apres": ap} for e, a, o, h, ap in ts]} for r, d, n, ts in c["processus"]], "incidents": c["incidents"],
            "optimisations": {d: F.contrat(d) for d in c["optimisations"]}, "besoins_outils": [{"ref": "besoin:" + m[0], "objectif": f"disposer d'un outil : {m[0]}", "modele": m[2]}]}


def workflow(cas: str, objectif: str, org: dict) -> dict:
    """Le travail du palier, par les fonctions natives. La dernière étape attend toujours une personne."""
    import obsidia_p1_integrated_journeys_v1 as J
    import obsidia_p1_need_translation_v1 as T
    d = lambda i, c="": {"$de": i, "champ": c}  # noqa: E731
    p, v = DEUX["pilote"], DEUX["verificateur"]
    fin = lambda x, dep: {"id": "rendre", "fonction": "besoin.traduire", "acteur": v, "entree": {"valeur": x}, "depend_de": dep, "approbation": True}  # noqa: E731
    fam, i = CAS[cas]["outil"]
    m = F.FAMILLES[fam][i]
    construire = [{"id": "choisir", "fonction": "construction.choisir", "acteur": p, "entree": {"modele": m[2]}}, {"id": "contrat", "fonction": "besoin.composer", "acteur": p, "depend_de": ["choisir"], "entree": {"besoin": {"classe": "APPLICATION", "objectif": m[0], "contrat": {"modele": m[2], "choix": d("choisir")}}}},
                  {"id": "construire", "fonction": "outil.construire", "acteur": p, "depend_de": ["contrat"], "entree": {"besoin": d("contrat", "besoin")}}]
    if objectif == "observer":
        return {"etapes": [{"id": "examiner", "fonction": "organisation.examiner", "acteur": p, "ressources": {"tool:poste": {"quantite": 1, "unite": "poste"}}}, fin({"missions": d("examiner", "missions")}, ["examiner"])]}
    if objectif == "diagnostiquer":
        return {"etapes": [{"id": "diagnostic", "fonction": "diagnostic.initial", "acteur": p, "entree": etat_initial(cas)}, fin({"constats": d("diagnostic", "constats")}, ["diagnostic"])]}
    if objectif == "proposer":
        return T.traduire({"classe": "OPTIMISER", "objectif": OBJECTIFS["proposer"], "contrat": {"acteurs": DEUX, "optimisation": F.contrat(CAS[cas]["optimisations"][0])}}, org=org)["workflow"]
    if objectif == "preparer":
        return {"etapes": [*construire, fin({"candidat": d("construire", "candidat_sha256")}, ["construire"])]}
    if objectif == "qualifier":
        return {"etapes": [*construire, {"id": "essayer", "fonction": "outil.executer", "acteur": v, "depend_de": ["construire"], "entree": {"source": d("construire", "candidat"), "appels": m[4]}}, fin({"essais": d("essayer", "verifies")}, ["essayer"])]}
    if objectif == "presenter":
        w = copy.deepcopy(T.traduire(J.commerciale(5), org=org)["workflow"])
        for t in w["etapes"]:                                                  # le poste de travail porte ici un autre nom que dans le parcours d'origine
            if t.get("ressources"):
                t["ressources"] = {"tool:poste" if r == "tool:desk" else r: b for r, b in t["ressources"].items()}
        return w
    return {"etapes": [{"id": "demander", "fonction": "effet.demander", "acteur": p, "entree": {"operation": "WORLD_ACTION"}, "approbation": True}]}
