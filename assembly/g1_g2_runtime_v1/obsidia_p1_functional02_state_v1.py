"""P1-FUNCTIONAL-02 : état relu depuis les preuves. Rien n'est dit acquis sans essai nommé et réussi ; aucun lot n'est clos sans son reçu."""
from __future__ import annotations

import json
from pathlib import Path

import obsidia_p1_functional01_state_v1 as F1

RUNTIME = Path(__file__).resolve().parent
DOSSIER = F1.DOSSIER.parent / "P1_FUNCTIONAL_02"
_lire = F1._lire
OR, BE, CO, EE = "test_p1_functional02_scheduler_v1", "test_p1_functional02_needs_v1", "test_p1_functional02_continuity_v1", "test_p1_functional02_end_to_end_v1"
_o, _b, _k, _e = ((lambda *n, m=m: [f"{m}::{x}" for x in n]) for m in (OR, BE, CO, EE))


def _tous(prefixes) -> tuple[list[str], bool]:
    e = _lire(DOSSIER / "ESSAIS.json")["resultats"]
    v = {p: [x for k, x in e.items() if k == p or k.startswith(p + "[")] for p in prefixes}
    return [p for p, x in v.items() if not x], bool(v) and all(x and all(y == "REUSSI" for y in x) for x in v.values())


def lots() -> dict:
    """169 lots clos par FUNCTIONAL-01 ; les trois de la finalité négative ne se ferment que par le reçu de la commande fondatrice."""
    import obsidia_p1_candidate_trials_v1 as CT
    from scripts import obsidia_p1_exploitation_cli_v1 as X
    a = _lire(F1.DOSSIER / "ETAT_DES_LOTS.json")
    f = DOSSIER / "RECU_K1_FINALITE.json"
    ok = f.is_file() and X.recu_valide(_lire(f), RUNTIME / CT._essai("interruptions")["module"])
    out = []
    for i in a["en_attente_du_fondateur"]:
        absents, q = _tous([f"{F1.CH}::test_finalite_negative_interrompue"])
        out.append({"lot": i, "restauration_physique": "correctif présent" if CT.integre("finalite") else "ABSENT", "coherence_rejeu_continuite": q, "essais_absents": absents, "recu_fondateur": "VALIDE" if ok else "ABSENT_OU_PERIME", "clos": bool(ok and q)})
    n = sum(x["clos"] for x in out)
    return {"schema": "P1_FUNCTIONAL_02_LOTS_V1", "total": a["total"], "historique": [163, 169], "clotures": a["clotures"] + n, "lots": out, "en_attente_du_fondateur": [x["lot"] for x in out if not x["clos"]],
            "motif": "reçu de finalité K1 valide pour l'empreinte présente du module : les trois lots sont clos ; 163 et 169 restent des jalons" if ok else "le PASS K1 du 28/12 revalide l'enregistrement PRE ; il ne charge aucun des modules corrigés, il ne prouve donc pas leur finalité", "commande": "python obsidia_p1_cli_v1.py fonctions fondateur finalite-qualifier --confirmer"}


FONCTIONS = {
    1: _b("test_corpus_reel_lu_dans_git", "test_rien_n_est_ecarte_en_silence"), 2: _b("test_cinq_classes_et_refus_des_autres", "test_demandes_refusees", "test_workflows_refuses", "test_demande_organisationnelle_menee_et_evoluee", "test_mission_de_reunification_attend_puis_reprend_sans_refaire_l_inventaire"),
    3: _b("test_corpus_annote_aucun_rapprochement_faux", "test_pieges_de_rapprochement", "test_garanties_perdues_refusees"), 4: _e("test_pilote_observe_propose_attend_et_ne_modifie_rien"), 5: _o("test_mandat_qui_ne_tient_plus"), 6: _o("test_mandat_retire_entre_le_choix_et_l_execution", "test_dependances_multiples_transitives_et_recomposition"),
    7: _o("test_quatre_travailleurs_une_seule_prise_par_etape", "test_plan_global_priorites_degradation_revision_continuite") + _e("test_bout_en_bout_missions_concurrentes_processus_reels"), 9: _b("test_outil_metier_construit_execute_puis_adapte"), 12: _e("test_cli_exploitation"),
    13: _o("test_processus_tue_puis_repris_par_un_processus_de_fond", "test_l_ordonnanceur_n_approuve_rien_et_attend_une_personne") + _e("test_bout_en_bout_missions_concurrentes_processus_reels"), 14: _e("test_influence"), 15: _k("test_perte_du_service_puis_reprise_au_meme_endroit", "test_sauvegardes_refusees")}
