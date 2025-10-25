"""
Dynamic, volatility-aware noise bands for HOLD evaluation.
"""
import numpy as np

def calc_noise_band_pct(df, asof_idx, price_col="close", atr_col="atr_14",
                        floor_bps=50, cap_bps=250, k_atr=0.35, k_stdev=1.00):
    """
    Returns tolerance in percent (e.g., 0.008 = 0.8%).
    Uses ATR% and 20D stdev to adapt to volatility.
    noise = max(floor, min(cap, k_atr*ATR% + k_stdev*stdev20%))
    """
    if asof_idx <= 20 or asof_idx >= len(df):
        return floor_bps / 10000.0

    p = float(df[price_col].iloc[asof_idx])
    if not np.isfinite(p) or p <= 0:
        return floor_bps / 10000.0

    # ATR% if available
    atr_pct = None
    if atr_col in df.columns:
        atr = float(df[atr_col].iloc[asof_idx])
        if np.isfinite(atr) and atr > 0:
            atr_pct = atr / p

    # 20D stdev of daily returns
    ret = df[price_col].pct_change()
    stdev20 = float(ret.iloc[asof_idx-20:asof_idx].std()) if asof_idx >= 20 else 0.0
    stdev20 = stdev20 if np.isfinite(stdev20) else 0.0

    base = 0.0
    if atr_pct is not None:
        base += k_atr * atr_pct
    base += k_stdev * stdev20

    floor = floor_bps / 10000.0
    cap = cap_bps / 10000.0
    return max(floor, min(cap, base))
