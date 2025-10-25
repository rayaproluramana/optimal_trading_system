# Champion v2.1 Final Launch Checklist
**T-0 Pre-Market & Day-1 Operations - Mon, 27 Oct 2025 (IST)**

## 🚀 **Launch Authorization**
- **Status**: ✅ **APPROVED**
- **Deployment Date**: **Mon, 27 Oct 2025 (IST)**
- **Allocation**: **5% canary, ultra-conservative guardrails**
- **Runtime Guards**: **ON** (reconciliation ≤ 1e-4, coverage ≥ 95% w/ orders, parent Max ≤ 10, kill-switches active)

---

## 📋 **T-0 Pre-Market Checklist (Fast)**

### **Shadow Run Validation**
- [ ] **Shadow run vs broker quotes** (cancel-only) → recon diff ≤ 1e-4
- [ ] **Verify join coverage** ≥ 95% on any day with planned orders
- [ ] **Confirm parent Max cap** = 10, boot regime = session 1/3

### **Live Fees Switches ON**
- [ ] **Brokerage**: 0.05% (₹20 per crore)
- [ ] **STT**: 0.1% on equity delivery
- [ ] **Exchange/SEBI/GST**: All fees enabled
- [ ] **Stamp Duty**: ₹150 per crore
- [ ] **Borrow**: For short positions
- [ ] **Slippage**: ADV-aware model
- [ ] **Min Floor**: 5 bps (prevent 0 bps masking)

### **Runtime Guards Verification**
- [ ] **Reconciliation**: ≤ 1e-4 difference
- [ ] **Coverage**: ≥ 95% when orders > 0
- [ ] **Parent Cap**: Max ≤ 10 orders/day
- [ ] **Kill Switches**: Intraday DD < -2%, 5D P&L < -80 bps, CI-lo < 1.0, capacity shock > 5%

---

## 📊 **Day-1 Acceptance Gates (EOD)**

### **Mandatory Pass Criteria**
- [ ] **Reconciliation PASS** (≤ 1e-4)
- [ ] **Coverage PASS** (≥ 95% if orders > 0)
- [ ] **Orders Tails PASS** (median ≤ 3, P90 ≤ 6, Max ≤ 10)
- [ ] **Costs** median ≤ 40 bps
- [ ] **NW-Sharpe** 20D CI-lo ≥ 1.0
- [ ] **Stress Slice** ≥ 0.3 (or mean > 0 if N tiny)

### **Performance Metrics**
- [ ] **Sharpe Ratio**: Track live vs backtest
- [ ] **Volatility**: Monitor 10-15% target range
- [ ] **Orders/Day**: Track 1-3 target range
- [ ] **Hit Rate**: Monitor > 40% target

---

## 🚨 **Red/Yellow Actions**

### **RED (Halt Immediately)**
- **Reconciliation**: > 1e-4
- **Coverage**: < 95% (with orders)
- **Parent Max**: > 10
- **Intraday DD**: < -2%
- **5D P&L**: < -80 bps
- **CI-lo**: < 1.0
- **Capacity Shock**: Loss > 5%

### **YELLOW (De-risk)**
- **Costs > 40 bps**: → bump ε +20 bps, adv_cap_p95 -0.005, participation_max -0.02
- **P90 Orders Trend Up**: → Tighten controls
- **Stress Flag**: → **Exits-only** + tighter pmax

---

## 📈 **Evidence Pack (Weekly, 1-Pager)**

### **Performance Metrics**
- **NW-Sharpe**: 20/40/60D & CI-lo
- **PSR**: Probability Sharpe > benchmark
- **Costs**: P50/P90 bps
- **Parent Orders**: P50/P90/Max

### **Operational Metrics**
- **Recon Diff**: & coverage% (zero misses)
- **Capacity-Shock Sim**: +15/+30 bps
- **Guard Hits**: Any actions taken

### **Audit Trail**
- **Input Hashes**: Price panel + universe SHAs
- **Config SHAs**: All configuration hashes
- **System Integrity**: Complete audit trail

---

## 🎯 **Promotion Window**

### **Target Timeline**
- **Phase 1**: 5% canary (40-60 trading days)
- **Promotion Criteria**: Last 10 trading days fully green on all gates
- **Phase 2**: 10-20% allocation (after promotion criteria met)

### **Promotion Gates (All Must Pass)**
- **Orders**: Median ≤ 3, P90 ≤ 6, Max ≤ 10
- **Costs**: Median ≤ 40 bps
- **Recon/Coverage**: 100% green
- **NW-Sharpe**: CI-lo ≥ 1.0 on 20/40D windows
- **Stress Slice**: ≥ 0.3 Sharpe (or mean > 0 if N tiny)

---

## 📊 **Expected Performance (Live)**

### **Conservative Estimates**
- **Sharpe Range**: 0.3-0.8 (vs backtest 1.7)
- **Expected Decay**: 70-85% from backtest
- **Volatility**: 10-15% (vs backtest 20.6%)
- **Orders/Day**: 1-3 (vs backtest 0.6)

### **Risk Management**
- **Max Drawdown**: < -10%
- **Stress Day Sharpe**: ≥ 0.5
- **Volatility Floor**: ≥ 8%
- **Hit Rate**: > 40%

---

## 🔒 **WORM Storage Status**

### **Frozen Artifacts (SHA-256)**
- **run_execution_fixed_patch_kit.py**: `698101af616ba873bb22beb86f9238920b8c78eaacdf6b64689baa32921c3155`
- **champion_v2_execution_fixed_patch_kit.yaml**: `df02b306ccb3ea25643890fd44904d9fe8c2a151f53341e9b92a1782e9547578`
- **daily_backtest_data_20251024_124350.csv**: `b30085b1dda5903d5301b283e28188c83cf63d988dded192fbbf439ed1b5127c`

### **Input Data Hashes**
- **Price Panel**: `1d55c81a4dd17205dd469afee29ab1032c3306df475f04df8c35854e32bee511`
- **Universe Files**: `0ebd2113bf3910301413b15d49ec1711fd6040a1d54854a3ad10a22284eb07f3`

### **WORM Storage Requirements**
- [ ] **Push manifest + SHAs** to immutable storage
- [ ] **Store in bucket/volume** with object-lock / write-once retention
- [ ] **Record input hashes** in production manifest

---

## 🎯 **Bottom Line**

**Launch on 27 Oct 2025 (IST) with guards ON, publish the weekly evidence pack, and let the live track record compound credibility.**

### **Key Success Factors**
1. **Runtime Guards**: Always ON (no exceptions)
2. **Evidence Pack**: Weekly 1-pager with all metrics
3. **Promotion Criteria**: Strict gates for expansion
4. **WORM Storage**: Immutable record of all artifacts

### **Launch Readiness**
- ✅ **Look-Ahead Bias**: NONE DETECTED
- ✅ **Quarterly Performance**: 70% POSITIVE
- ✅ **Operational Controls**: COMPREHENSIVE
- ✅ **Cost Model**: VALIDATED
- ✅ **Risk Management**: BULLET-PROOF

---

**Launch Authorization**: ✅ **APPROVED**
**Deployment Date**: **Mon, 27 Oct 2025 (IST)**
**Allocation**: **5% canary, ultra-conservative guardrails**
**Next Review**: Weekly performance assessment
**Promotion Target**: 40-60 trading days

*Final Launch Checklist - October 24, 2025*
*All systems GO for production deployment*

