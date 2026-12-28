[CmdletBinding()]
param(
    [ValidateSet('Check', 'Init', 'Evidence', 'Blockers', 'Resume', 'P1Regression', 'Regression')]
    [string]$Mode = 'Check',
    [string[]]$PytestArgs = @()
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

# Resolve every path from this script. The caller's current directory is irrelevant.
$scriptDir = Split-Path -Parent $PSCommandPath
$consolidationRoot = (Resolve-Path (Join-Path $scriptDir '..')).Path
$repoRoot = (Resolve-Path (Join-Path $consolidationRoot '..')).Path
$runtimeRoot = Join-Path $repoRoot 'assembly\g1_g2_runtime_v1'
$referenceConfigPath = Join-Path $consolidationRoot '02_ARCHITECTURE\CONFIGURATION_REFERENCE_CANDIDATE.json'
$checkpointPath = Join-Path $scriptDir 'CHECKPOINT_GLOBAL.json'
$proofIndexPath = Join-Path $consolidationRoot '04_PREUVES\INDEX_DES_PREUVES.json'
$blockersPath = Join-Path $consolidationRoot '09_CLOTURE\BLOCAGES_REELS_RESTANTS.md'
$adminCliPath = Join-Path $runtimeRoot 'scripts\obsidia_p1_admin_cli_v1.py'
$lockPath = Join-Path $scriptDir 'requirements-p1-candidate.lock'
$venvRoot = Join-Path $consolidationRoot '.candidate-venv-py313'
$venvPython = Join-Path $venvRoot 'Scripts\python.exe'
$validationRoot = Join-Path $consolidationRoot '07_VALIDATION'

function Stop-P1([string]$Message) {
    [Console]::Error.WriteLine("P1 ENTRYPOINT HOLD: $Message")
    exit 2
}

function Get-Sha256([string]$Path) {
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

foreach ($required in @($runtimeRoot, $referenceConfigPath, $checkpointPath, $lockPath, $proofIndexPath, $blockersPath, $adminCliPath)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf) -and -not (Test-Path -LiteralPath $required -PathType Container)) {
        Stop-P1 "élément requis absent: $required"
    }
}

$branch = (& git -C $repoRoot branch --show-current 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0) { Stop-P1 'git branch --show-current a échoué.' }
$head = (& git -C $repoRoot rev-parse HEAD 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0) { Stop-P1 'git rev-parse HEAD a échoué.' }
if ($branch -ne 'repair/p1-governed-build-convergence') { Stop-P1 "branche inattendue: $branch" }
if ($head -ne '064c3e87192b84cb9d7bea2770ac70c83f8f8882') { Stop-P1 "HEAD inattendu: $head" }

$config = Get-Content -LiteralPath $referenceConfigPath -Raw | ConvertFrom-Json
foreach ($entry in $config.config_manifests) {
    $manifestPath = Join-Path $repoRoot ($entry.path -replace '/', '\\')
    if (-not (Test-Path -LiteralPath $manifestPath -PathType Leaf)) { Stop-P1 "manifeste absent: $($entry.path)" }
    $actualBytes = (Get-Item -LiteralPath $manifestPath).Length
    $actualHash = Get-Sha256 $manifestPath
    if ($actualBytes -ne [int64]$entry.bytes -or $actualHash -ne $entry.sha256) {
        Stop-P1 "empreinte/longueur divergente: $($entry.path)"
    }
}

$launcher = Get-Command py -ErrorAction SilentlyContinue
if (-not $launcher) { Stop-P1 'Python launcher py absent.' }
$pythonVersion = ((& py -3.13 -c 'import sys; print(sys.version_info[0],sys.version_info[1],sys.version_info[2])' 2>&1 | Out-String).Trim() -replace '\s+', '.')
if ($LASTEXITCODE -ne 0 -or $pythonVersion -ne '3.13.3') { Stop-P1 "Python 3.13.3 requis, trouvé: $pythonVersion" }

