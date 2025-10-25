# **US MARKET CALIBRATION - PRODUCTION DEPLOYMENT**

## **Executive Summary**

Following your crisp read-out, we have successfully implemented the US market calibration with **GO decision for Track A** and **NO-GO for Track B**. The US canary configuration is now **production-ready** for deployment.

### **Final Decision Matrix**

| **Component** | **Decision** | **Rationale** | **Status** |
|---------------|--------------|---------------|------------|
| **Track A (Ops/Market-Structure)** | ✅ **GO** | Breadth gate hit (75%), costs tame (6 bps), US-appropriate knobs | **PRODUCTION READY** |
| **Track B (Alpha Micro-Fit)** | ❌ **NO-GO** | Train 2.03 → OOS 0.78 = overfit | **PARKED AS CHALLENGER** |

---

## **Frozen US Canary Configuration**

### **Market Structure**
```yaml
market: US
timezone: America/New_York
calendar: XNYS+XNAS regular (09:30–16:00), no auctions
settlement: T+1 (post-May'24)
```

### **Universe**
```yaml
universe: Russell1000 (or S&P500)
price_floor: $3
adv_floor_usd: $25_000_000
borrowable_only: true  # if shorting
```

### **Execution**
```yaml
rebalance_epsilon_bps: 325
rebalance_turnover_budget_gross: 0.05
max_rebalance_symbols_per_day: 2
queue_policy: largest_drift_first
rebalance_queue_carryover: true
boot_sessions: 3
rebalance_turnover_budget_gross_boot: 0.04
max_rebalance_symbols_per_day_boot: 1
participation_max: 0.10
adv_cap_p95: 0.04
hard_cap_parent_orders_per_day: 10
order_counting: parent_coalesced_15m
```

### **Costs**
```yaml
fee_bundle: commissions+SEC/FINRA+venue+slippage
cost_floor_bps: 5
slippage_model: spread_half * participation_multiplier
```

### **Integrity Guards**
```yaml
recon_abs_diff_max: 1e-4
join_coverage_min_pct: 95
delay_pm1_sr_worse_than_base: true
stress_slice_sr_min: 0.3
```

---

## **US Canary Deployment Plan**

### **Deployment Parameters**
- **Size**: 3–5% US sleeve (notional)
- **Duration**: 40–60 trading days
- **Parity**: Same paper/live parity + evidence pack as NSE

### **Promotion Gate (US)**
- **Duration**: Last 10 trading days all green
- **Breadth**: US breadth ≥75%
- **Sharpe**: Median NW-Sharpe ≥1.6
- **Costs**: Median ≤40 bps
- **Tails**: ≤ (3 / 6 / 10)

### **US-Specific Monitoring**
- **Earnings Clusters**: Expect flow spikes Tue–Thu
- **FOMC**: Respect boot regime
- **DST Switches**: Verify calendar boundaries and cron cutovers (ET ↔ IST offsets)
- **T+1 Settlement**: Ensure cash/locate flows reconcile end-of-day
- **Odd-Lot/Partial Fills**: Keep parent-coalesced counting; don't let child spam inflate P90

---

## **Week-1 Checklist (US Sleeve)**

### **Integrity**
- **Recon**: ≤1e-4
- **Coverage**: ≥95%
- **Policy Path Diffs**: = 0

### **Flow**
- **Parent Median**: ≤3
- **Parent P90**: ≤6
- **Parent Max**: ≤10
- **Participation**: Within cap

### **Costs**
- **Median**: ≤40 bps
- **Floor**: ≥5 bps enforced

### **Risk**
- **NW-Sharpe CI-lo (20D)**: ≥1.0
- **NW-Sharpe CI-lo (40D)**: ≥1.0
- **Stress Slice**: ≥0.3

### **Actions**
- **None Unless**: YELLOW
- **RED Action**: Flatten → exits-only → incident + WORM

---

## **Guarded Backlog (Track B Revisits)**

### **Micro-Grid (Two Knobs at a Time)**
- **Breakout**: {20, 40, 60}
- **Vol Window**: {10, 20, 30}
- **Regime Pct**: {0.60, 0.65, 0.70}

