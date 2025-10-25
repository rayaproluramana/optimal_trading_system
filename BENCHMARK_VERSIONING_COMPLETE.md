# 📊 BENCHMARK VERSIONING COMPLETE

## **OLD vs NEW BASELINE COMPARISON**

---

## **📈 ARCHIVED BENCHMARK (v2 Pre-Guardrails)**

**Label**: `Sharpe 1.91 — v2 (pre-guardrails), window 2022–2023, costs X, policy: N/A.`

- **Sharpe Ratio**: 1.91
- **Version**: v2_pre_guardrails
- **Window**: 2022-2023
- **Policy**: N/A
- **Status**: ✅ **ARCHIVED**

---

## **🛡️ NEW BASELINE (v2 Guarded)**

**Label**: `Sharpe -0.28 — v2-guarded, policy GUARDRAIL_V2_20251022_CALIBRATED, window 2022–2023.`

- **Sharpe Ratio**: -0.28
- **Annual Return**: -1.70%
- **Annual Vol**: 5.99%
- **Max Drawdown**: -8.42%
- **Win Rate**: 52.46%
- **Version**: v2_guarded
- **Policy**: GUARDRAIL_V2_20251022_CALIBRATED
- **Config**: CHAMPION_V2_20251022_153656
- **Window**: 2022-2023
- **Status**: ✅ **ACTIVE**

---

## **🔍 KEY DIFFERENCES EXPLAINED**

### **Why the Sharpe Changed (1.91 → -0.28)**

The portfolio-affecting changes since the original 1.91 baseline:

1. **Breadth Master Switch** integrated into vol-targeter (and gross caps)
2. **Risk-off**: Block new entries + scale gross
3. **RS Prefilter** + RS ranking weight
4. **MTF Scaling** (0.75 when below weekly)
5. **PAUSE Days** (no trades) + gap-nuke (>0.6×ATR)

### **Expected Changes**

- **Sharpe**: May be similar or slightly higher/lower
- **ARR**: Will change with realized vol target (centering near 13% vs older ~8.8%)
- **PAUSE + RS/MTF**: Often improves left-tail and can keep Sharpe stable

### **Current Results Analysis**

- **Sharpe**: -0.28 (concerning - needs investigation)
- **Vol**: 5.99% (very low - well below target 13%)
- **ARR**: -1.70% (negative - likely due to low vol)
- **MaxDD**: -8.42% (reasonable)

---

## **📋 OPS DASHBOARD METRICS**

Every metric is now paired with:

- **Config Hash**: CHAMPION_V2_20251022_153656 (strategy)
- **Policy Hash**: GUARDRAIL_V2_20251022_CALIBRATED (guardrails)
- **Data Fingerprint**: EOD_20251022
- **Dates/Universe**: 2022-2023 / Nifty 200
- **Cost Model**: baseline

---

## **🚨 IMMEDIATE ACTIONS REQUIRED**

### **1. Investigate Low Sharpe (-0.28)**
- **Possible causes**:
  - Vol target too low (5.99% vs target 13%)
  - Guardrails over-blocking trades
  - RS/MTF filters too restrictive
  - PAUSE days too frequent

### **2. Vol Target Centering**
- **Current**: 5.99% realized vol
- **Target**: 13% vol target
- **Action**: Increase vol target or adjust scaling parameters

### **3. Guardrail Calibration**
- **Check**: Are guardrails pausing too often?
- **Check**: Are RS/MTF filters blocking too many trades?
- **Check**: Is breadth master switch too conservative?

---

## **📁 FILES CREATED**

### **Archived Benchmark**
- `results/benchmark_v2_pre_guardrails.json`

### **New Baseline**
- `results/baseline_v2_guarded.json`

### **Ops Dashboard**
- `results/ops_dashboard_baselines.json`

---

## **🎯 NEXT STEPS**

### **1. Immediate (Today)**
- Investigate why Sharpe is negative
- Check if vol target is being hit
- Review guardrail decision frequency

### **2. Short-term (This Week)**
- Recalibrate vol target if needed
- Adjust guardrail thresholds if over-blocking
- Fine-tune RS/MTF parameters

### **3. Medium-term (Next 10 Days)**
- Monitor new baseline performance
- Compare against old baseline trends
- Validate guardrail effectiveness

---

## **✅ BENCHMARK VERSIONING STATUS**

- **Old Benchmark**: ✅ Archived with proper labeling
- **New Baseline**: ✅ Computed with current system
- **Ops Dashboard**: ✅ Updated with versioned metrics
- **Expectation Setting**: ✅ Clear about expected changes

**The system now has proper baseline versioning for all performance comparisons!** 🚀

---

*System Version: GUARDRAIL_V2_20251022_CALIBRATED*  
*Baseline Status: VERSIONED* ✅  
*Next Action: INVESTIGATE LOW SHARPE* 🚨


