# Protocole C132 — Vérificateur indépendant et mesures (LOT R04)

**Statut** : Mécanismes natifs repris sans reconstruction. **Aucune attestation C132 indépendante reçue ; aucun vérificateur reconnu ; tout PRE reste HOLD.**

C132 (mesure de règles par un tiers indépendant reconnu pour KX108) ne doit jamais être confondu avec C26 (témoin monotone anti-rollback pour l'état P1).

## 1. Composants à transmettre au vérificateur tiers

Le vérificateur travaille sur une copie propre du commit candidat publié (`p1-qualification-02` ou `p1-reception-transition-01` après publication par le Fondateur), sans clé privée ni archive sensible :
- Dépôt public `obsidia-convergence` au commit candidat vérifié.
- Dossier d'examen : `P1_CONSOLIDATION/07_VALIDATION/P1_QUALIFICATION_02/25_DOSSIER_EXAMINATEUR_INDEPENDANT.md` et `29_MANIFESTE_ET_REJEU.json`.
- Contrats et schémas natifs dans `assembly/g1_g2_runtime_v1/contracts/` et `scripts/obsidia_p1_admin_cli_v1.py`.

## 2. Préconditions

1. Commit candidat publié par le Fondateur et empreinte distante vérifiée (`git ls-remote`).
2. Vérificateur tiers physiquement et administrativement indépendant du Fondateur et de l'opérateur évalué.
3. Reconnaissance personnelle de la clé publique du vérificateur par le Fondateur (non effectuée ici).
4. Chemins **absolus** exigés pour toutes les commandes `admin ...`.

## 3. Commandes de préparation, vérification et contre-épreuves

Depuis `assembly/g1_g2_runtime_v1` :

```powershell
# 1. Préparer une demande d'enrôlement de vérificateur (sans mutation d'autorité)
python .\obsidia_p1_cli_v1.py admin verifier prepare --verifier-id <VERIFIER_ID> --machine-id <MACHINE_ID> --scope <SCOPE>

# 2. Relire un bundle de vérificateur reçu (lecture seule, sans enregistrement automatique)
python .\obsidia_p1_cli_v1.py admin verifier review <CHEMIN_ABSOLU_BUNDLE_JSON>

# 3. Préparer un défi de mesure C132 non signé et lié au contexte
python .\obsidia_p1_cli_v1.py admin verifier measurement-challenge --db <CHEMIN_ABSOLU_DB> --output <CHEMIN_ABSOLU_CHALLENGE_JSON>

# 4. Relire l'attestation signée renvoyée par le vérificateur (vérifie émetteur, révocation fraîche, portée, indépendance, provenance, nonce)
python .\obsidia_p1_cli_v1.py admin verifier measurement-review <CHEMIN_ABSOLU_ATTESTATION_JSON>

# 5. Voie registre C132 (checkpoint + témoin C132, distinct de measurement-review)
python .\obsidia_p1_cli_v1.py admin c132 checkpoint-export --db <CHEMIN_ABSOLU_DB> --output <CHEMIN_ABSOLU_CHECKPOINT_JSON>
python .\obsidia_p1_cli_v1.py admin c132 witness-request --checkpoint <CHEMIN_ABSOLU_CHECKPOINT_JSON> --output <CHEMIN_ABSOLU_REQ_JSON>
python .\obsidia_p1_cli_v1.py admin c132 witness-review <CHEMIN_ABSOLU_RECEIPT_JSON>
```

## 4. Entrées, sorties attendues et contre-épreuves

- **Entrée attendue** : bundle d'attestation JSON signé contenant `verifier_id`, `machine_id`, `issuer_id`, `public_key_fingerprint_sha256`, `commit`, `nonce` lié au challenge, portée et mesures.
- **Sortie attendue** : `P1_C132_VERIFIER_REVIEW_V1` / verdict de revue sans mutation d'autorité (`KX108_ONLY = TRUE`).
- **Contre-épreuves obligatoires (chacune DOIT donner HOLD)** :
  1. Attestation rejouée (nonce déjà consommé ou ancien challenge).
  2. Attestation périmée.
  3. Attestation d'une autre portée ou d'un autre commit.
  4. Attestation émise par un vérificateur non reconnu ou révoqué.

## 5. Conditions de reconnaissance et interdits

- **Interdit** : fabriquer une attestation extérieure, fabriquer `PRE ALLOW`, ou appeler KX108 pour contourner une précondition.
- **Reçu** : sortie JSON complète de `measurement-review` avec empreinte SHA-256 du bundle et du commit mesuré, conservée au dossier de preuves.
