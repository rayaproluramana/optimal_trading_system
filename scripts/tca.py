#!/usr/bin/env python3
"""
Transaction Cost Analysis (TCA) Logger
Comprehensive tracking of arrival vs fills, impact split, and execution quality
"""

import pandas as pd
import numpy as np
import time
import hashlib
import json
from pathlib import Path
from typing import Dict, List, Any
import warnings
warnings.filterwarnings('ignore')

def tca_record(order: Dict[str, Any], 
               fills: List[Dict[str, Any]], 
               adv: float, 
               fees_bps: float = 3.2) -> Dict[str, Any]:
    """
    Create TCA record for order execution analysis
    
    Args:
        order: Order dictionary with keys:
            - sym: Symbol
            - side: "buy" or "sell"
            - qty: Order quantity
            - arrival_px: Price at order arrival
            - ts_arrival: Timestamp of order arrival
        fills: List of fill dictionaries with keys:
            - px: Fill price
            - qty: Fill quantity
            - ts: Fill timestamp
        adv: Average daily value/notional for symbol
        fees_bps: Brokerage fees in basis points
        
    Returns:
        TCA record dictionary
    """
    # Calculate total quantity and VWAP
    q = sum(f["qty"] for f in fills)
    if q == 0:
        vwap = order["arrival_px"]
    else:
        vwap = sum(f["px"] * f["qty"] for f in fills) / q
    
    arrival = order["arrival_px"]
    signed = 1 if order["side"].lower() == "buy" else -1
    
    # Calculate shortfall (slippage)
    shortfall_bps = signed * (vwap - arrival) / arrival * 1e4
    
    # Calculate size as % of ADV
    size_adv = (abs(q) * arrival) / max(adv, 1)
    
    # Calculate impact (shortfall minus fees)
    impact_bps = shortfall_bps - fees_bps
    
    # Calculate latency
    if fills:
        latency_ms = int((max(f['ts'] for f in fills) - order["ts_arrival"]) * 1000)
    else:
        latency_ms = 0
    
    return {
        "sym": order["sym"],
        "qty": q,
        "vwap": vwap,
        "arrival": arrival,
        "shortfall_bps": float(shortfall_bps),
        "impact_bps": float(impact_bps),
        "size_adv": float(size_adv),
        "latency_ms": latency_ms,
        "fees_bps": fees_bps,
        "fill_count": len(fills),
        "timestamp": time.time()
    }

def write_tca_day(rows: List[Dict[str, Any]], out: str = "outputs/tca_day.json"):
    """
    Write TCA records to daily file
    
    Args:
        rows: List of TCA records
        out: Output file path
    """
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    
    with open(out, "w") as f:
        json.dump(rows, f, indent=2)

