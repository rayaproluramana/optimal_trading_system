# Create Scheduled Tasks for Paper Trading System
# Run this script as Administrator

Write-Host "Creating Scheduled Tasks for Paper Trading System..." -ForegroundColor Green

# Set paths
$Repo = "C:\Users\rvram\trading\progressive_trading_system"
$Current = Join-Path $Repo "current"
$Bat = Join-Path $Current "scripts\ops\run_job.bat"
$SchedPath = "\PTS\"

Write-Host "Repository: $Repo" -ForegroundColor Cyan
Write-Host "Current: $Current" -ForegroundColor Cyan
Write-Host "Batch file: $Bat" -ForegroundColor Cyan

# Check if batch file exists
if (-not (Test-Path $Bat)) {
    Write-Host "ERROR: Batch file not found at $Bat" -ForegroundColor Red
    exit 1
}

# Create task settings
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable `
    -RestartCount 4 `
    -RestartInterval (New-TimeSpan -Minutes 15) `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10)

# Create principal (SYSTEM account)
$principal = New-ScheduledTaskPrincipal `
    -UserId "SYSTEM" `
    -LogonType ServiceAccount `
    -RunLevel Highest

Write-Host "Task settings and principal created" -ForegroundColor Green

# Create actions
$action1 = New-ScheduledTaskAction -Execute $Bat -Argument "score_daily" -WorkingDirectory $Current
$action2 = New-ScheduledTaskAction -Execute $Bat -Argument "score_daily_retry" -WorkingDirectory $Current
$action3 = New-ScheduledTaskAction -Execute $Bat -Argument "nightly_wf_accumulate" -WorkingDirectory $Current

Write-Host "Actions created" -ForegroundColor Green

# Create triggers
$trigger1 = New-ScheduledTaskTrigger -Daily -At 19:05
$trigger2 = New-ScheduledTaskTrigger -Daily -At 19:30
$trigger3 = New-ScheduledTaskTrigger -Daily -At 19:45

Write-Host "Triggers created" -ForegroundColor Green

# Register tasks
try {
    Register-ScheduledTask -TaskPath $SchedPath -TaskName "ScoreDaily" -Action $action1 -Trigger $trigger1 -Settings $settings -Principal $principal -Force -ErrorAction Stop
    Write-Host "✅ ScoreDaily task created" -ForegroundColor Green
    
    Register-ScheduledTask -TaskPath $SchedPath -TaskName "ScoreDailyRetry" -Action $action2 -Trigger $trigger2 -Settings $settings -Principal $principal -Force -ErrorAction Stop
    Write-Host "✅ ScoreDailyRetry task created" -ForegroundColor Green
    
    Register-ScheduledTask -TaskPath $SchedPath -TaskName "NightlyWF" -Action $action3 -Trigger $trigger3 -Settings $settings -Principal $principal -Force -ErrorAction Stop
    Write-Host "✅ NightlyWF task created" -ForegroundColor Green
    
} catch {
    Write-Host "ERROR: Failed to create tasks: $_" -ForegroundColor Red
    Write-Host "This script requires Administrator privileges. Please run PowerShell as Administrator." -ForegroundColor Yellow
    exit 1
}

# Verify tasks
Write-Host "`nVerifying tasks..." -ForegroundColor Yellow
$tasks = Get-ScheduledTask -TaskPath $SchedPath -ErrorAction SilentlyContinue
if ($tasks) {
    $tasks | Format-Table TaskName, State -AutoSize
    Write-Host "✅ All tasks created successfully!" -ForegroundColor Green
} else {
    Write-Host "❌ No tasks found" -ForegroundColor Red
}

Write-Host "`nTask creation complete!" -ForegroundColor Green
