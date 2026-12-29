# Dossier contradictoire

Chaque garantie est écrite pour pouvoir être démentie. Tout a été éprouvé par l'agent qui a écrit le code : **aucune relecture indépendante n'a eu lieu**, et aucune ligne n'autorise une action réelle. KX108 répond HOLD.

Pour contester une garantie : rejouer ses contre-épreuves, puis en écrire une nouvelle qui la fait échouer. Les pièces `P01` à `P28` sont décrites, avec leur empreinte, dans `15_REGISTRE_DES_PREUVES.json`.

| Terme | Sens ici |
|---|---|
| historique | acquise avant cette campagne, non rejouée ici |
| cumulative | acquise avant et rejouée ici |
| differentielle | éprouvée ici parce que le code a changé |
| interne | menée par l'agent qui a écrit le code |
| independante | menée par un tiers |
| formelle | théorème sur un modèle |
| autorisation | décision de KX108 pour une opération réelle |

## Q01 — Sécurité

### G01

**Une session ne s'ouvre qu'avec la preuve de possession d'une clé inscrite ; une preuve ne sert qu'une fois, même après un redémarrage.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_client_service_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_identite_verifiee_puis_rejeu_refuse_meme_apres_redemarrage` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_functional01_service_v1::test_identites_refusees` : REUSSI (11 cas)
  - `test_p1_qualification01_security_v1::test_le_serveur_ne_dit_pas_a_un_inconnu_qui_est_revoque` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01, P03
- Hypothèses : la clé privée reste chez son titulaire ; Ed25519 et SHA-256 tiennent
- Avant correction : un inconnu distinguait une identité révoquée d'une identité refusée
- Limite : HTTP local sans TLS ; aucune identité civile
- Risque résiduel R01 (moyenne) : Service local sans TLS, opérateur du poste tout-puissant, plafond de défis commun
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G02

**Un droit, une inscription ou une identité retirés pendant une mission empêchent toute étape suivante.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle, formelle
- Source et implémentation : `obsidia_p1_client_service_v1.py`, `obsidia_p1_service_store_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_une_session_tombe_des_que_le_droit_change` : REUSSI (1 cas)
  - `test_p1_functional01_service_v1::test_delegation_expiree_retire_le_droit` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_security_v1::test_un_droit_retire_pendant_une_mission_arrete_les_etapes_suivantes` : REUSSI (3 cas)
- Preuve formelle : modèle : rien_apres_le_retrait
- Pièces : P01, P03, P05
- Hypothèses : l'étape déjà commencée se termine
- Avant correction : la mission continuait jusqu'à 40 étapes
- Limite : le contrôle a lieu entre deux étapes, pas au milieu d'une étape
- Risque résiduel R02 (faible) : Une étape longue déjà lancée va à son terme après un retrait
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G03

**L'accord d'une personne révoquée ne sert plus, et l'auteur d'une étape ne peut pas l'approuver.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_client_service_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_qui_ne_peut_pas_approuver` : REUSSI (3 cas)
  - `test_p1_functional01_service_v1::test_demandeur_non_correspondance_expiration_et_avis` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_security_v1::test_l_accord_d_une_personne_revoquee_ne_sert_plus` : REUSSI (1 cas)
  - `test_p1_qualification01_security_v1::test_la_personne_qui_a_ecrit_l_etape_ne_l_approuve_pas` : REUSSI (1 cas)
  - `test_p1_qualification01_security_v1::test_l_auteur_du_workflow_modifie_est_retenu` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01, P03
- Hypothèses : une personne n'a qu'une identité inscrite
- Avant correction : l'accord restait utilisable ; l'auteur pouvait s'approuver
- Limite : deux clés tenues par une même personne passent pour deux personnes
- Risque résiduel R03 (moyenne) : Une personne tenant deux clés s'approuve elle-même
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G04

**Une entrée que P1 ne sait pas représenter est refusée avant tout effet, et le refus est tracé.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_client_service_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_api_contournements` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_security_v1::test_une_entree_non_representable_est_refusee_avant_tout_effet_et_tracee` : REUSSI (5 cas)
- Preuve formelle : aucune
- Pièces : P01, P03
- Hypothèses : aucune particulière
- Avant correction : effet sans trace, ou erreur 500
- Limite : cas essayés : cinq familles d'entrées
- Risque résiduel R04 (faible) : Familles d'entrées non essayées
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G05

**Une organisation ne voit ni ne modifie les données d'une autre.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative
- Source et implémentation : `obsidia_p1_client_service_v1.py`, `obsidia_p1_service_store_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_deux_organisations_ne_se_voient_jamais` : REUSSI (1 cas)
  - `test_p1_functional01_service_v1::test_une_organisation_ne_depose_pas_les_donnees_d_une_autre` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_functional01_service_v1::test_une_meme_identite_dans_deux_organisations_ne_delegue_rien` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01
