# INSTRUCTION MASSIVE — P1-QUALIFICATION-02

## 00 — Reprise canonique obligatoire

Dépôt :

Eaubin08/obsidia-convergence

Espace de travail :

C:\Users\User\OBSIDIA_CONSOLIDATION_P1_TMP

Base canonique de cette campagne :

- Branche distante : p1-qualification-01
- Commit : 9f76e518cd879219e5b8049648736b1af48b04dd
- Publication effectuée personnellement par le Fondateur.
- Empreinte distante vérifiée.
- OPERATIONAL-01 également publié.
- Main distant inchangé.

Acquis cumulatifs :

- 1 521 tests réussis.
- 23 ignorés.
- 6 échecs connus.
- 219 réussites natives supplémentaires dans une série distincte.
- 26 garanties éprouvées en laboratoire.
- 25 livrables QUALIFICATION-01.
- 172/172 lots historiques clôturés.
- K1 rejoué personnellement par le Fondateur : PASS, finalité 5/5, CONFORME.
- 15 fonctions approfondies.
- 25 capacités approfondies, une éprouvée, une non exercée selon la matrice existante.
- 105 dispositions démontrées en fonctionnement.
- 147 commandes documentées.
- Runtime unique.

Ne pas additionner les séries de tests sans vérifier leurs recouvrements.

Ne pas reconstruire les acquis.

Ne pas recommencer la conservation Git.

Ne pas demander au Fondateur de rejouer K1.

Ne pas assimiler les anciens résultats conditionnels à des fonctionnalités manquantes.

## 01 — Persistance de la campagne

Avant toute modification :

1. Enregistrer intégralement cette instruction dans le dossier de validation.
2. Enregistrer le plan des sept lots.
3. Créer un checkpoint persistant.
4. Identifier les fichiers et organes concernés.
5. Vérifier la référence de départ.
6. Préserver les fichiers non suivis déjà présents.
7. Mesurer l'espace disque et les ressources disponibles.
8. Identifier les processus appartenant à cette campagne.

Actualiser le checkpoint après chaque lot.

La campagne doit pouvoir reprendre après interruption sans recommencer les travaux terminés.

Ne pas intervenir sur les autres chantiers Obsidia.

## 02 — Mission générale

Fermer les insuffisances techniques résiduelles révélées par QUALIFICATION-01.

La campagne comprend sept lots :

- Q02.01 — Confinement et maîtrise des ressources.
- Q02.02 — Intégrité de l'évaluation des candidats.
- Q02.03 — Transport, sécurité API et quotas.
- Q02.04 — Continuité et résistance aux restaurations anciennes.
- Q02.05 — Correspondance entre modèles formels et implémentation.
- Q02.06 — Installation et transmission autonome.
- Q02.07 — Réception contradictoire et préparation de la qualification indépendante.

Traiter ces sept lots dans une seule campagne massive.

Pour chaque lot, distinguer :

- Ce qui existe déjà.
- Ce qui est démontré.
- Ce qui a changé.
- Ce qui manque réellement.
- Ce qui peut être fermé localement.
- Ce qui nécessite une décision ou une intervention extérieure.

Aucune nouvelle architecture parallèle ne doit être créée.

# LOT Q02.01 — Confinement et maîtrise globale des ressources

## A. Reprise des acquisitions

Reprendre le confinement existant dans :

obsidia_p1_engineering_projects_v1.py

Reprendre les 18 contre-épreuves de confinement et les corrections QUALIFICATION-01.

Acquis à préserver :

- Masquage des disques Windows.
- Retrait des capacités privilégiées.
- Racine Linux en lecture seule.
- Périphériques minimaux.
- Isolation réseau.
- Isolation PID, IPC et UTS.
- Filtrage des appels système.
- Blocage des communications vsock pour les candidats.
- Limitation CPU.
- Limitation mémoire individuelle.
- Limitation du nombre de processus.
- Limitation des fichiers et des descripteurs.
- Disparition des écritures temporaires.
- Refus en l'absence de confinement disponible.

Ne pas reconstruire un second moteur d'exécution.

## B. Insuffisances à examiner

Le confinement actuel demeure partiel :

