#!/usr/bin/env python3
"""
Live ↔ Sim Parity Checks
Validate that live trading matches simulation expectations
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
import warnings
warnings.filterwarnings('ignore')

def parity_report(sim_df: pd.DataFrame, 
                 live_df: pd.DataFrame) -> pd.DataFrame:
    """
    Generate parity report comparing simulation vs live trading
    
    Args:
        sim_df: Simulation data with columns ['sym','side','qty','px','ts']
        live_df: Live data with columns ['sym','side','qty','px','ts']
        
    Returns:
        Parity comparison DataFrame
    """
    by = ["sym", "side"]
    
    # Aggregate simulation data
    s = sim_df.groupby(by).agg({
        "qty": "sum",
        "px": "mean"
    })
    
    # Aggregate live data
    l = live_df.groupby(by).agg({
        "qty": "sum", 
        "px": "mean"
    })
    
    # Join and compare
    df = s.join(l, lsuffix="_sim", rsuffix="_live", how="outer").fillna(0)
    
    # Calculate differences
    df["qty_diff_%"] = np.where(
        df["qty_sim"] > 0, 
        (df["qty_live"] - df["qty_sim"]) / df["qty_sim"], 
        0
    )
    
    df["px_slip_bps"] = np.where(
        df["px_sim"] > 0,
        (df["px_live"] - df["px_sim"]) / df["px_sim"] * 1e4,
        0
    )
    
    return df.reset_index()

def calculate_parity_metrics(parity_df: pd.DataFrame) -> Dict[str, float]:
    """
    Calculate parity metrics from comparison DataFrame
    
    Args:
        parity_df: Parity comparison DataFrame
        
    Returns:
        Dictionary with parity metrics
    """
    metrics = {
        "total_symbols": len(parity_df),
        "qty_parity_rmse": np.sqrt(np.mean(parity_df["qty_diff_%"] ** 2)),
        "px_slip_rmse": np.sqrt(np.mean(parity_df["px_slip_bps"] ** 2)),
        "qty_parity_mae": np.mean(np.abs(parity_df["qty_diff_%"])),
        "px_slip_mae": np.mean(np.abs(parity_df["px_slip_bps"])),
        "qty_parity_max": np.max(np.abs(parity_df["qty_diff_%"])),
        "px_slip_max": np.max(np.abs(parity_df["px_slip_bps"])),
        "qty_within_5pct": np.mean(np.abs(parity_df["qty_diff_%"]) <= 0.05),
        "px_within_10bps": np.mean(np.abs(parity_df["px_slip_bps"]) <= 10.0)
    }
    
    return metrics

def detect_parity_anomalies(parity_df: pd.DataFrame,
                           qty_threshold: float = 0.10,
                           px_threshold: float = 20.0) -> pd.DataFrame:
    """
    Detect parity anomalies
    
    Args:
        parity_df: Parity comparison DataFrame
        qty_threshold: Quantity difference threshold (10%)
        px_threshold: Price slippage threshold (20 bps)
        
    Returns:
        DataFrame with anomalous entries
    """
    anomalies = parity_df[
        (np.abs(parity_df["qty_diff_%"]) > qty_threshold) |
        (np.abs(parity_df["px_slip_bps"]) > px_threshold)
    ].copy()
    
    if len(anomalies) > 0:
        anomalies["anomaly_type"] = np.where(
            np.abs(anomalies["qty_diff_%"]) > qty_threshold,
            "quantity_mismatch",
            "price_slippage"
        )
    
    return anomalies

def generate_parity_summary(sim_df: pd.DataFrame,
                           live_df: pd.DataFrame,
                           period: str = "daily") -> Dict[str, any]:
    """
    Generate comprehensive parity summary
    
    Args:
        sim_df: Simulation data
        live_df: Live data
        period: Analysis period
        
    Returns:
        Comprehensive parity summary
    """
    # Generate parity report
    parity_df = parity_report(sim_df, live_df)
    
    # Calculate metrics
    metrics = calculate_parity_metrics(parity_df)
    
    # Detect anomalies
    anomalies = detect_parity_anomalies(parity_df)
    
    # Calculate fill rate parity
    sim_fill_rate = len(sim_df) / max(len(sim_df), 1)
    live_fill_rate = len(live_df) / max(len(live_df), 1)
    
    # Calculate notional parity
    sim_notional = (sim_df["qty"] * sim_df["px"]).sum()
    live_notional = (live_df["qty"] * live_df["px"]).sum()
    notional_diff_pct = (live_notional - sim_notional) / max(sim_notional, 1)
    
    summary = {
        "period": period,
        "parity_metrics": metrics,
        "anomalies": {
            "count": len(anomalies),
            "anomaly_rate": len(anomalies) / max(len(parity_df), 1),
            "details": anomalies.to_dict("records") if len(anomalies) > 0 else []
        },
        "fill_rate_parity": {
            "sim_fill_rate": sim_fill_rate,
            "live_fill_rate": live_fill_rate,
            "fill_rate_diff": live_fill_rate - sim_fill_rate
        },
        "notional_parity": {
            "sim_notional": sim_notional,
            "live_notional": live_notional,
            "notional_diff_pct": notional_diff_pct
        },
        "overall_parity_status": "PASS" if metrics["qty_within_5pct"] > 0.95 and metrics["px_within_10bps"] > 0.95 else "FAIL"
    }
    
    return summary

def create_synthetic_data(n_orders: int = 100) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Create synthetic simulation and live data for testing
    
    Args:
        n_orders: Number of orders to generate
        
    Returns:
        Tuple of (sim_df, live_df)
    """
    np.random.seed(42)
    
    symbols = ["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN"]
    sides = ["buy", "sell"]
    
    # Generate simulation data
    sim_data = []
    for i in range(n_orders):
        sim_data.append({
            "sym": np.random.choice(symbols),
            "side": np.random.choice(sides),
            "qty": np.random.randint(100, 1000),
            "px": np.random.uniform(100, 500),
            "ts": pd.Timestamp.now() - pd.Timedelta(hours=np.random.uniform(0, 24))
        })
    
    sim_df = pd.DataFrame(sim_data)
    
    # Generate live data with some differences
    live_data = []
    for _, row in sim_df.iterrows():
        # Add some realistic differences
        qty_diff = np.random.normal(0, 0.02)  # 2% std deviation
        px_diff = np.random.normal(0, 0.001)   # 0.1% std deviation
        
        live_data.append({
            "sym": row["sym"],
            "side": row["side"],
            "qty": int(row["qty"] * (1 + qty_diff)),
            "px": row["px"] * (1 + px_diff),
            "ts": row["ts"] + pd.Timedelta(seconds=np.random.uniform(0, 60))
        })
    
    live_df = pd.DataFrame(live_data)
    
    return sim_df, live_df

