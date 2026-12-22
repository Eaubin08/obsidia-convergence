param([int]$Port = 8420, [string]$Instance = (Join-Path $env:LOCALAPPDATA "ObsidiaUiR02"), [switch]$NoBrowser)
# Lance l'environnement UI-R02 sur son propre port, avec sa propre base. N'arrête et ne modifie aucun autre serveur.
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ConsoleRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Environnement Python absent : python -m venv --system-site-packages .venv ; .venv\Scripts\python -m pip install pywinpty==3.1.2" }
if (-not (Test-Path (Join-Path $ConsoleRoot "frontend_product\dist\index.html"))) { throw "Interface non construite : cd frontend_product ; npm ci ; npm run build" }
New-Item -ItemType Directory -Force -Path $Instance | Out-Null
$KeyFile = Join-Path $Instance "founder_access.local"
$PidFile = Join-Path $Instance "server.$Port.pid"
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    $Known = if (Test-Path $PidFile) { [int](Get-Content $PidFile) } else { 0 }
    $Mine = Get-Process -Id $Known -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*python*" }
    if (-not $Mine) { throw "Le port $Port est occupé par un autre programme ; rien n'a été modifié. Choisissez -Port." }
    Write-Host "UI-R02 est déjà ouverte sur le port $Port." -ForegroundColor Yellow
} else {
    $Config = Join-Path $Instance "config.json"
    $Json = @{ port = $Port; paths = @{ database_path = (Join-Path $Instance "ui_r02_registry.db") } } | ConvertTo-Json -Depth 4
    [IO.File]::WriteAllText($Config, $Json, (New-Object Text.UTF8Encoding $false))
    $Saved = $env:OBSIDIA_P1_CONFIG, $env:OBSIDIA_FOUNDER_ACCESS_FILE, $env:PYTHONUTF8
    try {
        $env:OBSIDIA_P1_CONFIG = $Config; $env:OBSIDIA_FOUNDER_ACCESS_FILE = $KeyFile; $env:PYTHONUTF8 = $null
        $Proc = Start-Process -FilePath $Python -ArgumentList @("-B", "`"$ConsoleRoot\backend\server.py`"", "--host", "127.0.0.1", "--port", "$Port") -WorkingDirectory $ConsoleRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $Instance "server.out.log") -RedirectStandardError (Join-Path $Instance "server.err.log")
    } finally { $env:OBSIDIA_P1_CONFIG, $env:OBSIDIA_FOUNDER_ACCESS_FILE, $env:PYTHONUTF8 = $Saved }
    $Ready = $false
    for ($i = 0; $i -lt 100 -and -not $Ready; $i++) { Start-Sleep -Milliseconds 400; try { $Ready = (Invoke-RestMethod "http://127.0.0.1:$Port/api/health" -TimeoutSec 2).status -eq "OK" } catch {} }
    if (-not $Ready) { throw "Le serveur ne répond pas ; voir $(Join-Path $Instance 'server.err.log')" }
    # Le lanceur du venv démarre un second python : on enregistre celui qui écoute réellement.
    $Listener = (Get-NetTCPConnection -LocalPort $Port -State Listen).OwningProcess | Select-Object -First 1
    Set-Content $PidFile $Listener -Encoding ASCII
}
$Url = "http://127.0.0.1:$Port/product/"
Write-Host "Obsidia UI-R02 : $Url" -ForegroundColor Green
Write-Host "Clé Fondateur (à ne pas partager) : $KeyFile"
# La clé passe dans le fragment de l'adresse : elle n'est ni envoyée dans une requête d'adresse, ni journalisée par le serveur.
if (-not $NoBrowser) { Start-Process ($Url + "#acces=" + (Get-Content $KeyFile -Raw).Trim()) }
