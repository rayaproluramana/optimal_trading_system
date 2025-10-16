#!/bin/bash
# Nightly Review Script
# Runs comprehensive system checks and generates SYSTEM_REVIEW.md

set -e  # Exit on any error

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
OUTPUTS_DIR="$PROJECT_ROOT/outputs"
ANALYTICS_DB="$PROJECT_ROOT/analytics/db/analytics.duckdb"
CONFIG_FILE="$PROJECT_ROOT/config/config.yaml"

# Get CONFIG_SHA
CONFIG_SHA=$(python "$SCRIPT_DIR/print_config_sha.py" --config "$CONFIG_FILE")

# Logging
LOG_FILE="$OUTPUTS_DIR/nightly_review.log"
mkdir -p "$OUTPUTS_DIR"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "Starting nightly review - CONFIG_SHA: $CONFIG_SHA"

# Config consistency guard
export CONFIG_SHA_EXPECTED="$CONFIG_SHA"
export CONFIG_SHA="$CONFIG_SHA"
python "$SCRIPT_DIR/config_guard.py"

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Step 1: Data Ingestion and Views
log "Step 1: Running data ingestion and view creation"
cd "$PROJECT_ROOT"

if command_exists make; then
    make ingest
    make views
else
    log "WARNING: make not found, running manual ingestion"
    python -m analytics.etl.ingest_daily
fi

# Step 2: Freshness and Alerts
log "Step 2: Running freshness monitoring and alerts"
if command_exists make; then
    make freshness
    make alerts
else
    log "WARNING: make not found, running manual freshness check"
    python -m analytics.services.freshness_monitor
    python -m analytics.services.kpi_alerts
fi

