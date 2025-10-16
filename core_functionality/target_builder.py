from __future__ import annotations
import numpy as np
import pandas as pd
from dataclasses import dataclass

@dataclass
class TargetConfig:
    min_conf_entry: float = 0.25     # enter only if confidence >= this
    exit_on_sign_flip: bool = True   # cut to 0 or flip when sign changes
    max_hold_days: int | None = None # force-flat after N days
    stop_loss_pct: float | None = None    # from entry price (e.g. 0.03 = -3%)
    take_profit_pct: float | None = None  # from entry price
    target_notional_per_trade: float = 1.0  # unitless; execution layer sizes later
    flip_signals: bool = False       # flip all prediction signs (for testing)

def _signal_side(pred: pd.Series) -> pd.Series:
    # +1 for long, -1 for short, 0 for flat around 0
    return np.sign(pred).astype(int)

def build_daily_targets(
    df: pd.DataFrame,
    cfg: TargetConfig,
) -> pd.DataFrame:
    """
    Input df (wide or long merged) must contain rows per (date, symbol) with:
      ['date','symbol','prediction','confidence','price'] (price = exec/ref price)
    Returns long table with desired target side in {-1,0,1} and flags for exits.
    """
    # Handle both 'prediction' and 'expected_return' columns
    if 'prediction' in df.columns:
        pred_col = 'prediction'
    elif 'expected_return' in df.columns:
        pred_col = 'expected_return'
    else:
        raise ValueError(f"build_daily_targets: missing prediction column. Available: {list(df.columns)}")
    
    req = {"date","symbol","confidence"}
    req.add(pred_col)
    if not req.issubset(df.columns):
        missing = sorted(req - set(df.columns))
        raise ValueError(f"build_daily_targets: missing columns: {missing}")
    z = df.copy()
    z["date"] = pd.to_datetime(z["date"])
    z = z.sort_values(["symbol","date"])

    # base signal: side & entry filter
    # Apply signal flipping if configured
    if cfg.flip_signals:
        z[pred_col] = -z[pred_col]  # Flip all predictions
    
    z["raw_side"] = _signal_side(z[pred_col])
    z["eligible"] = (z["confidence"] >= float(cfg.min_conf_entry)).astype(int)
    z["desired_side"] = z["raw_side"] * z["eligible"]

    # per-symbol stateful rules (max-hold, SL/TP)
    out = []
    for sym, g in z.groupby("symbol", sort=False):
        g = g.copy()
        pos = 0
        entry_px = np.nan
        hold = 0
        want = []
        for _, r in g.iterrows():
            side = int(r["desired_side"])
            px = float(r.get("price", np.nan))

            # optional risk exits: if in a position and SL/TP triggers, force flat
            if pos != 0 and not np.isnan(px):
                if cfg.stop_loss_pct is not None and not np.isnan(entry_px):
                    dd = (px - entry_px) / entry_px * (1 if pos>0 else -1)
                    if dd <= -float(cfg.stop_loss_pct):
                        side = 0
                if cfg.take_profit_pct is not None and not np.isnan(entry_px):
                    up = (px - entry_px) / entry_px * (1 if pos>0 else -1)
                    if up >= float(cfg.take_profit_pct):
                        side = 0
            # max-hold
            if pos != 0 and cfg.max_hold_days is not None and hold >= cfg.max_hold_days:
                side = 0

            # exit on sign flip (convert from +1 to -1 or vice-versa through 0)
            if cfg.exit_on_sign_flip and pos != 0 and side*pos < 0:
                # first flat, next day flip will be handled naturally
                side = 0

            # state transitions
            if pos == 0 and side != 0:
                entry_px = px
                hold = 0
            elif pos != 0 and side == 0:
                entry_px = np.nan
                hold = 0
            elif pos != 0 and side == pos:
                hold += 1
            else:
                hold = 0

            pos = side
            want.append(side)

        g["target_side"] = want
        out.append(g)
    t = pd.concat(out, axis=0)
    t["target_notional_unit"] = float(cfg.target_notional_per_trade)
    return t[["date","symbol",pred_col,"confidence","target_side","target_notional_unit"] + ([c for c in ["price"] if c in t.columns])]
