#!/usr/bin/env python3
"""
Cross-sectional Rank & Z-score Normalization
Robust scaling to handle outliers and improve signal quality
"""

import pandas as pd
import numpy as np
from typing import List
import warnings
warnings.filterwarnings('ignore')

def xs_rank(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """
    Cross-sectional rank normalization (percentile ranks)
    
    Args:
        df: DataFrame with date and signal columns
        cols: List of column names to rank
        
    Returns:
        DataFrame with new rank columns
    """
    df = df.copy()
    
    for c in cols:
        if c in df.columns:
            df[c + "_rank"] = df.groupby('date')[c].rank(pct=True)
    
    return df

def xs_zscore(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """
    Cross-sectional z-score normalization
    
    Args:
        df: DataFrame with date and signal columns
        cols: List of column names to z-score
        
    Returns:
        DataFrame with new z-score columns
    """
    df = df.copy()
    
    for c in cols:
        if c in df.columns:
            g = df.groupby('date')[c]
            mean = g.transform('mean')
            std = g.transform('std') + 1e-9  # Avoid division by zero
            df[c + "_z"] = (df[c] - mean) / std
    
    return df

def xs_winsorize(df: pd.DataFrame, cols: List[str], limits: tuple = (0.01, 0.01)) -> pd.DataFrame:
    """
    Cross-sectional winsorization to handle outliers
    
    Args:
        df: DataFrame with date and signal columns
        cols: List of column names to winsorize
        limits: Tuple of (lower_limit, upper_limit) for winsorization
        
    Returns:
        DataFrame with winsorized columns
    """
    df = df.copy()
    
    for c in cols:
        if c in df.columns:
            df[c + "_win"] = df.groupby('date')[c].transform(
                lambda x: x.clip(lower=x.quantile(limits[0]), upper=x.quantile(1 - limits[1]))
            )
    
    return df

def xs_robust_scale(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """
    Cross-sectional robust scaling using median and IQR
    
    Args:
        df: DataFrame with date and signal columns
        cols: List of column names to scale
        
    Returns:
        DataFrame with robust scaled columns
    """
    df = df.copy()
    
    for c in cols:
        if c in df.columns:
            g = df.groupby('date')[c]
            median = g.transform('median')
            q75 = g.transform(lambda x: x.quantile(0.75))
            q25 = g.transform(lambda x: x.quantile(0.25))
            iqr = q75 - q25 + 1e-9  # Avoid division by zero
            df[c + "_robust"] = (df[c] - median) / iqr
    
    return df

def xs_normalize_comprehensive(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """
    Apply comprehensive cross-sectional normalization
    
    Args:
        df: DataFrame with date and signal columns
        cols: List of column names to normalize
        
    Returns:
        DataFrame with all normalization variants
    """
    df = df.copy()
    
    # Apply all normalization methods
    df = xs_rank(df, cols)
    df = xs_zscore(df, cols)
    df = xs_winsorize(df, cols)
    df = xs_robust_scale(df, cols)
    
    return df

def analyze_normalization_impact(df: pd.DataFrame, 
                               original_col: str, 
                               normalized_cols: List[str]) -> pd.DataFrame:
    """
    Analyze the impact of different normalization methods
    
    Args:
        df: DataFrame with original and normalized columns
        original_col: Original column name
        normalized_cols: List of normalized column names
        
    Returns:
        DataFrame with normalization impact analysis
    """
    analysis = []
    
    for col in [original_col] + normalized_cols:
        if col in df.columns:
            stats = {
                'method': col,
                'mean': df[col].mean(),
                'std': df[col].std(),
                'skewness': df[col].skew(),
                'kurtosis': df[col].kurtosis(),
                'min': df[col].min(),
                'max': df[col].max(),
                'outlier_pct': np.mean(np.abs(df[col]) > 3 * df[col].std())
            }
            analysis.append(stats)
    
    return pd.DataFrame(analysis)

def demo_normalization():
    """Demonstrate cross-sectional normalization"""
    print("=== Cross-sectional Normalization Demo ===")
    
    # Generate test data with outliers
    np.random.seed(42)
    n_symbols = 100
    n_days = 50
    
    symbols = [f"SYMBOL_{i:03d}" for i in range(n_symbols)]
    dates = pd.date_range('2023-01-01', periods=n_days, freq='D')
    
    # Create test data with outliers
    data = []
    for date in dates:
        for symbol in symbols:
            # Generate signal with occasional outliers
            if np.random.random() < 0.05:  # 5% outliers
                signal = np.random.normal(0, 5)  # Large outliers
            else:
                signal = np.random.normal(0, 1)  # Normal distribution
            
            data.append({
                'date': date,
                'symbol': symbol,
                'signal': signal
            })
    
    df = pd.DataFrame(data)
    
    print(f"Generated {len(df)} data points")
    print(f"Symbols: {n_symbols}, Days: {n_days}")
    
    # Analyze original signal
    print(f"\nOriginal Signal Statistics:")
    print(f"  Mean: {df['signal'].mean():.4f}")
    print(f"  Std: {df['signal'].std():.4f}")
    print(f"  Skewness: {df['signal'].skew():.4f}")
    print(f"  Kurtosis: {df['signal'].kurtosis():.4f}")
    print(f"  Outlier %: {np.mean(np.abs(df['signal']) > 3 * df['signal'].std()):.1%}")
    
    # Apply comprehensive normalization
    df_normalized = xs_normalize_comprehensive(df, ['signal'])
    
    # Analyze normalization impact
    analysis = analyze_normalization_impact(df_normalized, 'signal', 
                                          ['signal_rank', 'signal_z', 'signal_win', 'signal_robust'])
    
    print(f"\nNormalization Impact Analysis:")
    print(analysis.to_string(index=False, float_format='%.4f'))
    
    # Show daily cross-sectional properties
    print(f"\nDaily Cross-sectional Properties:")
    daily_stats = df_normalized.groupby('date')[['signal', 'signal_rank', 'signal_z']].agg(['mean', 'std'])
    print(f"  Original signal daily mean: {daily_stats[('signal', 'mean')].mean():.6f}")
    print(f"  Rank normalized daily mean: {daily_stats[('signal_rank', 'mean')].mean():.6f}")
    print(f"  Z-score normalized daily mean: {daily_stats[('signal_z', 'mean')].mean():.6f}")
    
    # Show sample results
    print(f"\nSample Results:")
    sample = df_normalized.head(10)
    print(sample[['date', 'symbol', 'signal', 'signal_rank', 'signal_z']].to_string(index=False))

if __name__ == "__main__":
    demo_normalization()
