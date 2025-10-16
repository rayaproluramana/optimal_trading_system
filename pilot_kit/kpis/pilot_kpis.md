# Pilot KPIs
# ==========

## Primary KPIs (Daily Monitoring)

### Performance Metrics
- **Sharpe Ratio**
  - Target: ≥ 1.0
  - Warning: < 0.8
  - Critical: < 0.5
  - Calculation: Annualized excess return / Annualized volatility

- **Information Ratio**
  - Target: ≥ 0.5
  - Warning: < 0.3
  - Critical: < 0.1
  - Calculation: Active return / Tracking error

- **Maximum Drawdown**
  - Target: ≤ 10%
  - Warning: > 12%
  - Critical: > 15%
  - Calculation: Peak-to-trough decline

- **Win Rate**
  - Target: ≥ 55%
  - Warning: < 50%
  - Critical: < 45%
  - Calculation: Percentage of positive return days

### Risk Metrics
- **Volatility**
  - Target: 15-25%
  - Warning: < 10% or > 30%
  - Critical: < 5% or > 40%
  - Calculation: Annualized standard deviation of returns

- **Beta**
  - Target: 0.8-1.2
  - Warning: < 0.5 or > 1.5
  - Critical: < 0.3 or > 2.0
  - Calculation: Covariance with market / Market variance

- **Tracking Error**
  - Target: 5-15%
  - Warning: < 3% or > 20%
  - Critical: < 1% or > 25%
  - Calculation: Standard deviation of active returns

### Operational Metrics
- **Signal Latency**
  - Target: ≤ 5 minutes
  - Warning: > 10 minutes
  - Critical: > 30 minutes
  - Calculation: Time from data availability to signal generation

- **Data Freshness**
  - Target: ≤ 1 hour
  - Warning: > 2 hours
  - Critical: > 4 hours
  - Calculation: Time since last data update

- **System Uptime**
  - Target: ≥ 99.5%
  - Warning: < 99%
  - Critical: < 95%
  - Calculation: Percentage of time system is operational

## Secondary KPIs (Weekly Review)

### Capacity Metrics
- **Capacity Utilization**
  - Target: 2.5-5% ADV
  - Warning: < 1% or > 10%
  - Critical: < 0.5% or > 15%
  - Calculation: Actual participation / Average Daily Volume

- **Turnover**
  - Target: 50-200% annually
  - Warning: < 25% or > 300%
  - Critical: < 10% or > 500%
  - Calculation: Annualized portfolio turnover

### Cost Metrics
- **Transaction Costs**
  - Target: ≤ 20 bps
  - Warning: > 30 bps
  - Critical: > 50 bps
  - Calculation: Total costs / Total volume

- **Market Impact**
  - Target: ≤ 10 bps
  - Warning: > 15 bps
  - Critical: > 25 bps
  - Calculation: Price impact / Execution price

### Quality Metrics
- **Signal Quality**
  - Target: IC ≥ 0.05
  - Warning: IC < 0.02
  - Critical: IC < 0.0
  - Calculation: Information Coefficient

- **Feature Stability**
  - Target: Feature correlation ≥ 0.8
  - Warning: < 0.6
  - Critical: < 0.4
  - Calculation: Correlation with previous period

## Tripwire KPIs (Continuous Monitoring)

### Leakage Detection
- **Placebo IR**
  - Target: ≈ 0
  - Warning: > 0.1
  - Critical: > 0.2
  - Calculation: IR of placebo features

- **Extra-Lag IR**
  - Target: → 0
  - Warning: > 0.1
  - Critical: > 0.2
  - Calculation: IR with extra lag

- **Jackknife Variance**
  - Target: Bounded
  - Warning: > 2x expected
  - Critical: > 5x expected
  - Calculation: Variance across jackknife samples

### Data Integrity
- **Missing Data Rate**
  - Target: ≤ 1%
  - Warning: > 3%
  - Critical: > 5%
  - Calculation: Percentage of missing data points

- **Data Quality Score**
  - Target: ≥ 95%
  - Warning: < 90%
  - Critical: < 85%
  - Calculation: Composite data quality metric

## KPI Monitoring

### Daily Monitoring
```bash
# Generate daily KPI report
python scripts/generate_kpi_report.py --date $(date +%Y%m%d) --format json

# Check KPI thresholds
python scripts/check_kpi_thresholds.py --config config/kpi_thresholds.yaml

# Send alerts if needed
python scripts/send_kpi_alerts.py --severity warning
```

