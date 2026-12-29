# Protocole d'exercice physique C26 (LOT D04)

**Statut** : Préparé et prêt sur la machine principale. **Les essais physiques sur une seconde machine restent `ATTENTE_MACHINE_EXTERNE` (aucun résultat externe inventé).**

## 1. Préparation et transport

- **Composant unique** : `p1_temoin_portable_v1.py` (SHA-256 : `e13ae86d915b1c0ab9419b85cab57b32d1aba64db7a1ea36854fc1531434045b`).
- **Clés** : Générées localement sur le témoin (`11_INSTALLATION_TEMOIN.ps1`), distinctes des clés fondatrices. Aucune clé privée copiée.
- **Transport privilégié** : Échange manuel de fichiers JSON (`demande.json`, `reponse.json`, `defi.json`, `attestation.json`), sans ouvrir aucun port réseau ni modifier le pare-feu.

## 2. Les 10 essais physiques (bases de laboratoire uniquement)

1. Émission d'un défi (`fonctions temoin demande --controle`).
2. Signature du défi par le témoin (`p1_temoin_portable_v1.py attester`).
3. Vérification du reçu (`fonctions temoin fraicheur`).
4. Progression stricte du compteur.
5. Refus d'un ancien défi (`REJEU_NON_EXCLU`).
6. Refus d'un défi déjà consommé.
7. Refus d'une preuve altérée (`ETAT_DU_TEMOIN_ALTERE`).
8. Détection d'une restauration ancienne (`ROLLBACK_SUSPECTE` / `TEMOIN_EN_RECUL`).
9. Comportement lorsque le témoin est indisponible (`INCONNU`, jamais « à jour »).
10. Remplacement et révocation (`fonctions temoin revoquer`).

## 3. Niveaux de qualification C26

| Niveau | Atteint ici | Preuve requise |
|---|---|---|
| C26 simulé | Oui (laboratoire) | Tests unitaires/intégration |
| C26 local | Oui (laboratoire) | Processus séparé sur même poste |
| C26 physiquement séparé | **NON_EXECUTE (`ATTENTE_MACHINE_EXTERNE`)** | Essais 1–10 sur seconde machine physique |
| C26 administrativement indépendant | **NON_EXECUTE (`ATTENTE_INTERVENTION`)** | Tiers indépendant tenant le témoin |
| C26 reconnu par le Fondateur | **NON_EXECUTE (`ATTENTE_INTERVENTION`)** | `fonctions temoin reconnaitre` par le Fondateur |
