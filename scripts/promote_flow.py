#!/usr/bin/env python3
"""
Strict promote flow: TEST → STAGING → PROD with evidence logging.
"""

import subprocess
import click
from pathlib import Path
import sys
import json
import pandas as pd
from datetime import datetime, timedelta

@click.command()
@click.option("--from", "from_profile", default="TEST", help="Current profile (TEST/STAGING/PROD)")
@click.option("--to", "to_profile", help="Target profile (STAGING/PROD)")
@click.option("--wf", help="Walk-forward results JSON file")
@click.option("--baseline", help="Baseline metrics file (json)")
@click.option("--outdir", default="outputs/promote_flow", help="Output directory")
@click.option("--min-weeks", type=int, default=4, help="Minimum weeks of evidence required")
@click.option("--require-green", is_flag=True, help="Require green status for promotion")
def main(from_profile: str, to_profile: str, wf: str, baseline: str, outdir: str, min_weeks: int, require_green: bool):
    """Run strict promote flow with evidence logging."""
    
    output_path = Path(outdir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    click.echo("🚀 Running strict promote flow...")
    
    # Use provided paths or defaults
    if wf:
        aggregated_results = Path(wf)
    else:
        # Default path based on from_profile
        aggregated_results = Path(f"outputs/{from_profile.lower()}_run/wf/aggregated_results.json")
    
    if not aggregated_results.exists():
        click.echo(f"❌ Aggregated results not found: {aggregated_results}")
        return 1
    
    # Load current results
    try:
        with open(aggregated_results, 'r') as f:
            current_results = json.load(f)
        
        if baseline:
            with open(baseline, 'r') as f:
                baseline_metrics = json.load(f)
        else:
            # Default baseline
            baseline_metrics = {
                "ic_mean": 0.01, "ic_ir60": 0.1, "dsharpe": 0.05, 
                "p_at_k": 0.5, "turnover": 0.02, "ulcer": 0.05, "maxdd": 0.1
            }
            
    except Exception as e:
        click.echo(f"❌ Failed to load results: {e}")
        return 1
    
    # Extract key metrics
    metrics = current_results.get("aggregated_metrics", {})
    
    current_ic_ir = metrics.get("ic_ir_60", {}).get("mean", 0)
    current_p_at_k = metrics.get("precision_at_k7", {}).get("mean", 0)
    current_dsharpe = metrics.get("deflated_sharpe", {}).get("mean", 0)
    current_wf_pass = metrics.get("wf_pass_rate", {}).get("mean", 0)
    current_turnover = metrics.get("turnover", {}).get("mean", 0)
    current_min_symbols = metrics.get("min_symbols_daily", {}).get("mean", 0)
    
    baseline_ic_ir = baseline_metrics.get("ic_ir60", 0)
    baseline_p_at_k = baseline_metrics.get("p_at_k", 0)
    
    # Define promotion criteria
    criteria = {
        "TEST": {
            "ic_ir_60": 0.15,
            "p_at_k_lift": 0.02,
            "dsharpe": 0.10,
            "wf_pass": 0.60,
            "min_symbols": 50
        },
        "STAGING": {
            "ic_ir_60": 0.50,
            "p_at_k_lift": 0.08,
            "dsharpe": 0.20,
            "wf_pass": 0.80,
            "min_symbols": 100
        },
        "PROD": {
            "ic_ir_60": 0.75,
            "p_at_k_lift": 0.12,
            "dsharpe": 0.30,
            "wf_pass": 0.85,
            "min_symbols": 150
        }
    }
    
    # Evaluate current profile
    profile_criteria = criteria[from_profile]
    
    checks = {
        "ic_ir_60": current_ic_ir >= profile_criteria["ic_ir_60"],
        "p_at_k_lift": (current_p_at_k - baseline_p_at_k) >= profile_criteria["p_at_k_lift"],
        "dsharpe": current_dsharpe >= profile_criteria["dsharpe"],
        "wf_pass": current_wf_pass >= profile_criteria["wf_pass"],
        "min_symbols": current_min_symbols >= profile_criteria["min_symbols"]
    }
    
    # Check if current profile passes
    current_passes = all(checks.values())
    
    click.echo(f"\n📊 CURRENT PROFILE: {from_profile}")
    click.echo("=" * 40)
    
    for check, passed in checks.items():
        status = "✅" if passed else "❌"
        threshold = profile_criteria[check]
        current_val = {
            "ic_ir_60": current_ic_ir,
            "p_at_k_lift": current_p_at_k - baseline_p_at_k,
            "dsharpe": current_dsharpe,
            "wf_pass": current_wf_pass,
            "min_symbols": current_min_symbols
        }[check]
        
        click.echo(f"{status} {check}: {current_val:.3f} {'≥' if passed else '<'} {threshold:.3f}")
    
    # Determine next action
    if from_profile == "TEST":
        if current_passes:
            next_profile = "STAGING"
            action = "PROMOTE_TO_STAGING"
        else:
            next_profile = "TEST"
            action = "STAY_IN_TEST"
    
    elif from_profile == "STAGING":
        if current_passes:
            # Check if we have enough evidence weeks
            evidence_file = output_path / "staging_evidence.json"
            if evidence_file.exists():
                with open(evidence_file, 'r') as f:
                    evidence_data = json.load(f)
                
                evidence_start = datetime.fromisoformat(evidence_data["start_date"])
                weeks_elapsed = (datetime.now() - evidence_start).days / 7
                
                if weeks_elapsed >= min_weeks:
                    next_profile = "PROD"
                    action = "PROMOTE_TO_PROD"
                else:
                    next_profile = "STAGING"
                    action = "CONTINUE_STAGING_EVIDENCE"
            else:
                # Start evidence collection
                evidence_data = {
                    "start_date": datetime.now().isoformat(),
                    "weeks_required": min_weeks,
                    "weeks_elapsed": 0
                }
                with open(evidence_file, 'w') as f:
                    json.dump(evidence_data, f, indent=2)
                
                next_profile = "STAGING"
                action = "START_STAGING_EVIDENCE"
        else:
            next_profile = "TEST"
            action = "DEMOTE_TO_TEST"
    
    elif from_profile == "PROD":
        if current_passes:
            next_profile = "PROD"
            action = "STAY_IN_PROD"
        else:
            next_profile = "STAGING"
            action = "DEMOTE_TO_STAGING"
    
    # Generate promotion report
    click.echo(f"\n🎯 PROMOTION DECISION: {action}")
    click.echo("=" * 40)
    
    if action == "PROMOTE_TO_STAGING":
        click.echo("✅ READY FOR STAGING PROMOTION")
        click.echo("   - All TEST criteria met")
        click.echo("   - Begin evidence collection period")
        
    elif action == "PROMOTE_TO_PROD":
        click.echo("✅ READY FOR PROD PROMOTION")
        click.echo("   - All STAGING criteria met")
        click.echo(f"   - Evidence period completed ({min_weeks} weeks)")
        
    elif action == "CONTINUE_STAGING_EVIDENCE":
        weeks_elapsed = (datetime.now() - datetime.fromisoformat(evidence_data["start_date"])).days / 7
        weeks_remaining = min_weeks - weeks_elapsed
        click.echo(f"⏳ CONTINUE STAGING EVIDENCE")
        click.echo(f"   - All STAGING criteria met")
        click.echo(f"   - Evidence period: {weeks_elapsed:.1f}/{min_weeks} weeks")
        click.echo(f"   - {weeks_remaining:.1f} weeks remaining")
        
    elif action == "START_STAGING_EVIDENCE":
        click.echo("📝 START STAGING EVIDENCE COLLECTION")
        click.echo("   - All STAGING criteria met")
        click.echo(f"   - Begin {min_weeks}-week evidence period")
        
    elif action == "DEMOTE_TO_TEST":
        click.echo("❌ DEMOTE TO TEST")
        click.echo("   - STAGING criteria not met")
        click.echo("   - Return to TEST for improvements")
        
    elif action == "DEMOTE_TO_STAGING":
        click.echo("❌ DEMOTE TO STAGING")
        click.echo("   - PROD criteria not met")
        click.echo("   - Return to STAGING for improvements")
        
    else:
        click.echo("⏸️ STAY IN CURRENT PROFILE")
        click.echo(f"   - {from_profile} criteria not met")
        click.echo("   - Continue improvements")
    
    # Save promotion decision
    decision = {
        "timestamp": datetime.now().isoformat(),
        "current_profile": from_profile,
        "next_profile": next_profile,
        "action": action,
        "current_metrics": {
            "ic_ir_60": current_ic_ir,
            "p_at_k": current_p_at_k,
            "p_at_k_lift": current_p_at_k - baseline_p_at_k,
            "dsharpe": current_dsharpe,
            "wf_pass": current_wf_pass,
            "turnover": current_turnover,
            "min_symbols": current_min_symbols
        },
        "checks": checks,
        "criteria": profile_criteria
    }
    
    decision_path = output_path / f"promotion_decision_{from_profile.lower()}.json"
    with open(decision_path, 'w') as f:
        json.dump(decision, f, indent=2)
    
    # Generate gate evaluation for next profile
    if action in ["PROMOTE_TO_STAGING", "PROMOTE_TO_PROD"]:
        click.echo(f"\n🚪 Evaluating gate for {next_profile}...")
        
        gate_output = output_path / f"GATE_{next_profile}.md"
        cmd_gate = [
            "python", "gates/phase3_5_gate.py",
            "--profile", next_profile.lower(),
            "--metrics", str(aggregated_results),
            "--baseline", baseline,
            "--out", str(gate_output)
        ]
        
        result = subprocess.run(cmd_gate, capture_output=True, text=True)
        if result.returncode != 0:
            click.echo(f"❌ Gate evaluation failed: {result.stderr}")
        else:
            click.echo(f"✅ Gate evaluation completed: {gate_output}")
    
    click.echo(f"\n📁 Results saved to: {output_path}")
    click.echo(f"📋 Decision: {decision_path}")
    
    return 0 if current_passes else 1

if __name__ == '__main__':
    sys.exit(main())
