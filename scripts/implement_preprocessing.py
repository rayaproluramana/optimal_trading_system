#!/usr/bin/env python3
"""
Implement preprocessing improvements based on triage analysis.
Applies sector-neutral rankit transform and winsorization.
"""

import pandas as pd
import numpy as np
import click
from pathlib import Path
from scipy.stats import rankdata, norm
from scipy.stats import kendalltau

def winsorize_scores(scores: np.ndarray, limits: tuple = (0.01, 0.99)) -> np.ndarray:
    """Winsorize scores at specified percentiles."""
    lower_limit = np.percentile(scores, limits[0] * 100)
    upper_limit = np.percentile(scores, limits[1] * 100)
    
    return np.clip(scores, lower_limit, upper_limit)

def rankit_transform(scores: np.ndarray) -> np.ndarray:
    """Apply Blom rankit transform."""
    ranks = rankdata(scores, method='average')
    n = len(ranks)
    p = (ranks - 0.375) / (n + 0.25)
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return norm.ppf(p)

def sector_neutral_zscore(scores_df: pd.DataFrame, sector_map: dict) -> pd.DataFrame:
    """Apply sector-neutral z-scoring."""
    df = scores_df.copy()
    df['sector'] = df['symbol'].map(sector_map)
    
    # Z-score within sectors
    def zscore_within_sector(group):
        scores = group['score'].values
        mean_score = np.mean(scores)
        std_score = np.std(scores, ddof=1)
        if std_score < 1e-12:
            std_score = 1.0
        group['score_sector_z'] = (scores - mean_score) / std_score
        return group
    
    df = df.groupby(['date', 'sector'], group_keys=False).apply(zscore_within_sector)
    
    return df

def apply_preprocessing_pipeline(scores_df: pd.DataFrame, sector_map: dict) -> pd.DataFrame:
    """Apply full preprocessing pipeline."""
    df = scores_df.copy()
    
    # Step 1: Winsorize scores
    df['score_winsorized'] = df.groupby('date', group_keys=False)['score'].transform(
        lambda x: winsorize_scores(x.values)
    )
    
    # Step 2: Sector-neutral z-scoring
    df = sector_neutral_zscore(df, sector_map)
    
    # Step 3: Cross-sectional rankit transform
    def rankit_by_date(group):
        scores = group['score_sector_z'].values
        group['score_rankit'] = rankit_transform(scores)
        return group
    
    df = df.groupby('date', group_keys=False).apply(rankit_by_date)
    
    # Return processed scores
    result = df[['date', 'symbol', 'score_rankit']].copy()
    result = result.rename(columns={'score_rankit': 'score_processed'})
    
    return result

def evaluate_preprocessing_improvement(original_df: pd.DataFrame, processed_df: pd.DataFrame, returns_df: pd.DataFrame) -> dict:
    """Evaluate the improvement from preprocessing."""
    # Merge with returns
    original_merged = original_df.merge(returns_df, on=['date', 'symbol'], how='inner')
    processed_merged = processed_df.merge(returns_df, on=['date', 'symbol'], how='inner')
    
    # Calculate overall IC
    original_ic = kendalltau(original_merged['score'], original_merged['return'])[0]
    processed_ic = kendalltau(processed_merged['score_processed'], processed_merged['return'])[0]
    
    # Calculate daily IC
    original_daily_ics = []
    processed_daily_ics = []
    
    for date in original_merged['date'].unique():
        orig_date_data = original_merged[original_merged['date'] == date]
        proc_date_data = processed_merged[processed_merged['date'] == date]
        
        if len(orig_date_data) >= 3:
            orig_ic = kendalltau(orig_date_data['score'], orig_date_data['return'])[0]
            if not np.isnan(orig_ic):
                original_daily_ics.append(orig_ic)
        
        if len(proc_date_data) >= 3:
            proc_ic = kendalltau(proc_date_data['score_processed'], proc_date_data['return'])[0]
            if not np.isnan(proc_ic):
                processed_daily_ics.append(proc_ic)
    
    # Calculate IC-IR
    if original_daily_ics:
        orig_ic_mean = np.mean(original_daily_ics)
        orig_ic_std = np.std(original_daily_ics)
        orig_ic_ir = orig_ic_mean / (orig_ic_std + 1e-9) * np.sqrt(252)
    else:
        orig_ic_mean = orig_ic_std = orig_ic_ir = 0.0
    
    if processed_daily_ics:
        proc_ic_mean = np.mean(processed_daily_ics)
        proc_ic_std = np.std(processed_daily_ics)
        proc_ic_ir = proc_ic_mean / (proc_ic_std + 1e-9) * np.sqrt(252)
    else:
        proc_ic_mean = proc_ic_std = proc_ic_ir = 0.0
    
    return {
        'original': {
            'overall_ic': original_ic,
            'daily_ic_mean': orig_ic_mean,
            'daily_ic_std': orig_ic_std,
            'ic_ir': orig_ic_ir,
            'n_days': len(original_daily_ics)
        },
        'processed': {
            'overall_ic': processed_ic,
            'daily_ic_mean': proc_ic_mean,
            'daily_ic_std': proc_ic_std,
            'ic_ir': proc_ic_ir,
            'n_days': len(processed_daily_ics)
        },
        'improvement': {
            'ic_lift': processed_ic - original_ic,
            'ic_ir_lift': proc_ic_ir - orig_ic_ir,
            'ic_mean_lift': proc_ic_mean - orig_ic_mean
        }
    }

