<#
.SYNOPSIS
Rejeu de portabilite D03 autonome sur le poste fixe (LOT 03).
Protege par verification du nom de machine ; place les echanges dans Downloads et produit P1_D03_RETOUR_FIXE.zip.
N'injecte aucun test dans le runtime installe et ne modifie ni WSL, ni les services systeme, ni le pare-feu.
#>
param(
    [string]$MachineAttendue = "",
    [string]$RuntimeInstalle = "C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME",
    [string]$DepotUrl = "https://github.com/Eaubin08/obsidia-convergence.git",
    [string]$CommitCible = "b54acc7b2872d4a8f3b91a8594b8f0a799e60fc7"
)

$ErrorActionPreference = "Stop"
if ($env:COMPUTERNAME -eq "DESKTOP-Q5MD7J7") {
    throw "SECURITE : ce script est reserve au poste fixe, pas au portable ($env:COMPUTERNAME)."
}
if ($MachineAttendue -and ($env:COMPUTERNAME -ne $MachineAttendue)) {
    throw "SECURITE : machine courante ($env:COMPUTERNAME) != machine attendue ($MachineAttendue)."
}
if (-not (Test-Path $RuntimeInstalle)) {
    throw "Runtime installe introuvable : $RuntimeInstalle"
}

$dl = Join-Path $env:USERPROFILE "Downloads"
$work = Join-Path $dl "P1_D03_QUALIF_FIXE_ISOLEE"
$outDir = Join-Path $dl "P1_D03_RETOUR_WORK"
$zipRetour = Join-Path $dl "P1_D03_RETOUR_FIXE.zip"
if (Test-Path $outDir) { Remove-Item -Recurse -Force $outDir }
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

# 1. Etat avant (sans modifier le runtime installe)
$p1Py = Join-Path $RuntimeInstalle "p1.py"
$etatAvant = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
$rcAvant = $LASTEXITCODE
$etatAvant | Set-Content (Join-Path $outDir "etat_avant_paquet.txt") -Encoding UTF8

# 2. Diagnostic des preconditions (lecture seule)
$diag = [ordered]@{
    machine = $env:COMPUTERNAME
    date_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    python = (& python -c "import sys; print(sys.version)" 2>&1 | Out-String).Trim()
    pytest = (& python -m pytest --version 2>&1 | Out-String).Trim()
    wsl_disponible = [bool](Get-Command wsl.exe -ErrorAction SilentlyContinue)
    runtime_installe = $RuntimeInstalle
    commit_cible = $CommitCible
}
$diag | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $outDir "preconditions.json") -Encoding UTF8

# 3. Espace de qualification isole au commit b54acc7b2872d4a8f3b91a8594b8f0a799e60fc7
if (-not (Test-Path $work)) {
    & git clone --no-checkout $DepotUrl $work
    if ($LASTEXITCODE -ne 0) { throw "Echec git clone" }
}
Push-Location $work
try {
    & git fetch origin
    & git checkout --force $CommitCible
    if ($LASTEXITCODE -ne 0) { throw "Echec checkout $CommitCible" }
} finally { Pop-Location }

# 4. Execution des 3 suites D03 dans l'espace isole
$rtIso = Join-Path $work "assembly\g1_g2_runtime_v1"
Push-Location $rtIso
try {
    $pytestOut = & python -m pytest -v -p no:cacheprovider `
        --junitxml=(Join-Path $outDir "pytest_report.xml") `
        tests/integration/test_p1_reception_transition01_v1.py `
        tests/integration/test_p1_qualification02_transport_v1.py `
        tests/integration/test_p1_qualification02_restauration_v1.py 2>&1 | Out-String
    $rcPytest = $LASTEXITCODE
    $pytestOut | Set-Content (Join-Path $outDir "pytest_output.txt") -Encoding UTF8
} finally { Pop-Location }

# 5. Etat apres du runtime installe (doit rester CONFORME, 0 ecart)
$etatApres = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
$rcApres = $LASTEXITCODE
$etatApres | Set-Content (Join-Path $outDir "etat_apres_paquet.txt") -Encoding UTF8

# 6. Synthese, empreintes et limites
$empreintes = @{}
Get-ChildItem $outDir -File | ForEach-Object {
    $empreintes[$_.Name] = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
}
$synthese = [ordered]@{
    schema = "P1_D03_RETOUR_FIXE_V1"
    machine = $env:COMPUTERNAME
    version_runtime = "p1-b54acc7b2872"
    commit_cible = $CommitCible
    codes_sortie = @{ etat_avant = $rcAvant; pytest = $rcPytest; etat_apres = $rcApres }
    limites = @("Sans confinement WSL actif sur le fixe, les essais WSL de test_p1_reception_transition01_v1.py sont ignores (skip) sans modifier WSL.")
    empreintes_fichiers = $empreintes
}
$synthese | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $outDir "SYNTHESE_RETOUR.json") -Encoding UTF8

if (Test-Path $zipRetour) { Remove-Item -Force $zipRetour }
Compress-Archive -Path (Join-Path $outDir "*") -DestinationPath $zipRetour -CompressionLevel Optimal
Write-Output "Archive de retour prete : $zipRetour (SHA256=$((Get-FileHash $zipRetour -Algorithm SHA256).Hash.ToLower()))"
