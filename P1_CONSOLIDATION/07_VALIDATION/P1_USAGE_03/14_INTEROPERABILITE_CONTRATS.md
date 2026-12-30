# LOT U28 — INTEROPÉRABILITÉ ET CONTRATS

## 1. Contrats échangés entre organes

- `Codex 1 -> Codex 2` : structure canonique + empreinte `canonical_sha256(c1)` transmise dans `resolved_proofs["sha256_observation"]`.
- `Optimisation -> Construction` : le nombre de tâches bloquées (`TASK_BLOCKED`) extrait de `analyze_structure` paramétrise les cas de test soumis à Obsidure.
- `Construction -> Gouvernance` : après `ALL_PASS` en observation séparée (`observation_separee_uniquement = True`), une mission est ouverte dans `Service` sans autorisation d'exécution (`execution_authorized = False`).

## 2. Contrats de refus et d'abstention (Parcours G)

- Donnée manquante -> `HOLD` (`translate_domain_observation`).
- Contraintes incompatibles -> `contradictoire` (`compose_constraints`).
- Capacité insuffisante -> `BESOIN_SUPERIEUR_A_LA_CAPACITE` (`RES.placer`).
- Droit absent -> `Refus(code="DROIT_ABSENT:APPROUVER")` (`Service.appeler`).
