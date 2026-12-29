"""P1-FUNCTIONAL-03 : missions métiers composées — entreprise, administration, industrie, atelier et pilote Obsidia — dans le service commun.

Aucun code d'exécution propre : chaque fonction rend un BESOIN que le traducteur compile. Les personnes, organisations et données sont FICTIVES, sauf le relevé du pilote (lecture seule).
Les décisions de laboratoire sont prises par un personnage fictif ; aucune n'est prise à la place du Fondateur.
"""
from __future__ import annotations

import copy
from collections import Counter

import obsidia_p1_business_apps_v1 as A
import obsidia_p1_domain_optimization_v1 as OP
import obsidia_p1_functional03_data_v1 as F
import obsidia_p1_integrated_journeys_v1 as J
import obsidia_p1_internal_pilot_v1 as IP
import obsidia_p1_need_translation_v1 as T
import obsidia_p1_service_lab_v1 as L

D, DEUX = J.D, F.DEUX
_c = lambda *n: ["mandat:connecteur:" + x for x in n]  # noqa: E731
ORGANISATIONS = {
    "ENTREPRISE": {**J.ORGANISATIONS["B"], "org": "org:f3-entreprise", "mandats": {"actor:ada": ["mandat:e02:crm_lecture", *_c("labo-http", "labo-mcp")], "actor:lin": ["mandat:e02:reservation_stock"]}},
    "ADMINISTRATION": {**J.ORGANISATIONS["D"], "org": "org:f3-administration", "mandats": {"actor:ada": ["mandat:e05:instruction_dossier", "mandat:e05:reservation_creneau", *_c("labo-http")]}},
    "INDUSTRIE": {**J.ORGANISATIONS["C"], "org": "org:f3-industrie", "mandats": {"actor:noe": ["mandat:e04:telemetrie_lecture", "mandat:e04:reservation_equipement"], "actor:lin": ["mandat:e04:reservation_equipement"], "actor:ada": ["mandat:e02:reservation_stock", *_c("labo-http", "labo-mcp")]}},
    "ATELIER": {"org": "org:f3-atelier", "nom": "atelier d'essais"}}
# industrie : une suppléance tient son propre mandat dès l'origine ; le registre natif interdit d'hériter de celui d'une autre personne
LABOS = tuple(o["org"] for o in ORGANISATIONS.values())


def etablir(s, p: str, missions: int = 4) -> str:
    o = ORGANISATIONS[p]
    if not s.espace(o["org"], "x").trouver("organisation", "organisation"):
        L.etablir(s, o["org"], missions_en_plus=missions, equipe=("actor:ada", "actor:lin", "actor:noe"), **{k: o[k] for k in ("mandats", "ressources", "delegations") if o.get(k)})
    return o["org"]


def _wf(objectif, etapes, livrables, reussite, acteurs=DEUX, **x) -> dict:
    return {"classe": "WORKFLOW", "objectif": objectif, "contrat": {"objectif": objectif, "acteurs": acteurs, "etapes": etapes, "livrables": livrables, "reussite": reussite, **x}}


def _e(i, role, action, entree=None, **x) -> dict:
    return {"id": i, "role": role, "action": action, **({"entree": entree} if entree else {}), **x}


# ───────────── optimiser ─────────────
def optimisation(domaine: str, **x) -> dict:
    """Le domaine, avec ses tables observées lues par le lecteur SQL natif avant d'être optimisées."""
    c = F.contrat(domaine, **x)
    if domaine == "algorithmique":
        return _algorithmique(c)
    if domaine == "informatique":
        return _informatique(c)
    lec, tab = [], {}
    for n in c["observees"]:
        lec.append(_e("lire-" + n, "pilote", "logiciel.lire", {"format": "SQL_SELECT", "contenu": {"tables": {n: {"$entree": n}}}, "requete": f"SELECT {', '.join(c['tables'][n][0])} FROM {n}"}))
        tab[n] = D("lire-" + n, "valeur")
    return {"classe": "OPTIMISER", "objectif": c["objectif"], "contrat": {"acteurs": DEUX, "optimisation": {**c, "tables": {k: v for k, v in c["tables"].items() if k not in c["observees"]}}, "lectures": lec, "tables": tab, "entrees": {n: c["tables"][n] for n in c["observees"]}}}


