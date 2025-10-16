# scripts/nse_get_numbers.ps1
# PowerShell script to get actual backtest numbers
# Usage: .\scripts\nse_get_numbers.ps1

Write-Host "Getting NSE Backtest Numbers..." -ForegroundColor Green
Write-Host "=================================" -ForegroundColor Green

# 1) Baseline "best" KPI snapshot
Write-Host "`n1. Running baseline backtest..." -ForegroundColor Yellow
python -m cli.run_wf best --results-csv outputs/analytics/nse_runs.csv

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Baseline run completed" -ForegroundColor Green
    
    # Show latest results
    Write-Host "`n2. Analyzing latest results..." -ForegroundColor Yellow
    python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/nse_runs.csv --latest 1 --gates --require-pass
    
    if ($LASTEXITCODE -eq 2) {
        Write-Host "❌ Gate check failed - some runs did not pass acceptance gates" -ForegroundColor Red
        exit 2
    }
    
    Write-Host "`n3. Summary statistics..." -ForegroundColor Yellow
    python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/nse_runs.csv --top 5
} else {
    Write-Host "❌ Baseline run failed" -ForegroundColor Red
    exit 1
}

Write-Host "`n=================================" -ForegroundColor Green
Write-Host "Numbers extraction complete!" -ForegroundColor Green
Write-Host "Check outputs/analytics/nse_runs.csv for detailed results" -ForegroundColor Cyan
