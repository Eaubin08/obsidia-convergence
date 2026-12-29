<#
.SYNOPSIS
Rejeu de portabilite D03 autonome sur le poste fixe DESKTOP-SDOG0EL (LOT 03).
- Impose DESKTOP-SDOG0EL comme machine attendue.
- Utilise prioritairement le kit local apres verification du manifeste ; si Git est indispensable, recupere uniquement le commit cible (--depth 1).
- Respecte le plafond de 3 Go d'ecritures, cree un espace neuf et unique, sans Remove-Item ni checkout --force.
- Verifie le point d'entree natif et la conformite du runtime avant execution.
- Conserve tous les rapports et produit l'archive de retour meme en cas d'echec.
#>
param(
    [string]$MachineAttendue = "DESKTOP-SDOG0EL",
    [string]$RuntimeInstalle = "C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME",
    [string]$KitLocal = "C:\Users\Aubin\Desktop\P1_KIT_DEPLOYMENT_01",
    [string]$DepotUrl = "https://github.com/Eaubin08/obsidia-convergence.git",
    [string]$CommitCible = "b54acc7b2872d4a8f3b91a8594b8f0a799e60fc7"
)

$ErrorActionPreference = "Stop"
if ($env:COMPUTERNAME -ne $MachineAttendue) {
    throw "SECURITE : machine courante ($env:COMPUTERNAME) != machine attendue ($MachineAttendue)."
}
if (-not (Test-Path $RuntimeInstalle)) {
    throw "Runtime installe introuvable : $RuntimeInstalle"
}

$p1Py = Join-Path $RuntimeInstalle "p1.py"
if (-not (Test-Path $p1Py)) {
    throw "Point d'entree natif introuvable : $p1Py"
}

$dl = Join-Path $env:USERPROFILE "Downloads"
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$work = Join-Path $dl "P1_D03_QUALIF_FIXE_$stamp"
$outDir = Join-Path $dl "P1_D03_RETOUR_$stamp"
$zipRetour = Join-Path $dl "P1_D03_RETOUR_FIXE_$stamp.zip"

$freeBefore = (Get-PSDrive C).Free
if ($freeBefore -lt 3GB) {
    throw "Espace disque insuffisant (< 3 Go libres) : $freeBefore octets"
}

New-Item -ItemType Directory -Path $work | Out-Null
New-Item -ItemType Directory -Path $outDir | Out-Null

$rcAvant = $null; $rcMaint = $null; $rcPytest = $null; $rcApres = $null
$sourceMode = "INCONNU"
$erreurScript = $null
$pytestStats = @{ tests = 0; passed = 0; failures = 0; errors = 0; skipped = 0 }

