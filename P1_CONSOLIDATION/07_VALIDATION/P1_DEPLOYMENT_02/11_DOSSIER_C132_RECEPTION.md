# Dossier de réception C132 (LOT 04)

**Statut** : Kit vérificateur consolidé sans secret. **Aucune attestation C132 indépendante reçue ; aucun `PRE ALLOW` produit ; `KX108_ONLY = TRUE`, `RELEASE = HOLD`.**

## Séparation stricte C26 / C132
- **C26** : continuité et monotonie de l'état (témoin anti-rollback). La réussite physique de C26 (`D04`) ne vaut pas qualification de C132.
- **C132** : vérification des conditions et mesures attestées nécessaires à la chaîne souveraine KX108 par un tiers indépendant reconnu.

## Kit et contrats repris
- Contrats natifs : `assembly/g1_g2_runtime_v1/contracts/` et `scripts/obsidia_p1_admin_cli_v1.py`.
- Procédure d'installation / vérification : `P1_DEPLOYMENT_01/17_PROTOCOLE_C132.md` et `P1_RECEPTION_TRANSITION_01/12_PROTOCOLE_C132_VERIFICATEUR.md`.
- Commandes : `admin verifier prepare`, `review`, `measurement-challenge`, `measurement-review`, et `admin c132 checkpoint-export`, `witness-request`, `witness-review`.
- Contre-épreuves disponibles : tout défaut d'émetteur, de portée, de nonce ou de fraîcheur maintient `HOLD` (`G11`).
- Actes restant à accomplir par une personne habilitée : choix du vérificateur tiers indépendant, reconnaissance personnelle de sa clé par le Fondateur, émission d'une attestation fraîche liée au commit publié.
