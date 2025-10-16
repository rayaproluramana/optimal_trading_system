#!/usr/bin/env bash
set -euo pipefail

# --- config ---
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_DIR"

PY="python"
CSV_DIR="outputs/analytics"
REL_DIR="models/releases"         # release snapshots live here
CUR_LINK="models/current"         # symlink to active release
BEST_CFG="overrides/best_nse.yaml"
LATEST_DIR="outputs/latest"

ensure_release_dir() { mkdir -p "$REL_DIR" "$(dirname "$CUR_LINK")" "$CSV_DIR" outputs/logs; }

case "${1:-}" in
  train_guarded_publish)
    ensure_release_dir
    # 1) strict WF with PASS required
    $PY -m cli.run_wf backtest wf \
      --config "$BEST_CFG" \
      --set gates.costs.min_days=60 \
      --set gates.performance.precision_min_days=60 \
      --set backtest.limits.turnover_limit=0.80 \
      --results-csv "$CSV_DIR/weekly_strict.csv"

    $PY scripts/diagnostics/kpi_batch_from_csv.py "$CSV_DIR/weekly_strict.csv" --latest 1 --gates --require-pass

    # 2) publish: snapshot run_dir+report+lineage as a release
    RUN_DIR=$($PY - <<'PY'
import json,glob,os
paths=sorted(glob.glob("outputs/**/report.json", recursive=True))
print(os.path.dirname(paths[-1]) if paths else "")
PY
)
    if [ -z "$RUN_DIR" ]; then echo "No report found to publish"; exit 1; fi
    TS=$(date +%Y%m%d-%H%M%S)
    REL="$REL_DIR/release-$TS"
    mkdir -p "$REL"
    rsync -a "$RUN_DIR/" "$REL/"

    # 3) atomically switch 'current'
    ln -sfn "../../$REL" "$CUR_LINK"
    echo "Published: $REL  ->  $CUR_LINK"
    ;;

  score_daily)
    ensure_release_dir
    if [ ! -L "$CUR_LINK" ]; then
      echo "No published model release yet; falling back to BEST config."
      $PY -m cli.run_wf best --mode score \
        --results-csv "$CSV_DIR/papertrade_orders.csv"
      exit 0
    fi
    # Use the frozen override inside the release if present; else use BEST
    OV=$(ls "$CUR_LINK"/override*.yaml 2>/dev/null | head -n1 || true)
    CFG="${OV:-$BEST_CFG}"
    $PY -m cli.run_wf best --mode score \
      --config "$CFG" \
      --results-csv "$CSV_DIR/papertrade_orders.csv"
    ;;

  nightly_wf_accumulate)
    ensure_release_dir
    $PY -m cli.run_wf backtest wf \
      --config "$BEST_CFG" \
      --set metrics.precision.top=0.08 \
      --set metrics.precision.smooth_span=3 \
      --set backtest.limits.turnover_limit=0.90 \
      --set gates.costs.min_days=40 \
      --results-csv "$CSV_DIR/daily_best.csv"
    ;;

  strict_if_ready)
    # flips to strict only when both precision/slippage n_days are ready
    READY=$($PY - <<'PY'
import json
try:
  d=json.load(open("outputs/latest/report.json"))
  p=(d.get("precision",{}) or {}).get("n_days") or 0
  s=(d.get("slippage",{}) or {}).get("n_days") or 0
  print(int(p>=60 and s>=60))
except Exception:
  print(0)
PY
)
    if [ "$READY" = "1" ]; then
      "$0" train_guarded_publish
    else
      echo "strict_if_ready: not enough sample yet; skipping."
    fi
    ;;

  *)
    echo "usage: run_job.sh {train_guarded_publish|score_daily|nightly_wf_accumulate|strict_if_ready}"
    exit 2
    ;;
esac