- Noyau WSL partagé.
- Filtre fondé sur une liste de refus.
- Système Linux encore partiellement lisible.
- Mémoire totale du groupe de processus non bornée.
- Ressources temporaires potentiellement cumulables.
- Dépendance x86_64.
- Absence de garantie complète contre un candidat hostile.

Examiner les mécanismes natifs déjà disponibles sur le poste et dans le patrimoine.

Comparer les solutions réellement accessibles :

- Isolation WSL renforcée.
- Groupes de contrôle de ressources.
- Environnement minimal en lecture seule.
- Machine virtuelle dédiée et jetable.
- Autres mécanismes d'isolation déjà présents.

Ne pas installer de nouvel hyperviseur, modifier WSL globalement ou créer une infrastructure lourde sans décision du Fondateur.

## C. Qualification différentielle

Dans un environnement dédié et borné, examiner :

- Mémoire totale de la famille de processus.
- Nombre total de processus.
- Temps CPU cumulé.
- Temps maximal réel.
- Volume total des écritures.
- Taille totale des sorties.
- Nettoyage après interruption.
- Processus descendants résiduels.
- Accès aux fichiers non nécessaires.
- Héritage de descripteurs.
- Variables d'environnement.
- Communications non prévues.
- Comportement lorsque le mécanisme de confinement est indisponible.

Aucun essai ne doit saturer le poste.

Aucun essai ne doit viser les fichiers réels du Fondateur.

Aucun essai ne doit interagir avec les canaux internes de démarrage ou de contrôle de WSL.

L'incident WSL de QUALIFICATION-01 ne doit pas se reproduire.

Si un confinement complet n'est pas disponible, conserver le refus d'exécution des candidats inconnus.

Ne pas déclarer une isolation complète sur la seule base de contre-épreuves locales.

# LOT Q02.02 — Intégrité de l'évaluation des candidats

## A. Problème structurel

QUALIFICATION-01 a corrigé une situation dans laquelle un candidat pouvait déclarer lui-même sa réussite.

Examiner si la séparation actuelle entre :

- Candidat.
- Programme d'évaluation.
- Résultat observé.
- Verdict.
- Preuve.
- Qualification.

est effectivement imposée par l'architecture.

Le candidat ne doit jamais disposer de l'autorité permettant de qualifier sa propre construction.

## B. Reprendre le moteur existant

Conserver le dispositif de qualification Obsidure.

Examiner notamment :

- Origine des résultats.
- Intégrité des expressions de test.
- Intégrité des valeurs attendues.
- Identité du candidat évalué.
- Correspondance entre candidat et contrat.
- Provenance des résultats.
- Correspondance entre résultats et verdict.
- Intégrité du journal.
- Reproductibilité.
- Effets des interruptions.

Vérifier si l'évaluateur partage encore avec le candidat un espace d'exécution permettant à ce dernier de modifier ses observations.

Si nécessaire, séparer effectivement les frontières de confiance dans le mécanisme existant.

Ne pas considérer un simple changement de format JSON comme une séparation d'autorité.

## C. Critères

Le verdict doit être produit par un évaluateur extérieur au périmètre de confiance du candidat.

Le candidat ne doit pas pouvoir modifier :

- Les attentes.
- Le verdict.
- Les preuves de qualification.
- Les métadonnées d'autorité.
- Le résultat d'un autre candidat.

Une sortie incomplète, incohérente, interrompue ou non attribuable doit être refusée.

Les tests positifs doivent rester fonctionnels.

Les contre-épreuves doivent être conservées.

Aucune qualification de candidat ne vaut autorisation d'application.

# LOT Q02.03 — Transport, API et quotas

## A. Reprise de QUALIFICATION-01

Préserver :

- Protection de la console locale contre les origines étrangères.
- Contrôle des identités.
- Refus des entrées non représentables.
- Traçabilité avant effet.
- Révocation entre les étapes.
- Interdiction de l'auto-approbation.
- Isolation multi-organisations.

Examiner la couverture effective de ces protections sur tous les points d'entrée réellement supportés.

Ne pas lancer de chantier d'interface.

## B. Transport

Distinguer explicitement :

- Usage local.
- Usage distant.
- Usage multi-organisations.
- Usage exposé à Internet.

Le transport HTTP local actuel ne constitue pas un transport distant sécurisé.

