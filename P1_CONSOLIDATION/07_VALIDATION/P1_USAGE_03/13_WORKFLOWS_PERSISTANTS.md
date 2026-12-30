# LOT U27 — WORKFLOWS PERSISTANTS ET CONTINUITÉ

## 1. Sources natives mobilisées

- `assembly/g1_g2_runtime_v1/obsidia_p1_client_service_v1.py` : `Service`, `mission.creer`, `mission.avancer`, `mission.lire`, `Service.fermer`.

## 2. Comportement vérifié (Parcours E)

- Une mission créée (`OUVERTE`) puis avancée (`EN_ATTENTE`) dans une instance `Service` reste intacte après `svc.fermer()` et réouverture d'une nouvelle instance `Service(..., magasin=svc.magasin.chemin)`.
- La relecture via `mission.lire` retourne bien `etat == "EN_ATTENTE"`.

## 3. Limites et invariants

- Aucun travail externe actif n'a été interrompu pour cette démonstration (`ACTIVE_RUN_INTERRUPTION = FALSE`).
