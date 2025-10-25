"""
Sector rotation tilt to reward leadership in strong sectors.
"""
import numpy as np
import pandas as pd

def compute_sector_strength(universe_df, asof_ts, sector_map, price_col="close", ma_col="sma_50"):
    """
    Compute sector strength based on % of stocks above 50DMA.
    
    Args:
        universe_df: long panel with ['date','symbol',price_col,ma_col]
        asof_ts: timestamp to evaluate at
        sector_map: dict symbol->sector
        price_col: price column name
        ma_col: moving average column name
    
    Returns:
        dict: sector -> strength in [0,1] as % above 50DMA at asof.
    """
    df = universe_df
    snap = df[df["date"] == asof_ts].copy()
    if snap.empty: 
        return {}

    snap["sector"] = snap["symbol"].map(sector_map)
    snap = snap.dropna(subset=["sector"])
    if snap.empty: 
        return {}

    # Check if stocks are above their 50DMA
    cond = (snap[price_col] > snap[ma_col])
    grp = cond.groupby(snap["sector"])
    strength = grp.mean().to_dict()  # fraction above 50DMA
    return {k: float(v) for k, v in strength.items() if np.isfinite(v)}

def apply_sector_tilt(score, sector_name, sector_strength, market_strength, alpha=0.10):
    """
    Apply sector tilt to score based on sector vs market strength.
    
    Args:
        score: base score
        sector_name: sector name
        sector_strength: sector strength (0-1)
        market_strength: market strength (0-1)
        alpha: tilt factor (0.10 = +10% at 100% sector leadership)
    
    Returns:
        adjusted score
    """
    if sector_strength is None:
        return score
        
    # Emphasize sectors outperforming market breadth
    tilt = 1.0 + alpha * (sector_strength - market_strength)
    return score * max(0.9, min(1.15, tilt))  # clamp to reasonable range
