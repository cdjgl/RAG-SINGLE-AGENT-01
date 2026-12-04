# Install optional local embedding dependencies (Windows)
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "ERROR: run bootstrap.ps1 first."
    exit 1
}

Write-Host "Installing CPU-only PyTorch..."
& $VenvPython -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
if ($LASTEXITCODE -ne 0) { throw "Torch installation failed." }

Write-Host "Installing local embedding dependencies..."
& $VenvPython -m pip install -r requirements-local-embed.txt
if ($LASTEXITCODE -ne 0) { throw "Embedding dependencies installation failed." }

Write-Host "Done. First ingest will download the model into models/."
