# PRODUCTION DEPLOYMENT RUNBOOK
# From Validated Research → Live Canary

## OVERVIEW
This runbook implements the shortest, safest path from validated research to live canary trading with comprehensive guardrails.

## PRE-FLIGHT CHECKLIST (15 minutes)

### 1. Freeze & Tag
```bash
# Tag validated configurations
git tag v1.0-champion-c2641c75d885 -m "Champion config validated across 2019-2025"
git tag v1.0-challenger-k3 -m "Challenger K=3 config validated"

# Verify config hashes
python scripts/util_config_lock_minimal.py --config config/champion_nifty50.yaml --validate
```

### 2. Clock & Calendars
- [ ] NTP synchronization verified
- [ ] Exchange holidays checked
- [ ] UTC timezone confirmed everywhere
- [ ] Trading day count validated

### 3. Adjusted Price Sanity
- [ ] Last 60 days adj vs close consistency checked
- [ ] Corporate action spike log clean
- [ ] Price pipeline validated

### 4. Broker Dry Run
- [ ] Idempotent order keys configured
- [ ] Retry/backoff policies set
- [ ] Rate limits verified
- [ ] One tiny IOC test per side (cancelled)

### 5. Kill Switches Armed
- [ ] 20D IR threshold: 0.0
- [ ] Cost overrun threshold: +50%
- [ ] Invariant checks: OFFSIDE/gross/NaNs
- [ ] Uptrend pass-rate threshold: 8%

## LAUNCH COMMANDS

### Champion K=5 (Primary)
```bash
python scripts/production_deployment.py \
  --config config/champion_nifty50_live.yaml \
  --mode live \
  --canary \
  --notional 0.15
```

### Challenger K=3 (A/B)
```bash
python scripts/production_deployment.py \
  --config config/challenger_k3_live.yaml \
  --mode live \
  --canary \
  --notional 0.07
```

## DAILY MONITORING (Automated)

### Run Daily Checks
```bash
python scripts/daily_monitoring.py --config-hash c2641c75d885
```

### Key Metrics to Watch
- **Flow**: Passers/day (trend: 4-6, chop: 2-3)
- **Edge**: IC(1-3D) on passers > 0, hit-rate ≥45%
- **Safety**: OFFSIDE=clean, gross ≤1.0, no NaNs
- **Costs**: Realized bps within ±25% of baseline
- **Drift**: Feature/sector/price drift, config hash consistency

## KILL SWITCH RULES

### PAUSE (Immediate)
- 20D IR < 0 for 3 consecutive checks
- Cost overrun > +50% baseline for 5D median
- Any invariant failure (OFFSIDE/gross/NaNs)

### INVESTIGATE (Not auto-pause)
- Uptrend pass-rate < 8% over 10 uptrend days
- Sector caps choking >20% of passers

## WEEKLY REVIEW (30 minutes)

### Attribution Analysis
- Attribution ladder (R0→R5)
- Sector HHI concentration
- Turnover/costs analysis

### Signal Quality
- Rejected vs passed forward returns (1/3/5/7D)
- Decile monotonicity on uptrend days
- Rolling quarter walk-forward refresh

## PROMOTION PLAN

### Gate 1: After 10 Trading Days
**Criteria**: No kill-switch triggers, metrics GREEN
**Action**: 
- Champion → 40-50% notional
- Challenger → 10-15% notional

### Gate 2: After 20 Trading Days
**Criteria**: Metrics still GREEN, performance stable
**Action**:
- Champion → Full size
- Challenger → Live A/B or return to paper

## PERFORMANCE WOBBLE RESPONSE

### Fast A/B Toggles (Proven)
```bash
# Trend scaler ON/OFF
python scripts/run_ops_suite.py ab --config config/champion_nifty50.yaml --toggle trend_scaler

# Volume threshold sweep
python scripts/run_ops_suite.py ab --config config/champion_nifty50.yaml --vol-thr 1.5 1.8

# Rebalance epsilon sweep
python scripts/run_ops_suite.py ab --config config/champion_nifty50.yaml --rebalance-epsilon 25 40
```

### Near-Breakout Adjustments
- Require "retest above ref_high within 3 bars" for near-entries
- Tighten near-breakout band from 0.30 to 0.20 ATR

## FAILURE MODES & MITIGATIONS

### Data Outage / Corporate Actions
- **Detection**: Adj-price pipeline alerts
- **Response**: Fail-closed (no orders), freeze affected symbols
- **Recovery**: Manual review, restart affected symbols

### Broker Hiccups
- **Detection**: Reject ratio spikes, timeout patterns
- **Response**: Retries with idempotency + circuit-breaker
- **Recovery**: Throttle if reject ratio > 10%

### Calendar/DST Issues
- **Detection**: Trading-day count assertions
- **Response**: Schedule by exchange clock
- **Recovery**: Manual calendar adjustment

### Universe Drift
- **Detection**: "Unknown sector" > 5% of names
- **Response**: PIT constituents only, warn on drift
- **Recovery**: Update sector mapping

## EMERGENCY PROCEDURES

### Immediate Stop
```bash
# Kill all live deployments
python scripts/production_deployment.py --config config/champion_nifty50_live.yaml --mode paper
python scripts/production_deployment.py --config config/challenger_k3_live.yaml --mode paper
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

### Week 3-4 (Promotion)
- [ ] Stable performance across market conditions
- [ ] Attribution not concentrated
- [ ] Sector cap utilization < 80% median
- [ ] Rolling 20D IR ≥ 0

### Month 2+ (Full Scale)
- [ ] Consistent alpha generation
- [ ] Risk-adjusted returns stable
- [ ] System robustness proven
- [ ] Operational excellence maintained

## CONTACTS & ESCALATION

### Primary Contact
- System Owner: [Your Name]
- Email: [your.email@domain.com]
- Phone: [your.phone]

### Escalation Path
1. **Level 1**: System alerts, automated responses
2. **Level 2**: Daily monitoring, manual intervention
3. **Level 3**: Emergency procedures, rollback
4. **Level 4**: External support, broker escalation

---

**Last Updated**: 2025-10-19
**Version**: 1.0
**Config Hash**: c2641c75d885
