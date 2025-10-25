# core_functionality/evaluation/soft_volume.py
import numpy as np
import pandas as pd
from typing import Dict, List, Any
import logging

logger = logging.getLogger(__name__)

def compute_atr_pct(high, low, close, asof_idx, n=14):
    """Compute ATR percentage with fallback."""
    import numpy as np
    
    if len(high) < 2 or len(low) < 2 or len(close) < 2:
        return 0.01  # fallback to 1%
    
    i0 = max(1, asof_idx - n + 1)
    if i0 >= len(high):
        return 0.01
    
    # Calculate True Range
    tr = np.maximum.reduce([
        high[i0:asof_idx+1] - low[i0:asof_idx+1],
        np.abs(high[i0:asof_idx+1] - close[i0-1:asof_idx]),
        np.abs(low[i0:asof_idx+1]  - close[i0-1:asof_idx])
    ])
    
    atr = np.nanmean(tr) if tr.size else np.nan
    px = close[asof_idx]
    atr_pct = atr / px if (np.isfinite(atr) and atr > 0 and px > 0) else np.nan
    
    # fallback to 1% if NaN
    return atr_pct if np.isfinite(atr_pct) and atr_pct > 0 else 0.01


def horizon_noise_band(atr_pct, h, base=1.0, lo=0.005, hi=0.025):
    """
    Scale noise band by volatility and horizon.
    
    Args:
        atr_pct: ATR as percentage (e.g., 0.012 for 1.2%)
        h: horizon in days
        base: multiplier
        lo/hi: min/max noise band
    
    Returns:
        Noise band for horizon h
    """
    nb = base * atr_pct * (h ** 0.5)
    return float(np.clip(nb, lo, hi))

def decay_w_vol(w_vol, h, half_life=2.0):
    """
    Apply exponential decay to volume weight by horizon.
    
    Args:
        w_vol: raw volume weight
        h: horizon in days
        half_life: half-life in days
    
    Returns:
        Decayed volume weight
    """
    return 1.0 + (w_vol - 1.0) * (0.5 ** ((max(1, h) - 1) / half_life))

def breakdown_score(px_ref_low, px_now, eps_bps=10.0, w_vol=1.0):
    """
    Compute breakdown score (mirror of breakout) for AVOID recommendations.
    
    Args:
        px_ref_low: reference low price (e.g., 20D low)
        px_now: current price
        eps_bps: minimum breakdown threshold in basis points
        w_vol: volume weight multiplier
    
    Returns:
        Breakdown score (>= 1.0 means HIT)
    """
    eps = eps_bps / 1e4
    if px_ref_low <= 0 or not np.isfinite(px_now):
        return 0.0
    
    raw_edge = ((px_ref_low * (1.0 - eps)) / px_now) - 1.0
    edge = max(0.0, raw_edge)
    norm_edge = min(edge / max(eps, 1e-8), 2.0)
    return norm_edge * w_vol

def volume_weight(v_now, v_hist_mean, mode="sigmoid", lo=0.75, hi=1.30, k=3.0):
    """
    Compute soft volume weight instead of hard gate.
    
    Args:
        v_now: volume on the candidate day (t+h)
        v_hist_mean: rolling mean volume (e.g., 20D) up to as-of (no lookahead)
        mode: 'sigmoid' | 'tanh' | 'piecewise'
        lo/hi: clamp of weight
        k: slope/steepness around r=1
    
    Returns:
        Volume weight multiplier
    """
    if not (np.isfinite(v_now) and np.isfinite(v_hist_mean) and v_hist_mean > 0):
        return 1.0  # neutral when we can't measure

    r = float(v_now / v_hist_mean)
    r = np.clip(r, 0.2, 5.0)  # winsorize ratio

    if mode == "tanh":
        # map r in (0, inf) around 1.0 -> (-1, 1) then to [lo, hi]
        x = np.tanh(k*(r - 1.0))
        w = lo + (hi - lo) * (x + 1.0) / 2.0
    elif mode == "sigmoid":
        # classic logistic centered at 1.0
        x = 1.0 / (1.0 + np.exp(-k*(r - 1.0)))
        w = lo + (hi - lo) * x
    else:
        # Option B — piecewise table
        #  r >= 1.5 -> 1.30x, 1.2–1.5 -> 1.00x, 1.0–1.2 -> 0.90x, ~1.0 -> 0.75x
        if r >= 1.5: w = 1.30
        elif r >= 1.2: w = 1.00
        elif r >= 1.0: w = 0.90
        else: w = 0.75
    return float(np.clip(w, lo, hi))

def breakout_score(px_ref_high, px_now, eps_bps=10.0, w_vol=1.0, w_trend=1.0, w_squeeze=1.0):
    """
    Compute breakout score instead of boolean pass/fail.
    
    Args:
        px_ref_high: reference high price (e.g., 20D high)
        px_now: current price
        eps_bps: minimum breakout threshold in basis points
        w_vol: volume weight multiplier
        w_trend: trend weight multiplier
        w_squeeze: squeeze weight multiplier
    
    Returns:
        Breakout score (>= 1.0 means HIT)
    """
    eps = eps_bps / 1e4
    if not (np.isfinite(px_ref_high) and np.isfinite(px_now) and px_ref_high > 0):
        return 0.0
    
    raw_edge = (px_now / (px_ref_high * (1.0 + eps))) - 1.0
    edge = max(0.0, raw_edge)  # no negative score below threshold
    
    # normalize edge by eps so +eps -> ~1.0 before weights
    norm_edge = edge / max(eps, 1e-8)
    # cap to avoid outliers
    norm_edge = min(norm_edge, 2.0)
    
    return norm_edge * w_vol * w_trend * w_squeeze

