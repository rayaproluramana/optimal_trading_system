# 60-Second AM Checklist
# =====================
# Copy-paste morning card for daily operations

## Run Daily Ops (includes preflight):
```bash
python scripts/run_operations.py daily
```

## Run KPIs / Kill-switches:
```bash
python scripts/daily_monitoring.py
```

## (Optional) A/B Status:
```bash
python scripts/run_paper_ab_trading.py status
```

---

## What to Open (and what "good" looks like)

### `results/heartbeat_*.json`
- **status**: "GREEN"
- **latest_date** == today
- **candidates** >= 5

### `results/next_day_candidates.csv`
- **5–9 rows**
- Each with:
  - **score** >= 0.40
  - **volume_multiple** >= 1.20
  - **regime_strength** >= 0.60

### `results/daily_kpis.json`
- **candidates**: 5–9
- **pass_rate**: 5–15 (>=10 on trend days)
- **ir_20d** >= 0
- **realized_vol**: 10–15%
- **cost_bps**: within ±25 of baseline
- **gross** <= 1.0, **offside_ok**: true

---

## Hard-stop Rules (auto-abort)

### Stale Data
- **latest EOD != today** → stop
- **Action**: re-run ingest at EOD+10m, rerun ops

### Coverage Issues
- **Coverage < 95%**, missing TA, or NaNs on passers → stop
- **Action**: fix feed, rerun

### Safety Breaches
- **OFFSIDE**, **gross > 1.0** → stop
- **Action**: investigate alignment or caps

---

## Quick Fixes (keep edge, don't touch core rules)

### Low Candidates (<=2 for 2+ days)
- **Fix**: adaptive volume gate ON (q=0.60, floor=1.10)
- **Action**: candidate fallback active

### Costs Drifting (+25–50 bps)
- **Fix**: raise rebalance_epsilon 40→50 bps
- **Action**: check ADV participation

### Realized Vol > 15%
- **Fix**: tighten max_scale_step, add damping

### IR20D < 0 for 3 checks
- **Action**: kill-switch
- **Action**: run diagnostics bundle (trace, rejects vs passed, deciles) for last 5 days

---

## ARR Sanity (so expectations are aligned)

### Baseline
- **Sharpe** ~1.91 × **vol** ~8.8% ≈ **~16.8% ARR**

### Optimized Target
- **Sharpe** ~1.91 × **vol** ~13% ≈ **~24–25% ARR**
- *(vol targeting already centered; monitor realized vol to stay in the 10–15% lane)*

---

## Success Criteria for the 20-Day Validation

### Flow
- **5–9 candidates/day**
- **pass-rate 5–15%** (>=10% on trend days)

### Edge
- **IR20D >= 0**
- **passed > rejected** on 1/3/5/7D

### Risk
- **realized vol 10–15%**
- **rolling MaxDD > -20%**

### Cost
- **within ±25 bps** of baseline
- **stable turnover**

### Safety
- **0 invariant breaches**
- **0 kill-switch trips**

---

## Quick Commands Reference

```bash
# Complete daily run
python scripts/tomorrow_runbook.py --config config/champion_v2_flow_fixed_20251022_161117.yaml

# Preflight only
python scripts/preflight_checks.py --data-path data/eod_prices.parquet

# Data freshness check
python scripts/data_freshness_helper.py data/eod_prices.parquet

# Flow triage (if issues)
python scripts/flow_triage.py

# Quick adjustments (if needed)
python scripts/quick_adjustments.py --config config/champion_v2_flow_fixed_20251022_161117.yaml --avg-candidates 2.0
```

---

## Status Indicators

### GREEN
- All metrics in target ranges
- No hard stops triggered
- Flow healthy (5-9 candidates)

### YELLOW
- Minor deviations from targets
- Monitor closely
- Consider quick fixes

### RED
- Hard stops triggered
- Major metric breaches
- Immediate action required

---

*Generated: 2025-10-22*
*Config: champion_v2_flow_fixed_20251022_161117.yaml*
*Expected: 5-9 candidates/day, all metrics green*


