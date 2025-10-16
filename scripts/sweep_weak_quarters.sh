#!/bin/bash
# scripts/sweep_weak_quarters.sh
# Sweep horizons 3,5,10 × rebalances D,W-FRI on Q1/Q4 for weak quarter improvements

set -e

echo "Starting weak quarter sweep..."
echo "Running horizon/rebalance combinations for Q1/Q4 improvements"

# Create output directory
mkdir -p outputs/analytics

# Run the four combinations as specified in the patch
echo "Running h3_rD..."
python -m cli.run_wf backtest wf --config configs/presets/nse_equities.yaml \
  --set targets.horizons=[3]  --set backtest.rebalance="D"      --results-csv outputs/analytics/sweep_weak.csv

echo "Running h5_rD..."
python -m cli.run_wf backtest wf --config configs/presets/nse_equities.yaml \
  --set targets.horizons=[5]  --set backtest.rebalance="D"      --results-csv outputs/analytics/sweep_weak.csv

echo "Running h10_rD..."
python -m cli.run_wf backtest wf --config configs/presets/nse_equities.yaml \
  --set targets.horizons=[10] --set backtest.rebalance="D"      --results-csv outputs/analytics/sweep_weak.csv

echo "Running h3_rW-FRI..."
python -m cli.run_wf backtest wf --config configs/presets/nse_equities.yaml \
  --set targets.horizons=[3]  --set backtest.rebalance="W-FRI"  --results-csv outputs/analytics/sweep_weak.csv

echo "Sweep complete. Analyzing results..."
python scripts/diagnostics/kpi_batch_from_csv.py outputs/analytics/sweep_weak.csv --gates --sort-by p@k

echo "Weak quarter sweep completed!"
