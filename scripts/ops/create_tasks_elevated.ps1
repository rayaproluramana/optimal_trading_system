# Create Scheduled Tasks for Paper Trading System (Elevated)
# Run this script as Administrator

Write-Host "Creating Scheduled Tasks for Paper Trading System (Elevated)" -ForegroundColor Green

# --- VARIABLES (edit if your path differs)
$repo = "C:\Users\rvram\trading\progressive_trading_system"
$cur  = "$repo\current"
$bat  = "$cur\scripts\ops\run_job.bat"
$tp   = "\PTS\"

Write-Host "Repository: $repo" -ForegroundColor Cyan
Write-Host "Current: $cur" -ForegroundColor Cyan
Write-Host "Batch file: $bat" -ForegroundColor Cyan
Write-Host "Task path: $tp" -ForegroundColor Cyan

# Check if batch file exists
if (-not (Test-Path $bat)) {
    Write-Host "ERROR: Batch file not found at $bat" -ForegroundColor Red
    exit 1
}

# Actions (use cmd to guarantee Start In = current)
$score     = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c cd /d `"$cur`" && `"$bat`" score_daily"
$scoreRetry= New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c cd /d `"$cur`" && `"$bat`" score_daily_retry"
$nightlyWF = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c cd /d `"$cur`" && `"$bat`" nightly_wf_accumulate"

Write-Host "Actions created" -ForegroundColor Green

# Triggers (IST local clock on this machine)
$trScore      = New-ScheduledTaskTrigger -Daily -At 19:05
$trScoreRetry = New-ScheduledTaskTrigger -Daily -At 19:30
$trNightlyWF  = New-ScheduledTaskTrigger -Daily -At 19:45

Write-Host "Triggers created" -ForegroundColor Green

# Settings and principal (SYSTEM + highest + retries)
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
       -RestartCount 4 -RestartInterval (New-TimeSpan -Minutes 15) `
       -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
$pri = New-ScheduledTaskPrincipal -UserId "NT AUTHORITY\SYSTEM" -RunLevel Highest

Write-Host "Settings and principal created" -ForegroundColor Green

# Create/overwrite tasks (will create the \PTS\ folder automatically)
try {
    Register-ScheduledTask -TaskPath $tp -TaskName "ScoreDaily"     -Action $score     -Trigger $trScore     -Settings $set -Principal $pri -Force -ErrorAction Stop
    Write-Host "✅ ScoreDaily task created" -ForegroundColor Green
    
    Register-ScheduledTask -TaskPath $tp -TaskName "ScoreDailyRetry" -Action $scoreRetry -Trigger $trScoreRetry -Settings $set -Principal $pri -Force -ErrorAction Stop
    Write-Host "✅ ScoreDailyRetry task created" -ForegroundColor Green
    
    Register-ScheduledTask -TaskPath $tp -TaskName "NightlyWF"       -Action $nightlyWF  -Trigger $trNightlyWF  -Settings $set -Principal $pri -Force -ErrorAction Stop
    Write-Host "✅ NightlyWF task created" -ForegroundColor Green
    
} catch {
    Write-Host "ERROR: Failed to create tasks: $_" -ForegroundColor Red
    exit 1
}

# Verify
Write-Host "`nVerifying tasks..." -ForegroundColor Yellow
$tasks = Get-ScheduledTask -TaskPath $tp -ErrorAction SilentlyContinue
if ($tasks) {
    $tasks | Format-Table TaskName, State, LastRunTime -AutoSize
    Write-Host "✅ All tasks created successfully!" -ForegroundColor Green
} else {
    Write-Host "❌ No tasks found" -ForegroundColor Red
}

Write-Host "`nTask creation complete!" -ForegroundColor Green

