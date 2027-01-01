# Starts the whole app on Windows with Docker Desktop:
#
#   powershell -ExecutionPolicy Bypass -File .\start.ps1
#
# The first run creates .env with random secrets. Later runs reuse it.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function New-Secret([int]$Bytes) {
    $buffer = New-Object byte[] $Bytes
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $generator.GetBytes($buffer)
    return [System.BitConverter]::ToString($buffer).Replace("-", "").ToLower()
}

if (-not (Test-Path ".env")) {
    # Ports 8090 and 8010 avoid other projects that already use 8080 and 8000.
    $lines = @(
        "POSTGRES_USER=licensing",
        "POSTGRES_PASSWORD=$(New-Secret 16)",
        "POSTGRES_DB=licensing",
        "SEED_DEMO_DATA=true",
        "FRONTEND_PORT=8090",
        "BACKEND_PORT=8010",
        "JWT_SECRET=$(New-Secret 32)",
        "DEMO_PASSWORD=demo-$(New-Secret 6)",
        "COOKIE_SECURE=false"
    )
    [System.IO.File]::WriteAllText("$PSScriptRoot\.env", ($lines -join "`n") + "`n")
    Write-Host "Created .env with new random secrets."
}

docker compose up --build --detach --wait
if ($LASTEXITCODE -ne 0) {
    Write-Host "The app did not start. See what happened with: docker compose logs"
    exit 1
}

$settings = @{}
foreach ($line in Get-Content ".env") {
    if ($line -match "^([A-Z_]+)=(.*)$") { $settings[$Matches[1]] = $Matches[2] }
}
Write-Host ""
Write-Host "App:       http://localhost:$($settings['FRONTEND_PORT'])"
Write-Host "Users:     intake, reviewer, supervisor"
Write-Host "Password:  $($settings['DEMO_PASSWORD'])"
Write-Host "Stop with: docker compose down"