Préparer un mode distant sécurisé réutilisant les mécanismes existants, si disponible sans modification disproportionnée.

Examiner :

- TLS.
- Authentification du serveur.
- Gestion des certificats.
- Expiration.
- Renouvellement.
- Refus des certificats invalides.
- Configuration des interfaces réseau.
- Séparation entre console locale et service client.

Utiliser uniquement des identités et certificats de laboratoire pour les essais.

Ne pas ouvrir de port public.

Ne pas modifier le pare-feu global.

Ne pas exposer les services existants.

Le mode distant doit rester refusé si ses conditions de sécurité ne sont pas remplies.

## C. Quotas

Traiter les insuffisances relevées :

- Plafond de défis commun à toutes les organisations.
- Quotas de sessions tenus par processus.
- Journal hors quota de stockage.
- Risques de concurrence entre plusieurs travailleurs.
- Consommation disproportionnée des ressources par une organisation.

Réutiliser le magasin persistant et les transactions existantes.

Examiner les quotas par :

- Organisation.
- Identité.
- Session.
- Mission.
- Travailleur.
- Stockage.
- Volume de requêtes.
- Défis en attente.

Préserver les preuves d'audit.

Ne jamais résoudre un dépassement de quota en supprimant silencieusement les traces nécessaires.

Resources reste consultatif et sans autorité d'allocation réelle.

## D. Contre-épreuves

Exercer les limites avec des organisations fictives.

Vérifier :

- Isolation.
- Concurrence.
- Redémarrage.
- Persistance des quotas.
- Expiration.
- Refus tracés.
- Absence de modification non autorisée.
- Conservation des autres organisations lorsqu'une limite est atteinte.

# LOT Q02.04 — Continuité et résistance aux restaurations anciennes

## A. Acquis à préserver

Reprendre :

- Témoin portable C26.
- Défis signés à usage unique.
- Contrôle de fraîcheur.
- Verrou entre processus.
- Refus des historiques divergents.
- Effacement des défis en attente lors d'une restauration gouvernée.
- Reprise des missions persistantes.
- Révocation des identités.
- Révocation des mandats.
- Migrations et retours de version.

Ne pas reconstruire C26.

## B. Cas résiduels

QUALIFICATION-01 identifie une limite : une copie brute du dossier, effectuée hors du mécanisme gouverné de restauration, peut réintroduire d'anciens défis.

Examiner les situations suivantes :

- Copie brute d'une ancienne base.
- Retour d'une ancienne image disque.
- Restauration simultanée de plusieurs composants.
- Restauration pendant une mission.
- Restauration pendant une migration.
- Retour d'un ancien registre de révocation.
- Témoin indisponible.
- Témoin remplacé.
- Témoin lui-même restauré.
- Défi émis avant interruption.
- Défi consommé avant restauration.

Déterminer les garanties possibles avec l'état local seul.

Distinguer les garanties qui nécessitent nécessairement une source de confiance extérieure.

Ne pas prétendre résoudre l'anti-rollback absolu avec un état entièrement restaurable par le même opérateur.

## C. Règle de continuité

Une restauration non reconnue doit rester dans un état compatible avec les garanties existantes.

Aucune réactivation automatique :

- D'identité révoquée.
- De mandat expiré.
- D'approbation devenue invalide.
- De ticket consommé.
- D'autorisation ancienne.
- De défi déjà utilisé.

Les missions valides doivent rester récupérables selon les contrats existants.

Ne pas perdre les acquisitions valides.

Ne pas inventer une garantie exactly-once.

## D. Qualification externe

Améliorer si nécessaire le protocole C26 déjà produit.

Préparer les échanges de fichiers, les commandes, les reçus et les critères de réussite.

Les essais réalisés sur le même poste restent des essais locaux.

Aucune reconnaissance réelle d'un témoin à la place du Fondateur.

# LOT Q02.05 — Correspondance formelle entre modèles et implémentation

## A. Patrimoine à réutiliser

Reprendre les preuves existantes, notamment :

- Lean.
- TLA+.
- F-06.
- TEMOIN_ET_REVOCATION.lean.
- Les 22 essais de conformité F-06.
- Les preuves et contrats historiques du noyau.
- Les 26 garanties de QUALIFICATION-01.

