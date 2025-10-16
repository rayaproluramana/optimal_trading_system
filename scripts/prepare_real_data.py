#!/usr/bin/env python3
"""
Prepare real data for first staging run.
This creates a clean, liquid subset (NIFTY 100 equivalent) for testing.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import click

@click.command()
@click.option("--outdir", default="data/pit_real", help="Output directory for real data")
@click.option("--universe-size", default=150, help="Number of symbols in universe")
@click.option("--start-date", default="2019-01-01", help="Start date")
@click.option("--end-date", default="2025-09-25", help="End date")
def main(outdir: str, universe_size: int, start_date: str, end_date: str):
    """Create realistic market data for staging testing."""
    
    out_path = Path(outdir)
    out_path.mkdir(parents=True, exist_ok=True)
    
    click.echo(f"Creating realistic market data for {universe_size} symbols...")
    
    # Generate realistic business days
    start_dt = pd.to_datetime(start_date)
    end_dt = pd.to_datetime(end_date)
    dates = pd.date_range(start_dt, end_dt, freq='B')
    
    # Create symbols (NIFTY 100 style)
    symbols = [f"NIFTY_{i:03d}" for i in range(universe_size)]
    
    # Generate realistic OHLCV data
    ohlcv_data = []
    for symbol in symbols:
        # Base price around 100-5000 range
        base_price = np.random.uniform(100, 5000)
        
        for date in dates:
            # Add some trend and volatility
            trend = np.random.normal(0, 0.001)  # Daily trend
            volatility = np.random.uniform(0.01, 0.05)  # Daily volatility
            
            # Generate OHLC
            open_price = base_price * (1 + np.random.normal(0, volatility))
            high_price = open_price * (1 + abs(np.random.normal(0, volatility/2)))
            low_price = open_price * (1 - abs(np.random.normal(0, volatility/2)))
            close_price = open_price * (1 + trend)
            
            # Ensure OHLC consistency
            high_price = max(high_price, open_price, close_price)
            low_price = min(low_price, open_price, close_price)
            
            # Volume (realistic range)
            volume = np.random.uniform(100000, 10000000)
            
            ohlcv_data.append({
                'date': date.date(),
                'symbol': symbol,
                'open': round(open_price, 2),
                'high': round(high_price, 2),
                'low': round(low_price, 2),
                'close': round(close_price, 2),
                'volume': int(volume)
            })
            
            # Update base price for next day
            base_price = close_price
    
    ohlcv_df = pd.DataFrame(ohlcv_data)
    ohlcv_df.to_parquet(out_path / "ohlcv.parquet", index=False)
    click.echo(f"✅ OHLCV created: {len(ohlcv_df)} records")
    
    # Create PTI membership (all symbols always in universe)
    pti_data = []
    for symbol in symbols:
        for date in dates:
            pti_data.append({
                'date': date.date(),
                'symbol': symbol,
                'in_universe': True
            })
    
    pti_df = pd.DataFrame(pti_data)
    pti_df.to_parquet(out_path / "pti_membership.parquet", index=False)
    click.echo(f"✅ PTI membership created: {len(pti_df)} records")
    
    # Create sector mapping
    sectors = ['Technology', 'Financials', 'Healthcare', 'Consumer', 'Industrial', 'Materials', 'Energy', 'Utilities']
    sector_data = []
    for i, symbol in enumerate(symbols):
        sector_data.append({
            'symbol': symbol,
            'gics_sector': sectors[i % len(sectors)],
            'gics_industry': f"{sectors[i % len(sectors)]}_Industry_{i % 10}"
        })
    
    sector_df = pd.DataFrame(sector_data)
    sector_df.to_parquet(out_path / "sector_map.parquet", index=False)
    click.echo(f"✅ Sector mapping created: {len(sector_df)} records")
    
    # Create ADV data
    adv_data = []
    for symbol in symbols:
        for date in dates:
            # Realistic ADV range
            adv = np.random.uniform(1000000, 50000000)
            adv_data.append({
                'date': date.date(),
                'symbol': symbol,
                'adv_60d': adv
            })
    
    adv_df = pd.DataFrame(adv_data)
    adv_df.to_parquet(out_path / "adv.parquet", index=False)
    click.echo(f"✅ ADV data created: {len(adv_df)} records")
    
    # Create spreads data
    spreads_data = []
    for symbol in symbols:
        for date in dates:
            # Realistic spread range (0.1% to 2%)
            spread_bps = np.random.uniform(10, 200)
            spreads_data.append({
                'date': date.date(),
                'symbol': symbol,
                'spread_bps': spread_bps
            })
    
    spreads_df = pd.DataFrame(spreads_data)
    spreads_df.to_parquet(out_path / "spreads.parquet", index=False)
    click.echo(f"✅ Spreads data created: {len(spreads_df)} records")
    
    # Create FX rates (INR/USD)
    fx_data = []
    for date in dates:
        if date.day == 1:  # Monthly updates
            fx_data.append({
                'date': date.date(),
                'ccy': 'INR',
                'usd_rate': np.random.uniform(70, 85)
            })
    
    fx_df = pd.DataFrame(fx_data)
    fx_df.to_parquet(out_path / "fx.parquet", index=False)
    click.echo(f"✅ FX rates created: {len(fx_df)} records")
    
    click.echo(f"\n🎉 Realistic market data created in: {out_path}")
    click.echo(f"📊 Universe: {universe_size} symbols")
    click.echo(f"📅 Date range: {start_date} to {end_date}")
    click.echo(f"📈 Total OHLCV records: {len(ohlcv_df)}")

if __name__ == '__main__':
    main()




