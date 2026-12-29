"""P1-OPERATIONAL-01 : livrables recalculés depuis les preuves (dossier PREUVES) et les matrices de FUNCTIONAL-03. Aucun niveau n'est relevé ici, aucune décision n'est prise."""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent
VALIDATION = RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION"
DOSSIER, F3 = VALIDATION / "P1_OPERATIONAL_01", VALIDATION / "P1_FUNCTIONAL_03"
PREUVES = DOSSIER / "PREUVES"
CAS = ("COMMERCE", "INDUSTRIE", "ADMINISTRATION")
INVARIANTS = {"KX108_ONLY": True, "KX108_AUTHORITY": "UNCHANGED", "CORE_FREEZE": "PRESERVED", "FRONTEND_AUTHORITY": "NONE", "SIGMA_AUTHORITY": "CONSULTATIVE", "RESOURCES_ALLOCATION_AUTHORITY": "NONE", "SCHEDULER_SOVEREIGN_AUTHORITY": "NONE", "OBSIDIA_PILOT_MODE": "READ_AND_PROPOSE", "FREEZE": "HOLD", "RELEASE": "HOLD", "VOIE_B": "HOLD", "ECOM": "HOLD"}
FINALITES = {"GOUVERNER": 1, "OPTIMISER": 2, "CONSTRUIRE": 3}
CLASSES = ("acquis_reutilisable", "preparation_operationnelle", "qualification_en_laboratoire", "qualification_independante_restante", "decision_humaine_restante", "exploitation_reelle_non_autorisee")


def _lire(f: Path):
    return json.loads(f.read_text(encoding="utf-8"))


def _p(n: str) -> dict:
    return _lire(PREUVES / f"{n}.json")


def _entete(nom: str, **x) -> dict:
    return {"schema": f"P1_OPERATIONAL_01_{nom}_V1", "nature": "organisations et données fictives, exécutions réelles en laboratoire sur ce poste", "autorisation": "AUCUNE (KX108 : HOLD)", **x}


