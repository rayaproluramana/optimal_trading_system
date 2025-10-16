# NSE Time-Frame Sweep Script with CSV Results Capture
# Runs 8 combinations: H=5,10 × R=D,W-FRI × TR=365D,730D
# Uses --results-csv for reliable metrics capture

$Hs = 5, 10
$Rs = "D", "W-FRI"
$TRs = "365D", "730D"
$CSV = "outputs/analytics/nse_sweep_results.csv"

Write-Host "Starting NSE Time-Frame Sweep: 8 runs total" -ForegroundColor Green
Write-Host "Horizons: $($Hs -join ', ')" -ForegroundColor Yellow
Write-Host "Rebalance: $($Rs -join ', ')" -ForegroundColor Yellow  
Write-Host "Train Spans: $($TRs -join ', ')" -ForegroundColor Yellow
Write-Host "Results CSV: $CSV" -ForegroundColor Cyan

# Ensure output directory exists
New-Item -ItemType Directory -Path "outputs/analytics" -Force | Out-Null

$results = @()

foreach ($H in $Hs) {
    foreach ($R in $Rs) {
        foreach ($TR in $TRs) {
            $runName = "H${H}_R$($R.Replace('-','').ToLower())_TR$TR"
            Write-Host "`n=== Running $runName ===" -ForegroundColor Cyan
            
            try {
                $startTime = Get-Date
                
                # Use --results-csv for reliable metrics capture
                $output = python -m cli.run_wf backtest wf `
                    --config configs/presets/nse_equities.yaml `
                    --set "targets.horizons=[$H]" `
                    --set "backtest.rebalance=$R" `
                    --set "backtest.walkforward.train_span=$TR" `
                    --results-csv $CSV 2>&1
                
                $endTime = Get-Date
                $duration = ($endTime - $startTime).TotalSeconds
                
                Write-Host "Completed $runName in $([math]::Round($duration, 1))s" -ForegroundColor Green
                
                $results += [PSCustomObject]@{
                    Run       = $runName
                    Horizon   = $H
                    Rebalance = $R
                    TrainSpan = $TR
                    Duration  = $duration
                    Status    = "Success"
                    Output    = $output
                }
            }
            catch {
                Write-Host "Failed $runName : $($_.Exception.Message)" -ForegroundColor Red
                $results += [PSCustomObject]@{
                    Run       = $runName
                    Horizon   = $H
                    Rebalance = $R
                    TrainSpan = $TR
                    Duration  = 0
                    Status    = "Failed"
                    Output    = $_.Exception.Message
                }
            }
        }
    }
}

Write-Host "`n=== Sweep Complete ===" -ForegroundColor Green
Write-Host "Total runs: $($results.Count)" -ForegroundColor Yellow
Write-Host "Successful: $(($results | Where-Object Status -eq 'Success').Count)" -ForegroundColor Green
Write-Host "Failed: $(($results | Where-Object Status -eq 'Failed').Count)" -ForegroundColor Red

# Save execution summary
$results | Export-Csv -Path "nse_timeframe_sweep_execution.csv" -NoTypeInformation
Write-Host "`nExecution summary saved to: nse_timeframe_sweep_execution.csv" -ForegroundColor Cyan

# Check if results CSV was created and show metrics
if (Test-Path $CSV) {
    Write-Host "`nMetrics CSV created: $CSV" -ForegroundColor Green
    Write-Host "Run ranking analysis with:" -ForegroundColor Yellow
    Write-Host "python scripts/diagnostics/rank_sweep_csv.py $CSV" -ForegroundColor White
}
else {
    Write-Host "`nWarning: Results CSV not created at $CSV" -ForegroundColor Red
}

# Display execution summary table
$results | Format-Table -AutoSize