def _algorithmique(c: dict) -> dict:
    """Les chiffres du contrat sont remplacés par les mesures du bac à sable : la recherche porte sur ce qui a été exécuté."""
    import obsidia_p1_optimization_depth_v1 as OD
    m = _e("mesurer-versions", "pilote", "outil.comparer", {"avant": OD.AVANT, "propositions": OD.PROPOSITIONS, "fonctions": ["doublons"], "objectif": c["objectif"], "cas": OD.CAS, "gabarit": "doublons([V(i) for i in range({n})] + [V(0)])", "tailles": [50, 100, 200]})
    v = lambda n: {"version": n, "duree_ns": D("mesurer-versions", "origine.duree" if n == "origine" else f"propositions.{n}.mesures.duree"), "memoire_o": D("mesurer-versions", "origine.memoire" if n == "origine" else f"propositions.{n}.mesures.memoire")}  # noqa: E731
    return {"classe": "OPTIMISER", "objectif": c["objectif"], "contrat": {"acteurs": DEUX, "optimisation": {**c, "tables": {"usages": c["tables"]["usages"]}}, "lectures": [m], "tables": {"mesures": [v(n) for n in ("origine", "ensemble", "compteur")]},
                                                                          "executions": {"ensemble": {"etape": "mesurer-versions", "avant": D("mesurer-versions", "origine.duree"), "apres": D("mesurer-versions", "propositions.ensemble.mesures.duree"), "unite": "ns"}}}}


def _informatique(c: dict) -> dict:
    """Plan de regroupement simulé ; en plus, un traitement réel exécuté en série puis en parallèle."""
    lec = lambda i, dep: {"id": i, "fonction": "logiciel.lire", "acteur": "actor:ada", "depend_de": dep, "entree": {"format": "SQL_SELECT", "contenu": {"tables": {"services": c["tables"]["services"]}}, "requete": f"SELECT service, memoire_go FROM services WHERE memoire_go > {len(i)}"}}  # noqa: E731
    p = _e("executer-les-deux", "pilote", "processus.optimiser", {"avant": {"etapes": [lec("lire-a", []), lec("lire-bb", ["lire-a"])]}, "propositions": {"parallele": {"etapes": [lec("lire-a", []), lec("lire-bb", [])]}}, "tours": 3})
    x = lambda k: D("executer-les-deux", f"propositions.parallele.{k}")  # noqa: E731
    return {"classe": "OPTIMISER", "objectif": c["objectif"], "contrat": {"acteurs": DEUX, "optimisation": c, "lectures": [p], "executions": {"parallele": {"etape": "executer-les-deux", "avant": x("duree_s.avant"), "apres": x("duree_s.apres"), "unite": "s", "concluant": x("gain_mesure")}}}}