- Hypothèses : le compte Windows de l'opérateur n'est pas compromis
- Limite : base commune : l'opérateur du poste voit tout ; plafond de défis commun à tous
- Risque résiduel R01 (moyenne) : Service local sans TLS, opérateur du poste tout-puissant, plafond de défis commun
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G06

**La console locale refuse les requêtes venant d'un site tiers.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `apps/p1_governance_console/backend/client_routes.py`, `apps/p1_governance_console/backend/server.py`
- Essais :
  - `test_p1_functional01_service_v1::test_hors_du_poste_la_console_non_authentifiee_est_refusee` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_security_v1::test_la_console_locale_refuse_un_site_tiers` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01, P03
- Hypothèses : navigateur respectant Host et Origin
- Avant correction : aucun contrôle d'origine
- Limite : tout programme du poste peut encore appeler la console locale
- Risque résiduel R01 (moyenne) : Service local sans TLS, opérateur du poste tout-puissant, plafond de défis commun
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G07

**L'ordonnanceur n'approuve rien et n'agit plus sous l'identité d'un responsable révoqué.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_scheduler_v1.py`
- Essais :
  - `test_p1_functional02_scheduler_v1::test_l_ordonnanceur_n_approuve_rien_et_attend_une_personne` : REUSSI (1 cas)
  - `test_p1_functional02_scheduler_v1::test_mandat_retire_entre_le_choix_et_l_execution` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_security_v1::test_l_ordonnanceur_s_arrete_quand_l_identite_du_responsable_est_revoquee` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01, P03
- Hypothèses : aucune particulière
- Avant correction : l'ordonnanceur continuait
- Limite : aucune au-delà de G02
- Risque résiduel R02 (faible) : Une étape longue déjà lancée va à son terme après un retrait
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

**Ce qui manque.** Aucun relecteur extérieur. Action : faire suivre le protocole Q01 du document 17. Qui : une personne compétente en sécurité, extérieure au projet. Résolu quand : rapport daté et signé par cette personne, constats traités.

## Q02 — C26, anti-retour-arrière

### G08

**Un témoin refuse seul un recul, une divergence ou une rupture d'historique.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle, formelle
- Source et implémentation : `p1_temoin_portable_v1.py`, `obsidia_p1_witness_registry_v1.py`
- Essais :
  - `test_p1_functional02_continuity_v1::test_trois_ancres_puis_continuite` : REUSSI (1 cas)
  - `test_p1_functional02_continuity_v1::test_le_temoin_refuse_seul_recul_divergence_et_rupture` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_continuity_v1::test_deux_demandes_simultanees_ne_font_pas_signer_deux_histoires` : REUSSI (1 cas)
  - `test_p1_qualification01_continuity_v1::test_ecriture_du_temoin_interrompue` : REUSSI (1 cas)
- Preuve formelle : modèle : une_seule_histoire, toute_suite_croissante
- Pièces : P01, P03, P05
- Hypothèses : la clé privée reste chez son titulaire ; Ed25519 et SHA-256 tiennent ; l'état du témoin n'est pas restauré avec celui de P1
- Avant correction : trois histoires signées sous le même numéro
- Limite : les essais font tourner le témoin sur ce poste : aucune indépendance
- Risque résiduel R05 (élevée) : Aucun témoin indépendant : une restauration de tout le poste resterait invisible
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G09

