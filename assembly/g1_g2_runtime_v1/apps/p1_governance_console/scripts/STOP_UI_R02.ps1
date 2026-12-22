param([int]$Port = 8420, [string]$Instance = (Join-Path $env:LOCALAPPDATA "ObsidiaUiR02"))
# Arrête uniquement le serveur UI-R02 lancé par START_UI_R02.ps1. Les terminaux intégrés ouverts s'arrêtent avec lui.
$PidFile = Join-Path $Instance "server.$Port.pid"
if (-not (Test-Path $PidFile)) { Write-Host "Aucun serveur UI-R02 enregistré."; return }
$Id = [int](Get-Content $PidFile)
$Listener = (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue).OwningProcess | Select-Object -First 1
if ($Listener -eq $Id) { Stop-Process -Id $Id; Write-Host "Serveur UI-R02 arrêté (PID $Id)." } else { Write-Host "Le PID enregistré n'écoute plus sur le port $Port ; rien n'a été arrêté." }
Remove-Item $PidFile
