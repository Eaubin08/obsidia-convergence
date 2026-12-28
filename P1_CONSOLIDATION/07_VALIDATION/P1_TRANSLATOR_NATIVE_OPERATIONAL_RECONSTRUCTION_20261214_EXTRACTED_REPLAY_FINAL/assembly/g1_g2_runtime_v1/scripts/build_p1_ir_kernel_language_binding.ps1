param(
    [string]$LeanExecutable = "lean"
)

$ErrorActionPreference = "Stop"
$contractDir = (Resolve-Path (Join-Path $PSScriptRoot "..\contracts")).Path
$validationDir = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\P1_CONSOLIDATION\07_VALIDATION")).Path
$historical = Join-Path $contractDir "ObsidiaKernelLanguageBoundaryV1_1.lean"
$binding = Join-Path $contractDir "P1_IR_KERNEL_LANGUAGE_HISTORICAL_BINDING_V1.lean"
$oldOlean = Join-Path $contractDir "ObsidiaKernelLanguageBoundaryV1_1.olean"
$bindingOlean = Join-Path $contractDir "P1_IR_KERNEL_LANGUAGE_HISTORICAL_BINDING_V1.olean"
$logPath = Join-Path $validationDir "P1_IR_KERNEL_LANGUAGE_FORMAL_BUILD_20261214.log"

$previousLeanPath = $env:LEAN_PATH
try {
    & $LeanExecutable "-DwarningAsError=true" "-o" $oldOlean $historical
    if ($LASTEXITCODE -ne 0) { throw "HISTORICAL_LEAN_SOURCE_FAILED:$LASTEXITCODE" }

    $env:LEAN_PATH = if ([string]::IsNullOrWhiteSpace($previousLeanPath)) {
        $contractDir
    } else {
        "$contractDir;$previousLeanPath"
    }
    $output = & $LeanExecutable "-DwarningAsError=true" "-o" $bindingOlean $binding 2>&1
    $exitCode = $LASTEXITCODE
    $logText = ($output | ForEach-Object { $_.ToString() }) -join [Environment]::NewLine
    [IO.File]::WriteAllText($logPath, $logText + [Environment]::NewLine,
        [Text.UTF8Encoding]::new($false))
    if ($exitCode -ne 0) { throw "P1_HISTORICAL_BINDING_FAILED:$exitCode" }
    Write-Output "LEAN_STRICT_BUILD=PASS"
    Write-Output "LEAN_LOG=$logPath"
}
finally {
    $env:LEAN_PATH = $previousLeanPath
}
