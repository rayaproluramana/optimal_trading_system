from __future__ import annotations
import pandas as pd

def prune_weak_symbols(trades_like: pd.DataFrame, min_trades=25, min_avg_conf=0.505):
    """
    Identify symbols that consistently underperform based on trade count and average confidence.
    
    Args:
        trades_like: DataFrame with columns ['symbol', 'confidence'] (and optionally 'trades')
        min_trades: Minimum number of trades to consider a symbol for pruning
        min_avg_conf: Minimum average confidence threshold for keeping a symbol
        
    Returns:
        Set of symbol names that should be pruned
    """
    g = trades_like.groupby("symbol").agg(trades=("symbol","size"), avg_conf=("confidence","mean"))
    bad = set(g[(g["trades"]>=min_trades) & (g["avg_conf"]<min_avg_conf)].index)
    return bad


















