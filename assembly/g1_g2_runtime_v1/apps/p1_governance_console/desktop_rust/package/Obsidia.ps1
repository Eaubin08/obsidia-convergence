param([ValidateSet("Automatique", "Installer", "MettreAJour", "Restaurer", "Diagnostiquer", "Arreter", "Desinstaller", "Verifier")][string]$Action = "Automatique", [string]$Cible = (Join-Path $env:LOCALAPPDATA "Programs\Obsidia"), [switch]$SansRaccourci, [switch]$Forcer)
# Installation locale d'Obsidia, sans droits d'administrateur. Aucun fichier n'est envoyé hors de cette machine.
$ErrorActionPreference = "Stop"
$Paquet = $PSScriptRoot; $HoteCible = Join-Path $Cible "obsidia-host.exe"; $Sauve = "$Cible.precedent"; $Origine = Join-Path $Cible "version_precedente.txt"
$Pieces = "obsidia.exe", "obsidia-host.exe", "obsidia-compute.exe", "obsidia.json", "Obsidia.ps1", "interface"
$Conf = Get-Content (Join-Path $Paquet "obsidia.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$Donnees = if ($Conf.donnees) { $Conf.donnees } else { Join-Path $env:LOCALAPPDATA "ObsidiaUiR03" }; $Port = if ($Conf.port) { $Conf.port } else { 8440 }
# Dossier du gestionnaire Obsidia qui tient le port en ce moment (UI-R03 fonctionne parfois depuis son paquet, sans installation).
function Get-Actif { $c = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1; if (-not $c) { return $null }; $p = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue; if (-not $p -or $p.ProcessName -ne "obsidia-host") { throw "Le port $Port est utilisé par un autre programme. Rien n'a été changé." }; Split-Path $p.Path }
function Stop-Dossier($d) { $o = @("stop"); if ($Forcer) { $o += "--force" }; & (Join-Path $d "obsidia-host.exe") @o; if ($LASTEXITCODE -ne 0) { throw "Des terminaux sont ouverts dans Obsidia. Dans Obsidia, ouvrez Terminaux et arrêtez-les, puis relancez. Rien n'a été changé." }; $f = Join-Path $d "obsidia.exe"; Get-Process obsidia -ErrorAction SilentlyContinue | Where-Object Path -eq $f | ForEach-Object { [void]$_.CloseMainWindow() } }
function Save-Donnees { if (Test-Path $Donnees) { $v = "$Donnees.sauvegarde-" + (Get-Date -Format "yyyyMMdd-HHmmss"); Copy-Item $Donnees $v -Recurse; $n = { param($d) (Get-ChildItem $d -Recurse -File -Force | Measure-Object).Count }; if ((& $n $Donnees) -ne (& $n $v)) { throw "La copie des données est incomplète. Rien n'a été installé." }; Write-Host "Données copiées dans $v" } }
# L'instance qui tient le port doit être celle du dossier visé. Sinon on n'arrête rien : ce serait l'instance d'un autre.
function Assert-MienneOuAucune($d) { $a = Get-Actif; if ($a -and $a.TrimEnd("\") -ne ([IO.Path]::GetFullPath($d)).TrimEnd("\")) { throw "REFUS D'ARRÊT. Le port $Port est tenu par l'instance de $a, pas par celle de $d. Rien n'a été arrêté ni changé." }; [bool]$a }
function Stop-Obsidia { if ((Test-Path $HoteCible) -and (Assert-MienneOuAucune $Cible)) { $o = @("stop"); if ($Forcer) { $o += "--force" }; & $HoteCible @o; if ($LASTEXITCODE -ne 0) { throw "Des terminaux sont ouverts dans Obsidia. Dans Obsidia, ouvrez Terminaux et arrêtez ceux dont vous n'avez plus besoin, puis relancez. Rien n'a été changé." } } }
# Juste après l'arrêt, Windows ou l'antivirus peut encore tenir un fichier : on réessaie pendant quinze secondes avant d'abandonner.
function Copy-Piece($s, $d) { for ($n = 1; ; $n++) { try { if ((Test-Path $d) -and (Get-Item $d).PSIsContainer) { Remove-Item $d -Recurse -Force -ErrorAction Stop }; Copy-Item $s $d -Recurse -Force -ErrorAction Stop; return } catch { if ($n -ge 30) { throw }; Start-Sleep -Milliseconds 500 } } }
function Copy-Pieces($De, $Vers, [switch]$Sauvegarde) { New-Item -ItemType Directory -Force $Vers | Out-Null; foreach ($p in $Pieces) { $s = Join-Path $De $p; if (-not (Test-Path $s) -and -not $Sauvegarde) { throw "Pièce absente du paquet : $p" } }; foreach ($p in $Pieces) { if (-not (Test-Path (Join-Path $De $p))) { continue }; Copy-Piece (Join-Path $De $p) (Join-Path $Vers $p) } }
function New-Raccourcis { $sh = New-Object -ComObject WScript.Shell; foreach ($d in [Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs")) { $l = $sh.CreateShortcut((Join-Path $d "Obsidia.lnk")); $l.TargetPath = Join-Path $Cible "obsidia.exe"; $l.WorkingDirectory = $Cible; $l.Description = "Obsidia"; $l.Save() } }
# Contrôle avant installation, en lecture seule. Rend le nombre de points bloquants.
function Test-Verifier {
    $ko = 0; $dit = { param($bon, $nom, $detail) Write-Host ("{0}  {1} : {2}" -f $(if ($bon) { "OK    " } else { "MANQUE" }), $nom, $detail) -ForegroundColor $(if ($bon) { "Green" } else { "Red" }) }
    $m = @(); foreach ($l in Get-Content (Join-Path $Paquet "SHA256SUMS.txt") -Encoding UTF8) { if ($l -match "^([0-9a-f]{64})  (.+)$") { $f = Join-Path $Paquet $Matches[2]; if (-not (Test-Path $f) -or (Get-FileHash $f).Hash.ToLower() -ne $Matches[1]) { $m += $Matches[2] } } }; $b = -not $m.Count; if (-not $b) { $ko++ }; & $dit $b "Fichiers du paquet" $(if ($b) { "intacts" } else { "modifiés ou absents : " + ($m -join ", ") })
    $s = Join-Path $Conf.racine "backend\server.py"; $b = Test-Path $s; if (-not $b) { $ko++ }; & $dit $b "Service P1" $Conf.racine
    if ($Conf.commit -and $b) { $g = try { (& git -C $Conf.racine rev-parse HEAD 2>$null) } catch { "" }; $b = $g -eq $Conf.commit; if (-not $b) { $ko++ }; & $dit $b "Version des sources" "attendue $($Conf.commit.Substring(0, 7)), trouvée $(if ($g) { $g.Substring(0, 7) } else { 'inconnue' })" }
    $b = (Test-Path $Conf.python) -and (& { $e = $ErrorActionPreference; $ErrorActionPreference = "Continue"; & $Conf.python -c "import fastapi, uvicorn" 2>$null; $r = $LASTEXITCODE -eq 0; $ErrorActionPreference = $e; $r }); if (-not $b) { $ko++ }; & $dit $b "Python et ses modules" $Conf.python
    if ($Conf.socle) { $b = Test-Path (Join-Path $Conf.socle "assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py"); if (-not $b) { $ko++ }; & $dit $b "Socle P1" $Conf.socle }
    $w = Get-ItemProperty "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" -ErrorAction SilentlyContinue; if (-not $w) { $ko++ }; & $dit ([bool]$w) "WebView2" $(if ($w) { $w.pv } else { "à installer" })
    try { $a = Get-Actif; $b = -not $a -or $a.TrimEnd("\") -eq ([IO.Path]::GetFullPath($Cible)).TrimEnd("\"); $t = if (-not $a) { "libre" } elseif ($b) { "tenu par l'installation actuelle" } else { "tenu par une autre instance : $a" } } catch { $b = $false; $t = $_.Exception.Message }; if (-not $b) { $ko++ }; & $dit $b "Port $Port" $t
    $l = [math]::Round((Get-PSDrive (Split-Path $Cible -Qualifier).TrimEnd(":")).Free / 1GB, 1); $b = $l -ge 1; if (-not $b) { $ko++ }; & $dit $b "Place libre" "$l Go"
    $i = "aucune"; if (Test-Path $HoteCible) { $ic = Get-Content (Join-Path $Cible "obsidia.json") -Raw -Encoding UTF8 | ConvertFrom-Json; $i = if ($ic.version) { $ic.version } elseif ($ic.racine -match "ui-(r\d+)") { "UI-" + $Matches[1].ToUpper() } else { "version non indiquée" } }; Write-Host "INFO    Version installée : $i. Version du paquet : $($Conf.version)"; Write-Host "INFO    Données : $Donnees$(if (-not (Test-Path $Donnees)) { ' (aucune pour l''instant)' })"
    $ko
}
if ($Action -eq "Automatique") { $Action = if (Test-Path $HoteCible) { "MettreAJour" } else { "Installer" } }
switch ($Action) {
    "Installer" {
        if (Test-Path $HoteCible) { throw "Obsidia est déjà installé dans $Cible. Utilisez MettreAJour." }
        # Une version précédente en marche est arrêtée proprement, jamais modifiée ni déplacée. Un terminal ouvert bloque l'installation.
        $avantDossier = Get-Actif; if ($avantDossier) { Stop-Dossier $avantDossier } elseif (Test-Path (Join-Path $env:LOCALAPPDATA "Programs\ObsidiaUiR03\obsidia-host.exe")) { $avantDossier = Join-Path $env:LOCALAPPDATA "Programs\ObsidiaUiR03" }
        if (Test-Verifier) { throw "Vérification non réussie. Rien n'a été changé." }; Save-Donnees; Copy-Pieces $Paquet $Cible; if ($avantDossier) { [IO.File]::WriteAllText($Origine, $avantDossier) }
        # Première ouverture : copie du registre UI-R02. L'original reste intact.
        $r02 = Join-Path $env:LOCALAPPDATA "ObsidiaUiR02\ui_r02_registry.db"; $avant = $env:OBSIDIA_HOST_IMPORT
        try { if (Test-Path $r02) { $env:OBSIDIA_HOST_IMPORT = $r02 }; & $HoteCible start; if ($LASTEXITCODE -ne 0) { throw "Le gestionnaire local n'a pas démarré. Lancez l'action Diagnostiquer." } } finally { $env:OBSIDIA_HOST_IMPORT = $avant }
        if (-not $SansRaccourci) { New-Raccourcis }
        Write-Host "Obsidia est installé dans $Cible" -ForegroundColor Green
    }
    "MettreAJour" {
        if (-not (Test-Path $HoteCible)) { throw "Aucune installation dans $Cible." }
        if ((Resolve-Path $Paquet).Path -eq (Resolve-Path $Cible).Path) { throw "Lancez ce script depuis le nouveau paquet." }
        # Même paquet : rien à remplacer, et la vraie version précédente reste disponible.
        $e = { param($d) (Get-FileHash (Join-Path $d "obsidia-host.exe")).Hash + (Get-FileHash (Join-Path $d "interface\index.html")).Hash }
        if ((& $e $Paquet) -eq (& $e $Cible)) { & $HoteCible start; Write-Host "Obsidia est déjà à jour." -ForegroundColor Green; return }
        if (Test-Verifier) { throw "Vérification non réussie. Rien n'a été changé." }
        Stop-Obsidia; Save-Donnees
        # Une version plus ancienne déjà gardée est mise de côté, jamais effacée.
        if (Test-Path $Sauve) { Rename-Item $Sauve ((Split-Path $Sauve -Leaf) + "-" + (Get-Date -Format "yyyyMMdd-HHmmss")) }
        Copy-Pieces $Cible $Sauve -Sauvegarde
        try { Copy-Pieces $Paquet $Cible; & $HoteCible start; if ($LASTEXITCODE -ne 0) { throw "Le gestionnaire local n'a pas démarré." } }
        catch { $e = $_.Exception.Message; try { if (Assert-MienneOuAucune $Cible) { & $HoteCible stop --force | Out-Null } } catch {}; Copy-Pieces $Sauve $Cible -Sauvegarde; & $HoteCible start; throw "La mise à jour a échoué : $e La version précédente a été remise en place." }
        Write-Host "Mise à jour faite. Version précédente gardée dans $Sauve" -ForegroundColor Green
    }
    "Restaurer" {
        if (-not (Test-Path (Join-Path $Sauve "obsidia-host.exe")) -and (Test-Path $Origine)) {
            # Retour à UI-R03, là où elle se trouvait : ses fichiers n'ont pas bougé.
            $d = (Get-Content $Origine -Raw -Encoding UTF8).Trim(); $h = Join-Path $d "obsidia-host.exe"; if (-not (Test-Path $h)) { throw "La version précédente n'est plus dans $d." }
            Stop-Obsidia; & $h start; if ($LASTEXITCODE -ne 0) { throw "La version précédente n'a pas démarré." }
            if (-not $SansRaccourci) { $Cible = $d; New-Raccourcis }
            Write-Host "Version précédente relancée depuis $d. Les données sont conservées." -ForegroundColor Green; return
        }
        if (-not (Test-Path (Join-Path $Sauve "obsidia-host.exe"))) { throw "Aucune version précédente dans $Sauve." }
        Stop-Obsidia; Copy-Pieces $Sauve $Cible -Sauvegarde; & $HoteCible start
        Write-Host "Version précédente rétablie. Les données n'ont pas été touchées." -ForegroundColor Green
    }
    "Verifier" { $n = Test-Verifier; if ($n) { Write-Host "$n point(s) à régler avant d'installer. Rien n'a été changé." -ForegroundColor Red; exit 1 }; Write-Host "Tout est prêt. Rien n'a été changé." -ForegroundColor Green }
    "Arreter" { Stop-Obsidia }
    "Desinstaller" {
        Stop-Obsidia
        foreach ($p in $Pieces) { $d = Join-Path $Cible $p; if (Test-Path $d) { Remove-Item $d -Recurse -Force } }
        foreach ($d in [Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs")) { $l = Join-Path $d "Obsidia.lnk"; if ((Test-Path $l) -and (New-Object -ComObject WScript.Shell).CreateShortcut($l).TargetPath -eq (Join-Path $Cible "obsidia.exe")) { Remove-Item $l } }
        Write-Host "Programme retiré. Données conservées dans le dossier indiqué par obsidia.json." -ForegroundColor Green
    }
    "Diagnostiquer" {
        $base = if (Test-Path $HoteCible) { $Cible } else { $Paquet }; $c = Get-Content (Join-Path $base "obsidia.json") -Raw -Encoding UTF8 | ConvertFrom-Json
        $donnees = if ($c.donnees) { $c.donnees } else { Join-Path $env:LOCALAPPDATA "ObsidiaUiR03" }; $port = if ($c.port) { $c.port } else { 8440 }
        $wv = Get-ItemProperty "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" -ErrorAction SilentlyContinue
        $ecoute = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        [pscustomobject]@{ Programme = $base; WebView2 = if ($wv) { $wv.pv } else { "introuvable" }; ServiceP1 = if (Test-Path (Join-Path $c.racine "backend\server.py")) { "présent" } else { "ABSENT : $($c.racine)" }; SocleP1 = if (-not $c.socle) { "non indiqué" } elseif (Test-Path (Join-Path $c.socle "assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py")) { "présent (vérifié à l'ouverture)" } else { "ABSENT : $($c.socle)" }; Python = if (Test-Path $c.python) { "présent" } else { "ABSENT : $($c.python)" }; Port = $port; EcoutePar = if ($ecoute) { (Get-Process -Id $ecoute.OwningProcess).ProcessName } else { "personne" }; Donnees = $donnees; EspaceLibreGo = [math]::Round((Get-PSDrive C).Free / 1GB, 1) } | Format-List
        & (Join-Path $base "obsidia-host.exe") status
        foreach ($j in "host.log", "p1_service.log") { $f = Join-Path $donnees $j; if (Test-Path $f) { Write-Host "--- $j (20 dernières lignes)"; Get-Content $f -Tail 20 -Encoding UTF8 } }
    }
}
