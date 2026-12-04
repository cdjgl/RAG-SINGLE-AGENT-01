# Start API + Web UI (Windows)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "ERROR: virtual environment not found. Run .\scripts\bootstrap.ps1 first."
    exit 1
}
$Port = $env:RAG_PORT
if (-not $Port) { $Port = "8000" }
Write-Host "Starting server at http://127.0.0.1:$Port"
& $VenvPython -m uvicorn app.api.server:app --host 0.0.0.0 --port $Port
