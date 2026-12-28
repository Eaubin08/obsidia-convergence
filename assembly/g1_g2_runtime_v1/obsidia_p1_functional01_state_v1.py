"""P1-FUNCTIONAL-01 : état relu depuis les preuves (lots, matrices, contrat du runtime, garanties). Rien n'est affirmé sans essai nommé et réussi."""
from __future__ import annotations

import json
from pathlib import Path

import obsidia_p1_functional01_evolution_v1 as EV
import obsidia_p1_metadata05_state_v1 as M5
_lire = EV.S._lire

DOSSIER = EV.DOSSIER
SV, CH = "test_p1_functional01_service_v1", "test_p1_functional01_chains_v1"


def essais() -> dict:
    """Résultats de la dernière campagne : {suite::test: REUSSI|ECHEC|IGNORE}, tirés des rapports JUnit."""
    return _lire(DOSSIER / "ESSAIS.json")["resultats"]


def _tous(prefixes) -> tuple[list[str], bool]:
    e = essais()
    r = [(k, v) for k, v in e.items() if any(k == p or k.startswith(p + "[") for p in prefixes)]
    absents = [p for p in prefixes if not any(k == p or k.startswith(p + "[") for k, _ in r)]
    return absents, bool(r) and not absents and all(v == "REUSSI" for _, v in r)


# ───────────── lots ─────────────
LOTS = {
    "FINALITE_NEGATIVE": (1, ["LOT-8ea191487e", "LOT-1714b3b0be", "LOT-96cb24266d"], [f"{CH}::test_finalite_negative_interrompue"], "requalification C2/K1 du nouveau module avec la clé du Fondateur"),
    "OBSIDURE": (2, ["LOT-cde5d937f9", "LOT-2b03d60a22"], ["test_p1_portability_contract_stdlib_v1::test_real_manifest_state_is_honest"], None),
    "GOBJECT": (3, ["LOT-1539dde4f5", "LOT-96f21de074", "LOT-31e8c9d47a"], ["test_application_model_discovery_v1::test_wsl_gobject_typelib_introspection_reads_gio_metadata_without_invocation"], None),
    "RELATIONS_DE_CONTROLE": (4, ["LOT-681701c80a"], [f"{CH}::test_proprietes_des_relations_sur_graphes_tires_au_hasard", f"{CH}::test_direction_boucle_et_cas_limites"], None)}


def lots() -> dict:
    d = {x["decision"]: x for x in _lire(DOSSIER / "DECISIONS_FONDATEUR.json")["decisions"]}
    avant = _lire(M5.DOSSIER / "LOTS_ET_DECISIONS.json")
    out = []
    for nom, (n, ids, preuves, reste) in LOTS.items():
        absents, ok = _tous(preuves)
        for i in ids:
            out.append({"lot": i, "sujet": nom, "decision_recue": d[n]["choix"], "modification_appliquee": bool(d[n]["fichiers"]) or "SANS_OBJET (divergence conservée)", "qualification_reussie": ok, "preuves": preuves, "preuves_absentes": absents, "precondition_fondatrice_restante": reste, "effectivement_cloture": ok and reste is None})
    clos = sum(x["effectivement_cloture"] for x in out)
    assert sorted(x["lot"] for x in out) == sorted(l for x in avant["decisions"] for l in x["lots"])
    return {"schema": "P1_FUNCTIONAL_01_LOTS_V1", "total": avant["total"], "clotures_avant": avant["clotures"], "clos_par_cette_campagne": clos, "clotures": avant["clotures"] + clos, "en_attente_du_fondateur": [x["lot"] for x in out if not x["effectivement_cloture"]], "techniquement_termines": all(x["qualification_reussie"] for x in out), "lots": out}


