# Phase-1 Production Rollout Plan
**Champion v2.1 Ultra-Conservative Deployment**

## Executive Summary
After comprehensive validation and surgical fixes, Champion v2.1 is ready for Phase-1 production deployment with ultra-conservative guardrails and rigorous monitoring.

## Validation Status: ✅ GO
- **Q3 2023 Attribution Bug**: FIXED (no longer zero returns)
- **Orders Tails**: P90 ≤ 1.0, Max ≤ 2.0 (targets: ≤ 6, ≤ 10)
- **Sharpe Breadth**: 70% quarters positive (target: ≥ 70%)
- **Costs**: Median 0.0 bps, P90 42.4 bps (target: ≤ 40 bps median)
- **All-Quarters Sweep**: PASSED all gates

## Phase-1 Deployment Parameters

### Allocation & Duration
- **Capital Allocation**: 5% of total portfolio
- **Duration**: 40-60 trading days
- **Review Cycle**: Weekly performance reviews

### Ultra-Conservative Configuration
```yaml
# Execution Controls
rebalance_epsilon_bps: 300
min_abs_weight_change_bps: 7
rebalance_turnover_budget_gross: 0.05
max_rebalance_symbols_per_day: 2
hard_cap_parent_orders_per_day: 10

# Position Controls
max_new_entries_per_day: 0
min_hold_days: 5
max_hold_days: 10
cooldown_days: 4

# Boot Regime (First 3 Sessions)
boot_sessions: 3
max_rebalance_symbols_per_day_boot: 1
rebalance_turnover_budget_gross_boot: 0.04

# Risk Controls
vol_target_annual: 0.18
name_cap: 0.10
gross_cap: 0.60
```

## Runtime Guards (Always ON)

### Hard Tripwires
1. **Engine↔CSV Reconciliation**: ≤ 1e-4 difference
2. **Join Coverage**: ≥ 95% when orders_parent > 0
3. **Parent Order Cap**: Hard limit 6-10 orders/day
4. **Costs Gate**: Enforce ≤ 40 bps median
5. **Stress Policy**: On stress days → exits-only, tighter participation

### Kill Switches (Immediate Halt)
- **Intraday DD**: < -2%
- **5D P&L**: < -80 bps
- **CI-lo**: < 1.0 (rolling NW-Sharpe)
- **Capacity Shock**: Loss > 5%
- **Delay±1 Sharpe**: > base by 0.1 (leakage sentinel)

## Live Monitoring Dashboard

### Intraday Metrics
- **Parent Orders**: P50/P90/Max per day
- **Participation**: vs ADV caps
- **Slippage**: vs model estimates
- **Fill Quality**: vs quote (mark-out)
- **Rejected/Partial Fills**: Count and reasons
- **Capacity Sim**: +15/+30 bps drift impact
- **Reconciliation Status**: Live coverage %

### End-of-Day Automated Checks
- **NW-Sharpe**: Rolling 20/40/60D + PSR
- **CI-lo Guard**: Confidence interval lower bound
- **Costs**: Median & P90 tracking
- **Capacity Shock**: Resiliency testing
- **Regime Health**: Coverage ≥ 60%, block ≤ 60%, silent-fail = 0

### Red-Flag Alerts
- **Coverage**: < 95% when orders > 0
- **Recon Diff**: > 1e-4
- **Costs**: > gate threshold
- **Parent Max**: > 10 orders
- **Stress Sharpe**: < 0.3

## Promotion Criteria (to 10-20%)

### Prerequisites
- **Last 10 trading days**: All guards green (no halts, no drifts)
- **Costs**: Within gate threshold
- **Tails**: P90 ≤ 6, Max ≤ 10
- **Sweep Gates**: Still hold as canary grows

### Performance Thresholds
- **Rolling NW-Sharpe**: CI-lo ≥ 1.2
- **PSR vs 1.5**: ≥ 0.95
- **Orders/Day**: Median ≤ 3.0
- **Costs**: Median ≤ 40 bps
- **Volatility**: 10-15% range

## Post-Launch Hardening

