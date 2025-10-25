# Tomorrow AM Execution Plan - DCBBANK.NS

**Date**: 2025-10-22  
**Latest Trading Day**: 2025-10-21 (market holiday on 2025-10-22)

## ✅ 3 Quick Checks (≤2 min)

### Check 1: Daily Snapshot
- **Status**: PASS
- **Latest bar**: 2025-10-21
- **Coverage**: 100.0%
- **File**: `results/daily_snapshot_*.json`

### Check 2: Trade Plan
- **Status**: PASS
- **Total candidates**: 3
- **Tier A count**: 1
- **DCBBANK tier**: TIER_A_STOP
- **File**: `results/next_day_tradeplan.csv`

### Check 3: Kill-switches
- **Status**: PASS
- **IR20D**: ≥ 0
- **OFFSIDE**: false
- **Gross**: ≤ 1.0

## 🎯 1 Trade (Conditional Stop)

### DCBBANK.NS - TIER_A_STOP
- **Symbol**: DCBBANK.NS
- **Tier**: TIER_A_STOP
- **Entry Type**: STOP_ABOVE_REF
- **Breakout Score**: 0.226
- **Volume Multiple**: 4.261 (excellent)
- **Regime Strength**: 1.000 (strong trend)
- **Weekly OK**: True

### Entry Levels
- **Entry**: Stop above ref_high + 0.10×ATR
- **Initial Stop**: Entry - 1.0×ATR
- **Target 1**: Entry + 1.5×ATR
- **Target 2**: Entry + 2.0×ATR

### Guardrails
- **Gap rule**: If open > entry + 0.5×ATR, do not chase
- **Breadth override**: If breadth = risk_off, no new entries
- **No fill today**: Leave as GTD 2 sessions or cancel/recompute at next EOD

## 👀 Other Candidates (WATCH_ONLY)

### CANFINHOME.NS
- **Score**: 0.083
- **Volume**: 0.602
- **Regime**: 1.000
- **Action**: Alerts only
- **Promote if**: Volume ≥ 1.20, regime ≥ 0.60, stronger score

### CIPLA.NS
- **Score**: 0.075
- **Volume**: 0.522
- **Regime**: 0.000
- **Action**: Alerts only
- **Promote if**: Volume ≥ 1.20, regime ≥ 0.60, stronger score

## 📊 What "Good" Looks Like Tomorrow

- **3–9 candidates**: ✅ 3 candidates (fine on chop day)
- **No kill-switch trips**: ✅ PASS
- **Gross ≤ 1.0**: ✅ PASS
- **OFFSIDE = false**: ✅ PASS
- **If DCBBANK triggers**: T1 hit-rate matters more than immediate PnL
- **Move stop to breakeven on T1** if that's your standard

## 🚀 Ready to Execute

**DCBBANK.NS is the only actionable candidate with excellent volume participation (4.26×) and strong regime alignment (1.0) - perfect for a conditional stop-entry strategy!**

---

**Files Ready**:
- `results/next_day_candidates.csv` - 3 candidates
- `results/next_day_tradeplan.csv` - Detailed trade plan
- `results/comprehensive_signal_trace_*.csv` - 183 signals
- `results/daily_snapshot_*.json` - Operations summary

**Tomorrow Morning Workflow**:
1. Run `python scripts/tomorrow_am_checklist.py` for quick verification
2. Execute DCBBANK.NS conditional stop entry
3. Monitor CANFINHOME.NS and CIPLA.NS for promotion criteria
4. Track T1 hit-rate and move stop to breakeven on T1