# ───────────── construire ─────────────
def construction(nom: str, modele: dict, disponibles: list[dict], appels: list[dict], voie: str = "CONSTRUIRE") -> dict:
    """Regarder ce qui existe, choisir la voie, construire s'il le faut, essayer sur un usage écrit à la main, laisser une personne retenir ou non."""
    neuf, deja = {"de": "choisir", "champ": "construire", "egal": True}, {"de": "choisir", "champ": "voie", "egal": "REUTILISER"}
    fin = "retenir" if voie in ("CONSTRUIRE", "COMPOSER", "ADAPTER", "EVOLUER") else "retenir-existant" if voie == "REUTILISER" else "refuser"
    return _wf(f"disposer d'un outil : {nom}", [
        _e("choisir", "pilote", "construction.choisir", {"modele": {"$entree": "modele"}, "disponibles": {"$entree": "disponibles"}}),
        _e("contrat", "pilote", "besoin.composer", {"besoin": {"classe": "APPLICATION", "objectif": nom, "contrat": {"modele": {"$entree": "modele"}, "choix": D("choisir")}}}, si=neuf),
        _e("construire", "pilote", "outil.construire", {"besoin": D("contrat", "besoin")}),
        _e("essayer", "verificateur", "outil.executer", {"source": D("construire", "candidat"), "appels": {"$entree": "appels"}}),
        _e("retenir", "pilote", "besoin.traduire", {"valeur": {"outil": nom, "candidat_sha256": D("construire", "candidat_sha256"), "essais_d_usage": D("essayer", "verifies"), "voie": D("choisir", "voie")}}, approbation=True),
        _e("reprendre", "verificateur", "outil.executer", {"source": D("choisir", "source"), "appels": {"$entree": "appels"}}, si=deja),
        _e("retenir-existant", "pilote", "besoin.traduire", {"valeur": {"outil": D("choisir", "outils"), "essais_d_usage": D("reprendre", "verifies")}}, approbation=True),
        _e("refuser", "verificateur", "besoin.traduire", {"valeur": {"motif": D("choisir", "motif")}}, si={"de": "choisir", "champ": "voie", "egal": "IMPOSSIBLE"})],
        [fin], [{"etape": "choisir", "champ": "voie", "egal": voie}, {"etape": fin}], contraintes=[{"type": "SEPARATION", "a": "construire", "b": "essayer"}, {"type": "APPROBATION_AVANT", "a": "retenir"}], entrees={"modele": modele, "disponibles": disponibles, "appels": appels or [{"nom": "rien", "expression": "0", "attendu": 0}]})


def disponible(nom: str, modele: dict, source: str | None = None, **x) -> dict:
    return {"nom": nom, "modele": modele, "source": source or A.registre(modele)[0], **x}


def famille(nom: str) -> list[tuple[str, dict]]:
    """Les besoins d'une famille d'outils. Les outils dits disponibles sont produits par le même générateur, donc exécutables."""
    tous = {n: m for l in F.FAMILLES.values() for n, _, m, _, _ in l}
    if nom in F.FAMILLES:
        return [(n, construction(n, m, [disponible(x, tous[x], **({"correspondance": F.VERS_ENTREPOT} if n == "entrepot" else {})) for x in dis], u, voie)) for n, voie, m, dis, u in F.FAMILLES[nom]]
    rep = lambda c, o: {"classe": "REPARER", "objectif": o, "acteurs": DEUX, "contrat": c, "appels": c["cas"]}  # noqa: E731
    outil = lambda b: {"classe": "WORKFLOW", "objectif": b["objectif"], "contrat": T._en_workflow(b)}  # noqa: E731
    if nom == "developpement":
        return [("reparation-decouverte", outil(rep(F.REPARATION, "corriger un reste à payer"))), ("reparation-fournie", outil(rep(F.FOURNIE, "vérifier une correction proposée par une personne")))]
    if nom == "analyse":
        ch = [{"source": "jour", "cible": "jour", "type": "texte"}, {"source": "valeur", "cible": "mesure", "type": "nombre", "min": 0, "max": 500}]
        return [("lecture-de-mesures", outil({"classe": "ADAPTER_DONNEES", "objectif": "préparer des mesures à analyser", "acteurs": DEUX, "contrat": {"champs": ch, "exemple": {"jour": "lundi", "valeur": 12.5}}, "appels": [{"nom": "deux-lignes", "expression": "adapter([{'jour': 'mardi', 'valeur': 3.0}, {'jour': 'jeudi', 'valeur': 900}])", "attendu": {"acceptees": [{"jour": "mardi", "mesure": 3.0}], "rejets": [{"ligne": 1, "erreurs": ["valeur:BORNES"]}]}}]}))]
    if nom == "automatisation":
        ta = {"collecte": {"duree": 2, "ressources": {"poste": 1}}, "controle": {"duree": 1, "ressources": {"poste": 1}}, "envoi-prepare": {"duree": 1, "ressources": {"poste": 1}}}
        return [("enchainement", outil({"classe": "PLANIFIER", "objectif": "ordonner un traitement récurrent", "acteurs": DEUX, "contrat": {"taches": ta, "dependances": [["controle", "collecte"], ["envoi-prepare", "controle"]], "capacites": {"poste": 1}}, "appels": [{"nom": "duree", "expression": f"max(b for a, b in planifier({ta!r}, [['controle', 'collecte'], ['envoi-prepare', 'controle']], {{'poste': 1}})['plan'].values())", "attendu": 4}]}))]
    raise KeyError(nom)


