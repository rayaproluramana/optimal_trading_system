#!/usr/bin/env python3
"""
Simple triage analysis for the current data setup.
Since we only have 5 symbols, we'll analyze overall performance and suggest improvements.
"""

import pandas as pd
import numpy as np
import click
import json
from pathlib import Path
from scipy.stats import kendalltau

def load_and_analyze_data(scores_file: Path, returns_file: Path) -> dict:
    """Load and analyze the current data."""
    scores_df = pd.read_parquet(scores_file)
    returns_df = pd.read_parquet(returns_file)
    
    # Merge data
    merged = scores_df.merge(returns_df, on=['date', 'symbol'], how='inner')
    
    # Calculate overall IC
    overall_ic = kendalltau(merged['score'], merged['return'])[0]
    
    # Calculate daily IC
    daily_ics = []
    for date in merged['date'].unique():
        date_data = merged[merged['date'] == date]
        if len(date_data) >= 3:
            ic = kendalltau(date_data['score'], date_data['return'])[0]
            if not np.isnan(ic):
                daily_ics.append(ic)
    
    # Calculate IC-IR
    if daily_ics:
        ic_mean = np.mean(daily_ics)
        ic_std = np.std(daily_ics)
        ic_ir = ic_mean / (ic_std + 1e-9) * np.sqrt(252)  # Annualized
    else:
        ic_mean = ic_std = ic_ir = 0.0
    
    # Calculate P@K metrics
    p_at_k_metrics = {}
    for k in [1, 2, 3, 4, 5]:
        p_at_k_values = []
        for date in merged['date'].unique():
            date_data = merged[merged['date'] == date]
            if len(date_data) >= k:
                top_k = date_data.nlargest(k, 'score')
                avg_return = top_k['return'].mean()
                p_at_k_values.append(avg_return)
        
        if p_at_k_values:
            p_at_k_metrics[f'p_at_{k}'] = np.mean(p_at_k_values)
        else:
            p_at_k_metrics[f'p_at_{k}'] = 0.0
    
    return {
        'overall_ic': overall_ic,
        'daily_ic_mean': ic_mean,
        'daily_ic_std': ic_std,
        'ic_ir': ic_ir,
        'n_days': len(daily_ics),
        'n_observations': len(merged),
        'p_at_k_metrics': p_at_k_metrics,
        'symbols': merged['symbol'].unique().tolist()
    }

def generate_recommendations(analysis: dict) -> dict:
    """Generate recommendations based on analysis."""
    recommendations = {
        'data_issues': [],
        'signal_improvements': [],
        'universe_expansion': [],
        'preprocessing_suggestions': []
    }
    
    # Data issues
    if analysis['n_observations'] < 1000:
        recommendations['data_issues'].append({
            'issue': 'Limited data',
            'description': f'Only {analysis["n_observations"]} observations',
            'solution': 'Expand universe to 50-100 symbols for better statistics'
        })
    
    if analysis['n_days'] < 100:
        recommendations['data_issues'].append({
            'issue': 'Short time series',
            'description': f'Only {analysis["n_days"]} days of data',
            'solution': 'Extend backfill to 3-5 years for robust analysis'
        })
    
    # Signal improvements
    if abs(analysis['overall_ic']) < 0.01:
        recommendations['signal_improvements'].append({
            'issue': 'Low overall IC',
            'description': f'Overall IC: {analysis["overall_ic"]:.4f}',
            'solution': 'Implement sector-neutral rankit transform and winsorization'
        })
    
    if analysis['ic_ir'] < 0.5:
        recommendations['signal_improvements'].append({
            'issue': 'Low IC-IR',
            'description': f'IC-IR: {analysis["ic_ir"]:.4f}',
            'solution': 'Add event alignment and PIT-safe preprocessing'
        })
    
    # Universe expansion
    if len(analysis['symbols']) < 20:
        recommendations['universe_expansion'].append({
            'issue': 'Small universe',
            'description': f'Only {len(analysis["symbols"])} symbols',
            'solution': 'Expand to top 200 NSE stocks by ADV with PTI membership'
        })
    
    # Preprocessing suggestions
    recommendations['preprocessing_suggestions'] = [
        {
            'step': 'Sector-neutral z-scoring',
            'description': 'Z-score within GICS sectors before cross-sectional ranking',
            'expected_lift': '+0.01-0.02 IC'
        },
        {
            'step': 'Rankit transform',
            'description': 'Apply Blom rankit transform to stabilize IC',
            'expected_lift': '+0.005-0.01 IC'
        },
        {
            'step': 'Winsorization',
            'description': 'Winsorize scores at 1-99% to reduce tail noise',
            'expected_lift': '+0.005 IC'
        },
        {
            'step': 'Event alignment',
            'description': 'Align fundamental signals with earnings events (t+1 rebalance)',
            'expected_lift': '+0.01-0.02 IC'
        },
        {
            'step': 'Revision momentum',
            'description': 'Add EPS/recommendation revision signals',
            'expected_lift': '+0.01-0.02 IC'
        }
    ]
    
    return recommendations

