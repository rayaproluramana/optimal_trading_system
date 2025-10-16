from __future__ import annotations
import numpy as np
import pandas as pd


def compute_rolling_beta(
    returns_wide: pd.DataFrame,  # index=tickers, columns=dates (UTC), values=1d returns
    market_ret: pd.Series,  # index=dates (UTC), values=1d market returns
    window: int = 60,
    min_periods: int = 40,
    method: str = "rolling",  # or "ewm"
    halflife: int = 20,
) -> pd.DataFrame:
    """
    Returns DataFrame of betas (index=tickers, columns=dates).
    Aligns dates; guards against tiny var; no exceptions on missing data.
    """
    # align
    dates = returns_wide.columns.intersection(pd.Index(market_ret.index))
    R = returns_wide.loc[:, dates].astype(float)
    M = pd.Series(market_ret.loc[dates], index=dates, dtype=float)

    betas = pd.DataFrame(index=R.index, columns=dates, dtype=float)

    if method == "ewm":
        # EWM covariance/variance per name (OK for ≤ few hundred names)
        for name in R.index:
            r = R.loc[name]
            cov = r.ewm(halflife=halflife, min_periods=min_periods, adjust=False).cov(M)
            var = M.ewm(halflife=halflife, min_periods=min_periods, adjust=False).var()
            b = cov / (var + 1e-12)
            betas.loc[name] = b.values
    else:
        # Rolling window covariance/variance
        m_var = pd.Series(M).rolling(window, min_periods=min_periods).var()
        for name in R.index:
            r = R.loc[name]
            cov = r.rolling(window, min_periods=min_periods).cov(M)
            b = cov / (m_var + 1e-12)
            betas.loc[name] = b.values

    # Clean up
    betas = betas.replace([np.inf, -np.inf], np.nan)
    return betas