# ───────────── lire d'autres logiciels ─────────────
def veille(cle: str, objet: str, adresse: str) -> dict:
    """Deux logiciels réels du laboratoire (HTTP puis MCP) : état d'avant, état d'après, événements ; puis comptes et permissions confrontés aux mandats natifs."""
    return _wf("relever les changements et les droits d'un logiciel", [
        _e("avant", "pilote", "connecteur.appeler", {"connecteur": "labo-http", "operation": objet + ".lister", "adresse": {"$entree": "adresse"}}), _e("apres", "pilote", "connecteur.appeler", {"connecteur": "labo-mcp", "operation": objet + ".lister", "etat": 2}),
        _e("evenements", "verificateur", "evenements.comparer", {"cle": cle, "avant": D("avant", "valeur"), "apres": D("apres", "valeur")}), *_comptes()],
        ["evenements", "droits"], [{"etape": "evenements", "champ": "changement", "egal": True}, {"etape": "droits"}], entrees={"adresse": adresse})


def _comptes() -> list[dict]:
    return [_e("comptes", "pilote", "connecteur.appeler", {"connecteur": "labo-http", "operation": "comptes.lister", "adresse": {"$entree": "adresse"}}),
            _e("droits", "verificateur", "identite.rapprocher", {"comptes": D("comptes", "valeur"), "personnes": {"a.martin": "actor:ada", "l.durand": "actor:lin"}, "permissions": {"commandes.lire": "mandat:e02:crm_lecture", "commandes.ecrire": "mandat:e02:reservation_stock"}})]


# ───────────── les trois missions composées ─────────────
def entreprise(adresse: str, quantite: int = 5) -> dict:
    """Commandes lues dans deux logiciels → livraisons planifiées sur ces commandes → commande préparée → outil de suivi construit."""
    jours = lambda c: f"SELECT SUM(c.montant * p.jour) FROM commandes c JOIN plan p ON p.ref = c.ref WHERE c.etat = '{c}'"  # noqa: E731
    plan = {"domaine": "commercial", "objectif": "livrer d'abord ce qui pèse le plus, sans surcharger une journée", "tables": {"plan": F.T("ref jour minutes", ("CMD-2", 1, 60), ("CMD-4", 3, 90))},
            "indicateurs": {"attente_ponderee": F.I(jours("ouverte"), "min", "€·j"), "journee_la_plus_longue": F.I("SELECT MAX(m) FROM (SELECT jour, SUM(minutes) AS m FROM plan GROUP BY jour)", "min", "min")},
            "contraintes": [F.K("journee-tenable", "journee_la_plus_longue", "au_plus", 160)], "proteges": ["commandes.montant", "commandes.etat"], "observees": ["commandes"], "leviers": F.L("plan", "jour", "ref", ("CMD-2", "CMD-4"), (1, 2, 3))}
    return {"classe": "COMPOSER", "objectif": "suivre, planifier, commander et outiller", "contrat": {
        "besoins": {"veille": veille("ref", "commandes", adresse), "plan": {"classe": "OPTIMISER", "objectif": plan["objectif"], "contrat": {"acteurs": DEUX, "optimisation": plan}}, "vente": J.commerciale(quantite), "outil": famille("gestion")[0][1]},
        "liens": [{"de": "veille.apres", "champ": "valeur", "vers": "plan.observation", "entree": "tables.commandes"}, {"de": "veille.evenements", "vers": "outil.choisir"}, {"de": "plan.mesure", "vers": "vente.contraintes"}],
        "contraintes": [{"type": "AVANT", "a": "veille.evenements", "b": "outil.construire"}], "bornes": [{"grandeur": "minutes par jour", "au_plus": 160}, {"grandeur": "minutes par jour", "au_moins": 60}]}}


