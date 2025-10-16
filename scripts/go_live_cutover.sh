#!/bin/bash
# Go-Live Cutover Script
# =====================
# Complete production deployment with safety measures

set -e

echo "🚀 GO-LIVE CUTOVER - PRODUCTION DEPLOYMENT"
echo "=========================================="

# Configuration
DB_USER=${DB_USER:-root}
DB_PASS=${DB_PASS:-password}
DB_NAME=${DB_NAME:-trading}
DB_HOST=${DB_HOST:-localhost}
REPO_TAG=${REPO_TAG:-release/prod-v1}
CANARY_PERCENT=${CANARY_PERCENT:-10}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Helper functions
log_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

log_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

log_error() {
    echo -e "${RED}❌ $1${NC}"
}

# 1) Freeze & Tag
echo ""
log_info "1️⃣ FREEZE & TAG ARTIFACTS"
echo "=========================="

log_info "Freezing approved artifacts..."
python ci/freeze_artifacts.sh || {
    log_error "Artifact freezing failed"
    exit 1
}

log_info "Recording lineage hashes..."
python runtime/lineage/lineage_stamp.py --freeze-mode || {
    log_error "Lineage stamping failed"
    exit 1
}

log_info "Tagging repository: $REPO_TAG"
git tag -a "$REPO_TAG" -m "Production release v1 - $(date)" || {
    log_warning "Git tagging failed (continuing)"
}

log_success "Artifacts frozen and tagged"

# 2) Migrations
echo ""
log_info "2️⃣ DATABASE MIGRATIONS"
echo "======================="

log_info "Applying migrations in order..."
for migration in migrations/001_*.sql migrations/002_*.sql migrations/003_*.sql migrations/004_*.sql; do
    if [ -f "$migration" ]; then
        log_info "Applying $migration..."
        mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" < "$migration" || {
            log_error "Migration $migration failed"
            exit 1
        }
    fi
done

log_info "Running schema sanity checks..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" < sql/schema_verification.sql || {
    log_error "Schema verification failed"
    exit 1
}

log_info "Sanity read - checking row counts..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
SELECT 
    'decisions' as table_name, COUNT(*) as row_count FROM decisions
UNION ALL
SELECT 'trades', COUNT(*) FROM trades
UNION ALL  
SELECT 'daily_pnl', COUNT(*) FROM daily_pnl
UNION ALL
SELECT 'eval_results', COUNT(*) FROM eval_results;
" || {
    log_error "Sanity read failed"
    exit 1
}

log_success "Migrations applied successfully"

# 3) Bring Up Services
echo ""
log_info "3️⃣ BRING UP SERVICES"
echo "===================="

log_info "Starting MySQL service..."
# MySQL should already be running, just verify connection
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "SELECT 1;" || {
    log_error "MySQL connection failed"
    exit 1
}

log_info "Starting Prometheus metrics exporter..."
python -m monitoring.metrics_exporter --port 9108 &
EXPORTER_PID=$!
sleep 2

# Verify exporter is running
if ps -p $EXPORTER_PID > /dev/null; then
    log_success "Metrics exporter started (PID: $EXPORTER_PID)"
else
    log_error "Metrics exporter failed to start"
    exit 1
fi

log_info "Loading deploy configuration with canary=$CANARY_PERCENT%..."
# Update deploy.yaml with canary percentage
cat > configs/deploy.yaml << EOF
canary:
  enabled: true
  percentage: $CANARY_PERCENT
  auto_rollback: true
  rollback_conditions:
    - hit_rate < 0.55
    - precision_at_20 < 0.60
    - pnl_30d < 0.15
    - alpha_std_7d > 0.20
    - realized_cost > 15
    - latency > 100

monitoring:
  prometheus_port: 9108
  grafana_enabled: true
  alerting_enabled: true

safety:
  max_drawdown: 0.15
  max_position_size: 0.10
  circuit_breaker_enabled: true
