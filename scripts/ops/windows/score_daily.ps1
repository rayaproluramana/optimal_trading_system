# requires: PowerShell, your repo + venv on disk
$ErrorActionPreference = "Stop"

$repo = "C:\Users\rvram\trading\progressive_trading_system"
$venvActivate = Join-Path $repo ".venv\Scripts\Activate.ps1"   # fallback to "venv\Scripts\Activate.ps1" if needed
if (-not (Test-Path $venvActivate)) { $venvActivate = Join-Path $repo "venv\Scripts\Activate.ps1" }

Set-Location $repo
$env:PYTHONUNBUFFERED = "1"

$logDir = Join-Path $repo ("logs\papertrading\" + (Get-Date -Format yyyy-MM-dd))
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "score_daily.log"

. $venvActivate
# Preferred: run the dedicated daily flow
python ".\daily_paper_trading_flow.py" --mode live-paper *> $log
exit $LASTEXITCODE
