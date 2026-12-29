# Protocole de préparation de la réception C132 (LOT D05)

**Statut** : Kit vérificateur préparé sans secret du Fondateur. **Aucune attestation C132 indépendante reçue ; tout `PRE` reste `HOLD`.**

## Distinction des rôles

- **C26** : témoin monotone anti-rollback de l'état P1.
- **C132** : vérification et attestation des mesures de règles par un tiers indépendant reconnu.
- **K1** : authentification fondatrice.
- **KX108** : autorité exclusive de décision (`KX108_ONLY = TRUE`).

## Kit vérificateur (sans secret)

- Dépôt public au commit candidat vérifié (`b54acc7b2872d4a8f3b91a8594b8f0a799e60fc7`).
- Contrats natifs `assembly/g1_g2_runtime_v1/contracts/` et `scripts/obsidia_p1_admin_cli_v1.py`.
- Commandes (chemins absolus requis) :
  - `admin verifier prepare`
  - `admin verifier review <BUNDLE_JSON>`
  - `admin verifier measurement-challenge --db <DB> --output <CHALLENGE_JSON>`
  - `admin verifier measurement-review <ATTESTATION_JSON>`
  - `admin c132 checkpoint-export` / `witness-request` / `witness-review`

## Contre-épreuves obligatoires (toutes HOLD)

Vérificateur non reconnu, attestation absente, attestation altérée, contexte/portée incompatible, précondition absente.
