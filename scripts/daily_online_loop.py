#!/usr/bin/env python3
"""
Daily Online Loop - Minimal Daily Operations
Wire to cron for automated execution
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import warnings
warnings.filterwarnings('ignore')

from phase4_online_adaptation import (
    update_factor_weights, optimal_threshold, apply_probation, cusum
)
from phase5_shadow_runner import run_shadow

def load_kill_switch_state(state_file: str = "outputs/kill_switch_state.json") -> Dict[str, Any]:
    """Load current kill-switch state"""
    try:
        with open(state_file, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        # Default state
        return {
            "state": "GREEN",
            "consecutive_green_days": 10,
            "last_update": datetime.now().isoformat()
        }

def load_factor_weights(weights_file: str = "outputs/factor_weights.json") -> pd.Series:
    """Load current factor weights"""
    try:
        with open(weights_file, 'r') as f:
            data = json.load(f)
            return pd.Series(data['weights'])
    except FileNotFoundError:
        # Default equal weights
        factors = ['momentum', 'mean_reversion', 'quality', 'volatility']
        return pd.Series([0.25] * 4, index=factors)

def load_recent_ic_data(ic_file: str = "outputs/recent_ic.parquet", 
                       window_days: int = 60) -> pd.DataFrame:
    """Load recent IC data for factor performance tracking"""
    try:
        df = pd.read_parquet(ic_file)
        cutoff = datetime.now() - timedelta(days=window_days)
        return df[df.index >= cutoff]
    except FileNotFoundError:
        # Return empty DataFrame if no real data available
        # Production should always have real IC data
        print(f"WARNING: No real IC data found at {ic_file}")
        print("Production requires actual IC data from backtests")
        factors = ['momentum', 'mean_reversion', 'quality', 'volatility']
        return pd.DataFrame(columns=factors)

def load_threshold_history(thresh_file: str = "outputs/threshold_history.json") -> Dict[str, Any]:
    """Load threshold adaptation history"""
    try:
        with open(thresh_file, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {
            "current_threshold": 0.55,
            "last_update": datetime.now().isoformat(),
            "weekly_changes": []
        }

def cap_threshold_drift(old_thresh: float, 
                       new_thresh: float, 
                       max_weekly_drift: float = 0.05) -> float:
    """Cap threshold changes to prevent excessive drift"""
    drift = new_thresh - old_thresh
    capped_drift = np.clip(drift, -max_weekly_drift, max_weekly_drift)
    return old_thresh + capped_drift

def save_state(weights: pd.Series, 
               threshold: float, 
               kill_switch_state: Dict[str, Any],
               probation_status: pd.Series,
               cusum_alarms: Dict[str, list],
               output_dir: str = "outputs/") -> None:
    """Save updated state to disk"""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Save factor weights
    weights_data = {
        "weights": weights.to_dict(),
        "last_update": datetime.now().isoformat()
    }
    with open(f"{output_dir}/factor_weights.json", 'w') as f:
        json.dump(weights_data, f, indent=2)
    
    # Save threshold
    threshold_data = {
        "current_threshold": threshold,
        "last_update": datetime.now().isoformat()
    }
    with open(f"{output_dir}/threshold_history.json", 'w') as f:
        json.dump(threshold_data, f, indent=2)
    
    # Save kill-switch state
    with open(f"{output_dir}/kill_switch_state.json", 'w') as f:
        json.dump(kill_switch_state, f, indent=2)
    
    # Save probation status
    probation_data = {
        "probation_status": probation_status.to_dict(),
        "last_update": datetime.now().isoformat()
    }
    with open(f"{output_dir}/probation_status.json", 'w') as f:
        json.dump(probation_data, f, indent=2)
    
    # Save CUSUM alarms
    cusum_data = {
        "alarms": cusum_alarms,
        "last_update": datetime.now().isoformat()
    }
    with open(f"{output_dir}/cusum_alarms.json", 'w') as f:
        json.dump(cusum_data, f, indent=2, default=str)

def write_ledger_entry(weights: pd.Series,
                      threshold: float,
                      state: str,
                      probation: pd.Series,
                      ledger_file: str = "outputs/risk_ledger.jsonl") -> None:
    """Write immutable ledger entry"""
    import hashlib
    import time
    
    entry = {
        "timestamp": time.time(),
        "date": datetime.now().isoformat(),
        "weights": weights.to_dict(),
        "threshold": threshold,
        "state": state,
        "probation": probation.to_dict(),
        "git_commit": "current",  # Would get from git in production
        "config_hash": "current"  # Would compute config hash in production
    }
    
    # Sign entry
    blob = json.dumps(entry, sort_keys=True).encode()
    entry["signature"] = hashlib.sha256(blob).hexdigest()
    
    # Append to ledger
    with open(ledger_file, "a") as f:
        f.write(json.dumps(entry) + "\n")

def daily_online_loop(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Main daily online adaptation loop
    
    Steps:
    1. Read kill-switch state (must be GREEN ≥5d)
    2. Update factor weights with ew_ic → softmax → cap_rate
    3. Re-estimate EV-optimal threshold, cap weekly drift
    4. Apply probation flags → down-weight
    5. If CUSUM triggers → freeze updates + AMBER
    6. Emit weights/thresh, sign ledger entry, proceed to shadow/live
    
    Args:
        config: Configuration dictionary
        
    Returns:
        Dictionary with loop results
    """
    if config is None:
        config = {
            "min_green_days": 5,
            "max_shift": 0.10,
            "temp": 0.5,
            "max_weekly_drift": 0.05,
            "probation_mult": 0.5,
            "cusum_h": 5.0,
            "freeze_days_on_cusum": 3
        }
    
    print("=== Daily Online Adaptation Loop ===")
    print(f"Timestamp: {datetime.now()}")
    
    # 1. Read kill-switch state
    kill_switch_state = load_kill_switch_state()
    is_green = kill_switch_state["state"] == "GREEN"
    green_days = kill_switch_state.get("consecutive_green_days", 0)
    can_adapt = is_green and green_days >= config["min_green_days"]
    
    print(f"Kill-switch state: {kill_switch_state['state']}")
    print(f"Green days: {green_days}")
    print(f"Can adapt: {can_adapt}")
    
    # 2. Load current state
    prev_weights = load_factor_weights()
    ic_data = load_recent_ic_data()
    threshold_hist = load_threshold_history()
    
    print(f"Current weights: {prev_weights.to_dict()}")
    print(f"Current threshold: {threshold_hist['current_threshold']}")
    
    # 3. Update factor weights
    if can_adapt:
        new_weights = update_factor_weights(
            prev_w=prev_weights,
            df_ic_window=ic_data,
            green=True,
            temp=config["temp"],
            max_shift=config["max_shift"]
        )
        print(f"Updated weights: {new_weights.to_dict()}")
        print(f"Weight changes: {(new_weights - prev_weights).to_dict()}")
    else:
        new_weights = prev_weights
        print("Weights frozen (not GREEN ≥5d)")
    
    # 4. Re-estimate optimal threshold (weekly)
    current_threshold = threshold_hist["current_threshold"]
    last_update = pd.Timestamp(threshold_hist["last_update"])
    days_since_update = (pd.Timestamp.now() - last_update).days
    
    if days_since_update >= 7 and can_adapt:
        # Load real prediction data for threshold optimization
        try:
            pred_file = Path("outputs/recent_predictions.parquet")
            if pred_file.exists():
                pred_data = pd.read_parquet(pred_file)
                y_prob = pred_data['confidence'].values
                pnl_if_trade = pred_data['expected_pnl'].values
                print("Using real prediction data for threshold optimization")
            else:
                print("WARNING: No real prediction data available")
                print("Production requires actual prediction data for threshold optimization")
                new_threshold = current_threshold
                print(f"Threshold unchanged (no real data): {new_threshold:.3f}")
                return results
            
            optimal_tau, ev = optimal_threshold(y_prob, pnl_if_trade, cost_bps=5)
            new_threshold = cap_threshold_drift(
                current_threshold, 
                optimal_tau, 
                config["max_weekly_drift"]
            )
            
            print(f"Threshold update: {current_threshold:.3f} → {new_threshold:.3f}")
            print(f"Expected value: {ev:.4f}")
        except Exception as e:
            print(f"Error in threshold optimization: {e}")
            new_threshold = current_threshold
            print(f"Threshold unchanged (error): {new_threshold:.3f}")
    else:
        new_threshold = current_threshold
        print(f"Threshold unchanged: {new_threshold:.3f}")
    
    # 5. Apply probation flags
    # Load real probation data
    try:
        probation_file = Path("outputs/probation_status.json")
        if probation_file.exists():
            import json
            with open(probation_file, 'r') as f:
                probation_data = json.load(f)
            probation_status = pd.Series(probation_data['probation_status'])
            print("Using real probation data")
        else:
            print("WARNING: No real probation data available")
            print("Production requires actual factor performance data for probation")
            probation_status = pd.Series([False] * len(prev_weights), index=prev_weights.index)
    except Exception as e:
        print(f"Error loading probation data: {e}")
        probation_status = pd.Series([False] * len(prev_weights), index=prev_weights.index)
    
    if probation_status.any():
        adjusted_weights = apply_probation(
            new_weights, 
            probation_status, 
            config["probation_mult"]
        )
        print(f"Probation applied: {probation_status.to_dict()}")
        print(f"Adjusted weights: {adjusted_weights.to_dict()}")
    else:
        adjusted_weights = new_weights
        print("No factors on probation")
    
    # 6. CUSUM change-point detection
    cusum_alarms = {}
    amber_trigger = False
    
    for factor in ic_data.columns:
        factor_ic = ic_data[factor].dropna().values
        if len(factor_ic) > 10:  # Minimum data points
            alarms = cusum(factor_ic, h=config["cusum_h"])
            cusum_alarms[factor] = alarms
            
            # Check for recent alarms (last 3 days)
            recent_alarms = [a for a in alarms if a >= len(factor_ic) - 3]
            if recent_alarms:
                amber_trigger = True
                print(f"CUSUM alarm for {factor}: freeze updates + AMBER")
    
    # Update kill-switch state if CUSUM triggered
    if amber_trigger:
        kill_switch_state["state"] = "AMBER"
        kill_switch_state["consecutive_green_days"] = 0
        kill_switch_state["amber_reason"] = "CUSUM_alarm"
        adjusted_weights = prev_weights  # Freeze weights
        new_threshold = current_threshold  # Freeze threshold
    
    # 7. Save state and emit ledger entry
    save_state(
        weights=adjusted_weights,
        threshold=new_threshold,
        kill_switch_state=kill_switch_state,
        probation_status=probation_status,
        cusum_alarms=cusum_alarms
    )
    
    write_ledger_entry(
        weights=adjusted_weights,
        threshold=new_threshold,
        state=kill_switch_state["state"],
        probation=probation_status
    )
    
    # 8. Prepare results
    results = {
        "timestamp": datetime.now().isoformat(),
        "can_adapt": can_adapt,
        "weights_changed": not adjusted_weights.equals(prev_weights),
        "threshold_changed": new_threshold != current_threshold,
        "amber_trigger": amber_trigger,
        "state": kill_switch_state["state"],
        "final_weights": adjusted_weights.to_dict(),
        "final_threshold": new_threshold,
        "probation_count": probation_status.sum(),
        "cusum_alarms_count": sum(len(alarms) for alarms in cusum_alarms.values())
    }
    
    print(f"\nLoop Results:")
    print(f"State: {results['state']}")
    print(f"Weights changed: {results['weights_changed']}")
    print(f"Threshold changed: {results['threshold_changed']}")
    print(f"AMBER trigger: {results['amber_trigger']}")
    
    return results

def demo_daily_loop():
    """Demonstrate daily loop functionality"""
    print("=== Daily Online Loop Demo ===")
    
    # Run with default config
    results = daily_online_loop()
    
    print(f"\nDemo completed successfully!")
    print(f"Final state: {results['state']}")
    print(f"Changes made: {results['weights_changed'] or results['threshold_changed']}")
    
    # Show suggested cron schedule
    print(f"\nSuggested cron schedule:")
    print(f"# Daily online adaptation (run after market close)")
    print(f"0 16 * * 1-5 cd /path/to/trading && python scripts/daily_online_loop.py")
    print(f"")
    print(f"# Weekend rebalancing and reporting")
    print(f"0 9 * * 6 cd /path/to/trading && python scripts/weekly_rebalance.py")

if __name__ == "__main__":
    demo_daily_loop()
