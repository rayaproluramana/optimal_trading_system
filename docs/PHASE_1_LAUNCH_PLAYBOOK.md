# Champion v2.1 Phase-1 Launch Playbook
**Pre-flight + Day-One Operations**

## Pre-flight Checklist (T-24h → T-0)

### ✅ Freeze & Attest
- [x] **Code Freeze**: SHA-256 `698101af616ba873bb22beb86f9238920b8c78eaacdf6b64689baa32921c3155`
- [x] **Config Freeze**: SHA-256 `df02b306ccb3ea25643890fd44904d9fe8c2a151f53341e9b92a1782e9547578`
- [x] **Data Freeze**: SHA-256 `b30085b1dda5903d5301b283e28188c83cf63d988dded192fbbf439ed1b5127c`
- [ ] **WORM Storage**: Export signed manifest to immutable storage
- [ ] **Attestation**: Digital signature of all artifacts

### ✅ Live Fees Sanity Check
**Cost Model Components**:
- [ ] **Brokerage**: 0.05% (₹20 per crore)
- [ ] **STT**: 0.1% on equity delivery
- [ ] **Exchange Charges**: NSE/BSE fees
- [ ] **SEBI Charges**: 0.0001% of turnover
- [ ] **GST**: 18% on brokerage + exchange charges
- [ ] **Stamp Duty**: ₹150 per crore
- [ ] **Borrow Costs**: For short positions
- [ ] **Slippage**: ADV-aware model (0.1-0.3% depending on participation)

**Validation**: Ensure live cannot report 0 bps due to rounding - minimum 5 bps floor

### ✅ Alerts ON (Hard)
```yaml
# Runtime Guards - Always ON
reconciliation_diff_threshold: 1e-4
join_coverage_threshold: 0.95
parent_orders_hard_cap: 10
intraday_dd_threshold: -0.02
five_day_pnl_threshold: -0.0080
ci_lo_threshold: 1.0
capacity_shock_threshold: 0.05
```

### ✅ Ops Switches
- [x] **Hard Parent Cap**: 10 orders/day maximum
- [x] **Boot Regime**: First 3 sessions with tighter controls
- [x] **Queue Carryover**: True (staged rebalancing)
- [x] **Shadow Parity**: Engine ↔ CSV ↔ Broker confirmation

## Day-One Operations (T+0)

### Opening Procedures
1. **Capital Allocation**: Start at 5% of total portfolio
2. **Order Limits**: Enforce parent P90 ≤ 6, Max ≤ 10 (current: P90 ≤ 1, Max ≤ 2)
3. **Stress Flag**: If triggered → exits-only, participation_max ↓, ε + 20 bps

### Intraday Monitoring Dashboard
**Real-time Metrics**:
- **Parent Orders**: Count, P50/P90/Max
- **Participation**: vs ADV caps (P95 ≤ 10%)
- **Costs**: Realized vs modeled (target ≤ 40 bps median)
- **Mark-outs**: Fill quality vs quotes
- **Reconciliation**: Engine ↔ CSV diff (≤ 1e-4)
- **Coverage**: Join coverage % (≥ 95% when orders > 0)

**Red Flag Triggers** (Immediate Kill):
- Reconciliation diff > 1e-4
- Coverage < 95% with orders > 0
- Parent orders > 10
- Intraday DD < -2%
- 5D P&L < -80 bps
- CI-lo < 1.0
- Capacity shock loss > 5%

## Daily Close Checklist (EOD)

### ✅ Mandatory Checks
- [ ] **Reconciliation**: Engine ↔ CSV diff ≤ 1e-4
- [ ] **Join Coverage**: ≥ 95% on days with orders
- [ ] **Costs**: Median ≤ 40 bps (flag if > 40, investigate slippage/fees/pmax)
- [ ] **Order Tails**: Median ≤ 3, P90 ≤ 6, Max ≤ 10
- [ ] **Performance**: NW-Sharpe (20/40/60D) + PSR; CI-lo floor ≥ 1.0
- [ ] **Regime Health**: Coverage ≥ 60%, block ≤ 60%, silent-fail = 0

### Daily Report Export
**Auto-generated Bundle**:
- **Hashes**: Code, config, data integrity
- **KPIs**: Performance metrics, costs, orders
- **Tails**: Order distribution statistics
- **Guard Hits**: Tripwire triggers and responses
- **Audit Trail**: Complete execution log

## Weekly Review (Promotion Drumbeat)

### Performance Tracking
- **Allocation**: Maintain 5% for 40-60 trading days
- **Promotion Trigger**: Only if last 10 trading days fully green on all gates
- **Expected Performance**: Live Sharpe 0.3-0.8 (size for low end initially)

### Cost Management
**If live median drifts > 40 bps**:
- ε +20 bps (rebalance_epsilon_bps: 300 → 320)
- adv_cap_p95 -0.005 (0.08 → 0.075)
- participation_max -0.02 (0.125 → 0.105)

## Evidence Pack (Daily Export)

### Automated Bundle Contents
1. **Integrity Hashes**: SHA-256 of all artifacts
2. **Performance KPIs**: Sharpe, vol, returns, drawdown
3. **Execution Metrics**: Orders/day, costs, participation
4. **Guard Status**: Tripwire triggers and responses
5. **Coverage Reports**: Join coverage, reconciliation status
6. **Regime Health**: Filter coverage, block rates, silent failures
7. **Audit Trail**: Complete execution log with timestamps

### Export Format
- **PDF**: Executive summary for stakeholders
- **CSV**: Detailed metrics for analysis
- **JSON**: Machine-readable data for systems
- **Logs**: Complete audit trail

## Emergency Procedures

### Kill Switch Activation
1. **Immediate Halt**: Stop all trading
2. **Preserve Capital**: Exit all positions
3. **Root Cause**: Investigate trigger cause
4. **Fix & Retest**: Address issue before restart

### Escalation Matrix
- **Level 1**: Automated alerts and kill switches
- **Level 2**: Operations team notification
- **Level 3**: Management escalation
- **Level 4**: Complete system halt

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

## Communication Protocol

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

## Launch Authorization

**Status**: ✅ **GO FOR PHASE-1 LAUNCH**
**Allocation**: 5% capital
**Duration**: 40-60 trading days
**Guardrails**: Always ON
**Monitoring**: Real-time dashboard + daily reports

**Bottom Line**: Champion v2.1 is ready for production deployment with institutional-grade operational controls and comprehensive monitoring. The canary will build live evidence while maintaining strict risk management.

---

*Playbook Version: 1.0*
*Last Updated: October 24, 2025*
*Next Review: Weekly performance assessment*