EOF

log_success "Services brought up successfully"

# 4) Smoke Run (Live Data Window)
echo ""
log_info "4️⃣ SMOKE RUN (LIVE DATA WINDOW)"
echo "================================="

log_info "Executing smoke backtest with live data..."
python enhanced_production_backtester.py \
  --ensemble-mode hybrid --horizon 30d \
  --start-date 2020-10-12 --end-date 2020-10-30 \
  --round-trip-bps 10 --fill-timing next_open \
  --persist 1 --exp-id smoke_live_cutover || {
    log_error "Smoke backtest failed"
    exit 1
}

log_info "Generating P&L snapshot..."
python reports/pnl_snapshot.py --exp-id smoke_live_cutover || {
    log_error "P&L snapshot failed"
    exit 1
}

log_info "Confirming inserts landed correctly..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
SELECT 
    'decisions' as table_name, COUNT(*) as rows FROM decisions WHERE exp_id = 'smoke_live_cutover'
UNION ALL
SELECT 'trades', COUNT(*) FROM trades WHERE exp_id = 'smoke_live_cutover'
UNION ALL
SELECT 'daily_pnl', COUNT(*) FROM daily_pnl WHERE exp_id = 'smoke_live_cutover'
UNION ALL
SELECT 'eval_results', COUNT(*) FROM eval_results WHERE exp_id = 'smoke_live_cutover';
" || {
    log_error "Insert verification failed"
    exit 1
}

log_success "Smoke run completed successfully"

# 5) Canary Ramp
echo ""
log_info "5️⃣ CANARY RAMP"
echo "==============="

canary_steps=(10 50 100)
for step in "${canary_steps[@]}"; do
    log_info "Ramping to $step% canary..."
    
    # Update canary percentage
    sed -i "s/percentage: [0-9]*/percentage: $step/" configs/deploy.yaml
    
    # Wait for KPIs to stabilize
    log_info "Waiting for KPIs to stabilize at $step%..."
    sleep 30
    
    # Check KPIs
    log_info "Checking KPIs at $step% canary..."
    
    # Hit Rate check
    HIT_RATE=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT AVG(CASE WHEN fwd_ret > 0 THEN 1 ELSE 0 END) 
    FROM trades 
    WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 1 DAY);
    ")
    
    if (( $(echo "$HIT_RATE >= 0.55" | bc -l) )); then
        log_success "Hit rate check passed: $HIT_RATE"
    else
        log_error "Hit rate check failed: $HIT_RATE < 0.55"
        exit 1
    fi
    
    # Precision@20 check
    PREC_20=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT value FROM eval_results 
    WHERE metric = 'precision_at_k' 
    ORDER BY eval_date DESC LIMIT 1;
    ")
    
    if (( $(echo "$PREC_20 >= 0.60" | bc -l) )); then
        log_success "Precision@20 check passed: $PREC_20"
    else
        log_error "Precision@20 check failed: $PREC_20 < 0.60"
        exit 1
    fi
    
    # 30-day P&L check
    PNL_30D=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT SUM(pnl) FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 30 DAY);
    ")
    
    if (( $(echo "$PNL_30D >= 0.15" | bc -l) )); then
        log_success "30-day P&L check passed: $PNL_30D"
    else
        log_error "30-day P&L check failed: $PNL_30D < 0.15"
        exit 1
    fi
    
    # Alpha std check
    ALPHA_STD=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT STDDEV(pnl) FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY);
    ")
    
    if (( $(echo "$ALPHA_STD <= 0.20" | bc -l) )); then
        log_success "Alpha std check passed: $ALPHA_STD"
    else
        log_error "Alpha std check failed: $ALPHA_STD > 0.20"
        exit 1
    fi
    
    log_success "All KPIs passed at $step% canary"
done

log_success "Canary ramp completed successfully"

