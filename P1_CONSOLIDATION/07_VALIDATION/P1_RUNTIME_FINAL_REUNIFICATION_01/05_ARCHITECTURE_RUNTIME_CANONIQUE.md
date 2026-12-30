# ARCHITECTURE DU RUNTIME CANONIQUE UNIFIÉ

- **Service métier canonique unique** : `obsidia_p1_client_service_v1.Service` (registre unique `S.OPERATIONS`).
- **Source de vérité métier canonique** : `obsidia_p1_service_store_v1.Magasin` (SQLite immuable `p1c_objets`, `p1c_journal`, `Espace` isolé par organisation).
- **Extension unifiée** : `obsidia_p1_canonical_runtime_v1.py` raccorde `besoin.soumettre`, `resultat.enregistrer`, `resultat.lire`, `resultat.lister`, le moteur de graphe générique, la continuité 3 processus, l'apprentissage causal réel, `Obsidure` multi-familles et `Resources`.
- **Souveraineté** : `KX108_ONLY = TRUE`, `KX108_MUTATION = FALSE`, `RELEASE = HOLD`.
