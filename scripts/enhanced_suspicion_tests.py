#!/usr/bin/env python3
# Enhanced Suspicion Tests for High Sharpe Validation
#
# Implements belt-and-suspenders validation for extraordinary backtest performance
# including block-length sensitivity, capacity shock, stress day filters, etc.
#
import argparse, json, math, numpy as np, pandas as pd
from typing import Dict, List, Tuple
from pathlib import Path

def newey_west_sharpe(returns: pd.Series, lags: int = 7, annualization: int = 252) -> float:
    """Newey-West adjusted Sharpe ratio."""
    r = pd.Series(returns).dropna()
    if len(r) < max(10, lags + 2):
        return float("nan")
    mu = r.mean()
    gamma0 = ((r - mu) * (r.shift(0) - mu)).dropna().mean()
    var_nw = gamma0
    for L in range(1, lags + 1):
        cov = ((r[L:] - mu) * (r.shift(L)[L:] - mu)).mean()
        w = 1 - L / (lags + 1)
        var_nw += 2 * w * cov
    mu_ann = mu * annualization
    var_ann = var_nw * annualization
    if not np.isfinite(var_ann) or var_ann <= 0:
        return float("nan")
    return float(mu_ann / math.sqrt(var_ann))

def block_bootstrap_ci(returns: pd.Series, block_lengths: List[int], n_boot: int = 2000, 
                      confidence: float = 0.95) -> Dict[int, Tuple[float, float]]:
    """Compute CI for different block lengths to test sensitivity."""
    results = {}
    r = pd.Series(returns).dropna().values
    
    for block_len in block_lengths:
        if len(r) < block_len * 2:
            results[block_len] = (float("nan"), float("nan"))
            continue
            
        # Block bootstrap
        n_blocks = len(r) // block_len
        boot_sharpes = []
        
        for _ in range(n_boot):
            # Sample blocks with replacement
            boot_sample = []
            for _ in range(n_blocks):
                start_idx = np.random.randint(0, len(r) - block_len + 1)
                boot_sample.extend(r[start_idx:start_idx + block_len])
            
            boot_series = pd.Series(boot_sample)
            sr = newey_west_sharpe(boot_series)
            if np.isfinite(sr):
                boot_sharpes.append(sr)
        
        if len(boot_sharpes) > 10:
            alpha = 1 - confidence
            lower = np.percentile(boot_sharpes, 100 * alpha / 2)
            upper = np.percentile(boot_sharpes, 100 * (1 - alpha / 2))
            results[block_len] = (lower, upper)
        else:
            results[block_len] = (float("nan"), float("nan"))
    
    return results

def capacity_shock_test(returns: pd.Series, orders: pd.Series, 
                       shock_bps: List[float] = [15, 30]) -> Dict[float, float]:
    """Simulate capacity shocks by adding extra costs on high-order days."""
    results = {}
    r = pd.Series(returns).dropna()
    o = pd.Series(orders).reindex(r.index, fill_value=0)
    
    # Identify high-order days (top quartile)
    high_order_threshold = o.quantile(0.75)
    high_order_mask = o >= high_order_threshold
    
    base_sr = newey_west_sharpe(r)
    
    for shock in shock_bps:
        # Apply shock to high-order days
        shocked_returns = r.copy()
        shock_cost = shock / 10000  # Convert bps to decimal
        shocked_returns.loc[high_order_mask] -= shock_cost
        
        shocked_sr = newey_west_sharpe(shocked_returns)
        pnl_tolerance = (shocked_sr - base_sr) / base_sr if base_sr != 0 else float("nan")
        results[shock] = pnl_tolerance
    
    return results

def stress_day_filter(returns: pd.Series, orders: pd.Series) -> Dict[str, float]:
    """Test performance on stress days vs normal days."""
    r = pd.Series(returns).dropna()
    o = pd.Series(orders).reindex(r.index, fill_value=0)
    
    # Use order count as proxy for stress (higher orders = more volatile days)
    stress_threshold = o.quantile(0.9)  # Top decile
    stress_mask = o >= stress_threshold
    normal_mask = o < stress_threshold
    
    stress_sr = newey_west_sharpe(r[stress_mask]) if stress_mask.sum() > 5 else float("nan")
    normal_sr = newey_west_sharpe(r[normal_mask]) if normal_mask.sum() > 5 else float("nan")
    
    return {
        "stress_days_sr": stress_sr,
        "normal_days_sr": normal_sr,
        "stress_days_count": int(stress_mask.sum()),
        "normal_days_count": int(normal_mask.sum()),
        "sr_difference": stress_sr - normal_sr if np.isfinite(stress_sr) and np.isfinite(normal_sr) else float("nan")
    }

