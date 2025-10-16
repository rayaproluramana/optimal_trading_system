$ErrorActionPreference = "Stop"

$repo = "C:\Users\rvram\trading\progressive_trading_system"
$venvActivate = Join-Path $repo ".venv\Scripts\Activate.ps1"
if (-not (Test-Path $venvActivate)) { $venvActivate = Join-Path $repo "venv\Scripts\Activate.ps1" }

Set-Location $repo
$env:PYTHONUNBUFFERED = "1"

$logDir = Join-Path $repo ("logs\papertrading\" + (Get-Date -Format yyyy-MM-dd))
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "nightly_accumulate.log"

. $venvActivate
# Nightly maintenance/accumulator; use your shadow script if that's the contract
python ".\scripts\run_daily_shadow.py" --accumulate *> $log
exit $LASTEXITCODE
