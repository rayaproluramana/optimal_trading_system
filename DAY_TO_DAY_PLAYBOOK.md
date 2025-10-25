# DAY-TO-DAY PLAYBOOK
# Live Trading Operations with Fast Issue Detection

## OVERVIEW
This playbook implements the tightest day-to-day operations to keep the edge and catch issues fast during live trading.

## DAY-0 / DAY-1 VALIDATION (After First Session Close)

### Position & Exposure Reconcile
```bash
python scripts/day_validation.py --config-hash c2641c75d885
```

**Validation Criteria:**
- [ ] Positions = broker ≡ internal snapshot
- [ ] Gross exposure ≤ canary cap (15%)
- [ ] Name exposure ≤ 10%
- [ ] Sector exposure ≤ 30%

### Execution Parity
**Validation Criteria:**
- [ ] OFFSIDE detector clean
- [ ] Weights lead returns by 1 bar
- [ ] Realized costs (bps) within ±25% of baseline
- [ ] Reject ratio < 2%

### Flow Sanity
**Validation Criteria:**
- [ ] Passers/day in [4,6] when uptrend
- [ ] Uptrend pass-rate ≥ 10%
- [ ] Median gap_to_ref_high_atr reasonable (0.0–0.4 for true breaks)

### Data QA
**Validation Criteria:**
- [ ] No NaNs post-align
- [ ] Adj-price ≈ close where no corp-actions
- [ ] Spike guard table has 0–1 entries, all explainable

## INTRADAY WATCH (Automated)

### Zero-Passers Alert
```bash
python scripts/intraday_monitoring.py --duration 60 --config-hash c2641c75d885
```

**Monitoring:**
- [ ] Zero-passers alert on uptrend days
- [ ] Order health: reject ratio, partial-fill rate, average slippage vs model
- [ ] Cost drift: rolling 5D median > +25% of baseline → WARN
- [ ] Latency: signal→order send time budget met

### Broker Reconciliation Diff
**Hardening Add:**
- [ ] Alert if |broker−internal| > 0.5% notional or any symbol mismatch

### Holiday/Calendar Guard
**Hardening Add:**
- [ ] Assert expected trading-day count each week before placing orders

## END-OF-DAY CHECKLIST (Automated)

### Ops Snapshot
**Metrics:**
- [ ] Passers count
- [ ] Pass-rate by regime
- [ ] Turnover
- [ ] Realized vs target vol

### Edge Quality
**Metrics:**
- [ ] IC(1–3D) on passers > 0
- [ ] True-break 1–3D hit-rate ≥ 45%

### Attribution Analysis
**Metrics:**
- [ ] Attribution ladder (R0→R5)
- [ ] Sector HHI concentration

### Signal Quality
**Metrics:**
- [ ] Rejected vs passed forward returns (1/3/5/7D)

### Drift Monitors
**Metrics:**
- [ ] Feature/sector/price drift
- [ ] Config hash stamped on all artifacts

## KILL-SWITCHES (As Implemented)

### PAUSE (Immediate)
```bash
python scripts/kill_switch_manager.py --execute
```

**Triggers:**
- [ ] Rolling 20D IR < 0 for 3 consecutive checks
- [ ] Cost overrun > +50% baseline (5D median)
- [ ] Any invariant fail (NaNs, gross>1.0, OFFSIDE unresolved)

### INVESTIGATE (No Auto-Pause)
**Triggers:**
- [ ] Uptrend pass-rate < 8% over 10 uptrend days
- [ ] Sector caps choking >20% of passers

## PROMOTION GATES

### Gate 1 (≈10 Trading Days, No Kills)
**Criteria:**
- [ ] No kill-switch triggers
- [ ] Metrics GREEN
- [ ] Stable performance

**Action:**
- [ ] Champion → 40–50% notional
- [ ] Challenger → 10–15% notional

### Gate 2 (≈20 Trading Days, GREEN)
**Criteria:**
- [ ] Metrics still GREEN
- [ ] Performance stable
- [ ] Attribution not concentrated

**Action:**
- [ ] Champion → full size
- [ ] Challenger remains live A/B

## PERFORMANCE WOBBLE RESPONSE

### Fast A/B Toggles (Proven)
```bash
# Toggle trend scaler ON/OFF for 3–5 days
python scripts/run_ops_suite.py ab --config config/champion_nifty50.yaml --toggle trend_scaler

# Micro-sweep: vol_thr ∈ {1.5,1.8}, rebalance_epsilon_bps ∈ {25,40}
python scripts/run_ops_suite.py ab --config config/champion_nifty50.yaml --vol-thr 1.5 1.8
python scripts/run_ops_suite.py ab --config config/champion_nifty50.yaml --rebalance-epsilon 25 40
```

### Near-Break Cohort Adjustments
**If near-break cohort lags:**
- [ ] Require "retest above ref_high within 3 bars" for near-entries
- [ ] Tighten near-breakout band from 0.30 to 0.20 ATR

## DAILY COMMANDS

### Morning Setup (Pre-Market)
```bash
# Check overnight changes
python scripts/day_validation.py --config-hash c2641c75d885

# Verify kill switches
python scripts/kill_switch_manager.py --config-hash c2641c75d885
```

### Intraday Monitoring
```bash
# Run intraday monitoring (60 minutes)
python scripts/intraday_monitoring.py --duration 60 --config-hash c2641c75d885
```

### End-of-Day Review
```bash
# Complete day validation
python scripts/day_validation.py --config-hash c2641c75d885

# Generate ops snapshot
python scripts/daily_monitoring.py --config-hash c2641c75d885
```

## EMERGENCY PROCEDURES

### Immediate Stop
```bash
# Execute kill switch actions
python scripts/kill_switch_manager.py --execute --config-hash c2641c75d885

# Switch to paper mode
python scripts/production_deployment.py --config config/champion_nifty50_live.yaml --mode paper
```

### Rollback
```bash
# Revert to previous validated config
git checkout v1.0-champion-c2641c75d885
python scripts/production_deployment.py --config config/champion_nifty50.yaml --mode paper
```

## SUCCESS METRICS

### Week 1-2 (Canary)
- [ ] No kill-switch triggers
- [ ] Daily passers: 4-6 in trends, 2-3 in chop
- [ ] Uptrend pass-rate ≥ 10%
- [ ] IC(1-3D) > 0 on passers
- [ ] Costs within ±25% baseline

### Week 3-4 (Promotion Gate 1)
- [ ] Stable performance across market conditions
- [ ] Attribution not concentrated
- [ ] Sector cap utilization < 80% median
- [ ] Rolling 20D IR ≥ 0

### Month 2+ (Full Scale)
- [ ] Consistent alpha generation
- [ ] Risk-adjusted returns stable
- [ ] System robustness proven
- [ ] Operational excellence maintained

## AUTOMATION SCHEDULE

### Daily (Automated)
- **06:00 UTC**: Pre-market validation
- **09:30 UTC**: Intraday monitoring start
- **15:30 UTC**: End-of-day validation
- **16:00 UTC**: Ops snapshot generation

### Weekly (Manual Review)
- **Monday**: Weekly attribution review
- **Friday**: Kill-switch status review
- **Weekend**: System health check

### Monthly (Deep Review)
- **Month-end**: Performance attribution
- **Month-end**: Risk metrics review
- **Month-end**: System optimization

---

**Last Updated**: 2025-10-19
**Version**: 1.0
**Config Hash**: c2641c75d885
**Status**: LIVE CANARY
