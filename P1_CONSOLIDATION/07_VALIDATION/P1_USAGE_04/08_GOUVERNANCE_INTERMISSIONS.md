# LOT U33 — GOUVERNANCE DE MISSIONS INTERDÉPENDANTES

- Implémentée dans `gouverner_missions_interdependantes` (`obsidia_p1_complex_composition_v1.py`) sur la persistance native `obsidia_p1_client_service_v1.Service`.
- Détecte les ressources partagées entre missions, propage une variation de contrainte aux missions dépendantes (`missions_affectees`, `resultats_obsoletes`) tout en préservant les missions indépendantes (`missions_independantes_preservees`).
- Aucune annulation automatique, aucune interruption de run actif, `execution_authorized = False`.
