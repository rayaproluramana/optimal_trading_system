#!/usr/bin/env python3
"""Signal generation with calibration support"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Any
import pandas as pd
import numpy as np
from pathlib import Path
import logging

LOG = logging.getLogger(__name__)


@dataclass
class SignalConfig:
    min_confidence: float = 0.25
    use_calibration: bool = False
    calibrator_type: str = "isotonic"  # isotonic|platt|none
    cap_prediction_bps: float = 35.0  # clamp abs expected return (bps)
    winsor_bps: float = 50.0  # winsor raw preds before calibration


def _load_model(symbol: str):
    """Load trained model for symbol"""
    import joblib
    from pathlib import Path

    # Try to load actual trained model
    model_path = Path("models") / f"{symbol}_model.joblib"
    metadata_path = Path("models") / f"{symbol}_metadata.json"

    if model_path.exists():
        try:
            model = joblib.load(model_path)

            # Load metadata for feature names
            feature_names = []
            if metadata_path.exists():
                import json

                with open(metadata_path) as f:
                    metadata = json.load(f)
                    feature_names = metadata.get("feature_names", [])

            # If no feature names in metadata, try to get from model
            if not feature_names and hasattr(model, "feature_names_"):
                feature_names = model.feature_names_
            elif not feature_names and hasattr(model, "feature_name_"):
                feature_names = model.feature_name_

            # Create a wrapper to ensure consistent interface
            class ModelWrapper:
                def __init__(self, model, feature_names):
                    self.model = model
                    self.feature_names_ = feature_names or ["feature1", "feature2"]  # Fallback

                def predict(self, X):
                    return self.model.predict(X)

            LOG.info(f"Loaded trained model for {symbol} with {len(feature_names)} features")
            return ModelWrapper(model, feature_names)

        except Exception as e:
            LOG.error(f"Failed to load model for {symbol}: {e}")

    # Fallback to mock model if no trained model available
    LOG.warning(f"No trained model found for {symbol}, using mock model")

    class MockModel:
        def __init__(self, symbol):
            self.symbol = symbol
            self.feature_names_ = ["feature1", "feature2"]  # Mock features

        def predict(self, X):
            # Generate more realistic mock predictions with some variance
            return np.random.normal(0, 0.05, len(X))  # Increased variance for more signals

    return MockModel(symbol)


def _winsor(x, p=1.0):
    """Winsorize predictions to remove extreme outliers"""
    lo, hi = np.percentile(x, [p, 100 - p])
    return np.clip(x, lo, hi)


def _apply_calibration(symbol: str, raw_pred: np.ndarray, cfg: SignalConfig) -> np.ndarray:
    """Apply calibration to raw predictions"""
    cal_path = Path("models") / "calibration" / f"{symbol}_cal.pkl"

    if not cfg.use_calibration or not cal_path.exists():
        LOG.debug(
            f"No calibration for {symbol}: use_calibration={cfg.use_calibration}, exists={cal_path.exists()}"
        )
        return raw_pred

    try:
        import pickle

        obj = pickle.loads(cal_path.read_bytes())

        # Winsorize raw predictions
        x = _winsor(raw_pred, cfg.winsor_bps)

        if isinstance(obj, dict) and obj.get("type") == "linear":
            # Linear scaling
            sc = float(obj.get("scale", 1.0))
            y = sc * x
            LOG.debug(f"Applied linear calibration to {symbol}: scale={sc:.3f}")

        elif isinstance(obj, dict) and "model" in obj:
            # Isotonic regression
            mdl = obj["model"]
            y = mdl.predict(x)
            LOG.debug(f"Applied isotonic calibration to {symbol}")

        else:
            # Fallback to raw predictions
            y = x
            LOG.warning(f"Unknown calibration format for {symbol}, using raw predictions")

        # Clamp to cap_prediction_bps
        cap = cfg.cap_prediction_bps / 10000.0  # bps -> fraction
        y_capped = np.clip(y, -cap, cap)

        if np.any(y != y_capped):
            LOG.debug(f"Capped {symbol} predictions: {np.sum(y != y_capped)} values")

        return y_capped

    except Exception as e:
        LOG.error(f"Calibration failed for {symbol}: {e}")
        return raw_pred


def generate_signals(day_df: pd.DataFrame, cfg: SignalConfig) -> pd.DataFrame:
    """
    Generate trading signals with optional calibration

    Args:
        day_df: DataFrame with rows for one 'date' across symbols with leak-safe features
        cfg: Signal configuration including calibration settings

    Returns:
        DataFrame with columns [date, symbol, side, confidence, expected_return, raw_pred]
    """
    LOG.info(f"Generating signals for {len(day_df)} symbols with calibration={cfg.use_calibration}")

    out = []
    for sym, d in day_df.groupby("symbol"):
        try:
            # Load model and get raw predictions
            model = _load_model(sym)

            # Check if we have the required features
            available_features = [col for col in model.feature_names_ if col in d.columns]

            if len(available_features) == 0:
                LOG.warning(f"No matching features for {sym}, using mock features")
                # Create mock features for testing
                mock_features = np.random.randn(len(d), len(model.feature_names_))
                raw = model.predict(mock_features)
            else:
                # Use available features, fill missing ones with zeros
                feature_data = d[model.feature_names_].fillna(0)
                raw = model.predict(feature_data.values)

            # Apply calibration if enabled
            raw_cal = _apply_calibration(sym, raw, cfg)

            # Get confidence (mock for now)
            conf = d.get("confidence", pd.Series(0.5, index=d.index)).values

            # Determine side based on calibrated predictions
            side = np.where(raw_cal >= 0, "BUY", "SELL")

            # Create signal DataFrame
            signal_df = pd.DataFrame(
                {
                    "date": d["date"].values,
                    "symbol": sym,
                    "side": side,
                    "confidence": conf,
                    "raw_pred": raw,
                    "expected_return": raw_cal,
                }
            )

            out.append(signal_df)
            LOG.debug(f"Generated {len(signal_df)} signals for {sym}")

        except Exception as e:
            LOG.error(f"Signal generation failed for {sym}: {e}")
            continue

    if not out:
        LOG.warning("No signals generated")
        return pd.DataFrame(
            columns=["date", "symbol", "side", "confidence", "raw_pred", "expected_return"]
        )

    res = pd.concat(out, axis=0, ignore_index=True)
    LOG.info(f"Generated {len(res)} total signals")
    return res
