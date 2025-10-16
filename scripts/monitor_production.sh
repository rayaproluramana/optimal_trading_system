#!/bin/bash
# Production Monitoring Script
# ============================
# Continuous monitoring for production system

set -e

echo "🔍 PRODUCTION MONITORING CHECK"
echo "=============================="

# Configuration
DB_USER=${DB_USER:-root}
DB_PASS=${DB_PASS:-password}
DB_NAME=${DB_NAME:-trading}
DB_HOST=${DB_HOST:-localhost}
ALERT_THRESHOLDS=(
    "hit_rate:0.55"
    "precision_20:0.60"
    "pnl_30d:0.15"
    "alpha_std:0.20"
    "cost_max:15"
    "latency_max:100"
)

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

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

# Check database connection
check_db_connection() {
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "SELECT 1;" > /dev/null 2>&1
    if [ $? -eq 0 ]; then
        log_success "Database connection OK"
        return 0
    else
        log_error "Database connection failed"
        return 1
    fi
}

# Check gate counters
check_gate_counters() {
    log_info "Gate Counters (last 2 hours):"
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        ensemble_mode,
        COUNT(*) as decisions,
        AVG(score) as avg_score,
        STDDEV(score) as score_std,
        MIN(ts_utc) as earliest,
        MAX(ts_utc) as latest
    FROM decisions 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 2 HOUR)
    GROUP BY ensemble_mode
    ORDER BY decisions DESC;
    " || {
        log_error "Gate counters query failed"
        return 1
    }
    
    # Check for excessive blocking
    BLOCKING_RATE=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT 
        COUNT(CASE WHEN score < 0.5 THEN 1 END) / COUNT(*) as blocking_rate
    FROM decisions 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 2 HOUR);
    ")
    
    if (( $(echo "$BLOCKING_RATE > 0.8" | bc -l) )); then
        log_error "Excessive blocking detected: $BLOCKING_RATE > 80%"
        return 1
    else
        log_success "Gate blocking rate OK: $BLOCKING_RATE"
    fi
}

# Check effective-K
check_effective_k() {
    log_info "Effective-K (last 24 hours):"
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        DATE(trade_ts) as date,
        COUNT(DISTINCT symbol) as effective_k,
        COUNT(*) as total_trades,
        AVG(fwd_ret) as avg_return
    FROM trades 
    WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 1 DAY)
    GROUP BY DATE(trade_ts)
    ORDER BY date DESC
    LIMIT 7;
    " || {
        log_error "Effective-K query failed"
        return 1
    }
    
    # Check for sudden spikes
    CURRENT_K=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT COUNT(DISTINCT symbol) FROM trades 
    WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 1 HOUR);
    ")
    
    AVG_K=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT AVG(k_count) FROM (
        SELECT COUNT(DISTINCT symbol) as k_count
        FROM trades 
        WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
        GROUP BY DATE(trade_ts)
    ) daily_k;
    ")
    
    if (( $(echo "$CURRENT_K > $AVG_K * 1.5" | bc -l) )); then
        log_warning "Effective-K spike detected: $CURRENT_K vs avg $AVG_K"
    else
        log_success "Effective-K stable: $CURRENT_K"
    fi
}

# Check blend stability
check_blend_stability() {
    log_info "Blend Stability (7-day):"
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        STDDEV(pnl) as alpha_std_7d,
        AVG(pnl) as avg_pnl_7d,
        COUNT(*) as days,
        MIN(ts_utc) as start_date,
        MAX(ts_utc) as end_date
    FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY);
    " || {
        log_error "Blend stability query failed"
        return 1
    }
    
    ALPHA_STD=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT STDDEV(pnl) FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY);
    ")
    
    if (( $(echo "$ALPHA_STD > 0.20" | bc -l) )); then
        log_error "Blend instability detected: alpha_std = $ALPHA_STD > 0.20"
        return 1
    else
        log_success "Blend stability OK: alpha_std = $ALPHA_STD"
    fi
}

# Check corrective shadow
check_corrective_shadow() {
    log_info "Corrective Shadow Performance:"
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        COUNT(*) as interventions,
        AVG(CASE WHEN fwd_ret > 0 THEN 1 ELSE 0 END) as hit_rate,
        AVG(fwd_ret) as avg_return,
        STDDEV(fwd_ret) as return_std
    FROM trades t
    JOIN decisions d ON t.symbol = d.symbol AND t.trade_ts = d.ts_utc
    WHERE d.ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        AND JSON_EXTRACT(d.ensemble_meta, '$.corrective_applied') > 0;
    " || {
        log_warning "Corrective shadow query failed (may not be enabled)"
        return 0
    }
    
    INTERVENTIONS=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT COUNT(*) FROM trades t
    JOIN decisions d ON t.symbol = d.symbol AND t.trade_ts = d.ts_utc
    WHERE d.ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY)
        AND JSON_EXTRACT(d.ensemble_meta, '$.corrective_applied') > 0;
    ")
    
    if [ "$INTERVENTIONS" -gt 0 ]; then
        SHADOW_HIT_RATE=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
        SELECT AVG(CASE WHEN fwd_ret > 0 THEN 1 ELSE 0 END) FROM trades t
        JOIN decisions d ON t.symbol = d.symbol AND t.trade_ts = d.ts_utc
        WHERE d.ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY)
            AND JSON_EXTRACT(d.ensemble_meta, '$.corrective_applied') > 0;
        ")
        
        if (( $(echo "$SHADOW_HIT_RATE > 0.5" | bc -l) )); then
            log_success "Corrective shadow performing well: hit_rate = $SHADOW_HIT_RATE"
        else
            log_warning "Corrective shadow underperforming: hit_rate = $SHADOW_HIT_RATE"
        fi
    else
        log_info "No corrective shadow interventions in last 7 days"
    fi
}