# ───────────── matrices ─────────────
_s = lambda *n: [f"{SV}::{x}" for x in n]  # noqa: E731
_c = lambda *n: [f"{CH}::{x}" for x in n]  # noqa: E731
FONCTIONS = {
    1: ("besoin.composer", "contrat rendu, non stocké seul", _c("test_besoins_refuses", "test_le_contrat_change_le_programme_et_les_cas_le_jugent")),
    2: ("besoin.composer, besoin.traduire", "sortie d'étape versionnée", _c("test_besoins_refuses", "test_sans_mandat_aucune_construction")),
    3: ("besoin.composer → outil.construire", "candidat gardé dans la mission", _c("test_mission_transversale", "test_le_contrat_change_le_programme_et_les_cas_le_jugent")),
    4: ("organisation.deposer / evoluer / lire / historique", "versions immuables, relues après redémarrage", _s("test_deux_organisations_ne_se_voient_jamais", "test_evolutions_refusees", "test_une_organisation_ne_depose_pas_les_donnees_d_une_autre")),
    5: ("droits du service + affectations de l'organisation", "inscriptions versionnées", _s("test_une_session_tombe_des_que_le_droit_change", "test_changement_de_mandat_pendant_la_mission")),
    6: ("mission.creer / modifier, délégations natives", "mission versionnée ; droit revérifié à chaque étape", _s("test_delegation_expiree_retire_le_droit", "test_changement_de_mandat_pendant_la_mission")),
    7: ("mission.avancer, plan.proposer / reviser / comparer", "étapes, durées et plans conservés", _s("test_l_ordre_les_conditions_et_les_renvois_sont_executes", "test_plan_sur_durees_mesurees_puis_revise_quand_une_ressource_change", "test_une_ressource_perdue_bloque_l_etape", "test_deux_pilotes_simultanes_n_executent_pas_deux_fois")),
    8: ("organisation.gouverner, outil.construire (avis Sigma)", "avis gardé dans la sortie d'étape", _c("test_mission_transversale")),
    9: ("outil.construire ; besoin.composer classe REPARER", "candidat et empreinte dans la mission", _c("test_reparation_trouvee_ambigue_absente_ou_inutile", "test_mission_transversale")),
    10: ("mandat d'étape borné à une heure", "non conservé, recréé à chaque étape", _c("test_sans_mandat_aucune_construction")),
    11: ("R8 et finalité C2 (scripts natifs)", "journal d'intention et reçus natifs", _c("test_finalite_negative_interrompue")),
    12: ("fonctions service … ; POST /api/p1/client/…", "même base pour les deux entrées", _s("test_api_authentifiee_isolee_et_parite_avec_la_cli", "test_api_contournements", "test_cli_service", "test_serveur_reel_redemarre_et_garde_les_demandes")),
    13: ("approbation.*, mission.suspendre / reprendre / recuperer", "demande en attente relue après arrêt brutal", _s("test_mission_arretee_puis_reprise_apres_redemarrage", "test_un_refus_empeche_la_suite_et_ne_se_contourne_pas", "test_interruption_puis_recuperation_sans_supposer_l_accord")),
    14: ("mission.lire, mission.historique", "résultats et arrêts motivés conservés", _s("test_une_etape_en_echec_arrete_la_suite") + _c("test_mission_transversale")),
    15: ("preuves.journal, preuves.verifier", "journal chaîné, objets immuables", _s("test_une_alteration_du_stockage_est_detectee"))}
CAPACITES = {
    "C04": _s("test_un_effet_reel_reste_a_la_porte_meme_approuve"), "C05": _c("test_finalite_negative_interrompue"), "C08": _s("test_identites_refusees", "test_une_meme_identite_dans_deux_organisations_ne_delegue_rien"), "C09": _s("test_delegation_expiree_retire_le_droit"),
    "C11": _s("test_deux_organisations_ne_se_voient_jamais") + _c("test_mission_longitudinale"), "C12": _s("test_une_session_tombe_des_que_le_droit_change"), "C13": _s("test_qui_ne_peut_pas_approuver"), "C14": _c("test_reparation_trouvee_ambigue_absente_ou_inutile"),
    "C18": _s("test_quotas_de_stockage_missions_sessions_executions", "test_le_quota_est_partage_et_survit_au_redemarrage"), "C19": _c("test_un_gain_obtenu_en_retirant_une_garantie_est_refuse", "test_processus_mesure_et_garantie_declaree"), "C23": _c("test_mission_transversale"), "C25": _c("test_besoins_refuses", "test_le_contrat_change_le_programme_et_les_cas_le_jugent")}
