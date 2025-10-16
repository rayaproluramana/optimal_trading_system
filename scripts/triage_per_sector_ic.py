#!/usr/bin/env python3
"""
Per-sector IC heatmap analysis for triage.
Identifies worst-performing sectors and suggests sector-neutrality improvements.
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

def calculate_sector_ic(scores_returns_df: pd.DataFrame, sector_map: dict) -> pd.DataFrame:
    """Calculate IC by sector."""
    # Add sector information
    scores_returns_df['sector'] = scores_returns_df['symbol'].map(sector_map)
    
    # Calculate daily IC by sector
    sector_ic_results = []
    
    for date in scores_returns_df['date'].unique():
        date_data = scores_returns_df[scores_returns_df['date'] == date]
        
        for sector in date_data['sector'].unique():
            if pd.isna(sector):
                continue
                
            sector_data = date_data[date_data['sector'] == sector]
            if len(sector_data) < 3:  # Need minimum observations
                continue
            
            scores = sector_data['score'].values
            returns = sector_data['return'].values
            
            # Calculate Kendall tau
            if len(scores) >= 3:
                tau, p_val = kendalltau(scores, returns)
                if not np.isnan(tau):
                    sector_ic_results.append({
                        'date': date,
                        'sector': sector,
                        'ic': tau,
                        'p_value': p_val,
                        'n_obs': len(scores)
                    })
    
    return pd.DataFrame(sector_ic_results)

def create_sector_ic_heatmap(sector_ic_df: pd.DataFrame, output_dir: Path):
    """Create sector IC heatmap."""
    if sector_ic_df.empty:
        click.echo("⚠️  No sector IC data to create heatmap")
        # Create empty statistics
        sector_stats = pd.DataFrame(columns=['ic_mean', 'ic_std', 'n_obs', 'sig_rate'])
        sector_stats.to_csv(output_dir / 'sector_ic_stats.csv')
        return sector_stats
    
    # Pivot for heatmap
    heatmap_data = sector_ic_df.pivot(index='date', columns='sector', values='ic')
    
    # Calculate sector-level statistics
    sector_stats = sector_ic_df.groupby('sector').agg({
        'ic': ['mean', 'std', 'count'],
        'p_value': lambda x: (x < 0.05).mean()  # Significance rate
    }).round(4)
    
    sector_stats.columns = ['ic_mean', 'ic_std', 'n_obs', 'sig_rate']
    sector_stats = sector_stats.sort_values('ic_mean', ascending=False)
    
    # Create heatmap
    plt.figure(figsize=(12, 8))
    sns.heatmap(heatmap_data.T, cmap='RdYlBu_r', center=0, 
                cbar_kws={'label': 'IC (Kendall tau)'})
    plt.title('Sector IC Heatmap')
    plt.xlabel('Date')
    plt.ylabel('Sector')
    plt.xticks(rotation=45)
    plt.yticks(rotation=0)
    plt.tight_layout()
    plt.savefig(output_dir / 'sector_ic_heatmap.png', dpi=300, bbox_inches='tight')
    plt.close()
    
    # Save sector statistics
    sector_stats.to_csv(output_dir / 'sector_ic_stats.csv')
    
    return sector_stats

def identify_problem_sectors(sector_stats: pd.DataFrame, ic_threshold: float = -0.01) -> list:
    """Identify sectors with consistently poor IC."""
    problem_sectors = sector_stats[
        (sector_stats['ic_mean'] < ic_threshold) | 
        (sector_stats['sig_rate'] < 0.3)  # Less than 30% significant
    ].index.tolist()
    
    return problem_sectors

def generate_sector_neutrality_recommendations(problem_sectors: list, sector_stats: pd.DataFrame) -> dict:
    """Generate recommendations for sector neutrality improvements."""
    recommendations = {
        'drop_sectors': problem_sectors,
        'enhanced_neutralization': {
            'sectors': problem_sectors,
            'method': 'within_sector_zscore_then_cross_sectional_rankit',
            'winsorize': '1-99%'
        },
        'sector_weights': {}
    }
    
    # Suggest sector weights based on IC performance
    good_sectors = sector_stats[sector_stats['ic_mean'] > 0.01].index.tolist()
    for sector in good_sectors:
        ic_mean = sector_stats.loc[sector, 'ic_mean']
        # Weight proportional to IC (with floor)
        weight = max(0.5, min(2.0, 1.0 + ic_mean * 10))
        recommendations['sector_weights'][sector] = weight
    
    return recommendations

@click.command()
@click.option('--scores', required=True, help='Scores parquet file')
@click.option('--returns', required=True, help='Forward returns parquet file')
@click.option('--sector-mapping', help='Sector mapping JSON file')
@click.option('--out', required=True, help='Output directory')
@click.option('--ic-threshold', default=-0.01, help='IC threshold for problem sectors')
def main(scores, returns, sector_mapping, out, ic_threshold):
    """Run per-sector IC analysis."""
    click.echo("🔍 Running per-sector IC heatmap analysis...")
    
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
    
    # Load sector mapping
    if sector_mapping and Path(sector_mapping).exists():
        with open(sector_mapping, 'r') as f:
            sector_map = json.load(f)
    else:
        # Default NSE sector mapping
        sector_map = {
            'RELIANCE': 'Energy', 'TCS': 'Technology', 'HDFCBANK': 'Financials',
            'INFY': 'Technology', 'HINDUNILVR': 'Consumer', 'ICICIBANK': 'Financials',
            'KOTAKBANK': 'Financials', 'BHARTIARTL': 'Telecom', 'SBIN': 'Financials',
            'ITC': 'Consumer', 'LT': 'Industrial', 'ASIANPAINT': 'Materials',
            'AXISBANK': 'Financials', 'MARUTI': 'Consumer', 'HCLTECH': 'Technology',
            'WIPRO': 'Technology', 'ULTRACEMCO': 'Materials', 'NESTLEIND': 'Consumer',
            'TITAN': 'Consumer', 'SUNPHARMA': 'Healthcare'
        }
    
    # Load and merge data
    click.echo("📊 Loading scores and returns...")
    merged_df = load_scores_and_returns(scores_file, returns_file)
    click.echo(f"   Merged {len(merged_df)} observations")
    
    # Calculate sector IC
    click.echo("🧮 Calculating sector IC...")
    sector_ic_df = calculate_sector_ic(merged_df, sector_map)
    click.echo(f"   Calculated IC for {len(sector_ic_df)} sector-date combinations")
    
    # Create heatmap and statistics
    click.echo("📈 Creating sector IC heatmap...")
    sector_stats = create_sector_ic_heatmap(sector_ic_df, out_dir)
    
    # Identify problem sectors
    problem_sectors = identify_problem_sectors(sector_stats, ic_threshold)
    
    # Generate recommendations
    recommendations = generate_sector_neutrality_recommendations(problem_sectors, sector_stats)
    
    # Save recommendations
    with open(out_dir / 'sector_recommendations.json', 'w') as f:
        json.dump(recommendations, f, indent=2)
    
    # Print summary
    click.echo("\n📋 Sector IC Analysis Summary:")
    click.echo(f"   Total sectors analyzed: {len(sector_stats)}")
    click.echo(f"   Problem sectors identified: {len(problem_sectors)}")
    click.echo(f"   Average IC: {sector_stats['ic_mean'].mean():.4f}")
    click.echo(f"   IC standard deviation: {sector_stats['ic_mean'].std():.4f}")
    
    if problem_sectors:
        click.echo(f"\n⚠️  Problem sectors (IC < {ic_threshold}):")
        for sector in problem_sectors:
            ic_mean = sector_stats.loc[sector, 'ic_mean']
            sig_rate = sector_stats.loc[sector, 'sig_rate']
            click.echo(f"   {sector}: IC={ic_mean:.4f}, Sig Rate={sig_rate:.2%}")
    
    click.echo(f"\n💾 Results saved to: {out_dir}")
    click.echo("   - sector_ic_heatmap.png")
    click.echo("   - sector_ic_stats.csv")
    click.echo("   - sector_recommendations.json")
    
    return 0

if __name__ == '__main__':
    main()
