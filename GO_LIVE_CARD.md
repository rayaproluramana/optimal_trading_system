# 🚀 GUARDRAIL TRADING SYSTEM - GO LIVE CARD

## **SELF-PROTECTING, AUDIT-READY TRADING APPLIANCE**

---

## **📅 DAY-0 RUN (5 MINUTES)**

### **1. Start Loop**
```bash
python scripts/day0_week1_monitoring.py
```
**Confirms:**
- ✅ Hash `GUARDRAIL_V2_20251022_CALIBRATED`
- ✅ Data freshness and coverage
- ✅ Guardrail state and trends

### **2. Generate Watchlist & Snapshot**
```bash
python scripts/run_operations.py daily
```
**System will refuse if hash mismatch (unless `--allow-drift`)**

### **3. Quick Eyeball (3 Files)**

**`results/guardrail_decision_*.json`**
- ✅ `decision` in `{CONTINUE, MONITOR}`
- ✅ `slo_ok: {edge: true, risk: true, cost: true, flow: true, health: true}`

**`results/next_day_candidates.csv`**
- ✅ 3–9 names
- ✅ No gap > 0.6×ATR

**`results/daily_kpis.json`**
- ✅ `ir_20d ≥ 0`
- ✅ `realized_vol ∈ [0.09, 0.17]`
- ✅ `gross ≤ 1.0`
- ✅ `offside_ok: true`

---

## **📊 WHAT "GOOD" LOOKS LIKE (FIRST 10 DAYS)**

### **Guardrail Mix**
- **CONTINUE**: 30–60%
- **MONITOR**: 30–50%
- **PAUSE**: 10–15%

### **Flow Metrics**
- **Candidates**: 5–9/day
- **Pass-rate**: 5–15% (≥10% on risk-on days)

### **Risk/Cost**
- **Realized vol**: 10–15% (~0.13 target)
- **Cost bps**: Within ±25% baseline

---

## **🚨 IF A TRIPWIRE FIRES**

### **MONITOR (Single YELLOW)**
- ✅ **Action**: Accept; keep trading
- ✅ **Example**: Vol slightly out of band

### **MONITOR (Flow <3)**
- ✅ **Action**: Adaptive volume ON (already auto-nudged) + candidate fallback
- ✅ **System**: Automatically enables flow nudge

### **PAUSE (≥2 REDs)**
- ✅ **Action**: Run diagnostics bundle
- ✅ **Resume**: Only when `slo_ok.{edge,risk,flow}` are back to `true`

### **Emergency Override**
- ✅ **Allowed**: But always include reason
- ✅ **Audit**: JSON is written with override reason
- ✅ **Usage**: `--allow-drift` with reason string

---

## **🌙 END-OF-DAY (2 MINUTES)**

### **1. EOD Checklist**
```bash
python scripts/daily_eod_checklist.py
```

### **2. Review Trends**
- ✅ Skim `results/guardrail_reasons.csv` (new RED categories?)
- ✅ Confirm retention archived today's artifacts

---

## **🔒 CHANGE-CONTROL (FROZEN)**

### **Policy Lock**
- **Hash**: `GUARDRAIL_V2_20251022_CALIBRATED`
- **Protection**: Refuse runs on hash drift unless `--allow-drift`
- **Audit**: Reason logged for any overrides

### **Retention Policy**
- **Hot**: 90 days (compressed)
- **Cold**: 1 year (archived)
- **Status**: Already automated

---

## **🛡️ SYSTEM CAPABILITIES**

### **Self-Protection**
- ✅ Hash validation prevents unauthorized changes
- ✅ Automatic flow nudges for low candidates
- ✅ Gap nuke prevents chasing >0.6×ATR
- ✅ Breadth-aware scaling in risk-off states

### **Audit-Ready**
- ✅ Complete decision trail in JSON
- ✅ Daily reason counters in CSV
- ✅ SLO snapshots for quick eyeballing
- ✅ Manual override logging with reasons

### **Production-Hardened**
- ✅ Fire drill tested (MONITOR and PAUSE)
- ✅ Retention and archiving automated
- ✅ Trend analysis with drift detection
- ✅ Emergency override capability

---

## **📋 QUICK REFERENCE**

### **Files to Watch**
- `results/guardrail_decision_*.json` - Latest decision
- `results/next_day_candidates.csv` - Today's watchlist
- `results/daily_kpis.json` - Performance metrics
- `results/guardrail_reasons.csv` - Trend analysis

### **Success Indicators**
- **CONTINUE**: ≤1 YELLOW warning
- **MONITOR**: >1 YELLOW warnings
- **PAUSE**: ≥2 RED failures (with debounce)

### **Emergency Procedures**
- **Override**: `--allow-drift` with reason
- **Diagnostics**: Run bundle on PAUSE
- **Flow Issues**: Auto-nudge already active

---

## **🎯 TOMORROW WILL BE BORING (IN THE BEST WAY)**

**The system is now:**
- ✅ **Autonomous** - Runs without intervention
- ✅ **Self-protecting** - Guards against common failures
- ✅ **Audit-ready** - Complete trail for compliance
- ✅ **Production-hardened** - Tested and verified

**Ready for Day-0 production deployment!** 🚀

---

*Last Updated: 2025-10-22*  
*System Version: GUARDRAIL_V2_20251022_CALIBRATED*  
*Status: PRODUCTION READY* ✅


