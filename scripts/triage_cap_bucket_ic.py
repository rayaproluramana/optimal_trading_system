#!/usr/bin/env python3
"""
Cap-bucket IC analysis for triage.
Analyzes performance by market cap buckets and suggests cap-aware K bounds.
"""

import pandas as pd
import numpy as np
import click
import json
from pathlib import Path
import seaborn as sns
import matplotlib.pyplot as plt
from scipy.stats import kendalltau

def load_scores_and_returns(scores_file: Path, returns_file: Path) -> tuple:
    """Load scores and forward returns."""
    scores_df = pd.read_parquet(scores_file)
    returns_df = pd.read_parquet(returns_file)
    
    # Merge on date and symbol
    merged = scores_df.merge(returns_df, on=['date', 'symbol'], how='inner')
    return merged

def create_cap_buckets(symbols: list, market_cap_data: dict = None) -> dict:
    """Create market cap buckets for symbols."""
    if market_cap_data is None:
        # Default NSE market cap buckets (in INR crores)
        market_cap_data = {
            # Mega cap (> 1 lakh crores)
            'RELIANCE': 150000, 'TCS': 120000, 'HDFCBANK': 80000, 'INFY': 70000,
            'HINDUNILVR': 60000, 'ICICIBANK': 55000, 'KOTAKBANK': 45000,
            'BHARTIARTL': 40000, 'SBIN': 35000, 'ITC': 30000,
            
            # Large cap (20k - 1 lakh crores)
            'LT': 25000, 'ASIANPAINT': 20000, 'AXISBANK': 18000, 'MARUTI': 15000,
            'HCLTECH': 12000, 'WIPRO': 10000, 'ULTRACEMCO': 8000, 'NESTLEIND': 7000,
            'TITAN': 6000, 'SUNPHARMA': 5000,
            
            # Mid cap (5k - 20k crores)
            'POWERGRID': 4000, 'NTPC': 3000, 'ONGC': 2500, 'COALINDIA': 2000,
            'TECHM': 1800, 'TATAMOTORS': 1500, 'BAJFINANCE': 1200, 'DRREDDY': 1000,
            'BAJAJFINSV': 800, 'JSWSTEEL': 600,
            
            # Small cap (< 5k crores)
            'TATASTEEL': 4000, 'GRASIM': 3000, 'CIPLA': 2500, 'BRITANNIA': 2000,
            'EICHERMOT': 1800, 'SHREECEM': 1500, 'HEROMOTOCO': 1200, 'DIVISLAB': 1000,
            'APOLLOHOSP': 800, 'ADANIPORTS': 600
        }
    
    # Create buckets
    cap_buckets = {}
    for symbol in symbols:
        mcap = market_cap_data.get(symbol, 1000)  # Default to small cap
        
        if mcap > 100000:  # > 1 lakh crores
            cap_buckets[symbol] = 'Mega'
        elif mcap > 20000:  # 20k - 1 lakh crores
            cap_buckets[symbol] = 'Large'
        elif mcap > 5000:   # 5k - 20k crores
            cap_buckets[symbol] = 'Mid'
        else:               # < 5k crores
            cap_buckets[symbol] = 'Small'
    
    return cap_buckets

def calculate_cap_bucket_ic(scores_returns_df: pd.DataFrame, cap_buckets: dict) -> pd.DataFrame:
    """Calculate IC by market cap bucket."""
    # Add cap bucket information
    scores_returns_df['cap_bucket'] = scores_returns_df['symbol'].map(cap_buckets)
    
    # Calculate daily IC by cap bucket
    cap_ic_results = []
    
    for date in scores_returns_df['date'].unique():
        date_data = scores_returns_df[scores_returns_df['date'] == date]
        
        for bucket in date_data['cap_bucket'].unique():
            if pd.isna(bucket):
                continue
                
            bucket_data = date_data[date_data['cap_bucket'] == bucket]
            if len(bucket_data) < 3:  # Need minimum observations
                continue
            
            scores = bucket_data['score'].values
            returns = bucket_data['return'].values
            
            # Calculate Kendall tau
            if len(scores) >= 3:
                tau, p_val = kendalltau(scores, returns)
                if not np.isnan(tau):
                    cap_ic_results.append({
                        'date': date,
                        'cap_bucket': bucket,
                        'ic': tau,
                        'p_value': p_val,
                        'n_obs': len(scores)
                    })
    
    return pd.DataFrame(cap_ic_results)