Ne pas reconstruire les preuves existantes.

Ne pas recompiler l'ensemble du patrimoine sans nécessité.

## B. Matrice de correspondance

Pour chaque garantie pertinente, établir :

- Identifiant.
- Énoncé formel.
- Hypothèses.
- Théorème existant.
- Fonction native correspondante.
- État d'entrée.
- Transition.
- État de sortie.
- Invariant.
- Condition de refus.
- Test de conformité.
- Contre-épreuve.
- Limite de correspondance.

Distinguer :

1. Propriété démontrée sur un modèle.
2. Propriété testée sur l'implémentation.
3. Conformité sur un domaine fini.
4. Correspondance structurelle entre modèle et code.
5. Raffinement formel démontré.
6. Preuve complète de l'implémentation.

Ne jamais confondre ces six niveaux.

## C. Obligations prioritaires

Traiter en priorité :

- Révocation entre étapes.
- Séparation des autorités.
- Consommation unique d'un défi.
- Monotonie du témoin.
- Absence d'histoires divergentes sous les hypothèses établies.
- Restauration et reconnaissance.
- Conservation des états valides.
- Séparation entre qualification et autorisation.
- Interdiction de l'auto-qualification.

Produire les obligations différentielles utiles.

Utiliser des modèles exécutables, des tests de conformité, des explorations bornées ou des preuves de raffinement selon les mécanismes déjà disponibles.

Aucun nouvel axiome destiné à masquer une difficulté.

Aucun sorry ou admit.

Aucune modification de KX108.

Si une preuve complète de correspondance n'est pas réalisable dans cette campagne, fournir l'obligation exacte restante, sans déclarer la propriété démontrée.

# LOT Q02.06 — Installation et transmission autonome

## A. Réutilisation du paquet OPERATIONAL-01

Reprendre les mécanismes existants :

- Construction du paquet.
- Vérification.
- Installation.
- Mise à jour.
- Retour de version.
- Désinstallation.
- Sauvegarde.
- Restauration.
- Diagnostic.

Actualiser le paquet avec les corrections QUALIFICATION-01 et QUALIFICATION-02.

Ne pas créer un deuxième système d'installation.

Ne pas publier le paquet contenant des sources protégées du noyau.

## B. Qualification locale

Vérifier :

- Reproductibilité de la construction.
- Empreintes.
- Dépendances.
- Installation dans un environnement isolé.
- Configuration minimale.
- Premier démarrage.
- Création d'une organisation fictive.
- Création d'identités de laboratoire.
- Exécution d'une mission sans effet réel.
- Sauvegarde.
- Restauration.
- Mise à jour.
- Retour de version.
- Conservation des données.
- Désinstallation.
- Diagnostic des préconditions absentes.

Ne pas utiliser les données réelles du Fondateur.

Ne pas copier les secrets.

Ne pas inclure les archives privées.

## C. Transmission

Mettre à jour :

- Guide exploitant.
- Guide administration.
- Guide transmission.
- Référence des commandes.
- Prérequis.
- Guide des incidents.
- Procédure de qualification.

Préparer une procédure autonome permettant à une personne n'ayant pas suivi le projet de réaliser les essais.

Distinguer :

- Installation locale éprouvée.
- Installation sur une machine physiquement indépendante.
- Installation réalisée par une personne extérieure.
- Exploitation réelle.

Les trois derniers niveaux ne doivent pas être déclarés acquis sans réalisation effective.

# LOT Q02.07 — Réception contradictoire indépendante

## A. Dossier cumulatif

Reprendre les 25 livrables QUALIFICATION-01.

Ne pas les remplacer par des documents déconnectés des preuves.

Construire une réception différentielle intégrant :

- Les acquisitions historiques.
- Les corrections QUALIFICATION-01.
- Les corrections QUALIFICATION-02.
- Les garanties préservées.
- Les obligations encore ouvertes.
- Les conditions d'exploitation.

## B. Examinateur extérieur

Préparer un dossier exploitable sans accès aux secrets du Fondateur.

L'examinateur doit pouvoir :

