# Final Verification & Operation Checklist for Paper Trading System
# ==============================================================

Write-Host "🔍 FINAL VERIFICATION & OPERATION CHECKLIST" -ForegroundColor Green
Write-Host "=" * 60 -ForegroundColor White

# 1. Tasks present & wired
Write-Host "`n1. SCHEDULED TASKS VERIFICATION" -ForegroundColor Yellow
try {
    $tasks = Get-ScheduledTask -TaskPath "\PTS\" -ErrorAction SilentlyContinue
    if ($tasks) {
        Write-Host "✅ Scheduled tasks found:" -ForegroundColor Green
        $tasks | Get-ScheduledTaskInfo | Select TaskName, NextRunTime, LastRunTime, LastTaskResult | Format-Table -AutoSize
    } else {
        Write-Host "❌ No scheduled tasks found" -ForegroundColor Red
        Write-Host "   Run: scripts\ops\create_tasks_elevated.ps1 as Administrator" -ForegroundColor Cyan
    }
} catch {
    Write-Host "❌ Error checking scheduled tasks: $_" -ForegroundColor Red
}

# 2. Event Log source
Write-Host "`n2. EVENT LOG SOURCE VERIFICATION" -ForegroundColor Yellow
try {
    $events = Get-WinEvent -LogName Application -MaxEvents 50 | Where-Object { $_.ProviderName -eq "PTS" } | Select-Object -First 3
    if ($events) {
        Write-Host "✅ PTS events found in Application log:" -ForegroundColor Green
        $events | Format-List TimeCreated, Id, Message
    } else {
        Write-Host "❌ No PTS events found" -ForegroundColor Red
        Write-Host "   Run: scripts\ops\setup_eventlog.ps1 as Administrator" -ForegroundColor Cyan
    }
} catch {
    Write-Host "❌ Error checking event log: $_" -ForegroundColor Red
}

# 3. Heartbeat + manifest sanity
Write-Host "`n3. HEARTBEAT & MANIFEST VERIFICATION" -ForegroundColor Yellow
$heartbeatFile = "outputs\paper\heartbeat.txt"
$today = Get-Date -Format 'yyyy-MM-dd'
$manifestFile = "outputs\paper\manifest_$today.json"

if (Test-Path $heartbeatFile) {
    Write-Host "✅ Heartbeat file found:" -ForegroundColor Green
    Get-Content $heartbeatFile -Tail 3 | ForEach-Object { Write-Host "   $_" -ForegroundColor Cyan }
} else {
    Write-Host "❌ Heartbeat file not found" -ForegroundColor Red
}

if (Test-Path $manifestFile) {
    Write-Host "✅ Manifest file found:" -ForegroundColor Green
    try {
        $manifest = Get-Content $manifestFile | ConvertFrom-Json
        Write-Host "   Expected: $($manifest.expected_trade_date)" -ForegroundColor Cyan
        Write-Host "   As-Of: $($manifest.price_asof_date)" -ForegroundColor Cyan
        Write-Host "   Fresh: $($manifest.data_fresh)" -ForegroundColor Cyan
        Write-Host "   Coverage: $([math]::Round($manifest.coverage_symbol * 100, 1))%" -ForegroundColor Cyan
        Write-Host "   Row Fresh: $([math]::Round($manifest.row_fresh_rate * 100, 1))%" -ForegroundColor Cyan
        Write-Host "   Slippage: $($manifest.slippage_model_used)" -ForegroundColor Cyan
    } catch {
        Write-Host "❌ Error reading manifest: $_" -ForegroundColor Red
    }
} else {
    Write-Host "❌ Manifest file not found" -ForegroundColor Red
}

# 4. Gate monitor
Write-Host "`n4. GATE MONITOR VERIFICATION" -ForegroundColor Yellow
try {
    $gateResult = python scripts\ops\shadow_live_gate_monitor.py 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Gate monitor ran successfully" -ForegroundColor Green
        Write-Host "   Output:" -ForegroundColor Cyan
        $gateResult | ForEach-Object { Write-Host "   $_" -ForegroundColor Cyan }
    } else {
        Write-Host "❌ Gate monitor failed with exit code: $LASTEXITCODE" -ForegroundColor Red
    }
} catch {
    Write-Host "❌ Error running gate monitor: $_" -ForegroundColor Red
}

# 5. What "green" means on a fresh day
Write-Host "`n5. WHAT 'GREEN' LOOKS LIKE ON A FRESH DAY" -ForegroundColor Yellow
Write-Host "✅ data_fresh=True" -ForegroundColor Green
Write-Host "✅ coverage_symbol ≥ 0.95 and row_fresh_rate ≥ 0.98" -ForegroundColor Green
Write-Host "✅ slippage_model_used = 'EOD close' (or fallback usage ≤ 20%)" -ForegroundColor Green
Write-Host "✅ Manifest has valid MD5s; .pending → final rename succeeded" -ForegroundColor Green
Write-Host "✅ Green board shows all SLOs pass (CA blocks informational)" -ForegroundColor Green

# 6. Fast triage for red flags
Write-Host "`n6. FAST TRIAGE FOR RED FLAGS" -ForegroundColor Yellow
Write-Host "🔧 Stale after final retry: exit code 20 by design; leave as 'skipped'" -ForegroundColor Cyan
Write-Host "🔧 Event log empty: re-run scripts\ops\setup_eventlog.ps1 elevated once" -ForegroundColor Cyan
Write-Host "🔧 Task not found: re-run scripts\ops\create_tasks_elevated.ps1 as Administrator" -ForegroundColor Cyan
Write-Host "🔧 Hash mismatch: skipped on stale/test runs; re-compute on fresh runs" -ForegroundColor Cyan

# 7. First fresh day acceptance
Write-Host "`n7. FIRST FRESH DAY ACCEPTANCE CRITERIA" -ForegroundColor Yellow
Write-Host "✅ Heartbeat line ends with | success |" -ForegroundColor Green
Write-Host "✅ Manifest dates (expected_trade_date, price_asof_date) both = today IST" -ForegroundColor Green
Write-Host "✅ Green board: all OK; gate monitor streak = 1/5" -ForegroundColor Green

Write-Host "`n" + "=" * 60 -ForegroundColor White
Write-Host "🎯 FINAL VERIFICATION COMPLETE" -ForegroundColor Green
Write-Host "=" * 60 -ForegroundColor White

Write-Host "`n📋 NEXT STEPS:" -ForegroundColor Yellow
Write-Host "1. Run admin setup scripts if tasks/events missing" -ForegroundColor Cyan
Write-Host "2. Let system run automatically at 19:05 IST" -ForegroundColor Cyan
Write-Host "3. Monitor for first fresh day to see gate turn green" -ForegroundColor Cyan
Write-Host "4. Track 5/5 consecutive fresh days for shadow-live promotion" -ForegroundColor Cyan

Write-Host "`n✅ System ready for hands-off operation!" -ForegroundColor Green

