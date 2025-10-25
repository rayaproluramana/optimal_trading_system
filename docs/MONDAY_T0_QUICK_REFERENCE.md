# Monday T-0 Quick Reference Sheet
**Champion v2.1 Production Launch - October 27, 2025**

## 🚀 Pre-Market Checklist (08:45-09:05 IST)

### System Health Checks
- [ ] **Heartbeat & Acks:** All systems responding
- [ ] **Reconciliation:** Engine↔CSV diff ≤ 1e-4
- [ ] **Join Coverage:** ≥ 95% when orders_parent > 0
- [ ] **Parent Cap:** Hard limit ≤ 10 enforced
- [ ] **Cost Floor:** Live fees ≥ 5 bps (no zero-cost reports)

### Parity Validation
- [ ] **Paper/Live Parity:** Identical run signatures
- [ ] **Decision Ledger:** Paper = Live decisions
- [ ] **Guardrails:** All thresholds verified
- [ ] **Frozen Artifacts:** SHA-256 hashes match

### Data Integrity
- [ ] **Price Panel:** Latest data through Oct 24, 2025
- [ ] **Universe:** 142 symbols loaded
- [ ] **Corporate Actions:** Adjusted consistently
- [ ] **Exchange Calendar:** NSE Asia/Kolkata timezone

## 🎯 Launch Sequence (09:15-09:30 IST)

### Option A: Direct Live Launch
1. **09:15:** Set `RUN_MODE=live` in environment
2. **09:16:** Start Champion v2.1 with 5% allocation
3. **09:17:** Verify first orders transmitted
4. **09:18:** Confirm reconciliation active
5. **09:20:** Monitor parent order count ≤ 10

### Option B: Shadow → Live (Recommended)
1. **09:15:** Start shadow mode (`RUN_MODE=paper`)
2. **09:16:** Run 15-30 minute warmup
3. **09:30:** Switch to live (`RUN_MODE=live`)
4. **09:31:** Verify identical behavior
5. **09:32:** Confirm live transmission

## 📊 Intraday Monitoring (09:30-15:30 IST)

### Real-Time Dashboards
- **Parent Orders:** P50/P90/Max (target: ≤ 6/6/10)
- **Participation:** vs ADV caps (p95 ≤ 7.5%)
- **Slippage:** Realized vs modeled costs
- **Mark-outs:** Fill quality vs quotes
- **Reconciliation:** Live diff ≤ 1e-4

### Alert Thresholds
- **🟢 GREEN:** All metrics within bounds
- **🟡 YELLOW:** De-risk (tighten caps, reduce allocation)
- **🔴 RED:** Halt immediately (no debate)

### Kill Switches (Hard Stops)
- **Intraday DD:** < -2% → HALT
- **5D P&L:** < -80 bps → HALT
- **CI-lo:** < 1.0 → HALT
- **Capacity Shock:** Loss > 5% → HALT
- **Delay±1 Sharpe:** > base by 0.1 → HALT

## 📈 End-of-Day Checklist (15:30-16:00 IST)

### Performance Validation
- [ ] **NW-Sharpe:** Rolling 20/40/60D computed
- [ ] **PSR:** Probability > 1.5 benchmark
- [ ] **CI-lo:** Lower bound ≥ 1.0
- [ ] **Orders Tails:** Median ≤ 3, P90 ≤ 6, Max ≤ 10
- [ ] **Costs:** Median ≤ 40 bps, P90 ≤ 50 bps

### Operational Health
- [ ] **Regime Coverage:** ≥ 60% (no silent failures)
- [ ] **Gate Block Rate:** ≤ 60% (not over-filtering)
- [ ] **Join Coverage:** ≥ 95% on days with orders
- [ ] **Reconciliation:** Engine↔CSV ≤ 1e-4
- [ ] **Decision Ledger:** Paper vs Live comparison

### Evidence Pack
- [ ] **Daily CSV:** All trading days included
- [ ] **Signals CSV:** Complete with calculated returns
- [ ] **Decision Ledger:** Both paper and live
- [ ] **Performance Metrics:** NW-Sharpe, costs, orders
- [ ] **WORM Upload:** Immutable storage with hashes

