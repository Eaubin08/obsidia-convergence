# Obsidia Convergence

Espace public de suivi et d'intégration contrôlée des chantiers Obsidia / X-108.

> **RAPPEL FONDATEUR — À RELIRE AVANT CHAQUE REPRISE DE BUILD**  
> KX108 est l'unique autorité décisionnelle. Aucun bypass n'existe, pas même pour le fondateur. L'exploration peut être ouverte ; toute action réelle est strictement bornée par des contrats, des limites et des preuves. Toute violation éthique, contractuelle ou technique, toute ambiguïté critique ou toute preuve insuffisante entraîne HOLD ou REFUSE. Chaque transition gouvernée doit être traçable, vérifiable et rejouable. **On répare le cadre ; on ne le contourne jamais.**  
> Doctrine complète : [KX108_FOUNDATIONAL_GOVERNANCE_DOCTRINE.md](docs/KX108_FOUNDATIONAL_GOVERNANCE_DOCTRINE.md).

## Objectif

Converger progressivement les contrats de gouvernance KX108 (autorité finale), CREATE / GLOBAL WRITE CLOSURE, Sigma (consultatif), Obsidure (agent de build supervisé) et l'entrée CLI Obsidia, sans réécrire ni écraser les moteurs existants.

## Frontières

- Ne pas importer automatiquement les worktrees en cours ni modifier les dépôts sources.
- Ne pas publier de secrets, fichiers `.env`, tokens, clés, identifiants, dumps ou preuves sensibles.
- Toute intégration doit être explicite, testée et auditable ; HOLD / FAIL-CLOSED en cas d'incertitude.
- KX108 conserve l'autorité finale ; les agents périphériques ne deviennent pas souverains.
- La doctrine KX108 est normative ; son existence dans la documentation ne prouve pas encore son application effective par le runtime. Chaque garantie doit être démontrée par des preuves techniques.

## État

Ce dépôt réunit le socle natif de P1, son interface UI-R08 et leur patrimoine. La réalisation reste un laboratoire : `RELEASE = HOLD`, aucune exécution réelle n'est libérée.

| Zone | Contenu |
|---|---|
| [`assembly/g1_g2_runtime_v1/`](assembly/g1_g2_runtime_v1/) | Noyau P1. Porte unique : `obsidia_p1_cli_v1.py` |
| [`assembly/…/apps/p1_governance_console/`](assembly/g1_g2_runtime_v1/apps/p1_governance_console/) | Interface actuelle (`frontend_product`, `desktop_rust`), service local et adaptateurs. `frontend` et `frontend_v12` sont des versions historiques |
| [`P1_CONSOLIDATION/`](P1_CONSOLIDATION/) | Direction, constitution candidate, autorités et preuves |
| [`candidate/`](candidate/), [`imports/`](imports/) | Campagnes et sources d'origine, conservées sans modification |
| [`docs/`](docs/) | Doctrine, plans et politique de publication |
| `P1_R06*` à `P1_R08*` | Rapports historiques, gardés à la racine car des manifestes les y désignent |

Par où commencer : [guide utilisateur P1](GUIDE_UTILISATEUR_P1_FR.md), puis [organisation canonique et plan du backend](OBSIDIA_CONVERGENCE_CANONICAL_REORGANISATION/00_SYNTHESE_DIRECTION.md).
