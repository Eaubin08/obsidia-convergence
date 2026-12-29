"""P1-RUNTIME-UNIFICATION-01 : état relu depuis les preuves. La règle des niveaux est celle de FUNCTIONAL-02, inchangée ; aucun niveau n'est relevé sans essai nommé et réussi."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import obsidia_p1_functional02_state_v1 as F2

RUNTIME = Path(__file__).resolve().parent
DOSSIER = F2.DOSSIER.parent / "P1_RUNTIME_UNIFICATION_01"
_lire = F2._lire
DO, PA = "test_p1_unification01_domains_v1", "test_p1_unification01_journeys_v1"
_d, _p = ((lambda *n, m=m: [f"{m}::{x}" for x in n]) for m in (DO, PA))

# modules apportés par EXPLOITATION : ce que le runtime commun en fait
ADOPTES = {"obsidia_udip_contract_v1.py": "contrat des opérations métiers, appelé par metier.operer", "obsidia_udip_packs_v1.py": "registre des domaines", "obsidia_udip_composition_v1.py": "algèbre des contraintes et contrat de graphe"}
DIAGNOSTICS = {n: "campagne conservée et rejouée ; n'est pas un moteur du runtime" for n in ("obsidia_udip_a04_a09_runner_v1.py", "obsidia_udip_b04_b09_runner_v1.py", "obsidia_p1_exploitation_05_v1.py", "obsidia_p1_exploitation_06_v1.py")}
RACCORDS = {"obsidia_p1_business_domains_v1.py": "sept étapes métiers du registre natif", "obsidia_p1_integrated_journeys_v1.py": "besoins et organisations de laboratoire"}
UNIQUES = {"persistance": "obsidia_p1_service_store_v1.py", "service, missions, workflows, accords": "obsidia_p1_client_service_v1.py", "ordonnancement": "obsidia_p1_scheduler_v1.py", "traduction (cinq classes)": "obsidia_p1_need_translation_v1.py", "fonctions des étapes": "obsidia_p1_workflow_functions_v1.py",
           "organisations, identités, mandats": "obsidia_p1_organization_campaign_v1.py", "ressources (consultatif)": "obsidia_p1_resource_holders_v1.py"}

FONCTIONS = {
    1: _d("test_lire_ce_qu_un_logiciel_a_exporte", "test_lectures_refusees"), 2: _d("test_cinq_classes_conservees_et_langue_du_metier", "test_besoins_metier_refuses_avant_toute_mission"), 3: _d("test_lire_ce_qu_un_logiciel_a_exporte", "test_unites_convertibles_mais_valeurs_contraires"), 4: _p("test_cinq_organisations_ensemble"),
    5: _d("test_operation_traduite_avec_le_mandat_natif", "test_operations_refusees") + _p("test_creation_refusee_sans_mandat_metier"), 6: _d("test_une_delegation_native_transmet_le_mandat_et_seulement_celui_la") + _p("test_mandat_metier_revoque_pendant_la_mission"), 7: _p("test_cinq_organisations_ensemble", "test_replanification_garde_l_independant_et_refait_le_dependant"),
    8: _d("test_sigma_eclaire_sans_decider"), 9: _p("test_cinq_organisations_ensemble", "test_reparation_confiee_au_service"), 10: _d("test_une_lacune_est_un_essai_manque"), 13: _p("test_interruption_puis_reprise_apres_redemarrage", "test_disponibilite_retiree_puis_rendue", "test_reparation_confiee_au_service"),
    14: _p("test_une_contrainte_non_tenue_mene_au_constat_pas_a_la_proposition"), 15: _p("test_cinq_organisations_ensemble", "test_interruption_puis_reprise_apres_redemarrage")}
CAPACITES = {
    "C02": _d("test_sigma_eclaire_sans_decider") + _p("test_creation_refusee_sans_mandat_metier"), "C06": _d("test_sigma_eclaire_sans_decider"), "C08": _d("test_operation_traduite_avec_le_mandat_natif", "test_operations_refusees"), "C09": _d("test_une_delegation_native_transmet_le_mandat_et_seulement_celui_la") + _p("test_mandat_metier_revoque_pendant_la_mission"),
    "C11": _p("test_cinq_organisations_ensemble"), "C12": _p("test_creation_refusee_sans_mandat_metier"), "C14": _p("test_reparation_confiee_au_service"), "C18": _p("test_ressource_metier_partagee_et_disponibilite_modifiee"), "C19": _d("test_contraintes_evaluees_et_composees"), "C23": _d("test_avancement_des_propositions") + _p("test_acquis_lus_dans_git_sans_rien_modifier"),
    "C25": _d("test_lire_ce_qu_un_logiciel_a_exporte", "test_domaine_fourni_par_une_organisation_sans_modifier_le_runtime")}
GARANTIES = {
    "un mandat métier vient du registre natif": _d("test_operations_refusees", "test_ablations") + _p("test_creation_refusee_sans_mandat_metier"), "une révocation arrête la suite, pas ce qui est fait": _p("test_mandat_metier_revoque_pendant_la_mission"), "une délégation ne transmet que ce que le délégant tient": _d("test_une_delegation_native_transmet_le_mandat_et_seulement_celui_la"),
    "un domaine du registre ne se remplace pas": _d("test_domaine_fourni_par_une_organisation_sans_modifier_le_runtime"), "les résultats intermédiaires sont consommés": _d("test_composition_qualifiee_sur_les_resultats_reels") + _p("test_replanification_garde_l_independant_et_refait_le_dependant"), "une satisfaction ne se déclare pas": _d("test_contrainte_declaree_satisfaite_ou_illisible", "test_contraintes_evaluees_et_composees"),
    "Sigma n'influence aucune décision": _d("test_sigma_eclaire_sans_decider"), "une proposition attend une personne": _p("test_cinq_organisations_ensemble", "test_creation_refusee_sans_mandat_metier"), "une ressource unique ne sert pas deux missions à la fois": _p("test_ressource_metier_partagee_et_disponibilite_modifiee"),
    "après une coupure, rien de fait n'est refait": _p("test_interruption_puis_reprise_apres_redemarrage"), "lecture de base sans écriture possible": _d("test_lectures_refusees"), "aucun second système": _d("test_aucun_second_systeme"), "chaque organe réunifié compte": _d("test_ablations") + _p("test_ablation_du_controle_des_mandats_par_le_service"),
    "le pilote lit sans rien modifier": _p("test_acquis_lus_dans_git_sans_rien_modifier"), "aucune décision prise pour le Fondateur": _p("test_decision_de_laboratoire_jamais_pour_le_fondateur")}


def _tous(prefixes) -> tuple[list[str], bool]:
    e = _lire(DOSSIER / "ESSAIS.json")["resultats"]
    v = {p: [x for k, x in e.items() if k == p or k.startswith(p + "[")] for p in prefixes}
    return [p for p, x in v.items() if not x], bool(v) and all(x and all(y == "REUSSI" for y in x) for x in v.values())


def matrice() -> dict:
    """Niveaux de FUNCTIONAL-02 conservés : cette campagne ajoute des essais, elle ne relève aucun niveau."""
    m = _lire(F2.DOSSIER / "MATRICE_15_27.json")
    for x in m["fonctions"] + m["capacites"]:
        t = (FONCTIONS if isinstance(x["id"], int) else CAPACITES).get(x["id"])
        if t:
            absents, ok = _tous(t)
            x["runtime_commun"] = {"essais": t, "reussis": ok, "absents": absents, "autorisation": "AUCUNE (KX108 : HOLD)"}
        else:
            x["runtime_commun"] = {"inchangee": "niveau FUNCTIONAL-02 repris, aucun essai propre à cette campagne"}
    return {**m, "schema": "P1_RUNTIME_UNIFICATION_01_MATRIX_V1", "avant": m["bilan"], "eprouvees_dans_le_runtime_commun": [sum(x["runtime_commun"].get("reussis", False) for x in m[c]) for c in ("fonctions", "capacites")], "integralement_qualifiees": 0, "autorisees": 0}


def garanties() -> dict:
    return {"schema": "P1_RUNTIME_UNIFICATION_01_GUARANTEES_V1", "garanties": {g: {"contre_epreuves": t, "tenue": _tous(t)[1], "absents": _tous(t)[0]} for g, t in GARANTIES.items()}, "constitution": _lire(F2.DOSSIER / "GARANTIES.json")["constitution"]}


def organes() -> dict:
    """Cartographie relue dans le code : qui importe qui, qui ouvre une base, qui lance un fil. Une base ou un fil hors des organes uniques se verrait ici."""
    fichiers = [*UNIQUES.values(), *ADOPTES, *RACCORDS, *DIAGNOSTICS, "obsidia_p1_business_workflow_v1.py", "obsidia_p1_process_optimization_v1.py", "obsidia_p1_internal_pilot_v1.py", "obsidia_p1_native_organs_v1.py", "obsidia_product_structural_router_v1.py"]
    out = {}
    for n in dict.fromkeys(fichiers):
        a = ast.parse((RUNTIME / n).read_text(encoding="utf-8"))
        imp = {x.name for i in ast.walk(a) if isinstance(i, ast.Import) for x in i.names} | {i.module for i in ast.walk(a) if isinstance(i, ast.ImportFrom) and i.module}
        bases = [ast.unparse(c.args[0]) if c.args else "" for c in ast.walk(a) if isinstance(c, ast.Call) and ast.unparse(c.func).endswith("sqlite3.connect")]
        out[n] = {"role": next((k for k, v in UNIQUES.items() if v == n), None) or ADOPTES.get(n) or RACCORDS.get(n) or DIAGNOSTICS.get(n) or "organe natif", "depend_de": sorted(x for x in imp if x.startswith("obsidia_")), "bases_ouvertes": bases, "fonctions": sum(isinstance(x, ast.FunctionDef) for x in a.body), "classes": [x.name for x in a.body if isinstance(x, ast.ClassDef)]}
    return {"schema": "P1_RUNTIME_UNIFICATION_01_ORGANS_V1", "organes_uniques": UNIQUES, "modules": out}


def contrats() -> dict:
    import obsidia_p1_business_domains_v1 as MD
    import obsidia_p1_client_service_v1 as S
    import obsidia_p1_need_translation_v1 as T
    import obsidia_udip_contract_v1 as U
    return {"schema": "P1_RUNTIME_UNIFICATION_01_CONTRACTS_V1", "classes_de_besoins": list(T.CLASSES), "operations_du_service": len(S.OPERATIONS), "operations_du_service_ajoutees": 0, "etapes_metiers": sorted(MD.FONCTIONS), "etapes_sous_accord_humain": list(S.SOUS_ACCORD), "domaines": MD.catalogue(), "invariants_udip": U.INVARIANTS,
            "mandat_metier": "affectation native active et datée portant `mandate_ref`, ou délégation native qui la transmet ; relu à la création, à l'exécution et après chaque changement d'organisation"}


def construire() -> dict:
    return {"MATRICE_15_27.json": matrice(), "GARANTIES.json": garanties(), "ORGANES.json": organes(), "CONTRATS.json": contrats()}


def ecrire() -> dict:
    r = json.loads(json.dumps(construire(), ensure_ascii=False))
    for n, v in r.items():
        (DOSSIER / n).write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return r


def relever_essais(rapports: list[Path]) -> dict:
    """Même relevé que FUNCTIONAL-01, rangé dans ce dossier."""
    ancien, F2.F1.DOSSIER = F2.F1.DOSSIER, DOSSIER
    try:
        r = F2.F1.relever_essais(rapports)
    finally:
        F2.F1.DOSSIER = ancien
    r["schema"] = "P1_RUNTIME_UNIFICATION_01_TESTS_V1"
    (DOSSIER / "ESSAIS.json").write_text(json.dumps(r, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    return r