def demo_parity():
    """Demonstrate parity checking functionality"""
    print("=== Live ↔ Sim Parity Checks Demo ===")
    
    # Create synthetic data
    sim_df, live_df = create_synthetic_data(100)
    
    print(f"Generated {len(sim_df)} simulation orders and {len(live_df)} live orders")
    
    # Generate parity report
    parity_df = parity_report(sim_df, live_df)
    
    print(f"\nParity Report:")
    print(f"  Total symbols analyzed: {len(parity_df)}")
    print(f"  Average quantity difference: {parity_df['qty_diff_%'].mean():.2%}")
    print(f"  Average price slippage: {parity_df['px_slip_bps'].mean():.1f} bps")
    
    # Calculate metrics
    metrics = calculate_parity_metrics(parity_df)
    
    print(f"\nParity Metrics:")
    print(f"  Quantity parity RMSE: {metrics['qty_parity_rmse']:.3f}")
    print(f"  Price slippage RMSE: {metrics['px_slip_rmse']:.1f} bps")
    print(f"  Quantity within 5%: {metrics['qty_within_5pct']:.1%}")
    print(f"  Price within 10 bps: {metrics['px_within_10bps']:.1%}")
    
    # Detect anomalies
    anomalies = detect_parity_anomalies(parity_df)
    
    print(f"\nAnomalies Detected: {len(anomalies)}")
    if len(anomalies) > 0:
        print("  Top anomalies:")
        for _, row in anomalies.head(3).iterrows():
            print(f"    {row['sym']} {row['side']}: Qty {row['qty_diff_%']:.1%}, Px {row['px_slip_bps']:.1f} bps")
    
    # Generate comprehensive summary
    summary = generate_parity_summary(sim_df, live_df)
    
    print(f"\nParity Summary:")
    print(f"  Overall Status: {summary['overall_parity_status']}")
    print(f"  Fill Rate Parity: {summary['fill_rate_parity']['fill_rate_diff']:.3f}")
    print(f"  Notional Difference: {summary['notional_parity']['notional_diff_pct']:.2%}")
    print(f"  Anomaly Rate: {summary['anomalies']['anomaly_rate']:.1%}")
    
    # Show detailed parity table
    print(f"\nDetailed Parity Comparison:")
    print(parity_df.head(10).to_string(index=False, float_format='%.3f'))

if __name__ == "__main__":
    demo_parity()




