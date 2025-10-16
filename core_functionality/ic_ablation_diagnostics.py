#!/usr/bin/env python3
"""
IC Ablation Diagnostics
Systematic approach to identify and fix over-gated pipeline issues.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from scipy import stats

logger = logging.getLogger(__name__)


class ICAblationDiagnostics:
    """Systematic IC ablation testing to identify pipeline bottlenecks."""

    def __init__(self):
        self.results = {}

    def calculate_ic_metrics(
        self, signals: pd.Series, returns: pd.Series, method: str = "spearman"
    ) -> Dict[str, float]:
        """Calculate IC metrics with proper handling of missing data."""
        try:
            # Align signals and returns
            aligned_data = pd.DataFrame({"signal": signals, "return": returns}).dropna()

            if len(aligned_data) < 10:  # Need minimum observations
                return {
                    "ic": 0.0,
                    "ic_std": 0.0,
                    "ir": 0.0,
                    "n_obs": len(aligned_data),
                    "coverage": 0.0,
                }

            if method == "spearman":
                ic, p_value = stats.spearmanr(aligned_data["signal"], aligned_data["return"])
            else:  # pearson
                ic, p_value = stats.pearsonr(aligned_data["signal"], aligned_data["return"])

            # Calculate IR (Information Ratio) - IC / std(IC)
            # For now, use a simple approximation
            ic_std = np.sqrt(1.0 / len(aligned_data))  # Approximate std of IC

            return {
                "ic": float(ic) if not np.isnan(ic) else 0.0,
                "ic_std": float(ic_std),
                "ir": float(ic / ic_std) if ic_std > 0 else 0.0,
                "n_obs": len(aligned_data),
                "coverage": len(aligned_data) / len(signals) if len(signals) > 0 else 0.0,
                "p_value": float(p_value) if not np.isnan(p_value) else 1.0,
            }
        except Exception as e:
            logger.warning(f"IC calculation failed: {e}")
            return {
                "ic": 0.0,
                "ic_std": 0.0,
                "ir": 0.0,
                "n_obs": 0,
                "coverage": 0.0,
                "p_value": 1.0,
            }

    def calculate_sector_relative_ic(
        self, data: pd.DataFrame, signal_col: str, return_col: str, sector_col: str = "sector"
    ) -> Dict[str, float]:
        """Calculate sector-relative IC (demean within sector each day)."""
        try:
            if sector_col not in data.columns:
                logger.warning(f"Sector column '{sector_col}' not found")
                return self.calculate_ic_metrics(data[signal_col], data[return_col])

            # Group by date and sector, calculate sector-relative signals
            sector_relative_data = []

            for date, date_group in data.groupby("date"):
                for sector, sector_group in date_group.groupby(sector_col):
                    if len(sector_group) < 2:  # Need at least 2 stocks per sector
                        continue

                    # Demean signals within sector
                    sector_mean = sector_group[signal_col].mean()
                    sector_relative_signals = sector_group[signal_col] - sector_mean

                    # Add to results
                    sector_relative_data.append(
                        pd.DataFrame(
                            {
                                "signal": sector_relative_signals,
                                "return": sector_group[return_col],
                                "sector": sector,
                                "date": date,
                            }
                        )
                    )

            if not sector_relative_data:
                logger.warning("No sector-relative data available")
                return self.calculate_ic_metrics(data[signal_col], data[return_col])

            combined_data = pd.concat(sector_relative_data, ignore_index=True)

            return self.calculate_ic_metrics(combined_data["signal"], combined_data["return"])

        except Exception as e:
            logger.warning(f"Sector-relative IC calculation failed: {e}")
            return self.calculate_ic_metrics(data[signal_col], data[return_col])

    def run_baseline_ablation(
        self,
        data: pd.DataFrame,
        signal_col: str = "ta_composite",
        return_col: str = "ret_fwd",
        sector_col: str = "sector",
    ) -> Dict[str, Any]:
        """Run baseline IC ablation (minimal filters)."""
        logger.info("Running baseline IC ablation...")

        # Baseline: only data quality filters
        baseline_data = data.dropna(subset=[signal_col, return_col])

        # Basic liquidity filter (if available)
        if "volume" in baseline_data.columns:
            baseline_data = baseline_data[baseline_data["volume"] > 0]

        # Basic price filter (if available)
        if "close" in baseline_data.columns:
            baseline_data = baseline_data[baseline_data["close"] > 20]  # Minimum price

        logger.info(f"Baseline data: {len(baseline_data)} observations")

        # Calculate global IC
        global_ic = self.calculate_ic_metrics(baseline_data[signal_col], baseline_data[return_col])

        # Calculate sector-relative IC
        sector_ic = self.calculate_sector_relative_ic(
            baseline_data, signal_col, return_col, sector_col
        )

        # Calculate daily coverage
        daily_coverage = (
            baseline_data.groupby("date").size().mean() if "date" in baseline_data.columns else 0
        )

        return {
            "step": "baseline",
            "global_ic": global_ic,
            "sector_ic": sector_ic,
            "daily_coverage": daily_coverage,
            "total_obs": len(baseline_data),
            "filters_applied": ["data_quality", "basic_liquidity", "min_price"],
        }

    def run_neutralization_ablation(
        self,
        data: pd.DataFrame,
        signal_col: str = "ta_composite",
        return_col: str = "ret_fwd",
        sector_col: str = "sector",
    ) -> Dict[str, Any]:
        """Test different neutralization approaches."""
        logger.info("Running neutralization ablation...")

        results = {}

        # 1. No neutralization (baseline)
        baseline_data = data.dropna(subset=[signal_col, return_col])
        results["no_neutralization"] = self.calculate_ic_metrics(
            baseline_data[signal_col], baseline_data[return_col]
        )

        # 2. Sector neutralization only
        if sector_col in data.columns:
            sector_neutral_data = baseline_data.copy()
            for date, date_group in sector_neutral_data.groupby("date"):
                for sector, sector_group in date_group.groupby(sector_col):
                    if len(sector_group) > 1:
                        sector_mean = sector_group[signal_col].mean()
                        mask = (sector_neutral_data["date"] == date) & (
                            sector_neutral_data[sector_col] == sector
                        )
                        sector_neutral_data.loc[mask, signal_col] -= sector_mean

            results["sector_neutral"] = self.calculate_ic_metrics(
                sector_neutral_data[signal_col], sector_neutral_data[return_col]
            )

        # 3. Beta neutralization (if beta available)
        if "beta" in data.columns:
            beta_neutral_data = baseline_data.copy()
            for date, date_group in beta_neutral_data.groupby("date"):
                if len(date_group) > 1:
                    # Simple beta neutralization
                    beta_mean = date_group["beta"].mean()
                    signal_mean = date_group[signal_col].mean()
                    beta_signal_corr = date_group["beta"].corr(date_group[signal_col])

                    if not np.isnan(beta_signal_corr):
                        mask = beta_neutral_data["date"] == date
                        beta_neutral_data.loc[mask, signal_col] -= beta_signal_corr * (
                            beta_neutral_data.loc[mask, "beta"] - beta_mean
                        )

            results["beta_neutral"] = self.calculate_ic_metrics(
                beta_neutral_data[signal_col], beta_neutral_data[return_col]
            )

        return {
            "step": "neutralization",
            "results": results,
            "best_method": max(results.keys(), key=lambda k: results[k]["ic"]),
        }

    def run_selection_ablation(
        self,
        data: pd.DataFrame,
        signal_col: str = "ta_composite",
        return_col: str = "ret_fwd",
        selection_thresholds: List[float] = [0.10, 0.15, 0.25],
    ) -> Dict[str, Any]:
        """Test different selection thresholds."""
        logger.info("Running selection ablation...")

        results = {}
        baseline_data = data.dropna(subset=[signal_col, return_col])

        for threshold in selection_thresholds:
            selected_data = []

            for date, date_group in baseline_data.groupby("date"):
                if len(date_group) < 10:  # Need minimum stocks
                    continue

                # Select top and bottom threshold%
                n_select = max(1, int(len(date_group) * threshold))

                # Top performers
                top_stocks = date_group.nlargest(n_select, signal_col)
                bottom_stocks = date_group.nsmallest(n_select, signal_col)

                selected_data.append(pd.concat([top_stocks, bottom_stocks]))

            if selected_data:
                combined_data = pd.concat(selected_data, ignore_index=True)
                results[f"top_bottom_{threshold:.0%}"] = self.calculate_ic_metrics(
                    combined_data[signal_col], combined_data[return_col]
                )
                results[f"top_bottom_{threshold:.0%}"]["daily_coverage"] = len(combined_data) / len(
                    baseline_data
                )
            else:
                results[f"top_bottom_{threshold:.0%}"] = {
                    "ic": 0.0,
                    "ir": 0.0,
                    "n_obs": 0,
                    "coverage": 0.0,
                }

        return {
            "step": "selection",
            "results": results,
            "best_threshold": max(results.keys(), key=lambda k: results[k]["ic"]),
        }

    def run_winsorization_ablation(
        self,
        data: pd.DataFrame,
        signal_col: str = "ta_composite",
        return_col: str = "ret_fwd",
        winsor_limits: List[Tuple[float, float]] = [(0.01, 0.99), (0.05, 0.95), (0.0, 1.0)],
    ) -> Dict[str, Any]:
        """Test different winsorization levels."""
        logger.info("Running winsorization ablation...")

        results = {}
        baseline_data = data.dropna(subset=[signal_col, return_col])

        for lower, upper in winsor_limits:
            winsor_data = baseline_data.copy()

            if lower > 0 or upper < 1:
                # Apply winsorization
                signal_lower = winsor_data[signal_col].quantile(lower)
                signal_upper = winsor_data[signal_col].quantile(upper)

                winsor_data[signal_col] = winsor_data[signal_col].clip(signal_lower, signal_upper)

            results[f"winsor_{lower:.0%}_{upper:.0%}"] = self.calculate_ic_metrics(
                winsor_data[signal_col], winsor_data[return_col]
            )

        return {
            "step": "winsorization",
            "results": results,
            "best_limits": max(results.keys(), key=lambda k: results[k]["ic"]),
        }

    def run_complete_ablation(
        self,
        data: pd.DataFrame,
        signal_col: str = "ta_composite",
        return_col: str = "ret_fwd",
        sector_col: str = "sector",
    ) -> Dict[str, Any]:
        """Run complete IC ablation ladder."""
        logger.info("Starting complete IC ablation ladder...")

        ablation_results = {}

        # Step 1: Baseline
        ablation_results["baseline"] = self.run_baseline_ablation(
            data, signal_col, return_col, sector_col
        )

        # Step 2: Neutralization
        ablation_results["neutralization"] = self.run_neutralization_ablation(
            data, signal_col, return_col, sector_col
        )

        # Step 3: Selection
        ablation_results["selection"] = self.run_selection_ablation(data, signal_col, return_col)

        # Step 4: Winsorization
        ablation_results["winsorization"] = self.run_winsorization_ablation(
            data, signal_col, return_col
        )

        # Summary
        ablation_results["summary"] = self._generate_ablation_summary(ablation_results)

        return ablation_results

    def _generate_ablation_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary of ablation results."""
        summary = {"recommendations": [], "best_config": {}, "ic_improvements": {}}

        # Analyze baseline
        baseline = results["baseline"]
        baseline_ic = baseline["global_ic"]["ic"]
        baseline_sector_ic = baseline["sector_ic"]["ic"]

        summary["baseline_ic"] = baseline_ic
        summary["baseline_sector_ic"] = baseline_sector_ic

        # Check if sector-relative IC is better
        if baseline_sector_ic > baseline_ic * 1.1:  # 10% improvement
            summary["recommendations"].append(
                "Use sector-relative ranking (sector IC significantly higher)"
            )

        # Analyze neutralization
        neutralization = results["neutralization"]
        best_neutral_method = neutralization["best_method"]
        best_neutral_ic = neutralization["results"][best_neutral_method]["ic"]

        if best_neutral_ic > baseline_ic * 1.05:  # 5% improvement
            summary["recommendations"].append(f"Use {best_neutral_method} neutralization")
            summary["ic_improvements"]["neutralization"] = best_neutral_ic - baseline_ic

        # Analyze selection
        selection = results["selection"]
        best_selection_threshold = selection["best_threshold"]
        best_selection_ic = selection["results"][best_selection_threshold]["ic"]

        if best_selection_ic > baseline_ic * 1.05:  # 5% improvement
            summary["recommendations"].append(f"Use {best_selection_threshold} selection")
            summary["ic_improvements"]["selection"] = best_selection_ic - baseline_ic

        # Analyze winsorization
        winsorization = results["winsorization"]
        best_winsor_limits = winsorization["best_limits"]
        best_winsor_ic = winsorization["results"][best_winsor_limits]["ic"]

        if best_winsor_ic > baseline_ic * 1.02:  # 2% improvement
            summary["recommendations"].append(f"Use {best_winsor_limits} winsorization")
            summary["ic_improvements"]["winsorization"] = best_winsor_ic - baseline_ic

        # Generate best config
        summary["best_config"] = {
            "neutralization": best_neutral_method,
            "selection": best_selection_threshold,
            "winsorization": best_winsor_limits,
            "use_sector_relative": baseline_sector_ic > baseline_ic * 1.1,
        }

        return summary

    def print_ablation_report(self, results: Dict[str, Any]):
        """Print formatted ablation report."""
        print("\n" + "=" * 80)
        print("IC ABLATION DIAGNOSTICS REPORT")
        print("=" * 80)

        # Baseline results
        baseline = results["baseline"]
        print(f"\nBASELINE (Minimal Filters):")
        print(f"  Global IC: {baseline['global_ic']['ic']:.4f}")
        print(f"  Sector IC: {baseline['sector_ic']['ic']:.4f}")
        print(f"  Daily Coverage: {baseline['daily_coverage']:.1f} stocks/day")
        print(f"  Total Observations: {baseline['total_obs']:,}")

        # Neutralization results
        print(f"\nNEUTRALIZATION TEST:")
        neutralization = results["neutralization"]
        for method, metrics in neutralization["results"].items():
            print(f"  {method}: IC={metrics['ic']:.4f}, IR={metrics['ir']:.2f}")

        # Selection results
        print(f"\nSELECTION TEST:")
        selection = results["selection"]
        for threshold, metrics in selection["results"].items():
            print(f"  {threshold}: IC={metrics['ic']:.4f}, Coverage={metrics['coverage']:.1%}")

        # Winsorization results
        print(f"\nWINSORIZATION TEST:")
        winsorization = results["winsorization"]
        for limits, metrics in winsorization["results"].items():
            print(f"  {limits}: IC={metrics['ic']:.4f}")

        # Summary and recommendations
        summary = results["summary"]
        print(f"\nRECOMMENDATIONS:")
        for rec in summary["recommendations"]:
            print(f"  ✓ {rec}")

        print(f"\nBEST CONFIGURATION:")
        config = summary["best_config"]
        for key, value in config.items():
            print(f"  {key}: {value}")

        print("=" * 80)


