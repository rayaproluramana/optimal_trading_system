#!/usr/bin/env python3
"""
Microstate IC analysis for triage.
Analyzes performance by market microstates (BENIGN/NORMAL/STRESSED) and suggests gating.
"""

import pandas as pd
import numpy as np
import click
import json
from pathlib import Path
import seaborn as sns
import matplotlib.pyplot as plt
from scipy.stats import kendalltau
from datetime import datetime, timedelta

def load_scores_and_returns(scores_file: Path, returns_file: Path) -> tuple:
    """Load scores and forward returns."""
    scores_df = pd.read_parquet(scores_file)
    returns_df = pd.read_parquet(returns_file)
    
    # Merge on date and symbol
    merged = scores_df.merge(returns_df, on=['date', 'symbol'], how='inner')
    return merged

def classify_microstate(date: str, market_data: dict = None) -> str:
    """Classify market microstate for a given date."""
    if market_data is None:
        # Default classification based on date patterns
        # This is a simplified version - in practice, you'd use VIX, volume, volatility, etc.
        date_obj = pd.to_datetime(date)
        
        # Simulate microstate based on day of week and month
        if date_obj.weekday() in [0, 4]:  # Monday/Friday
            return 'STRESSED'
        elif date_obj.month in [3, 6, 9, 12]:  # Quarter ends
            return 'STRESSED'
        elif date_obj.day <= 5:  # Month start
            return 'BENIGN'
        else:
            return 'NORMAL'
    
    # Use provided market data
    if date in market_data:
        vix = market_data[date].get('vix', 20)
        volume_ratio = market_data[date].get('volume_ratio', 1.0)
        volatility = market_data[date].get('volatility', 0.02)
        
        if vix > 30 or volume_ratio > 2.0 or volatility > 0.05:
            return 'STRESSED'
        elif vix < 15 and volume_ratio < 0.8 and volatility < 0.015:
            return 'BENIGN'
        else:
            return 'NORMAL'
    
    return 'NORMAL'

def calculate_microstate_ic(scores_returns_df: pd.DataFrame, market_data: dict = None) -> pd.DataFrame:
    """Calculate IC by market microstate."""
    # Add microstate information
    scores_returns_df['microstate'] = scores_returns_df['date'].apply(
        lambda x: classify_microstate(str(x), market_data)
    )
    
    # Calculate daily IC by microstate
    microstate_ic_results = []
    
    for date in scores_returns_df['date'].unique():
        date_data = scores_returns_df[scores_returns_df['date'] == date]
        
        for microstate in date_data['microstate'].unique():
            if pd.isna(microstate):
                continue
                
            microstate_data = date_data[date_data['microstate'] == microstate]
            if len(microstate_data) < 3:  # Need minimum observations
                continue
            
            scores = microstate_data['score'].values
            returns = microstate_data['return'].values
            
            # Calculate Kendall tau
            if len(scores) >= 3:
                tau, p_val = kendalltau(scores, returns)
                if not np.isnan(tau):
                    microstate_ic_results.append({
                        'date': date,
                        'microstate': microstate,
                        'ic': tau,
                        'p_value': p_val,
                        'n_obs': len(scores)
                    })
    
    return pd.DataFrame(microstate_ic_results)

