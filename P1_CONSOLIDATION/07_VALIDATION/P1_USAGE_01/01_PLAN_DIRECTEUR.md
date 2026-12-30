# Plan directeur — P1-USAGE-01

1. **U01** : Auditer les 22 domaines de capacités natives existantes et classer chaque organe (`REUTILISABLE_DIRECTEMENT`, `RACCORDEMENT_MANQUANT`, `COMPLEMENT_NECESSAIRE`, `NON_DEMONTRE`, `HORS_PERIMETRE`).
2. **U02–U03** : Construire la cartographie persistante des chantiers réels d'Obsidia et l'état dynamique des machines, agents et ressources (lecture seule, sans invention).
3. **U04–U06** : Implémenter `obsidia_p1_usage_pilot_v1.py` réutilisant le runtime natif pour formaliser 3+ besoins réels via le traducteur, produire des propositions d'optimisation sourcées et démontrer la continuité des missions sur état isolé.
4. **U07** : Auditer `obsidia-ui-r08-build08` (`desktop_rust`) et raccorder le contrat `/api/p1/usage/*` dans `backend/api.py` sans écraser les autres chantiers ni donner d'autorité à l'UI.
5. **U08–U10** : Exécuter la démonstration sur données réelles, valider par tests ciblés (`test_p1_usage01_v1.py`), packager `P1_USAGE_01_REPORT.zip` dans `Downloads` et conserver dans `p1-usage-01`.
