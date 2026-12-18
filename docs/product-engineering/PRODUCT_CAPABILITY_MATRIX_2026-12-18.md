# Matrice des capacités du produit — 18 décembre 2026

Décrit uniquement ce qui est construit et vérifié dans ce worktree. Pas de pourcentage d'achèvement, pas de qualification de mise en service (`RELEASE=HOLD`).

## Modules BUILD de P1
| BUILD | Fonction | Où dans le produit | Vérification |
|---|---|---|---|
| 01 | Modèle d'organisation (Company Model C1) | Organisation (diagnostic, relations) | tests serveur + parcours navigateur |
| 02 | Personnes et affectations | Organisation, « Qui fait quoi » (correction en un clic du lien rôle-organisation) | idem |
| 03 | Cycle de vie : projection d'un changement | Pilotage de l'organisation, « Changements » | projections natives (changement de service, départ, suspension) |
| 04 | Missions et délégations bornées | Pilotage : missions, revue native, délégations (candidates) | la délégation reste « revue externe requise » ; aucun mandat parent inventé |
| 05 | Parcours administrateur (lecture seule) | Pilotage, « Aperçu » | moteur natif composant 01–04 |
| 06 | Identités de laboratoire | Pilotage, démonstration (18 scénarios de refus) | toutes les garanties à faux |
| 07 | Exécution gouvernée | Exécution gouvernée | opérations interdites refusées ; aucun effet |
| 08 | Analyse structurelle | Processus (analyser), Améliorer | étapes sans responsable détectées |
| 09 | Ingénierie (Obsidure) | Construire et réparer : contrat vérifié et révisable | jamais appliqué ; préconditions C132/EAH/Binder en HOLD |
| 10 | Preuves constitutionnelles | Historique & preuves : liaison aux articles déclarés (105 entrées) | applicabilité non évaluée |
| 11 | Admission de ressources | Exécution gouvernée | jamais autorisant |

## Parcours utilisateur
Connexions (GitHub, Gmail, Ollama réels ; 52 autres applications marquées « non disponible ») · Processus (étapes GitHub et Gmail, lancement en lecture seule, analyse) · Organisation · Assistants · Missions (instruction, retour d'IA, vérification) · Décisions (demande au noyau : HOLD tracé ; avis Sigma consultatifs) · Historique & preuves (chaîne en 4 étapes, racine de Merkle native) · État des fonctions (27 capacités publiées + 11 modules) · Sécurité (garanties, sauvegarde et restauration) · Terminal.

## Preuves de réalisation (18/12/2026)
- Suite serveur complète : 101 tests passés ; tests du produit : 22 (processus, noyau, Sigma, BUILD, sauvegarde) + 10 (Gmail) + 5 (terminal).
- Parcours navigateur de bout en bout sur base isolée : 16 tâches, 0 échec ; reprise après redémarrage du serveur : 10 contrôles, 0 erreur.
- Essais réels (compte du propriétaire) : GitHub (35 dépôts lus en lecture seule), Gmail (comptage de 10 messages, aucun contenu conservé), échange OAuth Google.

## Non disponible ou non établi
ALLOW réel du noyau · activation/révocation de mandat · authentification d'identité réelle (BUILD06 = laboratoire) · connecteurs hors GitHub/Gmail/Ollama · vérification d'un patch sur disque (BUILD09) · attestation indépendante (C132).
