# Enhanced Windows Task Scheduler Setup Script
# ===========================================
# Run this script as Administrator to set up production-ready daily paper trading automation

Write-Host "Setting up Enhanced Windows Task Scheduler for Paper Trading System..." -ForegroundColor Green

# Check if running as Administrator
if (-NOT ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator")) {
    Write-Host "This script requires Administrator privileges. Please run PowerShell as Administrator." -ForegroundColor Red
    exit 1
}

$repo = "C:\Users\rvram\trading\progressive_trading_system"
$jobScript = Join-Path $repo "scripts\ops\run_job.bat"

# Verify job script exists
if (-not (Test-Path $jobScript)) {
    Write-Host "Error: run_job.bat not found at $jobScript" -ForegroundColor Red
    exit 1
}

Write-Host "Creating enhanced scheduled tasks..." -ForegroundColor Yellow

# Remove existing tasks if they exist
Write-Host "Removing existing tasks..." -ForegroundColor Cyan
schtasks /Delete /TN "PTS\ScoreDaily" /F 2>$null
schtasks /Delete /TN "PTS\NightlyWF" /F 2>$null

# Create daily scoring task (19:05 IST, retry every 15 mins for 1 hour)
Write-Host "Creating daily scoring task (19:05 IST, retry every 15 mins for 1 hour)..." -ForegroundColor Cyan
schtasks /Create /TN "PTS\ScoreDaily" `
  /TR "cmd /c cd $repo && scripts\ops\run_job.bat score_daily" `
  /SC DAILY /ST 19:05 /F /RL HIGHEST /RU SYSTEM /RI 15 /DU 01:00

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Daily scoring task created successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to create daily scoring task" -ForegroundColor Red
}

# Create nightly accumulation task (19:45 IST, after scoring)
Write-Host "Creating nightly accumulation task (19:45 IST)..." -ForegroundColor Cyan
schtasks /Create /TN "PTS\NightlyWF" `
  /TR "cmd /c cd $repo && scripts\ops\run_job.bat nightly_wf_accumulate" `
  /SC DAILY /ST 19:45 /F /RL HIGHEST /RU SYSTEM

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Nightly accumulation task created successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to create nightly accumulation task" -ForegroundColor Red
}

# Create retry task (19:30 IST, for stale data scenarios)
Write-Host "Creating retry task (19:30 IST)..." -ForegroundColor Cyan
schtasks /Create /TN "PTS\ScoreDailyRetry" `
  /TR "cmd /c cd $repo && scripts\ops\run_job.bat score_daily" `
  /SC DAILY /ST 19:30 /F /RL HIGHEST /RU SYSTEM

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Retry task created successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to create retry task" -ForegroundColor Red
}

Write-Host "`nEnhanced scheduled tasks created successfully!" -ForegroundColor Green
Write-Host "You can view them in Task Scheduler under 'PTS' folder" -ForegroundColor Yellow
Write-Host "`nTask Schedule:" -ForegroundColor Cyan
Write-Host "  19:05 IST - ScoreDaily (with 15min retry for 1 hour)" -ForegroundColor White
Write-Host "  19:30 IST - ScoreDailyRetry (backup for stale data)" -ForegroundColor White
Write-Host "  19:45 IST - NightlyWF (accumulation)" -ForegroundColor White
Write-Host "`nTo test the setup, run:" -ForegroundColor Cyan
Write-Host "cmd /c cd $repo && scripts\ops\run_job.bat score_daily" -ForegroundColor White
Write-Host "`nTo check logs after running:" -ForegroundColor Cyan
Write-Host "Get-Content -Tail 200 .\logs\papertrading\$(Get-Date -Format yyyy-MM-dd)\score_daily.log" -ForegroundColor White
Write-Host "`nEnvironment Variables:" -ForegroundColor Cyan
Write-Host "  PRICING_POLICY=close (default)" -ForegroundColor White
Write-Host "  PRICING_FALLBACK_POLICY=skip (default)" -ForegroundColor White
Write-Host "`nFreshness Gates:" -ForegroundColor Cyan
Write-Host "  - Coverage threshold: 95%" -ForegroundColor White
Write-Host "  - Holiday-aware expected dates" -ForegroundColor White
Write-Host "  - Corporate action detection" -ForegroundColor White
Write-Host "  - Row-level freshness checking" -ForegroundColor White
Write-Host "  - Exit code 20 for stale data retry" -ForegroundColor White