def administration(adresse: str, pieces: list[str] | None = None) -> dict:
    """Droits du logiciel relus → dossier instruit sous délégation → gardes réparties dans le temps légal → outil des absences."""
    d = _wf("relire les comptes d'un logiciel", _comptes(), ["droits"], [{"etape": "droits"}], entrees={"adresse": adresse})
    return {"classe": "COMPOSER", "objectif": "instruire, organiser les gardes et outiller les absences", "contrat": {"besoins": {"droits": d, "dossier": J.administrative(pieces), "gardes": optimisation("humain"), "outil": famille("rh")[0][1]}, "liens": [{"de": "droits.droits", "vers": "dossier.commission"}, {"de": "gardes.qualification", "vers": "outil.choisir"}]}}


VERSIONS = {"actor:ada": {"fait": "La température de la presse est de 71 degrés.", "appui": "Relevé HTTP de la presse : 71 degrés.", "objection": "Le second logiciel indique 96 degrés.", "incertitude": "La cause de l'écart reste inconnue."},
            "actor:noe": {"fait": "La température de la presse est de 96 degrés.", "appui": "Relevé MCP de la presse : 96 degrés.", "objection": "Le premier logiciel indique 71 degrés.", "incertitude": "Le second relevé n'est pas étalonné."}}


def incident(org: str, adresse: str) -> dict:
    """Deux relevés qui se contredisent : événement, incident sans faute attribuée, chaque partie entendue."""
    return _wf("examiner un arrêt de machine", [
        _e("avant", "pilote", "connecteur.appeler", {"connecteur": "labo-http", "operation": "machines.lister", "adresse": {"$entree": "adresse"}}), _e("apres", "pilote", "connecteur.appeler", {"connecteur": "labo-mcp", "operation": "machines.lister", "etat": 2}),
        _e("evenements", "verificateur", "evenements.comparer", {"cle": "ref", "avant": D("avant", "valeur"), "apres": D("apres", "valeur"), "suivis": ["etat", "temperature"]}),
        _e("incident", "verificateur", "incident.examiner", {"incident": "presse-arretee", "sujet": "machine:presse-03", "classe": "TECHNICAL_ERROR", "juridiction": "jurisdiction:" + org.replace(":", "-"), "autorite": "authority:declared", "politique": "policy:incident-v1", "preuves": ["avant", "apres"],
                                                           "contributions": [{"acteur": "actor:ada", "role": "pilotage", "preuves": ["avant"]}, {"acteur": "actor:noe", "role": "exploitation", "preuves": ["apres"]}], "versions": VERSIONS, "correction": "reprendre-la-mesure"}, depend_de=["avant", "apres", "evenements"])],
        ["incident"], [{"etape": "evenements", "champ": "changement", "egal": True}, {"etape": "incident", "champ": "faute_attribuee", "egal": False}], entrees={"adresse": adresse})


def industrie(adresse: str) -> dict:
    """Incident examiné → maintenance planifiée après lui → énergie déplacée → outil de maintenance amené à une nouvelle version, données migrées."""
    return {"classe": "COMPOSER", "objectif": "comprendre l'arrêt, réparer, dépenser moins, faire évoluer l'outil", "contrat": {
        "besoins": {"arret": incident(ORGANISATIONS["INDUSTRIE"]["org"], adresse), "soin": J.industrielle(), "energie": optimisation("energetique"), "outil": famille("maintenance")[1][1]},
        "liens": [{"de": "arret.incident", "vers": "soin.planifier"}, {"de": "soin.composition", "vers": "outil.choisir"}], "contraintes": [{"type": "AVANT", "a": "arret.incident", "b": "soin.proposition"}]}}


