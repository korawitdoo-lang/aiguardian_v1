# STD AI GUARDIAN V2.0 — PostgreSQL 16 Backup Helper (Demo / Prod)
# Usage: .\infra\scripts\backup_postgres.ps1 -EnvFile ".env.demo" -ComposeOverlay "infra/docker-compose.demo.yml" -OutDir "backups"
param(
    [string]$EnvFile = ".env.demo",
    [string]$ComposeOverlay = "infra/docker-compose.demo.yml",
    [string]$OutDir = "backups"
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir | Out-Null }

# Load POSTGRES_USER and POSTGRES_DB without echoing passwords
$envMap = @{}
Get-Content $EnvFile | ForEach-Object {
    if ($_ -match "^\s*([^#=]+)=(.*)$") {
        $envMap[$matches[1].Trim()] = $matches[2].Trim()
    }
}
$pgUser = $envMap["POSTGRES_USER"]
$pgDb = $envMap["POSTGRES_DB"]
if (-not $pgUser -or -not $pgDb) {
    throw "Missing POSTGRES_USER or POSTGRES_DB in $EnvFile"
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outFile = Join-Path $OutDir "${pgDb}_${stamp}.dump"
Write-Host "Creating custom-format PostgreSQL backup: $outFile"

docker-compose --env-file $EnvFile -f infra/docker-compose.yml -f $ComposeOverlay `
    exec -T postgres pg_dump -U $pgUser -d $pgDb -Fc > $outFile

if ($LASTEXITCODE -ne 0) {
    throw "pg_dump failed with exit code $LASTEXITCODE"
}
$hash = (Get-FileHash -Path $outFile -Algorithm SHA256).Hash
Set-Content -Path "${outFile}.sha256" -Value "$hash  $(Split-Path $outFile -Leaf)"
Write-Host "Backup complete. SHA-256 checksum saved to ${outFile}.sha256"
