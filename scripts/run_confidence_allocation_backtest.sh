#!/usr/bin/env bash
set -euo pipefail
python - <<'PY'
from src.execution.confidence_allocator import AllocatorCfg, apply_allocator
cfg = AllocatorCfg(
    min_confidence=0.45,     # start from your decile analysis
    conf_floor=0.45,
    conf_ceiling=0.80,
    max_qty_multiplier=2.5,
    heat_cap_pct=0.60,
    capital=1_000_000,
)
path = apply_allocator(cfg)
print("[OK] trades prepared:", path)
PY

# IMPORTANT: modify your backtester to accept an override trades path if supported.
# If not, symlink/overwrite a temp path safely:
cp -f reports/trades_conf_weighted.parquet reports/trades.parquet

# Run your existing comprehensive backtest entrypoint
python src/batch_backtest_fixed.py --config configs/prod_backtest.yaml


















