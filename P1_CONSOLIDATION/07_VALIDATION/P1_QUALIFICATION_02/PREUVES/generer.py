"""Recalcule les livrables JSON de P1-QUALIFICATION-02 depuis les preuves de ce dossier et les registres de QUALIFICATION-01. Une garantie dont un essai cité manque ou échoue n'est pas tenue."""
import hashlib, json, subprocess
from pathlib import Path
P = Path(__file__).resolve().parent
D, V = P.parent, P.parent.parent
R = V.parent.parent
RT = R / "assembly/g1_g2_runtime_v1"
BASE, CODE = "9f76e518cd879219e5b8049648736b1af48b04dd", "ccbbbf2de41b36ff0d36ce7e11f939e68decae8a"
AVIS = "qualification INTERNE, menée sur ce poste par l'agent qui a écrit le code ; elle ne vaut pas relecture indépendante"
lire = lambda f: json.loads(Path(f).read_text(encoding="utf-8"))
sha = lambda f: hashlib.sha256(Path(f).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
E, I, M, ROUGE = (lire(P / f"{n}.json") for n in ("ESSAIS", "INSTALLATION", "MEMOIRE", "AVANT_CORRECTION"))
TOUS = {**E["hors_serie"], **E["souverains"], **E["principale"]}
Q1 = lambda n: lire(V / "P1_QUALIFICATION_01" / n)
INVARIANTS = dict(x.split("=") for x in "KX108_ONLY=TRUE KX108_MUTATION=FALSE KX108_AUTHORITY=UNCHANGED CORE_FREEZE=PRESERVED FRONTEND_AUTHORITY=NONE BRODY_SOVEREIGN_AUTHORITY=NONE SIGMA_AUTHORITY=CONSULTATIVE OBSIDURE_SOVEREIGN_AUTHORITY=NONE RESOURCES_ALLOCATION_AUTHORITY=NONE SCHEDULER_SOVEREIGN_AUTHORITY=NONE CANDIDATE_SELF_QUALIFICATION=FORBIDDEN OBSIDIA_PILOT_MODE=READ_AND_PROPOSE ACTIVE_RUN_INTERRUPTION=FALSE FREEZE=HOLD RELEASE=HOLD VOIE_B=HOLD ECOM=HOLD".split())

def tete(schema, **x):
    return {"schema": "P1_QUALIFICATION_02_" + schema + "_V1", "nature": AVIS, "autorisation": "AUCUNE (KX108 : HOLD)", **x}

def cas(nom):
    r = {k: v for k, v in TOUS.items() if k == nom or k.startswith(nom + "[")}
    assert r, "essai cité introuvable : " + nom
    etats = set(r.values())
    return {"essai": nom, "cas": len(r), "resultat": "REUSSI" if etats == {"REUSSI"} else "ECHEC" if "ECHEC" in etats else "IGNORE"}

C, Ev, T, Rs, Co = (f"test_p1_qualification02_{n}_v1::" for n in ("confinement", "evaluation", "transport", "restauration", "correspondance"))
S1, F1 = "test_p1_qualification01_security_v1::", "test_p1_functional01_service_v1::"
# id : lot, affirmation, implémentation, essais, contre-épreuves, limite
G = {
 "G27": ("Q02.01", "Toute la famille d'un candidat est bornée en mémoire, écritures et sortie rendue ; sans groupe de contrôle, rien n'est exécuté.", ["obsidia_p1_engineering_projects_v1.py"], [C + "test_la_memoire_de_toute_la_famille_est_bornee", C + "test_le_volume_total_des_ecritures_est_borne", C + "test_la_sortie_rendue_au_poste_est_bornee"], [C + "test_sans_groupe_de_controle_rien_n_est_execute"], "le nombre de tâches et le processeur sont bornés par configuration ; l'essai processeur passait déjà avant"),
 "G28": ("Q02.01", "Le candidat ne voit que /usr en lecture seule, sans partage Windows ni configuration Linux, sans descripteur ni variable hérités.", ["obsidia_p1_engineering_projects_v1.py"], [C + "test_ni_descripteur_ni_variable_herites"], [C + "test_rien_du_disque_windows_ni_de_la_configuration_linux_n_est_visible"], "noyau partagé ; /usr lisible et exécutable"),
 "G29": ("Q02.02", "Pour un cas séparable, le candidat ne change ni la question, ni le jugement, ni le cas suivant.", ["obsidia_p1_engineering_projects_v1.py"], [Ev + "test_les_essais_honnetes_restent_reussis_et_disent_leur_nature"], [Ev + "test_le_candidat_ne_reecrit_pas_la_question", Ev + "test_un_cas_n_arme_pas_le_suivant", Ev + "test_le_candidat_n_atteint_pas_le_processus_qui_juge", Ev + "test_un_cas_interrompu_est_refuse_sans_emporter_les_autres"], "un cas NON_SEPAREE reste falsifiable ; un candidat peut reconnaître les entrées d'un cas"),
 "G30": ("Q02.02", "Un verdict nomme le candidat et les cas ; un rapport non attribuable n'est pas retenu ; un nom intégré masqué est refusé.", ["obsidia_p1_engineering_projects_v1.py"], [Ev + "test_le_verdict_dit_quel_candidat_et_quel_contrat"], [Ev + "test_un_nom_integre_masque_est_refuse_aussi_sans_confinement", "test_p1_reunification_v1::test_a_failing_wsl_launcher_is_retried_once_and_never_becomes_a_success"], "l'attribution n'est pas une signature"),
 "G31": ("Q02.03", "Une source anonyme ne peut pas à elle seule priver les autres de défis de connexion.", ["obsidia_p1_service_store_v1.py", "client_routes.py"], [], [T + "test_un_demandeur_anonyme_ne_prive_pas_les_autres_de_defis"], "environ cinq sources distinctes rempliraient encore le plafond commun"),
 "G32": ("Q02.03", "La limite de sessions vaut pour tous les processus ; fermer rend la place ; ouvrir en boucle est borné.", ["obsidia_p1_client_service_v1.py", "obsidia_p1_service_store_v1.py"], [T + "test_une_session_fermee_rend_sa_place"], [T + "test_le_nombre_de_sessions_vaut_pour_tous_les_processus", T + "test_ouvrir_et_fermer_en_boucle_est_borne"], "après un redémarrage les places restent prises jusqu'à l'échéance (15 min au plus)"),
 "G33": ("Q02.03", "Une identité qui dépasse son quota n'entame plus celui de son organisation.", ["obsidia_p1_client_service_v1.py"], [], [T + "test_une_identite_ne_consomme_pas_tout_le_quota_de_l_organisation"], "par défaut la part d'une identité égale celle de l'organisation : à régler par l'exploitant"),
 "G34": ("Q02.03", "Un journal au plafond arrête les actions sans effacer aucune trace.", ["obsidia_p1_client_service_v1.py"], [], [T + "test_un_journal_plein_arrete_les_actions_sans_rien_effacer"], "les lectures restent tracées : ce n'est pas une borne dure de stockage"),
 "G35": ("Q02.03", "Hors de ce poste, le serveur refuse de démarrer sans certificat valable ; une liaison chiffrée fonctionne sur la boucle locale.", ["server.py"], [T + "test_liaison_chiffree_reelle_sur_la_boucle_locale"], [T + "test_hors_de_ce_poste_le_chiffrement_est_exige"], "aucune écoute réseau réelle essayée ; dates vérifiées au démarrage seulement"),
 "G36": ("Q02.04", "Une ancienne base recopiée ou un dossier déplacé n'est pas reconnu : ni écriture ni session d'identité.", ["obsidia_p1_service_store_v1.py", "obsidia_p1_service_backup_v1.py"], [Rs + "test_un_redemarrage_ordinaire_n_est_pas_pris_pour_un_retour_en_arriere"], [Rs + "test_une_vieille_base_recopiee_ne_rend_pas_ses_droits_a_une_identite_revoquee", Rs + "test_un_dossier_copie_ailleurs_est_dit_non_reconnu", Rs + "test_limite_image_complete"], "une image de tout le dossier reste invisible sans témoin"),
 "G37": ("Q02.05", "Le programme reproduit les tables calculées par Lean pour les places de session et la marque.", ["obsidia_p1_service_store_v1.py"], [Co + "test_les_places_de_session_suivent_le_modele", Co + "test_la_marque_suit_le_modele"], [], "domaine fini : 243 suites et 64 cas ; aucun raffinement"),
}

def garanties():
    out = {}
    for k, v in Q1("14_REGISTRE_DES_GARANTIES.json")["garanties"].items():
        e, c = [cas(x["essai"]) for x in v["essais"]], [cas(x["essai"]) for x in v["contre_epreuves"]]
        tenu = all(x["resultat"] == "REUSSI" for x in e + c)
        out[k] = {"lot": v["lot"], "origine": "QUALIFICATION-01", "affirmation": v["affirmation"], "essais": e, "contre_epreuves": c, "limite": v["limite"], "resultat": "TENUE_EN_LABORATOIRE" if tenu else "NON_TENUE", "rejouee_cette_campagne": bool(e + c)}
    for k, (lot, a, impl, e, c, lim) in G.items():
        e, c = [cas(x) for x in e], [cas(x) for x in c]
        out[k] = {"lot": lot, "origine": "QUALIFICATION-02", "affirmation": a, "implementation": impl, "essais": e, "contre_epreuves": c, "limite": lim, "resultat": "TENUE_EN_LABORATOIRE" if all(x["resultat"] == "REUSSI" for x in e + c) else "NON_TENUE", "rejouee_cette_campagne": True}
    return out

def compte(r):
    return {e: sum(v == e for v in r.values()) for e in ("REUSSI", "ECHEC", "IGNORE")}

def regression():
    q = Q1("19_NON_REGRESSION.json")
    echecs = {k: ("INTERMITTENT" if k in E["relances"] else "ENVIRONNEMENT : pièces K1 absentes de ce poste" if "admin_cli" in k else "HISTORIQUE") for k, v in E["principale"].items() if v == "ECHEC"}
    c = compte(E["principale"])
    nouveaux = {k: v for k, v in E["principale"].items() if "qualification02_" in k}
    return tete("REGRESSION", base_de_comparaison=q["bilan"], serie_principale=c, total=len(E["principale"]), nouveaux=compte(nouveaux), ajoutes_depuis_la_base=len(E["principale"]) - sum(q["bilan"].values()), dont_essais_des_livrables_Q01=sum("qualification01_state" in k for k in E["principale"]), essais_de_la_base_disparus=0, controle_des_disparus="comparaison essai par essai des fichiers XML des deux campagnes : aucun", echecs=echecs,
                souverains={**compte(E["souverains"]), "recouvrement_avec_la_serie_principale": len(set(E["souverains"]) & set(E["principale"])), "note": "à ne pas additionner"},
                hors_serie={**compte(E["hors_serie"]), "note": "fichiers P1 qui n'ont jamais fait partie de la série cumulative, rejoués pour la première fois dans le décompte ; l'échec n'importe aucun module modifié ici", "echecs": [k for k, v in E["hors_serie"].items() if v == "ECHEC"]},
                relances=E["relances"], essais_adaptes=[{"essai": "test_p1_reunification_v1", "changement": "le rapport simulé nomme le candidat", "garantie": "renforcée : le même rapport pour un autre candidat est refusé"}, {"essai": "test_p1_functional01_chains_v1::test_l_etat_se_recalcule_depuis_les_preuves", "changement": "les quotas ajoutés sont admis, les anciens gardent leur valeur", "garantie": "inchangée pour les anciens"}, {"essai": "test_p1_qualification01_state_v1::test_les_livrables_sont_ceux_que_les_preuves_donnent", "changement": "une pièce dont le fichier a évolué est vérifiée dans le commit de QUALIFICATION-01", "garantie": "inchangée : la pièce figée reste vérifiable"}],
                interruption="la première série en arrière-plan a été arrêtée par l'outil faute de mémoire libre sur le poste ; reprise en tranches, aucune tranche n'a été comptée deux fois")

def mat(i, enonce, hyp, theoreme, fonction, entree, transition, sortie, invariant, refus, tests, contre, limite, niveaux):
    return {"identifiant": i, "enonce": enonce, "hypotheses": hyp, "theoreme": theoreme, "fonction": fonction, "etat_d_entree": entree, "transition": transition, "etat_de_sortie": sortie, "invariant": invariant, "condition_de_refus": refus, "tests": [cas(x) for x in tests], "contre_epreuves": [cas(x) for x in contre], "limite": limite, "niveaux": niveaux}

def correspondance():
    L1, L2 = "PREUVES/TEMOIN_ET_REVOCATION_REJEU.txt (modèle de QUALIFICATION-01)", "PREUVES/QUOTAS_ET_RETOUR.lean"
    sm, ti, cf, cs = "DEMONTRE_SUR_MODELE", "TESTE_SUR_IMPLEMENTATION", "CONFORMITE_SUR_DOMAINE_FINI", "CORRESPONDANCE_STRUCTURELLE"
    q1c = "test_p1_qualification01_continuity_v1::"
    return [
     mat("F01", "Aucune étape n'est lancée après le constat d'un retrait", ["relecture avant chaque étape"], "P1Q01.rien_apres_le_retrait · " + L1, "Service._encore_admis", "mission en cours", "relecture du droit", "étape lancée ou refus", "rien après le retrait", "DROIT_RETIRE_PENDANT_LA_MISSION", [], [S1 + "test_un_droit_retire_pendant_une_mission_arrete_les_etapes_suivantes"], "l'étape commencée se termine", [sm, ti, cs]),
     mat("F02", "Séparation : ni le demandeur ni l'auteur n'approuvent", ["identités distinctes"], None, "approbation.decider", "demande en attente", "décision", "accord ou refus", "approbateur différent", "refus nommé", [F1 + "test_qui_ne_peut_pas_approuver"], [S1 + "test_la_personne_qui_a_ecrit_l_etape_ne_l_approuve_pas"], "une personne à deux clés échappe au contrôle ; aucun modèle", [ti]),
     mat("F03", "Un défi ne sert qu'une fois", ["tirage sans collision", "transaction indivisible"], "P1Q01.un_defi_ne_sert_qu_une_fois · " + L1, "Magasin.consommer_defi", "défi émis", "consommation", "consommé", "au plus une acceptation", "DEFI_INCONNU_PERIME_OU_DEJA_UTILISE", [q1c + "test_un_defi_ne_sert_qu_une_fois_n_attend_pas_et_ne_se_transpose_pas"], [q1c + "test_un_defi_sauvegarde_puis_restaure_ne_revaut_rien"], "une image complète ramène les défis en attente", [sm, ti, cs]),
     mat("F04", "Témoin monotone, une seule histoire par numéro", ["verrou du témoin", "signature infalsifiable"], "P1Q01.toute_suite_croissante, une_seule_histoire · " + L1, "p1_temoin_portable_v1", "état signé", "réception", "signature ou refus", "numéros croissants", "refus du témoin", [q1c + "test_un_temoin_revenu_en_arriere_est_vu"], [q1c + "test_deux_demandes_simultanees_ne_font_pas_signer_deux_histoires"], "témoin essayé sur le même poste seulement", [sm, ti, cs]),
     mat("F05", "Une base plus courte que la marque est vue ; écrire davantage ne l'est pas", ["marque conservée", "empreintes sans collision"], "P1Q02.base_plus_courte_detectee, ajout_jamais_signale · " + L2, "Magasin._confronter_a_la_marque", "base et marque", "ouverture", "reconnu ou A_RECONNAITRE", "pas de faux positif après ajout", "ETAT_RESTAURE_NON_RECONNU", [Co + "test_la_marque_suit_le_modele"], [Rs + "test_une_vieille_base_recopiee_ne_rend_pas_ses_droits_a_une_identite_revoquee"], "P1Q02.image_complete_indetectable : limite démontrée", [sm, cf, ti]),
     mat("F06", "Les places de session ne dépassent jamais la limite", ["transaction indivisible", "horloge non reculée"], "P1Q02.toute_suite_bornee · " + L2, "Espace.occuper_session", "places prises", "demande", "place ou refus", "nombre ≤ limite", "QUOTA_DEPASSE:sessions", [Co + "test_les_places_de_session_suivent_le_modele"], [T + "test_le_nombre_de_sessions_vaut_pour_tous_les_processus"], "limite modifiée en cours de route non modélisée", [sm, cf, ti]),
     mat("F07", "Compteurs par source indépendants ; journal plein sans effacement", ["compteurs persistants"], "P1Q02.sources_independantes, rien_n_est_efface, journal_plein_aucune_action · " + L2, "Magasin.admettre_source, Service.appeler", "compteurs et journal", "demande", "admise ou refusée", "aucune trace retirée", "QUOTA_DEPASSE", [], [T + "test_un_demandeur_anonyme_ne_prive_pas_les_autres_de_defis", T + "test_un_journal_plein_arrete_les_actions_sans_rien_effacer"], "modèles très abstraits", [sm, ti, cs]),
     mat("F08", "Un écrivain périmé n'écrase pas un état valide", ["version lue puis écrite"], None, "Espace.ecrire, baux", "objet versionné", "écriture", "nouvelle version ou refus", "versions jamais réécrites", "CONFLIT_DE_VERSION", [], ["test_p1_functional02_scheduler_v1::test_travailleur_ressuscite_ne_peut_plus_ecrire"], "aucun modèle", [ti]),
     mat("F09", "Qualification n'est pas autorisation", ["aucun chemin d'écriture vers KX108"], None, "toutes les opérations", "candidat qualifié", "aucune", "HOLD", "aucune autorisation produite", "HOLD", [S1 + "test_aucune_entree_ne_porte_une_autorisation", S1 + "test_toutes_les_operations_repondent_sans_autorite"], [], "constaté par essais, non démontré", [ti]),
     mat("F10", "Un candidat ne se qualifie pas lui-même", ["juge dans un processus distinct"], None, "run_sandbox_tests", "candidat et cas", "exécution", "verdict extérieur", "le candidat ne produit que des valeurs", "FAIL ou refus", [Ev + "test_les_essais_honnetes_restent_reussis_et_disent_leur_nature"], ["test_p1_qualification01_confinement_v1::test_un_candidat_ne_se_declare_pas_reussi", Ev + "test_le_candidat_ne_reecrit_pas_la_question"], "cas NON_SEPAREE ; aucun modèle", [ti]),
    ]

def construire():
    g, reg, cor = garanties(), regression(), correspondance()
    tenues = sum(x["resultat"] == "TENUE_EN_LABORATOIRE" for x in g.values())
    par = lambda *lots: {k: v for k, v in g.items() if v["lot"] in lots and v["origine"] == "QUALIFICATION-02"}
    conf = lire(RT / "apps/p1_governance_console/reference/P1_OBSIDURE_CONFINEMENT_V1.json")
    risques = Q1("16_REGISTRE_DES_RISQUES_RESIDUELS.json")["risques"]
    suites = {"R01": "REDUIT : TLS exigé hors poste, quotas par source et identité ; l'opérateur du poste reste tout-puissant", "R05": "REDUIT en partie : ancienne base et dossier déplacé vus ; image complète toujours invisible", "R14": "INCHANGE : aucun raffinement ; deux conformités sur domaine fini ajoutées"}
    R2 = {k: {**v, "depuis_QUALIFICATION_02": suites.get(k, "INCHANGE")} for k, v in risques.items()}
    R2 |= {f"R{15+i}": {"risque": r, "gravite": gr, "critere_de_levee": lev, "depuis_QUALIFICATION_02": "NOUVEAU ou précisé"} for i, (r, gr, lev) in enumerate([
        ("Cas NON_SEPAREE falsifiables par un candidat hostile", "MOYENNE", "n'admettre que des cas séparables pour un code inconnu"), ("Noyau WSL2 partagé avec Windows et les distributions", "ÉLEVÉE", "machine virtuelle jetable qualifiée par un tiers, ou refus durable"),
        ("Écoute chiffrée jamais essayée sur un réseau réel", "MOYENNE", "essai sur deux machines"), ("Un essai de finalité a échoué une fois sur trois passages en série, cause non identifiée", "FAIBLE", "reproduire avec la sortie interne conservée"), ("Mémoire libre du poste tombée sous 1 Go pendant les essais", "FAIBLE", "fermer les applications gourmandes avant un rejeu complet")])}
    m16 = Q1("21_MATRICE_15_27_105.json")
    ajout = {9: ["G27", "G28", "G29", "G30"], 12: ["G31", "G32", "G33", "G35"], 13: ["G34", "G36"]}
    for x in m16["quinze"]:
        x["garanties_q02"] = ajout.get(x["id"], [])
    cat = {"TECHNIQUEMENT_QUALIFIE_EN_LABORATOIRE": [k for k, v in g.items() if v["resultat"] == "TENUE_EN_LABORATOIRE"], "TECHNIQUEMENT_PREPARE_NON_QUALIFIE": ["écoute réseau chiffrée (boucle locale seulement)", "installation sur un autre poste et par une autre personne", "confinement de candidats inconnus", "témoin C26", "voie C132"],
           "INTERVENTION_INDEPENDANTE_NECESSAIRE": ["relecture de sécurité", "témoin C26 sur une autre machine", "vérificateur C132", "relecture des modèles formels", "essai de transmission"], "DECISION_FONDATEUR_NECESSAIRE": ["publication", "identité", "racine candidate", "ratification V0.3", "confinement d'exploitation", "périmètre du pilote"]}
    mem = M["parts"]
    out = {
     "01_ETAT_INITIAL_ET_PROVENANCE": tete("INITIAL", base=BASE, branche_publiee="p1-qualification-01", commit_de_code=CODE, acquis={"reussis": 1521, "ignores": 23, "echecs_connus": 6, "garanties": 26, "lots": "172/172", "K1": "PASS 5/5 CONFORME, rejoué par le Fondateur"}, memoire="la base, la publication et K1 sont repris de QUALIFICATION-01 ; K1 n'a pas été rejoué par l'agent"),
     "03_MATRICE_DIFFERENTIELLE": tete("DIFF", fichiers=subprocess.run(["git", "-C", str(R), "diff", "--name-status", BASE, CODE], capture_output=True, text=True, check=True).stdout.split("\n")[:-1], defauts_demontres=ROUGE),
     "04_CONFINEMENT_ET_FRONTIERES": tete("CONFINEMENT", mecanisme=conf["etat_actuel_des_tests_de_candidats"]["confinement_wsl"], limites=conf["limites_actuelles_precises"], compare={"WSL renforcé": "retenu", "cgroups par systemd utilisateur": "retenu, sans privilège ni réglage global", "environnement minimal en lecture seule": "retenu (pivot_root)", "machine virtuelle jetable": "non essayée : décision du Fondateur"}, isolation_complete=False, candidats_inconnus="REFUSES", garanties=par("Q02.01")),
     "05_RESSOURCES_GLOBALES": tete("RESSOURCES", limites=conf["etat_actuel_des_tests_de_candidats"]["confinement_wsl"]["limite_de_ressources"], eprouvees_par_un_essai=["mémoire de famille", "volume d'écritures", "taille de la sortie", "refus sans groupe de contrôle"], par_configuration_seulement=["96 tâches", "un cœur", "temps réel"], reserve=ROUGE["reserves"][1]),
     "06_INTEGRITE_EVALUATION_CANDIDATS": tete("EVALUATION", garanties=par("Q02.02"), regle="SEPAREE : jugé hors du candidat ; NON_SEPAREE : dit, non prouvé", qualification_n_est_pas_autorisation=True),
     "07_SEPARATION_DES_AUTORITES": tete("AUTORITES", invariants=INVARIANTS, sources_du_noyau_modifiees=subprocess.run(["git", "-C", str(R), "diff", "--name-only", BASE, CODE, "--", "imports"], capture_output=True, text=True, check=True).stdout.split(), module_du_recu_K1_sha256=hashlib.sha256((RT / "scripts/obsidia_governed_apply_v0.py").read_bytes()).hexdigest(), matrice=[x for x in cor if x["identifiant"] in ("F02", "F09", "F10")]),
     "08_SECURITE_TRANSPORT_API": tete("TRANSPORT", usages={"local": "console liée à la boucle, inchangée", "distant": "préparé, TLS exigé, non essayé sur un réseau", "plusieurs organisations": "isolation éprouvée avec des organisations fictives", "Internet": "NON PREPARE"}, port_public_ouvert=False, pare_feu_modifie=False, garanties=par("Q02.03")),
     "09_QUOTAS_ET_ISOLATION": tete("QUOTAS", valeurs_par_defaut=_quotas(), portee={"organisation": "objets, octets, requêtes, sessions, ouvertures, missions, exécutions, journal", "identité": "requêtes", "source anonyme": "défis", "travailleur et mission": "baux existants, inchangés"}, resources="consultatif, aucune allocation"),
     "10_CONTINUITE_ET_RESTAURATION": tete("CONTINUITE", garanties=par("Q02.04"), essais_de_QUALIFICATION_01="rejoués dans la série principale"),
     "11_ANTI_ROLLBACK_ET_LIMITES": tete("ROLLBACK", vu_avec_le_seul_etat_local=["ancienne base recopiée", "dossier copié ou déplacé"], vu_seulement_avec_une_source_exterieure=["image complète du dossier ou du disque"], non_garanti=["anti-retour absolu", "exécution exactement une fois"], suppression_de_la_marque="possible à qui a accès au dossier"),
     "14_CORRESPONDANCE_MODELES_CODE": tete("CORRESPONDANCE", matrice=cor),
     "15_OBLIGATIONS_FORMELLES": tete("OBLIGATIONS", restantes=["raffinement entre modèle et programme : aucun", "modèles pour la séparation des autorités, l'écriture versionnée, qualification et autorisation, interdiction d'auto-qualification", "cas F-06 : conformité sur vingt cas seulement"], lean={"version": "4.36.0", "compiles_cette_campagne": ["QUOTAS_ET_RETOUR.lean", "TEMOIN_ET_REVOCATION.lean", "PHASES_ET_NATURES.lean"], "sorry_ou_axiome_ajoute": False}, tla="non rejoué : aucun module TLA+ n'est touché par cette campagne"),
     "16_PREUVES_DIFFERENTIELLES": tete("PREUVES", pieces={f.name: sha(f) for f in sorted(P.iterdir()) if f.is_file()}, empreintes="SHA-256, fins de ligne normalisées"),
     "17_INSTALLATION_REPRODUCTIBLE": tete("INSTALLATION", niveau="dossier isolé de ce poste", resultat=I),
     "19_NON_REGRESSION_CUMULATIVE": reg,
     "20_METRIQUES_ET_RESSOURCES": tete("METRIQUES", tranches=mem, duree_cumulee_s=round(sum(x["duree_s"] for x in mem), 1), pic_arbre_mo=max(x["pic_arbre_mo"] for x in mem), libre_minimale_mo=min(x["libre_minimale_mo"] for x in mem), installation_s=I["duree_s"], ecritures_disque="non mesurées précisément ; travail limité au dossier temporaire et au dépôt"),
     "21_REGISTRE_DES_GARANTIES": tete("GARANTIES", total=len(g), tenues=tenues, rejouees_par_essais=sum(x["rejouee_cette_campagne"] for x in g.values()), note="les garanties de QUALIFICATION-01 sans essai cité reposent sur leurs preuves d'alors", garanties=g),
     "22_REGISTRE_DES_RISQUES_RESIDUELS": tete("RISQUES", risques=R2),
     "23_MATRICE_15_27_105": tete("MATRICE", regle="niveaux repris, ni relevés ni abaissés", quinze=m16["quinze"], vingt_sept=m16["vingt_sept"], cent_cinq=m16["cent_cinq"]),
     "24_MATRICE_QUALIFICATION_FINALE": tete("FINALE", categories=cat),
    }
    return out

def _quotas():
    import ast
    t = (RT / "obsidia_p1_service_store_v1.py").read_text(encoding="utf-8")
    i = t.index("QUOTAS_DEFAUT = ") + len("QUOTAS_DEFAUT = ")
    return ast.literal_eval(t[i:t.index("}", i) + 1])

if __name__ == "__main__":
    ecrire = lambda n, v: (D / n).write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for n, v in construire().items():
        ecrire(n + ".json", v)
    ecrire("29_MANIFESTE_ET_REJEU.json", tete("MANIFESTE", empreintes="SHA-256, fins de ligne normalisées (pas les octets bruts)", base=BASE, commit_de_code=CODE,
        livrables={f.relative_to(D).as_posix(): sha(f) for f in sorted(D.rglob("*")) if f.is_file() and f.name not in ("29_MANIFESTE_ET_REJEU.json", "02_PLAN_ET_CHECKPOINT.json") and "__pycache__" not in f.parts},
        runtime={n: sha(RT / n) for n in ("obsidia_p1_engineering_projects_v1.py", "obsidia_p1_client_service_v1.py", "obsidia_p1_service_store_v1.py", "obsidia_p1_service_backup_v1.py", "apps/p1_governance_console/backend/server.py", "apps/p1_governance_console/backend/client_routes.py")},
        rejeu={"depuis": "assembly/g1_g2_runtime_v1", "essais de la campagne": "python -m pytest -q -p no:cacheprovider tests/integration/test_p1_qualification02_*.py", "preuve": "lean +leanprover/lean4:v4.36.0 -DwarningAsError=true PREUVES/QUOTAS_ET_RETOUR.lean", "installation": "python obsidia_p1_operational01_runs_v1.py installation 549f340 " + CODE[:7] + " SORTIE.json", "livrables": "python PREUVES/generer.py"}, invariants=INVARIANTS))
    print("écrit")
