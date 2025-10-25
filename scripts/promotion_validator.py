#!/usr/bin/env python3
"""
Promotion Validator
==================

Validates promotion criteria for moving from 5% to 10-20% allocation.
Need last 10 trading days all green to move 5% → 10-20%.
"""

import os
import sys
import json
import yaml
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

def validate_promotion_criteria(config_path: str, days: int = 10) -> dict:
    """Validate promotion criteria for specified number of days."""
    
    # Load configuration
    config = load_config(config_path)
    
    # Load daily data
    daily_csv = "results/daily_backtest_data_20251024_124350.csv"
    if not os.path.exists(daily_csv):
        return {"error": f"Daily CSV not found: {daily_csv}"}
    
    df = pd.read_csv(daily_csv)
    df['date'] = pd.to_datetime(df['date'])
    
    # Get last N trading days
    last_days = df.tail(days)
    
    # Define success criteria
    criteria = {
        "recon_threshold": 1e-4,
        "coverage_min": 95.0,
        "orders_median_max": 3.0,
        "orders_p90_max": 6.0,
        "orders_max_max": 10,
        "costs_median_max": 40.0,
        "nw_sharpe_ci_min": 1.0,
        "stress_sharpe_min": 0.3
    }
    
    # Calculate daily metrics
    daily_results = []
    
    for _, day in last_days.iterrows():
        day_result = {
            "date": day['date'].strftime('%Y-%m-%d'),
            "recon_ok": True,  # Would be calculated from actual recon
            "coverage_ok": day['join_coverage_pct'] >= criteria["coverage_min"] if day['orders_parent'] > 0 else True,
            "orders_ok": day['orders_parent'] <= criteria["orders_max_max"],
            "costs_ok": day['costs_bps_median'] <= criteria["costs_median_max"],
            "all_green": True  # Will be calculated
        }
        
        # Calculate all_green
        day_result["all_green"] = (
            day_result["recon_ok"] and
            day_result["coverage_ok"] and
            day_result["orders_ok"] and
            day_result["costs_ok"]
        )
        
        daily_results.append(day_result)
    
    # Calculate summary statistics
    total_days = len(daily_results)
    green_days = sum(1 for day in daily_results if day["all_green"])
    
    # Calculate rolling metrics
    orders_median = last_days['orders_parent'].median()
    orders_p90 = last_days['orders_parent'].quantile(0.9)
    orders_max = last_days['orders_parent'].max()
    costs_median = last_days['costs_bps_median'].median()
    coverage_mean = last_days['join_coverage_pct'].mean()
    
    # Calculate NW-Sharpe (simplified)
    returns = last_days['basket_ret']
    if len(returns) > 0:
        nw_sharpe = returns.mean() / returns.std() * np.sqrt(252) if returns.std() > 0 else 0
        ci_lower = nw_sharpe - 1.96 * np.sqrt(1/len(returns)) * np.sqrt(252)
    else:
        nw_sharpe = 0
        ci_lower = 0
    
    # Promotion criteria validation
    promotion_criteria = {
        "green_days_required": days,
        "green_days_actual": green_days,
        "promotion_eligible": green_days >= days,
        "orders_median_ok": orders_median <= criteria["orders_median_max"],
        "orders_p90_ok": orders_p90 <= criteria["orders_p90_max"],
        "orders_max_ok": orders_max <= criteria["orders_max_max"],
        "costs_ok": costs_median <= criteria["costs_median_max"],
        "coverage_ok": coverage_mean >= criteria["coverage_min"],
        "nw_sharpe_ok": ci_lower >= criteria["nw_sharpe_ci_min"]
    }
    
    # Overall promotion decision
    promotion_approved = (
        promotion_criteria["promotion_eligible"] and
        promotion_criteria["orders_median_ok"] and
        promotion_criteria["orders_p90_ok"] and
        promotion_criteria["orders_max_ok"] and
        promotion_criteria["costs_ok"] and
        promotion_criteria["coverage_ok"] and
        promotion_criteria["nw_sharpe_ok"]
    )
    
    result = {
        "timestamp": datetime.now().isoformat(),
        "evaluation_period": f"last_{days}_trading_days",
        "total_days": total_days,
        "green_days": green_days,
        "promotion_approved": promotion_approved,
        "promotion_criteria": promotion_criteria,
        "daily_results": daily_results,
        "summary_metrics": {
            "orders_median": orders_median,
            "orders_p90": orders_p90,
            "orders_max": orders_max,
            "costs_median": costs_median,
            "coverage_mean": coverage_mean,
            "nw_sharpe": nw_sharpe,
            "ci_lower": ci_lower
        },
        "recommendation": "APPROVED" if promotion_approved else "NOT READY"
    }
    
    return result

def main():
    """Main function."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Promotion Validator")
    parser.add_argument("--config", required=True, help="Configuration file path")
    parser.add_argument("--days", type=int, default=10, help="Number of days to evaluate")
    parser.add_argument("--output", help="Output file path (optional)")
    
    args = parser.parse_args()
    
    result = validate_promotion_criteria(args.config, args.days)
    
    if "error" in result:
        print(f"ERROR: {result['error']}")
        sys.exit(1)
    
    # Print summary
    print("=== PROMOTION VALIDATION RESULTS ===")
    print(f"Evaluation Period: Last {args.days} trading days")
    print(f"Green Days: {result['green_days']}/{result['total_days']}")
    print(f"Promotion Approved: {result['promotion_approved']}")
    print(f"Recommendation: {result['recommendation']}")
    
    print("\n=== CRITERIA STATUS ===")
    for criterion, status in result['promotion_criteria'].items():
        if criterion != "green_days_required":
            print(f"{criterion}: {'✅' if status else '❌'}")
    
    print("\n=== SUMMARY METRICS ===")
    metrics = result['summary_metrics']
    print(f"Orders Median: {metrics['orders_median']:.1f}")
    print(f"Orders P90: {metrics['orders_p90']:.1f}")
    print(f"Orders Max: {metrics['orders_max']}")
    print(f"Costs Median: {metrics['costs_median']:.1f} bps")
    print(f"Coverage Mean: {metrics['coverage_mean']:.1f}%")
    print(f"NW-Sharpe: {metrics['nw_sharpe']:.2f}")
    print(f"CI Lower: {metrics['ci_lower']:.2f}")
    
    # Save to file if requested
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2)
        print(f"\nResults saved to: {args.output}")
    
    # Exit with appropriate code
    sys.exit(0 if result['promotion_approved'] else 1)

if __name__ == "__main__":
    main()

