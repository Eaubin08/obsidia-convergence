# AUDIT DU PC FIXE - LECTURE SEULE. Ne modifie, ne supprime et n'envoie rien.
# Écrit UN seul fichier de rapport sur le Bureau : noms, dates et nombres, jamais le contenu des fichiers.
# Usage : .\AUDIT_FIXE_LECTURE_SEULE.ps1            (peut durer quelques minutes)
#         .\AUDIT_FIXE_LECTURE_SEULE.ps1 -Roots "C:\Travail","D:\"
param([string[]]$Roots = @("$env:USERPROFILE\Desktop", "$env:USERPROFILE\Documents", "$env:USERPROFILE\Downloads"))
$ErrorActionPreference = "SilentlyContinue"
$out = Join-Path $env:USERPROFILE ("Desktop\AUDIT_FIXE_{0}.txt" -f (Get-Date -Format "yyyyMMdd_HHmm"))
$r = New-Object System.Collections.Generic.List[string]
$clean = { param($u) ($u -replace '://[^@/\s]+@', '://') }   # retire tout identifiant caché dans une adresse Git
$r.Add("AUDIT FIXE - machine $env:COMPUTERNAME - $(Get-Date -Format s) - lecture seule")
$r.Add("")
$r.Add("== 1. Dépôts Git trouvés (profondeur 5 maximum) ==")
foreach ($root in ($Roots | Where-Object { Test-Path $_ })) {
  Get-ChildItem -Path $root -Force -Recurse -Depth 5 -Filter ".git" | ForEach-Object {   # .git peut être un dossier ou un fichier (worktree)
    $repo = if ($_.PSIsContainer) { $_.Parent.FullName } else { $_.DirectoryName }
    if ($repo -match '\\(node_modules|\.venv|site-packages)\\') { return }
    $url = & $clean ((git -C $repo remote get-url origin) -join "")
    $cur = (git -C $repo branch --show-current) -join ""
    $last = (git -C $repo log -1 --format="%cs %s" 2>$null) -join ""
    $dirty = @(git -C $repo status --porcelain -uno).Count
    $wt = @(git -C $repo worktree list).Count
    $nb = @(git -C $repo branch -a).Count
    $r.Add("")
    $r.Add("DEPOT $repo")
    $r.Add("  origine=$url | branche=$cur | modifs non commitées=$dirty | worktrees=$wt | branches=$nb")
    $r.Add("  dernier commit: $last")
    $r.Add("  5 branches les plus récentes:")
    git -C $repo for-each-ref --sort=-committerdate --count=5 --format="    %(committerdate:short) %(refname:short)" refs/heads refs/remotes | ForEach-Object { $r.Add($_) }
  }
}
$r.Add("")
$r.Add("== 2. Dossiers dont le nom évoque X138, sens, cognition, linguistique, brody, jarvis, router (profondeur 3) ==")
foreach ($root in ($Roots | Where-Object { Test-Path $_ })) {
  Get-ChildItem -Path $root -Directory -Force -Recurse -Depth 3 | Where-Object { $_.Name -match 'x138|sens|cognit|linguist|brody|jarvis|router' -and $_.FullName -notmatch '\\(node_modules|\.venv|\.git)\\' } |
    ForEach-Object { $r.Add(("{0:yyyy-MM-dd HH:mm}  {1}" -f $_.LastWriteTime, $_.FullName)) }
}
$r | Set-Content -Path $out -Encoding UTF8
Write-Host "Rapport écrit : $out"
