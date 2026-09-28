$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runDir = Join-Path $projectRoot '.local'
New-Item -ItemType Directory -Force -Path $runDir | Out-Null
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
$nodeExe = (Get-Command node.exe -ErrorAction Stop).Source
if (-not (Test-Path -LiteralPath $pythonExe)) { throw 'Create .venv and install dependencies first. See README.md.' }
if (-not (Test-Path -LiteralPath (Join-Path $projectRoot 'frontend\node_modules\vite\bin\vite.js'))) { throw 'Run npm ci in frontend first.' }
foreach ($port in @(8000, 5173)) {
    if (Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue) {
        throw "Port $port is already in use. Stop the existing process, or use its existing URL."
    }
}
& $pythonExe (Join-Path $projectRoot 'backend\manage.py') check --database default
if ($LASTEXITCODE -ne 0) { throw 'Django check failed.' }
$api = Start-Process -FilePath $pythonExe -ArgumentList 'manage.py runserver 127.0.0.1:8000 --noreload' -WorkingDirectory (Join-Path $projectRoot 'backend') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runDir 'api.log') -RedirectStandardError (Join-Path $runDir 'api-error.log') -PassThru
$web = Start-Process -FilePath $nodeExe -ArgumentList 'node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort' -WorkingDirectory (Join-Path $projectRoot 'frontend') -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runDir 'web.log') -RedirectStandardError (Join-Path $runDir 'web-error.log') -PassThru
@{ api = $api.Id; web = $web.Id } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runDir 'dev-processes.json') -Encoding UTF8
Write-Output 'Frontend: http://127.0.0.1:5173'
Write-Output 'Admin:    http://127.0.0.1:5173/admin/'
Write-Output 'Logs:     .local/api-error.log and .local/web.log'
