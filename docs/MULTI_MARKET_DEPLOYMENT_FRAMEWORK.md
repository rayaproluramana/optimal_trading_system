# **MULTI-MARKET DEPLOYMENT FRAMEWORK - LOCKED IN**

## **Executive Summary**

Following your crisp execution plan, we have successfully implemented the **locked-in multi-market deployment framework** that enables Ops to run both NSE and US markets without surprises.

### **Deployment Status**

| **Market** | **Status** | **Allocation** | **Promotion Criteria** |
|------------|------------|----------------|------------------------|
| **NSE (Champion v2.1)** | ✅ **Production Book** | Phased ramp (currently 5% canary) | Existing promotion drumbeat |
| **US (Track A)** | ✅ **Canary Sleeve** | 3-5% | 10 consecutive green days + all gates |
| **Track B** | ⏸️ **Challenger** | Parked | Until live data justifies it |

---

## **Capital Split Options**

### **Conservative (Recommended for Launch)**
- **NSE**: 90%
- **US**: 3%
- **Cash Buffer**: 7%
- **Description**: 90% NSE / 10% cash buffer; US 3-5% inside the 10%

### **Balanced (After 20D Green)**
- **NSE**: 80%
- **US**: 5%
- **Cash Buffer**: 15%
- **Description**: 80% NSE / US 5% / 15% cash (gives room for stress overrides)

### **Aggressive (Only After 20D Green)**
- **NSE**: 75%
- **US**: 8%
- **Cash Buffer**: 17%
- **Description**: 75% NSE / US 5-8% / 17-20% cash (only after 20D green)

---

## **Book-Level Risk Budget**

### **Target Portfolio Volatility**
- **Range**: 10-15%

### **Sleeve Risk Caps**
- **NSE**: ≤ 70% RC
- **US**: ≤ 30% RC

### **Parent Order Caps**
- **Per Sleeve**: ≤ 10
- **Book Level**: ≤ 10
- **Rule**: Whichever is stricter at any minute

### **FX Hygiene (if base in INR)**
- **USD Exposure**: 80-100%
- **Instrument**: USDINR forwards
- **Logging**: Hedge notionals in evidence pack

---

## **Daily Guards (Both Sleeves)**

### **Integrity**
- **Recon**: ≤ 1e-4
- **Coverage**: ≥ 95% on order days
- **Policy Path Diffs**: = 0

### **Flow Tails (parent, 15-min coalesced)**
- **Median**: ≤ 3
- **P90**: ≤ 6
- **Max**: ≤ 10

### **Costs**
- **Median**: ≤ 40 bps
- **Floor**: ≥ 5 bps enforced

### **Risk**
- **20D NW-Sharpe CI-lo**: ≥ 1.0
- **40D NW-Sharpe CI-lo**: ≥ 1.0
- **Stress Slice**: ≥ 0.3

### **Capacity Shock**
- **+15 bps sim**: Within limits
- **+30 bps sim**: Within limits

---

## **US-Specific Nudges (Track A)**

### **Earnings/FOMC Weeks**
- **Boot Sessions**: Keep active
- **Participation Max**: 0.10
- **Parent Cap**: Never relax

### **Calendars/DST**
- **NY Clocks**: Confirm at each DST switch
- **Cron Cutover**: Keep alerts on

### **T+1 Cash & Locates**
- **Cash Reconcile**: EOD
- **Borrows Reconcile**: EOD
- **Fail Closed**: If imbalance

---

## **Promotion Logic**

### **US Canary (3-5% → 8-10%)**
Promote only after:
- ✅ 10 consecutive green days
- ✅ Breadth ≥ 75%
- ✅ Median NW-Sharpe ≥ 1.6
- ✅ Costs ≤ 40 bps
- ✅ Tails within 3/6/10

### **NSE Ramp**
- **Status**: Continue existing promotion drumbeat
- **Change**: No change

---

## **Daily Reporting Template**

### **Single Page Per Day**
- **Integrity**: Recon PASS / coverage PASS / parity diffs = 0 (both sleeves)
- **Flow**: NSE and US parent median/P90/Max
- **Costs**: Median bps vs model (per sleeve)
- **Risk**: 20D/40D NW-Sharpe CI-lo, stress slice; capacity-shock results
- **FX**: Hedge ratio and P&L attribution line
- **Actions**: Any knobs changed (who/when/why)
- **Hashes**: Commit, data, WORM object IDs

---

## **Key Implementation Details**

### **NSE (Production Book)**
- **Status**: Keep phased ramp (currently 5% canary)
- **Methodology**: Champion v2.1 with guardrails
- **Performance**: 83% positive quarters, 1.85 Sharpe
- **Risk**: Controlled drawdowns (-8.4% max)

### **US (Canary Sleeve)**
- **Status**: 3-5% sleeve with same parity, guards, evidence pack
- **Methodology**: Track A calibration
- **Performance**: 75% positive quarters, 1.71 Sharpe
- **Risk**: Higher volatility (-20.3% max drawdown)

### **Track B (Challenger)**
- **Status**: Stays challenger until live data justifies it
- **Issue**: Overfitting (Train 2.03 → OOS 0.78)
- **Future**: Purged walk-forward + SPA/DSR rechecks

---

## **Operational Benefits**

### **Diversification Without Risk**
- **NSE**: Core stability and consistency
- **US**: Growth potential with controlled risk
- **Combined**: Better risk-adjusted returns

### **Boringly Safe Launch Profile**
- **NSE**: Proven production methodology
- **US**: Tightly-guarded canary approach
- **Monitoring**: Comprehensive daily guards

### **Scalable Framework**
- **Capital Allocation**: Flexible options based on risk tolerance
- **Promotion Logic**: Clear criteria for scaling
- **Reporting**: Single-page daily summary

---

## **Execution Checklist**

### **Immediate Actions**
- [ ] **Deploy NSE**: Continue existing phased ramp
- [ ] **Deploy US**: Start 3-5% canary sleeve
- [ ] **Monitor Gates**: Daily guard validation
- [ ] **Report**: Single-page daily summary

### **Ongoing Monitoring**
- [ ] **Integrity**: Recon, coverage, parity
- [ ] **Flow**: Parent order tails
- [ ] **Costs**: Median vs model
- [ ] **Risk**: NW-Sharpe CI-lo, stress slice
- [ ] **FX**: Hedge ratio and attribution

### **Promotion Criteria**
- [ ] **US Canary**: 10 consecutive green days + all gates
- [ ] **NSE Ramp**: Continue existing drumbeat
- [ ] **Track B**: Wait for live data justification

---

## **Bottom Line**

**NSE stays the core; US Track A runs as a tightly-guarded canary.**

This approach provides:
- ✅ **Diversification** without sacrificing stability
- ✅ **Growth potential** with controlled risk
- ✅ **Operational simplicity** with clear guardrails
- ✅ **Scalable framework** for future expansion

The multi-market deployment framework is **LOCKED IN** and ready for execution.

---

**Report Generated**: October 25, 2025  
**Status**: ✅ **LOCKED IN - Ready for Execution**  
**Framework**: Multi-Market Deployment (NSE + US)
