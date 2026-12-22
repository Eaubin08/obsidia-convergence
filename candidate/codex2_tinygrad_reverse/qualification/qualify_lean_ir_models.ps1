$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$lean = 'C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe'
if (-not (Test-Path -LiteralPath $lean -PathType Leaf)) { throw 'LEAN_4_36_TOOLCHAIN_NOT_FOUND' }
$files = @(
  (Join-Path $root 'references\formal\IR_BOUNDED_DISTINCTION_PROBE.lean'),
  (Join-Path $root 'references\formal\IR_STRUCTURED_GRAMMAR_MODEL_V2.lean'),
  (Join-Path $root 'references\formal\IR_BINARY_INTERPRETATION_LAWS_V1.lean'),
  (Join-Path $root 'references\formal\IR_WIDTH_INTERPRETATION_LAWS_V1.lean')
)
$results = [System.Collections.Generic.List[string]]::new()
$version = & $lean --version 2>&1
$results.Add("LEAN_VERSION=$version")
foreach ($file in $files) {
  $results.Add("LEAN_FILE=$([IO.Path]::GetFileName($file))")
  $output = & $lean -DwarningAsError=true $file 2>&1
  $code = $LASTEXITCODE
  $results.Add("LEAN_EXIT_CODE=$code")
  if ($null -ne $output) { $results.AddRange([string[]]$output) }
  if ($code -ne 0) { throw "LEAN_QUALIFICATION_FAILED:$file" }
  if ($output -match '\bsorry\b|sorryAx|\badmit\b') { throw "LEAN_FORBIDDEN_PROOF_MARKER:$file" }
  $unexpectedAxiom = $output | Where-Object { $_ -match 'depends on axioms:' -and $_ -notmatch '\[propext\]' }
  if ($unexpectedAxiom) { throw "LEAN_UNEXPECTED_AXIOM_DEPENDENCY:${file}:$unexpectedAxiom" }
  if ([IO.Path]::GetFileName($file) -in @('IR_BINARY_INTERPRETATION_LAWS_V1.lean', 'IR_WIDTH_INTERPRETATION_LAWS_V1.lean') -and
      ($output | Where-Object { $_ -match 'depends on axioms:' })) {
    throw "LEAN_BINARY_MODEL_AXIOM_DEPENDENCY:$file"
  }
  if (Select-String -LiteralPath $file -Pattern '^\s*(sorry|admit|axiom)\b') { throw "LEAN_FORBIDDEN_SOURCE_MARKER:$file" }
}
$text = $results -join "`n"
$outputPath = Join-Path $root 'reports\lean_ir_formal_qualification_20261215.txt'
[IO.File]::WriteAllText($outputPath, $text + "`n", [Text.UTF8Encoding]::new($false))
Write-Output $text
