#!/usr/bin/env python3
"""
Sector-regime sensitivity sweep: try rule-based vs GMM and compare performance.
"""

import subprocess
import click
from pathlib import Path
import sys
import json

@click.command()
@click.option("--prices", required=True, help="PTI-safe prices file (parquet)")
@click.option("--sector-map", required=True, help="Sector mapping file (parquet)")
@click.option("--bucket", required=True, help="Combined bucket config (json)")
@click.option("--scores", required=True, help="Scores file (parquet)")
@click.option("--baseline", required=True, help="Baseline metrics file (json)")
@click.option("--outdir", default="outputs/regime_sweep", help="Output directory")
def main(prices: str, sector_map: str, bucket: str, scores: str, baseline: str, outdir: str):
    """Run sector-regime sensitivity sweep comparing rule-based vs GMM."""
    
    output_path = Path(outdir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    click.echo("🎯 Running sector-regime sensitivity sweep...")
    
    results = {}
    
    # Test both regime types
    for regime_kind in ["rule", "gmm"]:
        click.echo(f"\n📊 Testing {regime_kind.upper()} regime detection...")
        
        # Step 1: Compute sector regimes
        regimes_output = output_path / f"sector_regimes_{regime_kind}.parquet"
        cmd_regimes = [
            "python", "-m", "alpha_lab.cli.compute_sector_regimes",
            "--prices", prices,
            "--sector-map", sector_map,
            "--out", str(regimes_output)
        ]
        
        # Add --no-gmm flag for rule-based
        if regime_kind == "rule":
            cmd_regimes.append("--no-gmm")
        
        result = subprocess.run(cmd_regimes, capture_output=True, text=True)
        if result.returncode != 0:
            click.echo(f"❌ {regime_kind} regime computation failed: {result.stderr}")
            continue
        
        click.echo(f"✅ {regime_kind} regimes computed")
        
        # Step 2: Run walk-forward with this regime
        wf_output = output_path / f"wf_{regime_kind}"
        wf_output.mkdir(parents=True, exist_ok=True)
        cmd_wf = [
            "python", "-m", "alpha_lab.cli.run_wf",
            "--bucket", bucket,
            "--scores", scores,
            "--prices", prices,
            "--sector-regimes", str(regimes_output),
            "--out", str(wf_output)
        ]
        
        result = subprocess.run(cmd_wf, capture_output=True, text=True)
        if result.returncode != 0:
            click.echo(f"❌ {regime_kind} walk-forward failed: {result.stderr}")
            continue
        
        click.echo(f"✅ {regime_kind} walk-forward completed")
        
        # Step 3: Evaluate gate
        gate_output = output_path / f"GATE_{regime_kind.upper()}.md"
        cmd_gate = [
            "python", "gates/phase3_5_gate.py",
            "--profile", "staging",
            "--wf", str(wf_output / "aggregated_results.json"),
            "--baseline", baseline,
            "--out", str(gate_output)
        ]
        
        result = subprocess.run(cmd_gate, capture_output=True, text=True)
        if result.returncode != 0:
            click.echo(f"❌ {regime_kind} gate evaluation failed: {result.stderr}")
            continue
        
        click.echo(f"✅ {regime_kind} gate evaluation completed")
        
        # Step 4: Extract key metrics for comparison
        try:
            with open(wf_output / "aggregated_results.json", 'r') as f:
                wf_results = json.load(f)
            
            metrics = wf_results.get("aggregated_metrics", {})
            results[regime_kind] = {
                "ic_ir_60": metrics.get("ic_ir_60", {}).get("mean", 0),
                "precision_at_k7": metrics.get("precision_at_k7", {}).get("mean", 0),
                "turnover": metrics.get("turnover", {}).get("mean", 0),
                "deflated_sharpe": metrics.get("deflated_sharpe", {}).get("mean", 0),
                "min_symbols_daily": metrics.get("min_symbols_daily", {}).get("mean", 0)
            }
            
        except Exception as e:
            click.echo(f"❌ Failed to extract metrics for {regime_kind}: {e}")
            continue
    
    # Step 5: Compare results
    click.echo("\n📊 REGIME SENSITIVITY COMPARISON:")
    click.echo("=" * 60)
    
    if not results:
        click.echo("❌ No results to compare")
        return 1
    
    # Print comparison table
    click.echo(f"{'Metric':<20} {'Rule':<12} {'GMM':<12} {'Winner':<10}")
    click.echo("-" * 60)
    
    for metric in ["ic_ir_60", "precision_at_k7", "deflated_sharpe"]:
        rule_val = results.get("rule", {}).get(metric, 0)
        gmm_val = results.get("gmm", {}).get(metric, 0)
        
        if rule_val > gmm_val:
            winner = "RULE"
        elif gmm_val > rule_val:
            winner = "GMM"
        else:
            winner = "TIE"
        
        click.echo(f"{metric:<20} {rule_val:<12.3f} {gmm_val:<12.3f} {winner:<10}")
    
    # Turnover (lower is better)
    rule_turnover = results.get("rule", {}).get("turnover", 0)
    gmm_turnover = results.get("gmm", {}).get("turnover", 0)
    
    if rule_turnover < gmm_turnover:
        turnover_winner = "RULE"
    elif gmm_turnover < rule_turnover:
        turnover_winner = "GMM"
    else:
        turnover_winner = "TIE"
    
    click.echo(f"{'turnover':<20} {rule_turnover:<12.3f} {gmm_turnover:<12.3f} {turnover_winner:<10}")
    
    # Coverage check
    rule_coverage = results.get("rule", {}).get("min_symbols_daily", 0)
    gmm_coverage = results.get("gmm", {}).get("min_symbols_daily", 0)
    
    click.echo(f"{'min_symbols_daily':<20} {rule_coverage:<12.0f} {gmm_coverage:<12.0f} {'BOTH' if min(rule_coverage, gmm_coverage) >= 100 else 'FAIL'}")
    
    # Recommendation
    click.echo("\n🎯 RECOMMENDATION:")
    
    # Check if both meet minimum requirements
    rule_ok = (rule_coverage >= 100 and 
               results.get("rule", {}).get("ic_ir_60", 0) >= 0.50 and
               results.get("rule", {}).get("deflated_sharpe", 0) >= 0.20)
    
    gmm_ok = (gmm_coverage >= 100 and 
              results.get("gmm", {}).get("ic_ir_60", 0) >= 0.50 and
              results.get("gmm", {}).get("deflated_sharpe", 0) >= 0.20)
    
    if rule_ok and gmm_ok:
        # Both pass, choose based on performance
        rule_score = (results.get("rule", {}).get("ic_ir_60", 0) + 
                     results.get("rule", {}).get("precision_at_k7", 0) - 
                     results.get("rule", {}).get("turnover", 0))
        
        gmm_score = (results.get("gmm", {}).get("ic_ir_60", 0) + 
                    results.get("gmm", {}).get("precision_at_k7", 0) - 
                    results.get("gmm", {}).get("turnover", 0))
        
        if rule_score > gmm_score:
            click.echo("✅ Use RULE-based regimes (better performance)")
        else:
            click.echo("✅ Use GMM-based regimes (better performance)")
            
    elif rule_ok:
        click.echo("✅ Use RULE-based regimes (only one meeting requirements)")
    elif gmm_ok:
        click.echo("✅ Use GMM-based regimes (only one meeting requirements)")
    else:
        click.echo("❌ Neither regime type meets minimum requirements")
        click.echo("   - Check universe coverage and data quality")
        click.echo("   - Consider expanding universe or adjusting thresholds")
        return 1
    
    click.echo(f"\n📁 Results saved to: {output_path}")
    return 0

if __name__ == '__main__':
    sys.exit(main())




