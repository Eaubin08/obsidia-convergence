<#
.SYNOPSIS
Diagnostic initial en lecture seule pour verifier la compatibilite d'une machine (Runtime P1 ou Temoin C26).
Ne modifie rien sur le poste.
#>
param(
    [ValidateSet("Runtime", "Temoin", "Complet")]
    [string]$Role = "Complet"
)

$ErrorActionPreference = "SilentlyContinue"
$resultat = [ordered]@{
    schema = "P1_DIAGNOSTIC_MACHINE_V1"
    date_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    role_demande = $Role
    machine = $env:COMPUTERNAME
    utilisateur = $env:USERNAME
    os = (Get-CimInstance Win32_OperatingSystem).Caption
    memoire_libre_mo = [math]::Round(((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024), 1)
    disque_libre_go = [math]::Round(((Get-PSDrive C).Free / 1GB), 2)
    python_version = $null
    python_ok = $false
    cryptography_ok = $false
    git_ok = $false
    wsl_systemd_ok = $false
    outils_confinement_wsl = $false
    compatible_temoin = $false
    compatible_runtime_base = $false
    compatible_bac_a_sable = $false
}

$pyVer = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}')" 2>$null
if ($LASTEXITCODE -eq 0 -and $pyVer) {
    $resultat.python_version = $pyVer.Trim()
    $parts = $resultat.python_version.Split(".")
    if ([int]$parts[0] -gt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -ge 10)) {
        $resultat.python_ok = $true
    }
}

& python -c "import cryptography" 2>$null
if ($LASTEXITCODE -eq 0) { $resultat.cryptography_ok = $true }

& git --version 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) { $resultat.git_ok = $true }

if ($Role -ne "Temoin") {
    $sysState = & wsl --exec systemctl --user is-system-running 2>$null
    if ($LASTEXITCODE -eq 0 -and ($sysState -match "running|degraded")) {
        $resultat.wsl_systemd_ok = $true
    }
    $bins = & wsl --exec sh -c "command -v unshare >/dev/null && command -v pivot_root >/dev/null && command -v setpriv >/dev/null && command -v prlimit >/dev/null && command -v python3 >/dev/null && echo OK" 2>$null
    if ($LASTEXITCODE -eq 0 -and $bins -match "OK") {
        $resultat.outils_confinement_wsl = $true
    }
}

$resultat.compatible_temoin = ($resultat.python_ok -and $resultat.cryptography_ok)
$resultat.compatible_runtime_base = ($resultat.python_ok -and $resultat.cryptography_ok -and $resultat.disque_libre_go -ge 1)
$resultat.compatible_bac_a_sable = ($resultat.compatible_runtime_base -and $resultat.wsl_systemd_ok -and $resultat.outils_confinement_wsl)

$resultat | ConvertTo-Json -Depth 4
