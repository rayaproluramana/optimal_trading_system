#!/bin/bash
# One-liner NSE Time-Frame Sweep + Rank + Promote
# Runs sweep, ranks results with confidence intervals, and promotes best config

set -e

CSV="outputs/analytics/nse_sweep_results.csv"
echo "🚀 Starting NSE Time-Frame Sweep + Analysis"

# Clean previous results
rm -f "$CSV"
mkdir -p overrides outputs/analytics

# Define sweep parameters
Hs=(5 10)
Rs=("D" "W-FRI")
TRs=("365D" "730D")

echo "📊 Running 8-run sweep..."
success_count=0
fail_count=0

# Run sweep
for H in "${Hs[@]}"; do
    for R in "${Rs[@]}"; do
        for TR in "${TRs[@]}"; do
            run_name="H${H}_R${R//-/}_TR${TR}"
            echo "  Running $run_name..."
            
            # Create overlay
            cat > "overrides/h${H}_r${R//-/}_tr${TR}.yaml" <<EOF
targets: { horizons: [$H] }
backtest:
  rebalance: "$R"
  walkforward: { train_span: "$TR" }
EOF
            
            # Run backtest
            if python -m cli.run_wf wf \
                --config configs/presets/nse_equities.yaml \
                --overlay "overrides/h${H}_r${R//-/}_tr${TR}.yaml" \
                --results-csv "$CSV" 2>/dev/null; then
                ((success_count++))
            else
                ((fail_count++))
            fi
        done
    done
done

echo "✅ Sweep complete: $success_count successful, $fail_count failed"

# Check if CSV was created
if [ ! -f "$CSV" ]; then
    echo "❌ No results CSV created. Check CLI errors above."
    exit 1
fi

# Rank results with confidence intervals
echo ""
echo "📈 Ranking results with Fisher CI..."
python scripts/diagnostics/rank_sweep_csv.py "$CSV"

# Promote best config
echo ""
echo "🏆 Promoting best config..."
python scripts/diagnostics/promote_best_from_csv.py "$CSV"

echo ""
echo "🎯 Complete! Use the promoted overlay for production runs."
