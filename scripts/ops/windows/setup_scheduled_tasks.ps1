# Windows Task Scheduler Setup Script
# ===================================
# Run this script as Administrator to set up daily paper trading automation

Write-Host "Setting up Windows Task Scheduler for Paper Trading System..." -ForegroundColor Green

# Check if running as Administrator
if (-NOT ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator")) {
    Write-Host "This script requires Administrator privileges. Please run PowerShell as Administrator." -ForegroundColor Red
    exit 1
}

$repo = "C:\Users\rvram\trading\progressive_trading_system"
$scoreScript = Join-Path $repo "scripts\ops\windows\score_daily.ps1"
$nightlyScript = Join-Path $repo "scripts\ops\windows\nightly_wf_accumulate.ps1"

# Verify scripts exist
if (-not (Test-Path $scoreScript)) {
    Write-Host "Error: score_daily.ps1 not found at $scoreScript" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path $nightlyScript)) {
    Write-Host "Error: nightly_wf_accumulate.ps1 not found at $nightlyScript" -ForegroundColor Red
    exit 1
}

Write-Host "Creating scheduled tasks..." -ForegroundColor Yellow

# Create daily scoring task (19:00 IST, weekdays)
Write-Host "Creating daily scoring task (19:00 IST, weekdays)..." -ForegroundColor Cyan
schtasks /Create /F /TN "PTS\ScoreDaily" `
  /TR "powershell.exe -NoProfile -ExecutionPolicy Bypass -File $scoreScript" `
  /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 19:00 /RL HIGHEST

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Daily scoring task created successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to create daily scoring task" -ForegroundColor Red
}

# Create nightly accumulation task (23:45 IST, weekdays)
Write-Host "Creating nightly accumulation task (23:45 IST, weekdays)..." -ForegroundColor Cyan
schtasks /Create /F /TN "PTS\NightlyWFAccumulate" `
  /TR "powershell.exe -NoProfile -ExecutionPolicy Bypass -File $nightlyScript" `
  /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 23:45 /RL HIGHEST

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Nightly accumulation task created successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to create nightly accumulation task" -ForegroundColor Red
}

Write-Host "`nScheduled tasks created successfully!" -ForegroundColor Green
Write-Host "You can view them in Task Scheduler under 'PTS' folder" -ForegroundColor Yellow
Write-Host "`nTo test the setup, run:" -ForegroundColor Cyan
Write-Host "powershell -NoProfile -ExecutionPolicy Bypass -File $scoreScript -Verbose" -ForegroundColor White
Write-Host "`nTo check logs after running:" -ForegroundColor Cyan
Write-Host "Get-Content -Tail 200 .\logs\papertrading\$(Get-Date -Format yyyy-MM-dd)\score_daily.log" -ForegroundColor White
