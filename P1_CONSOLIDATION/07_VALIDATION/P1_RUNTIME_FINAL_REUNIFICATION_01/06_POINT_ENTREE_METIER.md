# POINT D'ENTRÉE MÉTIER CANONIQUE (`besoin.soumettre`)

- Enregistré dans `S.OPERATIONS["besoin.soumettre"]` sur `obsidia_p1_client_service_v1.Service`.
- Accepte un besoin simple ou composé et sélectionne les organes pertinents selon `finalites` (`GOUVERNER`, `OPTIMISER`, `CONSTRUIRE`) sans forcer l'appel à tous les organes.
- Persiste la soumission (`genre="besoin_soumis"`) et la disposition `PROPOSITION_ENREGISTREE_READ_AND_PROPOSE` dans `Magasin`.