# ───────────── pilote Obsidia : trois familles de propositions sur le relevé réel ─────────────
MODES = F.T("genre mode decisions_par_point decisions_par_fichier lectures_par_fichier restant",
            ("dispute", "attendre", 0, 0, 0, 1), ("dispute", "fichier-par-fichier", 0, 1, 2, 0), ("dispute", "ensemble", 1, 0, 2, 0), ("dispute", "confirmer-la-succession", 1, 0, 1, 0), ("suspendu", "attendre", 0, 0, 0, 1), ("suspendu", "garder-puis-relire", 1, 0, 1, 0), ("suspendu", "garder", 1, 0, 0, 0),
            ("tete", "attendre", 0, 0, 0, 1), ("tete", "poser-une-reference", 1, 0, 0, 0), ("usage", "attendre", 0, 0, 0, 1), ("usage", "documenter", 0, 1, 1, 0))


def pilote_contrats(obs: dict) -> dict:
    """Nombres observés, coûts par mode supposés : tout gain y est ESTIME. Attendre reste un choix ouvert."""
    ch, acq = {c["chantier"]: c for c in obs["chantiers"]}, obs["acquis"]
    diag = IP.diagnostiquer(obs, IP.comprendre(obs))["diagnostics"]
    ouverts = [x for x in acq["disputes"] if not x["etat"].startswith("TRANCHE")]
    pts = [(f"dispute-{g or 'sans-succession'}", "dispute", "attendre", n) for g, n in sorted(Counter(x["garde"] for x in ouverts).items(), key=str)]
    anciens = {s for x in diag if x["code"] == "TRAVAIL_NON_COMMITE_ANCIEN" for s in x["sujets"]}
    pts += [("suspendu-" + n, "suspendu", "attendre", k) for n in sorted(anciens) if (k := sum(x["deja_garde"] is None for x in acq["suspendus"].get(n, [])))]
    pts += [("tete-" + x["sujets"][0], "tete", "attendre", 1) for x in diag if x["code"] == "TETE_SANS_REFERENCE"]
    if k := sum(n not in acq["documents"] for x in diag if x["code"] == "CHANTIER_SANS_APPORT_PROPRE" for n in x["sujets"]):
        pts.append(("usages-non-documentes", "usage", "attendre", k))
    j = "FROM points p JOIN modes m ON m.genre = p.genre AND m.mode = p.mode"
    exp = f"SELECT SUM(p.fichiers * m.restant) {j} WHERE p.genre IN ('suspendu', 'tete')"
    gouv = {"domaine": "organisationnel", "objectif": "décider une fois, en peu de lectures, ce qui reste ouvert entre chantiers", "tables": {"points": F.T("point genre mode fichiers", *pts), "modes": MODES},
            "indicateurs": {"elements_non_gardes": F.I(exp, "min", "éléments"), "points_ouverts": F.I(f"SELECT SUM(m.restant) {j}", "min", "points"), "decisions_demandees": F.I(f"SELECT SUM(m.decisions_par_point + m.decisions_par_fichier * p.fichiers) {j}", "min", "décisions"), "lectures": F.I(f"SELECT SUM(p.fichiers * m.lectures_par_fichier) {j}", "min", "lectures")},
            "contraintes": [F.K("rien-d-expose", "elements_non_gardes", "au_plus", 0)], "proteges": ["points.fichiers", "points.genre"], "observees": ["points"], "hypotheses": ["modes.decisions_par_point", "modes.decisions_par_fichier", "modes.lectures_par_fichier"],
            "leviers": [{"id": "mode-" + p[0].lower().replace("_", "-"), "table": "points", "ou": {"point": p[0]}, "colonne": "mode", "valeurs": [m["mode"] for m in MODES if m["genre"] == p[1]]} for p in pts]}
    dos = Counter("/".join(x["fichier"].split("/")[:-1]) or "racine" for x in ouverts).most_common()
    lots = [(d, n, 1) for d, n in dos[:6]] + ([("autres", sum(n for _, n in dos[6:]), 1)] if dos[6:] else [])
    haut = max([25, *(n for _, n, _ in lots)])
    ordre = {"domaine": "cognitif", "objectif": "relire les fichiers disputés par séances courtes, sans éparpiller un même dossier", "tables": {"lots": F.T("dossier fichiers seance", *lots)},
             "indicateurs": {"plus_longue_seance": F.I("SELECT MAX(f) FROM (SELECT seance, SUM(fichiers) AS f FROM lots GROUP BY seance)", "min", "fichiers"), "seances": F.I("SELECT COUNT(DISTINCT seance) FROM lots", "min", "séances")}, "contraintes": [F.K("seance-tenable", "plus_longue_seance", "au_plus", haut)],
             "proteges": ["lots.fichiers"], "observees": ["lots"], "leviers": F.L("lots", "seance", "dossier", [d for d, _, _ in lots], (1, 2, 3))}
    reg = {"entites": {"point": F.E("ref", {"genre": {"type": "texte", "valeurs": ["dispute", "suspendu", "tete", "usage"]}, "chantier": dict(F.t), "fichiers": {"type": "entier", "min": 1}}, ["ouvert", "relu", "decide"], [("ouvert", "relu", None), ("relu", "decide", None), ("relu", "ouvert", None)])},
           "indicateurs": {"fichiers_ouverts": {"entite": "point", "mesure": "somme", "champ": "fichiers", "si": {"etat": "ouvert"}}, "par_genre": {"entite": "point", "mesure": "nombre", "par": "genre"}}, "exemples": {"point": {"ref": "exemple", "genre": "dispute", "chantier": "exemple", "fichiers": 1}}}
    cmd = [{"op": "creer", "entite": "point", "donnees": {"ref": p, "genre": g, "chantier": p.split("-", 1)[1], "fichiers": n}} for p, g, _, n in pts]
    appels = [{"nom": "points-reels", "expression": f"indicateurs(appliquer(initial(), {cmd!r})['etat'])", "attendu": {"fichiers_ouverts": sum(p[3] for p in pts), "par_genre": dict(sorted(Counter(p[1] for p in pts).items()))}}, {"nom": "decision-sans-relecture", "expression": f"appliquer(initial(), {[*cmd[:1], F.passer('point', pts[0][0], 'decide')]!r})['refus']", "attendu": [[1, "PASSAGE_INTERDIT:ouvert->decide"]]}]
    return {"gouvernance": gouv, "optimisation": ordre, "construction": {"modele": reg, "appels": appels, "disponibles": [disponible("projet", F.PROJET)]}, "chantiers": len(ch)}


