#!/usr/bin/env python3
"""
Risk Ledger (Immutable Audit Line)
Immutable audit trail for all risk decisions and state changes
"""

import json
import hashlib
import time
from pathlib import Path
from typing import Dict, Any, List
import warnings
warnings.filterwarnings('ignore')

def write_ledger(entry: Dict[str, Any], path: str = "outputs/risk_ledger.jsonl"):
    """
    Write immutable audit entry to risk ledger
    
    Args:
        entry: Dictionary with audit information:
            - run_id: Unique run identifier
            - git_commit: Git commit hash
            - cfg_hash: Configuration hash
            - state: Risk state (GREEN/AMBER/RED)
            - exposures: Current portfolio exposures
            - orders: Order information
            - fills: Fill information
            - pnl: P&L information
            - kpis: Key performance indicators
        path: Path to ledger file
    """
    # Add timestamp
    entry["ts"] = time.time()
    
    # Create immutable hash signature
    blob = json.dumps(entry, sort_keys=True).encode()
    entry["sig"] = hashlib.sha256(blob).hexdigest()
    
    # Append to ledger file
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(entry) + "\n")

def read_ledger(path: str = "outputs/risk_ledger.jsonl") -> List[Dict[str, Any]]:
    """
    Read risk ledger entries
    
    Args:
        path: Path to ledger file
        
    Returns:
        List of ledger entries
    """
    entries = []
    if Path(path).exists():
        with open(path, "r") as f:
            for line in f:
                if line.strip():
                    entries.append(json.loads(line))
    return entries

def validate_ledger_integrity(path: str = "outputs/risk_ledger.jsonl") -> Dict[str, Any]:
    """
    Validate ledger integrity by checking signatures
    
    Args:
        path: Path to ledger file
        
    Returns:
        Validation results
    """
    entries = read_ledger(path)
    
    validation_results = {
        "total_entries": len(entries),
        "valid_entries": 0,
        "invalid_entries": 0,
        "corrupted_entries": [],
        "integrity_status": "PASS"
    }
    
    for i, entry in enumerate(entries):
        try:
            # Extract signature
            entry_sig = entry.pop("sig", None)
            if entry_sig is None:
                validation_results["corrupted_entries"].append(i)
                validation_results["invalid_entries"] += 1
                continue
            
            # Recalculate signature
            blob = json.dumps(entry, sort_keys=True).encode()
            calculated_sig = hashlib.sha256(blob).hexdigest()
            
            # Verify signature
            if entry_sig == calculated_sig:
                validation_results["valid_entries"] += 1
            else:
                validation_results["corrupted_entries"].append(i)
                validation_results["invalid_entries"] += 1
            
            # Restore signature for next iteration
            entry["sig"] = entry_sig
            
        except Exception as e:
            validation_results["corrupted_entries"].append(i)
            validation_results["invalid_entries"] += 1
    
    # Determine overall integrity status
    if validation_results["invalid_entries"] > 0:
        validation_results["integrity_status"] = "FAIL"
    
    return validation_results

def query_ledger(entries: List[Dict[str, Any]], 
                filters: Dict[str, Any] = None,
                start_time: float = None,
                end_time: float = None) -> List[Dict[str, Any]]:
    """
    Query ledger entries with filters
    
    Args:
        entries: List of ledger entries
        filters: Dictionary of field filters
        start_time: Start timestamp filter
        end_time: End timestamp filter
        
    Returns:
        Filtered ledger entries
    """
    filtered_entries = entries.copy()
    
    # Apply time filters
    if start_time is not None:
        filtered_entries = [e for e in filtered_entries if e.get("ts", 0) >= start_time]
    
    if end_time is not None:
        filtered_entries = [e for e in filtered_entries if e.get("ts", 0) <= end_time]
    
    # Apply field filters
    if filters:
        for field, value in filters.items():
            filtered_entries = [e for e in filtered_entries if e.get(field) == value]
    
    return filtered_entries