# Check data freshness
check_data_freshness() {
    log_info "Data Freshness:"
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        'decisions' as table_name,
        MAX(ts_utc) as latest_record,
        TIMESTAMPDIFF(MINUTE, MAX(ts_utc), NOW()) as minutes_ago,
        COUNT(*) as total_records
    FROM decisions
    UNION ALL
    SELECT 
        'trades',
        MAX(trade_ts),
        TIMESTAMPDIFF(MINUTE, MAX(trade_ts), NOW()),
        COUNT(*)
    FROM trades
    UNION ALL
    SELECT 
        'daily_pnl',
        MAX(ts_utc),
        TIMESTAMPDIFF(MINUTE, MAX(ts_utc), NOW()),
        COUNT(*)
    FROM daily_pnl;
    " || {
        log_error "Data freshness query failed"
        return 1
    }
    
    # Check for data gaps
    LATEST_DECISION=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT TIMESTAMPDIFF(MINUTE, MAX(ts_utc), NOW()) FROM decisions;
    ")
    
    if [ "$LATEST_DECISION" -gt 60 ]; then
        log_error "Data freshness issue: Latest decision $LATEST_DECISION minutes ago"
        return 1
    else
        log_success "Data freshness OK: Latest decision $LATEST_DECISION minutes ago"
    fi
}

# Check database growth
check_db_growth() {
    log_info "Database Growth:"
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        table_name,
        table_rows,
        ROUND(((data_length + index_length) / 1024 / 1024), 2) as size_mb
    FROM information_schema.tables 
    WHERE table_schema = '$DB_NAME'
        AND table_name IN ('decisions', 'trades', 'daily_pnl', 'eval_results')
    ORDER BY table_rows DESC;
    " || {
        log_error "Database growth query failed"
        return 1
    }
    
    # Check index hit rates
    log_info "Index Hit Rates:"
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        table_name,
        index_name,
        cardinality
    FROM information_schema.statistics 
    WHERE table_schema = '$DB_NAME'
        AND table_name IN ('decisions', 'trades', 'daily_pnl', 'eval_results')
    ORDER BY table_name, cardinality DESC;
    " || {
        log_warning "Index hit rate query failed"
    }
}

# Check KPIs
check_kpis() {
    log_info "Key Performance Indicators:"
    
    # Hit Rate
    HIT_RATE=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT AVG(CASE WHEN fwd_ret > 0 THEN 1 ELSE 0 END) 
    FROM trades 
    WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 1 DAY);
    ")
    
    if (( $(echo "$HIT_RATE >= 0.55" | bc -l) )); then
        log_success "Hit Rate OK: $HIT_RATE"
    else
        log_error "Hit Rate LOW: $HIT_RATE < 0.55"
    fi
    
    # Precision@20
    PREC_20=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT value FROM eval_results 
    WHERE metric = 'precision_at_k' 
    ORDER BY eval_date DESC LIMIT 1;
    ")
    
    if [ -n "$PREC_20" ] && (( $(echo "$PREC_20 >= 0.60" | bc -l) )); then
        log_success "Precision@20 OK: $PREC_20"
    else
        log_warning "Precision@20: $PREC_20 (may not be available)"
    fi
    
    # 30-day P&L
    PNL_30D=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT SUM(pnl) FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 30 DAY);
    ")
    
    if (( $(echo "$PNL_30D >= 0.15" | bc -l) )); then
        log_success "30-day P&L OK: $PNL_30D"
    else
        log_warning "30-day P&L LOW: $PNL_30D < 0.15"
    fi
    
    # Cost sanity
    AVG_COST=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT AVG(transaction_cost) FROM trades 
    WHERE trade_ts >= DATE_SUB(NOW(), INTERVAL 1 DAY);
    ")
    
    if (( $(echo "$AVG_COST <= 15" | bc -l) )); then
        log_success "Cost OK: $AVG_COST bps"
    else
        log_error "Cost HIGH: $AVG_COST > 15 bps"
    fi
}

# Main monitoring function
main() {
    echo "Starting production monitoring check..."
    echo "Timestamp: $(date)"
    echo ""
    
    # Run all checks
    CHECKS_PASSED=0
    TOTAL_CHECKS=7
    
    check_db_connection && ((CHECKS_PASSED++))
    check_gate_counters && ((CHECKS_PASSED++))
    check_effective_k && ((CHECKS_PASSED++))
    check_blend_stability && ((CHECKS_PASSED++))
    check_corrective_shadow && ((CHECKS_PASSED++))
    check_data_freshness && ((CHECKS_PASSED++))
    check_db_growth && ((CHECKS_PASSED++))
    check_kpis && ((CHECKS_PASSED++))
    
    echo ""
    echo "📊 MONITORING SUMMARY"
    echo "===================="
    echo "Checks passed: $CHECKS_PASSED/$TOTAL_CHECKS"
    
    if [ $CHECKS_PASSED -eq $TOTAL_CHECKS ]; then
        log_success "All monitoring checks passed - System healthy"
        exit 0
    else
        log_error "Some monitoring checks failed - Review required"
        exit 1
    fi
}

# Run main function
main "$@"