if ($Mode -eq 'Init') {
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        if (Test-Path -LiteralPath $venvRoot) { Stop-P1 "dossier d'environnement présent mais invalide: $venvRoot (aucun effacement automatique)" }
        & py -3.13 -m venv $venvRoot
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPython -PathType Leaf)) { Stop-P1 'création du venv impossible.' }
    }
    & $venvPython -m pip install --disable-pip-version-check --requirement $lockPath
    if ($LASTEXITCODE -ne 0) { Stop-P1 'installation du lock candidat échouée.' }
}

if ($Mode -eq 'Check' -and -not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    Stop-P1 "environnement candidat non initialisé; exécuter ce script avec -Mode Init."
}

if ($Mode -ne 'Check' -or (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) { Stop-P1 'interpréteur candidat absent.' }
    $venvConfig = Get-Content -LiteralPath (Join-Path $venvRoot 'pyvenv.cfg') -Raw
    if ($venvConfig -notmatch '(?im)^include-system-site-packages\s*=\s*false\s*$') {
        Stop-P1 'le venv doit exclure les paquets globaux (include-system-site-packages=false).'
    }
    $venvVersion = ((& $venvPython -c 'import sys; print(sys.version_info[0],sys.version_info[1],sys.version_info[2])' 2>&1 | Out-String).Trim() -replace '\s+', '.')
    if ($LASTEXITCODE -ne 0 -or $venvVersion -ne '3.13.3') { Stop-P1 "interpréteur venv inattendu: $venvVersion" }
    & $venvPython -m pip check
    if ($LASTEXITCODE -ne 0) { Stop-P1 'pip check candidat échoué.' }
    $installedPackages = @(& $venvPython -m pip freeze --all)
    if ($LASTEXITCODE -ne 0) { Stop-P1 'lecture de la configuration de paquets impossible.' }
    $expectedPackages = @{}
    foreach ($line in Get-Content -LiteralPath $lockPath) {
        if ($line -match '^\s*#' -or [string]::IsNullOrWhiteSpace($line)) { continue }
        if ($line -notmatch '^([^=<>!]+)==([^=<>!]+)$') { Stop-P1 "entrée de lock non verrouillée: $line" }
        $packageName = ($Matches[1].Trim() -replace '[-_.]', '').ToLowerInvariant()
        $expectedVersion = $Matches[2].Trim()
        $expectedPackages[$packageName] = $expectedVersion
        $found = $false
        foreach ($installed in $installedPackages) {
            if ($installed -match '^([^=]+)==([^=]+)$') {
                $installedName = ($Matches[1] -replace '[-_.]', '').ToLowerInvariant()
                if ($installedName -eq $packageName -and $Matches[2] -eq $expectedVersion) { $found = $true; break }
            }
        }
        if (-not $found) {
            Stop-P1 "paquet candidat différent du lock: $line"
        }
    }
    foreach ($installed in $installedPackages) {
        if ($installed -notmatch '^([^=]+)==([^=]+)$') { Stop-P1 "paquet candidat non épinglé: $installed" }
        $installedName = ($Matches[1] -replace '[-_.]', '').ToLowerInvariant()
        if (-not $expectedPackages.ContainsKey($installedName)) {
            Stop-P1 "paquet présent hors lock candidat: $installed"
        }
    }
}