def create_microstate_analysis(microstate_ic_df: pd.DataFrame, output_dir: Path):
    """Create microstate analysis charts and statistics."""
    # Calculate microstate-level statistics
    microstate_stats = microstate_ic_df.groupby('microstate').agg({
        'ic': ['mean', 'std', 'count'],
        'p_value': lambda x: (x < 0.05).mean(),  # Significance rate
        'n_obs': 'mean'
    }).round(4)
    
    microstate_stats.columns = ['ic_mean', 'ic_std', 'n_days', 'sig_rate', 'avg_obs_per_day']
    microstate_stats = microstate_stats.reindex(['BENIGN', 'NORMAL', 'STRESSED'])
    
    # Create visualization
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 6))
    
    # IC by microstate
    colors = ['#2E8B57', '#4682B4', '#DC143C']  # Green, Blue, Red
    microstate_stats['ic_mean'].plot(kind='bar', ax=ax1, color=colors)
    ax1.set_title('Average IC by Market Microstate')
    ax1.set_ylabel('IC (Kendall tau)')
    ax1.set_xlabel('Market Microstate')
    ax1.axhline(y=0, color='black', linestyle='--', alpha=0.5)
    ax1.tick_params(axis='x', rotation=45)
    
    # Significance rate by microstate
    microstate_stats['sig_rate'].plot(kind='bar', ax=ax2, color=colors)
    ax2.set_title('Significance Rate by Market Microstate')
    ax2.set_ylabel('Significance Rate')
    ax2.set_xlabel('Market Microstate')
    ax2.axhline(y=0.05, color='red', linestyle='--', alpha=0.5, label='5% threshold')
    ax2.tick_params(axis='x', rotation=45)
    ax2.legend()
    
    # Number of observations by microstate
    microstate_stats['avg_obs_per_day'].plot(kind='bar', ax=ax3, color=colors)
    ax3.set_title('Average Observations per Day by Microstate')
    ax3.set_ylabel('Average Observations')
    ax3.set_xlabel('Market Microstate')
    ax3.tick_params(axis='x', rotation=45)
    
    plt.tight_layout()
    plt.savefig(output_dir / 'microstate_analysis.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Save statistics
    microstate_stats.to_csv(output_dir / 'microstate_stats.csv')
    
    return microstate_stats

def generate_microstate_gating_recommendations(microstate_stats: pd.DataFrame) -> dict:
    """Generate microstate gating recommendations."""
    recommendations = {
        'gating_rules': {},
        'k_adjustments': {},
        'signal_thresholds': {}
    }
    
    for microstate in microstate_stats.index:
        ic_mean = microstate_stats.loc[microstate, 'ic_mean']
        sig_rate = microstate_stats.loc[microstate, 'sig_rate']
        
        if microstate == 'STRESSED':
            # Gate fund trades in STRESSED conditions
            recommendations['gating_rules'][microstate] = {
                'gate_fund_trades': True,
                'gate_reason': f'Poor IC performance: {ic_mean:.4f}',
                'alternative': 'Use price-only signals'
            }
            
            # Tighten K bounds
            recommendations['k_adjustments'][microstate] = {
                'k_multiplier': 0.5,
                'reason': 'Reduce exposure in stressed markets'
            }
            
            # Increase signal thresholds
            recommendations['signal_thresholds'][microstate] = {
                'min_ic': 0.01,
                'min_sig_rate': 0.4,
                'reason': 'Higher standards for stressed markets'
            }
            
        elif microstate == 'BENIGN':
            # Relax constraints in BENIGN conditions
            recommendations['gating_rules'][microstate] = {
                'gate_fund_trades': False,
                'gate_reason': None,
                'alternative': 'Full signal set available'
            }
            
            # Relax K bounds
            recommendations['k_adjustments'][microstate] = {
                'k_multiplier': 1.2,
                'reason': 'Increase exposure in benign markets'
            }
            
            # Lower signal thresholds
            recommendations['signal_thresholds'][microstate] = {
                'min_ic': -0.005,
                'min_sig_rate': 0.2,
                'reason': 'Lower standards for benign markets'
            }
            
        else:  # NORMAL
            # Standard rules
            recommendations['gating_rules'][microstate] = {
                'gate_fund_trades': False,
                'gate_reason': None,
                'alternative': 'Standard signal set'
            }
            
            # Standard K bounds
            recommendations['k_adjustments'][microstate] = {
                'k_multiplier': 1.0,
                'reason': 'Standard exposure'
            }
            
            # Standard signal thresholds
            recommendations['signal_thresholds'][microstate] = {
                'min_ic': 0.0,
                'min_sig_rate': 0.3,
                'reason': 'Standard thresholds'
            }
    
    return recommendations

@click.command()
@click.option('--scores', required=True, help='Scores parquet file')
@click.option('--returns', required=True, help='Forward returns parquet file')
@click.option('--market-data', help='Market data JSON file (VIX, volume, volatility)')
@click.option('--out', required=True, help='Output directory')
def main(scores, returns, market_data, out):
    """Run microstate IC analysis."""
    click.echo("🔍 Running microstate IC analysis...")
    
    # Create output directory
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    # Load data
    scores_file = Path(scores)
    returns_file = Path(returns)
    
    if not scores_file.exists():
        click.echo(f"❌ Scores file not found: {scores_file}")
        return 1
    
    if not returns_file.exists():
        click.echo(f"❌ Returns file not found: {returns_file}")
        return 1
    
    # Load market data
    mkt_data = None
    if market_data and Path(market_data).exists():
        with open(market_data, 'r') as f:
            mkt_data = json.load(f)
    
    # Load and merge data
    click.echo("📊 Loading scores and returns...")
    merged_df = load_scores_and_returns(scores_file, returns_file)
    click.echo(f"   Merged {len(merged_df)} observations")
    
    # Calculate microstate IC
    click.echo("🧮 Calculating microstate IC...")
    microstate_ic_df = calculate_microstate_ic(merged_df, mkt_data)
    click.echo(f"   Calculated IC for {len(microstate_ic_df)} microstate-date combinations")
    
    # Create analysis
    click.echo("📈 Creating microstate analysis...")
    microstate_stats = create_microstate_analysis(microstate_ic_df, out_dir)
    
    # Generate gating recommendations
    recommendations = generate_microstate_gating_recommendations(microstate_stats)
    
    # Save recommendations
    with open(out_dir / 'microstate_gating_recommendations.json', 'w') as f:
        json.dump(recommendations, f, indent=2)
    
    # Print summary
    click.echo("\n📋 Microstate IC Analysis Summary:")
    for microstate in microstate_stats.index:
        ic_mean = microstate_stats.loc[microstate, 'ic_mean']
        sig_rate = microstate_stats.loc[microstate, 'sig_rate']
        avg_obs = microstate_stats.loc[microstate, 'avg_obs_per_day']
        n_days = microstate_stats.loc[microstate, 'n_days']
        
        click.echo(f"   {microstate} State:")
        click.echo(f"     IC: {ic_mean:.4f}")
        click.echo(f"     Significance Rate: {sig_rate:.2%}")
        click.echo(f"     Avg Observations/Day: {avg_obs:.1f}")
        click.echo(f"     Number of Days: {n_days}")
        
        # Show gating recommendation
        gate_rule = recommendations['gating_rules'][microstate]
        if gate_rule['gate_fund_trades']:
            click.echo(f"     ⚠️  GATING: {gate_rule['gate_reason']}")
            click.echo(f"     Alternative: {gate_rule['alternative']}")
        else:
            click.echo(f"     ✅ No gating required")
        click.echo()
    
    click.echo(f"💾 Results saved to: {out_dir}")
    click.echo("   - microstate_analysis.png")
    click.echo("   - microstate_stats.csv")
    click.echo("   - microstate_gating_recommendations.json")
    
    return 0

if __name__ == '__main__':
    main()