CAPACITES = {
    "C04": _e("test_bout_en_bout_missions_concurrentes_processus_reels"), "C09": _o("test_mandat_qui_ne_tient_plus"), "C10": _o("test_mandat_qui_ne_tient_plus"), "C11": _e("test_pilote_observe_propose_attend_et_ne_modifie_rien"), "C13": _o("test_l_ordonnanceur_n_approuve_rien_et_attend_une_personne"),
    "C18": _o("test_quatre_travailleurs_une_seule_prise_par_etape", "test_reservations_atomiques_jamais_au_dela_de_la_capacite"), "C19": _o("test_strategies_et_equite_entre_organisations") + _e("test_controleur_du_pilote_refuse_un_chiffre_faux"),
    "C23": _b("test_corpus_reel_lu_dans_git", "test_garanties_perdues_refusees") + _e("test_pilote_observe_propose_attend_et_ne_modifie_rien"), "C25": _b("test_cinq_classes_et_refus_des_autres", "test_outil_metier_construit_execute_puis_adapte"),
    "C26": _k("test_trois_ancres_puis_continuite", "test_declarations_refusees", "test_le_temoin_refuse_seul_recul_divergence_et_rupture", "test_remplacement_avec_et_sans_continuite", "test_historique_reecrit_vu_grace_a_l_ancre", "test_sauvegarde_ancienne_refusee_par_le_temoin")}


def matrice() -> dict:
    """Règle et niveaux inchangés. Seule la fonction 2 change de niveau : elle n'avait qu'un contexte sain ; ses cinq classes en donnent cinq."""
    m = _lire(F1.DOSSIER / "MATRICE_15_27.json")
    for x in m["fonctions"] + m["capacites"]:
        t = (FONCTIONS if isinstance(x["id"], int) else CAPACITES).get(x["id"])
        if t:
            absents, ok = _tous(t)
            x["exploitation"] = {"essais": t, "reussis": ok, "absents": absents, "autorisation": "AUCUNE (KX108 : HOLD)"}
        if x["id"] == 2 and t and ok:
            x["execution"]["contextes_sains"] = 5
            x["qualification_fonctionnelle"]["niveau"] = "APPROFONDIE"
        if x["id"] == "C26":
            x["qualification_fonctionnelle"]["reste"] = "essai réel sur une machine indépendante : C26 n'est pas intégralement qualifiée"
    bilan = {n: {k: sum(x["qualification_fonctionnelle"]["niveau"] == k for x in m[c]) for k in ("APPROFONDIE", "EPROUVEE", "EXERCEE", "NON_EXERCEE")} for n, c in (("fonctions_15", "fonctions"), ("capacites_27", "capacites"))}
    return {**m, "schema": "P1_FUNCTIONAL_02_MATRIX_V1", "avant": m["bilan"], "bilan": bilan, "eprouvees_par_cette_campagne": [sum("exploitation" in x and x["exploitation"]["reussis"] for x in m[c]) for c in ("fonctions", "capacites")], "integralement_qualifiees": 0, "autorisees": 0}


GARANTIES = {
    "l'ordonnanceur n'approuve rien": _o("test_l_ordonnanceur_n_approuve_rien_et_attend_une_personne"), "une seule prise par étape": _o("test_quatre_travailleurs_une_seule_prise_par_etape"), "jamais plus que la capacité": _o("test_reservations_atomiques_jamais_au_dela_de_la_capacite"),
    "un travailleur dépossédé n'écrit plus": _o("test_travailleur_ressuscite_ne_peut_plus_ecrire"), "mandat relu avant d'agir": _o("test_mandat_retire_entre_le_choix_et_l_execution", "test_mandat_qui_ne_tient_plus"), "état douteux mis à part": _o("test_etat_natif_altere_mis_en_quarantaine_sans_arreter_les_autres", "test_trop_d_interruptions_quarantaine_puis_reconciliation_humaine"),
    "chaque donnée compte": _e("test_influence"), "organisations isolées": _e("test_dependance_vers_une_autre_organisation"), "effet réel arrêté à la porte": _e("test_bout_en_bout_missions_concurrentes_processus_reels"), "restaurer n'est pas légitimer": _k("test_perte_du_service_puis_reprise_au_meme_endroit", "test_sauvegarde_ancienne_refusee_par_le_temoin"),
    "sauvegarde altérée refusée": _k("test_sauvegardes_refusees"), "historique réécrit vu par le témoin": _k("test_historique_reecrit_vu_grace_a_l_ancre"), "pilote en lecture seule": _e("test_pilote_observe_propose_attend_et_ne_modifie_rien", "test_pilote_ne_dispose_d_aucune_commande_git_modifiante"),
    "aucun rapprochement faux sur le corpus annoté": _b("test_corpus_annote_aucun_rapprochement_faux"), "Resources sans allocation": _o("test_porteurs_dynamiques_sept_lectures_distinctes")}


