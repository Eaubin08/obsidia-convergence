param(
    [string]$OutputDirectory = '',
    [string]$PythonCommand = 'python'
)
$ErrorActionPreference = 'Stop'
$repoRoot = $PSScriptRoot
$runtimeRoot = Join-Path $repoRoot 'assembly\g1_g2_runtime_v1'
$build06Cli = Join-Path $runtimeRoot 'obsidia_product_authenticated_admin_v1.py'
$build05Script = Join-Path $repoRoot 'RUN_P1_ADMIN_DEMO.ps1'
$sourceInput = Join-Path $repoRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json'
if ([string]::IsNullOrWhiteSpace($OutputDirectory)) {
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
    $OutputDirectory = Join-Path $repoRoot ("P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD06\DEMO_RUN_$stamp")
}
$out = [System.IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $out) { throw 'OUTPUT_DIRECTORY_EXISTS' }
if (-not (Test-Path -LiteralPath $build06Cli -PathType Leaf)) { throw 'BUILD06_CLI_NOT_FOUND' }
if (-not (Test-Path -LiteralPath $build05Script -PathType Leaf)) { throw 'BUILD05_DEMO_RUNNER_NOT_FOUND' }
if (-not (Test-Path -LiteralPath $sourceInput -PathType Leaf)) { throw 'SYNTHETIC_BUILD05_INPUT_NOT_FOUND' }
$null = New-Item -ItemType Directory -Path $out
$build06Out = Join-Path $out 'BUILD06_OBSERVED'
$build06Lines = & $PythonCommand $build06Cli demo --input $sourceInput --output-directory $build06Out 2>&1
$build06Code = $LASTEXITCODE
$build06Text = ($build06Lines | Out-String).TrimEnd()
[System.IO.File]::WriteAllText((Join-Path $out 'BUILD06_CLI_TRANSCRIPT.txt'), $build06Text, [System.Text.UTF8Encoding]::new($false))
if ($build06Code -ne 0) { throw "BUILD06_DEMO_FAILED: exit=$build06Code" }
$build05Out = Join-Path $out 'BUILD05_REPLAY'
$build05Lines = & $build05Script -OutputDirectory $build05Out -PythonCommand $PythonCommand 2>&1
$build05Code = $LASTEXITCODE
$build05Text = ($build05Lines | Out-String).TrimEnd()
[System.IO.File]::WriteAllText((Join-Path $out 'BUILD05_REPLAY_TRANSCRIPT.txt'), $build05Text, [System.Text.UTF8Encoding]::new($false))
if ($build05Code -ne 0) { throw "BUILD05_REPLAY_FAILED: exit=$build05Code" }
Write-Output "BUILD06 observed scenarios: $((Get-Content -LiteralPath (Join-Path $build06Out 'BUILD06_DEMO_OBSERVED.json') -Raw | ConvertFrom-Json).scenario_count)"
Write-Output "BUILD05 real CLI steps: $((Get-ChildItem -LiteralPath $build05Out -Filter 'STEP_*.txt').Count)"
Write-Output "Synthetic-only; no external authentication, registry write, permission, mandate activation, or execution."
Write-Output "Evidence: $out"

