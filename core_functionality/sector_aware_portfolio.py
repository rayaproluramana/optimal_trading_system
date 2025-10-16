"""
Sector-Aware Portfolio Construction and Reporting
=================================================

This module provides sector-aware portfolio construction with proper sizing,
caps, and comprehensive reporting for sector exposures and performance.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional
from collections import Counter
from pathlib import Path
import yaml

logger = logging.getLogger(__name__)


class SectorAwarePortfolio:
    """
    Sector-aware portfolio construction with caps and monitoring.
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize sector-aware portfolio constructor.

        Args:
            config_path: Path to sector overlay config
        """
        self.config = self._load_config(config_path)
        self.sector_lookup = {}
        self.sector_caps = {}
        self.sector_exposures = {}

    def _load_config(self, config_path: Optional[str]) -> Dict:
        """Load sector-aware configuration."""
        if config_path and Path(config_path).exists():
            with open(config_path, "r") as f:
                return yaml.safe_load(f)
        else:
            # Default configuration
            return {
                "portfolio": {
                    "max_per_sector": 2,
                    "cap_by_sector": {"default": 0.35, "Others": 0.20, "Unmapped": 0.00},
                    "corr_exclusion": 0.85,
                    "top_k": 16,
                },
                "regime_routing": {
                    "weak_regime_size_mult": 0.70,
                    "sector_weak_size_mult": {"Others": 0.60, "Unmapped": 0.00},
                },
            }

    def load_universe_and_sectors(
        self, universe_path: str, sector_map_path: str
    ) -> Tuple[List[str], Dict[str, str]]:
        """
        Load universe and build sector lookup.

        Args:
            universe_path: Path to universe file
            sector_map_path: Path to sector mapping file

        Returns:
            Tuple of (universe_symbols, sector_lookup)
        """
        from .sector_aware_loaders import load_universe, load_sector_map, build_sector_lookup

        # Load data
        universe = load_universe(universe_path)
        sector_df = load_sector_map(sector_map_path)

        # Build lookup
        sector_lookup, missing = build_sector_lookup(universe, sector_df)

        self.sector_lookup = sector_lookup

        logger.info(f"Loaded universe: {len(universe)} symbols")
        logger.info(f"Sector coverage: {len(universe) - len(missing)}/{len(universe)} mapped")

        return universe, sector_lookup

    def calculate_sector_caps(self, symbols: List[str]) -> Dict[str, float]:
        """
        Calculate sector caps for given symbols.

        Args:
            symbols: List of symbols

        Returns:
            Dictionary of sector caps
        """
        cap_config = self.config["portfolio"]["cap_by_sector"]
        default_cap = cap_config["default"]

        # Count symbols per sector
        sector_counts = Counter(self.sector_lookup.get(symbol, "Others") for symbol in symbols)

        # Calculate caps
        sector_caps = {}
        for sector, count in sector_counts.items():
            cap = cap_config.get(sector, default_cap)
            sector_caps[sector] = cap

            logger.debug(f"Sector {sector}: {count} symbols, cap={cap:.2%}")

        self.sector_caps = sector_caps
        return sector_caps

    def apply_sector_caps(self, portfolio_df: pd.DataFrame) -> pd.DataFrame:
        """
        Apply sector caps to portfolio weights.

        Args:
            portfolio_df: Portfolio DataFrame with weights

        Returns:
            Portfolio DataFrame with sector caps applied
        """
        result_df = portfolio_df.copy()

        # Ensure we have required columns
        if "symbol" not in result_df.columns:
            logger.error("Portfolio DataFrame missing 'symbol' column")
            return result_df

        if "weight" not in result_df.columns:
            logger.error("Portfolio DataFrame missing 'weight' column")
            return result_df

        # Add sector column
        result_df["sector"] = result_df["symbol"].map(self.sector_lookup)

        # Apply sector caps
        for sector in result_df["sector"].unique():
            cap = self.sector_caps.get(sector, self.config["portfolio"]["cap_by_sector"]["default"])
            sector_mask = result_df["sector"] == sector

            sector_weights = result_df.loc[sector_mask, "weight"]
            total_weight = sector_weights.abs().sum()

            if total_weight > cap:
                # Scale down weights to meet cap
                scale_factor = cap / total_weight
                result_df.loc[sector_mask, "weight"] *= scale_factor

                logger.info(
                    f"Applied sector cap {cap:.2%} to {sector}: scaled by {scale_factor:.3f}"
                )

        return result_df

    def calculate_sector_exposures(self, portfolio_df: pd.DataFrame) -> Dict[str, float]:
        """
        Calculate current sector exposures.

        Args:
            portfolio_df: Portfolio DataFrame with weights

        Returns:
            Dictionary of sector exposures
        """
        if "sector" not in portfolio_df.columns:
            portfolio_df["sector"] = portfolio_df["symbol"].map(self.sector_lookup)

        sector_exposures = {}
        for sector in portfolio_df["sector"].unique():
            sector_mask = portfolio_df["sector"] == sector
            exposure = portfolio_df.loc[sector_mask, "weight"].abs().sum()
            sector_exposures[sector] = exposure

        self.sector_exposures = sector_exposures
        return sector_exposures

    def generate_sector_report(self, portfolio_df: pd.DataFrame) -> str:
        """
        Generate comprehensive sector exposure report.

        Args:
            portfolio_df: Portfolio DataFrame with weights

        Returns:
            Formatted sector report string
        """
        exposures = self.calculate_sector_exposures(portfolio_df)

        report = []
        report.append("\n" + "=" * 60)
        report.append("SECTOR EXPOSURE REPORT")
        report.append("=" * 60)

        # Sort sectors by exposure
        sorted_sectors = sorted(exposures.items(), key=lambda x: x[1], reverse=True)

        total_exposure = sum(exposures.values())
        report.append(f"Total gross exposure: {total_exposure:.2%}")
        report.append(f"Number of sectors: {len(exposures)}")
        report.append("")

        report.append("Sector exposures:")
        for sector, exposure in sorted_sectors:
            cap = self.sector_caps.get(sector, self.config["portfolio"]["cap_by_sector"]["default"])
            cap_status = "[OK]" if exposure <= cap + 1e-6 else "[VIOLATION]"
            report.append(f"  {sector:<20}: {exposure:>6.2%} (cap: {cap:>6.2%}) {cap_status}")

        # Check for violations
        violations = [
            (
                sector,
                exposure,
                self.sector_caps.get(sector, self.config["portfolio"]["cap_by_sector"]["default"]),
            )
            for sector, exposure in exposures.items()
            if exposure
            > self.sector_caps.get(sector, self.config["portfolio"]["cap_by_sector"]["default"])
            + 1e-6
        ]

        if violations:
            report.append("")
            report.append("[WARNING] SECTOR CAP VIOLATIONS:")
            for sector, exposure, cap in violations:
                report.append(f"  {sector}: {exposure:.2%} > {cap:.2%}")
        else:
            report.append("")
            report.append("[SUCCESS] All sector caps satisfied")

        report.append("=" * 60)

        return "\n".join(report)

    def apply_regime_sizing_bias(
        self, portfolio_df: pd.DataFrame, regime_weak: bool = False
    ) -> pd.DataFrame:
        """
        Apply regime-aware sizing bias to portfolio weights.

        Args:
            portfolio_df: Portfolio DataFrame with weights
            regime_weak: Whether regime is weak

        Returns:
            Portfolio DataFrame with regime sizing applied
        """
        result_df = portfolio_df.copy()

        if not regime_weak:
            return result_df

        # Apply regime sizing multipliers
        regime_config = self.config["regime_routing"]
        weak_mult = regime_config["weak_regime_size_mult"]
        sector_weak_mults = regime_config["sector_weak_size_mult"]

        # Add sector column if not present
        if "sector" not in result_df.columns:
            result_df["sector"] = result_df["symbol"].map(self.sector_lookup)

        # Apply sector-specific weak regime multipliers
        for sector in result_df["sector"].unique():
            sector_mask = result_df["sector"] == sector
            sector_mult = sector_weak_mults.get(sector, weak_mult)

            if sector_mult != 1.0:
                result_df.loc[sector_mask, "weight"] *= sector_mult
                logger.debug(f"Applied weak regime multiplier {sector_mult:.2f} to {sector}")

        return result_df


def create_sector_aware_portfolio(
    universe_path: str, sector_map_path: str, config_path: Optional[str] = None
) -> SectorAwarePortfolio:
    """
    Factory function to create sector-aware portfolio constructor.

    Args:
        universe_path: Path to universe file
        sector_map_path: Path to sector mapping file
        config_path: Path to sector overlay config

    Returns:
        Configured SectorAwarePortfolio instance
    """
    portfolio = SectorAwarePortfolio(config_path)
    portfolio.load_universe_and_sectors(universe_path, sector_map_path)
    return portfolio


# Example usage
if __name__ == "__main__":
    # Test sector-aware portfolio construction
    try:
        portfolio = create_sector_aware_portfolio(
            "configs/universe_nse_100.txt", "configs/sector_map.csv", "configs/sector_overlay.yaml"
        )

        # Create sample portfolio
        sample_symbols = ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "BHARTIARTL.NS"]
        sample_df = pd.DataFrame(
            {"symbol": sample_symbols, "weight": [0.15, 0.12, 0.10, 0.08, 0.05]}
        )

        # Calculate caps
        portfolio.calculate_sector_caps(sample_symbols)

        # Apply caps
        capped_df = portfolio.apply_sector_caps(sample_df)

        # Generate report
        report = portfolio.generate_sector_report(capped_df)
        print(report)

        print("\n✅ Sector-aware portfolio construction working correctly!")

    except Exception as e:
        print(f"❌ Error testing sector-aware portfolio: {e}")
        raise