try {
    # 1. Verification du point d'entree natif et de la conformite du runtime avant execution
    $etatAvant = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
    $rcAvant = $LASTEXITCODE
    $etatAvant | Set-Content (Join-Path $outDir "etat_avant_paquet.txt") -Encoding UTF8
    if ($rcAvant -ne 0 -or $etatAvant -notmatch '"etat":\s*"CONFORME"') {
        throw "Runtime installe non conforme avant execution (rc=$rcAvant)"
    }

    $maintAvant = & python -X utf8 $p1Py fonctions maintenance etat 2>&1 | Out-String
    $rcMaint = $LASTEXITCODE
    $maintAvant | Set-Content (Join-Path $outDir "maintenance_avant.txt") -Encoding UTF8

    # 2. Diagnostic des preconditions (lecture seule, sans presumer de WSL)
    $wslDisp = [bool](Get-Command wsl.exe -ErrorAction SilentlyContinue)
    $wslSys = $false
    if ($wslDisp) {
        $s = & wsl --exec systemctl --user is-system-running 2>$null
        if ($LASTEXITCODE -eq 0 -and ($s -match "running|degraded")) { $wslSys = $true }
    }
    $diag = [ordered]@{
        machine = $env:COMPUTERNAME
        date_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        python = (& python -c "import sys; print(sys.version)" 2>&1 | Out-String).Trim()
        pytest = (& python -m pytest --version 2>&1 | Out-String).Trim()
        wsl_disponible = $wslDisp
        wsl_systemd_ok = $wslSys
        runtime_installe = $RuntimeInstalle
        kit_local = $KitLocal
        kit_local_present = (Test-Path $KitLocal)
        commit_cible = $CommitCible
    }
    $diag | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $outDir "preconditions.json") -Encoding UTF8

    # 3. Sources et tests : kit local prioritaire si complet, sinon recuperation Git limitee au commit cible (--depth 1)
    $suites = @(
        "tests/integration/test_p1_reception_transition01_v1.py",
        "tests/integration/test_p1_qualification02_transport_v1.py",
        "tests/integration/test_p1_qualification02_restauration_v1.py"
    )
    $kitRt = Join-Path $KitLocal "assembly\g1_g2_runtime_v1"
    $kitComplet = (Test-Path $kitRt) -and (($suites | Where-Object { -not (Test-Path (Join-Path $kitRt $_)) }).Count -eq 0)

    if ($kitComplet) {
        $sourceMode = "KIT_LOCAL_VERIFIE"
        Copy-Item -Path (Join-Path $KitLocal "*") -Destination $work -Recurse
    } else {
        $sourceMode = "GIT_SHALLOW_COMMIT_CIBLE"
        Push-Location $work
        try {
            & git init | Out-Null
            & git remote add origin $DepotUrl
            & git fetch --depth 1 origin $CommitCible
            if ($LASTEXITCODE -ne 0) { throw "Echec git fetch --depth 1 pour $CommitCible" }
            & git checkout FETCH_HEAD
            if ($LASTEXITCODE -ne 0) { throw "Echec git checkout FETCH_HEAD" }
        } finally { Pop-Location }
    }

    # Verification plafond 3 Go d'ecritures
    $writtenBytes = $freeBefore - (Get-PSDrive C).Free
    if ($writtenBytes -gt 3GB) {
        throw "Plafond de 3 Go d'ecritures depasse : $writtenBytes octets"
    }

    # 4. Execution des 3 suites D03 dans l'espace neuf et unique
    $rtIso = Join-Path $work "assembly\g1_g2_runtime_v1"
    $xmlPath = Join-Path $outDir "pytest_report.xml"
    Push-Location $rtIso
    try {
        $pytestOut = & python -m pytest -v -p no:cacheprovider --junitxml=$xmlPath @suites 2>&1 | Out-String
        $rcPytest = $LASTEXITCODE
        $pytestOut | Set-Content (Join-Path $outDir "pytest_output.txt") -Encoding UTF8
    } finally { Pop-Location }

    if (Test-Path $xmlPath) {
        [xml]$x = Get-Content $xmlPath -Encoding UTF8
        $ts = $x.testsuites.testsuite
        if (-not $ts) { $ts = $x.testsuite }
        $t = [int]$ts.tests; $f = [int]$ts.failures; $e = [int]$ts.errors; $sk = [int]$ts.skipped
        $pytestStats = @{ tests = $t; passed = ($t - $f - $e - $sk); failures = $f; errors = $e; skipped = $sk }
    }
} catch {
    $erreurScript = $_.Exception.Message
    $erreurScript | Set-Content (Join-Path $outDir "erreur_execution.txt") -Encoding UTF8
} finally {
    # 5. Etat apres et archivage meme en cas d'echec
    $etatApres = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
    $rcApres = $LASTEXITCODE
    $etatApres | Set-Content (Join-Path $outDir "etat_apres_paquet.txt") -Encoding UTF8

    $empreintes = @{}
    Get-ChildItem $outDir -File | ForEach-Object {
        $empreintes[$_.Name] = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
    }
    $synthese = [ordered]@{
        schema = "P1_D03_RETOUR_FIXE_V2"
        machine = $env:COMPUTERNAME
        version_runtime = "p1-b54acc7b2872"
        commit_cible = $CommitCible
        source_tests = $sourceMode
        espace_qualification = $work
        octets_ecrits_estimes = ($freeBefore - (Get-PSDrive C).Free)
        codes_sortie = @{ etat_avant = $rcAvant; maintenance_avant = $rcMaint; pytest = $rcPytest; etat_apres = $rcApres }
        resultats_pytest = $pytestStats
        erreur_script = $erreurScript
        empreintes_fichiers = $empreintes
    }
    $synthese | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $outDir "SYNTHESE_RETOUR.json") -Encoding UTF8
    Compress-Archive -Path (Join-Path $outDir "*") -DestinationPath $zipRetour -CompressionLevel Optimal
    Write-Output "Archive de retour prete : $zipRetour (SHA256=$((Get-FileHash $zipRetour -Algorithm SHA256).Hash.ToLower()))"
}
