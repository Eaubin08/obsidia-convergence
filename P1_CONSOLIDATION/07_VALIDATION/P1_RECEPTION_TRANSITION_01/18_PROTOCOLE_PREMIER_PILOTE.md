# Protocole du premier pilote réel — Lecture et propositions uniquement (LOT R07)

**Statut** : Préparé sur les neuf lots `OPERATIONAL-01` et le runtime natif existant. **Aucun client n'est choisi, aucune organisation extérieure n'est engagée, aucun prix n'est fixé, aucun effet réel n'est autorisé (`OBSIDIA_PILOT_MODE = READ_AND_PROPOSE`, `KX108_ONLY = TRUE`).**

## 1. Périmètre exploitable dès aujourd'hui

- **Gouverner** : accueil d'organisation isolée (`organisation.deposer`), acteurs, mandats, séparations de rôles (`approbation.decider`), suspension/reprise (`progression.suspendre`), journal chaîné.
- **Optimiser** : diagnostic initial en lecture seule (`fonctions diagnostic`, `metiers optimiser` sur les 14 domaines, `metiers traduire` en contrat canonique).
- **Construire** : préparation de code/outils en mémoire via Obsidure (`obsidia_p1_engineering_projects_v1.py`, mode `exiger_separee=True` pour code inconnu), sans écriture sur le système client.

## 2. Séquence opératoire du pilote

| Étape | Action | Commande / Contrat natif | Preuve / Sortie |
|---|---|---|---|
| 1. Entrée organisation | Préparer et vérifier la déclaration d'accueil (0 donnée personnelle) | `fonctions accueil modele` -> `fonctions accueil verifier` -> `fonctions accueil accueillir` | Déclaration vérifiée |
| 2. Diagnostic initial | Observer le flux choisi en lecture seule | `fonctions diagnostic` | État initial relu par l'organisation |
| 3. Acteurs & responsabilités | Inscrire pilote, approbateur distinct et suppléant | `fonctions service inscrire`, `confiance`, `quotas` | Séparation vérifiée |
| 4. Ressources observables | Déclarer les ressources en lecture seule | `ressource.*`, `plan.*` | Inventaire borné |
| 5. Missions & contraintes | Créer mission et contraintes sous mandat | `mission.creer`, `ordonnanceur.*` | Journal chaîné |
| 6. Propositions & mesures | Produire propositions d'optimisation + mesure avant/après | `metiers optimiser`, `metiers traduire` | Dossier de propositions |
| 7. Refus & arrêt | Vérifier refus attendus (auto-approbation, hors périmètre) et arrêt | `approbation.decider`, `progression.suspendre` | Traces de refus immuables |
| 8. Clôture & retrait | Exporter preuves, retirer accès, supprimer base pilote | `accueil.retirer` + export journal | Reçu de restitution signé |
