#!/usr/bin/env bash
# tasks.sh
# Bash automation for sandbox_copilot daily workflow
# Usage: ./scripts/tasks.sh --date 2025-08-14 --horizon 5 --symbols "SBIN,TCS,INFY"

set -e  # Exit on any error

# Default values
DATE=$(date +%Y-%m-%d)
HORIZON=5
SYMBOLS="SBIN,TCS,INFY"

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --date)
            DATE="$2"
            shift 2
            ;;
        --horizon)
            HORIZON="$2"
            shift 2
            ;;
        --symbols)
            SYMBOLS="$2"
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [--date YYYY-MM-DD] [--horizon DAYS] [--symbols SYMBOL_LIST]"
            echo "Example: $0 --date 2025-08-14 --horizon 5 --symbols 'SBIN,TCS,INFY'"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "🚀 Sandbox Copilot Daily Workflow"
echo "Date: $DATE | Horizon: $HORIZON days | Symbols: $SYMBOLS"
echo "Artifacts will be created under: sandbox_copilot/artifacts/"
echo ""

# Ensure we're in the right directory
if [ ! -d "sandbox_copilot" ]; then
    echo "❌ Error: Must run from parent directory of sandbox_copilot/"
    exit 1
fi

cd sandbox_copilot

echo "== 1. Meta-weights (if missing) =="
python -m src.model_select_cli --features synth --target-horizon $HORIZON || {
    echo "⚠️  Meta-weights step had issues but continuing..."
}

echo "== 2. Calibration =="
python -m src.calibration_cli --horizon $HORIZON || {
    echo "⚠️  Calibration step had issues but continuing..."
}

echo "== 3. Batch Analysis =="
python -m src.batch_360 --horizon $HORIZON --out-dir artifacts/daily || {
    echo "❌ Batch analysis failed!"
    exit 1
}

echo "== 4. Batch Backtest =="
DAY_DIR="artifacts/daily/$DATE"
if [ -d "$DAY_DIR" ]; then
    python -m src.batch_backtest --day-dir "$DAY_DIR" || {
        echo "⚠️  Backtest step had issues but continuing..."
    }
else
    echo "⚠️  Day directory $DAY_DIR not found, skipping backtest"
fi

echo "== 5. Drift Detection (if reference exists) =="
REF_FILE="artifacts/reference/features_snapshot.json"
CUR_FILE="artifacts/daily/$DATE/features_snapshot_$DATE.json"
if [ -f "$REF_FILE" ] && [ -f "$CUR_FILE" ]; then
    python -m src.drift_cli --ref "$REF_FILE" --cur "$CUR_FILE" --out-dir "artifacts/drift/$DATE" || {
        echo "⚠️  Drift detection had issues but continuing..."
    }
else
    echo "⚠️  Reference or current snapshot missing, skipping drift detection"
fi

echo "== 6. Explainability =="
python -m src.explain_cli --model sandbox_ensemble_v1 --out-dir "artifacts/explain/$DATE" --per-regime true || {
    echo "⚠️  Explain step had issues but continuing..."
}

echo "== 7. PR Checklist =="
if [ -d "$DAY_DIR" ]; then
    if python -m src.pr_checklist --day-dir "$DAY_DIR"; then
        echo "✅ PR Checklist passed!"
    else
        echo "❌ PR Checklist failed - review artifacts before merge"
    fi
else
    python -m src.pr_checklist --no-smoke
    echo "⚠️  Running basic checklist without day-specific validation"
fi

echo ""
echo "🎉 Daily workflow complete!"
echo "📁 Check artifacts/ directory for outputs"

# Optional: Quick summary
SUMMARY_FILE="artifacts/daily/$DATE/batch_summary.json"
if [ -f "$SUMMARY_FILE" ]; then
    echo ""
    echo "📊 Quick Summary:"
    
    # Extract action counts using grep/sed (avoiding jq dependency)
    BUY_COUNT=$(grep -o '"BUY":[0-9]*' "$SUMMARY_FILE" | cut -d: -f2 || echo "0")
    HOLD_COUNT=$(grep -o '"HOLD":[0-9]*' "$SUMMARY_FILE" | cut -d: -f2 || echo "0")
    AVOID_COUNT=$(grep -o '"AVOID":[0-9]*' "$SUMMARY_FILE" | cut -d: -f2 || echo "0")
    
    echo "  BUY: $BUY_COUNT"
    echo "  HOLD: $HOLD_COUNT"
    echo "  AVOID: $AVOID_COUNT"
fi

cd ..
