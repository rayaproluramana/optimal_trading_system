#!/bin/bash
#
# Run staged risk calibration tests
#

set -e

# Configuration
START_DATE="2024-04-01"
END_DATE="2024-04-30"
HORIZON="3d"
CONFIG="configs/model_ensemble.yaml"

echo "=========================================="
echo "STAGED RISK CALIBRATION TESTS"
echo "=========================================="
echo "Period: $START_DATE to $END_DATE"
echo "Horizon: $HORIZON"
echo "Config: $CONFIG"
echo "=========================================="
echo ""

# Test 1: Risk Off (strictness=0.0)
echo "[1/3] Running RISK-OFF test (strictness=0.0)..."
python enhanced_production_backtester.py \
  --exp-id risk_off_test \
  --start-date $START_DATE \
  --end-date $END_DATE \
  --horizon $HORIZON \
  --config $CONFIG \
  --risk-strictness 0.0

echo ""
echo "=========================================="
echo ""

# Test 2: Soft Risk (strictness=0.5)
echo "[2/3] Running SOFT-RISK test (strictness=0.5)..."
python enhanced_production_backtester.py \
  --exp-id soft_risk_test \
  --start-date $START_DATE \
  --end-date $END_DATE \
  --horizon $HORIZON \
  --config $CONFIG \
  --risk-strictness 0.5

echo ""
echo "=========================================="
echo ""

# Test 3: Strict Risk (strictness=1.0)
echo "[3/3] Running STRICT-RISK test (strictness=1.0)..."
python enhanced_production_backtester.py \
  --exp-id strict_risk_test \
  --start-date $START_DATE \
  --end-date $END_DATE \
  --horizon $HORIZON \
  --config $CONFIG \
  --risk-strictness 1.0

echo ""
echo "=========================================="
echo "ALL TESTS COMPLETE"
echo "=========================================="
echo ""

# Compare results
echo "Generating comparison report..."
python scripts/compare_risk_levels.py \
  --exp-ids risk_off_test soft_risk_test strict_risk_test

echo ""
echo "Comparison complete! Check artifacts/risk_comparison/ for plots."



