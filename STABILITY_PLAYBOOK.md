# 3-5 Day Stability Playbook
# =========================
# No-ML, stability-only plan for the next few days

## Morning Routine (EOD+10 min)

### 1. Run Daily Operations
```bash
python scripts/run_operations.py daily
```

### 2. Check Artifacts
**Essential files to review:**
- `results/daily_kpis.json` - Key performance indicators
- `results/next_day_candidates.csv` - Tomorrow's candidates
- `results/heartbeat_*.json` - System status

**Quick artifact check:**
```bash
# Check latest heartbeat
ls -la results/heartbeat_*.json | tail -1

# Check candidate count
wc -l results/next_day_candidates.csv

# Check daily KPIs
cat results/daily_kpis.json
```

## Evening Routine

### 1. EOD Checklist
```bash
python scripts/daily_eod_checklist.py
```

### 2. Optional Monitoring
```bash
python scripts/daily_monitoring.py
```

## What "Healthy" Looks Like (Targets)

### Flow Metrics
- **Candidates**: 5-9/day
- **Pass-rate**: 5-15% (≥10% on risk-on days)
- **Status**: PASS

### Edge Metrics
- **IR20D**: ≥ 0
- **Passed vs Rejected**: passed > rejected on 1/3/5/7D cohorts
- **Status**: PASS

### Risk Metrics
- **Realized Vol**: 10-15%
- **Rolling MaxDD**: > -20%
- **OFFSIDE**: false
- **Gross Leverage**: ≤ 1.0
- **Status**: PASS

### Cost Metrics
- **BPS**: within ±25% of baseline
- **Turnover**: stable (no sudden spikes)
- **Status**: PASS

### Health Metrics
- **Invariant Breaches**: 0
- **Config Hash**: matches
- **Breadth Scaling**: active
- **Status**: PASS

## Tripwires → Immediate Action

### Critical Tripwire: Candidates ≤2 for 2+ days
**Immediate Actions:**
1. **Keep adaptive volume gate ON** (60th percentile)
2. **Allow candidate fallback** (score ≥0.35, vol_mult ≥1.10, regime ≥0.55)
3. **Verify data freshness preflight** (latest EOD date == today)
4. **Check breadth state** (risk-on/chop/risk-off)

**Commands to run:**
```bash
# Check data freshness
python scripts/data_freshness_helper.py data/eod_prices.parquet

# Check breadth state
python scripts/validation_checks.py --config config/champion_v2_surgical_fixes.yaml

# Enable candidate fallback
python scripts/quick_adjustments.py --config config/champion_v2_surgical_fixes.yaml --avg-candidates 2.0
```

### Other Tripwires
- **IR20D < 0 for 3 checks**: Kill-switch → run diagnostics bundle
- **Cost overrun > +50%**: PAUSE → check ADV participation
- **Any invariant fail**: HARD PAUSE → investigate alignment or caps
- **Realized vol > 15%**: Tighten max_scale_step, add damping
- **OFFSIDE breach**: HARD PAUSE → check sector caps

## Daily Monitoring Commands

### Morning Health Check
```bash
# Complete morning routine
python scripts/tomorrow_runbook.py --config config/champion_v2_surgical_fixes.yaml

# Or step-by-step:
python scripts/preflight_checks.py --data-path data/eod_prices.parquet
python scripts/run_operations.py --config config/champion_v2_surgical_fixes.yaml
python scripts/daily_monitoring.py --config config/champion_v2_surgical_fixes.yaml
```

### Evening Health Check
```bash
# Complete evening routine
python scripts/daily_eod_checklist.py
python scripts/daily_monitoring.py --config config/champion_v2_surgical_fixes.yaml
```

### Quick Status Check
```bash
# Check system status
python scripts/validation_dashboard.py --config config/champion_v2_surgical_fixes.yaml

# Check strategic filters
python scripts/strategic_filters_working.py --config config/champion_v2_surgical_fixes.yaml
```

## Expected Results This Week

### Day 1-2: Stabilization
- **Candidates**: 4-8/day (vs 5-9 pre-filters)
- **Quality**: Higher (RS top-cohort concentration)
- **Risk**: Better managed (breadth master switch)

### Day 3-5: Optimization
- **Flow**: Stable 5-9 candidates/day
- **Edge**: Monotone improvement {all} < {RS} < {RS+MTF}
- **Risk**: Realized vol 10-15%, no kill-switches

### Success Criteria
- **No kill-switch trips** for 5 consecutive days
- **IR20D ≥ 0** for 5 consecutive days
- **Candidates ≥ 4** for 5 consecutive days
- **Realized vol 10-15%** for 5 consecutive days

## Emergency Procedures

### If System Goes RED
1. **STOP all trading** immediately
2. **Run diagnostics bundle**:
   ```bash
   python scripts/flow_triage.py
   python scripts/validation_checks.py --config config/champion_v2_surgical_fixes.yaml
   ```
3. **Check data freshness**:
   ```bash
   python scripts/data_freshness_helper.py data/eod_prices.parquet
   ```
4. **Review kill-switch logs** in `results/` directory

### If Candidates Drop to 0
1. **Check data timing** (EOD+10 min rule)
2. **Verify preflight checks** passed
3. **Enable candidate fallback**:
   ```bash
   python scripts/quick_adjustments.py --config config/champion_v2_surgical_fixes.yaml --avg-candidates 0.0
   ```
4. **Check breadth state** (risk-off may be blocking)

### If IR20D Goes Negative
1. **Check edge metrics** (passed vs rejected)
2. **Review signal quality** (score, volume, regime)
3. **Consider RS prefilter adjustment** (top_pct 0.20 → 0.25)
4. **Monitor for 3 consecutive days** before kill-switch

## Configuration Files

### Active Configuration
- **Primary**: `config/champion_v2_surgical_fixes.yaml`
- **Backup**: `config/champion_v2_institutional.yaml`
- **Legacy**: `config/champion_nifty50_v2_frozen.yaml`

### Key Parameters to Monitor
- **Breadth thresholds**: risk_on=0.55, risk_off=0.30
- **RS cohort**: top_pct=0.20, rank_weight_rs=0.30
- **MTF scaling**: scale_when_below=0.75, tolerance_atr=0.30
- **Vol targeting**: vol_target_annual=0.13, gross_cap=0.60

## Success Metrics Dashboard

### Daily Targets
- ✅ **Candidates**: 5-9/day
- ✅ **Pass-rate**: 5-15% (≥10% on risk-on days)
- ✅ **IR20D**: ≥ 0
- ✅ **Realized vol**: 10-15%
- ✅ **MaxDD**: > -20%
- ✅ **OFFSIDE**: false
- ✅ **Gross**: ≤ 1.0

### Weekly Targets
- ✅ **No kill-switches**: 5 consecutive days
- ✅ **Stable flow**: 5-9 candidates/day
- ✅ **Edge improvement**: Monotone {all} < {RS} < {RS+MTF}
- ✅ **Risk control**: Vol 10-15%, no breaches

---

*Generated: 2025-10-22*
*Config: champion_v2_surgical_fixes.yaml*
*Focus: Stability-only, no ML enhancements*
*Duration: 3-5 days*


