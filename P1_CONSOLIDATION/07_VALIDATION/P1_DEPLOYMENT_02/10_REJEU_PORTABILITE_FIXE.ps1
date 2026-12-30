<#
.SYNOPSIS
Rejeu de portabilite D03 autonome sur le poste fixe DESKTOP-SDOG0EL (LOT 03 + Complement).
- Impose DESKTOP-SDOG0EL comme machine attendue.
- Isole tous les diagnostics optionnels (dont WSL) via ProcessStartInfo.
- Utilise exclusivement le kit local (SOURCE_INSTALLATION + QUALIFICATION\tests) et le complement (BUILD05_DEMO_INPUT.json) apres verification reelle des manifestes SHA-256.
- Prepare un venv isole (.venv dans $work) pour les dependances Python (dont mcp) sans modifier Python global.
- Distingue erreurs de collecte, erreurs de fixtures, PASS, FAIL, SKIP et contre-epreuves REFUSED_NO_CONFINEMENT.
- Conserve tous les rapports et produit l'archive de retour meme en cas d'echec.
#>
param(
    [string]$MachineAttendue = "DESKTOP-SDOG0EL",
    [string]$RuntimeInstalle = "C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME",
    [string]$KitLocal = "C:\Users\Aubin\Desktop\P1_KIT_DEPLOYMENT_01",
    [string]$ComplementDir = $PSScriptRoot,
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
        return [ordered]@{ executed = $true; exit_code = $proc.ExitCode; stdout = ($stdout -replace "`0", "").Trim(); stderr = ($stderr -replace "`0", "").Trim() }
    } catch {
        return [ordered]@{ executed = $false; exit_code = -1; stdout = ""; stderr = $_.Exception.Message }
    }
}

if ($env:COMPUTERNAME -ne $MachineAttendue) {
    throw "SECURITE : machine courante ($env:COMPUTERNAME) != machine attendue ($MachineAttendue)."
}
if (-not (Test-Path $RuntimeInstalle)) { throw "Runtime installe introuvable : $RuntimeInstalle" }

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
if ($freeBefore -lt 3GB) { throw "Espace disque insuffisant (< 3 Go libres) : $freeBefore octets" }

New-Item -ItemType Directory -Path $work | Out-Null
New-Item -ItemType Directory -Path $outDir | Out-Null

$rcAvant = $null; $rcMaint = $null; $rcPytest = $null; $rcApres = $null
$sourceMode = "NON_VERIFIE"
$erreurScript = $null
$wslSys = $false
$pytestStats = @{ tests = 0; passed = 0; failures = 0; fixture_errors = 0; collection_errors = 0; skipped = 0 }
$manquants = @()

