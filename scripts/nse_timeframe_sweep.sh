#!/bin/bash
# NSE Time-Frame Sweep Script with CSV Results Capture (Bash version)
# Runs 8 combinations: H=5,10 × R=D,W-FRI × TR=365D,730D
# Uses --results-csv for reliable metrics capture

set -e

Hs=(5 10)
Rs=("D" "W-FRI")
TRs=("365D" "730D")
CSV="outputs/analytics/nse_sweep_results.csv"

echo "Starting NSE Time-Frame Sweep: 8 runs total"
echo "Horizons: ${Hs[*]}"
echo "Rebalance: ${Rs[*]}"
echo "Train Spans: ${TRs[*]}"
echo "Results CSV: $CSV"

# Ensure output directory exists
mkdir -p outputs/analytics

success_count=0
fail_count=0

for H in "${Hs[@]}"; do
    for R in "${Rs[@]}"; do
        for TR in "${TRs[@]}"; do
            run_name="H${H}_R${R//-/}_TR${TR}"
            echo ""
            echo "=== Running $run_name ==="
            
            start_time=$(date +%s.%N)
            
            # Use --results-csv for reliable metrics capture
            if python -m cli.run_wf backtest wf \
                --config configs/presets/nse_equities.yaml \
                --set "targets.horizons=[$H]" \
                --set "backtest.rebalance=$R" \
                --set "backtest.walkforward.train_span=$TR" \
                --results-csv "$CSV" 2>&1; then
                
                end_time=$(date +%s.%N)
                duration=$(echo "$end_time - $start_time" | bc)
                
                echo "Completed $run_name in $(printf "%.1f" "$duration")s"
                ((success_count++))
            else
                echo "Failed $run_name"
                ((fail_count++))
            fi
        done
    done
done

echo ""
echo "=== Sweep Complete ==="
echo "Total runs: $((success_count + fail_count))"
echo "Successful: $success_count"
echo "Failed: $fail_count"

# Check if results CSV was created and show metrics
if [ -f "$CSV" ]; then
    echo ""
    echo "Metrics CSV created: $CSV"
    echo "Run ranking analysis with:"
    echo "python scripts/diagnostics/rank_sweep_csv.py $CSV"
else
    echo ""
    echo "Warning: Results CSV not created at $CSV"
fi