def create_cap_bucket_analysis(cap_ic_df: pd.DataFrame, output_dir: Path):
    """Create cap bucket analysis charts and statistics."""
    # Calculate bucket-level statistics
    bucket_stats = cap_ic_df.groupby('cap_bucket').agg({
        'ic': ['mean', 'std', 'count'],
        'p_value': lambda x: (x < 0.05).mean(),  # Significance rate
        'n_obs': 'mean'
    }).round(4)
    
    bucket_stats.columns = ['ic_mean', 'ic_std', 'n_days', 'sig_rate', 'avg_obs_per_day']
    bucket_stats = bucket_stats.sort_values('ic_mean', ascending=False)
    
    # Create visualization
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 6))
    
    # IC by bucket
    bucket_stats['ic_mean'].plot(kind='bar', ax=ax1, color=['#2E8B57', '#4682B4', '#CD853F', '#DC143C'])
    ax1.set_title('Average IC by Market Cap Bucket')
    ax1.set_ylabel('IC (Kendall tau)')
    ax1.set_xlabel('Market Cap Bucket')
    ax1.axhline(y=0, color='black', linestyle='--', alpha=0.5)
    ax1.tick_params(axis='x', rotation=45)
    
    # Significance rate by bucket
    bucket_stats['sig_rate'].plot(kind='bar', ax=ax2, color=['#2E8B57', '#4682B4', '#CD853F', '#DC143C'])
    ax2.set_title('Significance Rate by Market Cap Bucket')
    ax2.set_ylabel('Significance Rate')
    ax2.set_xlabel('Market Cap Bucket')
    ax2.axhline(y=0.05, color='red', linestyle='--', alpha=0.5, label='5% threshold')
    ax2.tick_params(axis='x', rotation=45)
    ax2.legend()
    
    plt.tight_layout()
    plt.savefig(output_dir / 'cap_bucket_analysis.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Save statistics
    bucket_stats.to_csv(output_dir / 'cap_bucket_stats.csv')
    
    return bucket_stats

def generate_cap_aware_k_bounds(bucket_stats: pd.DataFrame) -> dict:
    """Generate cap-aware K bounds based on IC performance."""
    # Default K bounds
    default_k_bounds = {'min': 5, 'max': 40}
    
    cap_aware_bounds = {}
    
    for bucket in bucket_stats.index:
        ic_mean = bucket_stats.loc[bucket, 'ic_mean']
        sig_rate = bucket_stats.loc[bucket, 'sig_rate']
        
        # Adjust K bounds based on performance
        if ic_mean > 0.02 and sig_rate > 0.3:  # Good performance
            # Increase K bounds
            k_min = int(default_k_bounds['min'] * 1.2)
            k_max = int(default_k_bounds['max'] * 1.2)
        elif ic_mean < -0.01 or sig_rate < 0.2:  # Poor performance
            # Decrease K bounds
            k_min = int(default_k_bounds['min'] * 0.7)
            k_max = int(default_k_bounds['max'] * 0.7)
        else:  # Average performance
            k_min = default_k_bounds['min']
            k_max = default_k_bounds['max']
        
        cap_aware_bounds[bucket] = {
            'k_min': k_min,
            'k_max': k_max,
            'ic_mean': ic_mean,
            'sig_rate': sig_rate,
            'recommendation': 'increase' if ic_mean > 0.02 else 'decrease' if ic_mean < -0.01 else 'maintain'
        }
    
    return cap_aware_bounds

@click.command()
@click.option('--scores', required=True, help='Scores parquet file')
@click.option('--returns', required=True, help='Forward returns parquet file')
@click.option('--market-cap-data', help='Market cap data JSON file')
@click.option('--out', required=True, help='Output directory')
def main(scores, returns, market_cap_data, out):
    """Run cap-bucket IC analysis."""
    click.echo("🔍 Running cap-bucket IC analysis...")
    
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
    
    # Load market cap data
    mcap_data = None
    if market_cap_data and Path(market_cap_data).exists():
        with open(market_cap_data, 'r') as f:
            mcap_data = json.load(f)
    
    # Load and merge data
    click.echo("📊 Loading scores and returns...")
    merged_df = load_scores_and_returns(scores_file, returns_file)
    click.echo(f"   Merged {len(merged_df)} observations")
    
    # Create cap buckets
    symbols = merged_df['symbol'].unique().tolist()
    cap_buckets = create_cap_buckets(symbols, mcap_data)
    click.echo(f"   Created cap buckets for {len(cap_buckets)} symbols")
    
    # Calculate cap bucket IC
    click.echo("🧮 Calculating cap bucket IC...")
    cap_ic_df = calculate_cap_bucket_ic(merged_df, cap_buckets)
    click.echo(f"   Calculated IC for {len(cap_ic_df)} bucket-date combinations")
    
    # Create analysis
    click.echo("📈 Creating cap bucket analysis...")
    bucket_stats = create_cap_bucket_analysis(cap_ic_df, out_dir)
    
    # Generate cap-aware K bounds
    cap_aware_bounds = generate_cap_aware_k_bounds(bucket_stats)
    
    # Save recommendations
    with open(out_dir / 'cap_aware_k_bounds.json', 'w') as f:
        json.dump(cap_aware_bounds, f, indent=2)
    
    # Print summary
    click.echo("\n📋 Cap Bucket IC Analysis Summary:")
    for bucket in bucket_stats.index:
        ic_mean = bucket_stats.loc[bucket, 'ic_mean']
        sig_rate = bucket_stats.loc[bucket, 'sig_rate']
        avg_obs = bucket_stats.loc[bucket, 'avg_obs_per_day']
        recommendation = cap_aware_bounds[bucket]['recommendation']
        
        click.echo(f"   {bucket} Cap:")
        click.echo(f"     IC: {ic_mean:.4f}")
        click.echo(f"     Significance Rate: {sig_rate:.2%}")
        click.echo(f"     Avg Observations/Day: {avg_obs:.1f}")
        click.echo(f"     Recommendation: {recommendation} K bounds")
        click.echo()
    
    click.echo(f"💾 Results saved to: {out_dir}")
    click.echo("   - cap_bucket_analysis.png")
    click.echo("   - cap_bucket_stats.csv")
    click.echo("   - cap_aware_k_bounds.json")
    
    return 0

if __name__ == '__main__':
    main()