def breakout_within_window_soft(df, asof_idx, horizons=(1,2,3,5),
                               price_col="close", vol_col="volume",
                               lookback_high=20, eps_bps=10.0,
                               vol_roll=20, vol_lo=0.75, vol_hi=1.30, vol_k=3.0,
                               min_hit_score=1.0, min_hit_score_long=0.8,
                               half_life=2.0):
    """
    Soft breakout detection with volume weighting.
    
    Returns:
        List of hit dictionaries with T, trigger, rule, w_vol, score, px, ref
    """
    hits = []
    
    # reference high excludes the as-of bar
    lb_start = max(0, asof_idx - lookback_high)
    ref_high = float(df[price_col].iloc[lb_start:asof_idx].max())
    
    if not np.isfinite(ref_high) or ref_high <= 0:
        return hits

    # Compute volume baseline
    v_mean = None
    if vol_col in df:
        v_hist = df[vol_col].iloc[max(0, asof_idx - vol_roll):asof_idx]
        v_hist = v_hist.dropna()
        if len(v_hist) >= max(10, vol_roll // 2):
            v_mean = float(v_hist.mean())

    for h in horizons:
        idx = asof_idx + h
        if idx >= len(df): 
            continue

        px = float(df[price_col].iloc[idx])
        v_now = float(df[vol_col].iloc[idx]) if vol_col in df else np.nan
        
        # Compute soft volume weight
        w_vol = volume_weight(v_now, v_mean, mode="sigmoid", lo=vol_lo, hi=vol_hi, k=vol_k)

        # Compute breakout score
        score = breakout_score(ref_high, px, eps_bps=eps_bps, w_vol=w_vol)

        # Determine hit threshold based on horizon
        bar = min_hit_score if h <= 2 else min_hit_score_long
        
        if score >= bar:
            hits.append({
                "T": h, 
                "trigger": "BO", 
                "rule": f"BO{lookback_high}D+{int(eps_bps)}bps",
                "w_vol": round(w_vol, 3), 
                "score": round(score, 3), 
                "px": px, 
                "ref": ref_high
            })
            
    return hits

def grade_with_soft_volume(df, asof_idx, rec, horizons=(1,2,3,5), 
                          breakout_kwargs: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Grade recommendation with soft volume weighting and volatility-aware bands.
    
    Returns:
        Dict with verdict, hit_horizon, trigger, rule, w_vol, score
    """
    if breakout_kwargs is None:
        breakout_kwargs = {}
    
    # Default verdict
    verdict = "MISS"
    hit_horizon = None
    trigger = ""
    rule = ""
    w_vol = None
    score = None
    
    # Check for soft breakouts first
    hits = breakout_within_window_soft(df, asof_idx, horizons, **breakout_kwargs)
    if hits:
        hit = hits[0]  # Take first hit
        verdict = "HIT"
        hit_horizon = hit["T"]
        trigger = hit["trigger"]
        rule = hit["rule"]
        w_vol = hit["w_vol"]
        score = hit["score"]
        return {"verdict": verdict, "hit_horizon": hit_horizon, "trigger": trigger, 
                "rule": rule, "w_vol": w_vol, "score": score}
    
    # For HOLD recommendations, use volatility-aware noise bands
    if rec == "HOLD" and asof_idx + 1 < len(df):
        try:
            from utils.eval_noise import calc_noise_band_pct
            
            # Calculate dynamic noise band
            band = calc_noise_band_pct(df, asof_idx, price_col="close", atr_col="atr_14",
                                     floor_bps=50, cap_bps=250, k_atr=0.35, k_stdev=1.0)
            
            # Check next day performance
            one_day_ret = df["close"].iloc[asof_idx+1] / df["close"].iloc[asof_idx] - 1.0
            hold_hit = abs(one_day_ret) <= band
            
            if hold_hit:
                verdict = "HIT"
                hit_horizon = 1
                trigger = "HOLD"
                rule = f"HOLD within {band*100:.1f}% noise band"
                w_vol = 1.0
                score = 1.0
                
        except Exception as e:
            logger.debug(f"Volatility band calculation failed: {e}")
            # Fallback to simple 0.5% band
            one_day_ret = df["close"].iloc[asof_idx+1] / df["close"].iloc[asof_idx] - 1.0
            if abs(one_day_ret) <= 0.005:  # 0.5%
                verdict = "HIT"
                hit_horizon = 1
                trigger = "HOLD"
                rule = "HOLD within 0.5% band (fallback)"
                w_vol = 1.0
                score = 1.0
    
    return {"verdict": verdict, "hit_horizon": hit_horizon, "trigger": trigger, 
            "rule": rule, "w_vol": w_vol, "score": score}
