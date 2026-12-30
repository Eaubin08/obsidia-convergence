<#
.SYNOPSIS
Rejeu de portabilite D03 autonome sur le poste fixe DESKTOP-SDOG0EL (LOT 03).
- Impose DESKTOP-SDOG0EL comme machine attendue.
- Isole tous les diagnostics optionnels (dont WSL) via ProcessStartInfo pour ne jamais declencher le catch global.
- Utilise exclusivement le kit local (SOURCE_INSTALLATION\assembly\g1_g2_runtime_v1 et QUALIFICATION\tests) apres verification reelle des manifestes et empreintes.
- Aucun fallback Git : si des fichiers manquent, liste les manquants et s'arrete proprement.
- Controle le volume avant copie (< 3 Go) et surveille les ecritures pendant les tests (< 3 Go).
- Verifie le point d'entree natif (p1.py -> obsidia_p1_cli_v1.py) et la conformite du runtime avant execution.
- Isole explicitement la base de sonde maintenance etat (--base dans outDir).
- Conserve tous les rapports et produit l'archive de retour meme en cas d'echec.
#>
param(
    [string]$MachineAttendue = "DESKTOP-SDOG0EL",
    [string]$RuntimeInstalle = "C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME",
    [string]$KitLocal = "C:\Users\Aubin\Desktop\P1_KIT_DEPLOYMENT_01",
    [string]$CommitCible = "b54acc7b2872d4a8f3b91a8594b8f0a799e60fc7"
)

$ErrorActionPreference = "Stop"

function Invoke-OptionalDiag {
    param([string]$FileName, [string]$Arguments)
    try {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $FileName
        $psi.Arguments = $Arguments
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $proc = [System.Diagnostics.Process]::Start($psi)
        $stdout = $proc.StandardOutput.ReadToEnd()
        $stderr = $proc.StandardError.ReadToEnd()
        $proc.WaitForExit()
        return [ordered]@{
            executed = $true
            exit_code = $proc.ExitCode
            stdout = ($stdout -replace "`0", "").Trim()
            stderr = ($stderr -replace "`0", "").Trim()
        }
    } catch {
        return [ordered]@{
            executed = $false
            exit_code = -1
            stdout = ""
            stderr = $_.Exception.Message
        }
    }
}

if ($env:COMPUTERNAME -ne $MachineAttendue) {
    throw "SECURITE : machine courante ($env:COMPUTERNAME) != machine attendue ($MachineAttendue)."
}
if (-not (Test-Path $RuntimeInstalle)) {
    throw "Runtime installe introuvable : $RuntimeInstalle"
}

