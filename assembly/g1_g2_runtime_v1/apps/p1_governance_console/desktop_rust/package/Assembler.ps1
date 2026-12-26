param([Parameter(Mandatory)][string]$Vers, [string]$Bureau, [string]$Calcul, [string]$Interface, [string]$Python, [string]$Socle, [switch]$Isole, [string]$Identite, [int]$Port = 8440)
# Assemble le paquet local à partir de la compilation release et de l'interface construite.
# -Isole : paquet de test. Port et données à lui, aucun installateur : il ne peut pas remplacer l'application utilisée.
$ErrorActionPreference = "Stop"; if ($Isole -and $Port -eq 8440) { throw "Un paquet isolé demande un autre port que 8440." }; if ($Isole -and (-not $Identite -or $Identite -eq "OBSIDIA_INSTALLEE")) { throw "Un paquet isolé demande sa propre identité (-Identite)." }; if (-not $Isole) { $Identite = "OBSIDIA_INSTALLEE" }; $C = Split-Path (Split-Path $PSScriptRoot); $R = Join-Path $C "desktop_rust\target\release"
# Fenêtre et module de calcul : leurs sources sont celles d'UI-R03, leurs exécutables peuvent être repris tels quels.
if (-not $Bureau) { $Bureau = Join-Path $R "obsidia.exe" }; if (-not $Calcul) { $Calcul = Join-Path $C "desktop_rust\compute\target\release\obsidia-compute.exe" }; if (-not $Interface) { $Interface = Join-Path $C "frontend_product\dist" }; if (-not $Python) { $Python = Join-Path $C ".venv\Scripts\python.exe" }
# Le paquet dit de quelle version et de quel commit il vient. Des sources modifiées non enregistrées sont refusées.
$Commit = (& git -C $C rev-parse HEAD); if (& git -C $C status --porcelain) { throw "Des sources ne sont pas enregistrées dans Git : le paquet ne correspondrait à aucun commit." }; $Version = [regex]::Match((Get-Content (Join-Path $C "desktop_rust\host\src\api.rs") -Raw -Encoding UTF8), 'RELEASE: &str = "([^"]+)"').Groups[1].Value
foreach ($p in $Bureau, $Calcul, $Interface, $Python) { if (-not (Test-Path $p)) { throw "Pièce introuvable : $p" } }
New-Item -ItemType Directory -Force $Vers | Out-Null
Copy-Item $Bureau, (Join-Path $R "obsidia-host.exe"), $Calcul $Vers -Force
if ($Isole) { Copy-Item (Join-Path $PSScriptRoot "isole\*.cmd") $Vers -Force } else { Copy-Item (Join-Path $PSScriptRoot "Obsidia.ps1"), (Join-Path $PSScriptRoot "*.cmd") $Vers -Force }
$i = Join-Path $Vers "interface"; if (Test-Path $i) { Remove-Item $i -Recurse -Force }; Copy-Item $Interface $i -Recurse
$j = [ordered]@{ identite = $Identite; racine = $C; python = $Python; interface = "interface"; port = $Port; version = $Version; commit = $Commit }; if ($Isole) { $j["donnees"] = "donnees" }; if ($Socle) { if (-not (Test-Path (Join-Path $Socle "assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py"))) { throw "Socle P1 introuvable : $Socle" }; $j["socle"] = (Resolve-Path $Socle).Path }; $j = $j | ConvertTo-Json
[IO.File]::WriteAllText((Join-Path $Vers "obsidia.json"), $j)
$l = Get-ChildItem $Vers -Recurse -File | Where-Object Name -ne "SHA256SUMS.txt" | Sort-Object FullName | ForEach-Object { "{0}  {1}" -f (Get-FileHash $_.FullName).Hash.ToLower(), $_.FullName.Substring((Resolve-Path $Vers).Path.Length + 1) }
[IO.File]::WriteAllLines((Join-Path $Vers "SHA256SUMS.txt"), $l)
"{0:N1} Mo, {1} fichiers" -f ((Get-ChildItem $Vers -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), $l.Count