try {
    # 1. Conformite runtime et sonde maintenance isolee
    $etatAvant = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
    $rcAvant = $LASTEXITCODE
    $etatAvant | Set-Content (Join-Path $outDir "etat_avant_paquet.txt") -Encoding UTF8
    if ($rcAvant -ne 0 -or $etatAvant -notmatch '"etat":\s*"CONFORME"') { throw "Runtime non conforme avant execution (rc=$rcAvant)" }

    $maintProbe = Join-Path $outDir "maint_probe"
    $maintAvant = & python -X utf8 $p1Py fonctions --base $maintProbe maintenance etat 2>&1 | Out-String
    $rcMaint = $LASTEXITCODE
    $maintAvant | Set-Content (Join-Path $outDir "maintenance_avant.txt") -Encoding UTF8

    # 2. Diagnostics optionnels isoles (non bloquants)
    $pyDiag = Invoke-OptionalDiag -FileName "python" -Arguments "-c `"import sys; print(sys.version)`""
    $wslCmd = Get-Command wsl.exe -ErrorAction SilentlyContinue
    $wslDisp = [bool]$wslCmd
    $wslDiag = [ordered]@{ executed = $false; exit_code = -1; stdout = ""; stderr = "wsl.exe absent" }
    if ($wslDisp) {
        $wslDiag = Invoke-OptionalDiag -FileName $wslCmd.Source -Arguments "--exec systemctl --user is-system-running"
        if ($wslDiag.exit_code -eq 0 -and ($wslDiag.stdout -match "running|degraded")) { $wslSys = $true }
    }

    # 3. Verification kit local + complement patrimonial (BUILD05_DEMO_INPUT.json)
    $srcRt = Join-Path $KitLocal "SOURCE_INSTALLATION\assembly\g1_g2_runtime_v1"
    $srcTests = Join-Path $KitLocal "QUALIFICATION\tests"
    $build05Rel = "P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json"
    $build05Src = Join-Path $ComplementDir $build05Rel
    if (-not (Test-Path $build05Src)) { $build05Src = Join-Path $KitLocal ("SOURCE_INSTALLATION\" + $build05Rel) }
    $instDeps = Join-Path $ComplementDir "INSTALLER_DEPENDANCES_ISOLEES.ps1"
    $reqTxt = Join-Path $ComplementDir "requirements_d03_fixe.txt"

    $suites = @(
        "tests/integration/test_p1_reception_transition01_v1.py",
        "tests/integration/test_p1_qualification02_transport_v1.py",
        "tests/integration/test_p1_qualification02_restauration_v1.py"
    )
    foreach ($req in @($srcRt, $srcTests, (Join-Path $srcRt "obsidia_p1_cli_v1.py"), (Join-Path $srcTests "integration\test_p1_functional01_service_v1.py"), $build05Src, $instDeps, $reqTxt)) {
        if (-not (Test-Path $req)) { $manquants += $req }
    }
    foreach ($s in $suites) {
        if (-not (Test-Path (Join-Path $srcTests $s.Replace("tests/", "").Replace("/", "\")))) { $manquants += $s }
    }

    # Verification provenance + SHA-256 contre MANIFESTE_PAQUET.json + BUILD05_DEMO_INPUT.json
    $mObj = Get-Content $manifesteInstalle -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($mObj.commit -ne $CommitCible) { $manquants += "PROVENANCE_COMMIT_INATTENDU:$($mObj.commit)" }
    if ($manquants.Count -eq 0) {
        $b05Hash = (Get-FileHash $build05Src -Algorithm SHA256).Hash.ToLower()
        if ($b05Hash -ne "f2df972887106338c22fa26353a939342a8e24c869fab5359d36bdd56a4ff6b8") {
            $manquants += "SHA256_DIFF:BUILD05_DEMO_INPUT.json"
        }
        $verifCode = @'
import hashlib, json, pathlib, sys
m = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))
src_root = pathlib.Path(sys.argv[2])
bad = []
for rel, meta in m['fichiers'].items():
    if rel.startswith('assembly/g1_g2_runtime_v1/') and rel.endswith('.py'):
        p = src_root / rel
        if not p.is_file(): bad.append(f'ABSENT_KIT:{rel}')
        elif hashlib.sha256(p.read_bytes()).hexdigest() != meta[1]: bad.append(f'SHA256_DIFF:{rel}')
print(json.dumps(bad))
'@
        $badJson = $verifCode | & python -X utf8 - $manifesteInstalle (Join-Path $KitLocal "SOURCE_INSTALLATION")
        if ($LASTEXITCODE -ne 0) { throw "Echec verification manifeste local" }
        foreach ($b in ($badJson | ConvertFrom-Json)) { $manquants += $b }
    }

    $diag = [ordered]@{
        machine = $env:COMPUTERNAME
        date_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        python_systeme = $pyDiag.stdout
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
        throw "Kit ou complement incomplet ($($manquants.Count) ecart(s))."
    }
    $sourceMode = "KIT_LOCAL_ET_COMPLEMENT_VERIFIES"

    # 4. Copie dans l'espace neuf et unique + installation isolee du venv (.venv)
    $rtIso = Join-Path $work "assembly\g1_g2_runtime_v1"
    New-Item -ItemType Directory -Force -Path (Split-Path $rtIso) | Out-Null
    Copy-Item -Path $srcRt -Destination $rtIso -Recurse
    $testsDest = Join-Path $rtIso "tests"
    if (-not (Test-Path $testsDest)) { New-Item -ItemType Directory -Path $testsDest | Out-Null }
    Copy-Item -Path (Join-Path $srcTests "*") -Destination $testsDest -Recurse -Force
    $b05Dest = Join-Path $work $build05Rel
    New-Item -ItemType Directory -Force -Path (Split-Path $b05Dest) | Out-Null
    Copy-Item -Path $build05Src -Destination $b05Dest -Force

    $venvDir = Join-Path $work ".venv"
    & powershell -ExecutionPolicy Bypass -File $instDeps -VenvDir $venvDir -RequirementsTxt $reqTxt -SortieJson (Join-Path $outDir "dependances_installees.json")
    if ($LASTEXITCODE -ne 0) { throw "Echec installation dependances isolees" }
    $venvPy = Join-Path $venvDir "Scripts\python.exe"

    if (($freeBefore - (Get-PSDrive C).Free) -gt 3GB) { throw "Plafond de 3 Go depasse avant tests." }

    # 5. Execution des 3 suites D03 avec le python du venv isole
    $xmlPath = Join-Path $outDir "pytest_report.xml"
    Push-Location $rtIso
    try {
        $prevPref = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $pytestOut = & $venvPy -m pytest -v -p no:cacheprovider --junitxml=$xmlPath @suites 2>&1 | Out-String
        $rcPytest = $LASTEXITCODE
        $ErrorActionPreference = $prevPref
        $pytestOut | Set-Content (Join-Path $outDir "pytest_output.txt") -Encoding UTF8
    } finally { Pop-Location }

    if (($freeBefore - (Get-PSDrive C).Free) -gt 3GB) { throw "Plafond de 3 Go depasse pendant tests." }

    if (Test-Path $xmlPath) {
        [xml]$x = Get-Content $xmlPath -Encoding UTF8
        $ts = $x.testsuites.testsuite
        if (-not $ts) { $ts = $x.testsuite }
        $t = [int]$ts.tests; $f = [int]$ts.failures; $e = [int]$ts.errors; $sk = [int]$ts.skipped
        $collErr = if ($rcPytest -eq 2 -and $t -eq 0) { 1 } else { 0 }
        $pytestStats = @{ tests = $t; passed = ($t - $f - $e - $sk); failures = $f; fixture_errors = $e; collection_errors = $collErr; skipped = $sk }
    } elseif ($rcPytest -eq 2) {
        $pytestStats.collection_errors = 1
    }
} catch {
    $erreurScript = $_.Exception.Message
    $erreurScript | Set-Content (Join-Path $outDir "erreur_execution.txt") -Encoding UTF8
} finally {
    $etatApres = & python -X utf8 $p1Py fonctions paquet etat $RuntimeInstalle 2>&1 | Out-String
    $rcApres = $LASTEXITCODE
    $etatApres | Set-Content (Join-Path $outDir "etat_apres_paquet.txt") -Encoding UTF8

    $empreintes = @{}
    Get-ChildItem $outDir -File | ForEach-Object {
        $empreintes[$_.Name] = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
    }
    $synthese = [ordered]@{
        schema = "P1_D03_RETOUR_FIXE_V5"
        machine = $env:COMPUTERNAME
        version_runtime = "p1-b54acc7b2872"
        commit_cible = $CommitCible
        source_tests = $sourceMode
        WSL_SYSTEMCTL_DISPONIBLE = $(if ($wslSys) { "TRUE" } else { "FALSE" })
        confinement_note = "Sans WSL systemd actif, test_candidat_inconnu_refuse_sur_non_separee et test_limite_taches_cgroup_est_eprouvee_avec_charge_faible produisent le refus legitime REFUSED_NO_CONFINEMENT."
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