- Identifier le commit.
- Vérifier les empreintes.
- Lire les affirmations exactes.
- Retrouver les implémentations.
- Rejouer les tests.
- Rejouer les preuves pertinentes.
- Produire ses propres contre-épreuves.
- Contredire les résultats.
- Enregistrer ses observations.
- Distinguer une insuffisance d'une condition non disponible.

Ne pas fabriquer de rapport indépendant.

Ne pas signer à la place d'un examinateur.

## C. Préparation des décisions fondatrices

Produire une liste courte et précise des décisions encore nécessaires.

Pour chaque décision :

- Objet.
- Acquisition existante.
- Raison de la décision.
- Options réelles.
- Conséquences.
- Risques.
- Conditions.
- Réversibilité.
- Action personnelle nécessaire.

Traiter notamment :

- Reconnaissance du témoin C26.
- Reconnaissance du vérificateur C132.
- Reconnaissance de l'identité.
- Reconnaissance de la racine candidate.
- Ratification constitutionnelle.
- Choix du confinement destiné à l'exploitation réelle.
- Périmètre du premier pilote extérieur.

Ne prendre aucune de ces décisions à la place du Fondateur.

## D. Clôture technique

À la fin de la campagne, distinguer quatre catégories :

- TECHNIQUEMENT_QUALIFIE_EN_LABORATOIRE
- TECHNIQUEMENT_PREPARE_NON_QUALIFIE
- INTERVENTION_INDEPENDANTE_NECESSAIRE
- DECISION_FONDATEUR_NECESSAIRE

Aucune catégorie ne doit masquer une insuffisance technique encore corrigeable localement.

# 03 — Non-régression cumulative

Base : 1 521 PASS.

Préserver tous les essais pertinents.

Pour chaque modification :

1. Identifier le défaut.
2. Produire une contre-épreuve.
3. Observer l'état avant correction.
4. Corriger le mécanisme existant.
5. Rejouer la contre-épreuve.
6. Rejouer les essais voisins.
7. Vérifier les invariants.

Ne pas adapter un test uniquement pour obtenir PASS.

Toute modification de test doit être expliquée et justifiée.

Conserver les anciennes preuves.

Ne pas relancer inutilement les campagnes souveraines historiques.

La non-régression finale doit distinguer :

- Réussites.
- Échecs historiques.
- Échecs nouveaux.
- Délais dépassés.
- Rejeux isolés.
- Conditions indisponibles.
- Essais non exécutés.

Ne pas additionner artificiellement les résultats de plusieurs passages.

# 04 — Gestion des ressources et continuité du chantier

La campagne précédente a rencontré une pression mémoire importante et des délais WSL sous charge.

En conséquence :

- Une seule série lourde à la fois.
- Parallélisme adapté aux ressources réellement disponibles.
- Mesure du pic mémoire.
- Mesure de l'espace disque.
- Mesure des durées.
- Plafond de 3 Go de nouvelles écritures pour la campagne.
- Arrêt propre avant dépassement.
- Checkpoint après chaque lot.
- Reprise sans répétition des lots terminés.

Ne pas modifier les ressources des autres agents.

Ne pas arrêter WSL globalement.

Ne pas arrêter les autres distributions.

Ne pas modifier Docker, les services Windows ou les paramètres globaux du poste.

Ne pas provoquer volontairement une saturation réelle.

# 05 — Livrables obligatoires

Dossier :

P1_CONSOLIDATION/07_VALIDATION/P1_QUALIFICATION_02/

Produire :

00_INSTRUCTION_CANONIQUE.md
01_ETAT_INITIAL_ET_PROVENANCE.json
02_PLAN_ET_CHECKPOINT.json
03_MATRICE_DIFFERENTIELLE.json
04_CONFINEMENT_ET_FRONTIERES.json
05_RESSOURCES_GLOBALES.json
06_INTEGRITE_EVALUATION_CANDIDATS.json
07_SEPARATION_DES_AUTORITES.json
08_SECURITE_TRANSPORT_API.json
09_QUOTAS_ET_ISOLATION.json
10_CONTINUITE_ET_RESTAURATION.json
11_ANTI_ROLLBACK_ET_LIMITES.json
12_PROTOCOLE_C26_ACTUALISE.md
13_PROTOCOLE_C132_ACTUALISE.md
14_CORRESPONDANCE_MODELES_CODE.json
15_OBLIGATIONS_FORMELLES.json
16_PREUVES_DIFFERENTIELLES.json
17_INSTALLATION_REPRODUCTIBLE.json
18_TRANSMISSION_AUTONOME.md
19_NON_REGRESSION_CUMULATIVE.json
20_METRIQUES_ET_RESSOURCES.json
21_REGISTRE_DES_GARANTIES.json
22_REGISTRE_DES_RISQUES_RESIDUELS.json
23_MATRICE_15_27_105.json
24_MATRICE_QUALIFICATION_FINALE.json
25_DOSSIER_EXAMINATEUR_INDEPENDANT.md
26_CONDITIONS_EXPLOITATION_REELLE.md
27_DECISIONS_FONDATEUR.md
28_PLAN_DE_SORTIE.md
29_MANIFESTE_ET_REJEU.json