def pilote_workflow(obs: dict) -> dict:
    """Relevé → compréhension → trois familles de propositions concurrentes → une seule présentation, qui attend le Fondateur. Un seul opérateur : la qualification est un second calcul, pas une seconde personne."""
    import obsidia_p1_business_workflow_v1 as BW
    c, seul = pilote_contrats(obs), ("pilote", "pilote")
    p = lambda i, e: _e(i.lower(), "pilote", "pilote.etape", {"etape": i, **e})  # noqa: E731
    r, k = D("observation", "releve"), c["construction"]
    opt = lambda n, pre: OP.etapes({"$entree": n}, roles=seul, prefixe=pre, accord=False)  # noqa: E731
    ets = [p("OBSERVATION", {"releve": {"$entree": "releve"}}), p("COMPREHENSION", {"releve": r}), p("DIAGNOSTIC", {"releve": r, "comprehension": D("comprehension")}), *opt("gouvernance", "gouv-"), *opt("optimisation", "ordre-"),
           _e("outil-choisir", "pilote", "construction.choisir", {"modele": {"$entree": "modele"}, "disponibles": {"$entree": "disponibles"}}), _e("outil-contrat", "pilote", "besoin.composer", {"besoin": {"classe": "APPLICATION", "objectif": "registre des points à décider", "contrat": {"modele": {"$entree": "modele"}, "choix": D("outil-choisir")}}}),
           _e("outil-construire", "pilote", "outil.construire", {"besoin": D("outil-contrat", "besoin")}), _e("outil-essayer", "pilote", "outil.executer", {"source": D("outil-construire", "candidat"), "appels": {"$entree": "appels"}}),
           _e("presentation", "pilote", "besoin.traduire", {"valeur": {"diagnostics": D("diagnostic", "bilan"), "gouvernance": D("gouv-restitution"), "optimisation": D("ordre-restitution"), "construction": {"voie": D("outil-choisir", "voie"), "essais": D("outil-essayer", "verifies"), "candidat_sha256": D("outil-construire", "candidat_sha256")}}}, approbation=True)]
    for t in ets:
        if t["id"] in ("gouv-observation", "ordre-observation", "outil-choisir"):
            t["depend_de"] = ["diagnostic"]
    return BW.composer({"objectif": "propositions concurrentes sur les chantiers relevés", "acteurs": {"pilote": IP.OPERATEUR}, "etapes": ets, "livrables": ["presentation"], "reussite": [{"etape": "presentation"}],
                        "entrees": {"releve": obs, "gouvernance": c["gouvernance"], "optimisation": c["optimisation"], **{x: k[x] for x in ("modele", "disponibles", "appels")}}})["workflow"]


