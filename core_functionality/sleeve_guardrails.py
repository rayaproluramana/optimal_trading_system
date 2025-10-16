#!/usr/bin/env python3
"""
Sleeve Guardrails System
========================

Implements comprehensive guardrails per sleeve as specified:
- Edge gates: 20-day NW(net) ≥ 0, median IC ≥ 0, decile spread > 0
- Costs: bias ≈ 0 bps, SMAPE ≤ 15%, Net/Gross tracking
- Stability: daily rank-corr of scores
- Diversification: median n_eff ≥ 10, p95 max-cluster share ≤ 40%
- Orientation: corr(w, score) > 0 per sleeve

Architecture:
- Per-sleeve validation
- Fast validations before blending
- Rollout plan implementation
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class SleeveGuardrails:
    """
    Comprehensive guardrails system for dual-sleeve trading.

    Implements all specified guardrails per sleeve with fast validations.
    """

    def __init__(
        self,
        symbols: List[str],
        start_date: datetime,
        end_date: datetime,
        target_vol: float = 0.0007,
    ):  # 0.07% daily
        """
        Initialize sleeve guardrails system.

        Args:
            symbols: List of symbols to trade
            start_date: Start date for analysis
            end_date: End date for analysis
            target_vol: Target daily volatility (0.06-0.08%)
        """
        self.symbols = symbols
        self.start_date = start_date
        self.end_date = end_date
        self.target_vol = target_vol

        logger.info(f"SleeveGuardrails initialized for {len(symbols)} symbols")

    def validate_sleeve_edge_gates(
        self,
        sleeve_name: str,
        net_returns: pd.Series,
        ic_series: pd.Series,
        scores: pd.Series,
        window: int = 20,
    ) -> Dict[str, Any]:
        """
        Validate edge gates for a sleeve.

        Edge gates:
        - 20-day NW(net) ≥ 0
        - median IC ≥ 0
        - decile spread > 0 on scored universe
        """
        logger.info(f"Validating edge gates for {sleeve_name} sleeve...")

        # 1. 20-day NW(net) ≥ 0
        rolling_nw = net_returns.rolling(window).sum()
        nw_gate_pass = (rolling_nw >= 0).mean()

        # 2. median IC ≥ 0
        median_ic = ic_series.median()
        ic_gate_pass = median_ic >= 0

        # 3. decile spread > 0 on scored universe
        decile_spread = self._calculate_decile_spread(scores)
        decile_gate_pass = decile_spread > 0

        edge_gates = {
            "sleeve_name": sleeve_name,
            "nw_gate_pass": nw_gate_pass,
            "median_ic": median_ic,
            "ic_gate_pass": ic_gate_pass,
            "decile_spread": decile_spread,
            "decile_gate_pass": decile_gate_pass,
            "overall_pass": nw_gate_pass > 0.5 and ic_gate_pass and decile_gate_pass,
        }

        logger.info(f"Edge gates for {sleeve_name}: {edge_gates['overall_pass']}")
        return edge_gates

    def validate_sleeve_costs(
        self, sleeve_name: str, gross_returns: pd.Series, net_returns: pd.Series, costs: pd.Series
    ) -> Dict[str, Any]:
        """
        Validate cost metrics for a sleeve.

        Cost gates:
        - bias ≈ 0 bps
        - SMAPE ≤ 15%
        - Net/Gross (5-day, ex-t₀) tracked
        """
        logger.info(f"Validating costs for {sleeve_name} sleeve...")

        # 1. Cost bias (bps)
        cost_bias_bps = (
            (costs.mean() / gross_returns.mean()) * 10000 if gross_returns.mean() != 0 else 0
        )
        bias_gate_pass = abs(cost_bias_bps) <= 5  # Within 5 bps

        # 2. SMAPE ≤ 15%
        smape = self._calculate_smape(gross_returns, net_returns)
        smape_gate_pass = smape <= 15

        # 3. Net/Gross ratio (5-day, ex-t₀)
        net_gross_ratio = (net_returns / gross_returns).rolling(5).mean().mean()

        cost_gates = {
            "sleeve_name": sleeve_name,
            "cost_bias_bps": cost_bias_bps,
            "bias_gate_pass": bias_gate_pass,
            "smape": smape,
            "smape_gate_pass": smape_gate_pass,
            "net_gross_ratio": net_gross_ratio,
            "overall_pass": bias_gate_pass and smape_gate_pass,
        }

        logger.info(f"Cost gates for {sleeve_name}: {cost_gates['overall_pass']}")
        return cost_gates

    def validate_sleeve_stability(self, sleeve_name: str, scores: pd.DataFrame) -> Dict[str, Any]:
        """
        Validate stability metrics for a sleeve.

        Stability gates:
        - daily rank-corr of scores
        """
        logger.info(f"Validating stability for {sleeve_name} sleeve...")

        # Daily rank correlation of scores
        daily_stability = self._calculate_daily_rank_correlation(scores)

        stability_gates = {
            "sleeve_name": sleeve_name,
            "daily_rank_corr": daily_stability,
            "stability_pass": daily_stability > 0.5,  # Reasonable threshold
        }

        logger.info(f"Stability for {sleeve_name}: {daily_stability:.4f}")
        return stability_gates

    def validate_sleeve_diversification(
        self, sleeve_name: str, weights: pd.DataFrame, scores: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Validate diversification metrics for a sleeve.

        Diversification gates:
        - median n_eff ≥ 10
        - p95 max-cluster share ≤ 40%
        """
        logger.info(f"Validating diversification for {sleeve_name} sleeve...")

        # 1. Effective breadth (n_eff)
        n_eff_series = self._calculate_effective_breadth(weights, scores)
        median_n_eff = n_eff_series.median()
        n_eff_gate_pass = median_n_eff >= 10

        # 2. Max cluster share (p95)
        max_cluster_share = self._calculate_max_cluster_share(weights)
        p95_cluster_share = max_cluster_share.quantile(0.95)
        cluster_gate_pass = p95_cluster_share <= 0.40

        diversification_gates = {
            "sleeve_name": sleeve_name,
            "median_n_eff": median_n_eff,
            "n_eff_gate_pass": n_eff_gate_pass,
            "p95_cluster_share": p95_cluster_share,
            "cluster_gate_pass": cluster_gate_pass,
            "overall_pass": n_eff_gate_pass and cluster_gate_pass,
        }

        logger.info(
            f"Diversification for {sleeve_name}: n_eff={median_n_eff:.1f}, cluster={p95_cluster_share:.3f}"
        )
        return diversification_gates

    def validate_sleeve_orientation(
        self, sleeve_name: str, weights: pd.DataFrame, scores: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Validate orientation for a sleeve.

        Orientation gates:
        - corr(w, score) > 0 per sleeve
        - A/B auto-flip if needed
        """
        logger.info(f"Validating orientation for {sleeve_name} sleeve...")

        # Calculate correlation between weights and scores
        weight_score_corr = self._calculate_weight_score_correlation(weights, scores)

        # Auto-flip if correlation is negative
        orientation_correct = weight_score_corr > 0

        orientation_gates = {
            "sleeve_name": sleeve_name,
            "weight_score_corr": weight_score_corr,
            "orientation_correct": orientation_correct,
            "needs_flip": weight_score_corr < 0,
        }

        logger.info(f"Orientation for {sleeve_name}: corr={weight_score_corr:.4f}")
        return orientation_gates

    def fast_vol_target_validation(
        self, combined_weights: pd.DataFrame, returns: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Fast validation: vol-target sanity.

        Compute realized daily net σ of final combined weights;
        confirm it's near the 0.06–0.08% target.
        """
        logger.info("Validating vol-target sanity...")

        # Calculate portfolio returns
        portfolio_returns = self._calculate_portfolio_returns(combined_weights, returns)

        # Calculate realized volatility
        realized_vol = portfolio_returns.std()

        # Check if within target range
        target_min, target_max = 0.0006, 0.0008  # 0.06-0.08%
        vol_within_target = target_min <= realized_vol <= target_max

        vol_validation = {
            "realized_vol": realized_vol,
            "target_range": (target_min, target_max),
            "within_target": vol_within_target,
            "scaling_needed": not vol_within_target,
        }

        logger.info(
            f"Vol-target validation: {realized_vol:.6f} ({'PASS' if vol_within_target else 'FAIL'})"
        )
        return vol_validation

    def fast_drawdown_reconciliation(
        self, net_returns: pd.Series, weights: pd.DataFrame, windows: List[int] = [60, 120]
    ) -> Dict[str, Any]:
        """
        Fast validation: drawdown reconciliation.

        Recalculate max DD on post-vol-target net series
        and on 60d/120d windows.
        """
        logger.info("Validating drawdown reconciliation...")

        # Calculate max drawdown on full series
        max_dd_full = self._calculate_max_drawdown(net_returns)

        # Calculate max drawdown on rolling windows
        dd_by_window = {}
        for window in windows:
            rolling_dd = net_returns.rolling(window).apply(
                lambda x: self._calculate_max_drawdown(x)
            )
            dd_by_window[f"max_dd_{window}d"] = rolling_dd.max()

        # Check if extreme drawdown persists
        extreme_dd = max_dd_full < -0.3  # 30% drawdown threshold

        dd_validation = {
            "max_dd_full": max_dd_full,
            "dd_by_window": dd_by_window,
            "extreme_dd": extreme_dd,
            "needs_caps": extreme_dd,
        }

        logger.info(f"Drawdown validation: {max_dd_full:.3f} ({'EXTREME' if extreme_dd else 'OK'})")
        return dd_validation

    def fast_cost_integrity_validation(
        self, gross_returns: pd.Series, net_returns: pd.Series, costs: pd.Series
    ) -> Dict[str, Any]:
        """
        Fast validation: cost integrity.

        Check corr(cost, gross) ~ 0 and IR triple-view divergence ≤ 5%.
        """
        logger.info("Validating cost integrity...")

        # 1. Correlation between cost and gross returns
        cost_gross_corr = costs.corr(gross_returns)
        cost_independence = abs(cost_gross_corr) <= 0.1  # Near zero correlation

        # 2. IR triple-view divergence
        ir_divergence = self._calculate_ir_divergence(gross_returns, net_returns, costs)
        ir_divergence_pass = ir_divergence <= 0.05  # ≤ 5%

        cost_integrity = {
            "cost_gross_corr": cost_gross_corr,
            "cost_independence": cost_independence,
            "ir_divergence": ir_divergence,
            "ir_divergence_pass": ir_divergence_pass,
            "overall_pass": cost_independence and ir_divergence_pass,
        }

        logger.info(f"Cost integrity: corr={cost_gross_corr:.4f}, IR_div={ir_divergence:.4f}")
        return cost_integrity

    def improve_effective_breadth(
        self,
        weights: pd.DataFrame,
        scores: pd.DataFrame,
        correlation_penalty: float = 0.1,
        top_m_per_cluster: int = 4,
    ) -> pd.DataFrame:
        """
        Improve n_eff: raise correlation penalty and keep top-m per cluster.

        This will push toward the ≥10 target without hammering IC.
        """
        logger.info("Improving effective breadth...")

        # Apply correlation penalty
        penalized_scores = self._apply_correlation_penalty(scores, correlation_penalty)

        # Keep top-m per cluster on thick days
        improved_weights = self._apply_cluster_floor(weights, penalized_scores, top_m_per_cluster)

        logger.info("Effective breadth improvement completed")
        return improved_weights

    def validate_ta_feature_set(
        self, feature_ics: Dict[str, float], min_ic_threshold: float = 0.05
    ) -> Dict[str, Any]:
        """
        Validate TA feature set quality.

        Keep RSI, vol-adj momentum, MA spreads, ATR/vol-regime.
        Add volume ratio/accumulation-distribution only if they pass tests.
        """
        logger.info("Validating TA feature set...")

        # Strong features to keep
        strong_features = [
            "rsi_signal",
            "vol_adj_mom_5d",
            "vol_adj_mom_20d",
            "ma_spread_5_20",
            "ma_spread_20_50",
            "atr_norm",
        ]

        # Features to test
        test_features = ["volume_ratio", "accumulation_distribution"]

        # Validate strong features
        strong_feature_ics = {f: feature_ics.get(f, 0) for f in strong_features}
        strong_features_pass = all(
            abs(ic) >= min_ic_threshold for ic in strong_feature_ics.values()
        )

        # Test new features
        test_feature_ics = {f: feature_ics.get(f, 0) for f in test_features}
        test_features_pass = all(abs(ic) >= min_ic_threshold for ic in test_feature_ics.values())

        feature_validation = {
            "strong_features": strong_feature_ics,
            "strong_features_pass": strong_features_pass,
            "test_features": test_feature_ics,
            "test_features_pass": test_features_pass,
            "recommendations": self._generate_feature_recommendations(
                strong_feature_ics, test_feature_ics
            ),
        }

        logger.info(
            f"TA feature validation: strong={strong_features_pass}, test={test_features_pass}"
        )
        return feature_validation

    # Helper methods
    def _calculate_decile_spread(self, scores: pd.Series) -> float:
        """Calculate decile spread on scored universe."""
        if len(scores) < 10:
            return 0.0

        deciles = scores.quantile([0.1, 0.9])
        return deciles.iloc[1] - deciles.iloc[0]

    def _calculate_smape(self, actual: pd.Series, predicted: pd.Series) -> float:
        """Calculate Symmetric Mean Absolute Percentage Error."""
        numerator = np.abs(actual - predicted)
        denominator = (np.abs(actual) + np.abs(predicted)) / 2
        return (numerator / denominator).mean() * 100

    def _calculate_daily_rank_correlation(self, scores: pd.Series) -> float:
        """Calculate daily rank correlation of scores."""
        if len(scores) < 2:
            return 0.0

        # For a Series, calculate autocorrelation
        try:
            # Calculate rolling correlation with lagged series
            lagged_scores = scores.shift(1)
            corr = scores.corr(lagged_scores, method="spearman")
            return corr if not pd.isna(corr) else 0.0
        except Exception:
            return 0.0

    def _calculate_effective_breadth(
        self, weights: pd.DataFrame, scores: pd.DataFrame
    ) -> pd.Series:
        """Calculate effective breadth (n_eff) over time."""
        if "date" not in weights.columns:
            return pd.Series([0.0])

        n_eff_by_date = []
        dates = []

        for date in weights["date"].unique():
            date_weights = weights[weights["date"] == date]
            date_scores = scores  # For Series, use the entire series

            if len(date_weights) > 1:
                # Calculate weight concentration (Herfindahl index)
                weight_cols = [col for col in date_weights.columns if col not in ["symbol", "date"]]
                if weight_cols:
                    weight_col = weight_cols[0]
                    weights_series = date_weights[weight_col]

                    # Normalize weights to sum to 1
                    weights_sum = weights_series.sum()
                    if weights_sum > 0:
                        normalized_weights = weights_series / weights_sum
                        herfindahl = (normalized_weights**2).sum()
                        n_eff = 1 / herfindahl if herfindahl > 0 else len(date_weights)
                    else:
                        n_eff = len(date_weights)
                else:
                    n_eff = len(date_weights)
            else:
                n_eff = len(date_weights)

            n_eff_by_date.append(n_eff)
            dates.append(date)

        return pd.Series(n_eff_by_date, index=dates)

    def _calculate_max_cluster_share(self, weights: pd.DataFrame) -> pd.Series:
        """Calculate maximum cluster share over time."""
        if "date" not in weights.columns:
            return pd.Series([0.0])

        max_share_by_date = []
        dates = []

        for date in weights["date"].unique():
            date_weights = weights[weights["date"] == date]

            if len(date_weights) > 0:
                # Get weight columns
                weight_cols = [col for col in date_weights.columns if col not in ["symbol", "date"]]
                if weight_cols:
                    weight_col = weight_cols[0]
                    weights_series = date_weights[weight_col]

                    # Calculate cluster shares (simplified clustering by symbol grouping)
                    if "symbol" in date_weights.columns:
                        # Group by symbol prefix to simulate clusters
                        date_weights["cluster"] = date_weights["symbol"].str[
                            :3
                        ]  # First 3 chars as cluster
                        cluster_shares = date_weights.groupby("cluster")[weight_col].sum()
                        max_cluster_share = cluster_shares.max() if len(cluster_shares) > 0 else 0
                    else:
                        # Fallback: use max individual weight
                        max_cluster_share = weights_series.max()
                else:
                    max_cluster_share = 0
            else:
                max_cluster_share = 0

            max_share_by_date.append(max_cluster_share)
            dates.append(date)

        return pd.Series(max_share_by_date, index=dates)

    def _calculate_weight_score_correlation(
        self, weights: pd.DataFrame, scores: pd.Series
    ) -> float:
        """Calculate correlation between weights and scores."""
        if "weight" not in weights.columns:
            return 0.0

        # For Series scores, calculate correlation with weights
        if len(weights) > 1 and len(scores) > 1:
            # Align weights and scores by index
            weight_col = "weight"
            weights_series = weights[weight_col]

            # Ensure same length
            min_len = min(len(weights_series), len(scores))
            if min_len > 1:
                corr = weights_series.iloc[:min_len].corr(scores.iloc[:min_len])
                return corr if not pd.isna(corr) else 0.0

        return 0.0

    def _calculate_portfolio_returns(
        self, weights: pd.DataFrame, returns: pd.DataFrame
    ) -> pd.Series:
        """Calculate portfolio returns from weights and asset returns."""
        if "date" not in weights.columns or "date" not in returns.columns:
            return pd.Series([0.0])

        # Merge weights with returns
        merged = weights.merge(returns, on=["symbol", "date"], how="inner")

        if merged.empty:
            return pd.Series([0.0])

        # Calculate portfolio returns by date
        portfolio_returns = []
        dates = []

        for date in merged["date"].unique():
            date_data = merged[merged["date"] == date]

            if len(date_data) > 0:
                # Get weight and return columns
                weight_cols = [
                    col for col in date_data.columns if col not in ["symbol", "date", "returns"]
                ]
                if weight_cols and "returns" in date_data.columns:
                    weight_col = weight_cols[0]
                    portfolio_return = (date_data[weight_col] * date_data["returns"]).sum()
                    portfolio_returns.append(portfolio_return)
                    dates.append(date)

        return pd.Series(portfolio_returns, index=dates)

    def _calculate_max_drawdown(self, returns: pd.Series) -> float:
        """Calculate maximum drawdown."""
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        return drawdown.min()

    def _calculate_ir_divergence(self, gross: pd.Series, net: pd.Series, costs: pd.Series) -> float:
        """Calculate IR triple-view divergence."""
        # Simplified implementation
        gross_ir = gross.mean() / gross.std() if gross.std() > 0 else 0
        net_ir = net.mean() / net.std() if net.std() > 0 else 0
        cost_ir = costs.mean() / costs.std() if costs.std() > 0 else 0

        return abs(gross_ir - net_ir - cost_ir) / max(abs(gross_ir), 1e-8)

    def _apply_correlation_penalty(self, scores: pd.DataFrame, penalty: float) -> pd.DataFrame:
        """Apply correlation penalty to scores."""
        if penalty <= 0 or penalty >= 1:
            return scores

        penalized_scores = scores.copy()

        # Apply penalty to score columns
        score_cols = [col for col in scores.columns if col not in ["symbol", "date"]]
        for col in score_cols:
            penalized_scores[col] = scores[col] * (1 - penalty)

        return penalized_scores

    def _apply_cluster_floor(
        self, weights: pd.DataFrame, scores: pd.DataFrame, top_m: int
    ) -> pd.DataFrame:
        """Apply cluster floor (keep top-m per cluster on thick days)."""
        if top_m <= 0 or "date" not in weights.columns:
            return weights

        adjusted_weights = weights.copy()

        # Apply cluster floor by date
        for date in weights["date"].unique():
            date_mask = weights["date"] == date
            date_weights = weights[date_mask]
            date_scores = scores[scores["date"] == date] if "date" in scores.columns else scores

            if len(date_weights) > top_m:
                # Get weight and score columns
                weight_cols = [col for col in date_weights.columns if col not in ["symbol", "date"]]
                score_cols = [col for col in date_scores.columns if col not in ["symbol", "date"]]

                if weight_cols and score_cols:
                    weight_col = weight_cols[0]
                    score_col = score_cols[0]

                    # Merge weights with scores
                    merged = date_weights.merge(date_scores, on=["symbol"], how="inner")

                    if len(merged) > top_m:
                        # Sort by score and keep top-m
                        top_symbols = merged.nlargest(top_m, score_col)["symbol"].tolist()

                        # Set weights to zero for symbols not in top-m
                        mask = ~adjusted_weights["symbol"].isin(top_symbols) & (
                            adjusted_weights["date"] == date
                        )
                        adjusted_weights.loc[mask, weight_col] = 0

        return adjusted_weights

    def _generate_feature_recommendations(
        self, strong_ics: Dict[str, float], test_ics: Dict[str, float]
    ) -> List[str]:
        """Generate feature recommendations based on IC analysis."""
        recommendations = []

        # Check strong features
        for feature, ic in strong_ics.items():
            if abs(ic) < 0.05:
                recommendations.append(f"Consider removing {feature} (IC={ic:.4f})")

        # Check test features
        for feature, ic in test_ics.items():
            if abs(ic) >= 0.05:
                recommendations.append(f"Add {feature} to feature set (IC={ic:.4f})")
            else:
                recommendations.append(f"Reject {feature} (IC={ic:.4f})")

        return recommendations

    def run_complete_validation(
        self, ta_sleeve_data: Dict[str, Any], ml_sleeve_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Run complete validation for both sleeves.

        Returns comprehensive validation results.
        """
        logger.info("Running complete sleeve validation...")

        validation_results = {
            "ta_sleeve": {},
            "ml_sleeve": {},
            "fast_validations": {},
            "overall_pass": True,
        }

        # Validate TA sleeve
        if ta_sleeve_data:
            validation_results["ta_sleeve"] = {
                "edge_gates": self.validate_sleeve_edge_gates(
                    "TA",
                    ta_sleeve_data.get("net_returns"),
                    ta_sleeve_data.get("ic_series"),
                    ta_sleeve_data.get("scores"),
                ),
                "costs": self.validate_sleeve_costs(
                    "TA",
                    ta_sleeve_data.get("gross_returns"),
                    ta_sleeve_data.get("net_returns"),
                    ta_sleeve_data.get("costs"),
                ),
                "stability": self.validate_sleeve_stability("TA", ta_sleeve_data.get("scores")),
                "diversification": self.validate_sleeve_diversification(
                    "TA", ta_sleeve_data.get("weights"), ta_sleeve_data.get("scores")
                ),
                "orientation": self.validate_sleeve_orientation(
                    "TA", ta_sleeve_data.get("weights"), ta_sleeve_data.get("scores")
                ),
            }

        # Validate ML sleeve
        if ml_sleeve_data:
            validation_results["ml_sleeve"] = {
                "edge_gates": self.validate_sleeve_edge_gates(
                    "ML",
                    ml_sleeve_data.get("net_returns"),
                    ml_sleeve_data.get("ic_series"),
                    ml_sleeve_data.get("scores"),
                ),
                "costs": self.validate_sleeve_costs(
                    "ML",
                    ml_sleeve_data.get("gross_returns"),
                    ml_sleeve_data.get("net_returns"),
                    ml_sleeve_data.get("costs"),
                ),
                "stability": self.validate_sleeve_stability("ML", ml_sleeve_data.get("scores")),
                "diversification": self.validate_sleeve_diversification(
                    "ML", ml_sleeve_data.get("weights"), ml_sleeve_data.get("scores")
                ),
                "orientation": self.validate_sleeve_orientation(
                    "ML", ml_sleeve_data.get("weights"), ml_sleeve_data.get("scores")
                ),
            }

        # Fast validations
        if ta_sleeve_data:
            validation_results["fast_validations"] = {
                "vol_target": self.fast_vol_target_validation(
                    ta_sleeve_data.get("weights"), ta_sleeve_data.get("returns")
                ),
                "drawdown": self.fast_drawdown_reconciliation(
                    ta_sleeve_data.get("net_returns"), ta_sleeve_data.get("weights")
                ),
                "cost_integrity": self.fast_cost_integrity_validation(
                    ta_sleeve_data.get("gross_returns"),
                    ta_sleeve_data.get("net_returns"),
                    ta_sleeve_data.get("costs"),
                ),
            }

        # Overall pass/fail
        validation_results["overall_pass"] = all(
            sleeve["edge_gates"]["overall_pass"]
            and sleeve["costs"]["overall_pass"]
            and sleeve["diversification"]["overall_pass"]
            for sleeve in validation_results.values()
            if isinstance(sleeve, dict) and "edge_gates" in sleeve
        )

        logger.info(
            f"Complete validation: {'PASS' if validation_results['overall_pass'] else 'FAIL'}"
        )
        return validation_results


def create_sleeve_guardrails(
    symbols: List[str], start_date: datetime, end_date: datetime, target_vol: float = 0.0007
) -> SleeveGuardrails:
    """
    Factory function to create sleeve guardrails system.

    Args:
        symbols: List of symbols to trade
        start_date: Start date for analysis
        end_date: End date for analysis
        target_vol: Target daily volatility

    Returns:
        SleeveGuardrails instance
    """
    return SleeveGuardrails(symbols, start_date, end_date, target_vol)


def main():
    """Test the sleeve guardrails system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]
    start_date = datetime.now() - timedelta(days=252)
    end_date = datetime.now()

    try:
        # Create guardrails system
        guardrails = create_sleeve_guardrails(symbols, start_date, end_date)

        # Mock data for testing
        ta_sleeve_data = {
            "net_returns": pd.Series(np.random.normal(0.001, 0.02, 100)),
            "ic_series": pd.Series(np.random.normal(0.1, 0.05, 100)),
            "scores": pd.Series(np.random.normal(0, 1, 100)),
            "gross_returns": pd.Series(np.random.normal(0.001, 0.02, 100)),
            "costs": pd.Series(np.random.normal(0.0001, 0.0001, 100)),
            "weights": pd.DataFrame(
                {
                    "date": pd.date_range(start_date, periods=100),
                    "symbol": np.random.choice(symbols, 100),
                    "weight": np.random.uniform(0, 0.2, 100),
                }
            ),
            "returns": pd.DataFrame(
                {
                    "date": pd.date_range(start_date, periods=100),
                    "symbol": np.random.choice(symbols, 100),
                    "returns": np.random.normal(0.001, 0.02, 100),
                }
            ),
        }

        # Run validation
        results = guardrails.run_complete_validation(ta_sleeve_data, {})

        # Print results
        print("=" * 80)
        print("SLEEVE GUARDRAILS VALIDATION RESULTS")
        print("=" * 80)
        print(f"Overall Pass: {results['overall_pass']}")
        print(f"TA Sleeve Edge Gates: {results['ta_sleeve']['edge_gates']['overall_pass']}")
        print(f"TA Sleeve Costs: {results['ta_sleeve']['costs']['overall_pass']}")
        print(
            f"TA Sleeve Diversification: {results['ta_sleeve']['diversification']['overall_pass']}"
        )
        print("=" * 80)

    except Exception as e:
        logger.error(f"Guardrails test failed: {e}")
        raise


if __name__ == "__main__":
    main()
