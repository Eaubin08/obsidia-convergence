<#
.SYNOPSIS
Installation et initialisation du temoin C26 portable sur une machine dediee (LOT D04.A).
Ne copie aucune cle privee existante ; genere une cle Ed25519 propre au temoin.
#>
param(
    [Parameter(Mandatory=$true)][string]$TemoinPy,
    [Parameter(Mandatory=$true)][string]$DossierEtat,
    [Parameter(Mandatory=$true)][string]$TemoinId,
    [Parameter(Mandatory=$true)][string]$FicheSortie,
    [string]$Sha256Attendu = "e13ae86d915b1c0ab9419b85cab57b32d1aba64db7a1ea36854fc1531434045b"
)

$ErrorActionPreference = "Stop"
$got = (Get-FileHash -Path $TemoinPy -Algorithm SHA256).Hash.ToLower()
if ($got -ne $Sha256Attendu.ToLower()) {
    throw "Empreinte SHA-256 du temoin non conforme : $got != $Sha256Attendu"
}
New-Item -ItemType Directory -Force -Path $DossierEtat | Out-Null
& python -X utf8 $TemoinPy initialiser --dossier $DossierEtat --id $TemoinId --sortie $FicheSortie
if ($LASTEXITCODE -ne 0) { throw "Echec initialisation du temoin C26" }
Write-Output "Temoin initialise. Transmettre uniquement $FicheSortie vers P1 (jamais $DossierEtat)."
