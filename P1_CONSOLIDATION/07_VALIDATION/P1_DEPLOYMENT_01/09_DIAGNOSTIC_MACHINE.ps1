<#
.SYNOPSIS
Diagnostic initial en lecture seule (LOT D02.B).
Ne collecte aucun secret, ne scanne pas le reseau, ne modifie rien globalement.
#>
param(
    [ValidateSet("Runtime", "Temoin", "Verificateur", "Complet")]
    [string]$Role = "Complet",
    [string]$SortieJson = ""
)

$ErrorActionPreference = "SilentlyContinue"
$osInfo = Get-CimInstance Win32_OperatingSystem
$csInfo = Get-CimInstance Win32_ComputerSystem

$resultat = [ordered]@{
    schema = "P1_DIAGNOSTIC_MACHINE_V2"
    date_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    role_demande = $Role
    machine = $env:COMPUTERNAME
    utilisateur = $env:USERNAME
    os = $osInfo.Caption
    architecture = $csInfo.SystemType
    memoire_libre_mo = [math]::Round(($osInfo.FreePhysicalMemory / 1024), 1)
    memoire_totale_mo = [math]::Round(($osInfo.TotalVisibleMemorySize / 1024), 1)
    disque_libre_go = [math]::Round(((Get-PSDrive C).Free / 1GB), 2)
    python_version = $null
    python_ok = $false
    dependances = [ordered]@{
        cryptography = $false
        jsonschema = $false
        fastapi = $false
        uvicorn = $false
        pytest = $false
    }
    git_version = $null
    git_ok = $false
    wsl_disponible = $false
    wsl_systemd_ok = $false
    outils_confinement_wsl = $false
    mecanisme_crypto_ed25519 = $false
    connectivite_declaree = "HORS_LIGNE_FICHIERS"
    compatible_temoin_c26 = $false
    compatible_runtime_base = $false
    compatible_bac_a_sable = $false
    compatible_verificateur_c132 = $false
    limitations = @()
}

$pyVer = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')" 2>$null
if ($LASTEXITCODE -eq 0 -and $pyVer) {
    $resultat.python_version = $pyVer.Trim()
    $parts = $resultat.python_version.Split(".")
    if ([int]$parts[0] -gt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 11)) {
        $resultat.python_ok = $true
    }
}

$depOut = & python -c "import importlib.util, json; mods=['cryptography','jsonschema','fastapi','uvicorn','pytest']; print(json.dumps({m: importlib.util.find_spec(m) is not None for m in mods}))" 2>$null
if ($LASTEXITCODE -eq 0 -and $depOut) {
    $deps = $depOut | ConvertFrom-Json
    foreach ($k in @("cryptography","jsonschema","fastapi","uvicorn","pytest")) {
        $resultat.dependances[$k] = [bool]$deps.$k
    }
}

& python -c "from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey" 2>$null
if ($LASTEXITCODE -eq 0) { $resultat.mecanisme_crypto_ed25519 = $true }

$gitVer = & git --version 2>$null
if ($LASTEXITCODE -eq 0 -and $gitVer) {
    $resultat.git_version = $gitVer.Trim()
    $resultat.git_ok = $true
}

if ($Role -in @("Runtime", "Complet")) {
    if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
        $resultat.wsl_disponible = $true
        $sysState = & wsl --exec systemctl --user is-system-running 2>$null
        if ($LASTEXITCODE -eq 0 -and ($sysState -match "running|degraded")) {
            $resultat.wsl_systemd_ok = $true
        }
        $bins = & wsl --exec sh -c "command -v unshare >/dev/null && command -v pivot_root >/dev/null && command -v setpriv >/dev/null && command -v prlimit >/dev/null && command -v python3 >/dev/null && echo OK" 2>$null
        if ($LASTEXITCODE -eq 0 -and $bins -match "OK") {
            $resultat.outils_confinement_wsl = $true
        }
    }
}

$resultat.compatible_temoin_c26 = ($resultat.python_ok -and $resultat.dependances.cryptography -and $resultat.mecanisme_crypto_ed25519)
$resultat.compatible_runtime_base = ($resultat.python_ok -and $resultat.dependances.cryptography -and $resultat.dependances.jsonschema -and $resultat.disque_libre_go -ge 1)
$resultat.compatible_bac_a_sable = ($resultat.compatible_runtime_base -and $resultat.wsl_systemd_ok -and $resultat.outils_confinement_wsl)
$resultat.compatible_verificateur_c132 = ($resultat.python_ok -and $resultat.dependances.cryptography -and $resultat.git_ok)

if (-not $resultat.compatible_bac_a_sable -and $Role -in @("Runtime", "Complet")) {
    $resultat.limitations += "Bac a sable Obsidure indisponible (WSL2 systemd utilisateur ou outils manquants) : candidats inconnus refuses."
}
if ($resultat.memoire_libre_mo -lt 1500) {
    $resultat.limitations += "Memoire libre inferieure a 1,5 Go : eviter les series lourdes."
}

$json = $resultat | ConvertTo-Json -Depth 5
if ($SortieJson) {
    $json | Set-Content -Path $SortieJson -Encoding UTF8
}
$json
