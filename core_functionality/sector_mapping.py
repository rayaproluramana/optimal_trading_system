#!/usr/bin/env python3
"""
NSE Sector Mapping and Analysis
==============================

Maps universe to NSE sector classifications and provides sector-specific analysis.

Sectors covered:
- IT (Information Technology)
- Banking (Banking & Financial Services)
- Pharma (Pharmaceuticals)
- Auto (Automotive)
- Energy (Oil & Gas, Power)
- FMCG (Fast Moving Consumer Goods)
- Metals (Metals & Mining)
- Realty (Real Estate)
- Telecom (Telecommunications)
- Others (Miscellaneous)
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
import warnings
import re
import os
from .sector_mapping_resolver import build_sector_series, validate_sectors, load_sector_map
from core_functionality.datetime_utils import to_trade_date
from core_functionality.schema_shims import ensure_symbol_date_cols

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)

# Canonicalization patterns for symbol cleaning
CANON_PATTERNS = ((r"\.NS$", ""), (r"\.NSE$", ""), (r"\s+", ""), (r"-EQ$", ""), (r"_EQ$", ""))

# Track unknown symbols to avoid spam logging
_UNKNOWN_SEEN = set()


def canon_symbol(symbol: str) -> str:
    """
    Canonicalize symbol name by removing common suffixes and formatting.

    Args:
        symbol: Raw symbol string

    Returns:
        Canonicalized symbol string
    """
    s = str(symbol).upper()
    for pattern, replacement in CANON_PATTERNS:
        s = re.sub(pattern, replacement, s)
    return s


def warn_unknown(symbol: str) -> None:
    """
    Log unknown symbol warning only once per symbol.

    Args:
        symbol: Unknown symbol
    """
    key = canon_symbol(symbol)
    if key not in _UNKNOWN_SEEN:
        _UNKNOWN_SEEN.add(key)
        logger.warning(f"Unknown symbol: {symbol}, mapping to 'Others'")


def sector_counts_unique(df: pd.DataFrame) -> pd.Series:
    """
    Count unique symbols per sector (not rows).

    Args:
        df: DataFrame with symbol and sector columns (or MultiIndex with symbol level)

    Returns:
        Series with sector counts
    """
    # Handle both MultiIndex and regular DataFrame cases
    if isinstance(df.index, pd.MultiIndex) and "symbol" in df.index.names:
        # For MultiIndex DataFrames, extract symbols from the index
        temp_df = df.reset_index()[["symbol", "sector"]].drop_duplicates()
    else:
        # For regular DataFrames, use the symbol column
        temp_df = df[["symbol", "sector"]].drop_duplicates()
    return temp_df["sector"].value_counts()


class NSESectorMapping:
    """
    NSE Sector Mapping and Analysis System.

    Provides sector classification, IC analysis, and rotation pattern detection
    for Indian equity markets.
    """

    def __init__(self):
        """Initialize NSE sector mapping system."""
        logger.info("NSESectorMapping initialized")

        # Load sector mapping from CSV file
        try:
            csv_path = os.path.join(os.path.dirname(__file__), "..", "configs", "sector_map.csv")
            self.sector_map_df = load_sector_map(csv_path)
            logger.info("Loaded sector mapping from CSV: %d symbols", len(self.sector_map_df))
        except Exception as e:
            logger.warning("Failed to load sector map CSV, using fallback: %s", e)
            self.sector_map_df = None

        # NSE sector classifications based on available symbols from 2019
        self.sector_mapping = {
            # IT Sector
            "TCS": "IT",
            "INFY": "IT",
            "HCLTECH": "IT",
            "TECHM": "IT",
            "WIPRO": "IT",
            "MINDTREE": "IT",
            "LTI": "IT",
            "MPHASIS": "IT",
            "PERSISTENT": "IT",
            "COFORGE": "IT",
            "LTTS": "IT",
            "ZENSAR": "IT",
            "HEXAWARE": "IT",
            # Banking & Financial Services
            "HDFCBANK": "Banking",
            "ICICIBANK": "Banking",
            "KOTAKBANK": "Banking",
            "AXISBANK": "Banking",
            "SBIN": "Banking",
            "INDUSINDBK": "Banking",
            "BANDHANBNK": "Banking",
            "FEDERALBNK": "Banking",
            "RBLBANK": "Banking",
            "BAJFINANCE": "Banking",
            "BAJAJFINSV": "Banking",
            "CHOLAFIN": "Banking",
            "MFSL": "Banking",
            "SBILIFE": "Banking",
            "HDFCLIFE": "Banking",
            "ICICIPRULI": "Banking",
            "LICHSGFIN": "Banking",
            # Pharmaceuticals
            "SUNPHARMA": "Pharma",
            "DRREDDY": "Pharma",
            "CIPLA": "Pharma",
            "DIVISLAB": "Pharma",
            "BIOCON": "Pharma",
            "LUPIN": "Pharma",
            "AUROPHARMA": "Pharma",
            "CADILAHC": "Pharma",
            "GLENMARK": "Pharma",
            "TORNTPHARM": "Pharma",
            "ALKEM": "Pharma",
            "LAXMIMACH": "Pharma",
            # Automotive
            "MARUTI": "Auto",
            "TATAMOTORS": "Auto",
            "M&M": "Auto",
            "BAJAJ-AUTO": "Auto",
            "HEROMOTOCO": "Auto",
            "TVSMOTOR": "Auto",
            "EICHERMOT": "Auto",
            "BOSCHLTD": "Auto",
            "EXIDEIND": "Auto",
            "AMARA": "Auto",
            # Energy (Oil & Gas, Power)
            "RELIANCE": "Energy",
            "ONGC": "Energy",
            "IOC": "Energy",
            "BPCL": "Energy",
            "HINDPETRO": "Energy",
            "GAIL": "Energy",
            "PETRONET": "Energy",
            "NTPC": "Energy",
            "POWERGRID": "Energy",
            "TATAPOWER": "Energy",
            "ADANIPOWER": "Energy",
            "TORNTPOWER": "Energy",
            # FMCG
            "HINDUNILVR": "FMCG",
            "ITC": "FMCG",
            "NESTLEIND": "FMCG",
            "BRITANNIA": "FMCG",
            "DABUR": "FMCG",
            "MARICO": "FMCG",
            "GODREJCP": "FMCG",
            "COLPAL": "FMCG",
            "UBL": "FMCG",
            "RADICO": "FMCG",
            "TATACONSUM": "FMCG",
            # Metals & Mining
            "TATASTEEL": "Metals",
            "JSWSTEEL": "Metals",
            "SAIL": "Metals",
            "HINDALCO": "Metals",
            "VEDL": "Metals",
            "COALINDIA": "Metals",
            "NMDC": "Metals",
            "MOIL": "Metals",
            "JINDALSTEL": "Metals",
            # Real Estate
            "DLF": "Realty",
            "GODREJPROP": "Realty",
            "BRIGADE": "Realty",
            "SOBHA": "Realty",
            "MAHLIFE": "Realty",
            "PURAVANKARA": "Realty",
            # Telecommunications
            "BHARTIARTL": "Telecom",
            "RCOM": "Telecom",
            "TATACOMM": "Telecom",
            "IDEA": "Telecom",
            "RAILTEL": "Telecom",
            # Media & Entertainment
            "ZEEL": "Media",
            "SUNTV": "Media",
            "NETWORK18": "Media",
            "TVTODAY": "Media",
            "DISHTV": "Media",
            # Cement & Construction Materials
            "ULTRACEMCO": "Cement",
            "SHREECEM": "Cement",
            "GRASIM": "Cement",
            "AMBUJACEM": "Cement",
            "RAMCOCEM": "Cement",
            "HEIDELBERG": "Cement",
            "BERGEPAINT": "Cement",
            "ASIANPAINT": "Cement",
            "KANSAINER": "Cement",
            "AKZOINDIA": "Cement",
            "INDIGOPNTS": "Cement",
            "NIPPON": "Cement",
            # Default for unknown symbols
            "DEFAULT": "Others",
        }

        # Sector-specific enhancements mapping
        self.sector_enhancements = {
            "Banking": {
                "indicators": [
                    "interest_rate_momentum",
                    "credit_spreads",
                    "nifty_bank_relative_strength",
                ],
                "description": "Interest rate momentum, credit spreads, Nifty Bank relative strength",
            },
            "IT": {
                "indicators": [
                    "usd_inr_momentum",
                    "us_market_correlation",
                    "global_it_relative_strength",
                ],
                "description": "USD/INR momentum, US market correlation, global IT relative strength",
            },
            "Pharma": {
                "indicators": ["fda_approval_patterns", "export_momentum", "regulatory_sentiment"],
                "description": "FDA approval patterns, export momentum, regulatory sentiment",
            },
            "Auto": {
                "indicators": [
                    "seasonal_patterns",
                    "commodity_momentum",
                    "rural_demand_indicators",
                ],
                "description": "Seasonal patterns, commodity momentum, rural demand indicators",
            },
            "Energy": {
                "indicators": ["crude_correlation", "refining_margins", "policy_momentum"],
                "description": "Crude correlation, refining margins, policy momentum",
            },
            "FMCG": {
                "indicators": ["rural_urban_demand", "inflation_correlation", "monsoon_patterns"],
                "description": "Rural-urban demand, inflation correlation, monsoon patterns",
            },
            "Cement": {
                "indicators": ["infrastructure_spending", "housing_demand", "commodity_prices"],
                "description": "Infrastructure spending, housing demand, commodity price correlation",
            },
        }

        # Initialize sector performance tracking
        self.sector_performance = {}
        self.sector_ic_history = {}

    # --- calendar/tz normalizers ---
    @staticmethod
    def _norm_trade_date(
        df: pd.DataFrame, symbol_col: str = "symbol", date_col: str = "date"
    ) -> pd.DataFrame:
        """Return df with tz-naive trade-date (Asia/Kolkata midnight) in 'date', symbol as str."""
        if df is None or len(df) == 0:
            return df
        
        # Debug logging before processing
        logger.info(f"DEBUG _norm_trade_date: Input df shape: {df.shape}")
        logger.info(f"DEBUG _norm_trade_date: Input index type: {type(df.index)}")
        logger.info(f"DEBUG _norm_trade_date: Input index names: {df.index.names}")
        logger.info(f"DEBUG _norm_trade_date: Input columns: {list(df.columns)}")
        
        if date_col not in df.columns and isinstance(df.index, pd.DatetimeIndex):
            df = df.reset_index().rename(columns={"index": date_col})
        if date_col in df.columns:
            df = df.copy()
            logger.info(f"DEBUG _norm_trade_date: Before to_trade_date - date column dtype: {df[date_col].dtype}")
            logger.info(f"DEBUG _norm_trade_date: Before to_trade_date - date column sample: {df[date_col].head(3).tolist()}")
            df[date_col] = to_trade_date(df[date_col])
            logger.info(f"DEBUG _norm_trade_date: After to_trade_date - date column dtype: {df[date_col].dtype}")
            logger.info(f"DEBUG _norm_trade_date: After to_trade_date - date column sample: {df[date_col].head(3).tolist()}")
        if symbol_col in df.columns:
            df[symbol_col] = df[symbol_col].astype(str)
        
        # Debug logging after processing
        logger.info(f"DEBUG _norm_trade_date: Output df shape: {df.shape}")
        logger.info(f"DEBUG _norm_trade_date: Output index type: {type(df.index)}")
        logger.info(f"DEBUG _norm_trade_date: Output index names: {df.index.names}")
        logger.info(f"DEBUG _norm_trade_date: Output columns: {list(df.columns)}")
        
        return df

    @staticmethod
    def _prep(df: pd.DataFrame) -> pd.DataFrame:
        """Schema → trade-date normalization in one shot."""
        logger.info(f"DEBUG _prep: Input df shape: {df.shape}")
        logger.info(f"DEBUG _prep: Input index type: {type(df.index)}")
        logger.info(f"DEBUG _prep: Input index names: {df.index.names}")
        logger.info(f"DEBUG _prep: Input columns: {list(df.columns)}")
        
        # Check if date is in index before ensure_symbol_date_cols
        if isinstance(df.index, pd.MultiIndex) and "date" in df.index.names:
            date_level = df.index.get_level_values("date")
            logger.info(f"DEBUG _prep: Before ensure_symbol_date_cols - date index dtype: {date_level.dtype}")
            logger.info(f"DEBUG _prep: Before ensure_symbol_date_cols - date index sample: {date_level[:3].tolist()}")
        
        df_after_ensure = ensure_symbol_date_cols(df)
        
        logger.info(f"DEBUG _prep: After ensure_symbol_date_cols - df shape: {df_after_ensure.shape}")
        logger.info(f"DEBUG _prep: After ensure_symbol_date_cols - index type: {type(df_after_ensure.index)}")
        logger.info(f"DEBUG _prep: After ensure_symbol_date_cols - index names: {df_after_ensure.index.names}")
        logger.info(f"DEBUG _prep: After ensure_symbol_date_cols - columns: {list(df_after_ensure.columns)}")
        
        if "date" in df_after_ensure.columns:
            logger.info(f"DEBUG _prep: After ensure_symbol_date_cols - date column dtype: {df_after_ensure['date'].dtype}")
            logger.info(f"DEBUG _prep: After ensure_symbol_date_cols - date column sample: {df_after_ensure['date'].head(3).tolist()}")
        
        return NSESectorMapping._norm_trade_date(df_after_ensure)

    def map_symbol_to_sector(self, symbol: str) -> str:
        """
        Map a symbol to its NSE sector classification.

        Args:
            symbol: Stock symbol

        Returns:
            Sector classification
        """
        # Use resolver if CSV is available
        if self.sector_map_df is not None:
            try:
                sector_series = build_sector_series([symbol], self.sector_map_df)
                return sector_series.iloc[0]
            except Exception as e:
                logger.warning("Resolver failed for %s, using fallback: %s", symbol, e)

        # Fallback to original method
        clean_symbol = canon_symbol(symbol)
        if clean_symbol in self.sector_mapping:
            return self.sector_mapping[clean_symbol]
        else:
            warn_unknown(symbol)
            return "Others"

    def get_sector_mapping(self, symbols: list = None) -> dict:
        """
        Get sector mapping dictionary for given symbols or all symbols.

        Args:
            symbols: Optional list of symbols to map. If None, returns all mappings.

        Returns:
            Dictionary mapping symbols to sectors
        """
        # Use resolver for bulk operations if CSV is available
        if self.sector_map_df is not None and symbols is not None:
            try:
                sector_series = build_sector_series(symbols, self.sector_map_df)
                validate_sectors(sector_series)
                return sector_series.to_dict()
            except Exception as e:
                logger.warning("Bulk resolver failed, using individual mapping: %s", e)

        # Fallback to individual mapping
        if symbols is None:
            return self.sector_mapping.copy()

        result = {}
        for symbol in symbols:
            result[symbol] = self.map_symbol_to_sector(symbol)

        return result

    def map_dataframe_to_sectors(
        self, df: pd.DataFrame, symbol_col: str = "symbol"
    ) -> pd.DataFrame:
        """
        Map a DataFrame with symbols to sectors.

        Args:
            df: DataFrame with symbols
            symbol_col: Name of the symbol column (ignored if DataFrame has MultiIndex)

        Returns:
            DataFrame with added sector column
        """
        # Normalize input to prevent tz drift
        df = self._prep(df)
        df_mapped = df.copy()

        # Handle both MultiIndex and regular DataFrame cases
        if isinstance(df_mapped.index, pd.MultiIndex) and "symbol" in df_mapped.index.names:
            # For MultiIndex DataFrames, extract symbols from the index
            symbols = df_mapped.index.get_level_values("symbol").unique()
            sector_mapping = self.get_sector_mapping(symbols)
            df_mapped["sector"] = df_mapped.index.get_level_values("symbol").map(sector_mapping)
        else:
            # For regular DataFrames, normalize schema first
            try:
                from core_functionality.schema_normalizer import normalize_diagnostic_input

                df_mapped = normalize_diagnostic_input(df_mapped, value_name="value")
            except Exception as e:
                logger.warning(f"Schema normalization in sector mapping skipped: {e}")

            # Use the symbol column
            df_mapped["sector"] = df_mapped[symbol_col].apply(self.map_symbol_to_sector)

        # Log sector distribution (unique symbols, not rows) with robust schema handling
        try:
            sector_counts = sector_counts_unique(df_mapped)
            logger.info(f"Sector distribution (unique symbols): {sector_counts.to_dict()}")
        except Exception as e:
            logger.warning(f"Sector distribution logging failed: {e}")

        return df_mapped

    def calculate_sector_ic(
        self, signals_df: pd.DataFrame, returns_df: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Calculate Information Coefficient by sector for existing signals.

        Args:
            signals_df: DataFrame with signals and sectors
            returns_df: DataFrame with returns

        Returns:
            Dictionary with sector-wise IC analysis
        """
        logger.info("Calculating sector-wise Information Coefficient...")

        # Normalize inputs to prevent tz drift
        signals_df = self._prep(signals_df)
        returns_df = self._prep(returns_df)

        # Merge signals with returns
        merged = signals_df.merge(returns_df, on=["symbol", "date"], how="inner")

        if merged.empty:
            logger.warning("No overlapping data for sector IC calculation")
            return {"error": "No overlapping data"}

        # Get signal columns (exclude metadata columns)
        signal_cols = [
            col
            for col in signals_df.columns
            if col not in ["symbol", "date", "sector", "close", "returns"]
        ]

        sector_ic_results = {}

        for sector in merged["sector"].unique():
            sector_data = merged[merged["sector"] == sector].copy()

            if len(sector_data) < 20:  # Need sufficient data
                logger.warning(
                    f"Insufficient data for sector {sector}: {len(sector_data)} observations"
                )
                continue

            sector_ics = {}

            for signal in signal_cols:
                if signal in sector_data.columns:
                    # Calculate IC for this signal in this sector
                    ic = sector_data[signal].corr(sector_data["returns"], method="spearman")

                    if not pd.isna(ic):
                        sector_ics[signal] = {
                            "ic": float(ic),
                            "observations": len(sector_data),
                            "symbols": sector_data["symbol"].nunique(),
                        }

            if sector_ics:
                sector_ic_results[sector] = {
                    "signals": sector_ics,
                    "best_signal": max(sector_ics.keys(), key=lambda x: abs(sector_ics[x]["ic"])),
                    "avg_ic": np.mean([s["ic"] for s in sector_ics.values()]),
                    "total_observations": len(sector_data),
                    "unique_symbols": sector_data["symbol"].nunique(),
                }

        # Store for historical tracking
        self.sector_ic_history = sector_ic_results

        logger.info(f"Sector IC calculated for {len(sector_ic_results)} sectors")
        return sector_ic_results

    def analyze_sector_rotation_patterns(self, sector_returns: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze Indian market sector rotation patterns.

        Args:
            sector_returns: DataFrame with sector returns over time

        Returns:
            Dictionary with rotation pattern analysis
        """
        logger.info("Analyzing sector rotation patterns...")

        # Normalize input to prevent tz drift
        sector_returns = self._prep(sector_returns)

        if sector_returns.empty:
            logger.warning("No sector returns data for rotation analysis")
            return {"error": "No sector returns data"}

        # Calculate sector performance metrics
        sector_performance = {}

        for sector in sector_returns.columns:
            if sector in ["date", "symbol"]:
                continue

            returns = sector_returns[sector].dropna()

            if len(returns) < 20:
                continue

            sector_performance[sector] = {
                "total_return": float(returns.sum()),
                "volatility": float(returns.std()),
                "sharpe_ratio": float(returns.mean() / returns.std() * np.sqrt(252))
                if returns.std() > 0
                else 0,
                "max_drawdown": float(self._calculate_max_drawdown(returns)),
                "win_rate": float((returns > 0).mean()),
                "observations": len(returns),
            }

        # Calculate sector correlations
        sector_corr_matrix = sector_returns.corr()

        # Identify rotation patterns
        rotation_patterns = self._identify_rotation_patterns(sector_performance, sector_corr_matrix)

        # Store for tracking
        self.sector_performance = sector_performance

        results = {
            "sector_performance": sector_performance,
            "correlation_matrix": sector_corr_matrix.to_dict(),
            "rotation_patterns": rotation_patterns,
            "analysis_period": {
                "start_date": sector_returns.index.min(),
                "end_date": sector_returns.index.max(),
                "total_days": len(sector_returns),
            },
        }

        logger.info("Sector rotation pattern analysis completed")
        return results

    def _calculate_max_drawdown(self, returns: pd.Series) -> float:
        """Calculate maximum drawdown from returns series."""
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.expanding().max()
        drawdown = (cumulative - running_max) / running_max
        return drawdown.min()

    def _identify_rotation_patterns(
        self, sector_performance: Dict, corr_matrix: pd.DataFrame
    ) -> Dict[str, Any]:
        """Identify sector rotation patterns from performance and correlation data."""
        patterns = {
            "high_performing_sectors": [],
            "low_performing_sectors": [],
            "high_volatility_sectors": [],
            "low_correlation_pairs": [],
            "rotation_insights": [],
        }

        # Identify high/low performing sectors
        sharpe_ratios = {
            sector: perf["sharpe_ratio"] for sector, perf in sector_performance.items()
        }
        sorted_sharpe = sorted(sharpe_ratios.items(), key=lambda x: x[1], reverse=True)

        patterns["high_performing_sectors"] = [sector for sector, _ in sorted_sharpe[:3]]
        patterns["low_performing_sectors"] = [sector for sector, _ in sorted_sharpe[-3:]]

        # Identify high volatility sectors
        volatilities = {sector: perf["volatility"] for sector, perf in sector_performance.items()}
        sorted_vol = sorted(volatilities.items(), key=lambda x: x[1], reverse=True)
        patterns["high_volatility_sectors"] = [sector for sector, _ in sorted_vol[:3]]

        # Identify low correlation pairs
        low_corr_pairs = []
        for i, sector1 in enumerate(corr_matrix.columns):
            for j, sector2 in enumerate(corr_matrix.columns):
                if i < j and sector1 != sector2:
                    corr_val = corr_matrix.loc[sector1, sector2]
                    if abs(corr_val) < 0.3:  # Low correlation threshold
                        low_corr_pairs.append((sector1, sector2, corr_val))

        patterns["low_correlation_pairs"] = low_corr_pairs

        # Generate rotation insights
        patterns["rotation_insights"] = self._generate_rotation_insights(
            patterns, sector_performance
        )

        return patterns

    def _generate_rotation_insights(self, patterns: Dict, sector_performance: Dict) -> List[str]:
        """Generate insights about sector rotation patterns."""
        insights = []

        # Performance insights
        if patterns["high_performing_sectors"]:
            insights.append(
                f"Top performing sectors: {', '.join(patterns['high_performing_sectors'])}"
            )

        if patterns["low_performing_sectors"]:
            insights.append(
                f"Underperforming sectors: {', '.join(patterns['low_performing_sectors'])}"
            )

        # Volatility insights
        if patterns["high_volatility_sectors"]:
            insights.append(
                f"High volatility sectors: {', '.join(patterns['high_volatility_sectors'])}"
            )

        # Correlation insights
        if patterns["low_correlation_pairs"]:
            insights.append(
                f"Low correlation pairs found: {len(patterns['low_correlation_pairs'])}"
            )

        # Risk-return insights
        risk_return_analysis = []
        for sector, perf in sector_performance.items():
            if perf["sharpe_ratio"] > 1.0:
                risk_return_analysis.append(f"{sector} (Sharpe: {perf['sharpe_ratio']:.2f})")

        if risk_return_analysis:
            insights.append(f"High risk-adjusted return sectors: {', '.join(risk_return_analysis)}")

        return insights

    def get_sector_enhancements(self, sector: str) -> Dict[str, Any]:
        """
        Get sector-specific enhancement indicators.

        Args:
            sector: Sector name

        Returns:
            Dictionary with sector enhancements
        """
        return self.sector_enhancements.get(
            sector, {"indicators": [], "description": "No specific enhancements available"}
        )

    def generate_sector_report(self, sector_ic_results: Dict, rotation_analysis: Dict) -> str:
        """
        Generate a comprehensive sector analysis report.

        Args:
            sector_ic_results: Results from calculate_sector_ic
            rotation_analysis: Results from analyze_sector_rotation_patterns

        Returns:
            Formatted report string
        """
        report = []
        report.append("=" * 80)
        report.append("NSE SECTOR ANALYSIS REPORT")
        report.append("=" * 80)

        # Sector IC Analysis
        report.append("\nSECTOR-WISE INFORMATION COEFFICIENT ANALYSIS")
        report.append("-" * 50)

        if "error" not in sector_ic_results:
            for sector, data in sector_ic_results.items():
                report.append(f"\n{sector} Sector:")
                report.append(
                    f"  Best Signal: {data['best_signal']} (IC: {data['signals'][data['best_signal']]['ic']:.4f})"
                )
                report.append(f"  Average IC: {data['avg_ic']:.4f}")
                report.append(f"  Observations: {data['total_observations']}")
                report.append(f"  Unique Symbols: {data['unique_symbols']}")

                # Top 3 signals for this sector
                sorted_signals = sorted(
                    data["signals"].items(), key=lambda x: abs(x[1]["ic"]), reverse=True
                )
                report.append(f"  Top Signals:")
                for signal, metrics in sorted_signals[:3]:
                    report.append(
                        f"    {signal}: IC={metrics['ic']:.4f}, Obs={metrics['observations']}"
                    )
        else:
            report.append(f"Error in sector IC analysis: {sector_ic_results['error']}")

        # Sector Rotation Analysis
        report.append("\n\nSECTOR ROTATION PATTERN ANALYSIS")
        report.append("-" * 50)

        if "error" not in rotation_analysis:
            # Performance summary
            report.append("\nSector Performance Summary:")
            for sector, perf in rotation_analysis["sector_performance"].items():
                report.append(
                    f"  {sector}: Return={perf['total_return']:.2%}, "
                    f"Vol={perf['volatility']:.2%}, Sharpe={perf['sharpe_ratio']:.2f}"
                )

            # Rotation patterns
            patterns = rotation_analysis["rotation_patterns"]
            report.append(f"\nRotation Patterns:")
            report.append(f"  High Performing: {', '.join(patterns['high_performing_sectors'])}")
            report.append(f"  Low Performing: {', '.join(patterns['low_performing_sectors'])}")
            report.append(f"  High Volatility: {', '.join(patterns['high_volatility_sectors'])}")

            # Insights
            report.append(f"\nKey Insights:")
            for insight in patterns["rotation_insights"]:
                report.append(f"  • {insight}")
        else:
            report.append(f"Error in rotation analysis: {rotation_analysis['error']}")

        report.append("\n" + "=" * 80)
        return "\n".join(report)


def main():
    """Test the sector mapping system."""
    # Create sample data
    symbols = ["TCS", "INFY", "HDFCBANK", "ICICIBANK", "RELIANCE", "MARUTI", "SUNPHARMA"]
    dates = pd.date_range("2024-01-01", "2024-12-31", freq="D")

    # Create sample signals DataFrame
    signals_data = []
    for date in dates:
        for symbol in symbols:
            signals_data.append(
                {
                    "symbol": symbol,
                    "date": date,
                    "rsi_signal": np.random.normal(0, 1),
                    "momentum_signal": np.random.normal(0, 1),
                    "volatility_signal": np.random.normal(0, 1),
                }
            )

    signals_df = pd.DataFrame(signals_data)

    # Create sample returns DataFrame
    returns_data = []
    for date in dates:
        for symbol in symbols:
            returns_data.append(
                {"symbol": symbol, "date": date, "returns": np.random.normal(0.001, 0.02)}
            )

    returns_df = pd.DataFrame(returns_data)

    # Initialize sector mapping
    sector_mapper = NSESectorMapping()

    # Map symbols to sectors
    signals_mapped = sector_mapper.map_dataframe_to_sectors(signals_df)

    # Calculate sector IC
    sector_ic_results = sector_mapper.calculate_sector_ic(signals_mapped, returns_df)

    # Create sector returns for rotation analysis
    sector_returns = (
        signals_mapped.groupby(["date", "sector"])["rsi_signal"].mean().unstack(fill_value=0)
    )

    # Analyze rotation patterns
    rotation_analysis = sector_mapper.analyze_sector_rotation_patterns(sector_returns)

    # Generate report
    report = sector_mapper.generate_sector_report(sector_ic_results, rotation_analysis)
    print(report)


if __name__ == "__main__":
    main()
