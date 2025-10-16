#!/bin/bash
# P&L Alert Script
# ================
# Monitors P&L and sends alerts when threshold is reached

set -e

echo "🎯 P&L ALERT MONITOR"
echo "==================="

# Configuration
DB_USER=${DB_USER:-root}
DB_PASS=${DB_PASS:-password}
DB_NAME=${DB_NAME:-trading}
DB_HOST=${DB_HOST:-localhost}
PNL_THRESHOLD=${PNL_THRESHOLD:-0.15}  # 15%
ALERT_WEBHOOK=${ALERT_WEBHOOK:-""}    # Slack webhook URL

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

# Check 30-day P&L
check_30d_pnl() {
    log_info "Checking 30-day P&L..."
    
    PNL_30D=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT SUM(pnl) FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 30 DAY);
    ")
    
    if [ -z "$PNL_30D" ]; then
        log_error "Failed to retrieve 30-day P&L"
        return 1
    fi
    
    echo "30-day P&L: $PNL_30D"
    
    if (( $(echo "$PNL_30D >= $PNL_THRESHOLD" | bc -l) )); then
        log_success "🎯 P&L ALERT: 30-day P&L = $PNL_30D (≥$PNL_THRESHOLD)"
        
        # Send alert if webhook configured
        if [ -n "$ALERT_WEBHOOK" ]; then
            send_alert "$PNL_30D"
        fi
        
        return 0
    else
        log_info "30-day P&L below threshold: $PNL_30D < $PNL_THRESHOLD"
        return 1
    fi
}

# Check 7-day P&L
check_7d_pnl() {
    log_info "Checking 7-day P&L..."
    
    PNL_7D=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT SUM(pnl) FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 7 DAY);
    ")
    
    if [ -z "$PNL_7D" ]; then
        log_error "Failed to retrieve 7-day P&L"
        return 1
    fi
    
    echo "7-day P&L: $PNL_7D"
    
    if (( $(echo "$PNL_7D >= 0.05" | bc -l) )); then
        log_success "7-day P&L positive: $PNL_7D"
    else
        log_warning "7-day P&L negative: $PNL_7D"
    fi
}

# Check daily P&L trend
check_daily_trend() {
    log_info "Checking daily P&L trend (last 5 days)..."
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        DATE(ts_utc) as date,
        SUM(pnl) as daily_pnl,
        COUNT(*) as trades,
        AVG(CASE WHEN fwd_ret > 0 THEN 1 ELSE 0 END) as hit_rate
    FROM daily_pnl dp
    LEFT JOIN trades t ON DATE(dp.ts_utc) = DATE(t.trade_ts)
    WHERE dp.ts_utc >= DATE_SUB(NOW(), INTERVAL 5 DAY)
    GROUP BY DATE(dp.ts_utc)
    ORDER BY date DESC;
    " || {
        log_error "Daily trend query failed"
        return 1
    }
}

# Check P&L attribution
check_pnl_attribution() {
    log_info "Checking P&L attribution by ensemble mode..."
    
    mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "
    SELECT 
        dp.ensemble_mode,
        SUM(dp.pnl) as total_pnl,
        COUNT(*) as days,
        AVG(dp.pnl) as avg_daily_pnl,
        STDDEV(dp.pnl) as pnl_volatility
    FROM daily_pnl dp
    WHERE dp.ts_utc >= DATE_SUB(NOW(), INTERVAL 30 DAY)
    GROUP BY dp.ensemble_mode
    ORDER BY total_pnl DESC;
    " || {
        log_error "P&L attribution query failed"
        return 1
    }
}

# Send alert notification
send_alert() {
    local pnl_value=$1
    local message="🎯 P&L ALERT: 30-day P&L = $pnl_value (≥$PNL_THRESHOLD)"
    
    log_info "Sending alert notification..."
    
    # Slack webhook
    if [ -n "$ALERT_WEBHOOK" ]; then
        curl -X POST "$ALERT_WEBHOOK" \
            -H 'Content-type: application/json' \
            --data "{\"text\":\"$message\"}" || {
            log_error "Failed to send Slack alert"
        }
    fi
    
    # Email alert (if configured)
    if [ -n "$ALERT_EMAIL" ]; then
        echo "$message" | mail -s "P&L Alert - Trading System" "$ALERT_EMAIL" || {
            log_error "Failed to send email alert"
        }
    fi
    
    # Log alert
    echo "$(date): $message" >> /var/log/pnl_alerts.log
    
    log_success "Alert sent successfully"
}

# Check P&L milestones
check_milestones() {
    log_info "Checking P&L milestones..."
    
    # 5% milestone
    PNL_5PCT=$(mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -s -e "
    SELECT SUM(pnl) FROM daily_pnl 
    WHERE ts_utc >= DATE_SUB(NOW(), INTERVAL 30 DAY);
    ")
    
    if (( $(echo "$PNL_5PCT >= 0.05" | bc -l) )); then
        log_success "✅ 5% milestone reached: $PNL_5PCT"
    fi
    
    # 10% milestone
    if (( $(echo "$PNL_5PCT >= 0.10" | bc -l) )); then
        log_success "✅ 10% milestone reached: $PNL_5PCT"
    fi
    
    # 15% milestone
    if (( $(echo "$PNL_5PCT >= 0.15" | bc -l) )); then
        log_success "🎯 15% milestone reached: $PNL_5PCT"
    fi
    
    # 20% milestone
    if (( $(echo "$PNL_5PCT >= 0.20" | bc -l) )); then
        log_success "🚀 20% milestone reached: $PNL_5PCT"
    fi
}

# Main function
main() {
    echo "Starting P&L alert monitoring..."
    echo "Timestamp: $(date)"
    echo "Threshold: $PNL_THRESHOLD"
    echo ""
    
    # Run all checks
    check_30d_pnl
    check_7d_pnl
    check_daily_trend
    check_pnl_attribution
    check_milestones
    
    echo ""
    echo "📊 P&L MONITORING COMPLETE"
    echo "========================="
    echo "Check completed at: $(date)"
}

# Run main function
main "$@"