def offres() -> dict:
    scope = _lire(RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_COMMERCIAL_SCOPE_V1.json")
    f15, c27 = _lire(F3 / "15_MATRICE_15_FONCTIONS.json")["fonctions"], _lire(F3 / "16_MATRICE_27_CAPACITES.json")["capacites"]
    niveaux = {int(n): v for n, v in scope["niveaux"].items()}
    lignes = [{"fonction": f["id"], "nom": f["nom"], "niveau_de_l_offre": [n for n, v in niveaux.items() if f["id"] in v["fonctionnalites_p1"]] or "SOCLE_COMMUN", "finalites_ou_elle_est_raccordee": f["raccordement"], "qualification_de_laboratoire": f["qualification_fonctionnelle"]["niveau"], "conditions": f["fiche"]["conditions_d_exploitation"], "dependances": f["fiche"]["dependances"],
               "limites": f["fiche"]["limites"], "garantie_observee": f["garantie"], "promissible": "en laboratoire seulement ; aucune qualification commerciale"} for f in f15]
    non = [{"capacite": c["id"], "nom": c["nom"], "niveau": c["qualification_fonctionnelle"]["niveau"]} for c in c27 if c["qualification_fonctionnelle"]["niveau"] != "APPROFONDIE"]
    s = {"A": ("Gouverner", [1]), "B": ("Diagnostic ponctuel", [1, 2]), "C": ("Gouverner puis optimiser", [1, 2]), "D": ("Construction bornée", [1, 2, 3])}
    vide = None
    return _entete("OFFERS", definition={"offre": "un ensemble borné de fonctions de P1, pour une organisation, un périmètre et une durée écrits, sous l'autorité de KX108", "ce_que_ce_n_est_pas": ["une autorisation d'agir", "une garantie de gain", "une conformité juridique", "un transfert de responsabilité vers P1"]},
                   finalites={k: {"niveau": n, "nom": niveaux[n]["nom"], "fonctions": niveaux[n]["fonctionnalites_p1"], "capacite": niveaux[n].get("capacite")} for k, n in FINALITES.items()}, matrice=lignes, domaines=scope["domaines"], avertissements=scope["avertissements"],
                   a_ne_pas_promettre={"capacites_non_approfondies": non, "toujours": ["effet réel chez un client", "gain chiffré", "système complet de type CRM ou ERP", "sécurité ou conformité certifiée"]},
                   scenarios={k: {"nom": n, "niveaux": v, "fonctions": sorted({f for x in v for f in niveaux[x]["fonctionnalites_p1"]}), "comparaison": "06_SCENARIOS_COMMERCIALISATION.md"} for k, (n, v) in s.items()}, scenario_choisi=None, mesures_de_valeur=scope["mesures_de_valeur"],
                   modeles={"offre": {"commande": "fonctions offres modele", "controle": "fonctions offres verifier"}, "perimetre_d_intervention": {"organisation": vide, "flux_retenu": vide, "outils_inclus": [], "exclusions": [], "donnees_confiees": [], "paliers_autorises": [], "debut": vide, "fin": vide, "conditions_d_arret": []},
                            "responsabilites": {"organisation": ["exactitude des données confiées", "désignation de qui pilote, qui approuve et qui supplée", "décision et effet dans ses propres outils"], "fournisseur": ["tenue du service dans le périmètre écrit", "restitution et retrait", "annonce des limites et des incidents"], "p1": "propose et trace ; n'est responsable de rien et ne décide pas", "kx108": "seul juge de l'admissibilité", "partage_juridique": vide},
                            "restitution": {"etat_initial": vide, "propositions": [], "ecarts_mesures": [], "refus_et_motifs": [], "limites_constatees": [], "donnees_rendues": [], "acces_retires": vide, "base_supprimee": vide}}, champs_du_fondateur=["segments", "prix", "conditions", "support", "dates", "partage juridique"])


def entree() -> dict:
    p = {c: _p("parcours_" + c) for c in CAS}
    return _entete("ONBOARDING", parcours_unique=["accueil modele", "accueil verifier", "accueil accueillir", "accueil.lire", "accueil.reviser", "accueil.retirer"], sections=["organisation et unités", "acteurs et responsabilités", "affectations, fonctions et mandats", "délégations", "objectifs", "outils et infrastructures", "données confiées", "contraintes", "ressources", "autorisations et interdictions", "conditions de retrait"],
                   reutilise="modèle d'organisation, affectations, cycle de vie et missions natifs ; inscriptions et quotas du service ; aucun système d'identité ajouté", organisations={c: {"verification": x["accueil"]["verification"], "identites": x["identites"], "retrait": x["retrait"]} for c, x in p.items()},
                   trois_notions={"declaree": "écrite dans la déclaration ; ne donne aucun droit à elle seule", "authentifiee": "possession prouvée d'une clé de laboratoire ; ne prouve pas l'identité civile", "autorite_reconnue": "mandat natif en cours, dans ce service seulement ; jamais souverain"}, essais="test_p1_operational01_operation_v1.py",
                   limites=["aucune donnée personnelle admise : l'historique est immuable", "le retrait ferme les accès ; effacer demande de supprimer la base"])


def diagnostic() -> dict:
    out = {}
    for c in CAS:
        d = _p("parcours_" + c)["diagnostic"]
        etats = Counter(v["etat"] for v in d["domaines"].values())
        out[c] = {**d, "resume": {"risques": len(d["risques"]), "insuffisances": len(d["insuffisances"]), "propositions": Counter(x["id"].rsplit("-", 1)[0] for x in d["propositions"]), "domaines": etats}}
    return _entete("DIAGNOSIS", fonction="diagnostic.initial, étape de mission ordinaire", organisations=out, regles=["toute proposition porte un critère mesurable, ses preuves et ses limites", "aucun classement : le choix revient à une personne", "un domaine sans mesure est dit non établi, jamais estimé", "un gain est dit à mesurer, estimé ou simulé ; aucun n'est constaté"], limites=["entrées fictives", "le diagnostic ne voit que ce qui est déclaré"])


def progressive() -> dict:
    p = {c: _p("parcours_" + c) for c in CAS}
    return _entete("PROGRESSION", paliers=[x["palier"] for x in p["COMMERCE"]["paliers"]], passage=["une mission terminée du palier courant", "approuvée par une personne", "plus récente que le palier et que la dernière révision", "jamais employée deux fois"], suspension="droit d'aviser ; tout s'arrête ; une autre personne rouvre", retour="vers un palier antérieur, avec motif ; les preuves déjà employées ne resservent pas",
                   dernier_palier="aucun passage dans le logiciel : décision du Fondateur, puis KX108", executions={c: {"paliers": x["paliers"], "changements": x["changements"], "conservation": x["conservation"], "duree_s": x["duree_s"]} for c, x in p.items()}, effets_externes=0)


def multi() -> dict:
    i, v = _p("isolation"), _p("volume")
    return _entete("MULTI_ORG", isolation=i, volume=v, decision_technique={"changement_retenu": "index de volume (schéma 2)", "motif": f"écriture à 5 000 objets : {v['schema_1'][-1]['ecrire_ms']} ms avant, {v['schema_2'][-1]['ecrire_ms']} ms après", "changement_d_infrastructure": "NON : les mesures ne le justifient pas à cette échelle"},
                   limites=["SQLite : un seul écrivain à la fois ; l'attente la plus longue croît avec le nombre de processus", "un seul poste ; aucun accès distant ni port ouvert", "un outil physique partagé entre deux organisations n'est pas arbitré", "isolation non relue par un tiers (Q01)", "au-delà de six organisations, trois travailleurs et 5 000 objets : non mesuré dans cette campagne"])


def maintenance() -> dict:
    m, i = _p("maintenance"), _p("installation")
    return _entete("MAINTENANCE", ajoute="numéro de schéma, migration transactionnelle dans les deux sens, retour avec report des retraits d'autorité ; le reste existait", migration={k: m[k] for k in ("avant", "migration", "apres", "resultats_conserves", "incompatibilite")}, mise_a_jour=i["mise_a_jour"], interruptions=i["interruptions"], retour_de_version=i["retour"], missions=i["missions"],
                   anti_retour_arriere="inchangé : un état restauré reste en lecture seule jusqu'à sa reconnaissance", essais="test_p1_operational01_maintenance_v1.py", limites=["coupure de courant et panne de disque non essayées", "un seul saut de schéma existe : 1 vers 2"])


def sauvegarde() -> dict:
    m = _p("maintenance")
    return _entete("BACKUP", reutilise="sauvegarde, vérification, restauration et reconnaissance de FUNCTIONAL-02", sauvegarde=m["sauvegarde"], retour=m["retour"], non_repris=["accès retirés", "mandats retirés", "révocations", "accords refusés ou consommés"], si_l_etat_quitte_est_illisible="report NON_ETABLI, annoncé ; à refaire par une personne avant de reconnaître",
                   reste_externe="témoin sur une machine indépendante (C26, Q02) : non réalisé", limites=["la copie vers un autre disque revient à l'exploitant"])


def installation() -> dict:
    return _entete("INSTALL", **{k: v for k, v in _p("installation").items() if k not in ("schema", "nature")}, portee="dossier isolé de ce poste, profil neutre, même Python et mêmes modules", non_etabli=["autre poste", "autre personne", "autre système d'exploitation"], interface_rust="non touchée")


def non_regression() -> dict:
    e, h = _p("ESSAIS"), _lire(F3 / "PREUVES" / "ESSAIS.json")["resultats"]
    r = e["resultats"]
    env = "test_current_pre_status_revalidates_the_persisted_hold_and_build_approval"
    nature = lambda k: "ENVIRONNEMENT : pièces K1 absentes de ce poste ; ni restaurées, ni contournées" if k.endswith(env) else "HISTORIQUE : déjà en échec avant cette campagne" if h.get(k) == "ECHEC" else "A_EXAMINER"  # noqa: E731
    return _entete("REGRESSION", perimetre="les essais rejoués par FUNCTIONAL-03 et les quatre fichiers nouveaux ; les essais historiques du noyau hors de cette liste n'ont pas été relancés", bilan=e["bilan"], avant=dict(Counter(h.values())), nouveaux=dict(Counter(v for k, v in r.items() if k not in h)), resultats_differents={k: [h[k], r.get(k, "NON_REJOUE")] for k in h if r.get(k) != h[k]},
                   echecs=[{"essai": k, "nature": nature(k)} for k, v in r.items() if v == "ECHEC"], ignores=sum(v == "IGNORE" for v in r.values()), relances=e["relances"],
                   quatre_adaptations_de_functional_03={"constat": "l'égalité stricte est devenue « rien de promis n'est retiré », seulement là où le code a grandi", "garantie_supprimee": "aucune sur ce qui était promis", "perte": "un ajout non annoncé ne fait plus échouer ces quatre essais", "compense_ici": "les opérations sont comparées une à une avec FUNCTIONAL-03, droits compris ; leur nombre exact est vérifié"},
                   adaptations_de_cette_campagne=["le nombre d'opérations du service peut grandir, jamais baisser", "l'essai K1 cherche les pièces à l'emplacement commun ; il échoue toujours en leur absence"])


def metriques() -> dict:
    p, i, v, m, n, e = {c: _p("parcours_" + c) for c in CAS}, _p("isolation"), _p("volume"), _p("maintenance"), _p("installation"), _p("ESSAIS")
    return _entete("METRICS", lecture="mesures de ce poste, sous sa charge du moment ; aucune ne vaut engagement de service", nouveau={"accueil_diagnostic_paliers": {"parcours_complets": len(p), "duree_s": {c: x["duree_s"] for c, x in p.items()}, "paliers_atteints": {c: len(x["paliers"]) for c, x in p.items()}}, "diagnostic": {c: {"risques": len(x["diagnostic"]["risques"]), "propositions": len(x["diagnostic"]["propositions"])} for c, x in p.items()},
                   "multi_organisations": {"organisations": i["organisations"], "missions": i["missions"], "etapes": i["etapes"], "fuites": len(i["fuites"]), "duree_s": i["duree_s"]}, "ecriture_ms_a_5000_objets": {"schema_1": v["schema_1"][-1]["ecrire_ms"], "schema_2": v["schema_2"][-1]["ecrire_ms"]}, "ecritures_par_s": {str(x["processus"]): x["ecritures_par_s"] for x in v["concurrence"]},
                   "maintenance_s": m["duree_s"], "paquet": {"fichiers": n["paquets"]["candidat"]["fichiers"], "octets": n["paquets"]["candidat"]["octets"]}, "interruptions_de_mise_a_jour_surmontees": sum(x["processus_tue"] and x["version_servie_inchangee"] and x["donnees_lisibles"] for x in n["interruptions"].values())},
                   reutilise=["missions, accords, plans, ordonnanceur, ressources (FUNCTIONAL-01 et 02)", "sauvegarde, restauration, témoin (FUNCTIONAL-02)", "14 domaines, 11 familles d'outils, traducteur (FUNCTIONAL-03)", "modèle d'organisation, affectations, cycle de vie, missions (natifs)"], essais=e["bilan"], gains_economiques="AUCUN CONSTATÉ")


def matrices() -> dict:
    f15, c27, d105 = _lire(F3 / "15_MATRICE_15_FONCTIONS.json"), _lire(F3 / "16_MATRICE_27_CAPACITES.json"), _lire(F3 / "17_MATRICE_105_ENTREES.json")
    ici = {1: "accueil", 2: "accueil", 4: "accueil, isolation", 5: "accueil, évolution", 6: "accueil, délégations", 7: "paliers", 8: "diagnostic", 9: "palier Qualifier", 10: "palier Préparer", 11: "paliers et mandats", 12: "installation", 13: "suspension, interruption, reprise", 14: "restitution, retrait", 15: "maintenance, isolation"}
    return _entete("MATRICES", regle="niveaux repris de FUNCTIONAL-03, ni relevés ni abaissés ; la colonne operational_01 dit seulement où la fonction a été employée ici",
                   quinze=[{"id": f["id"], "nom": f["nom"], "niveau": f["qualification_fonctionnelle"]["niveau"], "operational_01": ici.get(f["id"], "non employée par un essai propre à cette campagne")} for f in f15["fonctions"]], vingt_sept=[{"id": c["id"], "nom": c["nom"], "niveau": c["qualification_fonctionnelle"]["niveau"], "reste": c["qualification_fonctionnelle"].get("reste")} for c in c27["capacites"]],
                   cent_cinq={"source": d105["source"], "source_sha256": d105["source_sha256"], "total": d105["total"], "bilan": d105["bilan"], "modifiees_par_operational_01": 0}, integralement_qualifiees=0, autorisees=0)


LOTS = {
    "O01": ("Offres C22", "trois niveaux et vérificateur d'offre", "matrice, quatre scénarios, modèles", "contrôle des offres par la commande", "Q01 selon l'offre", "segments, premier scénario, prix, conditions, support, dates, avis juridique", ("05", "06")),
    "O02": ("Entrée d'une organisation", "modèle d'organisation, inscriptions, quotas", "parcours unique d'accueil", "trois organisations fictives, quatorze déclarations fautives refusées", "preuve d'identité réelle (Q04)", "accord sur les données confiées", ("07",)),
    "O03": ("Diagnostic initial", "14 domaines, traduction du besoin", "état initial et propositions comparables", "trois diagnostics fictifs, sensibles à leurs entrées", "justesse sur une vraie organisation", "choix des propositions", ("08",)),
    "O04": ("Exploitation progressive", "missions, accords, ordonnanceur", "sept paliers avec passage, suspension, retour", "sept paliers parcourus trois fois ; dernier arrêté par KX108", "Q06 pour la durée réelle", "passage à un effet réel", ("09",)),
    "O05": ("Pilote externe", "parcours fictifs", "protocole et trois parcours", "rejeu sur trois organisations fictives", "le pilote lui-même : NON RÉALISÉ", "organisation, périmètre, durée, accord écrit", ("10",)),
    "O06": ("Multi-organisations", "séparation, quotas, charge", "mesures et limites", "six organisations, trois travailleurs, aucune fuite constatée", "Q01 et Q05", "ouverture hors de ce poste", ("11",)),
    "O07": ("Maintenance", "sauvegarde, restauration reconnue", "schéma numéroté, migration, retour, mise à jour", "migration, interruptions, retour, retraits d'autorité conservés", "panne matérielle, second poste (Q06)", "rythme et support", ("12", "13", "16")),
    "O08": ("Transmission", "guide des commandes", "paquet, trois guides, désinstallation", "installation en dossier isolé, profil neutre", "autre personne, autre poste", "à qui transmettre", ("14", "15", "16", "17")),
    "O09": ("Décision fondatrice", "procédures de ratification et de qualification", "dossier de décision", "sans objet", "Q01 à Q09 selon la portée", "l'autorisation elle-même", ("22", "23", "24"))}


def lots() -> dict:
    return _entete("LOTS", regle="un lot préparé n'est ni qualifié par un tiers, ni autorisé", lots={k: {"nom": v[0], **dict(zip(CLASSES, (*v[1:6], "TOUTE : aucun lot n'ouvre d'exploitation réelle"))), "livrables": list(v[6]), "etat": "PREPARE_EN_LABORATOIRE"} for k, v in LOTS.items()})


QUALIFICATIONS = {
    "Q01": ("Relecture indépendante de sécurité", ["O06", "O08"], ["11", "14", "18"], "une personne extérieure compétente"),
    "Q02": ("Témoin externe C26", ["O07"], ["13"], "une machine et une personne indépendantes"),
    "Q03": ("Vérification indépendante C132", ["O09"], ["20"], "des mesures attestées par des vérificateurs extérieurs"),
    "Q04": ("Identité et reconnaissance fondatrice", ["O02", "O09"], ["03", "04", "07"], "identité prouvée et acte personnel du Fondateur"),
    "Q05": ("Qualification du confinement", ["O04", "O06"], ["09", "11"], "un confinement complet : le bac à sable WSL dit lui-même ne pas l'être"),
    "Q06": ("Continuité et résilience", ["O07"], ["12", "13"], "panne réelle, second poste, longue durée"),
    "Q07": ("Qualification formelle", ["O09"], ["20"], "les 105 dispositions restent sans preuve formelle"),
    "Q08": ("Qualification souveraine", ["O09"], ["23"], "ratification et décision du Fondateur"),
    "Q09": ("Dossier final contradictoire", ["O09"], ["25"], "un contradicteur extérieur et les huit lots précédents")}


def qualifications() -> dict:
    return _entete("QUALIFICATION_PREP", lancee=False, lots={k: {"nom": v[0], "lots_o_lies": v[1], "pieces_versables": v[2], "manque": v[3], "acquis": False, "realisable_par_un_agent": False} for k, v in QUALIFICATIONS.items()})


def construire() -> dict:
    return {"05_MATRICE_OFFRES_C22": offres(), "07_ENTREE_ORGANISATION": entree(), "08_DIAGNOSTIC_INITIAL": diagnostic(), "09_EXPLOITATION_PROGRESSIVE": progressive(), "11_EXPLOITATION_MULTI_ORGANISATIONS": multi(), "12_MAINTENANCE_ET_MIGRATIONS": maintenance(), "13_SAUVEGARDE_RESTAURATION": sauvegarde(), "14_INSTALLATION_REPRODUCTIBLE": installation(),
            "18_NON_REGRESSION": non_regression(), "19_METRIQUES_OPERATIONNELLES": metriques(), "20_MATRICE_15_27_105": matrices(), "21_MATRICE_O01_O09": lots(), "22_PREPARATION_Q01_Q09": qualifications()}


MODULES = ("obsidia_p1_operation_v1.py", "obsidia_p1_operational01_data_v1.py", "obsidia_p1_operational01_runs_v1.py", "obsidia_p1_operational01_state_v1.py", "obsidia_p1_package_v1.py", "obsidia_p1_service_maintenance_v1.py", "obsidia_p1_service_store_v1.py", "obsidia_p1_trust_location_v1.py", "obsidia_p1_internal_pilot_v1.py", "obsidia_p1_client_service_v1.py", "obsidia_p1_workflow_functions_v1.py",
           "scripts/obsidia_p1_exploitation_cli_v1.py", "scripts/obsidia_p1_functions_cli_v1.py", "scripts/obsidia_p1_admin_cli_v1.py", "scripts/obsidia_build_pre_approval_cli_v1.py", *(f"tests/integration/test_p1_operational01_{x}_v1.py" for x in ("maintenance", "operation", "package", "trust_and_pilot")))


def manifeste() -> dict:
    h = lambda f: hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()  # noqa: E731
    nous = [f for f in sorted(DOSSIER.rglob("*")) if f.is_file() and (re.match(r"\d\d_", f.name) or f.parent == PREUVES) and not f.name.startswith("25_")]
    b = "python obsidia_p1_operational01_runs_v1.py "
    return {"schema": "P1_OPERATIONAL_01_MANIFEST_V1", "empreintes": "fins de ligne normalisées", "livrables": {f.relative_to(DOSSIER).as_posix(): h(f) for f in nous}, "pieces_anterieures": "les autres fichiers de ce dossier viennent de la campagne du 24/12/2026 ; inchangés", "runtime": {m: h(RUNTIME / m) for m in MODULES}, "repertoire": "assembly/g1_g2_runtime_v1",
            "rejeu": {"parcours (environ 1 min chacun, WSL)": [b + f"parcours {c} S.json" for c in CAS], "isolation, volume, maintenance (moins d'une minute chacun)": [b + f"{x} S.json" for x in ("isolation", "volume", "maintenance")], "installation": b + "installation S.json", "essais": "python -m pytest -q -p no:cacheprovider tests/integration/test_p1_operational01_*.py", "état": "python obsidia_p1_operational01_state_v1.py"},
            "variable_d_un_rejeu_a_l_autre": ["durées, dates, identifiants, empreintes de base"], "invariants": INVARIANTS}


def relever_essais(rapports: list[Path]) -> dict:
    """Relevé de FUNCTIONAL-01, rangé dans ce dossier : le dernier rapport fait foi, l'ancien résultat reste dans `relances`."""
    import obsidia_p1_functional01_state_v1 as F1
    PREUVES.mkdir(parents=True, exist_ok=True)
    ancien, F1.DOSSIER = F1.DOSSIER, PREUVES
    try:
        r = F1.relever_essais(rapports)
    finally:
        F1.DOSSIER = ancien
    r["schema"] = "P1_OPERATIONAL_01_TESTS_V1"
    _ecrire(PREUVES / "ESSAIS.json", r, 0)
    return r


def _ecrire(f: Path, v, indent=1) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(v, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8", newline="\n")


def ecrire() -> dict:
    r = json.loads(json.dumps(construire(), ensure_ascii=False))
    for n, v in r.items():
        _ecrire(DOSSIER / f"{n}.json", v)
    _ecrire(DOSSIER / "25_MANIFESTE_ET_REJEU.json", manifeste())
    return r


if __name__ == "__main__":
    print(len(ecrire()), "livrables JSON réécrits")
