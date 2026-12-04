# RAG platform bootstrap for Windows PowerShell
# Usage: .\scripts\bootstrap.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
Write-Host "Bootstrapping RAG platform at: $Root"

$rawVersion = & python -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "python not found. Install Python 3.12 from python.org and re-run."
}
$versionText = ($rawVersion | Out-String).Trim()
$parts = $versionText.Split(".")
$major = [int]$parts[0]
$minor = [int]$parts[1]
if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 11)) {
    throw "Python >=3.11 required (LangChain 1.5). Current: $versionText"
}
Write-Host "Python $versionText OK"

Write-Host "Creating virtual environment..."
& python -m venv .venv

$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& $VenvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from template - fill in your API key before real Q&A."
}

& $VenvPython -m pip freeze | Out-File -FilePath "requirements.lock.txt" -Encoding utf8
Write-Host "Wrote requirements.lock.txt"

Write-Host "Running doctor..."
& $VenvPython -m app.doctor
if ($LASTEXITCODE -ne 0) { throw "Doctor found blocking issues. Aborting bootstrap." }

Write-Host "Bootstrap complete."