$p1Py = Join-Path $RuntimeInstalle "p1.py"
$cliNatif = Join-Path $RuntimeInstalle "versions\p1-$($CommitCible.Substring(0,12))\assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py"
$manifesteInstalle = Join-Path $RuntimeInstalle "versions\p1-$($CommitCible.Substring(0,12))\MANIFESTE_PAQUET.json"
if (-not (Test-Path $p1Py) -or -not (Test-Path $cliNatif) -or -not (Test-Path $manifesteInstalle)) {
    throw "Point d'entree natif ou manifeste absent dans $RuntimeInstalle"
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
$sourceMode = "NON_VERIFIE"
$erreurScript = $null
$pytestStats = @{ tests = 0; passed = 0; failures = 0; errors = 0; skipped = 0; collection_errors = 0 }
$manquants = @()

try {
    # 1. Verification du point d'entree natif et de la conformite du runtime avant execution
    $etatAvant = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
    $rcAvant = $LASTEXITCODE
    $etatAvant | Set-Content (Join-Path $outDir "etat_avant_paquet.txt") -Encoding UTF8
    if ($rcAvant -ne 0 -or $etatAvant -notmatch '"etat":\s*"CONFORME"') {
        throw "Runtime installe non conforme avant execution (rc=$rcAvant)"
    }

    # Base explicitement isolee dans $outDir (jamais dans le runtime installe ni dans $PWD)
    $maintProbe = Join-Path $outDir "maint_probe"
    $maintAvant = & python -X utf8 $p1Py fonctions --base $maintProbe maintenance etat 2>&1 | Out-String
    $rcMaint = $LASTEXITCODE
    $maintAvant | Set-Content (Join-Path $outDir "maintenance_avant.txt") -Encoding UTF8

    # 2. Diagnostics optionnels isoles (non bloquants)
    $pyDiag = Invoke-OptionalDiag -FileName "python" -Arguments "-c `"import sys; print(sys.version)`""
    $pytestDiag = Invoke-OptionalDiag -FileName "python" -Arguments "-m pytest --version"
    $wslCmd = Get-Command wsl.exe -ErrorAction SilentlyContinue
    $wslDisp = [bool]$wslCmd
    $wslSys = $false
    $wslDiag = [ordered]@{ executed = $false; exit_code = -1; stdout = ""; stderr = "wsl.exe absent" }
    if ($wslDisp) {
        $wslDiag = Invoke-OptionalDiag -FileName $wslCmd.Source -Arguments "--exec systemctl --user is-system-running"
        if ($wslDiag.exit_code -eq 0 -and ($wslDiag.stdout -match "running|degraded")) {
            $wslSys = $true
        }
    }

    # 3. Verification reelle des sources et tests dans le kit local (aucun fallback Git)
    $srcRt = Join-Path $KitLocal "SOURCE_INSTALLATION\assembly\g1_g2_runtime_v1"
    $srcTests = Join-Path $KitLocal "QUALIFICATION\tests"
    $suites = @(
        "tests/integration/test_p1_reception_transition01_v1.py",
        "tests/integration/test_p1_qualification02_transport_v1.py",
        "tests/integration/test_p1_qualification02_restauration_v1.py"
    )
    $requis = @(
        $srcRt,
        $srcTests,
        (Join-Path $srcRt "obsidia_p1_cli_v1.py"),
        (Join-Path $KitLocal "QUALIFICATION\tests\integration\test_p1_functional01_service_v1.py")
    )
    foreach ($s in $suites) {
        $relTest = $s.Replace("tests/", "").Replace("/", "\")
        $requis += (Join-Path $srcTests $relTest)
    }
    foreach ($req in $requis) {
        if (-not (Test-Path $req)) { $manquants += $req }
    }

    # Verification de provenance et d'empreintes contre MANIFESTE_PAQUET.json du runtime installe
    $mObj = Get-Content $manifesteInstalle -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($mObj.commit -ne $CommitCible) {
        $manquants += "PROVENANCE_COMMIT_INATTENDU:$($mObj.commit)"
    }
    if ($manquants.Count -eq 0) {
        $verifCode = @'
import hashlib, json, pathlib, sys
m = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))
src_root = pathlib.Path(sys.argv[2])
bad = []
for rel, meta in m['fichiers'].items():
    if rel.startswith('assembly/g1_g2_runtime_v1/') and rel.endswith('.py'):
        p = src_root / rel
        if not p.is_file():
            bad.append(f'ABSENT_KIT:{rel}')
        elif hashlib.sha256(p.read_bytes()).hexdigest() != meta[1]:
            bad.append(f'SHA256_DIFF:{rel}')
print(json.dumps(bad))
'@
        $badJson = $verifCode | & python -X utf8 - $manifesteInstalle (Join-Path $KitLocal "SOURCE_INSTALLATION")
        if ($LASTEXITCODE -ne 0) { throw "Echec verification manifeste local" }
        $badList = $badJson | ConvertFrom-Json
        foreach ($b in $badList) { $manquants += $b }
    }

    $diag = [ordered]@{
        machine = $env:COMPUTERNAME
        date_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        python = $pyDiag.stdout
        pytest = $pytestDiag.stdout
        wsl_disponible = $wslDisp
        WSL_SYSTEMCTL_DISPONIBLE = $(if ($wslSys) { "TRUE" } else { "FALSE" })
        wsl_diagnostic = $wslDiag
        runtime_installe = $RuntimeInstalle
        kit_local = $KitLocal
        commit_cible = $CommitCible
    }
    $diag | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $outDir "preconditions.json") -Encoding UTF8

    if ($manquants.Count -gt 0) {
        $manquants | ConvertTo-Json -Depth 3 | Set-Content (Join-Path $outDir "manquants.json") -Encoding UTF8
        throw "Kit local incomplet ou non conforme ($($manquants.Count) ecart(s)) ; aucun fallback Git autorise."
    }
    $sourceMode = "KIT_LOCAL_VERIFIE"

    # Controle du volume avant copie (< 3 Go)
    $tailleKit = ((Get-ChildItem $srcRt -Recurse -File | Measure-Object -Property Length -Sum).Sum) + ((Get-ChildItem $srcTests -Recurse -File | Measure-Object -Property Length -Sum).Sum)
    if ($tailleKit -gt 3GB) {
        throw "Volume du kit local superieur a 3 Go : $tailleKit octets"
    }

    # 4. Copie dans l'espace neuf et unique (SOURCE_INSTALLATION + QUALIFICATION\tests)
    $rtIso = Join-Path $work "assembly\g1_g2_runtime_v1"
    New-Item -ItemType Directory -Force -Path (Split-Path $rtIso) | Out-Null
    Copy-Item -Path $srcRt -Destination $rtIso -Recurse
    $testsDest = Join-Path $rtIso "tests"
    if (-not (Test-Path $testsDest)) { New-Item -ItemType Directory -Path $testsDest | Out-Null }
    Copy-Item -Path (Join-Path $srcTests "*") -Destination $testsDest -Recurse -Force

    if (($freeBefore - (Get-PSDrive C).Free) -gt 3GB) {
        throw "Plafond de 3 Go depasse apres copie."
    }

    # 5. Execution des 3 suites D03 dans l'espace neuf et unique (capture non bloquante)
    $xmlPath = Join-Path $outDir "pytest_report.xml"
    Push-Location $rtIso
    try {
        $prevPref = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $pytestOut = & python -m pytest -v -p no:cacheprovider --junitxml=$xmlPath @suites 2>&1 | Out-String
        $rcPytest = $LASTEXITCODE
        $ErrorActionPreference = $prevPref
        $pytestOut | Set-Content (Join-Path $outDir "pytest_output.txt") -Encoding UTF8
    } finally { Pop-Location }

    if (($freeBefore - (Get-PSDrive C).Free) -gt 3GB) {
        throw "Plafond de 3 Go depasse pendant les tests."
    }

    if (Test-Path $xmlPath) {
        [xml]$x = Get-Content $xmlPath -Encoding UTF8
        $ts = $x.testsuites.testsuite
        if (-not $ts) { $ts = $x.testsuite }
        $t = [int]$ts.tests; $f = [int]$ts.failures; $e = [int]$ts.errors; $sk = [int]$ts.skipped
        $pytestStats = @{ tests = $t; passed = ($t - $f - $e - $sk); failures = $f; errors = $e; skipped = $sk; collection_errors = $e }
    } elseif ($rcPytest -eq 2) {
        $pytestStats.collection_errors = 1
    }
} catch {
    $erreurScript = $_.Exception.Message
    $erreurScript | Set-Content (Join-Path $outDir "erreur_execution.txt") -Encoding UTF8
} finally {
    # 6. Etat apres et archivage meme en cas d'echec
    $etatApres = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
    $rcApres = $LASTEXITCODE
    $etatApres | Set-Content (Join-Path $outDir "etat_apres_paquet.txt") -Encoding UTF8

    $empreintes = @{}
    Get-ChildItem $outDir -File | ForEach-Object {
        $empreintes[$_.Name] = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
    }
    $synthese = [ordered]@{
        schema = "P1_D03_RETOUR_FIXE_V4"
        machine = $env:COMPUTERNAME
        version_runtime = "p1-b54acc7b2872"
        commit_cible = $CommitCible
        source_tests = $sourceMode
        WSL_SYSTEMCTL_DISPONIBLE = $(if ($wslSys) { "TRUE" } else { "FALSE" })
        espace_qualification = $work
        octets_ecrits_estimes = ($freeBefore - (Get-PSDrive C).Free)
        codes_sortie = @{ etat_avant = $rcAvant; maintenance_avant = $rcMaint; pytest = $rcPytest; etat_apres = $rcApres }
        resultats_pytest = $pytestStats
        manquants = $manquants
        erreur_script = $erreurScript
        empreintes_fichiers = $empreintes
    }
    $synthese | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $outDir "SYNTHESE_RETOUR.json") -Encoding UTF8
    Compress-Archive -Path (Join-Path $outDir "*") -DestinationPath $zipRetour -CompressionLevel Optimal
    Write-Output "Archive de retour prete : $zipRetour (SHA256=$((Get-FileHash $zipRetour -Algorithm SHA256).Hash.ToLower()))"
}
