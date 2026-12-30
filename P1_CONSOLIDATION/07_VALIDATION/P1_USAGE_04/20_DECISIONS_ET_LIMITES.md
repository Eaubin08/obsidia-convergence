# LOT U40 — DÉCISIONS ET LIMITES

## Décisions techniques retenues
1. **Correction du contrat d'appel UDIP** : utilisation de `actor:fondateur`, mandat `DECLARED_ACTIVE` et preuves/dépendances requises par `PACK_E01_OBSIDIA`.
2. **Sérialisation IR** : extraction de `graphe_sha256` et résumé JSON-sérialisable lors du traçage de `REU.representer` (car l'objet `Graph` brut n'est pas JSON-sérialisable).
3. **Continuité `Service`** : conservation du même émetteur de laboratoire (`Laboratoire.s = svc2`) lors de la réouverture du magasin SQLite pour respecter l'invariant `EMETTEUR_DEJA_LIE_A_UNE_AUTRE_CLE`.

## Limites conservées
- `Obsidure` qualifie en bac à sable séparé (`observation_separee_uniquement = True`) mais n'applique aucun patch sur le dépôt réel.
- Les effets multiobjectifs de laboratoire sont explicitement déclarés `effets_synthetiques = True`.
- `KX108_ONLY = TRUE`, `KX108_MUTATION = FALSE`, `RELEASE = HOLD`, `VOIE_B = HOLD`, `ECOM = HOLD`, `C26_QUALIFIEE = FALSE`.