def run_ic_ablation_on_backtest_data(backtest_results: Dict[str, Any]) -> Dict[str, Any]:
    """Run IC ablation on backtest results data."""
    try:
        # Extract data from backtest results
        portfolio_data = backtest_results.get("portfolio", pd.DataFrame())
        ta_signals = backtest_results.get("ta_signals", pd.DataFrame())

        if portfolio_data.empty or ta_signals.empty:
            logger.warning("No portfolio or signal data available for IC ablation")
            return {}

        # Check for required columns in ta_signals
        required_cols = ["ta_composite"]
        missing_cols = [col for col in required_cols if col not in ta_signals.columns]
        if missing_cols:
            logger.warning(f"Missing required columns for IC ablation: {missing_cols}")
            return {}

        # Check if ret_fwd is in ta_signals, if not try to get it from portfolio_data
        if "ret_fwd" not in ta_signals.columns:
            if "ret_fwd" in portfolio_data.columns:
                logger.info("Merging ret_fwd from portfolio_data to ta_signals for IC ablation")
                # Merge ret_fwd from portfolio_data
                merge_cols = ["symbol", "date", "ret_fwd"]
                portfolio_subset = portfolio_data[merge_cols].dropna()
                ta_signals = pd.merge(
                    ta_signals, portfolio_subset, on=["symbol", "date"], how="left"
                )
            else:
                logger.warning("ret_fwd not found in either ta_signals or portfolio_data")
                return {}

        # Add sector information if available
        if "sector" not in ta_signals.columns:
            logger.warning("No sector column found, using 'Others' as default")
            ta_signals = ta_signals.copy()
            ta_signals["sector"] = "Others"

        # Run ablation
        diagnostics = ICAblationDiagnostics()
        ablation_results = diagnostics.run_complete_ablation(
            ta_signals, signal_col="ta_composite", return_col="ret_fwd", sector_col="sector"
        )

        # Print report
        diagnostics.print_ablation_report(ablation_results)

        return ablation_results

    except Exception as e:
        logger.error(f"IC ablation failed: {e}")
        return {}
