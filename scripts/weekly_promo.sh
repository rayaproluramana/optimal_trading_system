#!/bin/bash
# Weekly Promotion Script
# Runs walk-forward backtest and promotion gate evaluation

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
LOG_FILE="$OUTPUTS_DIR/weekly_promo.log"
mkdir -p "$OUTPUTS_DIR"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "Starting weekly promotion - CONFIG_SHA: $CONFIG_SHA"

# Config consistency guard
export CONFIG_SHA_EXPECTED="$CONFIG_SHA"
export CONFIG_SHA="$CONFIG_SHA"
python "$SCRIPT_DIR/config_guard.py"

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Step 1: Walk-Forward Backtest
log "Step 1: Running walk-forward backtest for latest 12m window"
cd "$PROJECT_ROOT"

# Calculate date range for 12-month window
END_DATE=$(date '+%Y-%m-%d')
START_DATE=$(date -d "$END_DATE - 12 months" '+%Y-%m-%d' 2>/dev/null || date -v-12m '+%Y-%m-%d' 2>/dev/null || echo "2023-01-01")

log "Walk-forward window: $START_DATE to $END_DATE"

# Run walk-forward backtest
if command_exists python; then
    python -m bt_pro_tools.wf_backtest_full \
        --start-date "$START_DATE" \
        --end-date "$END_DATE" \
        --train-months 36 \
        --test-months 12 \
        --step-months 3 \
        --outdir "$OUTPUTS_DIR/wf_results"
else
    log "ERROR: Python not found for walk-forward backtest"
    exit 1
fi

# Step 2: Promotion Gate Evaluation
log "Step 2: Running promotion gate scheduler"
if command_exists python; then
    python -m bt_pro_tools.promo_gate_scheduler \
        --wf-results "$OUTPUTS_DIR/wf_results" \
        --config "$CONFIG_FILE" \
        --outdir "$OUTPUTS_DIR/promotion"
else
    log "ERROR: Python not found for promotion gate scheduler"
    exit 1
fi

# Step 3: Generate Weekly Scorecard
log "Step 3: Generating WEEKLY_SCORECARD.md"
SCORECARD_FILE="$OUTPUTS_DIR/WEEKLY_SCORECARD.md"

cat > "$SCORECARD_FILE" << EOF
# Weekly Scorecard - $(date '+%Y-%m-%d %H:%M:%S')

