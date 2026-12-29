# Procédure A — Installation du runtime P1 sur une autre machine (LOT R05)

**Règle** : Ne pas copier l'intégralité du patrimoine Obsidia. Ne jamais transmettre les clés privées, le dossier de confiance du Fondateur (`ObsidiaP1Confiance`), les archives sensibles ou le paquet protégé sur un espace public.

## 1. Diagnostic initial en lecture seule

```powershell
.\13_DIAGNOSTIC_MACHINE.ps1 -Role Runtime
```

Prérequis : Python >= 3.10, `cryptography`, >= 1 Go libre. Pour le bac à sable Obsidure : WSL2 avec `systemd --user` actif (`compatible_bac_a_sable: true`), `unshare`, `pivot_root`, `setpriv`, `prlimit`, `python3`.

## 2. Fichiers nécessaires et empreinte

Paquet minimal produit par `obsidia_p1_package_v1.py` (référence Q02 : 2 701 fichiers, ~26,1 Mo compressé, ~68,7 Mo déplié ; empreinte SHA-256 vérifiée avant dépliage par `certutil -hashfile P1.zip SHA256`).

## 3. Installation et configuration

```powershell
# 1. Vérifier l'empreinte du paquet transmis par canal séparé
certutil -hashfile P1.zip SHA256
# 2. Déplier dans un dossier dédié hors OneDrive/AppData (ex: C:\ObsidiaP1)
Expand-Archive -Path .\P1.zip -DestinationPath C:\ObsidiaP1
cd C:\ObsidiaP1\assembly\g1_g2_runtime_v1
# 3. Vérifier l'intégrité du paquet
python .\obsidia_p1_cli_v1.py fonctions paquet etat
```
Attendu : `CONFORME`.

## 4. Démarrage, vérification, arrêt

```powershell
# Sur le poste local uniquement :
python .\obsidia_p1_cli_v1.py fonctions zones
python .\obsidia_p1_cli_v1.py fonctions maintenance etat
# Service client réseau (hors du poste, TLS obligatoire) :
python -m apps.p1_governance_console.backend.server --host <IP_ECOUTE> --clients-seulement --tls-cert <CERT_PEM> --tls-cle <KEY_PEM>
```
Arrêt propre : `Ctrl+C` (déclenche `app.router.on_shutdown` -> `Service.fermer()`, libérant les places de session de l'instance sans perte de journal).

## 5. Diagnostic et restauration

- En cas d'alerte `ETAT_RESTAURE_NON_RECONNU` : vérifier si une ancienne base a été recopiée ou si le dossier a été déplacé ; réappliquer les révocations puis `fonctions sauvegarde reconnaitre`.
- Restauration depuis sauvegarde vérifiée : `fonctions sauvegarde restaurer <ARCHIVE>`, puis `fonctions sauvegarde reconnaitre` avec motif écrit.
- Rappel transmission : inscrire la nouvelle personne exploitante avec ses propres droits et retirer ceux de la précédente.
