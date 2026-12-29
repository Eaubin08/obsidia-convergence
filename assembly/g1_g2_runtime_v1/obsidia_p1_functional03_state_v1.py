"""P1-FUNCTIONAL-03 : état relu depuis les preuves de campagne et les rapports d'essais. Aucun chiffre n'est saisi ici ; aucun niveau antérieur n'est relevé ni abaissé.

`python obsidia_p1_functional03_state_v1.py` réécrit les livrables JSON ; un essai vérifie qu'ils se recalculent à l'identique.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import median

import obsidia_p1_functional02_state_v1 as F2

RUNTIME = Path(__file__).resolve().parent
VALIDATION = F2.DOSSIER.parent
DOSSIER = VALIDATION / "P1_FUNCTIONAL_03"
AVANT = VALIDATION / "P1_RUNTIME_UNIFICATION_01"
S31 = VALIDATION / "P1_DISPOSITION_RECONCILIATION_S31_20261212.json"
_lire = F2._lire
FICTIF = "organisations, personnes, données et logiciels fictifs ; exécutions réelles sur ce poste"
AUCUNE = "AUCUNE (KX108 : HOLD)"
OPS, LON = "test_p1_functional03_operations_v1", "test_p1_functional03_longitudinal_v1"
_o, _l = ((lambda *n, m=m: [f"{m}::{x}" for x in n]) for m in (OPS, LON))

FONCTIONS = {
    1: _o("test_deux_logiciels_reels_consommes_en_chaine"), 2: _o("test_les_quatorze_domaines_ont_un_contrat_et_une_mission", "test_besoins_hors_perimetre", "test_composition_incompatible_ou_lien_perdu"), 3: _o("test_traduction_inverse_recompile_le_meme_workflow"),
    4: _l("test_la_campagne_tient_ses_promesses"), 5: _o("test_connecteur_exige_le_mandat_natif"), 6: _l("test_la_campagne_tient_ses_promesses"), 7: _l("test_processus_tue_pendant_une_construction_puis_repris", "test_la_campagne_tient_ses_promesses"),
    9: _o("test_familles_voie_cas_et_usage", "test_les_cas_du_contrat_voient_tout_defaut_simple") + _l("test_processus_tue_pendant_une_construction_puis_repris"), 10: _o("test_familles_voie_cas_et_usage", "test_voies_impossibles_et_pertes_nommees"), 12: _o("test_parite_cli_api_sur_des_missions_metier", "test_cli_optimiser_et_inverser"),
    13: _l("test_processus_tue_pendant_une_construction_puis_repris", "test_la_campagne_tient_ses_promesses"), 14: _o("test_optimisation_verifiee_a_la_main") + _l("test_incident_contradictoire_sans_coupable"), 15: _l("test_les_livrables_se_recalculent_depuis_les_preuves")}
CAPACITES = {
    "C08": _o("test_connecteur_exige_le_mandat_natif"), "C09": _l("test_la_campagne_tient_ses_promesses"), "C10": _l("test_incident_contradictoire_sans_coupable"), "C11": _l("test_la_campagne_tient_ses_promesses"), "C12": _o("test_connecteur_exige_le_mandat_natif"),
    "C14": _o("test_familles_voie_cas_et_usage", "test_les_cas_du_contrat_voient_tout_defaut_simple"), "C15": _l("test_incident_contradictoire_sans_coupable"), "C18": _o("test_deux_logiciels_reels_consommes_en_chaine", "test_connecteur_refuse"), "C19": _o("test_optimisation_verifiee_a_la_main", "test_optimisations_refusees", "test_contre_epreuves_sur_cas_identiques"),
    "C23": _l("test_pilote_trois_familles_de_propositions"), "C25": _o("test_traduction_inverse_recompile_le_meme_workflow", "test_besoins_hors_perimetre")}


def inclus(ancien, neuf, chemin: str = "") -> list[str]:
    """Ce que l'ancien contrat promettait et que le nouveau ne tient plus. Un ajout n'est pas une rupture ; un retrait ou un changement en est une."""
    if isinstance(ancien, dict) and isinstance(neuf, dict):
        return [e for k, v in ancien.items() for e in (inclus(v, neuf[k], f"{chemin}.{k}") if k in neuf else [f"{chemin}.{k}:RETIRE"])]
    if isinstance(ancien, list) and isinstance(neuf, list):
        return [f"{chemin}:RETIRE:{str(x)[:80]}" for x in ancien if x not in neuf]
    if chemin.endswith((".fonctions", ".operations_du_service")) and isinstance(ancien, int):      # un nombre de fonctions ou d'opérations peut grandir, jamais baisser
        return [] if neuf >= ancien else [f"{chemin}:{ancien}->{neuf}"]
    return [] if ancien == neuf else [f"{chemin}:{str(ancien)[:60]}->{str(neuf)[:60]}"]


def _preuve(n: str) -> dict:
    return _lire(DOSSIER / "PREUVES" / (n + ".json"))


def _essais() -> dict:
    return _lire(DOSSIER / "PREUVES" / "ESSAIS.json")


def _tous(prefixes) -> tuple[list[str], bool]:
    e = _essais()["resultats"]
    v = {p: [x for k, x in e.items() if k == p or k.startswith(p + "[")] for p in prefixes}
    return [p for p, x in v.items() if not x], bool(v) and all(x and all(y == "REUSSI" for y in x) for x in v.values())


def _entete(schema: str, **x) -> dict:
    return {"schema": f"P1_FUNCTIONAL_03_{schema}_V1", "nature": FICTIF, "autorisation": AUCUNE, **x}


def pilote() -> dict:
    p = _preuve("LONGITUDINAL")["pilote"]
    s, ouv = p["sorties"], lambda r: {n: {"choix": x["choix"], **{i: [e["avant"], e["apres"], e["unite"], e["nature"]] for i, e in x["effets"].items()}} for n, x in r["a_relire"].items()}
    g, o = s["gouv-restitution"], s["ordre-restitution"]
    return {**_entete("PILOT"), "nature": "relevé RÉEL des chantiers du dépôt, en lecture seule ; propositions seulement", "origine_des_valeurs": s["gouv-observation"]["origine"], "initial": {"gouvernance": g["initial"], "optimisation": o["initial"]}, "insuffisances": {"gouvernance": g["insuffisances"], "optimisation": o["insuffisances"]},
            "propositions": {"gouvernance": ouv(g), "optimisation": ouv(o), "construction": {"outil": "registre des points à décider", "voie": s["outil-choisir"]["voie"], "ecartees": s["outil-choisir"]["ecartees"], "essais_d_usage_sur_les_points_reels": s["outil-essayer"]["verifies"]}}, "arbitrages": g["arbitrages"], "refusees": {**g["refusees"], **o["refusees"]},
            "qualification": {"gouvernance": s["gouv-qualification"], "optimisation": s["ordre-qualification"], "limite": "second calcul par un autre chemin ; un seul opérateur, donc pas une seconde personne"}, "nature_des_gains": {"gouvernance": g["nature_des_gains"], "optimisation": o["nature_des_gains"]}, "cout_des_modes": "hypothèse écrite dans le contrat (décisions et lectures par point)",
            "etat": p["etat"], "decision_prise": p["decision_prise"], "demandes": p["demandes"], "suite": "le Fondateur choisit, ou laisse en l'état ; rien n'est appliqué", "mode": "READ_AND_PROPOSE"}


def _per() -> dict:
    return {x["periode"].split(" ")[0]: x for x in _preuve("LONGITUDINAL")["periodes"]}


def gouvernance() -> dict:
    d, p = _preuve("LONGITUDINAL"), _per()
    m = {k: v["sorties"] for k, v in d["missions"].items()}
    e = {"organisation, unités, acteurs, responsabilités": {"INDUSTRIE": p["4"]["missions_a_revoir"], "ADMINISTRATION": {"etape_transmise_a": p["5"]["suspension"]["qualifie_par"]}},
         "missions, objectifs, affectations, dépendances": {"ENTREPRISE": {"attente": p["5"]["attente_de_l_amont"], "puis": p["5"]["mission_dependante"]}, **{k: v["etapes"] for k, v in d["missions"].items()}},
         "mandats, délégations, juridictions, révocations": {"INDUSTRIE": {"apres_retrait": p["4"]["apres_retrait"], "heritage_refuse": p["4"]["heritage_du_mandat"]}, "ADMINISTRATION": {"dossier_instruit_sous_delegation": m["ADMINISTRATION"]["dossier-composition"].get("valide")}},
         "ressources, planification consultative": {"INDUSTRIE": {"sans": p["4"]["sans_disponibilite"], "rendue": p["4"]["disponibilite_rendue"]}, "allocation": "NONE"},
         "propositions, approbations, refus, décisions": {"ENTREPRISE": {"candidat_refuse": p["5"]["candidat_refuse"], "reprise_sans_revision": p["5"]["reprise_directe_refusee"]}, "ADMINISTRATION": {"decision_tardive": p["3"]["decision_tardive"]}, "INDUSTRIE": {"demandes_caduques": p["4"]["demandes_d_accord_caduques"]}, "OBSIDIA": {"decision_prise": d["pilote"]["decision_prise"]}},
         "incidents et examen contradictoire": {"INDUSTRIE": {k: m["INDUSTRIE"]["arret-incident"][k] for k in ("etat", "cause", "faute_attribuee", "versions_entendues", "preuves")}},
         "suspension, reprise, transmission": {"ADMINISTRATION": p["5"]["suspension"], "INDUSTRIE": {"transmission": p["4"]["transmission"], "gardees": [p["4"]["gardes"], p["4"]["faites_avant"]]}}, "conformité, preuves, audit, rejeu": {"journaux": d["preuves"], "recus": d["recus"]}}
    return _entete("GOVERNANCE", organisations=sorted(d["missions"]) + ["OBSIDIA (lecture et propositions)"], volets=e, propagation={"mandat retiré": {"signalees": p["4"]["missions_a_revoir"], "resultats_conserves": [p["4"]["gardes"], p["4"]["faites_avant"]]}, "disponibilité perdue": p["4"]["disponibilite_rendue"], "contrainte changée": p["3"]["contrainte_contradictoire"], "responsable changé": p["5"]["suspension"]},
                   moteur="registre, service et ordonnanceur existants ; aucun second système", limites=["personnes fictives : aucune identité réelle éprouvée", "versions de l'incident rédigées à la main, comme des témoignages"])


def optimisation() -> dict:
    a = {k[8:]: v for k, v in _preuve("ATELIER")["missions"].items() if k.startswith("domaine/")}
    return _entete("OPTIMIZATION", chaine=["OBSERVATION", "DIAGNOSTIC", "CONTRAINTES", "PROPOSITIONS CONCURRENTES", "COMPARAISON", "QUALIFICATION", "MESURE", "RESTITUTION"], domaines={k: {"etat": v["etat"], "etapes": v["etapes"], **v["sorties"]} for k, v in a.items()},
                   bilan={"domaines": len(a), "missions_reussies": sum(v["contrat"]["reussite"] for v in a.values()), "gain_execute_et_mesure": sorted(k for k, v in a.items() if isinstance(x := v["sorties"]["nature_des_gains"]["executions"], dict) and "DEMONTRE" in x.values()), "simule_et_tenu_sur_donnees_non_vues": sorted(k for k, v in a.items() if v["sorties"]["nature_des_gains"]["propositions"] == "SIMULE_ET_CONFIRME"),
                          "simule_ou_estime": sorted(k for k, v in a.items() if v["sorties"]["nature_des_gains"]["propositions"] == "SIMULE_OU_ESTIME")}, gains_economiques_energetiques_environnementaux="AUCUN affirmé : grandeurs calculées sur des données fictives", choix="laissé à une personne", sigma="CONSULTATIVE", ressources="NONE")


def construction() -> dict:
    a = {k[8:]: v for k, v in _preuve("ATELIER")["missions"].items() if k.startswith("famille/")}
    fam = {}
    for k, v in a.items():
        f, n = k.split("/")
        fam.setdefault(f, {})[n] = {"etat": v["etat"], "reussite": v["contrat"]["reussite"], **{x: y for x, y in v["sorties"].items() if y not in (None, [], 0)}, "origine_de_la_reparation": {"reparation-decouverte": "DECOUVERTE", "reparation-fournie": "FOURNIE"}.get(n)}
    v = Counter(x.get("voie") for f in fam.values() for x in f.values())
    return _entete("CONSTRUCTION", capacite_commune="un modèle (fiches, états, passages, effets, indicateurs) → un programme pur et ses cas, par la chaîne de construction existante", familles=fam, bilan={"familles": len(fam), "outils": len(a), "voies": {str(k or "CHAINE_EXISTANTE"): n for k, n in sorted(v.items(), key=str)}}, reparations=[k for k in a if "reparation" in k],
                   installation="AUCUNE", limites=["outils sans interface, sans réseau, sans données réelles", "isolement du bac à sable : PAS un confinement complet", "un effet réel (envoi, paiement) est refusé : IMPOSSIBLE"])


def traducteur() -> dict:
    import obsidia_p1_business_domains_v1 as MD
    import obsidia_p1_need_translation_v1 as T
    a, l, c = _preuve("ATELIER"), _preuve("LONGITUDINAL"), _preuve("CONTRE_EPREUVES")
    co = {**{k: v["conservation"] for k, v in a["missions"].items()}, **{k: v["conservation"] for k, v in l["traductions"].items()}}
    return _entete("TRANSLATOR", univers={"utilisateur": "besoin structuré (aucune compréhension libre du langage)", "Codex 1": "traduction", "Codex 2": "représentations et transformations", "Obsidure": "construction", "Codex 3 / P1": "qualification et gouvernance", "KX108": "seule décision ; HOLD"}, classes=list(T.CLASSES), classes_ajoutees=["APPLICATION", "EVOLUER", "OPTIMISER", "COMPOSER"],
                   besoins=co, bilan={"besoins": len(co), "conserves": sum(x["conserve"] for x in co.values()), "contraintes_gardees": [sum(x["contraintes"][0] for x in co.values()), sum(x["contraintes"][1] for x in co.values())]}, compositions={k: v["analyse"] for k, v in l["traductions"].items()}, inverse=c["traductions_inverses"], refus_nommes=c["besoins_fautifs"],
                   packs_metier={d["domaine"]: {"operations": sorted(d["operations"]), "nature": "contrats de laboratoire"} for d in MD.catalogue()}, qualification="par les effets : chaque besoin de cette liste a été exécuté jusqu'à son résultat", langage_intermediaire="aucun nouveau")


def interoperabilite() -> dict:
    import obsidia_p1_interoperability_v1 as IO
    l, c = _preuve("LONGITUDINAL")["missions"], _preuve("CONTRE_EPREUVES")
    oui = lambda **x: {"presence": True, "disponibilite": True, "invocation_reelle": True, "resultat": True, **x}  # noqa: E731
    ev = {k: l[k]["sorties"][n] for k, n in (("ENTREPRISE", "veille-evenements"), ("INDUSTRIE", "arret-evenements"))}
    ax = {"API": oui(par="labo-http", consommation="veille-evenements → plan-observation, vente"), "MCP": oui(par="labo-mcp", consommation="plan-observation (commandes lues) → vente-contraintes"), "adaptateurs": oui(par="lecteurs structurels natifs (SQL)", consommation="lire-* → observation, dans quatorze domaines"), "données": oui(par="tables lues puis optimisées", consommation="observation → propositions"),
          "événements": oui(par="deux états comparés", consommation={k: {"nombre": v["nombre"], "concernes": v["concernes"]} for k, v in ev.items()}), "workflows": oui(par="trois missions composées", consommation="liens relus par la traduction"), "identités": oui(par="comptes externes rapprochés des personnes", consommation=l["ENTREPRISE"]["sorties"]["veille-droits"]), "permissions": oui(par="mandat natif exigé par connecteur ; permission externe ↔ mandat", consommation="un écart est signalé, aucun droit n'est accordé")}
    q = {"documentaire": ("ACQUIS", "lecteurs éprouvés par RUNTIME-UNIFICATION-01, non rejoués dans une mission de cette campagne"), "données structurées": ("EXERCE", "SQL lu dans les missions d'optimisation"), "bases de laboratoire": ("EXERCE", "tables montées par le lecteur natif"), "API de laboratoire": ("EXERCE", "serveur HTTP séparé"), "outils de développement": ("EXERCE", "bac à sable, mesure de programmes"),
         "métadonnées logicielles": ("PARTIEL", "description OpenAPI et liste MCP lues à chaque appel ; composants du logiciel fictif non consommés"), "événements et changements d'état": ("EXERCE", "deux états comparés"), "correspondances identités-permissions": ("EXERCE", "écarts signalés")}
    return _entete("INTEROPERABILITY", axes=ax, qualifications={k: {"etat": a, "preuve": b} for k, (a, b) in q.items()}, connecteurs={k: {"genre": v["genre"], "nature": v["nature"]} for k, v in IO.CONNECTEURS.items()}, fixtures_synthetiques=["labo-http", "labo-mcp", "ancien-mcp", "clé d'essai publique P1-LAB-ONLY", "comptes a.martin, l.durand et autres"], refus=[x for x in c["ablations"] if "garde" in x["organe"] or "mandat" in x["organe"]],
                   recenses_non_invoques="les autres connecteurs du catalogue de la console sont documentés ; aucun n'est déclaré utilisable ici", reseau_exterieur="AUCUN", ecriture="AUCUNE : une opération qui modifie est refusée")


def longitudinal() -> dict:
    d = _preuve("LONGITUDINAL")
    return _entete("LONGITUDINAL", horloge="périodes 1 et 2 à l'heure du poste ; 3 à 5 à une heure de laboratoire avancée de deux jours, un mois puis deux mois et demi", periodes=d["periodes"], recus=d["recus"], preuves=d["preuves"], duree_reelle_s=d["duree_s"], limites=["durée simulée par l'horloge : aucune attente réelle de plusieurs mois", "un seul poste", "arrêt d'un processus ; ni panne de disque ni coupure de courant"])


def parcours(p: str) -> dict:
    m = _preuve("LONGITUDINAL")
    return _entete("JOURNEY_" + p, traduction=m["traductions"][p], **m["missions"][p])


def _influents(c: dict) -> list[int]:
    """Un organe ne compte qu'une fois, et seulement s'il change le résultat dans tous ses cas."""
    o = {x["organe"] for x in c["ablations"]}
    return [len(o - {x["organe"] for x in c["ablations"] if not x["influence"]}), len(o)]


def contre_epreuves() -> dict:
    c = _preuve("CONTRE_EPREUVES")
    return _entete("COUNTER_TRIALS", **{k: c[k] for k in ("ablations", "besoins_fautifs", "traductions_inverses")}, bilan={"organes_influents": _influents(c), "cas": len(c["ablations"]), "besoins_fautifs_identifies": [sum(x["identifie"] for x in c["besoins_fautifs"]), len(c["besoins_fautifs"])]}, distinction=["présence", "invocation", "influence", "consommation", "qualification"],
                   correction_trouvee_ici="les cas tirés d'un modèle ne vérifiaient les passages interdits que depuis le premier état : CRM 13 défauts vus sur 19, stock 12 sur 16 ; ils partent maintenant de chaque état")


def metriques() -> dict:
    a, l, c, pa = _preuve("ATELIER"), _preuve("LONGITUDINAL"), _preuve("CONTRE_EPREUVES"), _preuve("PARITE")
    p, t, o, k = _per(), traducteur()["bilan"], optimisation(), construction()
    dom, fam = o["domaines"], {f"{f}/{n}": x for f, g in k["familles"].items() for n, x in g.items()}
    mi = {**a["missions"], **l["missions"]}
    r = lambda v, sur, protocole, provenance, limite: {"valeur": v, "sur": sur, "protocole": protocole, "provenance": provenance, "limite": limite}  # noqa: E731
    f15, c27 = fonctions(), capacites()
    ex = lambda m: sum(x["functional_03"].get("reussis", False) for x in m)  # noqa: E731
    con = [x for x in fam.values() if x.get("candidat_sha256")]
    gar = [(p["3"]["resultats_conserves_apres_attente"], p["3"]["resultats_avant_attente"]), (p["4"]["gardes"], p["4"]["faites_avant"]), (p["5"]["suspension"]["gardees"], p["5"]["suspension"]["faites_avant"])]
    lat = lambda v: {"mediane_s": round(median(v), 3), "max_s": round(max(v), 3), "etapes": len(v)}  # noqa: E731
    return _entete("METRICS", lecture="chaque valeur a son dénominateur ; aucun total de complétude n'est calculé", par_fonction={
        "couverture fonctionnelle : fonctions exercées par cette campagne": r(ex(f15["fonctions"]), 15, "au moins un essai nommé, tous réussis", "15_MATRICE_15_FONCTIONS.json", "les autres gardent leur preuve antérieure"), "couverture fonctionnelle : capacités exercées par cette campagne": r(ex(c27["capacites"]), 27, "idem", "16_MATRICE_27_CAPACITES.json", "idem"),
        "besoins correctement traduits": r(t["conserves"], t["besoins"], "besoin relu dans le workflow produit, puis exécuté", "PREUVES/ATELIER, LONGITUDINAL", "besoins écrits par la campagne elle-même"), "contraintes conservées": r(*t["contraintes_gardees"], "chaque contrainte retrouvée dans le workflow", "idem", "contraintes déclarées seulement"),
        "incompatibles et fautifs identifiés": r(sum(x["identifie"] for x in c["besoins_fautifs"]), len(c["besoins_fautifs"]), "motif attendu écrit avant", "PREUVES/CONTRE_EPREUVES", "fautes choisies par la campagne"), "pertes identifiées au retour": r(sum(len(x["pertes_nommees"]) for x in c["traductions_inverses"].values()), f"{len(c['traductions_inverses'])} retours", "ce que la forme technique ne porte plus", "idem", "pertes connues du traducteur"),
        "compositions qualifiées": r(sum(m["contrat"]["reussite"] for m in l["missions"].values()), len(l["missions"]), "conditions de réussite du besoin composé", "PREUVES/LONGITUDINAL", "trois compositions"), "propositions comparées": r(sum(len(x["propositions"]) for x in dom.values()), f"{sum(x['explorees'] for x in dom.values())} combinaisons explorées", "écarts calculés, refus motivés", "PREUVES/ATELIER", "données fictives"),
        "constructions candidates qualifiées": r(sum(x["reussite"] for x in con), len(con), "cas du contrat et essais d'usage en bac à sable", "idem", "aucune installée"), "réparations découvertes par P1": r(int(fam["developpement/reparation-decouverte"]["reussite"]), 1, "défaut trouvé sans correction fournie", "idem", "un seul défaut élémentaire"), "réparations fournies, vérifiées": r(int(fam["developpement/reparation-fournie"]["reussite"]), 1, "correction d'une personne, rejouée", "idem", "un seul cas"),
        "refus justifiés dans la durée": r(sum(bool(x) for x in (p["3"]["decision_tardive"], p["4"]["heritage_du_mandat"].get("refus"), p["4"]["demandes_d_accord_caduques"], p["5"]["reprise_directe_refusee"])), 4, "décision tardive, mandat hérité, accord caduc, reprise après refus", "PREUVES/LONGITUDINAL", "refus provoqués"), "reprises réussies après arrêt réel": r(sum(o not in {x.rsplit(":", 1)[0] for x in p["1"]["resultats_refaits_a_tort"]} and p["1"]["situations"][o] == "ATTENTE_APPROBATION" for o in p["1"]["etapes_coupees"]), len(p["1"]["etapes_coupees"]), "deux processus tués ; missions coupées en pleine étape, reprises par trois autres processus sans refaire ce qui était fait", "idem", "un seul arrêt, un poste"),
        "résultats conservés après changement": r(sum(x for x, _ in gar), sum(y for _, y in gar), "résultats identiques avant et après", "idem", "trois changements sur trois missions"), "organes influents": r(*_influents(c), f"même cas, organe retiré ; {len(c['ablations'])} cas", "PREUVES/CONTRE_EPREUVES", "organes ajoutés ou raccordés ici"), "parité CLI / API / service": r(sum(len(x["sorties_sha256"]) for x in pa["entrees"]["cli"].values()) if pa["identiques"] else 0, sum(len(x["sorties_sha256"]) for x in pa["entrees"]["direct"].values()), "empreintes de chaque étape comparées", "PREUVES/PARITE", "deux missions")},
        par_domaine={n: {"propositions": len(x["propositions"]), "utiles": len(x["utiles"]), "combinaisons_explorees": [x["explorees"], x["combinaisons"]], "arbitrages": x["arbitrages_total"], "ecarts_au_second_calcul": len(x["qualification"]["ecarts"]), "nature_des_gains": x["nature_des_gains"]} for n, x in dom.items()},
        par_mission={n: {"etapes": m["etapes"], "reussite": m["contrat"]["reussite"], "latences": lat([x for x in m["durees_s"].values() if x is not None])} for n, m in mi.items() if m["durees_s"]},
        ressources={"atelier": {"duree_s": a["duree_s"], "travailleurs": a["travailleurs"], "base_o": a["taille_base_o"], "missions": len(a["missions"])}, "longitudinal": {"duree_s": l["duree_s"], "base_o": l["taille_base_o"]}, "processeur_memoire_energie": "NON_MESURES"},
        valeur_operationnelle={"mesuree": {n: x["executions_reelles"] for n, x in dom.items() if x["executions_reelles"] != "AUCUNE"}, "protocole": "traitement ou programme exécuté avant et après, en bac à sable ou dans le service", "limite": "poste chargé par d'autres travaux ; petites tailles", "economique": "NON_ETABLIE"})


def _marquer(lignes: list[dict], essais: dict) -> list[dict]:
    out = []
    for x in lignes:
        t = essais.get(x["id"])
        absents, ok = _tous(t) if t else ([], None)
        out.append({**x, "functional_03": {"essais": t, "reussis": ok, "absents": absents, "autorisation": AUCUNE} if t else {"inchangee": "preuve antérieure conservée ; aucun essai propre à cette campagne"}})
    return out


def fonctions() -> dict:
    m = _lire(AVANT / "MATRICE_15_27.json")
    return _entete("MATRIX_15", regle=m["regle"], niveaux="ceux de FUNCTIONAL-02, ni relevés ni abaissés", bilan=m["bilan"]["fonctions_15"], integralement_qualifiees=0, autorisees=0, fonctions=_marquer(m["fonctions"], FONCTIONS))


def capacites() -> dict:
    m = _lire(AVANT / "MATRICE_15_27.json")
    return _entete("MATRIX_27", regle=m["regle"], niveaux="ceux de FUNCTIONAL-02, ni relevés ni abaissés", bilan=m["bilan"]["capacites_27"], integralement_qualifiees=0, autorisees=0, capacites=_marquer(m["capacites"], CAPACITES))


def dispositions() -> dict:
    d = _lire(S31)
    g = ("functional_demonstration", "formal_proof", "constitution_ratified", "operational_activation")
    n = lambda k: dict(sorted(Counter(str(x[k]) for x in d["dispositions"]).items()))  # noqa: E731
    return _entete("MATRIX_105", source=S31.name, source_sha256=hashlib.sha256(S31.read_bytes()).hexdigest(), total=len(d["dispositions"]), bilan={k: n(k) for k in g}, lecture="« démontrée » veut dire démontrée en laboratoire ; ni preuve formelle, ni ratification, ni activation", modifiees_par_functional_03=0,
                   entrees=[{"id": x["id"], **{k: x[k] for k in g}, "implementation_a_la_source": x["construction_status_at_source"], "raccordement_a_la_source": x["native_connection_status_at_source"], "preuves": x["functional_evidence_refs"] or [x["exact_text_source"]], "conditions": {"decision_constituante_a_la_source": x["constituent_decision_status_at_source"], "avis_juridique": x["legal_qualification_status_at_source"]}} for x in d["dispositions"]])


def trois_codex() -> dict:
    a = {k: v["sorties"] for k, v in _preuve("ATELIER")["missions"].items() if v["sorties"].get("chaine")}
    ch = Counter(tuple(v["chaine"]) for v in a.values())
    return _entete("THREE_CODEX", finalites={"GOUVERNER": "04_GOUVERNANCE_UNIVERSELLE.json", "OPTIMISER": "05_OPTIMISATION_14_DOMAINES.json", "CONSTRUIRE": "06_CONSTRUCTION_11_FAMILLES.json"}, chaines=[{"etapes": list(k), "outils": n} for k, n in ch.items()], roles={"Codex 1": "traduction du besoin en contrat", "Codex 2": "représentation et transformation du programme", "Obsidure": "construction, jamais application", "Codex 3 / P1": "qualification, mission, preuve", "KX108": "HOLD"},
                   outils={k: {"candidat_sha256": v["candidat_sha256"], "cas": v["cas_tires_du_contrat"], "essais": v["essais_d_usage"]} for k, v in a.items()}, conjonction="les trois missions composées gouvernent, optimisent et construisent dans le même graphe : 10, 11, 12", codex_modifies="AUCUN")


def parite() -> dict:
    p = _preuve("PARITE")
    return _entete("PARITY", identiques=p["identiques"], entrees=p["entrees"], protocole="trois bases jumelles ; API : sessions prouvées ; commande : un processus par appel ; empreinte de chaque étape et motif de chaque refus comparés", limite="empreintes comparées, pas les durées ; API en mémoire, sans réseau (serveur réel éprouvé par FUNCTIONAL-01)")


ENVIRONNEMENT = {"test_current_pre_status_revalidates_the_persisted_hold_and_build_approval":
                 "ENVIRONNEMENT : l'essai lit AppData/Local/Obsidia, hors dépôt, retiré du poste le 29/12/2026 à 07:11 sur consigne du Fondateur, pendant ces essais ; ni restauré, ni contourné"}


def non_regression() -> dict:
    e, h = _essais(), _lire(AVANT / "ESSAIS.json")["resultats"]
    r = e["resultats"]
    diff = {k: [h[k], r.get(k, "NON_REJOUE")] for k in h if r.get(k) != h[k]}
    neufs = {k: v for k, v in r.items() if k not in h}
    return _entete("REGRESSION", lecture="tous les essais du dépôt rejoués ; aucun total cumulé avec les campagnes passées", bilan=e["bilan"], avant=_lire(AVANT / "ESSAIS.json")["bilan"], nouveaux=dict(Counter(neufs.values())), resultats_differents=diff, echecs=[{"essai": k, "nature": "HISTORIQUE, déjà en échec avant" if h.get(k) == "ECHEC" else ENVIRONNEMENT.get(k.split("::")[-1], "À EXAMINER")} for k, v in r.items() if v == "ECHEC"], ignores=sum(v == "IGNORE" for v in r.values()), relances=e["relances"],
                   essais_adaptes=[{"essai": "test_p1_functional02_needs_v1::test_cinq_classes_et_refus_des_autres", "avant": "exactement cinq classes", "maintenant": "les cinq classes toujours présentes"}, {"essai": "test_p1_unification01_domains_v1::test_cinq_classes_conservees_et_langue_du_metier", "avant": "exactement cinq classes", "maintenant": "les cinq classes toujours présentes"},
                                   {"essai": "test_p1_functional02_end_to_end_v1::test_l_etat_se_recalcule_et_ne_clot_rien_sans_recu", "avant": "contrats identiques", "maintenant": "rien de promis n'est retiré"}, {"essai": "test_p1_unification01_journeys_v1::test_l_etat_se_recalcule_depuis_les_preuves", "avant": "contrats et organes identiques", "maintenant": "rien de promis n'est retiré"}])


def construire() -> dict:
    return {"03_CAPITALISATION_PILOTE_OBSIDIA.json": pilote(), "04_GOUVERNANCE_UNIVERSELLE.json": gouvernance(), "05_OPTIMISATION_14_DOMAINES.json": optimisation(), "06_CONSTRUCTION_11_FAMILLES.json": construction(), "07_TRADUCTEUR_UNIVERSEL.json": traducteur(), "08_INTEROPERABILITE_METIER.json": interoperabilite(), "09_EXPLOITATION_LONGITUDINALE.json": longitudinal(),
            "10_PARCOURS_ENTREPRISE.json": parcours("ENTREPRISE"), "11_PARCOURS_ADMINISTRATION.json": parcours("ADMINISTRATION"), "12_PARCOURS_INDUSTRIE.json": parcours("INDUSTRIE"), "13_ABLATIONS_ET_CONTRE_EPREUVES.json": contre_epreuves(), "14_METRIQUES_OPERATIONNELLES.json": metriques(), "15_MATRICE_15_FONCTIONS.json": fonctions(), "16_MATRICE_27_CAPACITES.json": capacites(),
            "17_MATRICE_105_ENTREES.json": dispositions(), "18_COMPOSITION_TROIS_CODEX.json": trois_codex(), "19_PARITE_CLI_API.json": parite(), "20_NON_REGRESSION.json": non_regression()}


MODULES = ("obsidia_p1_domain_optimization_v1.py", "obsidia_p1_business_apps_v1.py", "obsidia_p1_interoperability_v1.py", "obsidia_p1_functional03_data_v1.py", "obsidia_p1_functional03_campaign_v1.py", "obsidia_p1_functional03_runs_v1.py", "obsidia_p1_functional03_state_v1.py", "obsidia_p1_need_translation_v1.py", "obsidia_p1_business_domains_v1.py", "obsidia_p1_governance_depth_v1.py", "obsidia_p1_integrated_journeys_v1.py",
           "obsidia_p1_workflow_functions_v1.py", "scripts/obsidia_p1_exploitation_cli_v1.py", "apps/p1_governance_console/tests/lab_business_server_v1.py", f"tests/integration/{OPS}.py", f"tests/integration/{LON}.py")


def manifeste() -> dict:
    """Empreintes en fins de ligne normalisées : le même texte donne la même empreinte sous Windows et ailleurs."""
    h = lambda f: hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()  # noqa: E731
    base = "python obsidia_p1_functional03_runs_v1.py "
    return {"schema": "P1_FUNCTIONAL_03_MANIFEST_V1", "livrables": {f.relative_to(DOSSIER).as_posix(): h(f) for f in sorted(DOSSIER.rglob("*")) if f.is_file() and not f.name.startswith("25_")}, "runtime": {m: h(RUNTIME / m) for m in MODULES}, "repertoire": "assembly/g1_g2_runtime_v1", "rejeu": {
        "atelier (32 missions, environ 5 min, WSL)": base + "atelier --dossier <neuf> --sortie A.json", "longitudinal (environ 5 min, WSL)": base + "longitudinal --dossier <neuf> --releve R.json --sortie L.json", "contre-épreuves (moins d'une minute)": base + "epreuves --dossier <neuf> --sortie C.json", "parité (environ 1 min)": base + "parite --dossier <neuf> --sortie P.json",
        "relevé du pilote": "python obsidia_p1_cli_v1.py fonctions pilote observer --sortie R.json", "essais": f"python -m pytest -q -p no:cacheprovider tests/integration/{OPS}.py tests/integration/{LON}.py", "état": "python obsidia_p1_functional03_state_v1.py"},
        "variable_d_un_rejeu_a_l_autre": ["durées, dates, identifiants de bases", "relevé du pilote : il suit les chantiers réels"], "freeze": "HOLD", "release": "HOLD", "voie_b": "HOLD", "ecom": "HOLD"}


def relever_essais(rapports: list[Path]) -> dict:
    """Même relevé que FUNCTIONAL-01, rangé dans ce dossier."""
    ancien, F2.F1.DOSSIER = F2.F1.DOSSIER, DOSSIER / "PREUVES"
    try:
        r = F2.F1.relever_essais(rapports)
    finally:
        F2.F1.DOSSIER = ancien
    r["schema"] = "P1_FUNCTIONAL_03_TESTS_V1"
    (DOSSIER / "PREUVES" / "ESSAIS.json").write_text(json.dumps(r, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    return r


def ecrire() -> dict:
    r = json.loads(json.dumps(construire(), ensure_ascii=False))
    for n, v in {**r}.items():
        (DOSSIER / n).write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (DOSSIER / "25_MANIFESTE_ET_REJEU.json").write_text(json.dumps(manifeste(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return r


if __name__ == "__main__":
    print(len(ecrire()), "livrables JSON réécrits")
