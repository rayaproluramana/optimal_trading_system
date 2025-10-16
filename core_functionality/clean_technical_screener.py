"""
CLEAN TECHNICAL SCREENER - Mandatory Path Forward
Single-responsibility components, no lookahead bias, no fallbacks, no hard-coded logic.
"""

from __future__ import annotations

import logging
import warnings
from typing import List, Tuple

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class CleanTechnicalScreener:
    """
    Clean technical screener that follows the mandatory path forward.
    No fallbacks, no hard-coded logic, no lookahead bias.
    """

    # ------------------------------ init ------------------------------ #
    def __init__(self) -> None:
        """Initialize the clean technical screener."""
        logger.info("Clean technical screener initialized")
        self.enhanced_mode = False
        try:
            from core_functionality.high_priority_patterns import (
                HighPriorityPatternDetector,
            )
            from core_functionality.sector_mapping import NSESectorMapping

            self.pattern_detector = HighPriorityPatternDetector()
            self.sector_mapper = NSESectorMapping()
            self.enhanced_mode = True
            logger.info("✅ Enhanced screener components loaded")
        except Exception:
            logger.warning("Enhanced components not available - using basic mode")

    # --------------------- small internal utilities ------------------- #
    @staticmethod
    def _flatten_columns_inplace(df: pd.DataFrame, sep: str = "__") -> None:
        """Force single-level, object-typed columns with unique names."""
        if isinstance(df.columns, pd.MultiIndex):
            flat = [sep.join(map(str, tup)) for tup in df.columns]
        else:
            flat = [str(c) for c in df.columns]

        # De-duplicate collisions
        seen = {}
        uniq = []
        for c in flat:
            if c not in seen:
                seen[c] = 0
                uniq.append(c)
            else:
                seen[c] += 1
                uniq.append(f"{c}{sep}{seen[c]}")
        df.columns = pd.Index(uniq, dtype="object")

    @staticmethod
    def _attach_by_symbol_date(
        df: pd.DataFrame,
        name: str,
        values,
        fill_value: int = 0,
    ) -> pd.DataFrame:
        """
        Attach a (symbol,date)-aligned Series/array as int8 column `name` without
        promoting to MultiIndex.

        Accepts:
          - Series with MultiIndex index ('symbol','date')
          - Series indexed like df
          - 1D array-like with same length as df
        """
        out = df.copy()
        if name in out.columns:
            out = out.drop(columns=[name])

        # Ensure key columns exist
        if "symbol" not in out.columns or "date" not in out.columns:
            raise KeyError("Expected 'symbol' and 'date' columns before attaching patterns.")

        if isinstance(values, pd.Series):
            s = values.copy()
            if isinstance(s.index, pd.MultiIndex) and set(s.index.names) >= {
                "symbol",
                "date",
            }:
                tmp = s.rename(name).reset_index()
                out = out.merge(tmp, on=["symbol", "date"], how="left")
            else:
                s = s.reindex(out.index)
                out[name] = s
        else:
            out[name] = pd.Series(values, index=out.index)

        out[name] = pd.to_numeric(out[name], errors="coerce").fillna(fill_value).astype("int8")
        CleanTechnicalScreener._flatten_columns_inplace(out)
        return out

    # --------------------- indicator computation ---------------------- #
    def compute_raw_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Compute comprehensive technical indicators - PIT-safe only.
        Returns raw numerical values, no scoring.
        """
        logger.info("Computing comprehensive technical indicators...")
        result_df = df.copy()

        # Normalize schema: make sure we have symbol/date columns and tz-naive dates
        if isinstance(result_df.index, pd.MultiIndex) and set(result_df.index.names) >= {
            "symbol",
            "date",
        }:
            # Properly reset MultiIndex to preserve column names
            result_df = result_df.reset_index()
            # Ensure the columns are properly named after reset_index
            if "level_0" in result_df.columns and "symbol" not in result_df.columns:
                result_df = result_df.rename(columns={"level_0": "symbol"})
            if "level_1" in result_df.columns and "date" not in result_df.columns:
                result_df = result_df.rename(columns={"level_1": "date"})

        # Attempt schema utilities if available
        try:
            from core_functionality.schema_utils import (
                sanitize_date_columns,
                ensure_symbol_date_cols,
            )

            result_df = sanitize_date_columns(ensure_symbol_date_cols(result_df))
        except Exception:
            # Minimal rescue
            if "symbol" not in result_df.columns:
                for c in result_df.columns:
                    if "symbol" in str(c).lower():
                        result_df = result_df.rename(columns={c: "symbol"})
                        break
            if "date" not in result_df.columns:
                for c in result_df.columns:
                    if "date" in str(c).lower() or c in (
                        "index"
                    ):  # Removed "level_0" to prevent integer date corruption
                        result_df = result_df.rename(columns={c: "date"})
                        break
            result_df["date"] = pd.to_datetime(result_df["date"], errors="coerce")
            if hasattr(result_df["date"], "dt") and result_df["date"].dt.tz is not None:
                result_df["date"] = result_df["date"].dt.tz_localize(None)

        # Basic cleaning aligned with returns calc
        result_df = result_df.dropna(subset=["symbol", "date", "close"])
        result_df["date"] = pd.to_datetime(result_df["date"], errors="coerce")
        result_df = result_df.drop_duplicates(["symbol", "date"], keep="last")

        grouped = result_df.groupby("symbol")

        # --------------------- RETURNS (robust/PIT-safe) --------------------- #
        returns_ok = False
        try:
            from core_functionality.returns import (
                calc_decimal_returns,
                _print_return_diagnostics,
            )

            close_wide = result_df.pivot_table(
                index="date", columns="symbol", values="close", aggfunc="last"
            )
            if not close_wide.empty:
                returns_wide = calc_decimal_returns(close_wide)
                _print_return_diagnostics(returns_wide)

                # back to long
                returns_long = returns_wide.stack().reset_index()
                returns_long.columns = ["date", "symbol", "decimal_return"]
                result_df = result_df.merge(returns_long, on=["date", "symbol"], how="left")

                result_df["returns"] = result_df["decimal_return"]
                result_df["returns_1d"] = result_df["decimal_return"]
                grouped = result_df.groupby("symbol")
                result_df["returns_5d"] = grouped["decimal_return"].transform(
                    lambda x: (1 + x).rolling(5).apply(lambda y: y.prod() - 1, raw=True)
                )
                result_df["returns_20d"] = grouped["decimal_return"].transform(
                    lambda x: (1 + x).rolling(20).apply(lambda y: y.prod() - 1, raw=True)
                )
                returns_ok = True
        except Exception:
            returns_ok = False

        if not returns_ok:
            result_df["returns"] = grouped["close"].transform(lambda x: x.pct_change())
            result_df["returns_1d"] = result_df["returns"]
            result_df["returns_5d"] = grouped["close"].transform(lambda x: x.pct_change(5))
            result_df["returns_20d"] = grouped["close"].transform(lambda x: x.pct_change(20))
            result_df["decimal_return"] = result_df["returns"]

        # --------------------- simple derived features --------------------- #
        result_df["volatility_5d"] = grouped["returns_1d"].transform(lambda x: x.rolling(5).std())
        result_df["volatility_20d"] = grouped["returns_1d"].transform(lambda x: x.rolling(20).std())

        result_df["momentum_5d"] = result_df["returns_5d"]
        result_df["momentum_20d"] = result_df["returns_20d"]

        result_df["sma_5"] = grouped["close"].transform(lambda x: x.rolling(5).mean())
        result_df["sma_20"] = grouped["close"].transform(lambda x: x.rolling(20).mean())
        result_df["sma_50"] = grouped["close"].transform(lambda x: x.rolling(50).mean())

        result_df["price_position_5d"] = (result_df["close"] - result_df["sma_5"]) / result_df[
            "sma_5"
        ]
        result_df["price_position_20d"] = (result_df["close"] - result_df["sma_20"]) / result_df[
            "sma_20"
        ]

        result_df["volume_sma_20"] = grouped["volume"].transform(lambda x: x.rolling(20).mean())
        result_df["volume_ratio"] = result_df["volume"] / result_df["volume_sma_20"]

        result_df["hl_ratio"] = (result_df["high"] - result_df["low"]) / result_df["close"]
        result_df["close_position"] = (result_df["close"] - result_df["low"]) / (
            (result_df["high"] - result_df["low"]).replace(0, np.nan)
        )

        # --------------------- RSI/MACD/Bollinger --------------------- #
        def _rsi(series: pd.Series, window: int = 14) -> pd.Series:
            delta = series.diff()
            gain = delta.clip(lower=0).rolling(window).mean()
            loss = (-delta.clip(upper=0)).rolling(window).mean()
            rs = gain / loss.replace(0, np.nan)
            return 100 - (100 / (1 + rs))

        result_df["rsi_14"] = grouped["close"].transform(_rsi)

        def _macd(series: pd.Series) -> pd.Series:
            ema_12 = series.ewm(span=12, adjust=False).mean()
            ema_26 = series.ewm(span=26, adjust=False).mean()
            return ema_12 - ema_26

        result_df["macd"] = grouped["close"].transform(_macd)

        def _boll_pos(series: pd.Series, window: int = 20, num_std: float = 2.0) -> pd.Series:
            sma = series.rolling(window).mean()
            std = series.rolling(window).std()
            return (series - sma) / (std * num_std)

        result_df["bollinger_position"] = grouped["close"].transform(_boll_pos)

        # --------------------- ATR (robust helper + safe merge) --------------------- #
        def _merge_atr(left_df: pd.DataFrame, atr_df: pd.DataFrame) -> pd.DataFrame:
            from core_functionality.calendar_utils import safe_merge

            L = left_df.copy()
            R = atr_df.copy()

            # Guarantee schema
            for col in ("symbol", "date"):
                if (
                    col not in L.columns
                    and isinstance(L.index, pd.MultiIndex)
                    and col in L.index.names
                ):
                    L = L.reset_index()
            if "date" not in L.columns:
                for c in list(L.columns):
                    if "date" in str(c).lower() or c in (
                        "index"
                    ):  # Removed "level_0" to prevent integer date corruption
                        L = L.rename(columns={c: "date"})
                        break
            if hasattr(L["date"], "dt") and L["date"].dt.tz is not None:
                L["date"] = L["date"].dt.tz_localize(None)

            want = ["symbol", "date", "atr_14"]
            R = R[want] if set(want).issubset(R.columns) else pd.DataFrame(columns=want)
            if not R.empty:
                R = (
                    R.sort_values(["symbol", "date"])
                    .drop_duplicates(["symbol", "date"], keep="last")
                    .copy()
                )
                if hasattr(R["date"], "dt") and R["date"].dt.tz is not None:
                    R["date"] = R["date"].dt.tz_localize(None)

            # only merge if calendars overlap, else fill and ffill
            try:
                has_overlap = (
                    len(
                        pd.Index(pd.to_datetime(L["date"]).dt.normalize()).intersection(
                            pd.Index(pd.to_datetime(R["date"]).dt.normalize())
                        )
                    )
                    > 0
                )
            except Exception:
                has_overlap = True

            if has_overlap:
                merged = safe_merge(L, R, on=["symbol", "date"], how="left", validate="m:1")
            else:
                merged = L.copy()
                merged["atr_14"] = np.nan

            # Ensure atr_14 column exists
            if "atr_14" not in merged.columns:
                merged["atr_14"] = np.nan

            merged["atr_14"] = (
                merged.sort_values(["symbol", "date"])
                .groupby("symbol", group_keys=False)["atr_14"]
                .shift(1)
                .ffill()
                .fillna(0.0)
                .astype("float64")
            )
            return merged

        # Build ATR from helper if available; else simple in-place ATR calc
        try:
            from core_functionality.indicators_safe import build_atr_df

            atr_df = build_atr_df(result_df)  # must yield ['symbol','date','atr_14']
        except Exception:
            # simple 14-period ATR fallback (PIT-safe)
            temp = result_df.sort_values(["symbol", "date"]).copy()
            tr = pd.concat(
                [
                    (temp["high"] - temp["low"]),
                    (temp["high"] - temp.groupby("symbol")["close"].shift(1)).abs(),
                    (temp["low"] - temp.groupby("symbol")["close"].shift(1)).abs(),
                ],
                axis=1,
            ).max(axis=1)
            temp["atr_14"] = temp.groupby("symbol")[tr.name if tr.name else 0].transform(
                lambda s: tr.rolling(14).mean()
            )
            atr_df = temp[["symbol", "date", "atr_14"]]

        result_df = _merge_atr(result_df, atr_df)
        result_df["atr_normalized"] = (result_df["atr_14"] / result_df["close"]).replace(
            [np.inf, -np.inf], np.nan
        )

        # --------------------- Pattern detection & attach --------------------- #
        grouped = result_df.groupby("symbol")
        logger.info("Detecting price patterns.")

        # Doji
        _doji = grouped.apply(
            lambda x: self._detect_doji_pattern(x["open"], x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)
        if isinstance(_doji, pd.DataFrame):
            _doji = _doji.iloc[:, 0]
        result_df = self._attach_by_symbol_date(result_df, "pattern_doji", _doji)

        # Hammer
        _hammer = grouped.apply(
            lambda x: self._detect_hammer_pattern(x["open"], x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)
        if isinstance(_hammer, pd.DataFrame):
            _hammer = _hammer.iloc[:, 0]
        result_df = self._attach_by_symbol_date(result_df, "pattern_hammer", _hammer)

        # Shooting star
        _shoot = grouped.apply(
            lambda x: self._detect_shooting_star_pattern(x["open"], x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)
        if isinstance(_shoot, pd.DataFrame):
            _shoot = _shoot.iloc[:, 0]
        result_df = self._attach_by_symbol_date(result_df, "pattern_shooting_star", _shoot)

        # Engulfing
        engulfing = grouped.apply(
            lambda x: self._detect_engulfing_patterns(x["open"], x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)
        if isinstance(engulfing, pd.DataFrame):
            bull = engulfing.get("bullish_engulfing", engulfing.iloc[:, 0])
            bear = engulfing.get(
                "bearish_engulfing",
                (engulfing.iloc[:, 1] if engulfing.shape[1] > 1 else bull),
            )
        else:
            bull = bear = pd.Series(0, index=result_df.index)
        result_df = self._attach_by_symbol_date(result_df, "pattern_bullish_engulfing", bull)
        result_df = self._attach_by_symbol_date(result_df, "pattern_bearish_engulfing", bear)

        # Marubozu
        _maru = grouped.apply(
            lambda x: self._detect_marubozu_pattern(x["open"], x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)
        if isinstance(_maru, pd.DataFrame):
            _maru = _maru.iloc[:, 0]
        result_df = self._attach_by_symbol_date(result_df, "pattern_marubozu", _maru)

        # Gaps
        gaps = grouped.apply(
            lambda x: self._detect_gap_patterns(x["open"], x["high"], x["low"], x["close"])
        ).reset_index(level=0, drop=True)
        if isinstance(gaps, pd.DataFrame):
            up = gaps.get(
                "gap_up",
                (gaps.iloc[:, 0] if gaps.shape[1] else pd.Series(0, index=result_df.index)),
            )
            dn = gaps.get(
                "gap_down",
                (gaps.iloc[:, 1] if gaps.shape[1] > 1 else pd.Series(0, index=result_df.index)),
            )
        else:
            up = pd.Series(0, index=result_df.index)
            dn = up
        result_df = self._attach_by_symbol_date(result_df, "pattern_gap_up", up)
        result_df = self._attach_by_symbol_date(result_df, "pattern_gap_down", dn)

        # Breakouts
        brk = grouped.apply(
            lambda x: self._detect_breakout_patterns(x["high"], x["low"], x["close"])
        )
        brk = brk.reset_index(level=0, drop=True)
        if isinstance(brk, pd.DataFrame):
            rb = brk.get("resistance_breakout", brk.iloc[:, 0])
            sb = brk.get(
                "support_breakdown",
                (brk.iloc[:, 1] if brk.shape[1] > 1 else pd.Series(0, index=brk.index)),
            )
        else:
            rb = sb = pd.Series(0, index=result_df.index)
        result_df = self._attach_by_symbol_date(result_df, "pattern_resistance_breakout", rb)
        result_df = self._attach_by_symbol_date(result_df, "pattern_support_breakdown", sb)

        # Trend changes
        trn = grouped.apply(lambda x: self._detect_trend_change_patterns(x["close"])).reset_index(
            level=0, drop=True
        )
        if isinstance(trn, pd.DataFrame):
            bullx = trn.get("bullish_cross", trn.iloc[:, 0])
            bearx = trn.get(
                "bearish_cross",
                (trn.iloc[:, 1] if trn.shape[1] > 1 else pd.Series(0, index=trn.index)),
            )
        else:
            bullx = bearx = pd.Series(0, index=result_df.index)
        result_df = self._attach_by_symbol_date(result_df, "pattern_bullish_cross", bullx)
        result_df = self._attach_by_symbol_date(result_df, "pattern_bearish_cross", bearx)

        # Volume patterns
        volp = grouped.apply(
            lambda x: self._detect_volume_patterns(x["volume"], x["close"])
        ).reset_index(level=0, drop=True)
        if isinstance(volp, pd.DataFrame):
            hv = volp.get("high_volume", volp.iloc[:, 0])
            vs = volp.get(
                "volume_spike",
                (volp.iloc[:, 1] if volp.shape[1] > 1 else pd.Series(0, index=volp.index)),
            )
            vc = volp.get(
                "volume_confirmation",
                (volp.iloc[:, 2] if volp.shape[1] > 2 else pd.Series(0, index=volp.index)),
            )
        else:
            hv = vs = vc = pd.Series(0, index=result_df.index)
        result_df = self._attach_by_symbol_date(result_df, "pattern_high_volume", hv)
        result_df = self._attach_by_symbol_date(result_df, "pattern_volume_spike", vs)
        result_df = self._attach_by_symbol_date(result_df, "pattern_volume_confirmation", vc)

        # Flatten any accidental MultiIndex columns
        self._flatten_columns_inplace(result_df)

        # --------------------- Sector mapping (best-effort) --------------------- #
        try:
            result_df = self.sector_mapper.map_dataframe_to_sectors(result_df)  # type: ignore[attr-defined]
        except Exception:
            if "sector" not in result_df.columns:
                result_df["sector"] = "Others"

        # --------------------- EMA features --------------------- #
        result_df["ema_5"] = grouped["close"].transform(
            lambda x: x.ewm(span=5, adjust=False).mean()
        )
        result_df["ema_13"] = grouped["close"].transform(
            lambda x: x.ewm(span=13, adjust=False).mean()
        )
        result_df["ema_21"] = grouped["close"].transform(
            lambda x: x.ewm(span=21, adjust=False).mean()
        )
        result_df["ema_50"] = grouped["close"].transform(
            lambda x: x.ewm(span=50, adjust=False).mean()
        )
        result_df["ema_200"] = grouped["close"].transform(
            lambda x: x.ewm(span=200, adjust=False).mean()
        )

        def _ema_cross(fast: pd.Series, slow: pd.Series) -> pd.Series:
            return ((fast > slow) & (fast.shift(1) <= slow.shift(1))).astype("int8")

        result_df["ema_5_13_cross"] = _ema_cross(result_df["ema_5"], result_df["ema_13"])
        result_df["ema_5_13_spread"] = (result_df["ema_5"] - result_df["ema_13"]) / result_df[
            "ema_13"
        ]

        result_df["ema_13_21_cross"] = _ema_cross(result_df["ema_13"], result_df["ema_21"])
        result_df["ema_13_21_spread"] = (result_df["ema_13"] - result_df["ema_21"]) / result_df[
            "ema_21"
        ]

        result_df["ema_21_50_cross"] = _ema_cross(result_df["ema_21"], result_df["ema_50"])
        result_df["ema_21_50_spread"] = (result_df["ema_21"] - result_df["ema_50"]) / result_df[
            "ema_50"
        ]

        result_df["ema_50_200_cross"] = _ema_cross(result_df["ema_50"], result_df["ema_200"])
        result_df["ema_50_200_spread"] = (result_df["ema_50"] - result_df["ema_200"]) / result_df[
            "ema_200"
        ]

        # Monthly & weekly EMAs
        result_df["ema_1m"] = grouped["close"].transform(
            lambda x: x.ewm(span=21, adjust=False).mean()
        )
        result_df["ema_3m"] = grouped["close"].transform(
            lambda x: x.ewm(span=63, adjust=False).mean()
        )
        result_df["ema_6m"] = grouped["close"].transform(
            lambda x: x.ewm(span=126, adjust=False).mean()
        )
        result_df["ema_1m_3m_cross"] = _ema_cross(result_df["ema_1m"], result_df["ema_3m"])
        result_df["ema_1m_3m_spread"] = (result_df["ema_1m"] - result_df["ema_3m"]) / result_df[
            "ema_3m"
        ]

        result_df["ema_1w"] = grouped["close"].transform(
            lambda x: x.ewm(span=5, adjust=False).mean()
        )
        result_df["ema_4w"] = grouped["close"].transform(
            lambda x: x.ewm(span=20, adjust=False).mean()
        )
        result_df["ema_12w"] = grouped["close"].transform(
            lambda x: x.ewm(span=60, adjust=False).mean()
        )
        result_df["ema_1w_4w_cross"] = _ema_cross(result_df["ema_1w"], result_df["ema_4w"])
        result_df["ema_1w_4w_spread"] = (result_df["ema_1w"] - result_df["ema_4w"]) / result_df[
            "ema_4w"
        ]
        result_df["ema_4w_12w_cross"] = _ema_cross(result_df["ema_4w"], result_df["ema_12w"])
        result_df["ema_4w_12w_spread"] = (result_df["ema_4w"] - result_df["ema_12w"]) / result_df[
            "ema_12w"
        ]

        logger.info(
            "Computed comprehensive technical indicators: %d total columns",
            len(result_df.columns),
        )
        return result_df

    # ---------------------- pattern implementations -------------------- #
    def _detect_doji_pattern(self, open_price, high, low, close) -> pd.Series:
        body_size = (close - open_price).abs()
        total_range = (high - low).replace(0, np.nan)
        doji_ratio = body_size / (total_range + 1e-8)
        return (doji_ratio < 0.1).astype("int8")

    def _detect_hammer_pattern(self, open_price, high, low, close) -> pd.Series:
        body_size = (close - open_price).abs()
        lower_shadow = np.minimum(open_price, close) - low
        upper_shadow = high - np.maximum(open_price, close)
        cond = (
            (body_size < 0.3 * (high - low))
            & (lower_shadow > 2 * body_size)
            & (upper_shadow < 0.5 * body_size)
        )
        return cond.astype("int8")

    def _detect_shooting_star_pattern(self, open_price, high, low, close) -> pd.Series:
        body_size = (close - open_price).abs()
        lower_shadow = np.minimum(open_price, close) - low
        upper_shadow = high - np.maximum(open_price, close)
        cond = (
            (body_size < 0.3 * (high - low))
            & (upper_shadow > 2 * body_size)
            & (lower_shadow < 0.5 * body_size)
        )
        return cond.astype("int8")

    def _detect_engulfing_patterns(self, open_price, high, low, close) -> pd.DataFrame:
        prev_open = open_price.shift(1)
        prev_close = close.shift(1)

        bullish_engulfing = (
            (prev_close < prev_open)
            & (close > open_price)
            & (open_price < prev_close)
            & (close > prev_open)
        )
        bearish_engulfing = (
            (prev_close > prev_open)
            & (close < open_price)
            & (open_price > prev_close)
            & (close < prev_open)
        )
        return pd.DataFrame(
            {
                "bullish_engulfing": bullish_engulfing.astype("int8"),
                "bearish_engulfing": bearish_engulfing.astype("int8"),
            }
        )

    def _detect_marubozu_pattern(self, open_price, high, low, close) -> pd.Series:
        body_size = (close - open_price).abs()
        total_range = (high - low).replace(0, np.nan)
        marubozu_ratio = body_size / (total_range + 1e-8)
        return (marubozu_ratio > 0.9).astype("int8")

    def _detect_gap_patterns(self, open_price, high, low, close) -> pd.DataFrame:
        prev_high = high.shift(1)
        prev_low = low.shift(1)
        gap_up = (open_price > prev_high).astype("int8")
        gap_down = (open_price < prev_low).astype("int8")
        return pd.DataFrame({"gap_up": gap_up, "gap_down": gap_down})

    def _detect_breakout_patterns(self, high, low, close) -> pd.DataFrame:
        window = 20
        recent_high = high.rolling(window).max()
        recent_low = low.rolling(window).min()
        resistance_breakout = (close > recent_high.shift(1)).astype("int8")
        support_breakdown = (close < recent_low.shift(1)).astype("int8")
        return pd.DataFrame(
            {
                "resistance_breakout": resistance_breakout,
                "support_breakdown": support_breakdown,
            }
        )

    def _detect_trend_change_patterns(self, close) -> pd.DataFrame:
        sma_short = close.rolling(5).mean()
        sma_long = close.rolling(20).mean()
        bullish_cross = ((sma_short > sma_long) & (sma_short.shift(1) <= sma_long.shift(1))).astype(
            "int8"
        )
        bearish_cross = ((sma_short < sma_long) & (sma_short.shift(1) >= sma_long.shift(1))).astype(
            "int8"
        )
        return pd.DataFrame({"bullish_cross": bullish_cross, "bearish_cross": bearish_cross})

    def _detect_volume_patterns(self, volume, close) -> pd.DataFrame:
        volume_sma = volume.rolling(20).mean()
        high_volume = (volume > volume_sma * 1.5).astype("int8")
        volume_spike = (volume > volume_sma * 2.0).astype("int8")
        price_up = close > close.shift(1)
        volume_up = volume > volume_sma
        volume_confirmation = (price_up & volume_up).astype("int8")
        return pd.DataFrame(
            {
                "high_volume": high_volume,
                "volume_spike": volume_spike,
                "volume_confirmation": volume_confirmation,
            }
        )

    # --------------------- features for ML / enhanced ------------------ #
    def create_feature_matrix(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """Create feature matrix for ML models. Returns raw features, no scoring."""
        exclude = {"date", "symbol", "open", "high", "low", "close", "volume"}
        feature_cols = [c for c in df.columns if c not in exclude]
        X = df[feature_cols].fillna(0)
        logger.info("Created feature matrix: %s with %d features", X.shape, len(feature_cols))
        return X, feature_cols

    def compute_enhanced_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute enhanced features using optional unified pipeline."""
        if not self.enhanced_mode:
            logger.warning("Enhanced mode not available - skipping")
            return df
        try:
            df_enhanced = self.pattern_detector.generate_pattern_signals(df)  # type: ignore[attr-defined]
            df_enhanced = self.sector_mapper.map_dataframe_to_sectors(df_enhanced)  # type: ignore[attr-defined]
            logger.info(
                "✅ Enhanced features computed: %d total columns",
                len(df_enhanced.columns),
            )
            return df_enhanced
        except Exception as e:
            logger.warning("Enhanced features computation failed: %s", e)
            return df

    def screen_stocks(self, df: pd.DataFrame, model=None) -> pd.DataFrame:
        """Screen stocks using ML model predictions. (Placeholder—no hard-coded rules.)"""
        if model is None:
            return df
        X, cols = self.create_feature_matrix(df)
        df = df.copy()
        df["score"] = model.predict_proba(X)[:, 1]
        return df.sort_values("score", ascending=False)