def rolling_drawdown_analysis(returns: pd.Series, windows: List[int] = [5, 20]) -> Dict[int, Dict[str, float]]:
    """Analyze rolling drawdowns for resilience testing."""
    r = pd.Series(returns).dropna()
    cumulative = (1 + r).cumprod()
    
    results = {}
    for window in windows:
        rolling_max = cumulative.rolling(window).max()
        rolling_dd = (cumulative - rolling_max) / rolling_max
        
        results[window] = {
            "max_drawdown": float(rolling_dd.min()),
            "mean_drawdown": float(rolling_dd.mean()),
            "std_drawdown": float(rolling_dd.std()),
            "worst_5_days": float(rolling_dd.nsmallest(5).mean()),
            "worst_20_days": float(rolling_dd.nsmallest(20).mean())
        }
    
    return results

def orders_counting_reconciliation(orders: pd.Series) -> Dict[str, float]:
    """Reconcile different orders/day counting methods."""
    o = pd.Series(orders).dropna()
    
    return {
        "mean_orders_per_day": float(o.mean()),
        "median_orders_per_day": float(o.median()),
        "p75_orders_per_day": float(o.quantile(0.75)),
        "p90_orders_per_day": float(o.quantile(0.90)),
        "max_orders_per_day": float(o.max()),
        "days_with_orders": int((o > 0).sum()),
        "total_days": len(o),
        "orders_per_day_std": float(o.std())
    }

def main():
    parser = argparse.ArgumentParser(description="Enhanced Suspicion Tests")
    parser.add_argument("--csv", required=True, help="Daily backtest CSV")
    parser.add_argument("--out", default="suspicion_tests.json", help="Output file")
    parser.add_argument("--n_boot", type=int, default=2000, help="Bootstrap samples")
    args = parser.parse_args()

    # Load data
    df = pd.read_csv(args.csv)
    returns = df["ret"].astype(float)
    orders = df["orders"].astype(float)
    
    # Run suspicion tests
    print("Running enhanced suspicion tests...")
    
    # 1. Block-length sensitivity
    print("1. Block-length sensitivity test...")
    block_lengths = [5, 10, 20]
    block_ci = block_bootstrap_ci(returns, block_lengths, args.n_boot)
    
    # 2. Capacity shock test
    print("2. Capacity shock test...")
    capacity_shocks = capacity_shock_test(returns, orders)
    
    # 3. Stress day filter
    print("3. Stress day filter test...")
    stress_results = stress_day_filter(returns, orders)
    
    # 4. Rolling drawdown analysis
    print("4. Rolling drawdown analysis...")
    drawdown_results = rolling_drawdown_analysis(returns)
    
    # 5. Orders counting reconciliation
    print("5. Orders counting reconciliation...")
    orders_reconciliation = orders_counting_reconciliation(orders)
    
    # 6. Base metrics
    base_sr = newey_west_sharpe(returns)
    base_vol = returns.std() * np.sqrt(252)
    base_ret = returns.mean() * 252
    
    # Compile results
    results = {
        "base_metrics": {
            "nw_sharpe": base_sr,
            "annual_vol": base_vol,
            "annual_return": base_ret,
            "implied_excess_return": base_sr * base_vol
        },
        "block_length_sensitivity": {
            f"block_{bl}": {"ci_lower": ci[0], "ci_upper": ci[1]} 
            for bl, ci in block_ci.items()
        },
        "capacity_shock_tests": {
            f"shock_{shock}bps": {"pnl_tolerance": pnl} 
            for shock, pnl in capacity_shocks.items()
        },
        "stress_day_analysis": stress_results,
        "rolling_drawdown_analysis": drawdown_results,
        "orders_counting_reconciliation": orders_reconciliation,
        "pass_fail_gates": {
            "block_ci_robust": all(ci[0] >= 1.2 for ci in block_ci.values() if np.isfinite(ci[0])),
            "capacity_shock_tolerant": all(pnl >= -0.10 for pnl in capacity_shocks.values() if np.isfinite(pnl)),
            "stress_days_not_critical": stress_results.get("sr_difference", 0) >= -0.5,
            "orders_day_median_ok": orders_reconciliation["median_orders_per_day"] <= 4.0,
            "max_drawdown_ok": drawdown_results[5]["max_drawdown"] >= -0.02
        }
    }
    
    # Save results
    Path(args.out).write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Results saved to: {args.out}")
    
    # Print summary
    print("\n=== SUSPICION TEST SUMMARY ===")
    print(f"Base NW-Sharpe: {base_sr:.3f}")
    print(f"Implied Excess Return: {base_sr * base_vol:.1%}")
    print(f"Block CI Robust: {results['pass_fail_gates']['block_ci_robust']}")
    print(f"Capacity Shock Tolerant: {results['pass_fail_gates']['capacity_shock_tolerant']}")
    print(f"Stress Days OK: {results['pass_fail_gates']['stress_days_not_critical']}")
    print(f"Orders/Day OK: {results['pass_fail_gates']['orders_day_median_ok']}")
    print(f"Max Drawdown OK: {results['pass_fail_gates']['max_drawdown_ok']}")
    
    overall_pass = all(results['pass_fail_gates'].values())
    print(f"\nOVERALL SUSPICION TEST: {'PASS' if overall_pass else 'FAIL'}")

if __name__ == "__main__":
    main()

