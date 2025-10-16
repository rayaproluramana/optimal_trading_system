#!/bin/bash
# Ops Runbook - Resume Trading
# ============================
# Resume normal trading operations

echo "🚀 RESUMING NORMAL TRADING"
echo "=========================="

# Disable conservative mode
echo "Disabling conservative mode..."
python configs/toggles.py --conservative=0

# Reset uncertainty threshold to normal
echo "Resetting uncertainty threshold to p60..."
python configs/toggles.py --uncertainty-p="p60"

# Reset cost ratio cap to normal
echo "Resetting cost ratio cap to 0.30..."
python configs/toggles.py --cost-ratio-cap=0.30

# Enable corrective shadow
echo "Enabling corrective shadow..."
python configs/toggles.py --disable-corrective=0

# Set ensemble mode to hybrid (normal)
echo "Setting ensemble mode to hybrid..."
python configs/toggles.py --ensemble-mode="hybrid"

# Enable live persistence
echo "Enabling live persistence..."
python configs/toggles.py --persist-live=1

echo ""
echo "✅ NORMAL TRADING RESUMED"
echo "========================"
echo "Status:"
echo "  - Conservative mode: DISABLED"
echo "  - Uncertainty threshold: p60 (normal)"
echo "  - Cost ratio cap: 0.30 (normal)"
echo "  - Corrective shadow: ENABLED"
echo "  - Ensemble mode: hybrid (normal)"
echo "  - Live persistence: ENABLED"
echo ""
echo "Full trading operations restored"
echo "New recommendations will be generated"
echo ""
echo "To pause trading again, run:"
echo "  ./scripts/pause_trading.sh"










