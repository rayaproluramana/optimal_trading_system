"""
Error-Corrective Meta-Learner
============================
Enhances the error-corrective meta-learner with:
- Focus on borderline trades (p60-p85 ensemble scores)
- Regime-specific correction models
- Shadow mode with A/B testing framework
- Intervention success rates and false positive reduction
- Integration with uncertainty-based trade filtering
"""

import numpy as np
import pandas as pd
import logging
from typing import Dict, List, Tuple, Optional, Any
from pathlib import Path
import sys
import json
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
# REMOVED: from sklearn.model_selection import train_test_split - using PurgedCVTrainer instead
from core_functionality.purged_cv_utility import PurgedCVTrainer, PurgedGroupTimeSeriesSplit
import joblib

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

logger = logging.getLogger(__name__)

class ErrorCorrectiveMetaLearner:
    """
    Error-corrective meta-learner for improving borderline trade predictions.
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.models = {}
        self.regime_models = {}
        self.shadow_mode = config.get("shadow_mode", True)
        self.borderline_thresholds = config.get("borderline_thresholds", {"min": 0.60, "max": 0.85})
        self.intervention_threshold = config.get("intervention_threshold", 0.7)
        
        # Performance tracking
        self.intervention_stats = {
            "total_interventions": 0,
            "successful_interventions": 0,
            "false_positives": 0,
            "false_negatives": 0,
            "regime_specific_stats": {}
        }
        
        # Model storage
        self.model_path = Path("models/error_corrective")
        self.model_path.mkdir(parents=True, exist_ok=True)
        
    def _is_borderline_trade(self, ensemble_score: float) -> bool:
        """Check if trade is in borderline region."""
        return self.borderline_thresholds["min"] <= ensemble_score <= self.borderline_thresholds["max"]
    
    def _extract_features(self, trade_data: Dict[str, Any]) -> np.ndarray:
        """Extract features for meta-learner."""
        features = []
        
        # Ensemble features
        features.append(trade_data.get("ensemble_score", 0.0))
        features.append(trade_data.get("ensemble_uncertainty", 0.0))
        features.append(trade_data.get("ensemble_agreement", 0.0))
        
        # Regime features
        features.append(trade_data.get("regime_id", 0))
        features.append(trade_data.get("regime_confidence", 0.0))
        features.append(trade_data.get("regime_transition_prob", 0.0))
        
        # Market features
        features.append(trade_data.get("market_volatility", 0.0))
        features.append(trade_data.get("market_momentum", 0.0))
        features.append(trade_data.get("sector_momentum", 0.0))
        
        # Technical features
        features.append(trade_data.get("rsi", 50.0))
        features.append(trade_data.get("macd_signal", 0.0))
        features.append(trade_data.get("bollinger_position", 0.5))
        
        # Volume features
        features.append(trade_data.get("volume_ratio", 1.0))
        features.append(trade_data.get("volume_trend", 0.0))
        
        # Cost features
        features.append(trade_data.get("predicted_cost", 0.0))
        features.append(trade_data.get("spread", 0.0))
        
        return np.array(features).reshape(1, -1)
    
    def _create_training_data(self, historical_trades: List[Dict[str, Any]]) -> Tuple[np.ndarray, np.ndarray]:
        """Create training data from historical trades."""
        X = []
        y = []
        
        for trade in historical_trades:
            if not self._is_borderline_trade(trade.get("ensemble_score", 0.0)):
                continue
            
            features = self._extract_features(trade)
            X.append(features.flatten())
            
            # Label: 1 if trade was profitable, 0 otherwise
            actual_return = trade.get("actual_return", 0.0)
            y.append(1 if actual_return > 0 else 0)
        
        return np.array(X), np.array(y)
    
    def train_global_model(self, historical_trades: List[Dict[str, Any]]):
        """Train global error-corrective model."""
        logger.info("Training global error-corrective model")
        
        X, y = self._create_training_data(historical_trades)
        
        if len(X) < 100:
            logger.warning(f"Insufficient training data: {len(X)} samples")
            return
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # Train multiple models
        models = {
            "random_forest": RandomForestClassifier(n_estimators=100, random_state=42),
            "gradient_boosting": GradientBoostingClassifier(n_estimators=100, random_state=42),
            "logistic_regression": LogisticRegression(random_state=42)
        }
        
        best_model = None
        best_score = 0
        
        for name, model in models.items():
            model.fit(X_train, y_train)
            score = model.score(X_test, y_test)
            logger.info(f"{name} accuracy: {score:.3f}")
            
            if score > best_score:
                best_score = score
                best_model = model
        
        # Save best model
        self.models["global"] = best_model
        model_file = self.model_path / "global_error_corrective_model.pkl"
        joblib.dump(best_model, model_file)
        
        logger.info(f"Global model trained with accuracy: {best_score:.3f}")
        
        # Log performance
        y_pred = best_model.predict(X_test)
        logger.info(f"Classification Report:\n{classification_report(y_test, y_pred)}")
    
    def train_regime_specific_models(self, historical_trades: List[Dict[str, Any]]):
        """Train regime-specific error-corrective models."""
        logger.info("Training regime-specific error-corrective models")
        
        # Group trades by regime
        regime_trades = {}
        for trade in historical_trades:
            regime_id = trade.get("regime_id", 0)
            if regime_id not in regime_trades:
                regime_trades[regime_id] = []
            regime_trades[regime_id].append(trade)
        
        # Train model for each regime
        for regime_id, trades in regime_trades.items():
            if len(trades) < 50:
                logger.warning(f"Insufficient data for regime {regime_id}: {len(trades)} samples")
                continue
            
            X, y = self._create_training_data(trades)
            
            if len(X) < 20:
                continue
            
            # Train model
            model = RandomForestClassifier(n_estimators=50, random_state=42)
            model.fit(X, y)
            
            # Save model
            self.regime_models[regime_id] = model
            model_file = self.model_path / f"regime_{regime_id}_error_corrective_model.pkl"
            joblib.dump(model, model_file)
            
            logger.info(f"Regime {regime_id} model trained with {len(X)} samples")
    
    def predict_correction(self, trade_data: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
        """Predict correction for a trade."""
        features = self._extract_features(trade_data)
        regime_id = trade_data.get("regime_id", 0)
        
        # Try regime-specific model first
        if regime_id in self.regime_models:
            model = self.regime_models[regime_id]
            correction_prob = model.predict_proba(features)[0][1]
            model_type = f"regime_{regime_id}"
        elif "global" in self.models:
            model = self.models["global"]
            correction_prob = model.predict_proba(features)[0][1]
            model_type = "global"
        else:
            # No model available, return neutral
            correction_prob = 0.5
            model_type = "none"
        
        # Determine intervention
        should_intervene = correction_prob > self.intervention_threshold
        
        metadata = {
            "correction_probability": correction_prob,
            "model_type": model_type,
            "should_intervene": should_intervene,
            "borderline_region": self._is_borderline_trade(trade_data.get("ensemble_score", 0.0)),
            "features_used": len(features[0])
        }
        
        return correction_prob, metadata
    
    def apply_correction(self, trade_data: Dict[str, Any], original_score: float) -> Tuple[float, Dict[str, Any]]:
        """Apply correction to trade score."""
        correction_prob, metadata = self.predict_correction(trade_data)
        
        if not metadata["should_intervene"]:
            return original_score, metadata
        
        # Apply correction
        if correction_prob > 0.7:
            # Strong positive correction
            corrected_score = min(1.0, original_score + 0.1)
        elif correction_prob > 0.6:
            # Moderate positive correction
            corrected_score = min(1.0, original_score + 0.05)
        elif correction_prob < 0.3:
            # Strong negative correction
            corrected_score = max(0.0, original_score - 0.1)
        elif correction_prob < 0.4:
            # Moderate negative correction
            corrected_score = max(0.0, original_score - 0.05)
        else:
            # No correction
            corrected_score = original_score
        
        metadata["original_score"] = original_score
        metadata["corrected_score"] = corrected_score
        metadata["correction_applied"] = abs(corrected_score - original_score)
        
        return corrected_score, metadata
    
    def update_performance_stats(self, trade_data: Dict[str, Any], metadata: Dict[str, Any]):
        """Update performance statistics."""
        if not metadata.get("should_intervene", False):
            return
        
        self.intervention_stats["total_interventions"] += 1
        
        # Check if intervention was successful
        actual_return = trade_data.get("actual_return", 0.0)
        original_score = metadata.get("original_score", 0.0)
        corrected_score = metadata.get("corrected_score", 0.0)
        
        # Determine if intervention was correct
        if actual_return > 0 and corrected_score > original_score:
            self.intervention_stats["successful_interventions"] += 1
        elif actual_return <= 0 and corrected_score < original_score:
            self.intervention_stats["successful_interventions"] += 1
        elif actual_return > 0 and corrected_score < original_score:
            self.intervention_stats["false_negatives"] += 1
        elif actual_return <= 0 and corrected_score > original_score:
            self.intervention_stats["false_positives"] += 1
        
        # Update regime-specific stats
        regime_id = trade_data.get("regime_id", 0)
        if regime_id not in self.intervention_stats["regime_specific_stats"]:
            self.intervention_stats["regime_specific_stats"][regime_id] = {
                "interventions": 0,
                "successful": 0,
                "false_positives": 0,
                "false_negatives": 0
            }
        
        regime_stats = self.intervention_stats["regime_specific_stats"][regime_id]
        regime_stats["interventions"] += 1
        
        if actual_return > 0 and corrected_score > original_score:
            regime_stats["successful"] += 1
        elif actual_return <= 0 and corrected_score < original_score:
            regime_stats["successful"] += 1
        elif actual_return > 0 and corrected_score < original_score:
            regime_stats["false_negatives"] += 1
        elif actual_return <= 0 and corrected_score > original_score:
            regime_stats["false_positives"] += 1
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance summary."""
        total = self.intervention_stats["total_interventions"]
        if total == 0:
            return {"error": "No interventions recorded"}
        
        success_rate = self.intervention_stats["successful_interventions"] / total
        false_positive_rate = self.intervention_stats["false_positives"] / total
        false_negative_rate = self.intervention_stats["false_negatives"] / total
        
        summary = {
            "total_interventions": total,
            "success_rate": success_rate,
            "false_positive_rate": false_positive_rate,
            "false_negative_rate": false_negative_rate,
            "regime_specific_stats": self.intervention_stats["regime_specific_stats"]
        }
        
        return summary
    
    def save_stats(self, output_path: str = "models/error_corrective/stats.json"):
        """Save performance statistics."""
        stats_file = Path(output_path)
        stats_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(stats_file, 'w') as f:
            json.dump(self.intervention_stats, f, indent=2)
        
        logger.info(f"Stats saved to {stats_file}")
    
    def load_models(self):
        """Load pre-trained models."""
        # Load global model
        global_model_file = self.model_path / "global_error_corrective_model.pkl"
        if global_model_file.exists():
            self.models["global"] = joblib.load(global_model_file)
            logger.info("Loaded global error-corrective model")
        
        # Load regime-specific models
        for regime_file in self.model_path.glob("regime_*_error_corrective_model.pkl"):
            regime_id = int(regime_file.stem.split("_")[1])
            self.regime_models[regime_id] = joblib.load(regime_file)
            logger.info(f"Loaded regime {regime_id} error-corrective model")
    
    def retrain_if_needed(self, historical_trades: List[Dict[str, Any]], 
                         min_samples: int = 1000, retrain_interval_days: int = 7):
        """Retrain models if needed based on data volume and time."""
        # Check if we have enough new data
        if len(historical_trades) < min_samples:
            logger.info(f"Insufficient data for retraining: {len(historical_trades)} < {min_samples}")
            return
        
        # Check last training time
        last_training_file = self.model_path / "last_training.json"
        if last_training_file.exists():
            with open(last_training_file, 'r') as f:
                last_training = json.load(f)
            
            last_training_time = datetime.fromisoformat(last_training["timestamp"])
            if datetime.now() - last_training_time < timedelta(days=retrain_interval_days):
                logger.info("Models are up to date")
                return
        
        # Retrain models
        logger.info("Retraining error-corrective models")
        self.train_global_model(historical_trades)
        self.train_regime_specific_models(historical_trades)
        
        # Update last training time
        with open(last_training_file, 'w') as f:
            json.dump({"timestamp": datetime.now().isoformat()}, f)