def generate_audit_report(entries: List[Dict[str, Any]], 
                         report_period: str = "24h") -> Dict[str, Any]:
    """
    Generate audit report from ledger entries
    
    Args:
        entries: List of ledger entries
        report_period: Report period description
        
    Returns:
        Audit report
    """
    if not entries:
        return {"error": "No entries found"}
    
    # Extract key metrics
    states = [e.get("state", "UNKNOWN") for e in entries]
    run_ids = [e.get("run_id", "UNKNOWN") for e in entries]
    timestamps = [e.get("ts", 0) for e in entries]
    
    # Calculate statistics
    state_counts = {}
    for state in states:
        state_counts[state] = state_counts.get(state, 0) + 1
    
    unique_runs = len(set(run_ids))
    
    # Find state transitions
    state_transitions = []
    for i in range(1, len(entries)):
        prev_state = entries[i-1].get("state", "UNKNOWN")
        curr_state = entries[i].get("state", "UNKNOWN")
        if prev_state != curr_state:
            state_transitions.append({
                "from": prev_state,
                "to": curr_state,
                "timestamp": entries[i].get("ts", 0),
                "run_id": entries[i].get("run_id", "UNKNOWN")
            })
    
    report = {
        "report_period": report_period,
        "total_entries": len(entries),
        "unique_runs": unique_runs,
        "state_distribution": state_counts,
        "state_transitions": state_transitions,
        "time_range": {
            "start": min(timestamps) if timestamps else 0,
            "end": max(timestamps) if timestamps else 0
        },
        "generated_at": time.time()
    }
    
    return report

def create_ledger_entry(run_id: str,
                       git_commit: str,
                       cfg_hash: str,
                       state: str,
                       exposures: Dict[str, Any],
                       orders: List[Dict[str, Any]],
                       fills: List[Dict[str, Any]],
                       pnl: Dict[str, Any],
                       kpis: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create standardized ledger entry
    
    Args:
        run_id: Unique run identifier
        git_commit: Git commit hash
        cfg_hash: Configuration hash
        state: Risk state (GREEN/AMBER/RED)
        exposures: Portfolio exposures
        orders: Order information
        fills: Fill information
        pnl: P&L information
        kpis: Key performance indicators
        
    Returns:
        Standardized ledger entry
    """
    return {
        "run_id": run_id,
        "git_commit": git_commit,
        "cfg_hash": cfg_hash,
        "state": state,
        "exposures": exposures,
        "orders": orders,
        "fills": fills,
        "pnl": pnl,
        "kpis": kpis,
        "entry_type": "risk_audit"
    }

def demo_risk_ledger():
    """Demonstrate risk ledger functionality"""
    print("=== Risk Ledger (Immutable Audit) Demo ===")
    
    # Create sample ledger entries
    sample_entries = []
    
    for i in range(5):
        entry = create_ledger_entry(
            run_id=f"run_{i:03d}",
            git_commit=f"abc123{i:03d}",
            cfg_hash=f"cfg456{i:03d}",
            state=["GREEN", "AMBER", "RED", "GREEN", "AMBER"][i],
            exposures={
                "total_exposure": 0.20 + i * 0.05,
                "sector_exposures": {"Tech": 0.30, "Finance": 0.25},
                "position_count": 15 + i
            },
            orders={
                "count": 10 + i,
                "notional": 1000000 + i * 100000
            },
            fills={
                "count": 8 + i,
                "fill_rate": 0.80 + i * 0.05
            },
            pnl={
                "daily_pnl": 1000 + i * 500,
                "cumulative_pnl": 5000 + i * 1000
            },
            kpis={
                "sharpe": 1.2 + i * 0.1,
                "max_dd": -0.15 - i * 0.01,
                "volatility": 0.18 + i * 0.01
            }
        )
        
        write_ledger(entry)
        sample_entries.append(entry)
    
    print(f"Created {len(sample_entries)} ledger entries")
    
    # Validate integrity
    validation = validate_ledger_integrity()
    print(f"\nLedger Integrity Validation:")
    print(f"  Total Entries: {validation['total_entries']}")
    print(f"  Valid Entries: {validation['valid_entries']}")
    print(f"  Invalid Entries: {validation['invalid_entries']}")
    print(f"  Integrity Status: {validation['integrity_status']}")
    
    # Generate audit report
    entries = read_ledger()
    report = generate_audit_report(entries)
    
    print(f"\nAudit Report:")
    print(f"  Report Period: {report['report_period']}")
    print(f"  Total Entries: {report['total_entries']}")
    print(f"  Unique Runs: {report['unique_runs']}")
    print(f"  State Distribution: {report['state_distribution']}")
    print(f"  State Transitions: {len(report['state_transitions'])}")
    
    # Query examples
    green_entries = query_ledger(entries, filters={"state": "GREEN"})
    print(f"\nQuery Results:")
    print(f"  GREEN state entries: {len(green_entries)}")
    
    # Show state transitions
    if report['state_transitions']:
        print(f"\nState Transitions:")
        for transition in report['state_transitions']:
            print(f"  {transition['from']} → {transition['to']} (Run: {transition['run_id']})")

if __name__ == "__main__":
    demo_risk_ledger()




