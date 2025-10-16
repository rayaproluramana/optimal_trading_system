# Setup Windows Event Log PTS Source
# Run this script as Administrator

Write-Host "Setting up Windows Event Log PTS Source..." -ForegroundColor Green

# Create PTS event source if it doesn't exist
try {
    if (-not (Get-EventLog -LogName Application -Source "PTS" -ErrorAction SilentlyContinue)) {
        New-EventLog -LogName Application -Source "PTS"
        Write-Host "✅ PTS event source created" -ForegroundColor Green
    } else {
        Write-Host "✅ PTS event source already exists" -ForegroundColor Green
    }
} catch {
    Write-Host "ERROR: Failed to create PTS event source: $_" -ForegroundColor Red
    exit 1
}

# Smoke test
try {
    Write-EventLog -LogName Application -Source PTS -EntryType Warning -EventId 2001 -Message "PTS test event - setup complete"
    Write-Host "✅ Test event written" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Failed to write test event: $_" -ForegroundColor Red
    exit 1
}

# Readback verification
try {
    $testEvent = Get-WinEvent -LogName Application -MaxEvents 50 | Where-Object { $_.ProviderName -eq "PTS" } | Select -First 1
    if ($testEvent) {
        Write-Host "✅ Test event verified in Application log" -ForegroundColor Green
        Write-Host "Event ID: $($testEvent.Id), Message: $($testEvent.Message)" -ForegroundColor Cyan
    } else {
        Write-Host "⚠️ Test event not found in Application log" -ForegroundColor Yellow
    }
} catch {
    Write-Host "ERROR: Failed to read test event: $_" -ForegroundColor Red
}

Write-Host "`nPTS Event Log setup complete!" -ForegroundColor Green
Write-Host "Your code can now use:" -ForegroundColor Cyan
Write-Host "  Write-EventLog -LogName Application -Source PTS -EntryType Warning -EventId 2001 -Message 'Your message'" -ForegroundColor Cyan