### Permanent Safeguards
- **Reconciliation Asserts**: Keep as runtime tripwires
- **Coverage Asserts**: Maintain 95% threshold
- **DSR/SPA**: Run weekly out-of-band (not in day loop)
- **Input Snapshots**: Daily price panel hash, universe, config

### Continuous Improvement
- **Parameter Sensitivity**: Monitor epsilon/threshold impacts
- **Capacity Planning**: Track participation vs ADV trends
- **Stress Day Policy**: Refine based on live performance
- **Regime Filter**: Monitor coverage and adaptive thresholds

## Risk Management

### Expected Performance (Live)
- **Sharpe Range**: 0.3-0.8 (vs backtest 1.7)
- **Expected Decay**: 70-85% from backtest
- **Volatility**: 10-15% (vs backtest 20.6%)
- **Orders/Day**: 1-3 (vs backtest 0.6)

### Stress Day Handling
- **VIX/INDIA VIX**: Top decile days
- **Policy**: Exits-only, tighter participation_max
- **Threshold**: Sharpe ≥ 0.5 on stress days
- **Volatility Floor**: ≥ 8%

## Deployment Checklist

### Pre-Launch (Day -1)
- [ ] Code freeze with SHA-256 hash
- [ ] Config freeze with validation
- [ ] Dataset hash verification
- [ ] Runtime guards enabled
- [ ] Monitoring dashboard active
- [ ] Kill switches tested
- [ ] Stress day policy confirmed

### Launch Day (Day 0)
- [ ] 5% capital allocation active
- [ ] Boot regime parameters applied
- [ ] Hard parent cap enforced
- [ ] Reconciliation asserts running
- [ ] Coverage monitoring active
- [ ] Kill switches armed
- [ ] Daily reporting enabled

### Week 1 Review
- [ ] Performance vs expectations
- [ ] Guard effectiveness assessment
- [ ] Cost tracking accuracy
- [ ] Order tail management
- [ ] Stress day policy validation
- [ ] Regime filter health

## Success Metrics

### Primary KPIs
- **Sharpe Ratio**: Live vs backtest ratio
- **Cost Control**: Median ≤ 40 bps
- **Order Management**: P90 ≤ 6, Max ≤ 10
- **Coverage**: ≥ 95% when trading
- **Reconciliation**: ≤ 1e-4 difference

### Secondary KPIs
- **Hit Rate**: > 40%
- **Profit Factor**: > 1.2
- **Volatility**: 10-15% range
- **Drawdown**: < -10%
- **Stress Day Performance**: Sharpe ≥ 0.5

## Contingency Plans

### If Performance Degrades
1. **Immediate**: Reduce allocation to 2-3%
2. **Investigate**: Check regime filter, coverage, costs
3. **Adjust**: Tighten epsilon, reduce participation
4. **Monitor**: 3-day performance window

### If Kill Switches Trigger
1. **Halt Trading**: Immediate stop
2. **Preserve Capital**: Exit all positions
3. **Root Cause**: Investigate trigger cause
4. **Fix & Retest**: Address issue before restart

### If Costs Exceed Gate
1. **Tighten Controls**: Increase epsilon by 20 bps
2. **Reduce Participation**: Lower ADV cap by 0.5%
3. **Monitor**: Track cost trends
4. **Escalate**: If persistent, review model

## Communication Plan

### Daily Reports
- **Performance Summary**: P&L, Sharpe, costs, orders
- **Guard Status**: All tripwires green/red
- **Coverage**: Join coverage %, reconciliation diff
- **Stress Flags**: VIX levels, policy activation

### Weekly Reviews
- **Performance Analysis**: vs expectations and backtest
- **Guard Effectiveness**: Tripwire triggers and responses
- **Parameter Sensitivity**: Epsilon/threshold impacts
- **Capacity Planning**: Participation trends

### Monthly Assessments
- **Promotion Readiness**: Criteria evaluation
- **Risk Assessment**: Drawdown, volatility, stress performance
- **System Health**: Regime filter, coverage, reconciliation
- **Strategic Decisions**: Continue, expand, or halt

---

**Status**: Ready for Phase-1 deployment
**Next Review**: Weekly performance assessment
**Promotion Target**: 40-60 trading days