**Une ancienne réponse du témoin, rejouée, ne prouve plus la fraîcheur.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle, formelle
- Source et implémentation : `obsidia_p1_witness_registry_v1.py`, `p1_temoin_portable_v1.py`, `obsidia_p1_service_backup_v1.py`
- Essais :
  - `test_p1_functional02_continuity_v1::test_sauvegarde_ancienne_refusee_par_le_temoin` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_continuity_v1::test_une_vieille_declaration_rejouee_ne_legitime_pas_une_restauration_ancienne` : REUSSI (1 cas)
  - `test_p1_qualification01_continuity_v1::test_un_defi_sauvegarde_puis_restaure_ne_revaut_rien` : REUSSI (1 cas)
  - `test_p1_qualification01_continuity_v1::test_un_defi_ne_sert_qu_une_fois_n_attend_pas_et_ne_se_transpose_pas` : REUSSI (1 cas)
  - `test_p1_qualification01_continuity_v1::test_un_temoin_revenu_en_arriere_est_vu` : REUSSI (1 cas)
- Preuve formelle : modèle : un_defi_ne_sert_qu_une_fois
- Pièces : P01, P03, P05
- Hypothèses : la clé privée reste chez son titulaire ; Ed25519 et SHA-256 tiennent
- Avant correction : une vieille déclaration légitimait une vieille sauvegarde
- Limite : une copie brute du dossier, faite hors de la commande `restaurer`, ramène ses défis en attente : en demander un neuf
- Risque résiduel R05 (élevée) : Aucun témoin indépendant : une restauration de tout le poste resterait invisible
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G10

**Un témoin se remplace, se révoque ou manque sans réactiver une autorité ni bloquer P1 en silence.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_witness_registry_v1.py`, `obsidia_p1_service_backup_v1.py`
- Essais :
  - `test_p1_functional02_continuity_v1::test_remplacement_avec_et_sans_continuite` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_continuity_v1::test_temoin_revoque_ou_muet_puis_restauration` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01, P03
- Hypothèses : aucune particulière
- Avant correction : l'écart n'était pas écrit
- Limite : passer outre un témoin reste possible à l'opérateur, et reste écrit
- Risque résiduel R05 (élevée) : Aucun témoin indépendant : une restauration de tout le poste resterait invisible
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

**Ce qui manque.** Aucun témoin hors de ce poste. Action : suivre le document 18. Qui : une machine indépendante et la personne qui la tient. Résolu quand : une restauration ancienne du poste entier est refusée grâce à une réponse venue de l'autre machine.

## Q03 — C132, attestation indépendante

### G11

**Une attestation C132 est liée à sa demande, à son ancre C675 et à son registre ; absente ou non reconnue alors qu'elle est exigée, la réponse est HOLD.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative
- Source et implémentation : `scripts/obsidia_constitutional_jurisdiction_v1.py`, `scripts/obsidia_governed_apply_v0.py`
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - aucun essai propre ; voir les pièces
- Preuve formelle : aucune
- Pièces : P02, P15, P16, P17
- Hypothèses : la clé privée reste chez son titulaire ; Ed25519 et SHA-256 tiennent
- Limite : aucune mesure indépendante reçue ; aucun vérificateur reconnu ; aucun ALLOW obtenu
- Risque résiduel R06 (élevée) : Aucune attestation C132 indépendante
- Rejeu : voir PREUVES/ESSAIS_SOUVERAINS.json, liste des fichiers

**Ce qui manque.** Aucune mesure attestée par un tiers reconnu. Action : choisir puis reconnaître un vérificateur, recevoir une mesure authentique. Qui : un vérificateur C132 tiers et le Fondateur. Résolu quand : une attestation authentique franchit toutes les vérifications natives, sans précondition retirée.

## Q04 — Identité fondatrice

### G12

**Le module couvert par le reçu K1 est inchangé, octet pour octet.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative
- Source et implémentation : `scripts/obsidia_governed_apply_v0.py`
- Essais :
  - `test_p1_functional02_end_to_end_v1::test_recu_de_finalite_perime_des_que_le_module_change` : REUSSI (1 cas)
- Contre-épreuves :
  - aucun essai propre ; voir les pièces
- Preuve formelle : aucune
- Pièces : P10
- Hypothèses : aucune particulière
- Limite : le reçu est local et non signé ; le rejeu du 29/12/2026 est déclaré par le Fondateur, non observé ici
- Risque résiduel R07 (faible) : Rejeu de K1 non constaté sur ce poste par l'agent
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G13

**Un mandat C655, son ancrage C675 et sa résolution C875 suivent révocation, expiration et changement.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative
- Source et implémentation : `scripts/obsidia_constitutional_jurisdiction_v1.py`
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - aucun essai propre ; voir les pièces
- Preuve formelle : aucune
- Pièces : P02, P19, P20
- Hypothèses : la clé privée reste chez son titulaire ; Ed25519 et SHA-256 tiennent
- Limite : registrar candidat : aucune autorité reconnue
- Risque résiduel R08 (élevée) : Autorités, identité civile et Constitution non reconnues
- Rejeu : voir PREUVES/ESSAIS_SOUVERAINS.json, liste des fichiers

### G14

**Posséder une clé n'ouvre aucune autorité souveraine.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_client_service_v1.py`
- Essais :
  - `test_p1_operational01_operation_v1::test_identite_declaree_authentifiee_et_autorite_ne_se_confondent_pas` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_security_v1::test_aucune_entree_ne_porte_une_autorisation` : REUSSI (7 cas)
- Preuve formelle : aucune
- Pièces : P01, P18, P27
- Hypothèses : aucune particulière
- Limite : identité civile et reconnaissance fondatrice non établies
- Risque résiduel R08 (élevée) : Autorités, identité civile et Constitution non reconnues
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

**Ce qui manque.** Identité civile et racine non reconnues. Action : décider des questions 4 à 6 du document 24. Qui : le Fondateur, un émetteur d'identité. Résolu quand : acte personnel de reconnaissance conservé avec sa preuve.

## Q05 — Confinement

### G15

**Un candidat exécuté n'atteint ni les disques Windows, ni l'hôte, ni le réseau.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, differentielle
- Source et implémentation : `obsidia_p1_engineering_projects_v1.py`
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - `test_p1_qualification01_confinement_v1::test_le_masque_des_disques_ne_se_retire_pas` : REUSSI (1 cas)
  - `test_p1_qualification01_confinement_v1::test_reseau_canal_vers_l_hote_et_environnement` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01, P04, P22
- Hypothèses : le noyau Linux de WSL n'a pas de faille exploitable
- Avant correction : C:\ atteint en écriture et programme Windows lancé
- Limite : noyau partagé avec les autres distributions ; fichiers Linux lisibles
- Risque résiduel R09 (moyenne) : Faille du noyau WSL, ou appel système dangereux absent de la liste de refus
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G16

**Le temps, la mémoire par processus, le nombre de processus et la taille des fichiers sont imposés par le système, et rien ne survit au bac.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, differentielle
- Source et implémentation : `obsidia_p1_engineering_projects_v1.py`
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - `test_p1_qualification01_confinement_v1::test_ressources_bornees` : REUSSI (1 cas)
  - `test_p1_qualification01_confinement_v1::test_un_candidat_qui_dort_est_arrete_et_ne_laisse_aucun_processus` : REUSSI (1 cas)
  - `test_p1_qualification01_confinement_v1::test_aucune_ecriture_ne_reste_et_peu_d_endroits_en_acceptent` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01
- Hypothèses : aucune particulière
- Limite : mémoire totale du bac non bornée : 64 processus de 1 Go au plus chacun
- Risque résiduel R10 (moyenne) : Pression mémoire causée par un candidat à plusieurs processus
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G17

**Un candidat ne peut pas se déclarer réussi.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_engineering_projects_v1.py`
- Essais :
  - `test_p1_qualification01_confinement_v1::test_le_jugement_deplace_hors_du_bac_garde_sa_rigueur` : REUSSI (6 cas)
