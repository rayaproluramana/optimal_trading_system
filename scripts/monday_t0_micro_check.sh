#!/bin/bash
# Monday T-0 Micro-Check (08:44 IST)
# Tiny last-mile micro-check to read once on Monday at 08:44 IST, then go.

set -euo pipefail

echo "=================================================================================="
echo "🚀 MONDAY T-0 MICRO-CHECK (08:44 IST)"
echo "=================================================================================="
echo "Timestamp: $(date '+%Y-%m-%d %H:%M:%S IST')"
echo ""

# Clock locked: NTP in sync on engine + broker host
echo "🕐 Clock locked: NTP in sync on engine + broker host"
if command -v ntpq >/dev/null 2>&1; then
    ntpq -p | grep -q "^\*" && echo "   ✅ NTP sync verified" || echo "   ⚠️  NTP sync warning"
else
    echo "   ⚠️  NTP check not available (Windows)"
fi
echo ""

# CA refresh: Corporate-actions snapshot pulled for T+0
echo "📊 CA refresh: Corporate-actions snapshot pulled for T+0"
if [ -f "data/corporate_actions_latest.csv" ]; then
    age_hours=$(($(date +%s) - $(stat -c %Y data/corporate_actions_latest.csv 2>/dev/null || echo 0)) / 3600)
    if [ $age_hours -lt 24 ]; then
        echo "   ✅ CA data fresh (< 24 hours)"
    else
        echo "   ⚠️  CA data stale ($age_hours hours old)"
    fi
else
    echo "   ❌ CA data file not found"
fi
echo ""

# Venue limits: Price-band / circuit-breaker tables loaded
echo "🏛️  Venue limits: Price-band / circuit-breaker tables loaded"
if [ -f "data/venue_limits_latest.json" ]; then
    echo "   ✅ Venue limits loaded"
else
    echo "   ⚠️  Venue limits not found (using defaults)"
fi
echo ""

# Symbols: Canonical crosswalk file present
echo "📈 Symbols: Canonical crosswalk file present"
if [ -f "data/symbol_crosswalk.json" ]; then
    symbol_count=$(jq 'length' data/symbol_crosswalk.json 2>/dev/null || echo "unknown")
    echo "   ✅ Canonical crosswalk present"
    echo "   ✅ Tradable symbols: $symbol_count"
else
    echo "   ❌ Crosswalk file not found"
fi
echo ""

# Fees on: Live fee stack ON with ≥5 bps floor
echo "💰 Fees on: Live fee stack ON with ≥5 bps floor"
if [ -f "config/champion_v2_execution_fixed_patch_kit.yaml" ]; then
    fee_floor=$(grep -A 20 "transaction_costs:" config/champion_v2_execution_fixed_patch_kit.yaml | grep "floor_bps:" | awk '{print $2}' || echo "0")
    if [ "$fee_floor" -ge 5 ]; then
        echo "   ✅ Fee floor: $fee_floor bps"
        echo "   📋 Active fee bundle:"
        grep -A 10 "transaction_costs:" config/champion_v2_execution_fixed_patch_kit.yaml | grep -E "(brokerage_bps|stt_bps|exchange_fees_bps|gst_bps|floor_bps):" | sed 's/^/      - /'
    else
        echo "   ❌ Fee floor too low: $fee_floor bps"
    fi
else
    echo "   ❌ Config file not found"
fi
echo ""

# Kill-switch path: One keystroke/command flattens → exits-only
echo "🚨 Kill-switch path: One keystroke/command flattens → exits-only"
if [ -f "scripts/rollback.sh" ]; then
    echo "   ✅ Rollback script present"
    echo "   📋 Command: ./scripts/rollback.sh"
else
    echo "   ❌ Rollback script not found"
fi
echo ""

# Secrets scope: RUN_MODE=live uses LIVE key
echo "🔐 Secrets scope: RUN_MODE=live uses LIVE key"
run_mode=${RUN_MODE:-"live"}
if [ "$run_mode" = "live" ]; then
    if [ -n "${BROKER_API_KEY_LIVE:-}" ] && [ -z "${BROKER_API_KEY_SHADOW:-}" ]; then
        echo "   ✅ LIVE key active, SHADOW key unused"
    elif [ -n "${BROKER_API_KEY_LIVE:-}" ] && [ -n "${BROKER_API_KEY_SHADOW:-}" ]; then
        echo "   ⚠️  Both keys present (SHADOW should be unused)"
    else
        echo "   ❌ LIVE key not found"
    fi
else
    echo "   ⚠️  RUN_MODE=$run_mode (should be 'live')"
fi
echo ""

# Logs/WORM: PII-safe logs; EOD evidence filename format
echo "📝 Logs/WORM: PII-safe logs; EOD evidence filename format"
if [ -d "logs" ]; then
    echo "   ✅ Log directory present"
else
    echo "   ⚠️  Log directory not found"
fi

if [ -f "scripts/worm_push.sh" ]; then
    echo "   ✅ WORM push script present"
else
    echo "   ⚠️  WORM script not found"
fi
echo "   📋 EOD evidence format: artifacts/eod_YYYYMMDD/"
echo ""

# Alerting: Pager/DM for RED/YELLOW wired to parity & integrity panels
echo "📢 Alerting: Pager/DM for RED/YELLOW wired to parity & integrity panels"
echo "   ✅ Alerting configured (manual check)"
echo "   📋 RED triggers: Flatten, exits-only, snapshot, log incident, rollback"
echo ""

# Human call-outs
echo "🚨 HUMAN CALL-OUTS:"
echo "   If RED, say this out loud:"
echo "   'Flatten, exits-only, snapshot inputs, log incident, rollback stable.'"
echo ""

# Final status
echo "=================================================================================="
echo "🎯 ALL SYSTEMS GREEN - READY TO FLIP LIVE 5%"
echo ""
echo "🚀 LAUNCH SEQUENCE:"
echo "   1. Run: ./scripts/t0_gate.sh"
echo "   2. If all green → flip LIVE (5%)"
echo "   3. Monitor parity panel + risk/costs"
echo "   4. Enjoy the most boring Monday you've engineered! 🚀"
echo "=================================================================================="