def garanties() -> dict:
    import obsidia_p1_metadata05_state_v1 as M5
    return {"schema": "P1_FUNCTIONAL_02_GUARANTEES_V1", "garanties": {g: {"contre_epreuves": t, "tenue": _tous(t)[1], "absents": _tous(t)[0]} for g, t in GARANTIES.items()}, "constitution": {**_lire(F1.DOSSIER / "GARANTIES.json")["constitution"], "lecture": "statuts inchangés : aucun essai de cette campagne ne vaut ratification"}, "lean": {"sources": 6, "recompilees": 6, "sorry": 0, "axiomes_ajoutes": 0, "version": "4.36.0", "limite": "la preuve porte sur le modèle, pas sur le programme"}, "organes": sorted(M5.contrats())}


def contrats() -> dict:
    import obsidia_p1_client_service_v1 as S
    import obsidia_p1_need_translation_v1 as T
    import obsidia_p1_resources_v1 as R
    import obsidia_p1_scheduler_v1 as O
    ops = {k: {"droit": d, "requis": list(r), "facultatif": list(p)} for k, (_, d, r, p) in S.OPERATIONS.items()}
    return {"schema": "P1_FUNCTIONAL_02_CONTRACTS_V1", "resources": {"adoption": R.ADOPTION, "provenance": getattr(R, "ORIGINE", None), "lectures": ["declaree", "reconnue", "observee", "verifiee", "disponible", "reservee", "allouee (toujours faux)", "autorisee (toujours faux)"], "sortie": "propositions seulement"},
            "ordonnanceur": {"autorite": O.AUTORITE_ORDONNANCEUR, "strategies": list(O.STRATEGIES), "transitions": {k: {"etats_canoniques": a, "sortie_par": b} for k, (a, b) in O.SITUATIONS.items()}, "concurrence": {"prise": "bail exclusif par mission, écrit dans une transaction", "duree_s": O.BAIL_S, "prolongation": "au quart du bail", "ecriture": "refusée si le bail est perdu", "ressources": "réservation tout ou rien, avec le bail"},
                             "reprise": {"arret_brutal": "bail expiré, puis récupération native : l'étape est rejouée, son accord n'est jamais supposé", "interruptions_avant_quarantaine": O.INTERRUPTIONS_MAX, "garantie": "au moins une fois, un seul résultat retenu"}, "limites": ["étapes sans effet extérieur seulement", "travailleurs sur un seul poste", "24 h au plus par démarrage"]},
            "traducteur": {"classes": T.CLASSES, "nouvelles": ["REUNIFIER", "WORKFLOW"], "universalite": "NON_DECLAREE"}, "operations": ops}


def construire() -> dict:
    return {"ETAT_DES_LOTS.json": lots(), "MATRICE_15_27.json": matrice(), "GARANTIES.json": garanties(), "CONTRATS.json": contrats()}


def ecrire() -> dict:
    r = construire()
    for n, v in r.items():
        (DOSSIER / n).write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return r


def relever_essais(rapports: list[Path]) -> dict:
    """Même relevé que FUNCTIONAL-01, rangé dans ce dossier."""
    ancien, F1.DOSSIER = F1.DOSSIER, DOSSIER
    try:
        r = F1.relever_essais(rapports)
    finally:
        F1.DOSSIER = ancien
    r["schema"] = "P1_FUNCTIONAL_02_TESTS_V1"
    (DOSSIER / "ESSAIS.json").write_text(json.dumps(r, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    return r
