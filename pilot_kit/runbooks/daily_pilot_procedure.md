# Daily Pilot Procedure
# =====================

## Morning Routine (9:00 AM)

### System Health Check
1. **Check System Status**
   ```bash
   nse-trader validate --config config/fat_config.yaml
   ```
   - [ ] Validation passes
   - [ ] No critical alerts
   - [ ] All services running

2. **Review Overnight Logs**
   ```bash
   tail -n 1000 logs/pilot.log | grep -E "(ERROR|WARN|CRITICAL)"
   ```
   - [ ] No critical errors
   - [ ] Warnings reviewed
   - [ ] Incidents logged

3. **Check Data Freshness**
   ```bash
   python scripts/check_data_freshness.py
   ```
   - [ ] Data updated within SLA
   - [ ] No missing data
   - [ ] Quality checks pass

### Run Daily Backtest
1. **Execute Backtest**
   ```bash
   nse-trader run --config config/pilot_config.yaml --json-out artifacts/daily_$(date +%Y%m%d).json
   ```
   - [ ] Backtest completes successfully
   - [ ] No errors in execution
   - [ ] Results within expected ranges

2. **Archive Artifacts**
   ```bash
   python scripts/archive_daily_artifacts.py --date $(date +%Y%m%d)
   ```
   - [ ] Artifacts archived
   - [ ] Metadata recorded
   - [ ] Storage verified

### KPI Review
1. **Check Key Metrics**
   - [ ] Sharpe ratio within bounds
   - [ ] Information ratio acceptable
   - [ ] Drawdown under limit
   - [ ] Turnover reasonable
   - [ ] Capacity utilization appropriate

2. **Tripwire Status**
   - [ ] Placebo IR ≈ 0
   - [ ] Extra-lag IR → 0
   - [ ] Jackknife variance bounded
   - [ ] No leakage detected

## Midday Check (1:00 PM)

### Performance Review
1. **Signal Quality**
   - [ ] Signal generation working
   - [ ] Feature quality acceptable
   - [ ] Model predictions reasonable

2. **Portfolio Construction**
   - [ ] Weights calculated correctly
   - [ ] Risk limits respected
   - [ ] Sector constraints met

### System Monitoring
1. **Resource Usage**
   - [ ] CPU usage normal
   - [ ] Memory usage stable
   - [ ] Disk space adequate
   - [ ] Network connectivity good

2. **Service Health**
   - [ ] All services responding
   - [ ] Database connections stable
   - [ ] External APIs accessible

## Evening Routine (5:00 PM)

### Daily Report Generation
1. **Compile Daily Report**
   ```bash
   python scripts/generate_daily_report.py --date $(date +%Y%m%d)
   ```
   - [ ] Report generated
   - [ ] KPIs included
   - [ ] Issues documented
   - [ ] Recommendations noted

2. **Review and Approve**
   - [ ] Report reviewed by Quant Lead
   - [ ] Issues escalated if needed
   - [ ] Report filed in system

### System Maintenance
1. **Log Rotation**
   ```bash
   python scripts/rotate_logs.py
   ```
   - [ ] Logs rotated
   - [ ] Old logs archived
   - [ ] Disk space freed

2. **Data Cleanup**
   ```bash
   python scripts/cleanup_temp_data.py
   ```
   - [ ] Temporary files cleaned
   - [ ] Cache cleared
   - [ ] Storage optimized

## Incident Response

### If Kill-Switch Triggered
1. **Immediate Actions**
   - [ ] Stop all trading activity
   - [ ] Log incident details
   - [ ] Notify on-call team
   - [ ] Escalate to management

2. **Investigation**
   - [ ] Review logs for root cause
   - [ ] Check system health
   - [ ] Verify data integrity
   - [ ] Document findings

3. **Resolution**
   - [ ] Fix identified issues
   - [ ] Test fix thoroughly
   - [ ] Re-run validation
   - [ ] Resume operations if safe

### If Performance Degrades
1. **Assessment**
   - [ ] Identify performance issues
   - [ ] Check recent changes
   - [ ] Review market conditions
   - [ ] Analyze root cause

2. **Response**
   - [ ] Adjust parameters if needed
   - [ ] Escalate if critical
   - [ ] Document actions taken
   - [ ] Monitor for improvement

## Daily Checklist Summary

### System Health
- [ ] All validations pass
- [ ] No critical errors
- [ ] Data quality good
- [ ] Performance acceptable

### Operations
- [ ] Daily backtest completed
- [ ] Artifacts archived
- [ ] KPIs reviewed
- [ ] Report generated

### Monitoring
- [ ] Tripwires active
- [ ] Alerts configured
- [ ] Dashboards updated
- [ ] Logs reviewed

### Documentation
- [ ] Issues logged
- [ ] Actions documented
- [ ] Reports filed
- [ ] Team notified

## Sign-off

**Pilot Operator**: _________________ Date: _________

**Quant Review**: _________________ Date: _________

**Notes**: _________________________________________
