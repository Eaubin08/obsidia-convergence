# Procédure B — Installation du témoin extérieur C26 sur une autre machine (LOT R05)

**Règle** : Aucun secret P1, aucune base P1, aucune clé du Fondateur n'est transmis sur la machine témoin.

## 1. Diagnostic initial en lecture seule

```powershell
.\13_DIAGNOSTIC_MACHINE.ps1 -Role Temoin
```
Attendu : `compatible_temoin: true` (Python >= 3.10 et `cryptography`).

## 2. Fichier nécessaire et empreinte

- Fichier unique : `assembly/g1_g2_runtime_v1/p1_temoin_portable_v1.py`
- SHA-256 : `e13ae86d915b1c0ab9419b85cab57b32d1aba64db7a1ea36854fc1531434045b`

```powershell
(Get-FileHash .\p1_temoin_portable_v1.py -Algorithm SHA256).Hash.ToLower()
```

## 3. Configuration, démarrage et vérification

```powershell
$DossierTemoin = "C:\ObsidiaTemoin\etat"
New-Item -ItemType Directory -Force -Path $DossierTemoin | Out-Null
python .\p1_temoin_portable_v1.py initialiser --dossier $DossierTemoin --id temoin:externe-01 --sortie .\fiche_temoin.json
```
Transmettre `fiche_temoin.json` à P1 (jamais le contenu de `$DossierTemoin` qui porte la clé privée Ed25519).

## 4. Fonctionnement, arrêt, diagnostic et restauration

- Le témoin est **sans service réseau** : il s'exécute à la demande sur des fichiers (`recevoir`, `attester`). L'arrêt est immédiat à la fin de chaque commande.
- **Diagnostic** : toute altération d'un octet dans `$DossierTemoin` provoque `ETAT_DU_TEMOIN_ALTERE` lors de `attester` / `fraicheur`.
- **Restauration** : ne JAMAIS restaurer `$DossierTemoin` à un état antérieur (cela déclenche `TEMOIN_EN_RECUL`). En cas de perte de la machine témoin, initialiser un nouveau témoin et consigner le transfert de rôle sur P1.
