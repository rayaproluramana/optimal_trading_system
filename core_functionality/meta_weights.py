"""
meta_weights.py
---------------
Meta-learning weights for ensemble models with performance tracking and diversity bonuses.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


def diversity_stats(member_preds: list[list[float]]) -> dict[str, float]:
    """
    Return disagreement and average pairwise correlation (Q-stat proxy).

    Args:
        member_preds: List of prediction lists from ensemble members

    Returns:
        Dictionary with diversity statistics
    """
    if len(member_preds) < 2:
        return {"disagreement": 0.0, "avg_correlation": 1.0, "diversity_score": 0.0}

    # Convert to numpy array for easier computation
    preds_array = np.array(member_preds)
    n_members, n_preds = preds_array.shape

    if n_preds == 0:
        return {"disagreement": 0.0, "avg_correlation": 1.0, "diversity_score": 0.0}

    # Calculate disagreement rate (different signs)
    disagreements = 0
    total_pairs = 0

    for i in range(n_members):
        for j in range(i + 1, n_members):
            for k in range(n_preds):
                if np.sign(preds_array[i, k]) != np.sign(preds_array[j, k]):
                    disagreements += 1
                total_pairs += 1

    disagreement_rate = disagreements / max(1, total_pairs)

    # Calculate average pairwise correlation
    correlations = []
    for i in range(n_members):
        for j in range(i + 1, n_members):
            if np.std(preds_array[i]) > 1e-6 and np.std(preds_array[j]) > 1e-6:
                corr = np.corrcoef(preds_array[i], preds_array[j])[0, 1]
                if not np.isnan(corr):
                    correlations.append(corr)

    avg_correlation = np.mean(correlations) if correlations else 1.0

    # Diversity score: higher is more diverse
    diversity_score = disagreement_rate * (1 - avg_correlation)

    return {
        "disagreement": disagreement_rate,
        "avg_correlation": avg_correlation,
        "diversity_score": diversity_score,
    }


def score_model(perf: dict[str, float], decay: float = 0.97) -> float:
    """
    Score model by recent Precision@K / R2 / Sharpe with exponential decay.

    Args:
        perf: Performance metrics dictionary
        decay: Decay factor for time weighting (default 0.97)

    Returns:
        Composite performance score
    """
    # Base metrics with weights
    precision_k = perf.get("precision_at_k", 0.5)  # Default neutral
    r2_score = perf.get("r2", 0.0)
    sharpe_ratio = perf.get("sharpe", 0.0)
    hit_rate = perf.get("hit_rate", 0.5)

    # Normalize and weight components
    precision_weighted = max(0, precision_k) * 0.3
    r2_weighted = max(0, min(1, r2_score + 0.5)) * 0.2  # Shift R2 to be positive
    sharpe_weighted = max(0, min(2, sharpe_ratio + 1)) * 0.3  # Normalize Sharpe
    hit_rate_weighted = max(0, hit_rate) * 0.2

    base_score = precision_weighted + r2_weighted + sharpe_weighted + hit_rate_weighted

    # Apply exponential decay based on recency
    time_periods = perf.get("periods_ago", 0)
    time_weight = decay**time_periods

    return base_score * time_weight


def meta_weight(
    models: list[str], perf_history: dict[str, list[dict[str, float]]], diversity_bonus: float = 0.1
) -> dict[str, float]:
    """
    Compute normalized weights per model using performance + diversity.

    Args:
        models: List of model names
        perf_history: Historical performance for each model
        diversity_bonus: Bonus weight for diverse models (default 0.1)

    Returns:
        Dictionary {model: weight} summing to 1.0. Stable when history is thin.
    """
    if not models:
        return {}

    if len(models) == 1:
        return {models[0]: 1.0}

    # Calculate base performance scores
    base_scores = {}
    for model in models:
        model_history = perf_history.get(model, [])
        if not model_history:
            # No history - use neutral score
            base_scores[model] = 0.5
        else:
            # Weight recent performance more heavily
            scores = []
            for i, perf in enumerate(reversed(model_history)):
                perf_with_time = perf.copy()
                perf_with_time["periods_ago"] = i
                scores.append(score_model(perf_with_time))

            # Average with more weight on recent periods
            base_scores[model] = np.mean(scores) if scores else 0.5

    # Calculate diversity bonus
    if len(models) > 1 and perf_history:
        # Get recent predictions for diversity calculation
        recent_preds = []
        for model in models:
            model_history = perf_history.get(model, [])
            if model_history:
                # Use recent prediction values (mock for sandbox)
                recent_vals = [p.get("pred_value", 0.0) for p in model_history[-5:]]
                recent_preds.append(recent_vals)

        if len(recent_preds) >= 2 and all(len(p) > 0 for p in recent_preds):
            diversity = diversity_stats(recent_preds)
            diversity_multiplier = 1.0 + diversity_bonus * diversity["diversity_score"]
        else:
            diversity_multiplier = 1.0
    else:
        diversity_multiplier = 1.0

    # Apply diversity bonus to underperformers (helps with ensemble robustness)
    adjusted_scores = {}
    mean_score = np.mean(list(base_scores.values()))

    for model, score in base_scores.items():
        if score < mean_score:
            # Underperformer gets diversity bonus
            adjusted_scores[model] = score * diversity_multiplier
        else:
            adjusted_scores[model] = score

    # Normalize to sum to 1.0
    total_score = sum(adjusted_scores.values())
    if total_score <= 0:
        # Fallback to uniform weights
        uniform_weight = 1.0 / len(models)
        return {model: uniform_weight for model in models}

    weights = {model: score / total_score for model, score in adjusted_scores.items()}

    # Ensure minimum weight for stability (prevent zero weights)
    min_weight = 0.05
    n_models = len(models)
    max_individual_weight = 1.0 - (n_models - 1) * min_weight

    adjusted_weights = {}
    for model, weight in weights.items():
        adjusted_weights[model] = max(min_weight, min(max_individual_weight, weight))

    # Renormalize after applying bounds
    total_adjusted = sum(adjusted_weights.values())
    final_weights = {model: weight / total_adjusted for model, weight in adjusted_weights.items()}

    logger.debug(f"Meta weights: {final_weights}")
    return final_weights


def load_meta_weights(path: str) -> dict[str, float]:
    """
    Load meta weights from JSON file, fallback to uniform if missing.

    Args:
        path: Path to JSON file containing weights

    Returns:
        Dictionary of model weights
    """
    weight_path = Path(path)

    if not weight_path.exists():
        logger.info(f"Meta weights file not found: {path}, using uniform weights")
        # Default to 3 models with uniform weights
        return {"model_1": 1 / 3, "model_2": 1 / 3, "model_3": 1 / 3}

    try:
        with open(weight_path) as f:
            weights = json.load(f)

        # Validate weights
        if not isinstance(weights, dict):
            raise ValueError("Weights must be a dictionary")

        if not all(isinstance(v, (int, float)) for v in weights.values()):
            raise ValueError("All weights must be numeric")

        total_weight = sum(weights.values())
        if abs(total_weight - 1.0) > 0.01:
            logger.warning(f"Weights don't sum to 1.0 (sum={total_weight}), normalizing")
            weights = {k: v / total_weight for k, v in weights.items()}

        logger.info(f"Loaded meta weights from {path}: {weights}")
        return weights

    except (json.JSONDecodeError, ValueError, KeyError) as e:
        logger.warning(f"Error loading meta weights from {path}: {e}, using uniform weights")
        return {"model_1": 1 / 3, "model_2": 1 / 3, "model_3": 1 / 3}


def save_meta_weights(weights: dict[str, float], path: str) -> None:
    """
    Save meta weights to JSON file.

    Args:
        weights: Dictionary of model weights
        path: Path to save JSON file
    """
    weight_path = Path(path)
    weight_path.parent.mkdir(parents=True, exist_ok=True)

    # Validate and normalize weights
    if not weights:
        logger.warning("Empty weights dictionary, not saving")
        return

    total_weight = sum(weights.values())
    if abs(total_weight - 1.0) > 0.01:
        logger.info(f"Normalizing weights (sum={total_weight})")
        weights = {k: v / total_weight for k, v in weights.items()}

    try:
        with open(weight_path, "w") as f:
            json.dump(weights, f, indent=2)
        logger.info(f"Saved meta weights to {path}: {weights}")
    except Exception as e:
        logger.error(f"Error saving meta weights to {path}: {e}")


def update_performance_history(
    model_name: str, performance: dict[str, float], history_path: str, max_history: int = 50
) -> None:
    """
    Update performance history for a model.

    Args:
        model_name: Name of the model
        performance: Performance metrics to add
        history_path: Path to performance history JSON file
        max_history: Maximum number of history entries to keep
    """
    history_file = Path(history_path)
    history_file.parent.mkdir(parents=True, exist_ok=True)

    # Load existing history
    if history_file.exists():
        try:
            with open(history_file) as f:
                all_history = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError, PermissionError) as e:
            logger.warning(f"Failed to load model history from {history_file}: {e}")
            all_history = {}
    else:
        all_history = {}

    # Update model history
    if model_name not in all_history:
        all_history[model_name] = []

    # Add timestamp
    from datetime import datetime

    performance_with_time = performance.copy()
    performance_with_time["timestamp"] = datetime.now().isoformat()

    all_history[model_name].append(performance_with_time)

    # Trim to max_history
    if len(all_history[model_name]) > max_history:
        all_history[model_name] = all_history[model_name][-max_history:]

    # Save updated history
    try:
        with open(history_file, "w") as f:
            json.dump(all_history, f, indent=2)
        logger.debug(f"Updated performance history for {model_name}")
    except Exception as e:
        logger.error(f"Error saving performance history: {e}")


def generate_meta_weights_from_selection(
    ensemble_result,  # Type: EnsembleResult from model_selector
    diversity_bonus: float = 0.1,
    output_path: str | None = None,
) -> dict[str, float]:
    """
    Generate meta weights from model selector results.

    Args:
        ensemble_result: Results from ModelSelector.select_ensemble()
        diversity_bonus: Additional bonus for diversity
        output_path: Optional path to save weights JSON

    Returns:
        Dictionary of normalized meta weights
    """

    # Start with selector-computed weights
    base_weights = ensemble_result.model_weights.copy()

    # Apply diversity bonus based on correlation matrix
    if (
        hasattr(ensemble_result, "correlation_matrix")
        and ensemble_result.correlation_matrix is not None
    ):
        corr_matrix = ensemble_result.correlation_matrix
        n_models = len(ensemble_result.selected_models)

        # Calculate average correlation for each model
        avg_correlations = {}
        for i, model in enumerate(ensemble_result.selected_models):
            # Average absolute correlation with other models
            other_corrs = [abs(corr_matrix[i, j]) for j in range(n_models) if i != j]
            avg_correlations[model] = np.mean(other_corrs) if other_corrs else 0.0

        # Apply diversity bonus (lower correlation = higher bonus)
        max_corr = max(avg_correlations.values()) if avg_correlations else 1.0
        if max_corr > 0:
            for model in base_weights:
                model_corr = avg_correlations.get(model, 1.0)
                diversity_mult = 1.0 + diversity_bonus * (1.0 - model_corr / max_corr)
                base_weights[model] *= diversity_mult

    # Normalize to sum to 1.0
    total_weight = sum(base_weights.values())
    if total_weight > 0:
        normalized_weights = {k: v / total_weight for k, v in base_weights.items()}
    else:
        # Fallback to uniform weights
        n_models = len(base_weights)
        normalized_weights = {k: 1.0 / n_models for k in base_weights}

    # Save to file if specified
    if output_path:
        save_meta_weights(normalized_weights, output_path)
        logger.info(f"Generated meta weights from selection: {normalized_weights}")

    return normalized_weights


def create_meta_weights_from_models(
    selected_models: list[str],
    model_metrics: dict[str, Any] | None = None,
    diversity_bonus: float = 0.1,
) -> dict[str, float]:
    """
    Create meta weights for a list of selected models.

    Args:
        selected_models: List of model names
        model_metrics: Optional metrics for weighting
        diversity_bonus: Bonus for diversity

    Returns:
        Dictionary of normalized weights
    """
    if not selected_models:
        return {}

    if len(selected_models) == 1:
        return {selected_models[0]: 1.0}

    # Base weights
    if model_metrics:
        # Weight by performance if available
        weights = {}
        total_score = 0.0

        for model in selected_models:
            if model in model_metrics:
                # Composite performance score
                metrics = model_metrics[model]
                score = 0.0

                if hasattr(metrics, "precision_at_k"):
                    score += metrics.precision_at_k * 0.4
                if hasattr(metrics, "sharpe"):
                    score += abs(metrics.sharpe) * 0.3
                if hasattr(metrics, "hit_rate"):
                    score += metrics.hit_rate * 0.3

                weights[model] = max(0.1, score)  # Minimum weight
                total_score += weights[model]
            else:
                weights[model] = 0.5  # Default for missing metrics
                total_score += 0.5

        # Normalize
        if total_score > 0:
            weights = {k: v / total_score for k, v in weights.items()}
        else:
            # Fallback to uniform
            uniform_weight = 1.0 / len(selected_models)
            weights = {model: uniform_weight for model in selected_models}
    else:
        # Uniform weights if no metrics
        uniform_weight = 1.0 / len(selected_models)
        weights = {model: uniform_weight for model in selected_models}

    # Apply diversity bonus if multiple models
    if len(selected_models) > 1:
        # Simple diversity bonus: slightly favor models with different names/types
        model_types = {}
        for model in selected_models:
            # Extract model type from name
            if "lgbm" in model.lower():
                model_type = "lgbm"
            elif "xgb" in model.lower():
                model_type = "xgb"
            elif "catboost" in model.lower():
                model_type = "catboost"
            elif any(linear in model.lower() for linear in ["ridge", "lasso", "elastic", "huber"]):
                model_type = "linear"
            elif "forest" in model.lower() or "trees" in model.lower():
                model_type = "tree"
            elif "svr" in model.lower():
                model_type = "kernel"
            elif "knn" in model.lower():
                model_type = "neighbor"
            else:
                model_type = "other"

            model_types[model] = model_type

        # Count models per type
        type_counts = {}
        for model_type in model_types.values():
            type_counts[model_type] = type_counts.get(model_type, 0) + 1

        # Apply diversity bonus (favor underrepresented types)
        max_count = max(type_counts.values()) if type_counts else 1
        for model in weights:
            model_type = model_types[model]
            type_count = type_counts[model_type]
            if max_count > type_count:
                # Bonus for underrepresented types
                diversity_mult = 1.0 + diversity_bonus * (max_count - type_count) / max_count
                weights[model] *= diversity_mult

    # Final normalization
    total_weight = sum(weights.values())
    if total_weight > 0:
        weights = {k: v / total_weight for k, v in weights.items()}

    return weights


def generate_mock_member_predictions(
    base_prediction: dict[str, Any], n_members: int = 3, variation: float = 0.2
) -> list[dict[str, Any]]:
    """
    Generate mock ensemble member predictions with controlled variation.

    Args:
        base_prediction: Base prediction to vary
        n_members: Number of ensemble members
        variation: Amount of variation (±% of base prediction)

    Returns:
        List of member predictions with slight variations
    """
    base_return = base_prediction.get("expected_return_%", 0.0)
    base_conf = base_prediction.get("conf", 0.8)

    members = []
    for i in range(n_members):
        # Deterministic variation based on member index
        np.random.seed(hash(f"member_{i}") % 2**16)

        # Vary expected return
        return_mult = 1.0 + variation * (np.random.random() - 0.5) * 2
        member_return = base_return * return_mult

        # Vary confidence slightly
        conf_mult = 1.0 + (variation / 2) * (np.random.random() - 0.5) * 2
        member_conf = max(0.1, min(0.99, base_conf * conf_mult))

        members.append(
            {
                "name": f"model_{i + 1}",
                "expected_return_%": round(member_return, 2),
                "conf": round(member_conf, 3),
                "variant": f"member_{i + 1}",
            }
        )

    return members
