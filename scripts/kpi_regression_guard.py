#!/usr/bin/env python3
"""
KPI Regression Guard - Compares current KPIs against baseline.

Used in CI pipeline to detect KPI regressions.
"""

import argparse
import json
import sys
from pathlib import Path
import pandas as pd


def load_kpis(file_path: Path) -> dict:
    """Load KPIs from JSON file."""
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading KPIs from {file_path}: {e}")
        return {}


def compare_kpis(baseline: dict, current: dict, threshold: float = 0.05) -> dict:
    """Compare current KPIs against baseline."""
    comparison = {
        'regressions': [],
        'improvements': [],
        'unchanged': [],
        'summary': {}
    }
    
    # Key metrics to compare
    metrics = ['alpha_ar', 'sharpe', 'max_dd', 'calmar', 'total_return']
    
    for metric in metrics:
        if metric in baseline and metric in current:
            baseline_val = baseline[metric]
            current_val = current[metric]
            
            if baseline_val == 0:
                change_pct = 0
            else:
                change_pct = (current_val - baseline_val) / abs(baseline_val)
            
            comparison['summary'][metric] = {
                'baseline': baseline_val,
                'current': current_val,
                'change_pct': change_pct
            }
            
            if abs(change_pct) > threshold:
                if change_pct < 0:
                    comparison['regressions'].append({
                        'metric': metric,
                        'baseline': baseline_val,
                        'current': current_val,
                        'change_pct': change_pct
                    })
                else:
                    comparison['improvements'].append({
                        'metric': metric,
                        'baseline': baseline_val,
                        'current': current_val,
                        'change_pct': change_pct
                    })
            else:
                comparison['unchanged'].append({
                    'metric': metric,
                    'baseline': baseline_val,
                    'current': current_val,
                    'change_pct': change_pct
                })
    
    return comparison


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="KPI Regression Guard")
    parser.add_argument("--baseline", required=True, help="Baseline KPIs directory")
    parser.add_argument("--current", required=True, help="Current KPIs directory")
    parser.add_argument("--threshold", type=float, default=0.05, help="Regression threshold")
    parser.add_argument("--outdir", default="outputs/kpi_diffs", help="Output directory")
    
    args = parser.parse_args()
    
    baseline_dir = Path(args.baseline)
    current_dir = Path(args.current)
    outdir = Path(args.outdir)
    
    # Create output directory
    outdir.mkdir(parents=True, exist_ok=True)
    
    # Load baseline KPIs
    baseline_file = baseline_dir / "KPIS.json"
    baseline_kpis = load_kpis(baseline_file)
    
    if not baseline_kpis:
        print(f"❌ No baseline KPIs found in {baseline_file}")
        sys.exit(1)
    
    # Load current KPIs
    current_file = current_dir / "KPIS.json"
    current_kpis = load_kpis(current_file)
    
    if not current_kpis:
        print(f"❌ No current KPIs found in {current_file}")
        sys.exit(1)
    
    # Compare KPIs
    comparison = compare_kpis(baseline_kpis, current_kpis, args.threshold)
    
    # Save comparison results
    with open(outdir / "comparison.json", 'w') as f:
        json.dump(comparison, f, indent=2)
    
    # Create summary report
    summary_file = outdir / "summary.md"
    with open(summary_file, 'w') as f:
        f.write("# KPI Regression Summary\n\n")
        
        if comparison['regressions']:
            f.write("## ❌ Regressions Detected\n\n")
            for reg in comparison['regressions']:
                f.write(f"- **{reg['metric']}**: {reg['baseline']:.3f} → {reg['current']:.3f} ({reg['change_pct']:.1%})\n")
            f.write("\n")
        
        if comparison['improvements']:
            f.write("## ✅ Improvements\n\n")
            for imp in comparison['improvements']:
                f.write(f"- **{imp['metric']}**: {imp['baseline']:.3f} → {imp['current']:.3f} ({imp['change_pct']:.1%})\n")
            f.write("\n")
        
        if comparison['unchanged']:
            f.write("## ➡️ Unchanged\n\n")
            for unc in comparison['unchanged']:
                f.write(f"- **{unc['metric']}**: {unc['baseline']:.3f} → {unc['current']:.3f} ({unc['change_pct']:.1%})\n")
            f.write("\n")
        
        f.write("## Summary\n\n")
        f.write(f"- **Regressions:** {len(comparison['regressions'])}\n")
        f.write(f"- **Improvements:** {len(comparison['improvements'])}\n")
        f.write(f"- **Unchanged:** {len(comparison['unchanged'])}\n")
        f.write(f"- **Threshold:** {args.threshold:.1%}\n")
    
    # Check for regressions
    if comparison['regressions']:
        print(f"❌ {len(comparison['regressions'])} KPI regressions detected")
        for reg in comparison['regressions']:
            print(f"  - {reg['metric']}: {reg['baseline']:.3f} → {reg['current']:.3f} ({reg['change_pct']:.1%})")
        
        print(f"\n📊 Detailed report: {summary_file}")
        sys.exit(1)
    else:
        print("✅ No KPI regressions detected")
        print(f"📊 Report: {summary_file}")
        sys.exit(0)


if __name__ == "__main__":
    main()




