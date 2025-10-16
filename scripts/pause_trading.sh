#!/bin/bash
# Ops Runbook - Pause Trading
# ===========================
# Pause trading but keep API live

echo "🛡️ PAUSING TRADING - KEEPING API LIVE"
echo "====================================="

# Set conservative mode
echo "Setting conservative mode..."
python configs/toggles.py --conservative=1 --uncertainty-p="p70" --cost-ratio-cap=0.25

# Disable corrective shadow
echo "Disabling corrective shadow..."
python configs/toggles.py --disable-corrective=1

# Set ensemble mode to weighted (more conservative)
echo "Setting ensemble mode to weighted..."
python configs/toggles.py --ensemble-mode="weighted"

# Disable live persistence (API read-only)
echo "Disabling live persistence (API read-only)..."
python configs/toggles.py --persist-live=0

echo ""
echo "✅ TRADING PAUSED - API REMAINS LIVE"
echo "===================================="
echo "Status:"
echo "  - Conservative mode: ENABLED"
echo "  - Uncertainty threshold: p70 (stricter)"
echo "  - Cost ratio cap: 0.25 (more conservative)"
echo "  - Corrective shadow: DISABLED"
echo "  - Ensemble mode: weighted (conservative)"
echo "  - Live persistence: DISABLED (read-only)"
echo ""
echo "API endpoints remain available for monitoring"
echo "No new recommendations will be generated"
echo ""
echo "To resume normal trading, run:"
echo "  ./scripts/resume_trading.sh"










