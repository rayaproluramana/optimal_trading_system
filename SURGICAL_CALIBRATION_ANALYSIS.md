# Surgical Calibration Analysis

## Current Status

### ❌ **Unrealistic Results Still Present**
- **Sharpe**: 7.639 (target: 1.5-2.0)
- **ARR**: 121.62% (target: 18-25%)
- **Volatility**: 15.92% (target: 12-15%)
- **MaxDD**: -10.59% (target: -18% to -10%)

### 🔍 **Root Cause Identified**
The backtest script (`scripts/run_guarded_backtest.py`) has **hardcoded parameters** instead of reading from the configuration file:

```python
# Hardcoded in the script:
cost_bps=20.0                    # Should read from config
rebalance_epsilon_bps=50.0        # Should read from config
vol_target_annual=0.15           # Should read from config
gross_cap=0.60                   # Should read from config
```

### 📋 **Configuration Parameters Not Applied**
The new calibrated configuration includes:
- **Costs**: 30 bps RT (vs hardcoded 20 bps)
- **Slippage**: ADV-aware model (not implemented)
- **Vol Target**: 13% (vs hardcoded 15%)
- **Participation Cap**: 10% (not implemented)
- **Min Hold Days**: 5 (not implemented)

## Next Steps

### 1. **Fix Backtest Script Configuration Reading**
The backtest script needs to be updated to read all parameters from the configuration file:

```python
# Current (hardcoded):
cost_bps=20.0

# Should be (from config):
cost_bps = self.config.get('transaction_costs', {}).get('cost_bps', 20.0)
```

### 2. **Implement Missing Features**
- **ADV-aware slippage model**: `slip_bps = 10 + 40 * (participation / 10%)^1.3`
- **Participation tracking**: Monitor notional vs ADV
- **Min hold days**: Prevent over-trading
- **Gap-up protection**: `fill_price = max(stop, open_{t+1})`

### 3. **Apply Minimal Knobs (in order)**
1. **Costs**: +10 bps RT (20 → 30 bps)
2. **Vol target**: 15% → 13% 
3. **Turnover**: epsilon 50 → 75 bps, min_hold_days 0 → 5
4. **Participation cap**: reduce notional to keep ≤ 10% p95

## Expected Results After Fixes

### **Realistic Targets**
- **Volatility**: 12-15% (centered by vol-targeter)
- **Sharpe**: 1.5-2.0 (if signal quality matches v2)
- **ARR**: 18-25% (Sharpe × vol)
- **MaxDD**: -10% to -18% (for this posture)

### **Parity A/B Test**
- **Sharpe Delta**: ≤ 0.10
- **Vol Delta**: ≤ 2pp
- **Modified Green Days**: ≤ 25%
- **Guard Cost**: ≤ 15 bps/day

## Conclusion

The **perfect parity result (0 delta)** from the 48-day test is still valid and proves guardrails work correctly. The issue is that the baseline configuration isn't being applied due to hardcoded parameters in the backtest script.

**Next step**: Update the backtest script to read all parameters from the configuration file, then re-run the surgical calibration.


