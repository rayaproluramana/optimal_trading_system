#!/usr/bin/env python3
"""
Cross-sectional Neutralization (De-beta, De-sector)
Remove market beta and sector exposures to isolate pure alpha
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
import warnings
warnings.filterwarnings('ignore')

def neutralize_cs(df: pd.DataFrame, 
                 signal_col: str, 
                 ret_col: str = None,
                 exposures: Dict[str, pd.Series] = None) -> pd.DataFrame:
    """
    Cross-sectional neutralization of signal vs exposures per date
    
    Args:
        df: DataFrame with date, symbol, and signal columns
        signal_col: Column name of signal to neutralize
        ret_col: Optional return column for validation
        exposures: Dictionary of exposure series per date & symbol
                  e.g. {"beta": series, "sector_TECH": dummies, ...}
        
    Returns:
        DataFrame with new column f"{signal_col}_neu"
    """
    out = []
    
    for dt, g in df.groupby('date'):
        X_list = []
        
        # Build exposure matrix
        if exposures:
            for name, s in exposures.items():
                if dt in s.index.get_level_values('date'):
                    exposure_values = s.loc[dt].reindex(g.index, fill_value=0).values.reshape(-1, 1)
                    X_list.append(exposure_values)
        
        X = np.hstack(X_list) if X_list else None
        y = g[signal_col].values
        
        # Perform neutralization
        if X is None or X.shape[1] == 0:
            # Simple mean centering if no exposures
            resid = y - y.mean()
        else:
            # OLS: y = Xb + e → resid = y - X b_hat
            try:
                b = np.linalg.lstsq(X, y, rcond=None)[0]
                resid = y - X.dot(b)
            except np.linalg.LinAlgError:
                # Fallback to mean centering if regression fails
                resid = y - y.mean()
        
        out.append(pd.Series(resid, index=g.index, name=f"{signal_col}_neu"))
    
    # Combine results
    df[f"{signal_col}_neu"] = pd.concat(out).sort_index()
    return df

def create_beta_exposures(df: pd.DataFrame, 
                         market_returns: pd.Series,
                         lookback: int = 252) -> pd.Series:
    """
    Create market beta exposures for each symbol
    
    Args:
        df: DataFrame with symbol, date, and return columns
        market_returns: Market return series
        lookback: Lookback period for beta calculation
        
    Returns:
        Series with beta exposures indexed by (date, symbol)
    """
    betas = []
    
    for symbol in df['symbol'].unique():
        symbol_data = df[df['symbol'] == symbol].set_index('date')
        
        if 'returns' not in symbol_data.columns:
            continue
            
        # Calculate rolling beta
        symbol_returns = symbol_data['returns']
        
        # Align with market returns
        aligned_data = pd.DataFrame({
            'symbol_ret': symbol_returns,
            'market_ret': market_returns
        }).dropna()
        
        if len(aligned_data) < lookback:
            continue
            
        # Rolling beta calculation
        rolling_beta = aligned_data['symbol_ret'].rolling(lookback).cov(aligned_data['market_ret']) / aligned_data['market_ret'].rolling(lookback).var()
        
        # Create multi-index series
        for date, beta in rolling_beta.dropna().items():
            betas.append((date, symbol, beta))
    
    if betas:
        beta_df = pd.DataFrame(betas, columns=['date', 'symbol', 'beta'])
        return beta_df.set_index(['date', 'symbol'])['beta']
    else:
        return pd.Series(dtype=float)

def create_sector_exposures(df: pd.DataFrame, 
                           sector_mapping: Dict[str, str]) -> Dict[str, pd.Series]:
    """
    Create sector dummy exposures
    
    Args:
        df: DataFrame with symbol column
        sector_mapping: Dictionary mapping symbols to sectors
        
    Returns:
        Dictionary of sector dummy series
    """
    exposures = {}
    
    # Get unique sectors
    sectors = set(sector_mapping.values())
    
    for sector in sectors:
        # Create dummy variable for each sector
        sector_dummy = df['symbol'].map(lambda x: 1 if sector_mapping.get(x) == sector else 0)
        exposures[f"sector_{sector}"] = sector_dummy
    
    return exposures

def demo_neutralization():
    """Demonstrate cross-sectional neutralization"""
    print("=== Cross-sectional Neutralization Demo ===")
    
    # Generate synthetic data
    np.random.seed(42)
    n_symbols = 50
    n_days = 100
    
    symbols = [f"SYMBOL_{i:03d}" for i in range(n_symbols)]
    dates = pd.date_range('2023-01-01', periods=n_days, freq='D')
    
    # Create synthetic data
    data = []
    for date in dates:
        for symbol in symbols:
            # Generate signal with market beta and sector bias
            market_beta = np.random.uniform(0.5, 1.5)
            sector_bias = np.random.uniform(-0.1, 0.1)
            noise = np.random.normal(0, 0.1)
            
            signal = market_beta * 0.05 + sector_bias + noise  # Market + sector + noise
            
            data.append({
                'date': date,
                'symbol': symbol,
                'signal': signal,
                'returns': np.random.normal(0, 0.02)
            })
    
    df = pd.DataFrame(data)
    
    print(f"Generated {len(df)} data points")
    print(f"Symbols: {n_symbols}, Days: {n_days}")
    
    # Create exposures
    sector_mapping = {symbol: f"SECTOR_{i % 5}" for i, symbol in enumerate(symbols)}
    
    # Market beta exposures (simplified)
    market_returns = pd.Series(np.random.normal(0, 0.015, n_days), index=dates)
    beta_exposures = create_beta_exposures(df, market_returns)
    
    # Sector exposures
    sector_exposures = create_sector_exposures(df, sector_mapping)
    
    print(f"\nExposures created:")
    print(f"  Beta exposures: {len(beta_exposures)}")
    print(f"  Sector exposures: {len(sector_exposures)}")
    
    # Perform neutralization
    df_neutralized = neutralize_cs(df, 'signal', exposures={
        'beta': beta_exposures,
        **sector_exposures
    })
    
    # Analyze results
    print(f"\nNeutralization Results:")
    print(f"  Original signal mean: {df['signal'].mean():.4f}")
    print(f"  Original signal std: {df['signal'].std():.4f}")
    print(f"  Neutralized signal mean: {df_neutralized['signal_neu'].mean():.4f}")
    print(f"  Neutralized signal std: {df_neutralized['signal_neu'].std():.4f}")
    
    # Check cross-sectional properties
    daily_stats = df_neutralized.groupby('date')['signal_neu'].agg(['mean', 'std'])
    print(f"  Daily mean (should be ~0): {daily_stats['mean'].mean():.6f}")
    print(f"  Daily std: {daily_stats['std'].mean():.4f}")
    
    # Show sample results
    print(f"\nSample Results:")
    sample = df_neutralized.head(10)
    print(sample[['date', 'symbol', 'signal', 'signal_neu']].to_string(index=False))

if __name__ == "__main__":
    demo_neutralization()