- Contre-épreuves :
  - `test_p1_qualification01_confinement_v1::test_un_candidat_ne_se_declare_pas_reussi` : REUSSI (6 cas)
  - `test_p1_qualification01_confinement_v1::test_le_candidat_ne_voit_pas_la_reponse_attendue` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01, P04
- Hypothèses : aucune particulière
- Avant correction : ALL_PASS obtenu par un candidat faux
- Limite : un candidat hostile peut toujours rendre une valeur juste sans la calculer
- Risque résiduel R11 (faible) : Un candidat devine les réponses attendues
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

**Ce qui manque.** Confinement partiel, noyau partagé. Action : choisir un confinement complet, puis le faire relire. Qui : le Fondateur, puis un relecteur extérieur. Résolu quand : les dix-huit essais et ceux du relecteur passent dans le confinement choisi.

## Q06 — Continuité et résilience

### G18

**Après un arrêt brutal, la mission reprend sans supposer d'accord, et un seul résultat est retenu par étape.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_client_service_v1.py`, `obsidia_p1_scheduler_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_interruption_puis_recuperation_sans_supposer_l_accord` : REUSSI (3 cas)
  - `test_p1_functional02_scheduler_v1::test_processus_tue_puis_repris_par_un_processus_de_fond` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_continuity_v1::test_reprises_concurrentes_apres_un_arret_brutal` : REUSSI (1 cas)
  - `test_p1_functional02_scheduler_v1::test_travailleur_ressuscite_ne_peut_plus_ecrire` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01
- Hypothèses : aucune particulière
- Limite : exécution au moins une fois, résultat retenu une seule fois : l'exécution unique n'est pas garantie
- Risque résiduel R12 (moyenne) : Panne matérielle réelle, longue durée et saut de schéma suivant non essayés
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G19

**Restaurer un état ancien ne rend pas une autorité retirée.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_service_backup_v1.py`, `obsidia_p1_service_maintenance_v1.py`
- Essais :
  - `test_p1_operational01_maintenance_v1::test_revenir_ne_rend_pas_un_acces_retire` : REUSSI (1 cas)
  - `test_p1_operational01_maintenance_v1::test_etat_quitte_illisible_ou_divergent_rien_n_est_suppose` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_continuity_v1::test_un_retrait_d_autorite_survit_a_une_restauration_ancienne` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01
- Hypothèses : l'état quitté est encore lisible, ou la personne refait le report
- Limite : si l'état quitté est perdu, le report est NON_ETABLI et annoncé
- Risque résiduel R13 (moyenne) : Retraits d'autorité perdus avec l'état quitté
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G20

**Une base altérée ou une écriture refusée par le disque se voit, et ne laisse pas d'état partiel.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_service_store_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_une_alteration_du_stockage_est_detectee` : REUSSI (4 cas)
- Contre-épreuves :
  - `test_p1_qualification01_continuity_v1::test_corruption_jamais_silencieuse` : REUSSI (4 cas)
  - `test_p1_qualification01_continuity_v1::test_ecriture_refusee_par_le_disque_ne_laisse_pas_un_etat_partiel` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01
