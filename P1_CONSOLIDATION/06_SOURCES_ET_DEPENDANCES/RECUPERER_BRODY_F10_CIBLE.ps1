param(
    [string]$Repository = '',
    [string[]]$SearchRoots = @(
        (Join-Path $env:USERPROFILE 'source'),
        (Join-Path $env:USERPROFILE 'Documents'),
        (Join-Path $env:USERPROFILE 'Desktop'),
        (Join-Path $env:USERPROFILE 'Downloads')
    ),
    [string]$ExpectedOrigin = '',
    [string]$OutputDirectory = (Join-Path $env:USERPROFILE 'Documents\ObsidiaP1_F10_Transfer')
)

$ErrorActionPreference = 'Stop'
$requiredFunctions = @('build_fractal_checkpoint','validate_checkpoint','persist_fractal_checkpoint',
    'reload_fractal_checkpoint','project_checkpoint_continuity','associate_checkpoint')
$candidates = @()
if ($Repository) {
    $repoResolved = (Resolve-Path -LiteralPath $Repository).Path
    $gitRoot = (& git -C $repoResolved rev-parse --show-toplevel).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $gitRoot) { throw 'Selected source is not a Git worktree.' }
    $gitRoot = (Resolve-Path -LiteralPath $gitRoot).Path
    if (-not [string]::Equals($gitRoot, $repoResolved, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Repository parameter must identify the Git worktree root: $gitRoot"
    }
    $scanRoots = @($repoResolved)
} else {
    $scanRoots = @($SearchRoots | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Container) } |
        ForEach-Object { (Resolve-Path -LiteralPath $_).Path } | Select-Object -Unique)
    if (-not $scanRoots.Count) { throw 'No existing bounded Obsidia search root was supplied.' }
}
foreach ($scanRoot in $scanRoots) {
    $sourceCandidates = Get-ChildItem -LiteralPath $scanRoot -Filter 'persistent_fractal_memory.py' -File -Recurse -ErrorAction SilentlyContinue
    foreach ($sourceFile in $sourceCandidates) {
        $sourceText = [IO.File]::ReadAllText($sourceFile.FullName)
        $hasContract = $true
        foreach ($functionName in $requiredFunctions) {
            if ($sourceText -notmatch ('(?m)^\s*(async\s+)?def\s+' + [regex]::Escape($functionName) + '\s*\(')) { $hasContract = $false; break }
        }
        if (-not $hasContract) { continue }
        $candidateRoot = (& git -C $sourceFile.DirectoryName rev-parse --show-toplevel 2>$null).Trim()
        if ($LASTEXITCODE -ne 0 -or -not $candidateRoot) { continue }
        $candidateRoot = (Resolve-Path -LiteralPath $candidateRoot).Path
        if ($Repository -and -not [string]::Equals($candidateRoot,$repoResolved,[StringComparison]::OrdinalIgnoreCase)) { continue }
        $candidateOrigin = (& git -C $candidateRoot remote get-url origin 2>$null).Trim()
        if ($LASTEXITCODE -ne 0 -or -not $candidateOrigin) { continue }
        if ($ExpectedOrigin -and $candidateOrigin -ne $ExpectedOrigin) { continue }
        $moduleRelative = $sourceFile.FullName.Substring($candidateRoot.TrimEnd('\').Length).TrimStart('\').Replace('\','/')
        $consumerCandidates = @(Get-ChildItem -LiteralPath $candidateRoot -Filter 'session_orchestrator.py' -File -Recurse -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match '[\\/]brody[\\/]orchestration[\\/]session_orchestrator\.py$' })
        if ($consumerCandidates.Count -ne 1) { continue }
        $consumerRelative = $consumerCandidates[0].FullName.Substring($candidateRoot.TrimEnd('\').Length).TrimStart('\').Replace('\','/')
        $candidates += [pscustomobject]@{ Root=$candidateRoot; Origin=$candidateOrigin; Module=$moduleRelative; Consumer=$consumerRelative }
    }
}
$candidates = @($candidates | Sort-Object Root,Module -Unique)
if ($candidates.Count -ne 1) {
    $diagnostic = $candidates | ForEach-Object { "root=$($_.Root); origin=$($_.Origin); module=$($_.Module)" }
    throw "Expected exactly one F10 producer/consumer Git source; found $($candidates.Count). Review candidates and rerun with -Repository or -ExpectedOrigin. $($diagnostic -join ' | ')"
}
$repoResolved = $candidates[0].Root
$gitRoot = $repoResolved
$origin = $candidates[0].Origin
if ($ExpectedOrigin -and $origin -ne $ExpectedOrigin) { throw "Origin mismatch: $origin" }
$branch = (& git -C $gitRoot branch --show-current).Trim()
$commit = (& git -C $gitRoot rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or -not $commit) { throw 'Git HEAD provenance unavailable.' }
$moduleRel = $candidates[0].Module.Replace('/','\')
$consumerRel = $candidates[0].Consumer.Replace('/','\')
$modulePath = Join-Path $repoResolved $moduleRel
$consumerPath = Join-Path $repoResolved $consumerRel
foreach ($required in @($modulePath, $consumerPath)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Required authentic source is missing: $required" }
}
foreach ($trackedRelative in @($moduleRel.Replace('\','/'), $consumerRel.Replace('\','/'))) {
    & git -C $gitRoot cat-file -e "HEAD:$trackedRelative" 2>$null
    if ($LASTEXITCODE -ne 0) { throw "Source is not present in selected HEAD: $trackedRelative" }
}

$outputResolved = [IO.Path]::GetFullPath($OutputDirectory)
if ($outputResolved.StartsWith($repoResolved, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Output must be outside the source repository.'
}
if (Test-Path -LiteralPath $outputResolved) {
    throw "Refusing to overwrite existing output directory: $outputResolved"
}
$null = New-Item -ItemType Directory -Path $outputResolved
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$stage = Join-Path $env:TEMP "obsidia_f10_readonly_$stamp"
$null = New-Item -ItemType Directory -Path $stage

try {
    $pythonHelper = Join-Path $stage 'discover_direct_imports.py'
    @'
import ast, pathlib, sys
root = pathlib.Path(sys.argv[1]).resolve()
found = set()
def add_module(parts):
    if not parts: return
    base = root.joinpath(*parts)
    candidates = [base.with_suffix(".py"), base / "__init__.py"]
    for candidate in candidates:
        try:
            candidate.resolve().relative_to(root)
        except ValueError:
            continue
        if candidate.is_file():
            found.add(candidate.relative_to(root).as_posix())
            for n in range(1, len(parts) + 1):
                init = root.joinpath(*parts[:n], "__init__.py")
                if init.is_file(): found.add(init.relative_to(root).as_posix())
            return
for source_arg in sys.argv[2:]:
    source = pathlib.Path(source_arg).resolve()
    tree = ast.parse(source.read_text(encoding="utf-8-sig"), filename=str(source))
    parts = list(source.relative_to(root).with_suffix("").parts)
    package = parts[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                add_module(alias.name.split("."))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[:max(0, len(package) - node.level + 1)]
                if node.module: base += node.module.split(".")
                add_module(base)
                for alias in node.names:
                    if alias.name != "*": add_module(base + alias.name.split("."))
            elif node.module:
                base = node.module.split(".")
                add_module(base)
                for alias in node.names:
                    if alias.name != "*": add_module(base + alias.name.split("."))
print("\n".join(sorted(found)))
'@ | Set-Content -LiteralPath $pythonHelper -Encoding utf8

    $helperResult = & python $pythonHelper $repoResolved $modulePath $consumerPath
    if ($LASTEXITCODE -ne 0) { throw 'Python AST direct-import discovery failed.' }
    $relativeFiles = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $null = $relativeFiles.Add($moduleRel.Replace('\','/'))
    $null = $relativeFiles.Add($consumerRel.Replace('\','/'))
    foreach ($line in $helperResult) {
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        $rel = ([string]$line).Trim().Replace('\','/')
        if ($rel -match '(^|/)(secrets?|credentials?|private_keys?)(/|$)' -or
            $rel -match '\.(pem|p12|pfx|sqlite|db|key)$' -or
            $rel -match '(^|/)(memory_data|active_registry|runtime_state)(/|$)') {
            throw "Sensitive or runtime data dependency discovered; stop for review: $rel"
        }
        $null = $relativeFiles.Add($rel)
    }

    $copyRoot = Join-Path $stage 'source'
    $null = New-Item -ItemType Directory -Path $copyRoot
    $manifestFiles = @()
    foreach ($rel in ($relativeFiles | Sort-Object)) {
        & git -C $gitRoot cat-file -e "HEAD:$rel" 2>$null
        if ($LASTEXITCODE -ne 0) { throw "Dependency is not present in the selected commit: $rel" }
        $sourceFile = Join-Path $repoResolved $rel.Replace('/','\')
        if (-not (Test-Path -LiteralPath $sourceFile -PathType Leaf)) {
            throw "Discovered dependency is missing: $rel"
        }
        $resolvedFile = (Resolve-Path -LiteralPath $sourceFile).Path
        $repoPrefix = $repoResolved.TrimEnd('\') + '\'
        if (-not $resolvedFile.StartsWith($repoPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw "Dependency escaped the selected repository: $rel"
        }
        $sourceText = [IO.File]::ReadAllText($resolvedFile)
        if ($sourceText -match '-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----' -or
            $sourceText -match '(?im)^\s*(private_key|secret_token|credential)\s*=\s*["''][^"'']{12,}["'']') {
            throw "Potential embedded secret detected in source module; stop for review: $rel"
        }
        $dest = Join-Path $copyRoot $rel.Replace('/','\')
        $null = New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest)
        Copy-Item -LiteralPath $resolvedFile -Destination $dest
        $sourceSha = (Get-FileHash -LiteralPath $resolvedFile -Algorithm SHA256).Hash.ToLowerInvariant()
        $copySha = (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($sourceSha -ne $copySha) { throw "SHA-256 mismatch during read-only copy: $rel" }
        $manifestFiles += [ordered]@{ path=$rel; bytes=(Get-Item -LiteralPath $resolvedFile).Length; sha256=$sourceSha }
    }

    $trackedState = @()
    foreach ($rel in ($relativeFiles | Sort-Object)) {
        $trackedState += @(& git -C $gitRoot status --short -- $rel)
    }
    $manifest = [ordered]@{
        schema='OBSIDIA_BRODY_F10_TARGETED_SOURCE_TRANSFER_V1'
        created_utc=[DateTime]::UtcNow.ToString('o')
        source_repository=$gitRoot
        repository_folder=(Split-Path -Leaf $gitRoot)
        origin_remote=$origin
        origin_checked_against_expected=([bool]$ExpectedOrigin)
        origin_authenticity_status=$(if ($ExpectedOrigin) { 'MATCHED_EXPECTED_ORIGIN' } else { 'RECORDED_NOT_AUTHENTICATED' })
        branch=$branch
        commit=$commit
        source_mode='read-only copy; no Git or source mutation'
        primary_module=$moduleRel.Replace('\','/')
        identified_consumer=$consumerRel.Replace('\','/')
        required_functions=$requiredFunctions
        direct_imports_discovered_from_primary_and_consumer=@($helperResult | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | ForEach-Object { ([string]$_).Trim().Replace('\','/') })
        source_status_for_all_collected_files=$trackedState
        files=$manifestFiles
        excluded=@('personal memory contents','runtime databases and active registries','secrets and credentials','private keys','non-Python payloads')
        limitations=@('Source discovery is bounded to SearchRoots (or the explicit Repository); no whole-disk scan is performed.','Only direct Python imports of the producer and the named consumer source are collected; dynamic imports are not inferred.','The consumer is included for interface provenance; its entire runtime dependency tree is intentionally not bundled.')
    }
    $manifestPath = Join-Path $copyRoot 'PROVENANCE_MANIFEST.json'
    $manifest | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $manifestPath -Encoding utf8
    $manifestHash = (Get-FileHash -LiteralPath $manifestPath -Algorithm SHA256).Hash.ToLowerInvariant()

    $zipPath = Join-Path $outputResolved "OBSIDIA_BRODY_F10_TARGETED_$stamp.zip"
    if (Test-Path -LiteralPath $zipPath) { throw "Refusing to overwrite archive: $zipPath" }
    Compress-Archive -Path (Join-Path $copyRoot '*') -DestinationPath $zipPath -CompressionLevel Optimal
    $zipHash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
    [ordered]@{ archive=$zipPath; archive_sha256=$zipHash; provenance_manifest_sha256=$manifestHash; file_count=$manifestFiles.Count; source_commit=$commit; source_branch=$branch } |
        ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $outputResolved "OBSIDIA_BRODY_F10_TARGETED_$stamp.receipt.json") -Encoding utf8
    Write-Output "ARCHIVE=$zipPath"
    Write-Output "SHA256=$zipHash"
    Write-Output "SOURCE_COMMIT=$commit"
    Write-Output "SOURCE_BRANCH=$branch"
    Write-Output "SOURCE_ORIGIN=$origin"
    Write-Output "SOURCE_FILES=$($manifestFiles.Count)"
}
finally {
    Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue
}