@click.command()
@click.option('--scores', required=True, help='Input scores parquet file')
@click.option('--returns', required=True, help='Forward returns parquet file')
@click.option('--out', required=True, help='Output directory')
def main(scores, returns, out):
    """Implement preprocessing improvements."""
    click.echo("🔧 Implementing preprocessing improvements...")
    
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
    
    # Load data
    scores_df = pd.read_parquet(scores_file)
    returns_df = pd.read_parquet(returns_file)
    
    click.echo(f"📊 Loaded {len(scores_df)} score observations")
    
    # Define sector mapping
    sector_map = {
        'RELIANCE': 'Energy',
        'TCS': 'Technology',
        'HDFCBANK': 'Financials',
        'INFY': 'Technology',
        'HINDUNILVR': 'Consumer'
    }
    
    # Apply preprocessing
    click.echo("🔄 Applying preprocessing pipeline...")
    processed_df = apply_preprocessing_pipeline(scores_df, sector_map)
    
    # Evaluate improvement
    click.echo("📈 Evaluating preprocessing improvement...")
    evaluation = evaluate_preprocessing_improvement(scores_df, processed_df, returns_df)
    
    # Save processed scores
    processed_file = out_dir / 'scores_processed.parquet'
    processed_df.to_parquet(processed_file, index=False)
    
    # Save evaluation results
    import json
    with open(out_dir / 'preprocessing_evaluation.json', 'w') as f:
        json.dump(evaluation, f, indent=2, default=str)
    
    # Print results
    click.echo("\n📋 Preprocessing Results:")
    click.echo("   Original:")
    click.echo(f"     Overall IC: {evaluation['original']['overall_ic']:.4f}")
    click.echo(f"     Daily IC Mean: {evaluation['original']['daily_ic_mean']:.4f}")
    click.echo(f"     IC-IR: {evaluation['original']['ic_ir']:.4f}")
    
    click.echo("   Processed:")
    click.echo(f"     Overall IC: {evaluation['processed']['overall_ic']:.4f}")
    click.echo(f"     Daily IC Mean: {evaluation['processed']['daily_ic_mean']:.4f}")
    click.echo(f"     IC-IR: {evaluation['processed']['ic_ir']:.4f}")
    
    click.echo("   Improvement:")
    click.echo(f"     IC Lift: {evaluation['improvement']['ic_lift']:+.4f}")
    click.echo(f"     IC-IR Lift: {evaluation['improvement']['ic_ir_lift']:+.4f}")
    click.echo(f"     IC Mean Lift: {evaluation['improvement']['ic_mean_lift']:+.4f}")
    
    if evaluation['improvement']['ic_lift'] > 0:
        click.echo("   ✅ Preprocessing improved performance!")
    else:
        click.echo("   ⚠️  Preprocessing did not improve performance")
    
    click.echo(f"\n💾 Results saved to: {out_dir}")
    click.echo("   - scores_processed.parquet")
    click.echo("   - preprocessing_evaluation.json")
    
    return 0

if __name__ == '__main__':
    main()




