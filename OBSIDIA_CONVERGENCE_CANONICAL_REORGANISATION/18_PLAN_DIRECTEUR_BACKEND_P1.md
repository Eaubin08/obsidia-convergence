# 18 — Plan directeur du backend P1

Objectif : faire passer une même opération par toute la chaîne, en laboratoire, avec une seule commande et un dossier de preuves relisible. KX108 n'est pas modifié. `RELEASE` reste en HOLD.

## Étapes

### B1 — Un seul socle
- Valider la branche de réunion comme base de travail.
- Faire pointer l'interface vers le commit validé (`socle_commit`).
- Sortir du dossier de la console le registre local et les référentiels que la ligne de commande utilise, avec des relais aux anciens emplacements.
- Refaire le dossier de transmission pour la réunion : référence des commandes, 264 routes, 67 adaptateurs, sondage réel. Écrire les chemins par défaut relatifs au dépôt : aujourd'hui la référence contient un chemin du poste.
- **Fini quand** : la suite complète donne le même résultat qu'avant, et l'interface accepte le nouveau socle.

### B2 — Toutes les lectures du noyau
- Rendre les 23 lectures dormantes accessibles par une commande, puis dans la page Gouvernance (D1).
- Ajouter la portabilité, la révocation et la preuve d'interface (D5 à D7).
- **Fini quand** : chaque méthode de la façade a une commande, un essai de refus et une réponse sans autorité.

### B3 — Un contrat d'opération unique
- Définir un seul contrat : intention, traduction, périmètre, ressources, mandat, proposition, préconditions (M1).
- Le faire accepter par les modules existants grâce à des adaptateurs, sans les réécrire.
- Relier une demande à une proposition Obsidure (M2).
- Placer l'admissibilité constitutionnelle avant PRE, en laboratoire (D2).
- **Fini quand** : une même référence d'opération se retrouve dans toutes les sorties.

### B4 — La transaction complète en laboratoire
- Une commande enchaîne préparation, avis, PRE, écriture dans une copie jetable, POST, reçu, rejeu et Merkle.
- Elle s'appuie sur le rejeu S34 et sur le banc de transaction D6-D7 (E1), sans les réécrire.
- Elle couvre aussi le refus, le HOLD, la panne et la reprise, ce qui traite la part de T6 réalisable sans toucher KX108.
- **Fini quand** : un tiers rejoue le dossier et retrouve les mêmes empreintes.

### B5 — Le traducteur au service de P1
- Déclarer les captures HTTP, Linux et Windows comme capacités du routeur (D3).
- Lire les lois de Codex 1 et de Codex 2 comme données versionnées (D4, D8).
- **Fini quand** : chaque conversion déclare ses pertes et a un contre-exemple refusé.

### B6 — Les parcours clients
- Mener les 15 fonctionnalités de bout en bout sur l'organisation fictive (M3).
- **Fini quand** : 15 parcours sur 15 se rejouent, sans effet réel.

### B7 — Les preuves extérieures
- Attestation C132, témoin C26, identité, confinement complet.
- Raccorder d'abord l'accueil S33 (D9), déjà construit, pour recevoir ces attestations.
- **Commence seulement** après les décisions H3, H4, H5 et H9.

## Ordre

B1 précède tout. B2 et B5 peuvent avancer en parallèle. B3 précède B4, qui précède B6. B7 est indépendante de la construction, mais elle seule permet un ALLOW authentique.

## Décisions attendues du Fondateur

| Décision | Débloque |
|---|---|
| Adopter la branche de réunion comme base | B1 |
| H3 : modèle anti-retour arrière et témoin | B7 |
| H9 : mécanisme de confinement complet | Essai de candidats arbitraires |
| H2 : offres | C22 |
| H4, H5 : ratification et identité | B7 |

## Règles

- Aucun essai historique n'est modifié pour le faire réussir.
- Aucune reconstruction d'un module existant sans preuve qu'il ne convient pas.
- Chaque étape finit par un commit, un rapport et un rejeu.
