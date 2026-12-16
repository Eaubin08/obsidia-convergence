param(
    [ValidateSet("TypeScript", "TreeSitter")]
    [string[]]$Family = @("TypeScript", "TreeSitter")
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$deps = Join-Path $root "references\dependencies"
if ($Family -contains "TypeScript") {
    $target = Join-Path $env:TEMP "obsidia-codex2-typescript-6.0.2"
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    npm install --prefix $target --no-save (Join-Path $deps "typescript-6.0.2.tgz")
    if ($LASTEXITCODE -ne 0) { throw "TYPESCRIPT_LOCAL_INSTALL_FAILED" }
    $env:OBSIDIA_TYPESCRIPT_HOME = $target
    Write-Output "OBSIDIA_TYPESCRIPT_HOME=$target"
}
if ($Family -contains "TreeSitter") {
    $venv = Join-Path $root ".venv\Scripts\python.exe"
    & $venv -m pip install --no-index --find-links $deps tree-sitter==0.27.0 tree-sitter-language-pack==2.2.0
    if ($LASTEXITCODE -ne 0) { throw "TREE_SITTER_LOCAL_INSTALL_FAILED" }
}