INCHANGEES = {"C22": "contenu des offres : décision du Fondateur", "C26": "témoin externe : préparé (F4), non exploité", "C27": "actes humains : non simulés"}


def matrice() -> dict:
    """La règle et les niveaux de METADATA-05 sont repris tels quels ; ce qui est ajouté est l'usage réel par le service, avec ses essais."""
    m = _lire(M5.DOSSIER / "MATRICE_15_27.json")
    def bloc(t):
        absents, ok = _tous(t)
        return {"essais": t, "reussis": ok, "absents": absents}
    for x in m["fonctions"]:
        e, p, t = FONCTIONS[x["id"]]
        x["service"] = {"point_d_entree": e, "persistance": p, **bloc(t)}
    for x in m["capacites"]:
        x["service"] = bloc(CAPACITES[x["id"]]) if x["id"] in CAPACITES else {"inchangee": INCHANGEES.get(x["id"], "niveau METADATA-05 repris, aucun essai nouveau")}
    return {**m, "schema": "P1_FUNCTIONAL_01_MATRIX_V1", "avant": m["bilan"], "fonctions_utilisables_par_le_service": sum(x["service"]["reussis"] for x in m["fonctions"]), "capacites_eprouvees_a_nouveau": sum(x["service"].get("reussis", False) for x in m["capacites"]), "integralement_qualifiees": 0, "autorisees": 0}


# ───────────── garanties et contrat ─────────────
GARANTIES = {
    "aucun effet sans autorisation native": _s("test_un_effet_reel_reste_a_la_porte_meme_approuve"), "une approbation humaine n'est pas une autorisation": _s("test_mission_arretee_puis_reprise_apres_redemarrage"),
    "un droit retiré ou expiré ne sert plus": _s("test_une_approbation_devenue_invalide_ne_sert_pas", "test_delegation_expiree_retire_le_droit", "test_changement_de_mandat_pendant_la_mission"), "demandeur et approbateur distincts": _s("test_demandeur_non_correspondance_expiration_et_avis"),
    "une IA n'approuve pas": _s("test_qui_ne_peut_pas_approuver"), "organisations isolées": _s("test_deux_organisations_ne_se_voient_jamais", "test_la_console_locale_n_expose_pas_les_donnees_des_clients"), "une preuve d'identité sert une fois": _s("test_identite_verifiee_puis_rejeu_refuse_meme_apres_redemarrage"),
    "quotas non contournables par les entrées connues": _s("test_le_quota_est_partage_et_survit_au_redemarrage", "test_api_contournements"), "historique immuable et vérifiable": _s("test_une_alteration_du_stockage_est_detectee"), "un accord interrompu est redemandé": _s("test_interruption_puis_recuperation_sans_supposer_l_accord"),
    "un gain ne retire ni fonction ni contrôle": _c("test_un_gain_obtenu_en_retirant_une_garantie_est_refuse"), "état incertain : bloqué, jamais deviné": _c("test_finalite_negative_interrompue")}


def garanties() -> dict:
    r = {}
    for g, t in GARANTIES.items():
        absents, ok = _tous(t)
        r[g] = {"contre_epreuves": t, "tenue": ok, "absents": absents}
    return r


SEIZE = {"constats de l'ancien état": (10, "le correctif change la valeur observée ; anciens constats relus depuis leurs dossiers, nouveaux reliés à leur décision (EVOLUTION_DES_CONSTATS.json)"),
         "incompatibilité historique R8/R12": (4, "connue avant METADATA, présente avant et après ; laissée visible"), "propres à la copie de laboratoire": (2, "clé éphémère et chemins par défaut ; ces deux essais réussissent dans le runtime réel")}