**CONFIG_SHA:** \`$CONFIG_SHA\`

## Walk-Forward Results

**Period:** $START_DATE to $END_DATE  
**Training Window:** 36 months  
**Test Window:** 12 months  
**Step Size:** 3 months  

EOF

# Add walk-forward results if available
if [ -f "$OUTPUTS_DIR/wf_results/summary.json" ]; then
    python -c "
import json
try:
    with open('$OUTPUTS_DIR/wf_results/summary.json', 'r') as f:
        data = json.load(f)
    
    print('### Performance Summary')
    print(f'**Total Windows:** {data.get(\"total_windows\", \"N/A\")}')
    print(f'**Passing Windows:** {data.get(\"passing_windows\", \"N/A\")}')
    print(f'**Pass Rate:** {data.get(\"pass_rate\", \"N/A\")}%')
    print()
    print('### Key Metrics')
    print(f'**Average Alpha:** {data.get(\"avg_alpha\", \"N/A\")}')
    print(f'**Average Sharpe:** {data.get(\"avg_sharpe\", \"N/A\")}')
    print(f'**Average Max DD:** {data.get(\"avg_max_dd\", \"N/A\")}')
    print(f'**Average Calmar:** {data.get(\"avg_calmar\", \"N/A\")}')
except Exception as e:
    print(f'Error reading walk-forward results: {e}')
" >> "$SCORECARD_FILE"
else
    echo "⚠️ Walk-forward results not available" >> "$SCORECARD_FILE"
fi

cat >> "$SCORECARD_FILE" << EOF

## Promotion Decision

EOF

# Add promotion decision if available
if [ -f "$OUTPUTS_DIR/promotion/decision.json" ]; then
    python -c "
import json
try:
    with open('$OUTPUTS_DIR/promotion/decision.json', 'r') as f:
        data = json.load(f)
    
    decision = data.get('decision', 'UNKNOWN')
    confidence = data.get('confidence', 'N/A')
    reasoning = data.get('reasoning', 'No reasoning provided')
    
    print(f'**Decision:** {decision}')
    print(f'**Confidence:** {confidence}')
    print()
    print('**Reasoning:**')
    print(reasoning)
except Exception as e:
    print(f'Error reading promotion decision: {e}')
" >> "$SCORECARD_FILE"
else
    echo "⚠️ Promotion decision not available" >> "$SCORECARD_FILE"
fi

cat >> "$SCORECARD_FILE" << EOF

## Risk Metrics

EOF

# Add risk metrics if available
if [ -f "$OUTPUTS_DIR/wf_results/risk_metrics.json" ]; then
    python -c "
import json
try:
    with open('$OUTPUTS_DIR/wf_results/risk_metrics.json', 'r') as f:
        data = json.load(f)
    
    print('| Metric | Value | Threshold | Status |')
    print('|--------|-------|-----------|--------|')
    
    metrics = [
        ('Alpha', data.get('alpha', 0), 0.05),
        ('Sharpe', data.get('sharpe', 0), 0.8),
        ('Max DD', data.get('max_dd', 0), -0.25),
        ('Calmar', data.get('calmar', 0), 0.3)
    ]
    
    for name, value, threshold in metrics:
        status = '✅ PASS' if (name == 'Max DD' and value >= threshold) or (name != 'Max DD' and value >= threshold) else '❌ FAIL'
        print(f'| {name} | {value:.3f} | {threshold} | {status} |')
        
except Exception as e:
    print(f'Error reading risk metrics: {e}')
" >> "$SCORECARD_FILE"
else
    echo "⚠️ Risk metrics not available" >> "$SCORECARD_FILE"
fi

cat >> "$SCORECARD_FILE" << EOF

## Capacity Analysis

EOF

# Add capacity analysis if available
if [ -f "$OUTPUTS_DIR/wf_results/capacity.json" ]; then
    python -c "
import json
try:
    with open('$OUTPUTS_DIR/wf_results/capacity.json', 'r') as f:
        data = json.load(f)
    
    print(f'**AUM Safe:** \${data.get(\"aum_safe\", \"N/A\")}')
    print(f'**Max Capacity:** \${data.get(\"max_capacity\", \"N/A\")}')
    print(f'**Capacity Utilization:** {data.get(\"utilization\", \"N/A\")}%')
except Exception as e:
    print(f'Error reading capacity analysis: {e}')
" >> "$SCORECARD_FILE"
else
    echo "⚠️ Capacity analysis not available" >> "$SCORECARD_FILE"
fi

cat >> "$SCORECARD_FILE" << EOF

## Snapshot Information

**Snapshot Time:** $(date '+%Y-%m-%d %H:%M:%S')  
**Analytics DB:** \`$ANALYTICS_DB\`  
**Outputs Dir:** \`$OUTPUTS_DIR\`  

EOF

# Step 4: Snapshot Analytics Views
log "Step 4: Creating analytics view snapshots"
if [ -f "$ANALYTICS_DB" ]; then
    python -c "
import duckdb
import json
from datetime import datetime

con = duckdb.connect('$ANALYTICS_DB')
snapshot_time = datetime.now().isoformat()

try:
    # Create snapshot directory
    import os
    snapshot_dir = '$OUTPUTS_DIR/snapshots'
    os.makedirs(snapshot_dir, exist_ok=True)
    
    # Snapshot key views
    views = ['v_kpis_overview', 'perf_daily', 'ev_decisions']
    snapshot_data = {'timestamp': snapshot_time, 'views': {}}
    
    for view in views:
        try:
            result = con.execute(f'SELECT * FROM {view} ORDER BY date DESC LIMIT 100').fetchall()
            columns = [desc[0] for desc in con.description]
            snapshot_data['views'][view] = {
                'columns': columns,
                'rows': [dict(zip(columns, row)) for row in result]
            }
        except Exception as e:
            print(f'Warning: Could not snapshot {view}: {e}')
    
    # Save snapshot
    with open(f'{snapshot_dir}/snapshot_{snapshot_time.replace(\":\", \"-\")}.json', 'w') as f:
        json.dump(snapshot_data, f, indent=2, default=str)
    
    print(f'Snapshot created: {snapshot_dir}/snapshot_{snapshot_time.replace(\":\", \"-\")}.json')
    
except Exception as e:
    print(f'Error creating snapshot: {e}')
" 2>/dev/null || log "WARNING: Failed to create analytics snapshots"
else
    log "WARNING: Analytics database not found for snapshots"
fi

# Step 5: Update Runbook
log "Step 5: Updating runbook"
RUNBOOK_FILE="$OUTPUTS_DIR/runbook.md"

# Create or append to runbook
if [ ! -f "$RUNBOOK_FILE" ]; then
    cat > "$RUNBOOK_FILE" << EOF
# Trading System Runbook

## Weekly Promotion Log

EOF
fi

cat >> "$RUNBOOK_FILE" << EOF

### $(date '+%Y-%m-%d %H:%M:%S')

**CONFIG_SHA:** \`$CONFIG_SHA\`  
**Decision:** $(grep -o 'Decision: [A-Z]*' "$SCORECARD_FILE" 2>/dev/null || echo "UNKNOWN")  
**WF Pass Rate:** $(grep -o 'Pass Rate: [0-9.]*%' "$SCORECARD_FILE" 2>/dev/null || echo "N/A")  

EOF

# Step 6: Check for failures
log "Step 6: Checking for promotion failures"

PROMOTION_FAILURES=0

# Check promotion decision
if [ -f "$OUTPUTS_DIR/promotion/decision.json" ]; then
    DECISION=$(python -c "
import json
try:
    with open('$OUTPUTS_DIR/promotion/decision.json', 'r') as f:
        data = json.load(f)
    print(data.get('decision', 'UNKNOWN'))
except:
    print('UNKNOWN')
" 2>/dev/null || echo "UNKNOWN")
    
    if [ "$DECISION" = "RED" ] || [ "$DECISION" = "REJECT" ]; then
        log "ERROR: Promotion decision is $DECISION"
        PROMOTION_FAILURES=$((PROMOTION_FAILURES + 1))
    fi
fi

# Check WF window pass rate
if [ -f "$OUTPUTS_DIR/wf_results/summary.json" ]; then
    PASS_RATE=$(python -c "
import json
try:
    with open('$OUTPUTS_DIR/wf_results/summary.json', 'r') as f:
        data = json.load(f)
    print(data.get('pass_rate', 0))
except:
    print(0)
" 2>/dev/null || echo "0")
    
    if [ "$PASS_RATE" -lt 70 ]; then
        log "ERROR: WF pass rate $PASS_RATE% is below threshold (70%)"
        PROMOTION_FAILURES=$((PROMOTION_FAILURES + 1))
    fi
fi

# Final status
if [ $PROMOTION_FAILURES -eq 0 ]; then
    log "✅ Weekly promotion completed successfully"
    echo "✅ Promotion gates passed" >> "$SCORECARD_FILE"
    exit 0
else
    log "❌ Weekly promotion failed with $PROMOTION_FAILURES failures"
    echo "❌ $PROMOTION_FAILURES promotion gates failed" >> "$SCORECARD_FILE"
    exit 1
fi
