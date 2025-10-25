# 🚀 Champion v2.1 - T-0 Operational Bundle

## 🔧 **Three Final 60-Second Sanity Checks**

### **Clock & Drift**
- **NTP in sync** on all hosts; alarm if skew > 250 ms
- **Delay±1 SR sentinel** armed

### **Broker Guardrails**
- **Throttle/ratelimit** confirmed
- **Cancel-only heartbeat** passes on prod gateway
- **Parent-order cap=10** verified at venue

### **Kill/Rollback Drill Tokens**
- **Single hotkey or runbook alias** resolves to flatten → exits-only → rollback.sh → WORM
- **Incident IDs** time-stamped (IST) with commit & data hashes

---

## 📋 **T-0 Micro-Read (08:45–09:05 IST)**

### **Pre-Launch Checklist**
- **Run-sig match** (engine+config+container) → OK
- **Recon ≤ 1e-4, Coverage ≥ 95%** (if orders expected) → OK
- **Parent cap loaded ≤10, Boot session 1/3, Cost floor ≥5 bps** → OK

### **Launch Decision**
**If all green → flip LIVE 5% at 09:15**  
**If any red → stay paper, open incident, preserve inputs, push to WORM**

---

## 🚨 **First-Hour Guard Rails (Read-off at 09:14 IST)**

### **RUN_SIG MATCH** (engine, config, container, data) ✅
### **Recon ≤ 1e-4; Coverage ≥ 95%** (if orders) ✅
### **Boot session 1/3; parent cap ≤ 10; cost floor ≥ 5 bps** ✅

**If all green → flip LIVE @ 09:15 (5% canary)**  
**If any red → stay paper, open incident, preserve inputs, push to WORM**

---

## 📊 **Intraday Glance (Continuous)**

### **Integrity Monitoring**
- **Recon diff** (≤1e-4)
- **Coverage%** (≥95% if orders)
- **Delay±1 SR sentinel** (detect leakage)

### **Flow Monitoring**
- **Parent P50/P90/Max** (15-min coalesced)
- **Queue carryover** status
- **Participation** levels

### **Costs Monitoring**
- **Median vs model** comparison
- **Capacity shocks** (+15/+30 bps simulation)

### **Risk Monitoring**
- **Intraday DD** tracking
- **5D P&L trend** analysis

---

## 🚨 **RED (Halt Now)**
**Triggers:**
- recon > 1e-4
- coverage < 95% (with orders)
- parent Max > 10
- intraday DD < -2%
- 5D P&L < -80 bps
- CI-lo < 1.0
- capacity shock > 5%

**Action:** flatten → exits-only → incident log → WORM

---

## ⚠️ **YELLOW (De-risk)**
**Triggers:**
- costs median > 40 bps
- P90 orders trending up

**Action:** ε +20 bps, adv_cap_p95 −0.005, participation_max −0.02

**Stress flag → exits-only + tighter pmax**

---

## 📈 **EOD Must-Be-Green (Copy/Paste)**

### **Daily Gates**
- **Integrity:** recon ✓, coverage ✓ (≥95%), policy-path diffs = 0
- **Flow:** parent median/P90/Max ≤ 3 / 6 / 10
- **Costs:** median ≤ 40 bps (floor enforced)
- **Risk:** NW-Sharpe CI-lo (20D/40D) ≥ 1.0; stress slice ≥ 0.3
- **Evidence:** hashes + guard hits/actions → WORM

---

## 📝 **60-Second Daily Evidence Note (Paste Template)**

```
Integrity: recon ✓, coverage ✓ (≥95%), policy-path diffs 0
Flow: parent median/P90/Max = x / y / z (≤3/≤6/≤10)
Costs: median xbps (≤40), floor enforced
Risk: NW-Sharpe CI-lo (20D/40D) = a / b (≥1.0), stress slice c (≥0.3)
Actions: any knobs changed? none|details
Hashes: commit …, data …, WORM obj …
```

---

## 📢 **One-Liner Status Note (Stakeholders)**

**Day 1 canary live at 5%. Integrity guards green (recon ≤1e-4, coverage ≥95%), order tails within 3/6/10, costs ≤40 bps, parity proofs clean. Evidence pack archived to WORM (commit …, data …, object …). No incidents; no knobs changed.**

---

**Stay at 5% for 40–60 trading days**

**Promote to 10–20% only if:**
- Last 10 trading days are fully green on all gates
- Orders/costs/integrity/stress all PASS
- No incidents or policy-path diffs

---

## 🔧 **Quick Reference Commands**

### **T-0 Micro-Check**
```bash
python scripts/monday_t0_micro_check.py
```

### **Rollback (Emergency)**
```bash
./scripts/rollback.sh
```

### **Evidence Push**
```bash
./scripts/worm_push.sh
```

### **Daily Report**
```bash
python scripts/weekly_performance_report.py --daily
```

---

## 📞 **Emergency Contacts**

**RED Alert:** Immediate flatten → exits-only → incident log → WORM  
**YELLOW Alert:** De-risk with approved knobs  
**GREEN Status:** Continue monitoring, ship evidence EOD  

---

**Status:** ✅ **READY FOR MONDAY LAUNCH**  
**Allocation:** 5% canary  
**Duration:** 40-60 trading days  
**Guards:** Ultra-conservative active  

*Commit 1ff20eb · Data hash 1d55c8… · WORM obj <id>*
