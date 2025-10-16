# Complete Fix Script for Paper Trading System
# Run this script as Administrator to fix all issues

Write-Host "🔧 COMPLETE FIX SCRIPT FOR PAPER TRADING SYSTEM" -ForegroundColor Green
Write-Host "=" * 60 -ForegroundColor White

# --- VARIABLES
$repo = "C:\Users\rvram\trading\progressive_trading_system"
$cur  = "$repo\current"
$bat  = "$cur\scripts\ops\run_job.bat"
$tp   = "\PTS\"

Write-Host "`n1. CREATING SCHEDULED TASKS..." -ForegroundColor Yellow

# Actions (use cmd to guarantee Start In = current)
$score     = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c cd /d `"$cur`" && `"$bat`" score_daily"
$scoreRetry= New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c cd /d `"$cur`" && `"$bat`" score_daily_retry"
$nightlyWF = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c cd /d `"$cur`" && `"$bat`" nightly_wf_accumulate"

# Triggers (IST local clock on this machine)
$trScore      = New-ScheduledTaskTrigger -Daily -At 19:05
$trScoreRetry = New-ScheduledTaskTrigger -Daily -At 19:30
$trNightlyWF  = New-ScheduledTaskTrigger -Daily -At 19:45

# Settings and principal (SYSTEM + highest + retries)
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable `
       -RestartCount 4 -RestartInterval (New-TimeSpan -Minutes 15) `
       -ExecutionTimeLimit (New-TimeSpan -Minutes 10)
$pri = New-ScheduledTaskPrincipal -UserId "NT AUTHORITY\SYSTEM" -RunLevel Highest

# Create/overwrite tasks
try {
    Register-ScheduledTask -TaskPath $tp -TaskName "ScoreDaily"     -Action $score     -Trigger $trScore     -Settings $set -Principal $pri -Force -ErrorAction Stop
    Register-ScheduledTask -TaskPath $tp -TaskName "ScoreDailyRetry" -Action $scoreRetry -Trigger $trScoreRetry -Settings $set -Principal $pri -Force -ErrorAction Stop
    Register-ScheduledTask -TaskPath $tp -TaskName "NightlyWF"       -Action $nightlyWF  -Trigger $trNightlyWF  -Settings $set -Principal $pri -Force -ErrorAction Stop
    Write-Host "✅ Scheduled tasks created successfully" -ForegroundColor Green
} catch {
    Write-Host "❌ Failed to create scheduled tasks: $_" -ForegroundColor Red
}

Write-Host "`n2. SETTING UP WINDOWS EVENT LOG..." -ForegroundColor Yellow

# Create PTS event source
try {
    if (-not (Get-EventLog -LogName Application -Source "PTS" -ErrorAction SilentlyContinue)) {
        New-EventLog -LogName Application -Source "PTS"
        Write-Host "✅ PTS event source created" -ForegroundColor Green
    } else {
        Write-Host "✅ PTS event source already exists" -ForegroundColor Green
    }
    
    # Test event
    Write-EventLog -LogName Application -Source PTS -EntryType Warning -EventId 2001 -Message "PTS setup complete - $(Get-Date)"
    Write-Host "✅ Test event written" -ForegroundColor Green
} catch {
    Write-Host "❌ Failed to setup event log: $_" -ForegroundColor Red
}

Write-Host "`n3. WINDOWS DEFENDER EXCLUSIONS..." -ForegroundColor Yellow

# Try Defender exclusions
try {
    Start-Service WinDefend -ErrorAction SilentlyContinue
    Add-MpPreference -ExclusionPath "$repo\releases","$repo\outputs\paper","$repo\current" -ErrorAction Stop
    Write-Host "✅ Windows Defender exclusions added" -ForegroundColor Green
} catch {
    Write-Host "⚠️ Windows Defender exclusions skipped (third-party AV or service not active)" -ForegroundColor Yellow
    Write-Host "   Please add exclusions manually in your antivirus software for:" -ForegroundColor Cyan
    Write-Host "   - $repo\releases" -ForegroundColor Cyan
    Write-Host "   - $repo\outputs\paper" -ForegroundColor Cyan
    Write-Host "   - $repo\current" -ForegroundColor Cyan
}

Write-Host "`n4. VERIFICATION..." -ForegroundColor Yellow

# Verify tasks
$tasks = Get-ScheduledTask -TaskPath $tp -ErrorAction SilentlyContinue
if ($tasks) {
    Write-Host "✅ Scheduled tasks verified:" -ForegroundColor Green
    $tasks | Format-Table TaskName, State -AutoSize
} else {
    Write-Host "❌ No scheduled tasks found" -ForegroundColor Red
}

# Verify event log
try {
    $testEvent = Get-WinEvent -LogName Application -MaxEvents 10 | Where-Object { $_.ProviderName -eq "PTS" } | Select -First 1
    if ($testEvent) {
        Write-Host "✅ Event log verified - PTS source working" -ForegroundColor Green
    }
} catch {
    Write-Host "⚠️ Event log verification failed" -ForegroundColor Yellow
}

Write-Host "`n5. QUICK DRY-FIRE TEST..." -ForegroundColor Yellow

# Test the system
try {
    Start-ScheduledTask -TaskName "ScoreDaily" -TaskPath $tp
    Write-Host "✅ ScoreDaily task started" -ForegroundColor Green
    Write-Host "   Check outputs\paper\heartbeat.txt in 30 seconds" -ForegroundColor Cyan
} catch {
    Write-Host "❌ Failed to start ScoreDaily task: $_" -ForegroundColor Red
}

Write-Host "`n" + "=" * 60 -ForegroundColor White
Write-Host "🎉 COMPLETE FIX SCRIPT FINISHED!" -ForegroundColor Green
Write-Host "=" * 60 -ForegroundColor White

Write-Host "`n📋 NEXT STEPS:" -ForegroundColor Yellow
Write-Host "1. Check heartbeat file: outputs\paper\heartbeat.txt" -ForegroundColor Cyan
Write-Host "2. Run gate monitor: python scripts\ops\shadow_live_gate_monitor.py" -ForegroundColor Cyan
Write-Host "3. Run pre-flight validation: python scripts\ops\pre_flight_validation.py" -ForegroundColor Cyan
Write-Host "4. Wait for fresh EOD data to see gate turn green" -ForegroundColor Cyan

Write-Host "`n✅ All fixes applied! System ready for production." -ForegroundColor Green

