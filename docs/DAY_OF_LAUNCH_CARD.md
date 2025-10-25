# Champion v2.1 Day-of Launch Card
**T-0 Operations - Mon, 27 Oct 2025 (NSE, Asia/Kolkata)**

## 🕘 **T-0 Timeline**

### **08:45–09:05 – Pre-open Prep**

#### **Broker Connectivity**
- [ ] **Broker heartbeat** + order ack test (cancel-only)
- [ ] **Connection status** verified
- [ ] **Order routing** tested

#### **System Integrity Checks**
- [ ] **Engine↔CSV recon** ≤ 1e-4
- [ ] **Coverage** ≥ 95% if orders expected
- [ ] **Parent hard cap** loaded (≤ 10)
- [ ] **Boot regime** = session 1/3
- [ ] **Fees/slippage** non-zero (≥ 5 bps floor)

#### **Pre-Launch Validation**
- [ ] **Runtime guards** ON
- [ ] **Kill switches** armed
- [ ] **Monitoring dashboard** active
- [ ] **Evidence pack** ready

---

### **09:15–09:30 – Market Open**

#### **Live Deployment**
- [ ] **Proceed live** (5%) with parent cap and boot regime
- [ ] **Allocation**: 5% canary, ultra-conservative guardrails
- [ ] **Boot regime**: First 3 sessions with tighter controls

#### **Belt-and-Suspenders Option**
- [ ] **Shadow for first 15–30 min** (optional)
- [ ] **Flip live** once recon & coverage green
- [ ] **Cancel shadow** orders

---

## 📊 **Intraday Watch (Continuous)**

### **Integrity Monitoring**
- **Recon diff**: ≤ 1e-4 (hard assert)
- **Coverage %**: ≥ 95% when orders > 0 (hard assert)
- **Delay±1 SR sentinel**: Detect leakage

### **Flow Monitoring**
- **Parent orders**: P50/P90/Max (15-min coalesced)
- **Participation**: vs ADV caps (P95 ≤ 10%)
- **Queue carryover**: Staged rebalancing

### **Cost Monitoring**
- **Realized vs model**: Track actual vs estimated
- **Capacity-shock sim**: +15/+30 bps impact
- **Cost drift**: Alert if > 40 bps median

### **Risk Monitoring**
- **Intraday DD**: Real-time tracking
- **5D P&L trend**: Rolling performance
- **CI-lo**: Confidence interval lower bound

---

## 🚨 **RED = HALT NOW**

### **Immediate Halt Triggers**
- **Recon** > 1e-4
- **Coverage** < 95% (with orders)
- **Parent Max** > 10
- **Intraday DD** < −2%
- **5D P&L** < −80 bps
- **CI-lo** < 1.0
- **Capacity-shock loss** > 5%

### **Halt Actions**
1. **Flatten** all positions immediately
2. **Exits-only** mode activated
3. **Open incident log** with details
4. **Preserve inputs** (hashes) for analysis
5. **Notify stakeholders** of halt
6. **Root cause analysis** before restart

---

## ⚠️ **YELLOW = DE-RISK**

### **De-risk Triggers**
- **Costs median** > 40 bps
- **P90 orders** rising trend
- **Stress flag** activated

### **De-risk Actions**
- **ε +20 bps**: Increase rebalance epsilon
- **ADV cap −0.005**: Reduce ADV cap
- **participation_max −0.02**: Tighten participation
- **Stress flag** → exits-only + tighter pmax

---

## 📋 **EOD Checklist (Must Be Green)**

### **Mandatory Pass Criteria**
- [ ] **Recon** ≤ 1e-4
- [ ] **Coverage** ≥ 95% (if orders > 0)
- [ ] **Orders tails**: median ≤ 3, P90 ≤ 6, Max ≤ 10
- [ ] **Costs median** ≤ 40 bps
- [ ] **Rolling NW-Sharpe** (20/40/60D) with CI-lo ≥ 1.0
- [ ] **Stress slice** ≥ 0.3

### **Evidence Pack Export**
- [ ] **KPIs**: Performance metrics, costs, orders
- [ ] **Hashes**: Input data and config SHAs
- [ ] **Guard hits/actions**: Any tripwire triggers
- [ ] **Ship to WORM**: Immutable storage

---

## 📈 **Promotion Drumbeat**

### **Phase 1 Timeline**
- **Duration**: 40–60 trading days at 5%
- **Review**: Weekly performance assessment
- **Criteria**: Last 10 trading days fully green on all gates

### **Promotion Criteria (All Must Pass)**
- **Orders**: Median ≤ 3, P90 ≤ 6, Max ≤ 10
- **Costs**: Median ≤ 40 bps
- **Recon/Coverage**: 100% green
- **NW-Sharpe**: CI-lo ≥ 1.0 on 20/40D windows
- **Stress Slice**: ≥ 0.3 Sharpe (or mean > 0 if N tiny)

### **Phase 2 Target**
- **Allocation**: 10–20% (after promotion criteria met)
- **Timeline**: After 40–60 trading days
- **Validation**: Extended performance confirmation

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

## 🔒 **Frozen Artifacts (SHA-256)**

### **Core System Files**
- **run_execution_fixed_patch_kit.py**: `698101af616ba873bb22beb86f9238920b8c78eaacdf6b64689baa32921c3155`
- **champion_v2_execution_fixed_patch_kit.yaml**: `df02b306ccb3ea25643890fd44904d9fe8c2a151f53341e9b92a1782e9547578`
- **daily_backtest_data_20251024_124350.csv**: `b30085b1dda5903d5301b283e28188c83cf63d988dded192fbbf439ed1b5127c`

### **Input Data Hashes**
- **Price Panel**: `1d55c81a4dd17205dd469afee29ab1032c3306df475f04df8c35854e32bee511`
- **Universe Files**: `0ebd2113bf3910301413b15d49ec1711fd6040a1d54854a3ad10a22284eb07f3`

---

## ⚠️ **Two Final Nudges**

### **External Reporting**
- **Report Newey–West Sharpe** externally (not classical)
- **Avoid misleading optics** from sky-high classical Sharpe
- **Focus on realistic performance** metrics

### **Permanent Runtime Tripwires**
- **Keep reconciliation asserts** as permanent runtime tripwires
- **Keep coverage asserts** as permanent runtime tripwires
- **These are your moat** for system integrity

---

## 🎯 **Launch Authorization**

**Status**: ✅ **APPROVED**
**Deployment Date**: **Mon, 27 Oct 2025 (IST)**
**Allocation**: **5% canary, ultra-conservative guardrails**
**Runtime Guards**: **ON** (reconciliation ≤ 1e-4, coverage ≥ 95%, parent Max ≤ 10)
**Kill Switches**: **Active** (intraday DD < -2%, 5D P&L < -80 bps, CI-lo < 1.0)

---

## 📞 **Emergency Contacts**

### **Immediate Response**
- **Operations Team**: [TO BE FILLED]
- **Risk Management**: [TO BE FILLED]
- **Technical Support**: [TO BE FILLED]

### **Escalation Matrix**
- **Level 1**: Automated alerts and kill switches
- **Level 2**: Operations team notification
- **Level 3**: Management escalation
- **Level 4**: Complete system halt

---

**Bottom Line**: Follow this card step-by-step. Launch on 27 Oct 2025 (IST) with guards ON, publish the weekly evidence pack, and let the live track record compound credibility.

---

*Day-of Launch Card - October 24, 2025*
*All systems GO for production deployment*

