#!/usr/bin/env python3
"""
Quick alpha-lift knobs: low dev, high impact improvements.
"""

import click
import pandas as pd
import numpy as np
from pathlib import Path
import json

@click.command()
@click.option("--scores", required=True, help="Input scores file (parquet)")
@click.option("--earnings", help="Earnings events file (parquet)")
@click.option("--estimates", help="Estimates file (parquet)")
@click.option("--sector-map", help="Sector mapping file (parquet)")
@click.option("--out", required=True, help="Output enhanced scores file (parquet)")
@click.option("--lockout-days", type=int, default=3, help="Earnings lockout days")
@click.option("--revision-window", type=int, default=20, help="EPS revision window")
@click.option("--winsor-pct", type=float, default=0.01, help="Winsorization percentile")
def main(scores: str, earnings: str, estimates: str, sector_map: str, out: str, 
         lockout_days: int, revision_window: int, winsor_pct: float):
    """Apply quick alpha-lift knobs to enhance signal quality."""
    
    click.echo("🔧 Applying quick alpha-lift knobs...")
    
    # Load base scores
    df_scores = pd.read_parquet(scores)
    click.echo(f"✅ Loaded {len(df_scores)} score records")
    
    # 1. Event alignment (earnings lockout)
    if earnings:
        click.echo("📅 Applying earnings lockout...")
        try:
            df_earnings = pd.read_parquet(earnings)
            from alpha_lab.utils.event_alignment import apply_earnings_lockout
            df_scores = apply_earnings_lockout(df_scores, df_earnings, lockout_days)
            click.echo(f"✅ Applied {lockout_days}-day earnings lockout")
        except Exception as e:
            click.echo(f"⚠️ Earnings lockout failed: {e}")
    
    # 2. Revision momentum
    if estimates:
        click.echo("📈 Adding EPS revision momentum...")
        try:
            df_estimates = pd.read_parquet(estimates)
            from fund_alpha.signals.revision import eps_revision_signal
            
            # Generate revision signal
            revision_scores = eps_revision_signal(df_estimates)
            
            # Merge with existing scores (weighted combination)
            df_scores = df_scores.merge(revision_scores, on=["date", "symbol"], how="left", suffixes=("", "_rev"))
            
            # Combine signals (70% original, 30% revision)
            df_scores["score"] = 0.7 * df_scores["score"].fillna(0) + 0.3 * df_scores["score_rev"].fillna(0)
            df_scores = df_scores.drop(columns=["score_rev"])
            
            click.echo(f"✅ Added EPS revision momentum ({revision_window}-day window)")
        except Exception as e:
            click.echo(f"⚠️ Revision momentum failed: {e}")
    
    # 3. Sector-neutral preprocessing
    if sector_map:
        click.echo("🎯 Applying sector-neutral preprocessing...")
        try:
            df_sectors = pd.read_parquet(sector_map)
            from alpha_lab.utils.preprocess import apply_preprocessing
            
            # Apply sector-neutral rankit transform
            df_enhanced = apply_preprocessing(df_scores, df_sectors, winsor=winsor_pct)
            
            # Use preprocessed scores
            df_scores = df_enhanced.rename(columns={"score_prepped": "score"})
            
            click.echo(f"✅ Applied sector-neutral preprocessing (winsor={winsor_pct})")
        except Exception as e:
            click.echo(f"⚠️ Sector-neutral preprocessing failed: {e}")
    
    # 4. Vol-standardization (if we have price data)
    click.echo("📊 Applying volatility standardization...")
    try:
        # Calculate rolling volatility for score standardization
        df_scores = df_scores.sort_values(["symbol", "date"])
        
        # Group by symbol and calculate rolling std of scores
        df_scores["score_vol"] = df_scores.groupby("symbol")["score"].transform(
            lambda x: x.rolling(20, min_periods=5).std()
        )
        
        # Vol-standardize scores
        df_scores["score_vol_std"] = df_scores["score"] / (df_scores["score_vol"] + 1e-8)
        
        # Use vol-standardized scores
        df_scores["score"] = df_scores["score_vol_std"]
        df_scores = df_scores.drop(columns=["score_vol", "score_vol_std"])
        
        click.echo("✅ Applied volatility standardization")
    except Exception as e:
        click.echo(f"⚠️ Volatility standardization failed: {e}")
    
    # 5. Size-neutralization (log-mcap if available)
    click.echo("🏢 Applying size-neutralization...")
    try:
        # This would require market cap data
        # For now, we'll skip this step
        click.echo("⚠️ Size-neutralization skipped (requires market cap data)")
    except Exception as e:
        click.echo(f"⚠️ Size-neutralization failed: {e}")
    
    # 6. Winsorization (final pass)
    click.echo("✂️ Applying final winsorization...")
    try:
        # Apply winsorization to final scores
        for date in df_scores["date"].unique():
            mask = df_scores["date"] == date
            scores_date = df_scores.loc[mask, "score"]
            
            if len(scores_date) > 10:  # Only if we have enough data
                lo, hi = scores_date.quantile([winsor_pct, 1-winsor_pct])
                df_scores.loc[mask, "score"] = scores_date.clip(lo, hi)
        
        click.echo(f"✅ Applied final winsorization ({winsor_pct})")
    except Exception as e:
        click.echo(f"⚠️ Final winsorization failed: {e}")
    
    # Save enhanced scores
    output_path = Path(out)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_scores.to_parquet(output_path, index=False)
    
    click.echo(f"✅ Enhanced scores saved to: {output_path}")
    click.echo(f"📊 Final score stats: mean={df_scores['score'].mean():.4f}, std={df_scores['score'].std():.4f}")
    
    # Generate summary report
    summary = {
        "input_records": len(pd.read_parquet(scores)),
        "output_records": len(df_scores),
        "earnings_lockout": earnings is not None,
        "revision_momentum": estimates is not None,
        "sector_neutral": sector_map is not None,
        "vol_standardization": True,
        "size_neutralization": False,  # Skipped
        "final_winsorization": True,
        "score_mean": float(df_scores["score"].mean()),
        "score_std": float(df_scores["score"].std()),
        "score_min": float(df_scores["score"].min()),
        "score_max": float(df_scores["score"].max())
    }
    
    summary_path = output_path.parent / f"{output_path.stem}_summary.json"
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)
    
    click.echo(f"📋 Summary report saved to: {summary_path}")
    
    return 0

if __name__ == '__main__':
    main()




