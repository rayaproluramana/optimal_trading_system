#!/bin/bash
# One-Button "Prove It" Run (End-to-End)
# File: scripts/prove_it_run.sh

set -euo pipefail

EXP_ID=${1:-nse_hybrid30d_real_data_test}
DB=${DB:-trading}
USER=${USER:-root}
PASS=${PASS:-root}

echo "🚀 PROVING REAL DATA SYSTEM - END-TO-END TEST"
echo "=============================================="
echo "Experiment ID: $EXP_ID"
echo "Database: $DB"
echo ""

# 1) Runtime Guards
echo "🛡️  STEP 1: Runtime Guards"
echo "---------------------------"
python -c "import runtime.guards.no_mock_guard; print('✅ No-mock guard passed')"
echo ""

# 2) Backtest + Persist
echo "📊 STEP 2: Enhanced Production Backtest"
echo "---------------------------------------"
python enhanced_production_backtester.py \
  --ensemble-mode hybrid --horizon 30d \
  --policy entry_tuned_a --exits exit_tuned_a \
  --use-cost-gating 1 --use-uncertainty-filters 1 \
  --universe-config configs/universe.yaml \
  --persist 1 --exp-id "$EXP_ID" --no-retrain 1
echo ""

# 3) P&L Snapshot
echo "💰 STEP 3: P&L Snapshot"
echo "------------------------"
python reports/pnl_snapshot.py --exp-id "$EXP_ID"
echo ""

# 4) KPI Verification
echo "📈 STEP 4: KPI Verification"
echo "---------------------------"
mysql -u "$USER" -p"$PASS" -D "$DB" < sql/kpi_equity_compound.sql
echo ""

# 5) Integrity Checks
echo "🔍 STEP 5: Database Integrity Checks"
echo "------------------------------------"
mysql -u "$USER" -p"$PASS" -D "$DB" < sql/integrity_real_data.sql
echo ""

# 6) Freeze Artifacts
echo "🧊 STEP 6: Freeze Artifacts"
echo "---------------------------"
bash ci/freeze_artifacts.sh "$EXP_ID"
echo ""

# 7) Verify Lineage
echo "📋 STEP 7: Verify Lineage"
echo "------------------------"
python -c "
from runtime.lineage.lineage_stamp import verify_lineage
if verify_lineage('$EXP_ID'):
    print('✅ Lineage verification passed')
else:
    print('❌ Lineage verification failed')
    exit(1)
"
echo ""

# 8) Final Summary
echo "🎯 FINAL SUMMARY"
echo "================"
echo "✅ Runtime guards: PASSED"
echo "✅ Production backtest: COMPLETED"
echo "✅ P&L snapshot: GENERATED"
echo "✅ KPI verification: COMPLETED"
echo "✅ Integrity checks: COMPLETED"
echo "✅ Artifacts frozen: COMPLETED"
echo "✅ Lineage verified: PASSED"
echo ""
echo "🚀 PROOF COMPLETE: Real data system verified end-to-end"
echo "Experiment ID: $EXP_ID"
echo "All components using real data only - no mock/synthetic data detected"











