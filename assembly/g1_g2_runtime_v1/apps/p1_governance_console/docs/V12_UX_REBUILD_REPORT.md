# RAPPORT REFONTE UX/UI V12 (FEUILLE BLANCHE)

- **URL nouvelle interface** : `http://127.0.0.1:8410/v12` (`frontend_v12/`)
- **URL interface historique préservée** : `http://127.0.0.1:8410/` (`frontend/`)
- **Architecture** : socle backend/natif commun (`BUILD01–09`, `BUILD10` sondé `NATIVE_BUILD10_NOT_DELIVERED`, `V1–V11` intacts).
- **Navigation courte et prévisible** : **5 espaces orientés objets** par environnement (`Client` : Accueil & Prise en main, Mon Organisation, Mes Ressources & Outils, Mes Opérations & Processus, Optimiser & Construire ; `Fondateur` : Direction Écosystème, Campagnes & Reprises, Patrimoine & Réunification, Gouvernance & Preuves, Qualification & Natif).
- **Lisibilité métier** :
  - Organigramme interactif SVG et Canvas de processus SVG.
  - Verdict opérationnel en 3 colonnes (*Ce qu'il peut proposer / Ce qu'il est autorisé à réaliser / Ce qu'il a réellement réalisé*) + explication claire des `HOLD`.
  - Comparateur à 4 stratégies (*Réutiliser / Intégrer / Adapter / Construire*) sans gains inventés.
  - Tiroir contextuel *Gouvernance & Preuves* (`#v12-drawer`) conservant identifiants techniques, règles et SHA-256 hors des parcours ordinaires.
