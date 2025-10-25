# 🚀 MONDAY LAUNCH - QUICK REFERENCE CARD

## ⏰ **T-0 PROCEDURES (08:45-09:05 IST)**

### **1. Pre-Market Validation (60 seconds)**
```bash
./scripts/t0_gate.sh
```
**Expected Output:**
```
RUN_SIG: MATCH ✅
Recon ≤ 1e-4: ✅
Coverage ≥ 95%: ✅
Parent cap 10: ✅
Boot 3: ✅
Budgets 0.04/0.05: ✅
Cost floor ≥5 bps: ✅
Kill-switches ENABLED: ✅
Broker heartbeat: ✅
🎯 ALL SYSTEMS GO - READY TO FLIP LIVE (5%)
```

### **2. Launch Decision**
- **All Green** → Flip LIVE (5% capital)
- **Any Red** → Stay paper, fix, rerun preflight

---

## 🎯 **LAUNCH COMMANDS (09:15-09:30 IST)**

### **Option A: Direct Live Launch**
```bash
export RUN_MODE=live
python scripts/run_execution_fixed_patch_kit.py --config config/champion_v2_execution_fixed_patch_kit.yaml
```

### **Option B: Shadow → Live (Recommended)**
```bash
# Step 1: Shadow mode (15-30 minutes)
export RUN_MODE=paper
python scripts/run_execution_fixed_patch_kit.py --config config/champion_v2_execution_fixed_patch_kit.yaml

# Step 2: Switch to live
export RUN_MODE=live
python scripts/run_execution_fixed_patch_kit.py --config config/champion_v2_execution_fixed_patch_kit.yaml
```

---

## 📊 **MONITORING (09:30-15:30 IST)**

### **Real-Time Dashboard**
```bash
python scripts/observability_dashboard.py --config config/champion_v2_execution_fixed_patch_kit.yaml --mode server --port 8080
```
**Access:** http://localhost:8080

### **Continuous Parity Validation**
```bash
python scripts/parity_proofs_validator.py --config config/champion_v2_execution_fixed_patch_kit.yaml --mode continuous --duration 60
```

### **Hygiene Checks**
```bash
python scripts/hygiene_validator.py --config config/champion_v2_execution_fixed_patch_kit.yaml
```

---

## 🚨 **EMERGENCY RESPONSE**

### **RED Incident (Immediate Rollback)**
```bash
./scripts/rollback.sh "RED trigger - intraday DD < -2%"
```

### **YELLOW Incident (Apply Knobs)**
```bash
python scripts/ops_guardrails.py --config config/champion_v2_execution_fixed_patch_kit.yaml --mode live --metrics current_metrics.json
```

### **GREEN Incident (Normal Operations)**
Continue monitoring with dashboard and parity proofs.

---

## ✅ **SUCCESS CRITERIA**

### **Day 1 Targets**
- **Orders/Day:** ≤ 4 ✅
- **Costs:** ≤ 40 bps median ✅
- **Coverage:** ≥ 95% ✅
- **Reconciliation:** ≤ 1e-4 ✅
- **Parity:** Paper = Live ✅

### **Week 1 Targets**
- **Sharpe:** ≥ 1.2 (NW-adjusted)
- **Volatility:** 10-15% annualized
- **Hit Rate:** ≥ 50%
- **Max DD:** ≤ -5%
- **Orders Stability:** P90 ≤ 6 consistently

---

## 🔧 **KEY SCRIPTS**

| Script | Purpose | Usage |
|--------|---------|-------|
| `t0_gate.sh` | Pre-launch validation | `./scripts/t0_gate.sh` |
| `run_execution_fixed_patch_kit.py` | Main trading engine | `python scripts/run_execution_fixed_patch_kit.py` |
| `observability_dashboard.py` | Real-time monitoring | `python scripts/observability_dashboard.py` |
| `parity_proofs_validator.py` | Parity validation | `python scripts/parity_proofs_validator.py` |
| `rollback.sh` | Emergency rollback | `./scripts/rollback.sh` |

---

## 📞 **ESCALATION CONTACTS**

- **Technical Lead:** [Contact Info]
- **Operations Manager:** [Contact Info]
- **Risk Manager:** [Contact Info]
- **Emergency Hotline:** [Contact Info]

---

## 🎯 **MONDAY'S GOAL**

**Make Monday boring in the best way - smooth, predictable, and successful!**

**Champion v2.1 is production-ready with:**
- ✅ Bulletproof paper/live parity system
- ✅ Comprehensive hardening and monitoring
- ✅ Complete operational framework
- ✅ Emergency response procedures
- ✅ Real-time observability

**The system guarantees that paper trading mirrors live trading byte-for-byte, with multiple layers of protection, monitoring, and response mechanisms.**

---

**🚀 READY FOR MONDAY LAUNCH - ALL SYSTEMS GO! 🚀**