## 🛡️ Guardrails Status

### Runtime Guards (Always ON)
- **Reconciliation:** ≤ 1e-4 tolerance
- **Join Coverage:** ≥ 95% when orders > 0
- **Parent Cap:** Hard limit 10 orders/day
- **Cost Floor:** Minimum 5 bps live
- **Boot Regime:** First 3 sessions (budget 0.04, max 1 symbol)

### Stress Day Overrides
- **VIX > Q90:** Exits-only mode
- **Participation:** Tighter caps (pmax -0.02)
- **Epsilon:** +20 bps buffer
- **Orders:** Max 5 on stress days

## 📞 Emergency Contacts

### Immediate Response (RED Alerts)
- **System Halt:** Kill all orders immediately
- **Data Issues:** Switch to exits-only
- **Cost Drift:** Tighten epsilon +20 bps
- **Coverage Drop:** Investigate join keys

### Escalation Path
1. **Level 1:** Ops team (immediate)
2. **Level 2:** Trading lead (5 min)
3. **Level 3:** Risk committee (15 min)

## 🔧 Quick Fixes

### If Orders/Day > 6
```bash
# Tighten epsilon
rebalance_epsilon_bps: +20 bps

# Reduce turnover budget
rebalance_turnover_budget_gross: -0.01

# Cap rebalance symbols
max_rebalance_symbols_per_day: 2
```

### If Costs > 40 bps
```bash
# Raise epsilon
rebalance_epsilon_bps: +30 bps

# Tighten ADV cap
adv_cap_p95: -0.005

# Reduce participation
participation_max: -0.02
```

### If Coverage < 95%
```bash
# Check symbol mapping
symbol_canonical: enforce .NS suffix

# Verify calendar alignment
timezone: Asia/Kolkata

# Check corporate actions
adjust_for_splits: true
```

## 📋 Success Criteria

### Day 1 Targets
- **Orders/Day:** ≤ 4 (current: P90=1.0, Max=2.0)
- **Costs:** ≤ 40 bps median (current: 0.0 bps)
- **Coverage:** ≥ 95% (current: 95.8% avg)
- **Reconciliation:** ≤ 1e-4 (current: passing)
- **Parity:** Paper = Live (validated)

### Week 1 Targets
- **Sharpe:** ≥ 1.2 (NW-adjusted)
- **Volatility:** 10-15% annualized
- **Hit Rate:** ≥ 50%
- **Max DD:** ≤ -5%
- **Orders Stability:** P90 ≤ 6 consistently

### Month 1 Targets
- **Sharpe:** ≥ 1.5 (NW-adjusted)
- **Consistency:** ≥ 70% positive quarters
- **Cost Control:** Median ≤ 40 bps
- **Operational:** Zero reconciliation failures
- **Parity:** 100% paper/live alignment

## 🎉 Launch Authorization

**Status:** ✅ **APPROVED FOR PRODUCTION**
**Date:** October 27, 2025
**Allocation:** 5% canary
**Mode:** Ultra-conservative guardrails
**Runtime Guards:** ON
**Parity System:** ACTIVE

**Frozen Artifacts (SHA-256):**
- Engine: `698101af616ba873bb22beb86f9238920b8c78eaacdf6b64689baa32921c3155`
- Config: `df02b306ccb3ea25643890fd44904d9fe8c2a151f53341e9b92a1782e9547578`
- Data: `b30085b1dda5903d5301b283e28188c83cf63d988dded192fbbf439ed1b5127c`

**Input Data Hashes:**
- Price Panel: `1d55c81a4dd17205dd469afee29ab1032c3306df475f04df8c35854e32bee511`
- Universe: `0ebd2113bf3910301413b15d49ec1711fd6040a1d54854a3ad10a22284eb07f3`

---

**🚀 READY TO LAUNCH - ALL SYSTEMS GO! 🚀**

