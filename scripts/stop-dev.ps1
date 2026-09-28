$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$statePath = Join-Path $projectRoot '.local\dev-processes.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Output 'No recorded development processes.'; exit 0 }
$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
foreach ($entry in @(@{id=$state.api; marker='manage.py runserver 127.0.0.1:8000'}, @{id=$state.web; marker='node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173'})) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($entry.id)" -ErrorAction SilentlyContinue
    if ($process) {
        if (-not $process.CommandLine.Contains($entry.marker)) { throw "PID $($entry.id) no longer matches the recorded development command; refusing to stop it." }
        Stop-Process -Id $entry.id
    }
}
Write-Output 'Development servers stopped. PostgreSQL stays running.'
