#!/usr/bin/env python3
"""
Durability & capacity checks: must-pass before SAFE scale-up.
"""

import subprocess
import click
from pathlib import Path
import sys
import json

@click.command()
@click.option("--wf", required=True, help="Walk-forward results JSON file")
@click.option("--orders", help="Orders CSV file")
@click.option("--adv", help="ADV data file (parquet)")
@click.option("--fx", help="FX rates file (parquet)")
@click.option("--outdir", default="outputs/durability_capacity", help="Output directory")
@click.option("--permutations", type=int, default=500, help="Number of permutations for falsification")
@click.option("--block-len", type=int, default=10, help="Block length for bootstrap")
def main(wf: str, orders: str, adv: str, fx: str, outdir: str, permutations: int, block_len: int):
    """Run durability and capacity checks."""
    
    output_path = Path(outdir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    wf_file = Path(wf)
    
    click.echo("🔍 Running durability and capacity checks...")
    
    # Check if required files exist
    wf_dir = wf_file.parent
    post_cost_returns = wf_dir / "post_cost_returns.csv"
    scores_file = wf_dir / "scores.parquet"
    orders_file = Path(orders) if orders else wf_dir / "orders.csv"
    
    if not post_cost_returns.exists():
        click.echo(f"❌ Post-cost returns not found: {post_cost_returns}")
        return 1
    
    if not scores_file.exists():
        click.echo(f"❌ Scores file not found: {scores_file}")
        return 1
    
    if not orders_file.exists():
        click.echo(f"❌ Orders file not found: {orders_file}")
        return 1
    
    results = {}
    
    # 1. Durability falsification
    click.echo("\n🎲 Running durability falsification...")
    falsify_output = output_path / "falsify"
    falsify_output.mkdir(parents=True, exist_ok=True)
    
    cmd_falsify = [
        "python", "-m", "durability_falsification",
        "--labels", str(post_cost_returns),
        "--signals", str(scores_file),
        "--permutations", str(permutations),
        "--block-len", str(block_len),
        "--out", str(falsify_output / "report.json")
    ]
    
    result = subprocess.run(cmd_falsify, capture_output=True, text=True)
    if result.returncode != 0:
        click.echo(f"❌ Durability falsification failed: {result.stderr}")
        results["durability"] = {"status": "FAILED", "error": result.stderr}
    else:
        click.echo("✅ Durability falsification completed")
        
        # Load and check results
        try:
            with open(falsify_output / "report.json", 'r') as f:
                falsify_results = json.load(f)
            
            pass_rate = falsify_results.get("pass_rate", 0)
            results["durability"] = {
                "status": "PASS" if pass_rate >= 0.90 else "FAIL",
                "pass_rate": pass_rate,
                "threshold": 0.90
            }
            
            click.echo(f"📊 Falsification pass rate: {pass_rate:.3f} (threshold: 0.90)")
            
        except Exception as e:
            click.echo(f"⚠️ Failed to parse falsification results: {e}")
            results["durability"] = {"status": "ERROR", "error": str(e)}
    
    # 2. Capacity/AUM sweep
    click.echo("\n💰 Running capacity/AUM sweep...")
    aum_output = output_path / "aum"
    aum_output.mkdir(parents=True, exist_ok=True)
    
    cmd_aum = [
        "python", "-m", "aum_sweep",
        "--orders", str(orders_file),
        "--out", str(aum_output / "aum_report.json")
    ]
    
    # Add optional files if provided
    if adv:
        cmd_aum.extend(["--adv", adv])
    if fx:
        cmd_aum.extend(["--fx", fx])
    
    result = subprocess.run(cmd_aum, capture_output=True, text=True)
    if result.returncode != 0:
        click.echo(f"❌ AUM sweep failed: {result.stderr}")
        results["capacity"] = {"status": "FAILED", "error": result.stderr}
    else:
        click.echo("✅ AUM sweep completed")
        
        # Load and check results
        try:
            with open(aum_output / "aum_report.json", 'r') as f:
                aum_results = json.load(f)
            
            # Check key metrics
            max_aum = aum_results.get("max_aum", 0)
            safe_aum = aum_results.get("safe_aum", 0)
            adv_breaches = aum_results.get("adv_breaches_pct", 0)
            turnover = aum_results.get("turnover_pct", 0)
            
            results["capacity"] = {
                "status": "PASS" if (adv_breaches == 0 and turnover <= 3.0) else "FAIL",
                "max_aum": max_aum,
                "safe_aum": safe_aum,
                "adv_breaches_pct": adv_breaches,
                "turnover_pct": turnover,
                "thresholds": {"adv_breaches": 0, "turnover": 3.0}
            }
            
            click.echo(f"📊 Max AUM: ${max_aum:,.0f}")
            click.echo(f"📊 Safe AUM: ${safe_aum:,.0f}")
            click.echo(f"📊 ADV breaches: {adv_breaches:.1f}% (threshold: 0%)")
            click.echo(f"📊 Turnover: {turnover:.1f}% (threshold: 3%)")
            
        except Exception as e:
            click.echo(f"⚠️ Failed to parse AUM results: {e}")
            results["capacity"] = {"status": "ERROR", "error": str(e)}
    
    # 3. Generate summary report
    click.echo("\n📋 DURABILITY & CAPACITY SUMMARY:")
    click.echo("=" * 50)
    
    # Durability check
    durability_status = results.get("durability", {}).get("status", "UNKNOWN")
    durability_pass_rate = results.get("durability", {}).get("pass_rate", 0)
    
    click.echo(f"Durability Falsification: {durability_status}")
    if durability_status == "PASS":
        click.echo(f"  ✅ Pass rate: {durability_pass_rate:.3f} ≥ 0.90")
    elif durability_status == "FAIL":
        click.echo(f"  ❌ Pass rate: {durability_pass_rate:.3f} < 0.90")
    else:
        click.echo(f"  ⚠️ Status: {durability_status}")
    
    # Capacity check
    capacity_status = results.get("capacity", {}).get("status", "UNKNOWN")
    adv_breaches = results.get("capacity", {}).get("adv_breaches_pct", 0)
    turnover = results.get("capacity", {}).get("turnover_pct", 0)
    
    click.echo(f"Capacity/AUM: {capacity_status}")
    if capacity_status == "PASS":
        click.echo(f"  ✅ ADV breaches: {adv_breaches:.1f}% = 0%")
        click.echo(f"  ✅ Turnover: {turnover:.1f}% ≤ 3%")
    elif capacity_status == "FAIL":
        click.echo(f"  ❌ ADV breaches: {adv_breaches:.1f}% > 0%")
        click.echo(f"  ❌ Turnover: {turnover:.1f}% > 3%")
    else:
        click.echo(f"  ⚠️ Status: {capacity_status}")
    
    # Overall assessment
    click.echo("\n🎯 OVERALL ASSESSMENT:")
    
    durability_ok = durability_status == "PASS"
    capacity_ok = capacity_status == "PASS"
    
    if durability_ok and capacity_ok:
        click.echo("✅ READY FOR SAFE SCALE-UP")
        click.echo("   - Durability falsification: PASS")
        click.echo("   - Capacity constraints: PASS")
        overall_status = "READY"
    else:
        click.echo("❌ NOT READY FOR SAFE SCALE-UP")
        if not durability_ok:
            click.echo("   - Durability falsification: FAIL")
        if not capacity_ok:
            click.echo("   - Capacity constraints: FAIL")
        overall_status = "NOT_READY"
    
    # Save summary
    summary = {
        "overall_status": overall_status,
        "durability_ok": durability_ok,
        "capacity_ok": capacity_ok,
        "results": results,
        "timestamp": pd.Timestamp.now().isoformat()
    }
    
    summary_path = output_path / "summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    
    click.echo(f"\n📁 Results saved to: {output_path}")
    click.echo(f"📋 Summary: {summary_path}")
    
    return 0 if overall_status == "READY" else 1

if __name__ == '__main__':
    sys.exit(main())
