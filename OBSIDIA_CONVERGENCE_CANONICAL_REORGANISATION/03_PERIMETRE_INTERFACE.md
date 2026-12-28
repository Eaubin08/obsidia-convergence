# 03 — Périmètre de l'interface

L'interface est l'environnement de travail transversal d'Obsidia. Elle est hébergée dans `apps/p1_governance_console/` et n'a **aucune autorité**. Les acquis UI-R08, BUILD 01 à 08 et réception finale (`8b6c358`), sont intégralement repris.

| Partie | Où (`apps/p1_governance_console/`) |
|---|---|
| Socle de navigation | `frontend_product/src/App.tsx`, `shell/`, `lib/` |
| Espaces de travail | `frontend_product/src/workspaces/`, `features/espace.tsx` |
| Gestionnaire Rust | `desktop_rust/host/` ; fenêtre dans `desktop_rust/desktop/` |
| Terminaux | `host/src/term.rs`, `features/terminal.tsx` |
| Explorateur | `host/src/files.rs`, `features/explorer.tsx`, `features/files.tsx` |
| Assistants | `host/src/assistants.rs`, `features/assistants.tsx`, `features/agents.tsx` |
| Organisation des projets | `host/src/organisation.rs`, `inventaire.rs`, `features/projects.tsx`, `chantiers.tsx` |
| Raccordements natifs | `host/src/organes.rs`, `socle.rs`, `features/organes.tsx`, `socle.tsx` |
| Interface P1 | `host/src/p1.rs`, `gouvernance.rs`, `features/p1.tsx`, `gouvernance.tsx` |
| Convergence | `host/src/convergence.rs`, `features/convergence.tsx` |
| Patrimoine | `host/src/patrimoine.rs`, `features/patrimony.tsx`, `bibliotheque.tsx` |
| Service local Python | `backend/`, `registry/`, `config/` |
| Adaptateurs (catégorie E) | `adapters/` |

## Frontière avec les moteurs

- `host/src/p1.rs` transporte des demandes vers le service Python, sans interpréter les décisions.
- `host/src/socle.rs` lance la porte unique `obsidia_p1_cli_v1.py`. Il exige un commit exact, refuse un socle modifié, écrit seulement dans un laboratoire et n'ouvre jamais la clé K1.
- `host/src/organes.rs` appelle les organes par une table fermée d'adresses.

## Point à connaître

L'interface vérifie le socle `1347b0d`. La réunion contient `9c102f2`, plus récent. Le changement se fait dans `obsidia.json` (clé `socle_commit`), sans toucher au code. Il est prévu à l'étape B1 du plan (18).
