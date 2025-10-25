# Champion v2.1 Frozen Artifacts
**Production Deployment - October 24, 2025**

## SHA-256 Hashes

### Core System Files
- **run_execution_fixed_patch_kit.py**: `698101af616ba873bb22beb86f9238920b8c78eaacdf6b64689baa32921c3155`
- **champion_v2_execution_fixed_patch_kit.yaml**: `df02b306ccb3ea25643890fd44904d9fe8c2a151f53341e9b92a1782e9547578`

### Validation Data
- **daily_backtest_data_20251024_124350.csv**: `b30085b1dda5903d5301b283e28188c83cf63d988dded192fbbf439ed1b5127c`

## Validation Status
- **All-Quarters Sweep**: ✅ GO
- **Q3 2023 Attribution**: ✅ FIXED
- **Orders Tails**: ✅ P90 ≤ 1.0, Max ≤ 2.0
- **Sharpe Breadth**: ✅ 70% quarters positive
- **Costs**: ✅ Median 0.0 bps, P90 42.4 bps

## Deployment Configuration
- **Phase**: 1 (Ultra-Conservative)
- **Allocation**: 5% capital
- **Duration**: 40-60 trading days
- **Boot Regime**: First 3 sessions
- **Hard Cap**: 10 parent orders/day

## Runtime Guards
- **Engine↔CSV Reconciliation**: ≤ 1e-4
- **Join Coverage**: ≥ 95% when orders > 0
- **Costs Gate**: ≤ 40 bps median
- **Stress Policy**: Exits-only on stress days

## Kill Switches
- **Intraday DD**: < -2%
- **5D P&L**: < -80 bps
- **CI-lo**: < 1.0
- **Capacity Shock**: Loss > 5%

## Expected Performance (Live)
- **Sharpe Range**: 0.3-0.8
- **Expected Decay**: 70-85%
- **Volatility**: 10-15%
- **Orders/Day**: 1-3

---

**Status**: Ready for Phase-1 deployment
**Freeze Date**: October 24, 2025
**Next Review**: Weekly performance assessment

