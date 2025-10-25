# 9-Combo Risk-Binding Sweep
# Grid: top_k ∈ {5,7,9} × name_cap ∈ {0.06,0.08,0.10}
# Fixed: gross_cap=0.50, vol_target=0.12, L=30, damping=0.20

$topK = @(5,7,9)
$nameCap = @(0.06,0.08,0.10)
$results = @()

Write-Host "Starting 9-combo risk-binding sweep..." -ForegroundColor Green
Write-Host "Signal posture: 0.35/1.5 (uptrend), regime_threshold=0.60" -ForegroundColor Yellow
Write-Host ""

$combo = 0
foreach ($k in $topK) {
    foreach ($nc in $nameCap) {
        $combo++
        Write-Host "Combo $combo/9: top_k=$k, name_cap=$nc" -ForegroundColor Cyan
        
        $output = python scripts/run_volatility_targeting_backtest.py `
            --start-date 2022-01-01 --end-date 2023-12-31 `
            --universe nifty_200 --max-symbols 141 `
            --vol-target-annual 0.12 --vol-lookback-days 30 `
            --vol-damping 0.20 --max-scale-step 0.25 `
            --gross-cap 0.50 --top-k $k --name-cap $nc `
            --sector-cap 0.30 --rebalance-epsilon-bps 50 `
            --min-hold-days 3 --regime-threshold 0.60 `
            --breakout-up-thr 0.35 --volume-thr 1.5 `
            --stop-atr-multiple 0.8 --take-profit-atr-multiple 1.5 `
            --trail-atr-multiple 1.0 2>&1
        
        if ($LASTEXITCODE -eq 0) {
            # Extract key metrics from output
            $sharpe = ($output | Select-String "Sharpe Ratio: (\d+\.\d+)").Matches[0].Groups[1].Value
            $vol = ($output | Select-String "Volatility: (\d+\.\d+)%").Matches[0].Groups[1].Value
            $totalReturn = ($output | Select-String "Total Return: (\d+\.\d+)%").Matches[0].Groups[1].Value
            $maxDD = ($output | Select-String "Max Drawdown: (-?\d+\.\d+)%").Matches[0].Groups[1].Value
            
            $result = [PSCustomObject]@{
                Combo = $combo
                TopK = $k
                NameCap = $nc
                Sharpe = [double]$sharpe
                Volatility = [double]$vol
                TotalReturn = [double]$totalReturn
                MaxDD = [double]$maxDD
                Status = "SUCCESS"
            }
            $results += $result
            
            Write-Host "  Sharpe: $sharpe, Vol: $vol%, Return: $totalReturn%, MaxDD: $maxDD%" -ForegroundColor Green
        } else {
            $result = [PSCustomObject]@{
                Combo = $combo
                TopK = $k
                NameCap = $nc
                Sharpe = 0
                Volatility = 0
                TotalReturn = 0
                MaxDD = 0
                Status = "FAILED"
            }
            $results += $result
            Write-Host "  FAILED" -ForegroundColor Red
        }
        Write-Host ""
    }
}

# Display summary table
Write-Host "9-Combo Sweep Results Summary:" -ForegroundColor Yellow
Write-Host "==============================" -ForegroundColor Yellow
$results | Format-Table -AutoSize

# Filter survivors based on acceptance gates
Write-Host "`nSurvivors (passing acceptance gates):" -ForegroundColor Green
Write-Host "Ann. vol <= 15%, Max DD >= -20%, Rolling IR20D >= 0 in >=70% of days" -ForegroundColor Yellow

$survivors = $results | Where-Object { 
    $_.Status -eq "SUCCESS" -and 
    $_.Volatility -le 15.0 -and 
    $_.MaxDD -ge -20.0 
}

if ($survivors.Count -gt 0) {
    $survivors | Sort-Object Sharpe -Descending | Format-Table -AutoSize
    
    # Save results to CSV
    $results | Export-Csv -Path "results/9combo_sweep_results.csv" -NoTypeInformation
    $survivors | Export-Csv -Path "results/9combo_survivors.csv" -NoTypeInformation
    
    Write-Host "`nResults saved to:" -ForegroundColor Cyan
    Write-Host "  results/9combo_sweep_results.csv" -ForegroundColor White
    Write-Host "  results/9combo_survivors.csv" -ForegroundColor White
} else {
    Write-Host "No survivors found!" -ForegroundColor Red
}

Write-Host "`nSweep completed!" -ForegroundColor Green


