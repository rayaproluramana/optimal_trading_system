# Phase-1 Runbook: Champion v2.1 Conservative Canary Deployment

## 🚀 **DEPLOYMENT OVERVIEW**

**Strategy**: Champion v2.1 Conservative  
**Phase**: Canary (10% book)  
**Duration**: 20-30 trading days  
**Expected Live Sharpe**: 1.0-1.5 (vs 4.6 backtest)  
**Expected Decay**: 50-70% vs backtest  

## 📋 **PRE-DEPLOYMENT CHECKLIST**

### Configuration Validation
- [ ] **Frozen Config**: `ops_config.freeze.v2_1_conservative.yaml`
- [ ] **SHA-256**: `f48ce9ab1c78acadbd38a8d08b24d1c1d01ff6d50b5b7327f4461a802f173cbc`
- [ ] **Guardrails**: `canary_guardrails_v3.json` loaded
- [ ] **Kill Switches**: All active and tested

### Starting Parameters (Conservative)
```
rebalance_epsilon_bps: 220.0    # Conservative: 210→220
adv_cap_p95: 0.055              # Conservative: 0.060→0.055  
participation_max: 0.10         # Conservative: 0.125→0.10
max_new_entries_per_day: 0      # LOCKED for Phase-1
min_hold_days: 5, max_hold_days: 10
cooldown_days: 4
```

## 🎯 **PROMOTION GATES (10% → 50%)**

### Critical Requirements (ALL must pass)
- [ ] **NW-Sharpe CI-lo** ≥ 1.2 (across block lengths 5/10/20)
- [ ] **PSR** ≥ 0.95 vs SR*=1.5
- [ ] **Median orders/day** ≤ 3.0
- [ ] **P90 orders/day** ≤ 6.0
- [ ] **Max single day** ≤ 10 orders
- [ ] **Volatility** 10-15%
- [ ] **Costs** ≤ 40 bps (35 bps on stress days)
- [ ] **Capacity shock tolerance** ≥ -5%
- [ ] **Stress day Sharpe** ≥ 1.0

## 🚨 **IMMEDIATE KILL SWITCHES**

### Critical Triggers (Halt deployment immediately)
- [ ] **Intraday DD** < -2%
- [ ] **5D P&L** < -80 bps
- [ ] **CI-lo** < 1.0
- [ ] **Delay±1 SR** exceeds base by >0.1
- [ ] **Capacity shock loss** > 5%
- [ ] **Stress day Sharpe** < 1.0

## 🔧 **NO-DRAMA KNOBS (Dynamic Adjustments)**

### Automatic Adjustments
1. **If median orders/day > 3 for 3 days**:
   - Action: Increase `rebalance_epsilon_bps` by 10 bps
   - New value: 230 bps

2. **If median costs > 35 bps**:
   - Action: Decrease `adv_cap_p95` by 0.5%
   - New value: 0.050

3. **If P90 orders/day > 6**:
   - Action: Decrease `participation_max` by 2%
   - New value: 0.08

## 📊 **MONITORING SCHEDULE**

### Daily Checks (Every Trading Day)
- [ ] Orders per day (median, P90, max)
- [ ] Costs (median, stress day)
- [ ] Volatility (rolling 20D)
- [ ] Drawdown (intraday, rolling 5D)
- [ ] Capacity shock tolerance
- [ ] Stress day performance

### Weekly Checks (Every Friday)
- [ ] NW-Sharpe CI (block lengths 5/10/20)
- [ ] PSR vs benchmark (SR*=1.5)
- [ ] Perturbation sanity tests
- [ ] Block length sensitivity

## 📈 **EXPECTED PERFORMANCE**

### Conservative Live Expectations
| Metric | Backtest | Live Target | Expected Decay |
|--------|----------|-------------|----------------|
| **Sharpe** | 4.64 | 1.0-1.5 | 50-70% |
| **ARR** | 60.6% | 13-20% | 50-70% |
| **Vol** | 13.0% | 10-15% | Stable |
| **Orders/day** | 3.0 median | ≤3.0 | Stable |

### Success Criteria
- **Minimum Viable**: Sharpe ≥ 1.0, ARR ≥ 13%
- **Target**: Sharpe ≥ 1.5, ARR ≥ 20%
- **Excellent**: Sharpe ≥ 2.0, ARR ≥ 26%

## 🔍 **SUSPICION TEST RESULTS**

### Known Vulnerabilities (Monitor Closely)
- **Capacity Shock**: -10.3% degradation with 15 bps shock
- **Stress Day Dependency**: Performance may degrade on volatile days
- **Orders/Day Variability**: P90 = 7.4, Max = 19 (concerning outliers)

### Mitigation Strategies
- **Cost Monitoring**: Track execution quality vs backtest
- **Stress Day Filters**: Reduce participation on high-vol days
- **Orders Control**: Prevent outlier days > 10 orders

## 📞 **ESCALATION PROCEDURES**

### Level 1: Automatic Adjustments
- No-drama knobs trigger automatically
- Log all adjustments
- Continue monitoring

### Level 2: Manual Review
- Any kill switch trigger
- Performance degradation > 20%
- Orders/day consistently > 3

### Level 3: Emergency Halt
- Multiple kill switches triggered
- Severe performance degradation > 50%
- System instability

## 📋 **DAILY CHECKLIST**

### Morning (Pre-Market)
- [ ] Check overnight P&L
- [ ] Verify kill switches status
- [ ] Review previous day metrics
- [ ] Confirm configuration loaded

### During Market
- [ ] Monitor orders/day in real-time
- [ ] Watch for stress day indicators
- [ ] Track execution quality
- [ ] Verify guardrails active

### End of Day
- [ ] Calculate daily metrics
- [ ] Run suspicion tests
- [ ] Check promotion gates
- [ ] Update monitoring dashboard
- [ ] Send daily report

## 🎯 **SUCCESS METRICS**

### Week 1-2: Stability
- No kill switches triggered
- Orders/day within limits
- Costs under control
- Volatility in range

### Week 3-4: Performance
- Sharpe ≥ 1.0
- ARR ≥ 13%
- All promotion gates green
- Capacity shock tolerance > -5%

### Promotion Decision
- **Promote to 50%**: All gates green, Sharpe ≥ 1.2
- **Extend Canary**: Some gates yellow, Sharpe ≥ 1.0
- **Halt Deployment**: Kill switches triggered or Sharpe < 1.0

---

**Remember**: The backtest Sharpe of 4.6 is likely **not sustainable** in live trading. Expect significant decay and focus on **robustness over performance**.

**Contact**: Trading Operations Team  
**Last Updated**: 2025-01-24T07:00:00Z  
**Version**: Phase-1 Runbook v1.0

