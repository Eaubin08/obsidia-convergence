# Restaurer K1 : procédure du Fondateur

À faire par vous, sur ce compte Windows. Personne d'autre ne doit ouvrir l'archive.

**Avant de commencer.** La clé est protégée par DPAPI : elle ne s'ouvre que sous le compte Windows qui l'a créée. Un autre compte ou un autre poste ne la lira pas.

## 1. Extraire sept fichiers, pas davantage

Dans PowerShell, avec le chemin de votre archive privée à la première ligne :

```powershell
$archive = "CHEMIN\DE\VOTRE\ARCHIVE.zip"
$dest = "C:\Users\User\ObsidiaP1Confiance\Obsidia"
$pre = "p1_native_pre/2cc400452cc04eb1b183cef2f50e9f9f"
$voulus = @(
  "KX108/kernel-hmac-v1.dpapi",
  "$pre/decisions/kxpre-37ca3e8f8137f0d0ce3508f8f420c361.json",
  "$pre/approval_request.json",
  "$pre/execution/approvals/appr-build-ee7baeafe487407c9e86a667e8eb4198/approval.json",
  "$pre/execution/executions/25bb5b8d5be90b91/execution.json",
  "$pre/candidate.patch",
  "$pre/selector/batches/150d87993a4feb71/batch_proposal.json")
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($archive)
foreach ($n in $voulus) {
  $e = $zip.Entries | Where-Object { $_.FullName.Replace('\','/') -eq $n }
  if (-not $e) { "ABSENT : $n"; continue }
  $f = Join-Path $dest $n
  New-Item -ItemType Directory -Force (Split-Path $f) | Out-Null
  [IO.Compression.ZipFileExtensions]::ExtractToFile($e, $f, $false)
  "posé : $n"
}
$zip.Dispose()
```

Ces commandes n'affichent aucun contenu et n'écrasent aucun fichier existant. N'extrayez ni l'archive entière, ni les identités Obsidure : le rejeu n'en a pas besoin.

## 2. Contrôler

```
python obsidia_p1_cli_v1.py fonctions fondateur k1-etat
```

Attendu : emplacement `DEDIE`, sept éléments présents.

## 3. Rejouer

```
python obsidia_p1_cli_v1.py fonctions fondateur k1-rejouer --confirmer
```

## Si le rejeu refuse

| Message | Sens probable | Geste |
|---|---|---|
| empreinte différente | le fichier de l'archive n'est plus celui d'origine : un masquage de jetons a été appliqué à certains petits fichiers avant l'archivage | s'arrêter, ne rien corriger à la main |
| clé illisible | autre compte Windows, ou clé altérée | s'arrêter, ne pas régénérer la clé |
| élément absent | extraction incomplète | reprendre l'étape 1 |

Un échec n'annule pas le reçu historique.

## Après

- Gardez l'archive tant que le rejeu n'a pas réussi. Sa suppression reste votre décision.
- Ne placez jamais ce dossier dans un dépôt, ni dans un espace synchronisé.