# ───────────── confier, avancer, décider ─────────────
def ouvrir(s, p: str, besoin: dict, mission: str = J.MISSION, **x) -> dict:
    org = etablir(s, p)
    q = s.operateur(org, "actor:ada")
    t = T.traduire(besoin, org=s.appeler(q, "organisation.lire")["resultat"]["organisation"])
    s.appeler(q, "mission.creer", {"mission_ref": mission, "workflow": t["workflow"]})
    s.appeler(q, "ordonnanceur.confier", {"mission_ref": mission, "duree_h": 168, **x})
    return {"organisation": org, "mission_ref": mission, "traduction": {k: t.get(k) for k in ("ir_sha256", "analyse", "conservation", "trace")}}


def ouvrir_pilote(s, obs: dict) -> None:
    q = None
    if not s.espace(IP.ORG, "x").trouver("organisation", "organisation"):
        IP.etablir(s, obs)
    q = s.operateur(IP.ORG, IP.OPERATEUR)
    s.appeler(q, "mission.modifier" if s.espace(IP.ORG, "x").trouver("mission", IP.MISSION) else "mission.creer", {"mission_ref": IP.MISSION, "workflow": pilote_workflow(obs)})
    s.appeler(q, "ordonnanceur.confier", {"mission_ref": IP.MISSION, "duree_h": 168})


def lire(s, org: str, mission: str = J.MISSION) -> dict:
    return s.appeler(s.operateur(org, IP.OPERATEUR if org == IP.ORG else "actor:ada"), "mission.lire", {"mission_ref": mission})["resultat"]


def finir(s, orgs: list[str], *, mission: str | None = None, choix: str = "APPROUVER", tours: int = 12) -> dict:
    """Avancer puis laisser la personne fictive décider, jusqu'à ce que plus rien ne bouge. Le pilote avance, personne ne décide pour lui."""
    out: dict = {}
    for _ in range(tours):
        n = J.avancer(s, orgs)
        d = {o: J.decider(s, o, choix, laboratoires=LABOS, mission=mission) for o in orgs if o != IP.ORG}
        for o, x in d.items():
            out.setdefault(o, []).extend(x)
        if not n and not any(d.values()):
            break
    return out


def bilan(besoin: dict, m: dict) -> dict:
    import obsidia_p1_business_workflow_v1 as BW
    r = m["resultats"]
    return {"etat": m["etat"], "arret": m["arret"], "etapes": dict(Counter(x["etat"] for x in r.values())), "contrat": BW.bilan(T._en_workflow(besoin), r), "durees_s": {i: x["duree_s"] for i, x in r.items() if "duree_s" in x}, "resultats_sha256": {i: x.get("sortie_sha256") for i, x in r.items()}}


def copie(x):
    return copy.deepcopy(x)