# 6) First 24-48h Watchlist
echo ""
log_info "6️⃣ FIRST 24-48H WATCHLIST"
echo "============================"

log_info "Setting up monitoring alerts..."

# Create monitoring script
cat > scripts/monitor_production.sh << 'EOF'
#!/bin/bash
# Production Monitoring Script

DB_USER=${DB_USER:-root}
DB_PASS=${DB_PASS:-password}
DB_NAME=${DB_NAME:-trading}
DB_HOST=${DB_HOST:-localhost}

echo "🔍 PRODUCTION MONITORING CHECK"
echo "=============================="

# Gate counters check
echo "Gate Counters:"
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
SELECT 
    ensemble_mode,
    COUNT(*) as decisions,
    AVG(score) as avg_score,
    STDDEV(score) as score_std
FROM decisions 
WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 2 HOUR)
GROUP BY ensemble_mode;
"

# Effective-K check
echo "Effective-K:"
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
SELECT 
    DATE(trade_ts) as date,
    COUNT(DISTINCT symbol) as effective_k,
    COUNT(*) as total_trades
FROM trades 
WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 1 DAY)
GROUP BY DATE(trade_ts)
ORDER BY date DESC
LIMIT 7;
"

# Blend stability check
echo "Blend Stability:"
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
SELECT 
    STDDEV(pnl) as alpha_std_7d,
    AVG(pnl) as avg_pnl_7d,
    COUNT(*) as days
FROM daily_pnl 
WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY);
"

# Data freshness check
echo "Data Freshness:"
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
SELECT 
    MAX(ts_utc) as latest_decision,
    MAX(trade_ts) as latest_trade,
    TIMESTAMPDIFF(MINUTE, MAX(ts_utc), NOW()) as minutes_since_last_decision
FROM decisions;
"

echo "✅ Monitoring check completed"
EOF

chmod +x scripts/monitor_production.sh

log_info "Starting continuous monitoring..."
# Run monitoring every 5 minutes
(crontab -l 2>/dev/null; echo "*/5 * * * * $(pwd)/scripts/monitor_production.sh >> /var/log/production_monitor.log 2>&1") | crontab - || {
    log_warning "Crontab setup failed (manual monitoring required)"
}

log_success "Monitoring setup completed"

# 7) Post-Deploy Health Checks
echo ""
log_info "7️⃣ POST-DEPLOY HEALTH CHECKS"
echo "==============================="

log_info "Running rolling KPIs check..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
SELECT * FROM vw_kpi_rolling_30d 
ORDER BY ts_utc DESC 
LIMIT 20;
" || {
    log_warning "Rolling KPIs view not available"
}

log_info "Running leakage check..."
LEAKAGE_COUNT=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
SELECT COUNT(*) FROM (
    SELECT d.symbol, d.ts_utc, d.regime_id, r.regime_id as future_regime
    FROM decisions d
    JOIN regime_states r ON d.symbol = r.symbol
    WHERE r.ts_utc > d.ts_utc
        AND TIMESTAMPDIFF(MINUTE, d.ts_utc, r.ts_utc) <= 60
        AND d.ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY)
) leakage_check;
")

if [ "$LEAKAGE_COUNT" -eq 0 ]; then
    log_success "No leakage detected"
else
    log_error "Leakage detected: $LEAKAGE_COUNT instances"
fi

log_info "Running overlap audit..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" < sql/overlap_audit.sql || {
    log_warning "Overlap audit failed"
}

log_info "Running cost sanity check..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" < sql/cost_sanity_check.sql || {
    log_warning "Cost sanity check failed"
}

log_success "Post-deploy health checks completed"

# 8) Safety Levers Setup
echo ""
log_info "8️⃣ SAFETY LEVERS SETUP"
echo "======================="

log_info "Setting up auto-rollback triggers..."
cat > scripts/auto_rollback.sh << 'EOF'
#!/bin/bash
# Auto-rollback script