def calculate_tca_summary(tca_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Calculate TCA summary statistics
    
    Args:
        tca_records: List of TCA records
        
    Returns:
        Summary statistics dictionary
    """
    if not tca_records:
        return {}
    
    df = pd.DataFrame(tca_records)
    
    summary = {
        "total_orders": len(df),
        "total_notional": df["qty"].abs().sum(),
        "avg_shortfall_bps": df["shortfall_bps"].mean(),
        "median_shortfall_bps": df["shortfall_bps"].median(),
        "avg_impact_bps": df["impact_bps"].mean(),
        "median_impact_bps": df["impact_bps"].median(),
        "avg_latency_ms": df["latency_ms"].mean(),
        "median_latency_ms": df["latency_ms"].median(),
        "avg_size_adv": df["size_adv"].mean(),
        "max_size_adv": df["size_adv"].max(),
        "fill_rate": (df["fill_count"] > 0).mean(),
        "shortfall_std": df["shortfall_bps"].std(),
        "impact_std": df["impact_bps"].std()
    }
    
    return summary

def detect_tca_anomalies(tca_records: List[Dict[str, Any]], 
                        shortfall_threshold: float = 50.0,
                        impact_threshold: float = 100.0,
                        latency_threshold: float = 5000.0) -> List[Dict[str, Any]]:
    """
    Detect TCA anomalies and exceptions
    
    Args:
        tca_records: List of TCA records
        shortfall_threshold: Shortfall threshold in bps
        impact_threshold: Impact threshold in bps
        latency_threshold: Latency threshold in ms
        
    Returns:
        List of anomalous records
    """
    anomalies = []
    
    for record in tca_records:
        anomaly_flags = []
        
        if abs(record["shortfall_bps"]) > shortfall_threshold:
            anomaly_flags.append(f"High shortfall: {record['shortfall_bps']:.1f}bps")
        
        if abs(record["impact_bps"]) > impact_threshold:
            anomaly_flags.append(f"High impact: {record['impact_bps']:.1f}bps")
        
        if record["latency_ms"] > latency_threshold:
            anomaly_flags.append(f"High latency: {record['latency_ms']}ms")
        
        if record["size_adv"] > 0.20:  # > 20% of ADV
            anomaly_flags.append(f"Large size: {record['size_adv']:.1%} of ADV")
        
        if anomaly_flags:
            anomalies.append({
                **record,
                "anomaly_flags": anomaly_flags,
                "severity": "HIGH" if len(anomaly_flags) > 2 else "MEDIUM"
            })
    
    return anomalies

def generate_tca_report(tca_records: List[Dict[str, Any]], 
                       date: str = None) -> Dict[str, Any]:
    """
    Generate comprehensive TCA report
    
    Args:
        tca_records: List of TCA records
        date: Report date (defaults to today)
        
    Returns:
        Comprehensive TCA report
    """
    if date is None:
        date = pd.Timestamp.now().strftime("%Y-%m-%d")
    
    summary = calculate_tca_summary(tca_records)
    anomalies = detect_tca_anomalies(tca_records)
    
    # Calculate performance vs benchmarks
    df = pd.DataFrame(tca_records)
    if len(df) > 0:
        performance_metrics = {
            "shortfall_vs_benchmark": df["shortfall_bps"].mean() - 10.0,  # vs 10bps benchmark
            "impact_vs_benchmark": df["impact_bps"].mean() - 15.0,  # vs 15bps benchmark
            "latency_vs_target": df["latency_ms"].mean() - 1000.0,  # vs 1s target
            "fill_rate_vs_target": df["fill_count"].apply(lambda x: 1 if x > 0 else 0).mean() - 0.95  # vs 95% target
        }
    else:
        performance_metrics = {}
    
    report = {
        "date": date,
        "summary": summary,
        "anomalies": anomalies,
        "performance_metrics": performance_metrics,
        "total_anomalies": len(anomalies),
        "anomaly_rate": len(anomalies) / max(len(tca_records), 1),
        "timestamp": time.time()
    }
    
    return report

def demo_tca():
    """Demonstrate TCA functionality"""
    print("=== Transaction Cost Analysis (TCA) Demo ===")
    
    # Generate synthetic order and fill data
    np.random.seed(42)
    
    orders = []
    fills = []
    tca_records = []
    
    symbols = ["AAPL", "MSFT", "GOOGL", "TSLA", "AMZN"]
    adv_values = {"AAPL": 1e9, "MSFT": 8e8, "GOOGL": 6e8, "TSLA": 1.2e9, "AMZN": 7e8}
    
    for i in range(20):
        sym = np.random.choice(symbols)
        side = np.random.choice(["buy", "sell"])
        qty = np.random.randint(100, 1000)
        arrival_px = np.random.uniform(100, 500)
        ts_arrival = time.time() - np.random.uniform(0, 3600)  # Within last hour
        
        order = {
            "sym": sym,
            "side": side,
            "qty": qty,
            "arrival_px": arrival_px,
            "ts_arrival": ts_arrival
        }
        orders.append(order)
        
        # Generate fills (some orders may not fill completely)
        num_fills = np.random.randint(1, 4)
        remaining_qty = qty
        order_fills = []
        
        for j in range(num_fills):
            if remaining_qty <= 0:
                break
            
            fill_qty = min(remaining_qty, np.random.randint(50, remaining_qty + 1))
            fill_px = arrival_px * (1 + np.random.normal(0, 0.001))  # Small price movement
            fill_ts = ts_arrival + np.random.uniform(0, 60)  # Within 1 minute
            
            fill = {
                "px": fill_px,
                "qty": fill_qty,
                "ts": fill_ts
            }
            order_fills.append(fill)
            remaining_qty -= fill_qty
        
        fills.extend(order_fills)
        
        # Create TCA record
        tca_record = tca_record(order, order_fills, adv_values[sym])
        tca_records.append(tca_record)
    
    print(f"Generated {len(orders)} orders with {len(fills)} fills")
    
    # Calculate summary
    summary = calculate_tca_summary(tca_records)
    print(f"\nTCA Summary:")
    print(f"  Total Orders: {summary['total_orders']}")
    print(f"  Total Notional: ${summary['total_notional']:,.0f}")
    print(f"  Avg Shortfall: {summary['avg_shortfall_bps']:.1f} bps")
    print(f"  Avg Impact: {summary['avg_impact_bps']:.1f} bps")
    print(f"  Avg Latency: {summary['avg_latency_ms']:.0f} ms")
    print(f"  Fill Rate: {summary['fill_rate']:.1%}")
    
    # Detect anomalies
    anomalies = detect_tca_anomalies(tca_records)
    print(f"\nAnomalies Detected: {len(anomalies)}")
    for anomaly in anomalies[:3]:  # Show first 3
        print(f"  {anomaly['sym']}: {', '.join(anomaly['anomaly_flags'])}")
    
    # Generate report
    report = generate_tca_report(tca_records)
    print(f"\nTCA Report Generated:")
    print(f"  Date: {report['date']}")
    print(f"  Anomaly Rate: {report['anomaly_rate']:.1%}")
    print(f"  Performance vs Benchmark:")
    for metric, value in report['performance_metrics'].items():
        print(f"    {metric}: {value:+.1f}")
    
    # Write to file
    write_tca_day(tca_records, "outputs/tca_demo.json")
    print(f"\nTCA records written to: outputs/tca_demo.json")

if __name__ == "__main__":
    demo_tca()