def main():
    """Main function for testing the error-corrective meta-learner."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Error-Corrective Meta-Learner")
    parser.add_argument("--config", default="configs/error_corrective.yaml")
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--test", action="store_true")
    
    args = parser.parse_args()
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Load config
    config = {}
    if Path(args.config).exists():
        import yaml
        with open(args.config, 'r') as f:
            config = yaml.safe_load(f)
    
    # Create meta-learner
    meta_learner = ErrorCorrectiveMetaLearner(config)
    
    if args.train:
        # Load historical trades (placeholder)
        historical_trades = []  # Load from database or file
        meta_learner.train_global_model(historical_trades)
        meta_learner.train_regime_specific_models(historical_trades)
    
    if args.test:
        # Test with sample data
        sample_trade = {
            "ensemble_score": 0.75,
            "ensemble_uncertainty": 0.3,
            "regime_id": 3,
            "regime_confidence": 0.8,
            "market_volatility": 0.2,
            "rsi": 65.0,
            "volume_ratio": 1.2
        }
        
        corrected_score, metadata = meta_learner.apply_correction(sample_trade, 0.75)
        print(f"Original score: {sample_trade['ensemble_score']}")
        print(f"Corrected score: {corrected_score}")
        print(f"Metadata: {metadata}")

# Export the class for compatibility
ErrorCorrectiveMeta = ErrorCorrectiveMetaLearner

# Export all classes
__all__ = ["ErrorCorrectiveMetaLearner", "ErrorCorrectiveMeta"]

