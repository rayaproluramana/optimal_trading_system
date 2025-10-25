#!/usr/bin/env python3
"""
Green Banner Heartbeat
======================

One-liner "green banner" for instantaneous human review.
"""

import sys
sys.path.append('.')

import json
import pandas as pd
from pathlib import Path
from datetime import datetime

def generate_green_banner():
    """Generate a one-liner green banner for heartbeat."""
    
    try:
        # Get latest decision
        decision_files = list(Path("results").glob("guardrail_decision_*.json"))
        if not decision_files:
            return "status: UNKNOWN | candidates: 0 | IR20D: 0.00 | vol: 0.00"
        
        latest_file = max(decision_files, key=lambda f: f.stat().st_mtime)
        with open(latest_file, 'r') as f:
            decision_data = json.load(f)
        
        decision = decision_data.get('decision', 'UNKNOWN')
        
        # Get candidates count
        candidates_file = Path("results/next_day_candidates.csv")
        candidates_count = 0
        if candidates_file.exists():
            try:
                df = pd.read_csv(candidates_file)
                candidates_count = len(df)
            except:
                candidates_count = 0
        
        # Get IR20D from KPIs
        ir20d = 0.00
        kpis_files = list(Path("results").glob("daily_kpis*.json"))
        if kpis_files:
            try:
                latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
                with open(latest_kpis, 'r') as f:
                    kpis_data = json.load(f)
                ir20d = kpis_data.get('ir_20d', 0)
            except:
                ir20d = 0.00
        
        # Get realized vol
        realized_vol = 0.00
        if kpis_files:
            try:
                latest_kpis = max(kpis_files, key=lambda f: f.stat().st_mtime)
                with open(latest_kpis, 'r') as f:
                    kpis_data = json.load(f)
                realized_vol = kpis_data.get('realized_vol', 0)
            except:
                realized_vol = 0.00
        
        # Determine status color
        if decision in ["CONTINUE", "MONITOR"]:
            status_color = "GREEN"
        elif decision == "PAUSE":
            status_color = "RED"
        else:
            status_color = "YELLOW"
        
        # Generate banner
        banner = f"status: {status_color} | candidates: {candidates_count} | IR20D: {ir20d:.2f} | vol: {realized_vol:.2f}"
        
        return banner
        
    except Exception as e:
        return f"status: ERROR | candidates: 0 | IR20D: 0.00 | vol: 0.00 | error: {str(e)[:20]}"

def main():
    """Main heartbeat execution."""
    banner = generate_green_banner()
    print(banner)
    
    # Also write to heartbeat file
    try:
        heartbeat_file = Path("results/heartbeat.txt")
        with open(heartbeat_file, 'w') as f:
            f.write(f"{datetime.now().isoformat()} | {banner}\n")
    except:
        pass

if __name__ == "__main__":
    main()


