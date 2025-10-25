# Live Paper Trading Operations Guide

## Quick Start Commands

### Daily Operations (EOD After Data Lands)
```bash
# Complete daily operations
python scripts/run_operations.py daily

# Individual components
python scripts/daily_operations.py                    # Generate signals & candidates
python scripts/kill_switch_manager.py status         # Check kill switches
python scripts/candidate_alert_system.py health      # Check flow health
python core_functionality/data_fingerprint.py report  # Data fingerprint report
```

### Weekly Operations
```bash
# Complete weekly review
python scripts/run_operations.py weekly

# Individual components
python scripts/weekly_review.py                      # P&L attribution, promotion gates
```

### Emergency Operations
```bash
# Force pause trading
python scripts/kill_switch_manager.py pause "Reason for pause"

# Clear kill switch status
python scripts/kill_switch_manager.py clear

# Check recent alerts
python scripts/candidate_alert_system.py alerts 7
```

## Key Files Generated Daily

- `results/ops_snapshot_YYYY-MM-DD.json` - Daily operations snapshot
- `results/next_day_candidates_YYYY-MM-DD.csv` - Tomorrow's candidates
- `results/kill_switch_status.json` - Current kill switch status
- `results/candidate_alerts.json` - Alert history

## Key Files Generated Weekly

- `results/weekly_review_YYYYMMDD.json` - Weekly review summary
- `results/attribution_*_ladder.csv` - P&L attribution analysis

## Critical Success Indicators

### Daily Checks
- ✅ Pass-rate in uptrend days ≥10%
- ✅ Daily passers 3-6
- ✅ Candidate CSV exists with ≥K names
- ✅ All candidates: score ≥0.40, vol_mult ≥1.20, regime ≥0.60
- ✅ No NaNs, weights lead returns by 1 bar
- ✅ Gross ≤ 1.0, OFFSIDE = false
- ✅ Turnover, cost bps (target ~10 bps; band ±25%)
- ✅ Realized vol (8-14% if target is 12%)

### Kill Switch Triggers

#### PAUSE (Auto-pause)
- Rolling 20D IR < 0 for 3 checks
- Cost overrun > +50%
- Any invariant failure
- Uptrend pass-rate < 8% over 10 uptrend days

#### INVESTIGATE (No auto-pause)
- Overall pass rate < 8%
- Daily passers < 2
- Candidate count < K threshold

### Promotion Gates

#### Gate 1 (~10 trading days)
- No kill events
- Uptrend pass-rate ≥10%
- IR20D ≥ 0
- → Scale Champion to 40-50%, Challenger to 10-15%

#### Gate 2 (~20 trading days)
- Median weekly Sharpe ≥0.5
- Costs within band
- Attribution not over-concentrated
- → Champion to full, Challenger stays A/B

## Chop Market Recovery

If pass-rate dips in chop markets:

1. **Enable adaptive volume gate**:
   ```python
   # Per-symbol VOL_THR = 60th pct of last 60 sessions
   python core_functionality/adaptive_volume_gate.py
   ```

2. **Keep near-breakout = 0.30 ATR**

3. **Ensure breadth_floor = 1 and top_k_cap isn't silently zeroing days**

## Data Fingerprint

All artifacts include traceability metadata:
- Config hash
- Signal version
- Start/end dates
- Universe
- Total records
- Data quality assessment

## Expected Performance

- **Backtest Sharpe**: 0.80 (vs previous 0.86)
- **Live Sharpe**: 0.56 (70% of backtest)
- **Live Return**: 13.7% annually
- **Vs Nifty**: 1.14x (modest but real)

## Valuation Scenarios

| Outcome | Sharpe | IC | Valuation | Next Steps |
|---------|--------|----|-----------|-----------| 
| A: Improve | 0.9-1.0 | +0.05 to +0.08 | ₹6-8 Cr | Start fundraising immediately |
| B: Similar | 0.7-0.9 | 0 to +0.05 | ₹4-6 Cr | Confirm and proceed |
| C: Degrade | 0.5-0.7 | Negative | ₹2-3 Cr | More debugging needed |

**Most likely: Scenario B** (R0 Selection doing the work independently)

## Troubleshooting

### Low Candidate Count
1. Check adaptive volume gate
2. Lower breakout score threshold
3. Relax volume threshold
4. Check regime strength threshold

### High Candidate Count
1. Tighten quality gates
2. Review regime strength threshold
3. Check for data quality issues

### Kill Switch Triggers
1. Check recent ops snapshots
2. Review alert history
3. Analyze trend patterns
4. Consider parameter adjustments

## Contact & Support

For issues or questions:
1. Check logs in `results/` directory
2. Review recent ops snapshots
3. Analyze kill switch history
4. Run diagnostic scripts
