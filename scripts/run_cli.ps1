# Start CLI (Windows)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "ERROR: virtual environment not found. Run .\scripts\bootstrap.ps1 first."
    exit 1
}
& $VenvPython -m app.cli