def contrat() -> dict:
    import obsidia_p1_client_service_v1 as S
    import obsidia_p1_service_store_v1 as ST
    import obsidia_p1_workflow_functions_v1 as WF
    return {"schema": "P1_REUNIFIED_RUNTIME_CONTRACT_V1", "organes": M5.contrats(), "entrees": {"cli": "fonctions service appeler <operation>", "api": "POST /api/p1/client/op/<operation>", "cœur": "obsidia_p1_client_service_v1.Service.appeler"},
            "operations": {k: {"droit": d, "requis": list(r), "facultatif": list(p)} for k, (_, d, r, p) in S.OPERATIONS.items()}, "fonctions_de_workflow": sorted(WF.FONCTIONS), "dependances": {"python": "bibliothèque standard ; FastAPI pour l'API", "wsl": "bac à sable de construction et d'exécution d'outils", "kx108": "lecture de la porte seulement"},
            "etats_persistants": {"p1c_objets": "organisation, mission, demande, plan, mesure, inscription, quotas ; versions immuables", "p1c_journal": "chaîné par organisation", "p1c_defis": "défis à usage unique", "p1c_usage": "compteurs de quotas", "p1c_confiance": "émetteur et révocations", "natif/": "missions, HOLD et décisions humaines natives", "sessions": "en mémoire : perdues au redémarrage, volontairement"},
            "quotas_par_defaut": ST.QUOTAS_DEFAUT, "erreurs": "refus nommé ; HTTP 400, 401, 403, 404, 409, 413 ou 429 ; CLI : code 2", "preconditions": ["organisation déposée", "acteur inscrit avec le droit requis", "identité de laboratoire vérifiée (API)"],
            "reprise": "mission.recuperer : jamais d'accord supposé, étape interrompue rejouée car sans effet", "autorite": S.AUTORITE, "limites": ["poste local, sans TLS ni hébergement", "émetteur d'identité de laboratoire", "mission.avancer est appelé : aucun ordonnanceur ne tourne en fond", "traducteur : trois classes de besoins structurés", "planification Resources : adoption définitive à confirmer par le Fondateur"]}


def construire() -> dict:
    return {"ETAT_DES_LOTS.json": lots(), "MATRICE_15_27.json": matrice(), "CONTRAT_DU_RUNTIME.json": contrat(), "GARANTIES.json": {"schema": "P1_FUNCTIONAL_01_GUARANTEES_V1", "garanties": garanties(), "seize_echecs_du_candidat_metadata05": {k: {"nombre": n, "lecture": t} for k, (n, t) in SEIZE.items()}, "constitution": M5.constitution()}}


def ecrire() -> dict:
    r = construire()
    for n, v in r.items():
        (DOSSIER / n).write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return r


def relever_essais(rapports: list[Path]) -> dict:
    """Condense des rapports JUnit. Un même essai relancé : le DERNIER rapport fait foi, l'ancien résultat est gardé dans `relances`."""
    import xml.etree.ElementTree as ET
    res, relances, durees = {}, {}, 0.0
    for f in rapports:
        for c in ET.parse(f).getroot().iter("testcase"):
            k = next((p for p in reversed(c.get("classname").split(".")) if p.startswith(("test_", "r8_"))), c.get("classname")) + "::" + c.get("name")
            v = "ECHEC" if c.find("failure") is not None or c.find("error") is not None else "IGNORE" if c.find("skipped") is not None else "REUSSI"
            if k in res and res[k] != v:
                relances[k] = [res[k], v]
            res[k] = v
            durees += float(c.get("time") or 0)
    b = {x: sum(v == x for v in res.values()) for x in ("REUSSI", "ECHEC", "IGNORE")}
    out = {"schema": "P1_FUNCTIONAL_01_TESTS_V1", "bilan": b, "relances": relances, "temps_cumule_s": round(durees), "resultats": dict(sorted(res.items()))}
    (DOSSIER / "ESSAIS.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    return out
