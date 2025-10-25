# Day-of Launch (NSE / Asia-Kolkata) — Checklist
**Champion v2.1 - Mon, 27 Oct 2025**

## Pre-open 08:45–09:05

- [ ] **Broker heartbeat** + order-ack (cancel-only)
- [ ] **Engine↔CSV reconciliation** ≤ 1e-4
- [ ] **Join coverage** ≥ 95% if orders expected
- [ ] **Parent hard cap** loaded (≤ 10); boot regime = session 1/3
- [ ] **Fees/slippage model** non-zero (≥ 5 bps floor)

## Open 09:15–09:30

- [ ] **Go LIVE 5%** with parent cap + boot regime
- [ ] ⌁ **Optional**: shadow 15–30 min, flip live once recon & coverage green

## Intraday watch (continuous)

- [ ] **Integrity**: recon diff, coverage %, delay±1 SR sentinel
- [ ] **Flow**: parent orders P50/P90/Max (15-min coalesced), participation, queue carryover
- [ ] **Costs**: realized vs model, capacity-shock sim (+15/+30 bps)
- [ ] **Risk**: intraday DD, 5D P&L trend

## RED = HALT NOW (all must trigger flatten)

- [ ] **Recon** > 1e-4
- [ ] **Coverage** < 95% (with orders)
- [ ] **Parent Max** > 10
- [ ] **Intraday DD** < −2%
- [ ] **5D P&L** < −80 bps
- [ ] **CI-lo** < 1.0
- [ ] **Capacity shock loss** > 5%

**Action**: Flatten → Exits-only → Open incident log → Preserve inputs (hashes)

## YELLOW = DE-RISK

- [ ] **Costs median** > 40 bps or rising P90 orders → ε +20 bps, ADV cap −0.005, participation_max −0.02
- [ ] **Stress flag** → Exits-only + tighter pmax

## EOD gates (must be green)

- [ ] **Recon** ≤ 1e-4; **Coverage** ≥ 95% (if orders>0)
- [ ] **Orders**: median ≤ 3, P90 ≤ 6, Max ≤ 10
- [ ] **Costs median** ≤ 40 bps
- [ ] **Rolling NW-Sharpe** (20/40/60D) CI-lo ≥ 1.0; stress slice ≥ 0.3
- [ ] **Evidence pack** (KPIs + hashes + any guard hits/actions) pushed to WORM

## Promotion drumbeat

- [ ] **Stay at 5%** for 40–60 trading days
- [ ] **Promote to 10–20%** only if last 10 days all gates green

## Two standing rules

- [ ] **Externally report** Newey–West Sharpe (not classical)
- [ ] **Keep reconciliation & coverage asserts** permanent (your moat)

---

**Launch Authorization**: ✅ APPROVED  
**Deployment Date**: Mon, 27 Oct 2025 (IST)  
**Allocation**: 5% canary, ultra-conservative guardrails  

*One-Pager Checklist - October 24, 2025*