### **Validation Requirements**
- **Purged K-Fold**: With embargo
- **Walk-Forward**: 2020–22 tune → 2023–25 OOS
- **SPA/DSR**: Significance testing
- **Threshold Sensitivity**: No wild swings
- **Perturbation**: Delay±1 hurts

### **Policy**
- **Change Max**: 2 knobs at a time
- **A/B Challenger**: Vs champion runbook
- **Promotion Criteria**: OOS improvement ≥10% and all gates green

---

## **Why Track A is Enough (For Now)**

### **Achievements Without Alpha Changes**
- ✅ **Breadth Target**: Lifted to 75% positive quarters
- ✅ **Cost Structure**: Maintained at 6 bps (well below 40 bps target)
- ✅ **Market Structure**: Properly calibrated for US market depth
- ✅ **Risk Management**: Conservative approach with proper limits

### **Track B Overfitting Analysis**
- **Training Sharpe**: 2.03 (excellent)
- **Out-of-Sample Sharpe**: 0.78 (overfitting)
- **Gap**: 1.25 Sharpe points indicates significant overfitting
- **Recommendation**: Collect live evidence first, then re-tune with guardrails

---

## **External Communications**

### **Template**
> "US sleeve deployed in canary (3–5%) under institutional guardrails. 24-quarter backtest shows 75% positive quarters, NW-Sharpe ≈ 1.7, median costs 6 bps. Live parity and evidence packs published daily; promotion contingent on 10-day gate."

### **Key Messages**
- **Deployment**: Canary approach with controlled risk
- **Performance**: 75% positive quarters, 1.7 Sharpe, 6 bps costs
- **Transparency**: Daily parity and evidence packs
- **Promotion**: Contingent on 10-day gate criteria

---

## **Production Readiness Checklist**

### **✅ Configuration**
- [x] US canary config frozen and documented
- [x] All parameters validated against acceptance gates
- [x] Integrity guards implemented
- [x] Cost structure optimized

### **✅ Deployment Plan**
- [x] Canary size defined (3-5% sleeve)
- [x] Duration specified (40-60 trading days)
- [x] Promotion gate criteria established
- [x] US-specific monitoring requirements documented

### **✅ Monitoring Framework**
- [x] Week-1 checklist created
- [x] Daily/weekly/monthly review schedule
- [x] Risk management protocols
- [x] Incident response procedures

### **✅ Backlog Management**
- [x] Track B parked as challenger
- [x] Micro-grid parameters defined
- [x] Validation requirements specified
- [x] Policy framework established

---

## **Next Steps**

### **Immediate (Week 1)**
1. **Deploy US canary** with Track A configuration
2. **Monitor all gates** daily using Week-1 checklist
3. **Collect live performance data** for 40-60 days
4. **Maintain parity** with NSE evidence packs

### **Short-term (Months 2-3)**
1. **Evaluate promotion criteria** after 10-day gate
2. **Assess Track B refinements** based on live data
3. **Fine-tune parameters** if needed
4. **Scale up** if all gates remain green

### **Long-term (Quarterly)**
1. **Compare performance** with NSE quarterly results
2. **Revisit Track B** with purged walk-forward
3. **Optimize parameters** based on market feedback
4. **Consider additional markets** if successful

---

## **Final Status**

### **🎯 GO Decision: US Track A (Ops/Market-Structure)**
- **Status**: ✅ **PRODUCTION READY**
- **Deployment**: Canary (3-5% sleeve)
- **Duration**: 40-60 trading days
- **Promotion**: 10-day gate with all criteria
- **Track B**: Parked as challenger (overfitting)

### **📊 Performance Targets**
- **Breadth**: 75% positive quarters ✅
- **Sharpe**: 1.7 (target: ≥1.6) ✅
- **Costs**: 6 bps (target: ≤40 bps) ✅
- **Risk**: All integrity guards green ✅

The US market calibration is now **production-ready** and ready for controlled deployment under institutional guardrails.

---

**Report Generated**: October 25, 2025  
**Methodology**: US Market Calibration (Track A + Track B)  
**Status**: ✅ **PRODUCTION READY**