### Weekly Review
```bash
# Generate weekly summary
python scripts/generate_weekly_summary.py --week $(date +%Y%W)

# Trend analysis
python scripts/analyze_kpi_trends.py --period 30days

# Capacity analysis
python scripts/analyze_capacity.py --period 7days
```

### Monthly Assessment
```bash
# Generate monthly report
python scripts/generate_monthly_report.py --month $(date +%Y%m)

# Performance attribution
python scripts/performance_attribution.py --period 30days

# Risk analysis
python scripts/risk_analysis.py --period 30days
```

## KPI Dashboard Schema

### Real-time Metrics
```json
{
  "timestamp": "2024-01-15T10:30:00Z",
  "performance": {
    "sharpe_ratio": 1.25,
    "information_ratio": 0.65,
    "max_drawdown": 0.08,
    "win_rate": 0.58
  },
  "risk": {
    "volatility": 0.18,
    "beta": 0.95,
    "tracking_error": 0.12
  },
  "operational": {
    "signal_latency": 180,
    "data_freshness": 900,
    "system_uptime": 0.995
  },
  "tripwires": {
    "placebo_ir": 0.02,
    "extra_lag_ir": 0.01,
    "jackknife_variance": 0.15
  }
}
```

### Historical Trends
```json
{
  "period": "30days",
  "trends": {
    "sharpe_ratio": {
      "current": 1.25,
      "average": 1.18,
      "trend": "improving",
      "volatility": 0.12
    },
    "capacity_utilization": {
      "current": 0.035,
      "average": 0.032,
      "trend": "stable",
      "volatility": 0.008
    }
  }
}
```

## Alerting Rules

### Critical Alerts (Immediate Response)
- Kill-switch triggered
- System down
- Data corruption
- Security breach
- Regulatory violation
- Performance degradation >50%
- Tripwire violation

### Warning Alerts (Response within 1 hour)
- Performance degradation >20%
- Data quality issues
- Service degradation
- Capacity utilization >10%
- Transaction costs >30 bps

### Info Alerts (Response within 4 hours)
- Minor performance issues
- Non-critical alerts
- Process deviations
- Documentation gaps

## KPI Reporting

### Daily Report Template
```markdown
# Daily Pilot Report - YYYY-MM-DD

## Performance Summary
- Sharpe Ratio: X.XX (Target: ≥1.0)
- Information Ratio: X.XX (Target: ≥0.5)
- Max Drawdown: X.X% (Target: ≤10%)
- Win Rate: XX% (Target: ≥55%)

## Risk Metrics
- Volatility: XX% (Target: 15-25%)
- Beta: X.XX (Target: 0.8-1.2)
- Tracking Error: XX% (Target: 5-15%)

## Operational Status
- Signal Latency: X minutes (Target: ≤5)
- Data Freshness: X hours (Target: ≤1)
- System Uptime: XX.X% (Target: ≥99.5%)

## Tripwire Status
- Placebo IR: X.XX (Target: ≈0)
- Extra-Lag IR: X.XX (Target: →0)
- Jackknife Variance: X.XX (Target: Bounded)

## Issues & Actions
- [List any issues]
- [Actions taken]
- [Recommendations]

## Sign-off
Pilot Operator: [Name]
Quant Review: [Name]
```

## KPI Thresholds Configuration

```yaml
# config/kpi_thresholds.yaml
performance:
  sharpe_ratio:
    target: 1.0
    warning: 0.8
    critical: 0.5
  information_ratio:
    target: 0.5
    warning: 0.3
    critical: 0.1
  max_drawdown:
    target: 0.10
    warning: 0.12
    critical: 0.15

risk:
  volatility:
    target_min: 0.15
    target_max: 0.25
    warning_min: 0.10
    warning_max: 0.30
    critical_min: 0.05
    critical_max: 0.40

operational:
  signal_latency:
    target: 300  # seconds
    warning: 600
    critical: 1800
  data_freshness:
    target: 3600  # seconds
    warning: 7200
    critical: 14400
  system_uptime:
    target: 0.995
    warning: 0.99
    critical: 0.95

tripwires:
  placebo_ir:
    target: 0.0
    warning: 0.1
    critical: 0.2
  extra_lag_ir:
    target: 0.0
    warning: 0.1
    critical: 0.2
  jackknife_variance:
    target: 1.0
    warning: 2.0
    critical: 5.0