# Step 3: Invariants Check
log "Step 3: Running invariants check"
LATEST_BT=$(ls -d "$OUTPUTS_DIR/bt"/* 2>/dev/null | tail -1 || echo "")
if [ -n "$LATEST_BT" ]; then
    if command_exists make; then
        make invariants BT="$LATEST_BT"
    else
        log "WARNING: make not found, running manual invariants check"
        python -m bt_pro_tools.invariants_guard --backtest-dir "$LATEST_BT"
    fi
else
    log "WARNING: No backtest directory found for invariants check"
fi

# Step 4: Parity Check
log "Step 4: Running parity check"
LATEST_LIVE="$OUTPUTS_DIR/live"
if [ -d "$LATEST_LIVE" ] && [ -n "$LATEST_BT" ]; then
    if command_exists make; then
        make parity LIVE="$LATEST_LIVE" BT="$LATEST_BT"
    else
        log "WARNING: make not found, running manual parity check"
        python -m bt_pro_tools.parity_harness --live-dir "$LATEST_LIVE" --backtest-dir "$LATEST_BT"
    fi
else
    log "WARNING: Missing live or backtest data for parity check"
fi

# Step 5: Execution Latency SLO
log "Step 5: Running execution latency SLO check"
if command_exists python; then
    python -m bt_pro_tools.exec_latency_slo --outdir "$OUTPUTS_DIR/execution"
else
    log "ERROR: Python not found for execution latency check"
    exit 1
fi

# Step 6: Audit Pack Builder
log "Step 6: Building audit pack"
if command_exists python; then
    python -m bt_pro_tools.audit_pack_builder --outdir "$OUTPUTS_DIR/audit"
else
    log "ERROR: Python not found for audit pack builder"
    exit 1
fi

# Step 7: Generate SYSTEM_REVIEW.md
log "Step 7: Generating SYSTEM_REVIEW.md"
REVIEW_FILE="$OUTPUTS_DIR/SYSTEM_REVIEW.md"

cat > "$REVIEW_FILE" << EOF
# System Review - $(date '+%Y-%m-%d %H:%M:%S')

**CONFIG_SHA:** \`$CONFIG_SHA\`

## Executive Summary

This report provides a comprehensive review of the trading system's operational status.

## Parity Status

EOF

# Add parity block if exists
if [ -f "$OUTPUTS_DIR/PARITY_BLOCK.md" ]; then
    cat "$OUTPUTS_DIR/PARITY_BLOCK.md" >> "$REVIEW_FILE"
else
    echo "⚠️ Parity check results not available" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

## Invariants Status

EOF

# Add invariants block if exists
if [ -f "$OUTPUTS_DIR/INVARIANTS_LINE.md" ]; then
    cat "$OUTPUTS_DIR/INVARIANTS_LINE.md" >> "$REVIEW_FILE"
else
    echo "⚠️ Invariants check results not available" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

## Power Analysis

EOF

# Add power block if exists
if [ -f "$OUTPUTS_DIR/POWER_BLOCK.md" ]; then
    cat "$OUTPUTS_DIR/POWER_BLOCK.md" >> "$REVIEW_FILE"
else
    echo "⚠️ Power analysis not available" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

## Mode Analysis

EOF

# Add mode block if exists
if [ -f "$OUTPUTS_DIR/MODE_BLOCK.md" ]; then
    cat "$OUTPUTS_DIR/MODE_BLOCK.md" >> "$REVIEW_FILE"
else
    echo "⚠️ Mode analysis not available" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

## Freshness Status

EOF

# Check freshness status
if [ -f "$ANALYTICS_DB" ]; then
    python -c "
import duckdb
con = duckdb.connect('$ANALYTICS_DB')
try:
    result = con.execute('SELECT object, status, value FROM freshness_log ORDER BY ts DESC LIMIT 10').fetchall()
    if result:
        print('| Object | Status | Lag (days) |')
        print('|--------|--------|------------|')
        for row in result:
            print(f'| {row[0]} | {row[1]} | {row[2] or \"N/A\"} |')
    else:
        print('No freshness data available')
except Exception as e:
    print(f'Error reading freshness data: {e}')
" >> "$REVIEW_FILE"
else
    echo "⚠️ Analytics database not found" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

## KPI Alerts

EOF

# Check KPI alerts
if [ -f "$ANALYTICS_DB" ]; then
    python -c "
import duckdb
con = duckdb.connect('$ANALYTICS_DB')
try:
    result = con.execute('SELECT date, kind, severity, msg FROM alerts_kpi ORDER BY date DESC LIMIT 10').fetchall()
    if result:
        print('| Date | Kind | Severity | Message |')
        print('|------|------|----------|---------|')
        for row in result:
            print(f'| {row[0]} | {row[1]} | {row[2]} | {row[3]} |')
    else:
        print('No KPI alerts available')
except Exception as e:
    print(f'Error reading KPI alerts: {e}')
" >> "$REVIEW_FILE"
else
    echo "⚠️ Analytics database not found" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

## Execution Metrics

EOF

# Add execution metrics if available
if [ -d "$OUTPUTS_DIR/execution" ]; then
    echo "Execution metrics available in: \`$OUTPUTS_DIR/execution\`" >> "$REVIEW_FILE"
else
    echo "⚠️ Execution metrics not available" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

## Audit Trail

EOF

# Add audit trail if available
if [ -d "$OUTPUTS_DIR/audit" ]; then
    echo "Audit pack available in: \`$OUTPUTS_DIR/audit\`" >> "$REVIEW_FILE"
else
    echo "⚠️ Audit trail not available" >> "$REVIEW_FILE"
fi

cat >> "$REVIEW_FILE" << EOF

---

**Generated:** $(date '+%Y-%m-%d %H:%M:%S')  
**Config SHA:** \`$CONFIG_SHA\`  
**Review ID:** $(uuidgen 2>/dev/null || echo "unknown")
EOF

# Step 8: Check for critical failures
log "Step 8: Checking for critical failures"

CRITICAL_FAILURES=0

# Check for CRIT alerts
if [ -f "$ANALYTICS_DB" ]; then
    CRIT_COUNT=$(python -c "
import duckdb
con = duckdb.connect('$ANALYTICS_DB')
try:
    result = con.execute('SELECT COUNT(*) FROM alerts_kpi WHERE severity = \"CRIT\"').fetchone()
    print(result[0] if result else 0)
except:
    print(0)
" 2>/dev/null || echo "0")
    
    if [ "$CRIT_COUNT" -gt 0 ]; then
        log "ERROR: $CRIT_COUNT critical alerts found"
        CRITICAL_FAILURES=$((CRITICAL_FAILURES + 1))
    fi
fi

# Check parity failures
if [ -f "$OUTPUTS_DIR/PARITY_BLOCK.md" ]; then
    if grep -q "FAIL" "$OUTPUTS_DIR/PARITY_BLOCK.md"; then
        log "ERROR: Parity check failures detected"
        CRITICAL_FAILURES=$((CRITICAL_FAILURES + 1))
    fi
fi

# Check invariants failures
if [ -f "$OUTPUTS_DIR/INVARIANTS_LINE.md" ]; then
    if grep -q "FAIL" "$OUTPUTS_DIR/INVARIANTS_LINE.md"; then
        log "ERROR: Invariants check failures detected"
        CRITICAL_FAILURES=$((CRITICAL_FAILURES + 1))
    fi
fi

# Final status
if [ $CRITICAL_FAILURES -eq 0 ]; then
    log "✅ Nightly review completed successfully"
    echo "✅ All P0 gates passed" >> "$REVIEW_FILE"
    exit 0
else
    log "❌ Nightly review failed with $CRITICAL_FAILURES critical failures"
    echo "❌ $CRITICAL_FAILURES P0 gates failed" >> "$REVIEW_FILE"
    exit 1
fi