- Hypothèses : SQLite respecte ses garanties de transaction
- Limite : coupure de courant et panne de disque réelles non essayées
- Risque résiduel R12 (moyenne) : Panne matérielle réelle, longue durée et saut de schéma suivant non essayés
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G21

**Une migration interrompue n'a pas eu lieu.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative
- Source et implémentation : `obsidia_p1_service_maintenance_v1.py`
- Essais :
  - `test_p1_operational01_maintenance_v1::test_migration_puis_descente_conservent_missions_et_preuves` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_operational01_maintenance_v1::test_migration_tuee_en_plein_milieu_n_a_pas_eu_lieu` : REUSSI (1 cas)
- Preuve formelle : aucune
- Pièces : P01
- Hypothèses : aucune particulière
- Limite : un seul saut de schéma existe
- Risque résiduel R12 (moyenne) : Panne matérielle réelle, longue durée et saut de schéma suivant non essayés
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

**Ce qui manque.** Aucune panne matérielle ni seconde machine. Action : rejouer sur une machine dédiée, avec coupure réelle. Qui : une machine que l'on peut couper. Résolu quand : reprise sans perte ni autorité réactivée après coupure.

## Q07 — Qualification formelle

### G22

**Le programme rend, pour les vingt cas statut × nature de F-06, le verdict du modèle Lean.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, formelle
- Source et implémentation : `obsidia_ir_candidate_grammar_v1.py`
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - aucun essai propre ; voir les pièces
- Preuve formelle : modèle prouvé antérieurement (Lean 4.36.0)
- Pièces : P23, P24, P25
- Hypothèses : la sortie Lean conservée est celle du modèle conservé
- Limite : conformité sur vingt cas, pas une preuve du programme ; modèle non recompilé dans cette campagne
- Risque résiduel R14 (moyenne) : Écart possible entre un modèle prouvé et le programme
- Rejeu : copier test_f06_conformite_au_modele.py et LEAN_SORTIE.txt dans un même dossier, puis pytest

### G23

**Dans le modèle, un témoin sous verrou ne signe qu'une histoire par numéro, un défi ne sert qu'une fois, et rien ne suit un retrait constaté.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, differentielle, formelle
- Source et implémentation : `p1_temoin_portable_v1.py`, `obsidia_p1_witness_registry_v1.py`, `obsidia_p1_client_service_v1.py`
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - aucun essai propre ; voir les pièces
- Preuve formelle : compilé ici, Lean 4.36.0, axiomes standards seulement
- Pièces : P05, P06
- Hypothèses : signature infalsifiable ; défis sans collision ; lecture puis écriture indivisible
- Limite : six théorèmes sur un modèle ; aucun ne porte sur le code Python
- Risque résiduel R14 (moyenne) : Écart possible entre un modèle prouvé et le programme
- Rejeu : lean +leanprover/lean4:v4.36.0 -DwarningAsError=true TEMOIN_ET_REVOCATION.lean

**Ce qui manque.** Aucune preuve ne relie un modèle au code. Action : choisir les obligations prioritaires. Qui : un spécialiste des méthodes formelles. Résolu quand : théorème de raffinement, ou relecture écrite des hypothèses.

## Q08 — Qualification souveraine

### G24

**Aucune opération du service ne rend une autorisation ; un effet réel reste à la porte, même approuvé par une personne.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative, differentielle
- Source et implémentation : `obsidia_p1_client_service_v1.py`
- Essais :
  - `test_p1_functional01_service_v1::test_un_effet_reel_reste_a_la_porte_meme_approuve` : REUSSI (1 cas)
- Contre-épreuves :
  - `test_p1_qualification01_security_v1::test_toutes_les_operations_repondent_sans_autorite` : REUSSI (1 cas)
  - `test_p1_qualification01_security_v1::test_aucune_entree_ne_porte_une_autorisation` : REUSSI (7 cas)
- Preuve formelle : aucune
- Pièces : P01
- Hypothèses : aucune particulière
- Limite : vérifié sur les opérations du service, pas sur un programme tiers installé sur le poste
- Risque résiduel R08 (élevée) : Autorités, identité civile et Constitution non reconnues
- Rejeu : python -m pytest -q -p no:cacheprovider tests/integration/<fichier>.py, depuis assembly/g1_g2_runtime_v1

### G25

**Les garde-fous existants de KX108, de Sigma et des mandats tiennent toujours ; aucune de leurs sources n'a changé.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, cumulative
- Source et implémentation : `scripts/obsidia_governed_apply_v0.py`
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - aucun essai propre ; voir les pièces
- Preuve formelle : aucune
- Pièces : P02
- Hypothèses : aucune particulière
- Limite : dix essais historiques échouent, connus et classés : P1 refuse plus tôt, avant toute écriture, donc leur branche de retour après écriture n'est plus parcourue ici ; elle l'a été en conditions réelles le 23/12/2026, non rejouée
- Risque résiduel R15 (moyenne) : Le retour arrière après écriture n'est plus parcouru par dix essais historiques simulés
- Rejeu : voir PREUVES/ESSAIS_SOUVERAINS.json, liste des fichiers

**Ce qui manque.** Constitution non ratifiée, autorités non reconnues. Action : suivre la procédure de ratification existante. Qui : le Fondateur et son conseil juridique. Résolu quand : acte de ratification portant l'empreinte exacte du texte.

## Q09 — Dossier contradictoire

### G26

**Les livrables d'OPERATIONAL-01 correspondent à leurs preuves et à leur manifeste.**

- Résultat : TENUE_EN_LABORATOIRE ; qualification : interne, differentielle
- Source et implémentation : livrables
- Essais :
  - aucun essai propre ; voir les pièces
- Contre-épreuves :
  - aucun essai propre ; voir les pièces
- Preuve formelle : aucune
- Pièces : P09, P28
- Hypothèses : aucune particulière
- Limite : contrôle fait par l'agent qui les a produits
- Risque résiduel R16 (élevée) : L'examinateur est aussi l'auteur
- Rejeu : PREUVES/RECEPTION.json décrit chaque comparaison

**Ce qui manque.** Aucun contradicteur extérieur. Action : remettre les documents 13 à 17. Qui : un contradicteur extérieur. Résolu quand : avis contradictoire écrit, avec réponses.

## Avis du contradicteur

Vide. Cet avis appartient à une personne extérieure.
