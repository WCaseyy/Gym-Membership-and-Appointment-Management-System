param([ValidateSet('start', 'stop', 'status')][string]$Action = 'start')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$runtimeRoot = Join-Path $projectRoot '.local'
# Windows initdb can fail when its SQL bootstrap paths contain non-ASCII text.
# Keep a project-specific ASCII runtime in TEMP for this local demo only.
if ($projectRoot -match '[^\x00-\x7F]') {
    $hasher = [Security.Cryptography.SHA256]::Create()
    $hash = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($projectRoot))).Replace('-', '').Substring(0, 12)
    $hasher.Dispose()
    $runtimeRoot = Join-Path $env:TEMP "gym-coursework-$hash"
    $portableTarget = Join-Path $runtimeRoot 'postgres\pgsql'
    if (-not (Test-Path -LiteralPath (Join-Path $portableTarget 'bin\pg_ctl.exe'))) {
        New-Item -ItemType Directory -Force -Path (Join-Path $runtimeRoot 'postgres') | Out-Null
        Copy-Item -LiteralPath (Join-Path $projectRoot '.local\postgres\pgsql') -Destination $portableTarget -Recurse
    }
}
$pgBin = Join-Path $runtimeRoot 'postgres\pgsql\bin'
$pgData = Join-Path $runtimeRoot 'pgdata'
$pgLog = Join-Path $runtimeRoot 'postgres.log'
if (-not (Test-Path -LiteralPath (Join-Path $pgBin 'pg_ctl.exe'))) {
    throw 'Portable PostgreSQL not found. Use docker compose up -d db, or read docs/local-development.md.'
}
if ($Action -eq 'stop') {
    & (Join-Path $pgBin 'pg_ctl.exe') -D $pgData -m fast -w stop
    exit $LASTEXITCODE
}
if ($Action -eq 'status') {
    & (Join-Path $pgBin 'pg_ctl.exe') -D $pgData status
    exit $LASTEXITCODE
}
if (-not (Test-Path -LiteralPath (Join-Path $pgData 'PG_VERSION'))) {
    $passwordFile = Join-Path $runtimeRoot 'pg-password.txt'
    [IO.File]::WriteAllText($passwordFile, 'gym-local-only', [Text.Encoding]::ASCII)
    & (Join-Path $pgBin 'initdb.exe') -D $pgData -U gym --encoding=UTF8 --locale=C --auth=scram-sha-256 --pwfile=$passwordFile
    if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL initialization failed.' }
}
& (Join-Path $pgBin 'pg_ctl.exe') -D $pgData status *> $null
if ($LASTEXITCODE -ne 0) {
    & (Join-Path $pgBin 'pg_ctl.exe') -D $pgData -l $pgLog -o '-h 127.0.0.1 -p 55432' -w start
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL did not start. See $pgLog." }
}
$previousPassword = $env:PGPASSWORD
try {
    $env:PGPASSWORD = 'gym-local-only'
    $exists = & (Join-Path $pgBin 'psql.exe') -h 127.0.0.1 -p 55432 -U gym -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='gym'"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot connect to project PostgreSQL.' }
    if ($exists -ne '1') {
        & (Join-Path $pgBin 'createdb.exe') -h 127.0.0.1 -p 55432 -U gym gym
        if ($LASTEXITCODE -ne 0) { throw 'Cannot create gym database.' }
    }
} finally { $env:PGPASSWORD = $previousPassword }
Write-Output 'PostgreSQL ready at 127.0.0.1:55432 (database: gym).'
Write-Output "Local demo data directory: $pgData"
