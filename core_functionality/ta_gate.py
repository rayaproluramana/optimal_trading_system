"""
ta_gate.py
----------
Technical Analysis Gate - Raw Feature Generator
Outputs raw numerical values for ML model consumption instead of hard-coded decisions.
"""

from __future__ import annotations

import logging
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


class TechnicalGate:
    """Technical gate that generates raw numerical features for ML model consumption."""

    def __init__(self, config: dict[str, Any] | None = None):
        """Initialize with configuration."""
        self.config = config or {}

        # Remove hard-coded thresholds - these should be learned by ML model
        # Keep only configurable parameters that are not arbitrary
        self.breakout_buffer_bp = self.config.get("gating", {}).get("breakout_buffer_bp", 10)
        self.vol_multiplier = self.config.get("gating", {}).get("vol_multiplier", 1.5)
        self.cross_freshness_bars = self.config.get("anticipatory", {}).get("cross_freshness_bars", 5)
        self.min_volume_pressure = self.config.get("anticipatory", {}).get("min_volume_pressure", 1.2)

    def generate_features(
        self,
        screener: dict[str, Any],
        regime_state: str,
        transition_risk: float,
        shock_risk: float,
        expected_return_pct: float,
        raw_conf: float,
        horizon_days: int,
        ohlcv: pd.DataFrame | None = None,
        anticipatory_cfg: dict[str, Any] | None = None,
        allow_same_bar_breakout: bool = False,
        meta_signals: list[float] | None = None,
    ) -> dict[str, Any]:
        """
        Generate raw numerical features for ML model consumption.

        Returns:
            {
                features: {
                    risk_band_score: float,
                    setup_strength: float,
                    volume_pressure: float,
                    expected_return: float,
                    confidence: float,
                    regime_score: float,
                    transition_risk: float,
                    shock_risk: float,
                    meta_signal_avg: float,
                    ema_cross_freshness: float,
                    volume_surge_ratio: float,
                    price_momentum: float,
                    ...
                },
                metadata: {
                    feature_names: [...],
                    feature_count: int,
                    ...
                }
            }
        """
        features = {}
        
        # 1. Risk Band Feature (convert categorical to numerical)
        risk_band = screener.get("risk_band", "RISKY")
        risk_band_scores = {"SAFE": 1.0, "MODERATE": 0.5, "RISKY": 0.0}
        features["risk_band_score"] = risk_band_scores.get(risk_band, 0.0)
        
        # 2. Setup Strength Feature (count of strong setups)
        setup_tags = set(screener.get("setup_tags", []))
        strong_setups = {"FlatBase", "Squeeze", "BreakoutPre", "Momentum"}
        features["setup_strength"] = len(setup_tags & strong_setups) / len(strong_setups)
        
        # 3. Volume Features
        volume_flags = screener.get("volume_flags", [])
        features["institutional_volume_flag"] = 1.0 if "Institutional" in volume_flags else 0.0
        
        # 4. Return Features
        features["expected_return"] = expected_return_pct
        features["horizon_days"] = float(horizon_days)
        
        # 5. Confidence Features
        features["raw_confidence"] = raw_conf
        features["transition_risk"] = transition_risk
        features["shock_risk"] = shock_risk
        
        # 6. Regime Features (convert categorical to numerical)
        regime_scores = {"Bullish": 1.0, "Sideways": 0.5, "Bearish": 0.0}
        features["regime_score"] = regime_scores.get(regime_state, 0.5)
        
        # 7. Meta Signal Features
        if meta_signals:
            features["meta_signal_avg"] = np.mean(meta_signals)
            features["meta_signal_std"] = np.std(meta_signals)
            features["meta_signal_count"] = len(meta_signals)
        else:
            features["meta_signal_avg"] = 0.0
            features["meta_signal_std"] = 0.0
            features["meta_signal_count"] = 0.0
        
        # 8. OHLCV-based Features (if available)
        if ohlcv is not None and len(ohlcv) >= 20:
            ohlcv_features = self._extract_ohlcv_features(ohlcv)
            features.update(ohlcv_features)
        
        # 9. Anticipatory Features (if enabled)
        if anticipatory_cfg and anticipatory_cfg.get("enabled", False):
            anticipatory_features = self._extract_anticipatory_features(
                ohlcv, expected_return_pct, raw_conf, allow_same_bar_breakout
            )
            features.update(anticipatory_features)

        return {
            "features": features,
            "metadata": {
                "feature_names": list(features.keys()),
                "feature_count": len(features),
                "ohlcv_available": ohlcv is not None,
                "anticipatory_enabled": anticipatory_cfg and anticipatory_cfg.get("enabled", False),
            }
        }

    def _extract_ohlcv_features(self, ohlcv: pd.DataFrame) -> dict[str, float]:
        """Extract raw numerical features from OHLCV data."""
        features = {}
        
        try:
            if len(ohlcv) < 20:
                return features
            
            recent_data = ohlcv.tail(260) if len(ohlcv) >= 260 else ohlcv
            current_price = recent_data["close"].iloc[-1]

            # Price momentum features
            features["price_momentum_5d"] = (current_price / recent_data["close"].iloc[-6] - 1) * 100
            features["price_momentum_20d"] = (current_price / recent_data["close"].iloc[-21] - 1) * 100
            
            # 52-week high/low features
            high_52w = recent_data["high"].max()
            low_52w = recent_data["low"].min()
            features["price_vs_52w_high"] = (current_price / high_52w - 1) * 100
            features["price_vs_52w_low"] = (current_price / low_52w - 1) * 100

            # Volume features
            vol_20d_avg = recent_data["volume"].tail(20).mean()
            current_vol = recent_data["volume"].iloc[-1]
            features["volume_surge_ratio"] = current_vol / vol_20d_avg if vol_20d_avg > 0 else 0.0

            # EMA features
            ema5 = recent_data["close"].ewm(span=5).mean().iloc[-1]
            ema13 = recent_data["close"].ewm(span=13).mean().iloc[-1]
            ema21 = recent_data["close"].ewm(span=21).mean().iloc[-1]
            ema50 = recent_data["close"].ewm(span=50).mean().iloc[-1]
            
            features["ema5_vs_price"] = (ema5 / current_price - 1) * 100
            features["ema13_vs_price"] = (ema13 / current_price - 1) * 100
            features["ema21_vs_price"] = (ema21 / current_price - 1) * 100
            features["ema50_vs_price"] = (ema50 / current_price - 1) * 100
            
            # EMA spread features
            features["ema5_13_spread"] = (ema5 - ema13) / ema13 * 100
            features["ema13_21_spread"] = (ema13 - ema21) / ema21 * 100
            features["ema21_50_spread"] = (ema21 - ema50) / ema50 * 100
            
            # Volatility features
            returns = recent_data["close"].pct_change().dropna()
            features["volatility_5d"] = returns.tail(5).std() * 100
            features["volatility_20d"] = returns.tail(20).std() * 100

        except Exception as e:
            logger.warning(f"OHLCV feature extraction failed: {e}")
            
        return features
    
    def _extract_anticipatory_features(
        self,
        ohlcv: pd.DataFrame | None,
        expected_return: float,
        ml_conf: float,
        allow_same_bar_breakout: bool = False,
    ) -> dict[str, float]:
        """Extract anticipatory features for early entry analysis."""
        features = {}

        if ohlcv is None or len(ohlcv) < 120:
            features["ema_cross_freshness"] = 0.0
            features["volume_pressure"] = 0.0
            features["ema_cross_signal"] = 0.0
            return features

        try:
            # Use last 120 days for EMA analysis
            data = ohlcv.tail(120).copy()

            # Calculate EMAs
            data["ema5"] = data["close"].ewm(span=5).mean()
            data["ema13"] = data["close"].ewm(span=13).mean()

            # Find EMA cross-up
            data["cross_signal"] = (data["ema5"] > data["ema13"]) & (
                data["ema5"].shift(1) <= data["ema13"].shift(1)
            )

            # Find most recent cross
            cross_dates = data[data["cross_signal"]].index
            if len(cross_dates) > 0:
                last_cross_date = cross_dates[-1]
                bars_since_cross = len(data) - list(data.index).index(last_cross_date) - 1
                features["ema_cross_freshness"] = max(0, self.cross_freshness_bars - bars_since_cross) / self.cross_freshness_bars
                features["ema_cross_signal"] = 1.0
            else:
                features["ema_cross_freshness"] = 0.0
                features["ema_cross_signal"] = 0.0
            
            # Volume pressure
            recent_vol = data["volume"].tail(5).mean()
            baseline_vol = data["volume"].tail(20).mean()
            features["volume_pressure"] = recent_vol / baseline_vol if baseline_vol > 0 else 0.0

        except Exception as e:
            logger.warning(f"Anticipatory feature extraction failed: {e}")
            features["ema_cross_freshness"] = 0.0
            features["volume_pressure"] = 0.0
            features["ema_cross_signal"] = 0.0
            
        return features


def load_ta_config(config_path: str = "configs/simple_ta.yaml") -> dict[str, Any]:
    """Load TA configuration with fallbacks."""
    try:
        import pathlib
        import yaml

        path = pathlib.Path(config_path)
        if path.exists():
            with open(path) as f:
                return yaml.safe_load(f)
    except Exception as e:
        logger.warning(f"Failed to load TA config from {config_path}: {e}")

    # Return code defaults - only non-arbitrary parameters
    return {
        "gating": {"breakout_buffer_bp": 10, "vol_multiplier": 1.5},
        "anticipatory": {
            "cross_freshness_bars": 5,
            "min_volume_pressure": 1.2,
        },
    }
