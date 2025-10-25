"""
Momentum-confirmed BUY promoter for strong names in bull regimes.
"""
import numpy as np

def rs_percentile(df, asof_idx, price_col="close", lookback=63):
    """
    Simple RS proxy: % off 63D low vs 63D range.
    Returns value in [0, 1] where 1.0 = at 63D high.
    """
    start = max(0, asof_idx - lookback + 1)
    win = df.iloc[start:asof_idx+1]
    low = float(win[price_col].min())
    high = float(win[price_col].max())
    px = float(win[price_col].iloc[-1])
    if not all(np.isfinite([low, high, px])) or high <= low:
        return 0.0
    return (px - low) / (high - low)  # 0..1

def momentum_buy_trigger(df, asof_idx,
                         price_col="close", vol_col="volume",
                         ma_fast_col="sma_20", ma_med_col="sma_50", ma_slow_col="sma_200",
                         lookback_high=20, eps_bps=15, vol_lookback=20, vol_mult=1.5,
                         rs_lb=0.75):
    """
    Momentum BUY trigger conditions:
      1) Trend: close > SMA50 > SMA200 (or at least close > both)
      2) Breakout setup: close >= (1+eps) * 20D high
      3) Volume thrust: volume >= 1.5x 20D avg (optional if vol missing)
      4) RS percentile >= 75th internally (0..1 scale)
    
    Returns: (triggered: bool, reasons: list[str])
    """
    if asof_idx <= max(lookback_high, vol_lookback, 200):
        return False, []

    px = float(df[price_col].iloc[asof_idx])
    s50 = df[ma_med_col].iloc[asof_idx] if ma_med_col in df else np.nan
    s200 = df[ma_slow_col].iloc[asof_idx] if ma_slow_col in df else np.nan
    s50_ok = np.isfinite(s50) and px > float(s50)
    s200_ok = np.isfinite(s200) and px > float(s200)
    if not (s50_ok and s200_ok):
        return False, []

    # Breakout check
    start = asof_idx - lookback_high
    level = float(df[price_col].iloc[start:asof_idx].max())
    if not np.isfinite(level) or level <= 0:
        return False, []
    eps = eps_bps / 10000.0
    brk_ok = px >= level * (1.0 + eps)

    # Volume thrust check
    vol_ok = True
    if vol_col in df:
        v = float(df[vol_col].iloc[asof_idx])
        vavg = float(df[vol_col].iloc[asof_idx - vol_lookback:asof_idx].mean())
        vol_ok = (np.isfinite(v) and np.isfinite(vavg) and vavg > 0 and (v >= vol_mult * vavg))

    # Relative strength check
    rs = rs_percentile(df, asof_idx, price_col=price_col, lookback=63)
    rs_ok = rs >= rs_lb

    # Collect reasons
    reasons = []
    if brk_ok: reasons.append("breakout≥20D high+eps")
    if vol_ok: reasons.append("volume≥1.5×20D")
    if rs_ok:  reasons.append("RS≥75th")
    if s50_ok and s200_ok: reasons.append("trend: close>50>200")

    # All conditions must be met
    ok = (brk_ok and vol_ok and rs_ok and s50_ok and s200_ok)
    return ok, reasons
