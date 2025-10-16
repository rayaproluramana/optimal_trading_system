# NSE Time-Frame Results Analysis (Updated for CSV format)
# Reads from CSV results and creates comparison table

Write-Host "Analyzing NSE Time-Frame Sweep Results..." -ForegroundColor Green

$csvPath = "outputs/analytics/nse_sweep_results.csv"

if (Test-Path $csvPath) {
    Write-Host "Reading results from: $csvPath" -ForegroundColor Yellow
    
    try {
        $results = Import-Csv $csvPath
        
        if ($results.Count -gt 0) {
            Write-Host "`n=== Results Summary ===" -ForegroundColor Green
            
            # Sort by IR (Information Ratio) descending
            $sortedResults = $results | Sort-Object { [double]$_.ir } -Descending
            
            Write-Host "`nTop 3 by Information Ratio:" -ForegroundColor Cyan
            $sortedResults | Select-Object -First 3 | Format-Table label, ir, ic, net, turnover, coverage -AutoSize
            
            Write-Host "`nAll Results (sorted by IR):" -ForegroundColor Cyan
            $sortedResults | Format-Table label, ir, ic, net, turnover, coverage -AutoSize
            
            # Key insights
            $bestRun = $sortedResults[0]
            Write-Host "`n=== Key Insights ===" -ForegroundColor Magenta
            Write-Host "Best performing run: $($bestRun.label)" -ForegroundColor Yellow
            Write-Host "  - IR: $($bestRun.ir), IC: $($bestRun.ic)" -ForegroundColor White
            Write-Host "  - Net PnL: $($bestRun.net), Turnover: $($bestRun.turnover)" -ForegroundColor White
            Write-Host "  - Coverage: $($bestRun.coverage)" -ForegroundColor White
            
            # Turnover analysis
            $avgTurnover = ($sortedResults | Measure-Object turnover -Average).Average
            Write-Host "`nAverage Turnover: $([math]::Round($avgTurnover, 4))" -ForegroundColor Cyan
            
            # Coverage analysis
            $avgCoverage = ($sortedResults | Measure-Object coverage -Average).Average
            Write-Host "Average Coverage: $([math]::Round($avgCoverage, 4))" -ForegroundColor Cyan
            
            # IR analysis
            $avgIR = ($sortedResults | Measure-Object ir -Average).Average
            Write-Host "Average IR: $([math]::Round($avgIR, 4))" -ForegroundColor Cyan
            
            Write-Host "`nFor detailed ranking, run:" -ForegroundColor Yellow
            Write-Host "python scripts/diagnostics/rank_sweep_csv.py $csvPath" -ForegroundColor White
            
        }
        else {
            Write-Host "No data found in CSV file" -ForegroundColor Red
        }
    }
    catch {
        Write-Host "Error reading CSV: $($_.Exception.Message)" -ForegroundColor Red
    }
}
else {
    Write-Host "CSV results file not found: $csvPath" -ForegroundColor Red
    Write-Host "Run the sweep script first to generate results:" -ForegroundColor Yellow
    Write-Host "powershell -ExecutionPolicy Bypass -File scripts/nse_timeframe_sweep.ps1" -ForegroundColor White
}
