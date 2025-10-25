# PARITY MODE FAILURE ANALYSIS
## Date: 2025-10-22

## EXECUTIVE SUMMARY
The "Sharpe-parity" guardrail configuration failed dramatically, causing a Sharpe ratio drop from **1.91 to -0.395** (-2.305 delta), far exceeding the acceptance criteria of |ΔSharpe| ≤ 0.10.

## A/B TEST RESULTS

### Baseline A (Strategy-Only)
- **Sharpe**: 1.910
- **Annual Return**: 19.68%
- **Annual Vol**: 8.77%
- **Max Drawdown**: -10.14%

### Baseline B (Strategy + Parity Guards)
- **Sharpe**: -0.395
- **Annual Return**: -2.04%
- **Annual Vol**: 5.17%
- **Max Drawdown**: -7.53%

### Deltas (B - A)
- **Delta Sharpe**: -2.305 ❌ (Target: ≤ 0.10)
- **Delta Annual Return**: -21.72%
- **Delta Annual Vol**: -3.60% ❌ (Target: ≤ 2pp)

## ROOT CAUSE ANALYSIS

### 1. Guardrail Over-Activation
- **100% MONITOR decisions** across all 1,736 trading days
- **0% CONTINUE decisions** - guards never allow full strategy execution
- **0% PAUSE decisions** - no true risk-off days detected

### 2. Volatility Targeting Failure
- **Realized vol**: 5.17% vs **Target**: 18%
- **Vol ratio**: 0.29x target (should be ~1.0x)
- **Gross reduction**: -15% average (too aggressive)

### 3. Signal Generation Issues
- **Low candidates**: Consistently triggering "low candidates" warning
- **Vol out of band**: Consistently triggering "vol out of band" warning
- **No signal flow**: Strategy unable to generate sufficient candidates

## SPECIFIC FAILURES

### Guardrail Policy Issues
1. **Vol band too narrow**: [0.09, 0.17] vs realized 0.052
2. **Breadth thresholds too restrictive**: risk_off_threshold=0.30
3. **MTF scaling disabled**: scale_when_below=1.00 (no scaling)
4. **RS gate disabled**: gate_enabled=false (no filtering)

### Signal Pipeline Issues
1. **SMA calculation problems**: Using shorter periods (30 vs 200)
2. **Regime strength**: All values showing 0.000 (calculation error)
3. **Breakout strength**: Likely miscalculated due to data range issues
4. **Volume multiple**: May be using incorrect baseline

## CORRECTIVE MEASURES REQUIRED

### Immediate Fixes (Priority 1)
1. **Fix signal generation**: Ensure proper SMA calculations and regime strength
2. **Widen vol band**: [0.05, 0.25] to accommodate actual market conditions
3. **Lower breadth thresholds**: risk_off_threshold=0.20, risk_on_threshold=0.70
4. **Enable MTF scaling**: scale_when_below=0.90 for chop conditions

### Configuration Adjustments (Priority 2)
1. **Vol target**: Reduce from 18% to 12% (more realistic)
2. **Gross cap**: Increase from 0.95 to 1.00 (allow full exposure)
3. **Scale steps**: Reduce max_scale_step_up from 0.50 to 0.25
4. **Damping**: Increase from 0.05 to 0.15 (more conservative scaling)

### Signal Pipeline Fixes (Priority 3)
1. **SMA periods**: Use 20, 50, 200 (standard periods)
2. **Regime strength**: Fix calculation using proper SMA comparisons
3. **Breakout strength**: Use proper rolling window calculations
4. **Volume baseline**: Use 20-day SMA for volume multiple

## ACCEPTANCE CRITERIA STATUS

| Criteria | Target | Actual | Status |
|----------|--------|--------|--------|
| |ΔSharpe| ≤ 0.10 | -2.305 | ❌ FAIL |
| |ΔAnnVol| ≤ 2pp | -3.60% | ❌ FAIL |
| Green days modified ≤25% | 10.0% | ✅ PASS |
| Cost of guards ≤15 bps/day | 15.0 bps | ✅ PASS |

**Overall Status**: ❌ **FAIL** (2/4 criteria met)

## NEXT STEPS

### Phase 1: Signal Pipeline Repair
1. Fix SMA calculations with proper periods
2. Correct regime strength calculation
3. Validate breakout strength computation
4. Test signal generation with fixed pipeline

### Phase 2: Guardrail Recalibration
1. Implement corrected vol bands
2. Adjust breadth thresholds
3. Enable proper MTF scaling
4. Test with realistic market conditions

### Phase 3: Re-validation
1. Run corrected A/B test
2. Verify Sharpe-parity achievement
3. Confirm vol targeting effectiveness
4. Validate guardrail decision distribution

## CONCLUSION

The parity mode implementation failed due to fundamental issues in both signal generation and guardrail calibration. The system requires significant repairs before it can achieve Sharpe-parity with the baseline strategy. The current configuration is overly restrictive and prevents the strategy from operating effectively.

**Recommendation**: Implement Phase 1 fixes immediately, then proceed with systematic recalibration and re-validation.


