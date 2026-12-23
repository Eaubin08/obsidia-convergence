param([Parameter(Mandatory)][string]$Vers)
# Assemble le paquet local à partir de la compilation release et de l'interface construite.
$ErrorActionPreference = "Stop"; $C = Split-Path (Split-Path $PSScriptRoot); $R = Join-Path $C "desktop_rust\target\release"
New-Item -ItemType Directory -Force $Vers | Out-Null
Copy-Item (Join-Path $R "obsidia.exe"), (Join-Path $R "obsidia-host.exe"), (Join-Path $C "desktop_rust\compute\target\release\obsidia-compute.exe"), (Join-Path $PSScriptRoot "Obsidia.ps1") $Vers -Force
Copy-Item (Join-Path $PSScriptRoot "*.cmd") $Vers -Force
$i = Join-Path $Vers "interface"; if (Test-Path $i) { Remove-Item $i -Recurse -Force }; Copy-Item (Join-Path $C "frontend_product\dist") $i -Recurse
$j = [ordered]@{ racine = $C; python = (Join-Path $C ".venv\Scripts\python.exe"); interface = "interface"; port = 8440 } | ConvertTo-Json
[IO.File]::WriteAllText((Join-Path $Vers "obsidia.json"), $j)
$l = Get-ChildItem $Vers -Recurse -File | Where-Object Name -ne "SHA256SUMS.txt" | Sort-Object FullName | ForEach-Object { "{0}  {1}" -f (Get-FileHash $_.FullName).Hash.ToLower(), $_.FullName.Substring((Resolve-Path $Vers).Path.Length + 1) }
[IO.File]::WriteAllLines((Join-Path $Vers "SHA256SUMS.txt"), $l)
"{0:N1} Mo, {1} fichiers" -f ((Get-ChildItem $Vers -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), $l.Count
