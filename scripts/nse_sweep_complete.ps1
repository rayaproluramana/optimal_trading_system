# One-liner NSE Time-Frame Sweep + Rank + Promote (PowerShell)
# Runs sweep, ranks results with confidence intervals, and promotes best config

$CSV = "outputs/analytics/nse_sweep_results.csv"
Write-Host "🚀 Starting NSE Time-Frame Sweep + Analysis" -ForegroundColor Green

# Clean previous results
Remove-Item $CSV -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path "overrides", "outputs/analytics" -Force | Out-Null

# Define sweep parameters
$Hs = @(5, 10)
$Rs = @("D", "W-FRI")
$TRs = @("365D", "730D")

Write-Host "📊 Running 8-run sweep..." -ForegroundColor Yellow
$successCount = 0
$failCount = 0

# Run sweep
foreach ($H in $Hs) {
    foreach ($R in $Rs) {
        foreach ($TR in $TRs) {
            $runName = "H${H}_R$($R.Replace('-',''))_TR$TR"
            Write-Host "  Running $runName..." -ForegroundColor Cyan
            
            # Create overlay
            $overlayContent = @"
targets: { horizons: [$H] }
backtest:
  rebalance: "$R"
  walkforward: { train_span: "$TR" }
"@
            $overlayPath = "overrides/h${H}_r$($R.Replace('-',''))_tr$TR.yaml"
            Set-Content -Path $overlayPath -Value $overlayContent -Encoding UTF8
            
            # Run backtest
            try {
                python -m cli.run_wf wf `
                    --config configs/presets/nse_equities.yaml `
                    --overlay $overlayPath `
                    --results-csv $CSV 2>$null
                $successCount++
            }
            catch {
                $failCount++
            }
        }
    }
}

Write-Host "✅ Sweep complete: $successCount successful, $failCount failed" -ForegroundColor Green

# Check if CSV was created
if (-not (Test-Path $CSV)) {
    Write-Host "❌ No results CSV created. Check CLI errors above." -ForegroundColor Red
    exit 1
}

# Rank results with confidence intervals
Write-Host ""
Write-Host "📈 Ranking results with Fisher CI..." -ForegroundColor Yellow
python scripts/diagnostics/rank_sweep_csv.py $CSV

# Promote best config
Write-Host ""
Write-Host "🏆 Promoting best config..." -ForegroundColor Yellow
python scripts/diagnostics/promote_best_from_csv.py $CSV

Write-Host ""
Write-Host "🎯 Complete! Use the promoted overlay for production runs." -ForegroundColor Green