@click.command()
@click.option('--scores', required=True, help='Scores parquet file')
@click.option('--returns', required=True, help='Forward returns parquet file')
@click.option('--out', required=True, help='Output directory')
def main(scores, returns, out):
    """Run simple triage analysis."""
    click.echo("🔍 Running simple triage analysis...")
    
    # Create output directory
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    # Load and analyze data
    scores_file = Path(scores)
    returns_file = Path(returns)
    
    if not scores_file.exists():
        click.echo(f"❌ Scores file not found: {scores_file}")
        return 1
    
    if not returns_file.exists():
        click.echo(f"❌ Returns file not found: {returns_file}")
        return 1
    
    click.echo("📊 Analyzing data...")
    analysis = load_and_analyze_data(scores_file, returns_file)
    
    # Generate recommendations
    recommendations = generate_recommendations(analysis)
    
    # Save results
    with open(out_dir / 'triage_analysis.json', 'w') as f:
        json.dump(analysis, f, indent=2, default=str)
    
    with open(out_dir / 'triage_recommendations.json', 'w') as f:
        json.dump(recommendations, f, indent=2)
    
    # Print summary
    click.echo("\n📋 Triage Analysis Summary:")
    click.echo(f"   Overall IC: {analysis['overall_ic']:.4f}")
    click.echo(f"   Daily IC Mean: {analysis['daily_ic_mean']:.4f}")
    click.echo(f"   Daily IC Std: {analysis['daily_ic_std']:.4f}")
    click.echo(f"   IC-IR: {analysis['ic_ir']:.4f}")
    click.echo(f"   Number of Days: {analysis['n_days']}")
    click.echo(f"   Total Observations: {analysis['n_observations']}")
    click.echo(f"   Symbols: {', '.join(analysis['symbols'])}")
    
    click.echo("\n📈 P@K Metrics:")
    for k, value in analysis['p_at_k_metrics'].items():
        click.echo(f"   {k}: {value:.4f}")
    
    click.echo("\n⚠️  Issues Identified:")
    for issue in recommendations['data_issues']:
        click.echo(f"   - {issue['issue']}: {issue['description']}")
        click.echo(f"     Solution: {issue['solution']}")
    
    click.echo("\n🔧 Signal Improvements:")
    for improvement in recommendations['signal_improvements']:
        click.echo(f"   - {improvement['issue']}: {improvement['description']}")
        click.echo(f"     Solution: {improvement['solution']}")
    
    click.echo("\n📊 Preprocessing Suggestions:")
    for suggestion in recommendations['preprocessing_suggestions']:
        click.echo(f"   - {suggestion['step']}: {suggestion['description']}")
        click.echo(f"     Expected lift: {suggestion['expected_lift']}")
    
    click.echo(f"\n💾 Results saved to: {out_dir}")
    click.echo("   - triage_analysis.json")
    click.echo("   - triage_recommendations.json")
    
    return 0

if __name__ == '__main__':
    main()




