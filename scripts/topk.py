#!/usr/bin/env python3
"""
Top-K Selector (Constant Signal Density)
Select top K signals per day to maintain constant signal density
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any
import warnings
warnings.filterwarnings('ignore')

def select_topk(df: pd.DataFrame, 
               score_col: str, 
               k: int = 20) -> pd.DataFrame:
    """
    Select top K signals per day
    
    Args:
        df: DataFrame with date, symbol, and score columns
        score_col: Column name of scores to rank
        k: Number of top signals to select per day
        
    Returns:
        DataFrame with selection indicator
    """
    sel = []
    
    for dt, g in df.groupby('date'):
        # Select top K
        top = g.nlargest(k, score_col).assign(sel=1)
        
        # Mark rest as not selected
        rest = g.drop(top.index).assign(sel=0)
        
        sel.append(pd.concat([top, rest]))
    
    return pd.concat(sel).sort_index()

def select_topk_percentile(df: pd.DataFrame, 
                          score_col: str, 
                          percentile: float = 0.1) -> pd.DataFrame:
    """
    Select top percentile of signals per day
    
    Args:
        df: DataFrame with date, symbol, and score columns
        score_col: Column name of scores to rank
        percentile: Percentile threshold (0-1)
        
    Returns:
        DataFrame with selection indicator
    """
    sel = []
    
    for dt, g in df.groupby('date'):
        # Calculate threshold
        threshold = g[score_col].quantile(1 - percentile)
        
        # Select above threshold
        top = g[g[score_col] >= threshold].assign(sel=1)
        rest = g[g[score_col] < threshold].assign(sel=0)
        
        sel.append(pd.concat([top, rest]))
    
    return pd.concat(sel).sort_index()

def select_topk_adaptive(df: pd.DataFrame, 
                        score_col: str, 
                        base_k: int = 20,
                        volatility_factor: float = 0.5) -> pd.DataFrame:
    """
    Adaptive top-K selection based on market volatility
    
    Args:
        df: DataFrame with date, symbol, and score columns
        score_col: Column name of scores to rank
        base_k: Base number of signals
        volatility_factor: Factor to adjust K based on volatility
        
    Returns:
        DataFrame with adaptive selection
    """
    sel = []
    
    for dt, g in df.groupby('date'):
        # Calculate adaptive K based on score volatility
        score_std = g[score_col].std()
        adaptive_k = max(1, int(base_k * (1 + volatility_factor * score_std)))
        
        # Select top adaptive K
        top = g.nlargest(adaptive_k, score_col).assign(sel=1)
        rest = g.drop(top.index).assign(sel=0)
        
        sel.append(pd.concat([top, rest]))
    
    return pd.concat(sel).sort_index()

def select_topk_with_constraints(df: pd.DataFrame, 
                                score_col: str, 
                                k: int = 20,
                                constraints: Dict[str, Any] = None) -> pd.DataFrame:
    """
    Top-K selection with additional constraints
    
    Args:
        df: DataFrame with date, symbol, and score columns
        score_col: Column name of scores to rank
        k: Number of top signals to select
        constraints: Dictionary of constraints (e.g., {'min_score': 0.1, 'max_sector_pct': 0.3})
        
    Returns:
        DataFrame with constrained selection
    """
    if constraints is None:
        constraints = {}
    
    sel = []
    
    for dt, g in df.groupby('date'):
        # Apply constraints
        filtered_g = g.copy()
        
        if 'min_score' in constraints:
            filtered_g = filtered_g[filtered_g[score_col] >= constraints['min_score']]
        
        if 'max_sector_pct' in constraints and 'sector' in filtered_g.columns:
            # Limit sector concentration
            sector_counts = filtered_g['sector'].value_counts()
            max_sector_count = int(len(filtered_g) * constraints['max_sector_pct'])
            
            for sector, count in sector_counts.items():
                if count > max_sector_count:
                    sector_symbols = filtered_g[filtered_g['sector'] == sector]
                    keep_symbols = sector_symbols.nlargest(max_sector_count, score_col).index
                    filtered_g = filtered_g.drop(sector_symbols.index.difference(keep_symbols))
        
        # Select top K from filtered data
        if len(filtered_g) > 0:
            top = filtered_g.nlargest(min(k, len(filtered_g)), score_col).assign(sel=1)
            rest = g.drop(top.index).assign(sel=0)
        else:
            top = pd.DataFrame()
            rest = g.assign(sel=0)
        
        sel.append(pd.concat([top, rest]))
    
    return pd.concat(sel).sort_index()

def analyze_selection_quality(df: pd.DataFrame, 
                            score_col: str, 
                            selection_col: str = 'sel',
                            forward_returns: str = None) -> Dict[str, float]:
    """
    Analyze the quality of signal selection
    
    Args:
        df: DataFrame with scores and selection
        score_col: Column name of scores
        selection_col: Column name of selection indicator
        forward_returns: Column name of forward returns (optional)
        
    Returns:
        Dictionary with selection quality metrics
    """
    selected = df[df[selection_col] == 1]
    
    metrics = {
        'selection_rate': len(selected) / len(df),
        'avg_score_selected': selected[score_col].mean(),
        'avg_score_all': df[score_col].mean(),
        'score_improvement': selected[score_col].mean() / df[score_col].mean() - 1,
        'score_std_selected': selected[score_col].std(),
        'score_std_all': df[score_col].std()
    }
    
    if forward_returns and forward_returns in df.columns:
        metrics['return_selected'] = selected[forward_returns].mean()
        metrics['return_all'] = df[forward_returns].mean()
        metrics['return_improvement'] = selected[forward_returns].mean() / df[forward_returns].mean() - 1
    
    return metrics

def demo_topk():
    """Demonstrate top-K selection functionality"""
    print("=== Top-K Selector Demo ===")
    
    # Generate test data
    np.random.seed(42)
    n_symbols = 100
    n_days = 50
    
    symbols = [f"SYMBOL_{i:03d}" for i in range(n_symbols)]
    dates = pd.date_range('2023-01-01', periods=n_days, freq='D')
    
    # Create test data
    data = []
    for date in dates:
        for symbol in symbols:
            # Generate scores with some predictive power
            score = np.random.normal(0, 1)
            forward_return = score * 0.1 + np.random.normal(0, 0.5)  # Some signal
            
            data.append({
                'date': date,
                'symbol': symbol,
                'score': score,
                'forward_return': forward_return,
                'sector': f"SECTOR_{hash(symbol) % 5}"  # 5 sectors
            })
    
    df = pd.DataFrame(data)
    
    print(f"Generated {len(df)} data points")
    print(f"Symbols: {n_symbols}, Days: {n_days}")
    
    # Test different selection methods
    k = 20
    
    # Fixed top-K
    df_fixed = select_topk(df, 'score', k)
    
    # Percentile-based
    df_percentile = select_topk_percentile(df, 'score', 0.1)
    
    # Adaptive
    df_adaptive = select_topk_adaptive(df, 'score', k, 0.5)
    
    # With constraints
    constraints = {'min_score': 0.1, 'max_sector_pct': 0.3}
    df_constrained = select_topk_with_constraints(df, 'score', k, constraints)
    
    print(f"\nSelection Results:")
    print(f"  Fixed top-{k}: {len(df_fixed[df_fixed['sel'] == 1])} selections")
    print(f"  Percentile (10%): {len(df_percentile[df_percentile['sel'] == 1])} selections")
    print(f"  Adaptive: {len(df_adaptive[df_adaptive['sel'] == 1])} selections")
    print(f"  Constrained: {len(df_constrained[df_constrained['sel'] == 1])} selections")
    
    # Analyze selection quality
    methods = {
        'Fixed': df_fixed,
        'Percentile': df_percentile,
        'Adaptive': df_adaptive,
        'Constrained': df_constrained
    }
    
    print(f"\nSelection Quality Analysis:")
    for method_name, method_df in methods.items():
        quality = analyze_selection_quality(method_df, 'score', 'sel', 'forward_return')
        print(f"  {method_name}:")
        print(f"    Selection Rate: {quality['selection_rate']:.1%}")
        print(f"    Score Improvement: {quality['score_improvement']:.1%}")
        print(f"    Return Improvement: {quality['return_improvement']:.1%}")
    
    # Show daily selection patterns
    print(f"\nDaily Selection Patterns:")
    daily_selections = df_fixed.groupby('date')['sel'].sum()
    print(f"  Mean daily selections: {daily_selections.mean():.1f}")
    print(f"  Std daily selections: {daily_selections.std():.1f}")
    print(f"  Min daily selections: {daily_selections.min()}")
    print(f"  Max daily selections: {daily_selections.max()}")
    
    # Show sample results
    print(f"\nSample Results:")
    sample = df_fixed.head(10)
    print(sample[['date', 'symbol', 'score', 'sel']].to_string(index=False))

if __name__ == "__main__":
    demo_topk()
