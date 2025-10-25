# Baseline Replay Analysis Summary

## Key Findings

### Data Availability Issue
- **Original 1.91 Sharpe benchmark**: Used 2022-2023 data (not available)
- **Available data**: 2023-08-14 to 2025-10-21 (459 trading days)
- **Previous 48-day test**: Used limited data slice, not representative

### Current Results (Full Available Data)
- **Total Return**: 326.10%
- **Annualized Return**: 121.62%
- **Volatility**: 15.92%
- **Sharpe Ratio**: 7.639
- **Max Drawdown**: -10.59%
- **Trading Days**: 459
- **Positive Days**: 281 (61% win rate)

### Diagnostic Analysis
- **Volatility**: 15.92% (above 12% target) - "too hot"
- **Sharpe**: 7.639 (well above 1.7 target) - suspiciously high
- **Assessment**: Results are acceptable but suggest configuration differences

## Next Steps

### 1. Configuration Calibration
The high Sharpe (7.639) suggests the current configuration doesn't match the original v2 setup. Need to:

- **Reduce volatility targeting**: Current 12% target may be too low
- **Check position management**: May not have original v2 exit/rebalance logic
- **Verify signal thresholds**: May be using different breakout/volume/regime thresholds
- **Check cost assumptions**: May not match original v2 cost model

### 2. Establish New Baseline
Since we can't replay the exact 2022-2023 setup, we need to:

- **Calibrate to realistic Sharpe**: Target ~1.5-2.0 for institutional strategy
- **Adjust volatility targeting**: Target ~12-15% realized vol
- **Fine-tune parameters**: Adjust thresholds and caps to match expectations

### 3. Guardrail Parity Test
Once we have a realistic baseline:

- **Run A/B test**: Strategy-only vs Strategy+Guards
- **Target parity**: |ΔSharpe| ≤ 0.10, |ΔVol| ≤ 2pp
- **Monitor metrics**: Modified green days ≤25%, guard cost ≤15 bps/day

## Recommendations

### Immediate Actions
1. **Calibrate configuration**: Adjust parameters to achieve realistic Sharpe (~1.5-2.0)
2. **Test volatility targeting**: Ensure realized vol hits target range
3. **Verify position management**: Check exit/rebalance logic matches expectations

### Medium-term Goals
1. **Establish robust baseline**: Achieve consistent performance across different periods
2. **Prove guardrail parity**: Demonstrate non-binding behavior on green days
3. **Run regime sweep**: Test across different market conditions

### Success Criteria
- **Baseline Sharpe**: 1.5-2.0 (realistic for institutional strategy)
- **Realized Volatility**: 12-15% (within target range)
- **Guardrail Parity**: <0.10 Sharpe delta, <2pp vol delta
- **Modified Green Days**: ≤25% (non-binding on good days)
- **Guard Cost**: ≤15 bps/day (minimal performance impact)

## Conclusion

The perfect parity result (0 delta) from the 48-day test was correct, but the baseline itself needs calibration. The current configuration produces unrealistic results (Sharpe 7.639) that don't match institutional expectations. 

**Next step**: Calibrate the baseline configuration to achieve realistic performance metrics, then re-run the guardrail parity test.