Conserver les preuves brutes nécessaires dans PREUVES/.

Les livrables doivent être calculés à partir des résultats réellement disponibles lorsque cela est possible.

Les empreintes doivent préciser leur méthode de calcul : octets bruts ou contenu normalisé.

Ne pas présenter une empreinte normalisée comme une empreinte exacte des octets du fichier.

# 06 — Conservation Git

Créer un commit candidat identifiable à la fin de la campagne.

Préparer une référence locale :

refs/conservation/p1-qualification-02

Vérifier :

- Base canonique.
- Historique parent.
- Fichiers modifiés.
- Fichiers ajoutés.
- Absence de mutation du noyau.
- Absence de fichiers étrangers au chantier.
- Absence de secrets.
- Absence de clés privées.
- Absence d'archives sensibles.
- Absence de paquet protégé.

Ne pas utiliser git add . sans sélection préalable.

Ne pas supprimer les fichiers non suivis historiques.

Ne pas modifier main.

Ne pas créer de nouveau dépôt.

Ne pas publier automatiquement.

Le Fondateur effectuera personnellement le push.

Fournir la commande finale exacte :

git push origin refs/conservation/p1-qualification-02:refs/heads/p1-qualification-02

Fournir également la commande de vérification distante.

# 07 — Invariants absolus

KX108_ONLY = TRUE

KX108_MUTATION = FALSE

KX108_AUTHORITY = UNCHANGED

CORE_FREEZE = PRESERVED

FRONTEND_AUTHORITY = NONE

BRODY_SOVEREIGN_AUTHORITY = NONE

SIGMA_AUTHORITY = CONSULTATIVE

OBSIDURE_SOVEREIGN_AUTHORITY = NONE

RESOURCES_ALLOCATION_AUTHORITY = NONE

SCHEDULER_SOVEREIGN_AUTHORITY = NONE

CANDIDATE_SELF_QUALIFICATION = FORBIDDEN

OBSIDIA_PILOT_MODE = READ_AND_PROPOSE

ACTIVE_RUN_INTERRUPTION = FALSE

FREEZE = HOLD

RELEASE = HOLD

VOIE_B = HOLD

ECOM = HOLD

# 08 — Critère de sortie général

Ne pas s'arrêter après un simple audit.

Corriger et qualifier toutes les insuffisances techniques résiduelles réalisables dans le périmètre autorisé.

Ne pas inventer de nouvelle fonctionnalité métier.

Ne pas ouvrir de nouveau chantier.

Ne pas reconstruire les moteurs.

Ne pas transformer QUALIFICATION-02 en campagne permanente de recherche.

À la fin, fournir :

1. Les sept lots et leurs résultats.
2. Les défauts réellement démontrés.
3. Les corrections effectivement apportées.
4. Les acquisitions préservées.
5. Les nouvelles garanties.
6. Les limites exactes.
7. Les résultats cumulatifs.
8. Les obligations formelles restantes.
9. Les interventions indépendantes nécessaires.
10. Les décisions personnelles du Fondateur.
11. Le commit candidat.
12. La commande de publication.
13. Le plan de passage vers l'exploitation réelle.

L'objectif est de disposer d'un P1 techniquement consolidé, transmissible, reproductible et prêt à être examiné par un tiers.

La qualification indépendante et l'autorisation souveraine restent des actes distincts.

Exécuter maintenant la campagne complète.