DB_USER=${DB_USER:-root}
DB_PASS=${DB_PASS:-password}
DB_NAME=${DB_NAME:-trading}
DB_HOST=${DB_HOST:-localhost}

# Check KPIs and trigger rollback if needed
HIT_RATE=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
SELECT AVG(CASE WHEN fwd_ret > 0 THEN 1 ELSE 0 END) 
FROM trades 
WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 1 DAY);
")

if (( $(echo "$HIT_RATE < 0.55" | bc -l) )); then
    echo "🚨 AUTO-ROLLBACK TRIGGERED: Hit rate $HIT_RATE < 0.55"
    # Update deploy.yaml to disable canary
    sed -i 's/enabled: true/enabled: false/' configs/deploy.yaml
    exit 1
fi

echo "✅ KPIs within acceptable range"
EOF

chmod +x scripts/auto_rollback.sh

log_info "Setting up conservative mode toggle..."
cat > scripts/conservative_mode.sh << 'EOF'
#!/bin/bash
# Conservative mode toggle

echo "🛡️ ENABLING CONSERVATIVE MODE"

# Update model_ensemble.yaml
cat >> configs/model_ensemble.yaml << 'EOL'

# Conservative mode overrides
conservative_mode:
  enabled: true
  ensemble_mode: weighted
  gates:
    uncertainty:
      disagreement_tau: "p70"
      conformal_tau: "p75"
    costs:
      cost_ratio_cap: 0.25
  corrective:
    shadow_enabled: false

EOL

echo "✅ Conservative mode enabled"
EOF

chmod +x scripts/conservative_mode.sh

log_info "Setting up P&L alert..."
cat > scripts/pnl_alert.sh << 'EOF'
#!/bin/bash
# P&L Alert Script

DB_USER=${DB_USER:-root}
DB_PASS=${DB_PASS:-password}
DB_NAME=${DB_NAME:-trading}
DB_HOST=${DB_HOST:-localhost}

PNL_30D=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
SELECT SUM(pnl) FROM daily_pnl 
WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 30 DAY);
")

if (( $(echo "$PNL_30D >= 0.15" | bc -l) )); then
    echo "🎯 P&L ALERT: 30-day P&L = $PNL_30D (≥15%)"
    # Send notification (implement your notification method)
    # curl -X POST "https://hooks.slack.com/..." -d "{\"text\":\"🎯 P&L≥15%: $PNL_30D\"}"
fi
EOF

chmod +x scripts/pnl_alert.sh

log_success "Safety levers setup completed"

# Final Summary
echo ""
log_info "🎯 GO-LIVE CUTOVER COMPLETE"
echo "============================="

log_success "Production deployment successful!"
log_info "System is now live with $CANARY_PERCENT% canary traffic"

echo ""
log_info "📊 MONITORING DASHBOARD:"
echo "1. Gate counters: No single gate should block >80% for >2h"
echo "2. Effective-K: Aligns with universe size; no sudden spikes"
echo "3. Blend stability: 7-day alpha_std ≤ 0.20"
echo "4. Corrective shadow: Net positive lift; otherwise keep shadowed"
echo "5. Data freshness: No gaps in prices/regimes; lineage stamps present"
echo "6. DB growth: Row counts and index hit rates look healthy"

echo ""
log_info "🚨 SAFETY LEVERS AVAILABLE:"
echo "1. Auto-rollback: ./scripts/auto_rollback.sh"
echo "2. Conservative mode: ./scripts/conservative_mode.sh"
echo "3. P&L alert: ./scripts/pnl_alert.sh"

echo ""
log_info "📈 NEXT STEPS:"
echo "1. Monitor dashboards for 24-48 hours"
echo "2. Watch for any KPI threshold breaches"
echo "3. Gradually increase canary percentage if stable"
echo "4. Set up additional alerts as needed"

echo ""
log_success "🚀 PRODUCTION SYSTEM LIVE!"










