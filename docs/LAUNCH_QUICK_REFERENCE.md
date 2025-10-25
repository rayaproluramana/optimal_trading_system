# Champion v2.1 Launch Quick Reference Card
**Mon, 27 Oct 2025 (NSE, Asia/Kolkata)**

## 🕘 **T-0 Timeline**

**08:45–09:05**: Pre-open prep
- [ ] Broker heartbeat + order ack test (cancel-only)
- [ ] Engine↔CSV recon ≤ 1e-4; coverage ≥ 95% if orders expected
- [ ] Parent hard cap loaded (≤ 10); boot regime = session 1/3
- [ ] Fees/slippage non-zero (≥ 5 bps floor)

**09:15–09:30**: Market open
- [ ] Proceed live (5%) with parent cap and boot regime
- [ ] Optional: Shadow for first 15–30 min, flip live once recon & coverage green

## 📊 **Intraday Watch**

**Integrity**: recon diff, coverage%, delay±1 SR sentinel
**Flow**: parent orders P50/P90/Max (15-min coalesced), participation, queue carryover
**Costs**: realized vs model; capacity-shock sim (+15/+30 bps)
**Risk**: intraday DD, 5D P&L trend

## 🚨 **RED = HALT NOW**

Recon > 1e-4, Coverage < 95% (with orders), Parent Max > 10, Intraday DD < −2%, 5D P&L < −80 bps, CI-lo < 1.0, Capacity-shock loss > 5%

**Action**: flatten → exits-only → open incident log → preserve inputs (hashes)

## ⚠️ **YELLOW = DE-RISK**

Costs median > 40 bps or P90 orders rising → ε +20 bps, ADV cap −0.005, participation_max −0.02
Stress flag → exits-only + tighter pmax

## 📋 **EOD Checklist**

- [ ] Recon ≤ 1e-4; Coverage ≥ 95% (if orders>0)
- [ ] Orders tails: median ≤ 3, P90 ≤ 6, Max ≤ 10
- [ ] Costs median ≤ 40 bps
- [ ] Rolling NW-Sharpe (20/40/60D) with CI-lo ≥ 1.0; stress slice ≥ 0.3
- [ ] Ship evidence pack (KPIs, hashes, guard hits/actions) to WORM

## 📈 **Promotion Drumbeat**

Stay at 5% for 40–60 trading days
Promote to 10–20% only if last 10 trading days fully green on all gates

## ⚠️ **Two Final Nudges**

Report Newey–West Sharpe externally (not classical)
Keep reconciliation and coverage asserts as permanent runtime tripwires—they're your moat

---

**Launch Authorization**: ✅ APPROVED
**Deployment Date**: Mon, 27 Oct 2025 (IST)
**Allocation**: 5% canary, ultra-conservative guardrails

*Quick Reference Card - October 24, 2025*

