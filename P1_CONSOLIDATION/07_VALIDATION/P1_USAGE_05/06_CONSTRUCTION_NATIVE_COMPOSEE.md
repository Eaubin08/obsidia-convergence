# LOT U41.3 — CONSTRUCTION NATIVE COMPOSÉE

Deux architectures structurellement distinctes ont été produites, contractualisées via `EP.create` et préparées via `EP.prepare` (`NativePlan` + `build_native_repair_proposal` -> `REPAIR_PROPOSAL_READY`) :
1. `AGREGATEUR_ETAT_SEUIL` : agrégateur cumulatif à état avec rejet par seuil.
2. `FILTRE_TRANSFORMATION_CHAINE` : pipeline composé d'un composant `filtrer` et d'un composant `normaliser` chaînés.
Toute architecture inconnue est refusée (`REFUSED_NON_REPRESENTABLE`).
