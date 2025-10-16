# core_functionality/datetime_utils.py
import pandas as pd
from pandas.api.types import is_datetime64_any_dtype, is_datetime64tz_dtype
import logging

logger = logging.getLogger(__name__)


# NSE / most India equities settle on local calendar day.
# We map ANY timestamp to the *local calendar date* in Asia/Kolkata, then return tz-naive midnight.
def to_trade_date(s, market_tz: str = "Asia/Kolkata", assume_naive_tz: str = "UTC") -> pd.Series:
    """
    Convert any datetime series to canonical trade date.

    Maps ANY timestamp to the local calendar date in Asia/Kolkata, then returns tz-naive midnight.
    This ensures consistent date keys for aggregation and merging.

    Args:
        s: datetime series (tz-aware or tz-naive)
        market_tz: Market timezone (default: Asia/Kolkata for NSE)
        assume_naive_tz: Assumed timezone for tz-naive inputs (default: UTC)

    Returns:
        pd.Series: tz-naive datetime series with normalized trade dates
    """
    # Convert to Series if it's a DatetimeIndex
    if isinstance(s, pd.DatetimeIndex):
        s = pd.Series(s)

    # ensure datetime dtype
    s = pd.to_datetime(s, errors="coerce", utc=False)

    if is_datetime64tz_dtype(s):
        # already tz-aware → convert to local market tz
        local = s.dt.tz_convert(market_tz)
    else:
        # tz-naive → interpret as assume_naive_tz, then convert to local
        s_aware = s.dt.tz_localize(assume_naive_tz, nonexistent="shift_forward", ambiguous="NaT")
        local = s_aware.dt.tz_convert(market_tz)

    # Use LOCAL calendar date (this collapses all intraday stamps to the local trading day)
    # Return as tz-naive midnight so every downstream merge/groupby uses the same key type.
    return pd.to_datetime(local.dt.date)


def _assert_reasonable_exposure(daily_expo: pd.DataFrame, label: str):
    """Assert that daily exposure aggregation looks reasonable."""
    med, mean = float(daily_expo["gross"].median()), float(daily_expo["gross"].mean())
    if med == 0.0 and mean > 0.05:
        raise AssertionError(
            f"[{label}] gross exposure median=0 but mean={mean:.3f}. "
            "Likely date-key mismatch. Ensure to_trade_date was applied."
        )


def _assert_merge_overlap(
    left: pd.DataFrame, right: pd.DataFrame, on=("symbol", "date"), label="merge"
):
    """Assert that merge will have reasonable overlap."""
    L = set(map(tuple, left[list(on)].drop_duplicates().values))
    R = set(map(tuple, right[list(on)].drop_duplicates().values))
    inter = len(L & R)
    if inter == 0:
        # Surface the top 3 sample keys for fast debugging
        l_samp = list(L)[:3]
        r_samp = list(R)[:3]
        raise AssertionError(
            f"[{label}] zero overlap on {on}. Examples left={l_samp}, right={r_samp}. "
            "Apply to_trade_date on both inputs."
        )


def to_trade_date_close(
    s, market_tz="Asia/Kolkata", close_hour=15, close_minute=30, assume_naive_tz="UTC"
):
    """
    Convert to trade date aligned to session close.

    If timestamp is AFTER close, date = that day, else previous business day.
    Use this variant only if you confirm an off-by-one relative to session close.
    """
    s = pd.to_datetime(s, errors="coerce", utc=False)
    s = (
        s.dt.tz_localize(assume_naive_tz, nonexistent="shift_forward", ambiguous="NaT")
        if not is_datetime64tz_dtype(s)
        else s
    )
    local = (s if is_datetime64tz_dtype(s) else s).dt.tz_convert(market_tz)
    # If timestamp is AFTER close, date = that day, else previous business day.
    after_close = (local.dt.hour > close_hour) | (
        (local.dt.hour == close_hour) & (local.dt.minute >= close_minute)
    )
    trade_date = pd.to_datetime(local.dt.date)
    trade_date = trade_date.where(after_close, trade_date - pd.Timedelta(days=1))
    return trade_date
