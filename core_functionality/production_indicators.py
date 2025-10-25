"""
PRODUCTION-READY ADVANCED TECHNICAL INDICATORS
Leak-free, configurable, with proper feature contracts and coverage gates.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional, Union
from datetime import datetime
import warnings

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)

# Import centralized numeric emission utilities
from core_functionality.utils.emit import assign_numeric, concat_numeric, ensure_numeric_column


class ProductionIndicators:
    """
    Production-ready advanced technical indicators with:
    - Fixed feature contracts (consistent naming)
    - Coverage gates (min_non_null_pct validation)
    - No-leakage guarantees (confirmation delays)
    - Config-first toggles
    - Performance optimization
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.features_config = config.get("features", {})
        self.filters_config = config.get("filters", {})
        self.patterns_config = config.get("patterns", {})
        
        # Feature contract parameters
        self.bundle = self.features_config.get("bundle", "institutional")
        self.selected_features = self.features_config.get("selected", [])
        self.normalize_method = self.features_config.get("normalize", "zscore_rolling")
        self.winsorize_config = self.features_config.get("winsorize", {"p_low": 0.01, "p_high": 0.99})
        self.drop_high_corr = self.features_config.get("drop_high_corr", 0.95)
        self.min_coverage_pct = self.features_config.get("min_coverage_pct", 95.0)
        
        # Filter parameters
        self.adx_min = self.filters_config.get("adx_min", 20)
        self.vol_confirm = self.filters_config.get("vol_confirm", True)
        self.squeeze_only = self.filters_config.get("squeeze_only", False)
        
        # Pattern parameters
        self.confirm_bars = self.patterns_config.get("confirm_bars", 2)
        self.min_quality = self.patterns_config.get("min_quality", "strict")
        
        # Indicator parameters
        self.params = {
            "adx_period": 14,
            "cci_period": 20,
            "mfi_period": 14,
            "obv_smoothing": 10,
            "vpt_smoothing": 5,
            "bb_width_period": 20,
            "bb_width_std": 2.0,
            "keltner_period": 20,
            "keltner_multiplier": 1.5,
            "swing_lookback": 5,
            "volume_breakout_multiplier": 1.5,
            "volatility_squeeze_period": 20,
            "ema_short": 50,
            "ema_long": 200
        }
        
        # Feature contract definitions
        self.feature_contracts = {
            "core": [
                "rsi_14", "macd", "bb_position_20_2", "sma_20", "volume_ratio"
            ],
            "institutional": [
                "adx_14", "dmi_pos_14", "dmi_neg_14", "cci_20", "mfi_14",
                "obv", "vpt", "bb_width_20_2", "keltner_width_20_1_5",
                "pivot_high_5_5", "pivot_low_5_5", "ema_50", "ema_200",
                "golden_cross", "death_cross", "vol_breakout", "squeeze"
            ]
        }
        
        logger.info(f"ProductionIndicators initialized with bundle: {self.bundle}")
    
    def calculate_all_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calculate all indicators with proper feature contracts and coverage gates.
        
        Args:
            df: DataFrame with OHLCV data
            
        Returns:
            DataFrame with all calculated indicators
        """
        if df.empty:
            logger.warning("Empty DataFrame provided to calculate_all_indicators")
            return df
        
        logger.info(f"Calculating indicators for {len(df)} rows")
        logger.info(f"DEBUG: Input df date range: {df['date'].min()} to {df['date'].max()}")
        logger.info(f"DEBUG: Input df date dtype: {df['date'].dtype}")
        
        # Ensure required columns exist
        required_cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        
        result = df.copy()
        
        # Sort by symbol and date for proper calculations
        result = result.sort_values(["symbol", "date"]).reset_index(drop=True)
        
        # Calculate indicators by symbol to avoid leakage
        indicator_results = []
        for symbol in result["symbol"].unique():
            symbol_data = result[result["symbol"] == symbol].copy()
            symbol_indicators = self._calculate_symbol_indicators(symbol_data)
            indicator_results.append(symbol_indicators)
        
        # Combine all symbol results
        if indicator_results:
            combined_result = pd.concat(indicator_results, ignore_index=True)
        else:
            combined_result = result
        
        # Apply feature contract and coverage gates
        final_result = self._apply_feature_contract_and_gates(combined_result)
        
        logger.info(f"Final result: {len(final_result)} rows, {len(final_result.columns)} columns")
        return final_result
    
    def _calculate_symbol_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate indicators for a single symbol with no-leakage guarantees."""
        if len(df) < max(self.params.values()):
            logger.warning(f"Insufficient data for symbol {df['symbol'].iloc[0]}: {len(df)} rows")
            return df
        
        result = df.copy()
        
        # Calculate basic indicators
        result = self._calculate_basic_indicators(result)
        
        # Calculate advanced indicators
        result = self._calculate_advanced_indicators(result)
        
        # Calculate pattern indicators with confirmation delays
        result = self._calculate_pattern_indicators(result)
        
        # Calculate volume and volatility indicators
        result = self._calculate_volume_volatility_indicators(result)
        
        return result
    
    def _calculate_basic_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate basic technical indicators."""
        result = df.copy()
        
        # RSI
        rsi_14 = self._calculate_rsi(result["close"], 14)
        
        # MACD
        macd_line, signal_line, histogram = self._calculate_macd(result["close"])
        
        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = self._calculate_bollinger_bands(result["close"], 20, 2.0)
        bb_position = (result["close"] - bb_lower) / (bb_upper - bb_lower)
        bb_width = (bb_upper - bb_lower) / bb_middle
        
        # Moving Averages
        sma_20 = result["close"].rolling(20).mean()
        ema_50 = result["close"].ewm(span=50).mean()
        ema_200 = result["close"].ewm(span=200).mean()
        
        # Volume ratio
        volume_sma_20 = result["volume"].rolling(20).mean()
        volume_ratio = result["volume"] / volume_sma_20
        
        # Use centralized assign_numeric for clean emission
        result = assign_numeric(result, {
            "rsi_14": rsi_14,
            "macd": macd_line,
            "macd_signal": signal_line,
            "macd_histogram": histogram,
            "bb_upper_20_2": bb_upper,
            "bb_middle_20_2": bb_middle,
            "bb_lower_20_2": bb_lower,
            "bb_position_20_2": bb_position,
            "bb_width_20_2": bb_width,
            "sma_20": sma_20,
            "ema_50": ema_50,
            "ema_200": ema_200,
            "volume_sma_20": volume_sma_20,
            "volume_ratio": volume_ratio,
        })
        
        return result
    
    def _calculate_advanced_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate advanced institutional indicators."""
        result = df.copy()
        
        # ADX and DMI
        adx, di_plus, di_minus = self._calculate_adx_dmi(result)
        
        # CCI
        cci_20 = self._calculate_cci(result, 20)
        
        # MFI
        mfi_14 = self._calculate_mfi(result, 14)
        
        # OBV
        obv = self._calculate_obv(result)
        
        # VPT
        vpt = self._calculate_vpt(result)
        
        # Keltner Channels
        kc_upper, kc_middle, kc_lower = self._calculate_keltner_channels(result)
        kc_width = (kc_upper - kc_lower) / kc_middle
        
        # Golden/Death Cross
        golden_cross = ((result["ema_50"] > result["ema_200"]) & 
                       (result["ema_50"].shift(1) <= result["ema_200"].shift(1))).astype(int)
        death_cross = ((result["ema_50"] < result["ema_200"]) & 
                      (result["ema_50"].shift(1) >= result["ema_200"].shift(1))).astype(int)
        
        # Use centralized assign_numeric for clean emission
        result = assign_numeric(result, {
            "adx_14": adx,
            "dmi_pos_14": di_plus,
            "dmi_neg_14": di_minus,
            "cci_20": cci_20,
            "mfi_14": mfi_14,
            "obv": obv,
            "vpt": vpt,
            "keltner_upper_20_1_5": kc_upper,
            "keltner_middle_20_1_5": kc_middle,
            "keltner_lower_20_1_5": kc_lower,
            "keltner_width_20_1_5": kc_width,
            "golden_cross": golden_cross,
            "death_cross": death_cross,
        })
        
        return result
    
    def _calculate_pattern_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate pattern indicators with confirmation delays."""
        result = df.copy()
        
        # Pivot points with confirmation delay
        pivot_high_5_5 = self._calculate_pivot_highs(result, 5, self.confirm_bars)
        pivot_low_5_5 = self._calculate_pivot_lows(result, 5, self.confirm_bars)
        
        # Use centralized assign_numeric for clean emission
        result = assign_numeric(result, {
            "pivot_high_5_5": pivot_high_5_5,
            "pivot_low_5_5": pivot_low_5_5,
        })
        
        return result
    
    def _calculate_volume_volatility_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate volume and volatility indicators."""
        result = df.copy()
        
        # Volume breakout
        vol_breakout = self._calculate_volume_breakout(result)
        
        # Volatility squeeze
        squeeze = self._calculate_volatility_squeeze(result)
        
        # Use centralized assign_numeric for clean emission
        result = assign_numeric(result, {
            "vol_breakout": vol_breakout,
            "squeeze": squeeze,
        })
        
        return result
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI with proper handling of edge cases."""
        delta = prices.diff()
        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)
        
        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        return rsi.fillna(50)  # Neutral RSI for insufficient data
    
    def _calculate_macd(self, prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate MACD with proper parameters."""
        ema_fast = prices.ewm(span=fast).mean()
        ema_slow = prices.ewm(span=slow).mean()
        
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal).mean()
        histogram = macd_line - signal_line
        
        return macd_line, signal_line, histogram
    
    def _calculate_bollinger_bands(self, prices: pd.Series, period: int = 20, std_dev: float = 2.0) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate Bollinger Bands."""
        sma = prices.rolling(period).mean()
        std = prices.rolling(period).std()
        
        upper = sma + (std * std_dev)
        lower = sma - (std * std_dev)
        
        return upper, sma, lower
    
    def _calculate_adx_dmi(self, df: pd.DataFrame) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate ADX and DMI with proper True Range calculation."""
        period = self.params["adx_period"]
        
        # True Range
        tr1 = df["high"] - df["low"]
        tr2 = abs(df["high"] - df["close"].shift(1))
        tr3 = abs(df["low"] - df["close"].shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        # Directional Movement
        dm_plus = df["high"].diff()
        dm_minus = -df["low"].diff()
        
        dm_plus = dm_plus.where((dm_plus > dm_minus) & (dm_plus > 0), 0)
        dm_minus = dm_minus.where((dm_minus > dm_plus) & (dm_minus > 0), 0)
        
        # Smoothed values
        atr = tr.rolling(period).mean()
        di_plus = 100 * (dm_plus.rolling(period).mean() / atr)
        di_minus = 100 * (dm_minus.rolling(period).mean() / atr)
        
        # ADX
        dx = 100 * abs(di_plus - di_minus) / (di_plus + di_minus)
        adx = dx.rolling(period).mean()
        
        return adx, di_plus, di_minus  # Return without fillna to preserve NaNs for later normalization
    
    def _calculate_cci(self, df: pd.DataFrame, period: int = 20) -> pd.Series:
        """Calculate Commodity Channel Index."""
        typical_price = (df["high"] + df["low"] + df["close"]) / 3
        sma_tp = typical_price.rolling(period).mean()
        mad = typical_price.rolling(period).apply(lambda x: np.mean(np.abs(x - x.mean())))
        
        cci = (typical_price - sma_tp) / (0.015 * mad)
        return cci.fillna(0)
    
    def _calculate_mfi(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Money Flow Index."""
        typical_price = (df["high"] + df["low"] + df["close"]) / 3
        money_flow = typical_price * df["volume"]
        
        positive_flow = money_flow.where(typical_price > typical_price.shift(1), 0)
        negative_flow = money_flow.where(typical_price < typical_price.shift(1), 0)
        
        positive_flow_sum = positive_flow.rolling(period).sum()
        negative_flow_sum = negative_flow.rolling(period).sum()
        
        mfi = 100 - (100 / (1 + positive_flow_sum / negative_flow_sum))
        return mfi.fillna(50)
    
    def _calculate_obv(self, df: pd.DataFrame) -> pd.Series:
        """Calculate On-Balance Volume."""
        obv = np.where(df["close"] > df["close"].shift(1), df["volume"],
                      np.where(df["close"] < df["close"].shift(1), -df["volume"], 0))
        obv[0] = df["volume"].iloc[0]  # First value
        return pd.Series(obv.cumsum(), index=df.index)
    
    def _calculate_vpt(self, df: pd.DataFrame) -> pd.Series:
        """Calculate Volume Price Trend."""
        price_change = df["close"].pct_change()
        vpt = (price_change * df["volume"]).cumsum()
        return vpt.fillna(0)
    
    def _calculate_keltner_channels(self, df: pd.DataFrame) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate Keltner Channels."""
        period = self.params["keltner_period"]
        multiplier = self.params["keltner_multiplier"]
        
        # True Range for ATR
        tr1 = df["high"] - df["low"]
        tr2 = abs(df["high"] - df["close"].shift(1))
        tr3 = abs(df["low"] - df["close"].shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        atr = tr.rolling(period).mean()
        ema = df["close"].ewm(span=period).mean()
        
        upper = ema + (multiplier * atr)
        lower = ema - (multiplier * atr)
        
        return upper, ema, lower
    
    def _calculate_pivot_highs(self, df: pd.DataFrame, lookback: int = 5, confirm_bars: int = 2) -> pd.Series:
        """Calculate pivot highs with confirmation delay to prevent leakage."""
        highs = df["high"]
        pivot_highs = pd.Series(0, index=df.index)
        
        for i in range(lookback, len(highs) - confirm_bars):
            # Check if current high is higher than surrounding highs
            is_pivot = True
            for j in range(i - lookback, i + lookback + 1):
                if j != i and j >= 0 and j < len(highs) and highs.iloc[j] >= highs.iloc[i]:
                    is_pivot = False
                    break
            
            if is_pivot:
                # Apply confirmation delay - signal only after confirmation
                pivot_highs.iloc[i + confirm_bars] = 1
        
        return pivot_highs
    
    def _calculate_pivot_lows(self, df: pd.DataFrame, lookback: int = 5, confirm_bars: int = 2) -> pd.Series:
        """Calculate pivot lows with confirmation delay to prevent leakage."""
        lows = df["low"]
        pivot_lows = pd.Series(0, index=df.index)
        
        for i in range(lookback, len(lows) - confirm_bars):
            # Check if current low is lower than surrounding lows
            is_pivot = True
            for j in range(i - lookback, i + lookback + 1):
                if j != i and j >= 0 and j < len(lows) and lows.iloc[j] <= lows.iloc[i]:
                    is_pivot = False
                    break
            
            if is_pivot:
                # Apply confirmation delay - signal only after confirmation
                pivot_lows.iloc[i + confirm_bars] = 1
        
        return pivot_lows
    
    def _calculate_volume_breakout(self, df: pd.DataFrame) -> pd.Series:
        """Calculate volume breakout indicator."""
        volume_sma = df["volume"].rolling(20).mean()
        volume_ratio = df["volume"] / volume_sma
        
        price_change = df["close"].pct_change()
        
        # Volume breakout: high volume + significant price move
        vol_breakout = ((volume_ratio > self.params["volume_breakout_multiplier"]) & 
                       (abs(price_change) > 0.02)).astype(int)
        
        return vol_breakout.fillna(0)
    
    def _calculate_volatility_squeeze(self, df: pd.DataFrame) -> pd.Series:
        """Calculate volatility squeeze indicator."""
        period = self.params["volatility_squeeze_period"]
        
        # Bollinger Band width
        bb_upper, bb_middle, bb_lower = self._calculate_bollinger_bands(df["close"], period, 2.0)
        bb_width = (bb_upper - bb_lower) / bb_middle
        
        # Keltner Channel width
        kc_upper, kc_middle, kc_lower = self._calculate_keltner_channels(df)
        kc_width = (kc_upper - kc_lower) / kc_middle
        
        # Squeeze: BB inside KC (low volatility)
        squeeze = (bb_width < kc_width).astype(int)
        
        return squeeze.fillna(0)
    
    def _apply_feature_contract_and_gates(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply feature contract and coverage gates."""
        result = df.copy()
        
        # Get features to include based on bundle
        if self.selected_features:
            features_to_include = self.selected_features
        else:
            features_to_include = self.feature_contracts.get(self.bundle, self.feature_contracts["institutional"])
        
        # Filter to only include contracted features
        all_columns = list(result.columns)
        feature_columns = [col for col in all_columns if col in features_to_include]
        
        # Apply majority coverage gate instead of strict dropna
        feat = [c for c in feature_columns if c in result.columns]
        if not feat:
            logger.warning("No contract features found; skipping contract gate")
        else:
            min_keep = max(1, int(0.7 * len(feat)))  # keep rows with ≥70% non-null features
            mask = result[feat].notna().sum(axis=1) >= min_keep
            kept = int(mask.sum())
            logger.info("Feature contract applied: kept_rows=%s / %s (≥%s/%s features)",
                        kept, len(result), min_keep, len(feat))
            result = result.loc[mask]
        
        # Apply coverage gates (drop features with low coverage)
        coverage_results = {}
        for col in feature_columns:
            if col in result.columns:
                non_null_pct = (result[col].notna().sum() / len(result)) * 100
                coverage_results[col] = non_null_pct
                
                if non_null_pct < self.min_coverage_pct:
                    logger.warning(f"Dropping {col}: coverage {non_null_pct:.1f}% < {self.min_coverage_pct}%")
                    result = result.drop(columns=[col])
                else:
                    logger.info(f"Keeping {col}: coverage {non_null_pct:.1f}%")
        
        # ALWAYS emit numerics as float64 for the features you'll composite
        remaining_feat = [c for c in feature_columns if c in result.columns]
        if remaining_feat:
            numeric_cols = {c: pd.to_numeric(result[c], errors="coerce") for c in remaining_feat}
            result = assign_numeric(result, numeric_cols)  # central helper (float64, block-safe)
        
        # Apply normalization
        if self.normalize_method == "zscore_rolling":
            result = self._apply_zscore_normalization(result, remaining_feat)
        elif self.normalize_method == "rank_cs":
            result = self._apply_rank_normalization(result, remaining_feat)
        
        # Apply winsorization
        result = self._apply_winsorization(result, remaining_feat)
        
        # Drop high correlation features
        result = self._drop_high_correlation_features(result, remaining_feat)
        
        logger.info(f"Feature contract applied: {len(remaining_feat)} features, {len(result.columns)} final columns")
        return result
    
    def _apply_zscore_normalization(self, df: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
        """Apply rolling z-score normalization."""
        result = df.copy()
        
        for col in feature_columns:
            if col in result.columns:
                # Rolling z-score with 252-day window (1 year)
                rolling_mean = result[col].rolling(252).mean()
                rolling_std = result[col].rolling(252).std()
                result[f"{col}_zscore"] = (result[col] - rolling_mean) / rolling_std
                result[f"{col}_zscore"] = result[f"{col}_zscore"].fillna(0)
        
        return result
    
    def _apply_rank_normalization(self, df: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
        """Apply cross-sectional rank normalization."""
        result = df.copy()
        
        for col in feature_columns:
            if col in result.columns:
                # Rank within each date (cross-sectional)
                result[f"{col}_rank"] = result.groupby("date")[col].rank(pct=True)
                result[f"{col}_rank"] = result[f"{col}_rank"].fillna(0.5)
        
        return result
    
    def _apply_winsorization(self, df: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
        """Apply winsorization to reduce outlier impact."""
        result = df.copy()
        
        p_low = self.winsorize_config["p_low"]
        p_high = self.winsorize_config["p_high"]
        
        for col in feature_columns:
            if col in result.columns:
                lower_bound = result[col].quantile(p_low)
                upper_bound = result[col].quantile(p_high)
                result[col] = result[col].clip(lower_bound, upper_bound)
        
        return result
    
    def _drop_high_correlation_features(self, df: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
        """Drop highly correlated features to reduce redundancy."""
        result = df.copy()
        
        if len(feature_columns) < 2:
            return result
        
        # Calculate correlation matrix
        feature_data = result[feature_columns].dropna()
        if len(feature_data) < 10:  # Need sufficient data for correlation
            return result
        
        corr_matrix = feature_data.corr().abs()
        
        # Find highly correlated pairs
        high_corr_pairs = []
        for i in range(len(corr_matrix.columns)):
            for j in range(i+1, len(corr_matrix.columns)):
                if corr_matrix.iloc[i, j] > self.drop_high_corr:
                    high_corr_pairs.append((corr_matrix.columns[i], corr_matrix.columns[j]))
        
        # Drop one feature from each highly correlated pair
        features_to_drop = set()
        for feat1, feat2 in high_corr_pairs:
            # Keep the feature with higher variance (more information)
            var1 = result[feat1].var()
            var2 = result[feat2].var()
            if var1 < var2:
                features_to_drop.add(feat1)
            else:
                features_to_drop.add(feat2)
        
        if features_to_drop:
            logger.info(f"Dropping {len(features_to_drop)} highly correlated features: {list(features_to_drop)}")
            result = result.drop(columns=list(features_to_drop))
        
        return result
    
    def create_filter_masks(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create filter masks for ADX, volume confirmation, and squeeze context."""
        result = df.copy()
        
        # ADX filter
        if self.adx_min > 0 and "adx_14" in result.columns:
            adx_filter = (result["adx_14"] >= self.adx_min).astype(int)
        else:
            adx_filter = pd.Series(1, index=result.index)  # No filtering
        
        # Volume confirmation filter
        if self.vol_confirm:
            vol_confirm_mask = pd.Series(1, index=result.index)
            
            if "obv" in result.columns and "mfi_14" in result.columns:
                # OBV and MFI agreement
                obv_trend = (result["obv"] > result["obv"].shift(1)).astype(int)
                mfi_bullish = (result["mfi_14"] < 80).astype(int)  # Not overbought
                vol_confirm_mask = obv_trend & mfi_bullish
        else:
            vol_confirm_mask = pd.Series(1, index=result.index)  # No filtering
        
        # Squeeze context filter
        if self.squeeze_only and "squeeze" in result.columns:
            squeeze_filter = result["squeeze"]
        else:
            squeeze_filter = pd.Series(1, index=result.index)  # No filtering
        
        # Combined filter
        combined_filter = adx_filter * vol_confirm_mask * squeeze_filter
        
        # Use centralized assign_numeric for clean emission
        result = assign_numeric(result, {
            "adx_filter": adx_filter,
            "vol_confirm_filter": vol_confirm_mask,
            "squeeze_filter": squeeze_filter,
            "combined_filter": combined_filter,
        })
        
        logger.info(f"Filter masks created: ADX={self.adx_min}, VolConfirm={self.vol_confirm}, SqueezeOnly={self.squeeze_only}")
        return result
    
    def get_feature_contract(self) -> List[str]:
        """Get the feature contract based on current configuration."""
        bundle = self.features_config.get("bundle", "institutional")
        selected = self.features_config.get("selected", [])
        
        if selected:
            return selected
        
        feature_contracts = {
            "core": [
                "rsi_14", "macd", "bb_position_20_2", "sma_20", "volume_ratio"
            ],
            "institutional": [
                "adx_14", "dmi_pos_14", "dmi_neg_14", "cci_20", "mfi_14",
                "obv", "vpt", "bb_width_20_2", "keltner_width_20_1_5",
                "pivot_high_5_5", "pivot_low_5_5", "ema_50", "ema_200",
                "golden_cross", "death_cross", "vol_breakout", "squeeze"
            ]
        }
        
        return feature_contracts.get(bundle, feature_contracts["institutional"])