if ($Mode -in @('Evidence', 'Blockers', 'Resume')) {
    if ($Mode -eq 'Evidence') {
        Write-Output '=== INDEX DES PREUVES (références conservées; l’index ne constitue pas une preuve fraîche) ==='
        Get-Content -LiteralPath $proofIndexPath -Raw
    }
    elseif ($Mode -eq 'Blockers') {
        Write-Output '=== BLOCAGES RÉELS RESTANTS ==='
        Get-Content -LiteralPath $blockersPath -Raw
    }
    else {
        $checkpoint = Get-Content -LiteralPath $checkpointPath -Raw | ConvertFrom-Json
        Write-Output "Checkpoint mis à jour: $($checkpoint.updated_utc)"
        Write-Output "Phase la plus récente: $($checkpoint.phases[-1].phase) / $($checkpoint.phases[-1].status)"
        Write-Output "Prochaine action: $($checkpoint.next_action)"
        Write-Output "Preuves: $proofIndexPath"
        Write-Output "Blocages: $blockersPath"
    }

    $previousEnvironment = @{}
    foreach ($name in @('PYTHONPATH', 'PYTHONHOME', 'PYTHONUSERBASE', 'PYTHONNOUSERSITE')) {
        $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    }
    try {
        $env:PYTHONPATH = $runtimeRoot
        Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
        Remove-Item Env:PYTHONUSERBASE -ErrorAction SilentlyContinue
        $env:PYTHONNOUSERSITE = '1'
        Push-Location $runtimeRoot
        & $venvPython $adminCliPath status
        if ($LASTEXITCODE -ne 0) { Stop-P1 'CLI native P1 status a échoué.' }
    }
    finally {
        Pop-Location
        foreach ($name in $previousEnvironment.Keys) {
            [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name], 'Process')
        }
    }
    exit 0
}

if ($Mode -in @('Regression', 'P1Regression')) {
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) { Stop-P1 'initialiser le venv avant Regression.' }
    $previousEnvironment = @{}
    foreach ($name in @('PYTHONPATH', 'PYTHONHOME', 'PYTHONUSERBASE', 'PYTHONNOUSERSITE', 'PYTHONDONTWRITEBYTECODE', 'PYTEST_ADDOPTS', 'TEMP', 'TMP', 'TMPDIR')) {
        $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
    }
    $runId = [Guid]::NewGuid().ToString('N')
    $runTemp = Join-Path $validationRoot ("run-temp-$runId")
    New-Item -ItemType Directory -Path $runTemp | Out-Null
    $env:PYTHONPATH = $runtimeRoot
    Remove-Item Env:PYTHONHOME -ErrorAction SilentlyContinue
    Remove-Item Env:PYTHONUSERBASE -ErrorAction SilentlyContinue
    $env:PYTHONNOUSERSITE = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:PYTEST_ADDOPTS = ''
    $env:TEMP = $runTemp
    $env:TMP = $runTemp
    $env:TMPDIR = $runTemp
    $isP1Regression = $Mode -eq 'P1Regression'
    $logPrefix = if ($isP1Regression) { 'P1_CANDIDATE_REGRESSION' } else { 'P1_GLOBAL_REGRESSION' }
    $logPath = Join-Path $validationRoot "$logPrefix`_$runId.log"
    $testTargets = @('tests')
    if ($isP1Regression) {
        $testTargets = @(
            Get-ChildItem -LiteralPath (Join-Path $runtimeRoot 'tests\integration') -Filter 'test_*.py' -File |
                ForEach-Object { 'tests/integration/' + $_.Name }
        )
    }
    $pytestVector = @('-m', 'pytest', '-q', '--tb=line', '-p', 'no:cacheprovider', '--basetemp', (Join-Path $runTemp 'pytest')) + @($PytestArgs) + $testTargets
    Push-Location $runtimeRoot
    try {
        & $venvPython @pytestVector 2>&1 | Tee-Object -FilePath $logPath
        $pytestExit = $LASTEXITCODE
    }
    finally {
        Pop-Location
        foreach ($name in $previousEnvironment.Keys) {
            [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name], 'Process')
        }
    }
    Write-Output "Regression mode: $Mode"
    Write-Output "Regression log: $logPath"
    Write-Output "Regression temp root: $runTemp"
    exit $pytestExit
}

$lockHash = Get-Sha256 $lockPath
Write-Output "P1 candidate preconditions: PASS"
Write-Output "Repository: $repoRoot"
Write-Output "Branch / HEAD: $branch / $head"
Write-Output "Runtime: $runtimeRoot"
Write-Output "Python: $pythonVersion"
Write-Output "Lock SHA256: $lockHash"
Write-Output "Mode: $Mode"
