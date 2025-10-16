#!/usr/bin/env python3
"""
Configurable Backtest Configuration System
========================================

Provides flexible configuration for backtest dates, ranges, and parameters.
Allows easy customization of backtest periods and evaluation windows.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field
import yaml
from pathlib import Path
import warnings

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


@dataclass
class BacktestDateConfig:
    """Configuration for backtest dates and ranges."""

    # Date configuration
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    eval_start_date: Optional[datetime] = None
    eval_end_date: Optional[datetime] = None

    # Range configuration (alternative to specific dates)
    data_period_days: Optional[int] = None  # Total data period in days
    eval_period_days: Optional[int] = None  # Evaluation period in days
    warmup_period_days: Optional[int] = None  # Warmup period in days

    # Relative date configuration
    relative_to: str = "now"  # "now", "specific_date"
    relative_date: Optional[datetime] = None

    # Auto-calculation flags
    auto_calculate_eval: bool = True  # Auto-calculate eval period
    ensure_historical_data: bool = False  # Don't force historical data - use config dates
    historical_start_date: datetime = field(
        default_factory=lambda: datetime(2023, 1, 1, tzinfo=timezone.utc)  # Updated to 2023
    )


@dataclass
class BacktestUniverseConfig:
    """Configuration for backtest universe."""

    # Universe type
    universe_type: str = "large_cap"  # "large_cap", "mid_cap", "small_cap", "all", "custom"
    custom_symbols: Optional[List[str]] = None
    max_symbols: Optional[int] = None
    file: Optional[str] = None  # Path to universe file
    fallback: Optional[List[str]] = None  # Fallback symbols if file fails

    # Sector filters
    sectors: Optional[List[str]] = None  # Filter by specific sectors
    exclude_sectors: Optional[List[str]] = None  # Exclude specific sectors

    # Market cap filters
    min_market_cap: Optional[float] = None
    max_market_cap: Optional[float] = None


@dataclass
class BacktestParameterConfig:
    """Configuration for backtest parameters."""

    # Risk management
    target_volatility: float = 0.0007  # Daily volatility target
    enable_vol_targeting: bool = True
    bps_cost: float = 5.0  # Transaction cost in bps

    # Portfolio construction
    max_positions: Optional[int] = None
    per_name_cap: float = 0.05  # 5% per name cap
    cluster_cap: float = 0.35  # 35% cluster cap

    # Signal parameters
    signal_stability_threshold: float = 0.9
    min_ic_threshold: float = 0.01

    # Pattern detection
    enable_high_priority_patterns: bool = True
    enable_sector_analysis: bool = True


@dataclass
class BacktestConfig:
    """Complete backtest configuration."""

    # Configuration sections
    dates: BacktestDateConfig = field(default_factory=BacktestDateConfig)
    universe: BacktestUniverseConfig = field(default_factory=BacktestUniverseConfig)
    parameters: BacktestParameterConfig = field(default_factory=BacktestParameterConfig)

    # Metadata
    config_name: str = "default"
    description: str = "Default backtest configuration"
    created_at: datetime = field(default_factory=datetime.now)

    def validate(self) -> bool:
        """Validate the configuration."""
        try:
            # Validate dates
            if self.dates.start_date and self.dates.end_date:
                if self.dates.start_date >= self.dates.end_date:
                    logger.error("Start date must be before end date")
                    return False

            # Validate universe
            if self.universe.universe_type == "custom" and not self.universe.custom_symbols:
                logger.error("Custom universe requires custom_symbols")
                return False

            # Validate max_symbols
            if self.universe.max_symbols is not None and self.universe.max_symbols <= 0:
                logger.error("max_symbols must be positive")
                return False

            # Validate parameters
            if (
                self.parameters.target_volatility is not None
                and self.parameters.target_volatility <= 0
            ):
                logger.error("Target volatility must be positive")
                return False

            if self.parameters.bps_cost is not None and self.parameters.bps_cost < 0:
                logger.error("Transaction cost cannot be negative")
                return False

            logger.info("Configuration validation passed")
            return True

        except Exception as e:
            logger.error(f"Configuration validation failed: {e}")
            return False

    def calculate_dates(self) -> Dict[str, datetime]:
        """
        Calculate actual dates based on configuration.

        Returns:
            Dictionary with calculated dates
        """
        try:
            # Debug: Log the dates from YAML
            logger.info(f"YAML dates - start: {self.dates.start_date}, end: {self.dates.end_date}")

            # Determine reference date
            if self.dates.relative_to == "now":
                reference_date = datetime.now(timezone.utc)
            elif self.dates.relative_to == "specific_date" and self.dates.relative_date:
                reference_date = self.dates.relative_date
            else:
                reference_date = datetime.now(timezone.utc)

            # Calculate dates - prioritize YAML dates over calculated dates
            if self.dates.end_date:
                end_date = self.dates.end_date
            else:
                end_date = reference_date

            if self.dates.start_date:
                start_date = self.dates.start_date
            elif self.dates.data_period_days:
                start_date = end_date - timedelta(days=self.dates.data_period_days)
            else:
                # Default to 6 months
                start_date = end_date - timedelta(days=180)

            # Ensure historical data availability
            if self.dates.ensure_historical_data:
                start_date = min(start_date, self.dates.historical_start_date)

            # Calculate evaluation period
            if self.dates.eval_end_date:
                eval_end_date = self.dates.eval_end_date
            else:
                eval_end_date = end_date

            if self.dates.eval_start_date:
                eval_start_date = self.dates.eval_start_date
            elif self.dates.eval_period_days:
                eval_start_date = eval_end_date - timedelta(days=self.dates.eval_period_days)
            elif self.dates.auto_calculate_eval:
                # Default to last 3 months
                eval_start_date = end_date - timedelta(days=90)
            else:
                eval_start_date = start_date

            # Ensure eval period is within data period
            eval_start_date = max(eval_start_date, start_date)

            calculated_dates = {
                "start_date": start_date,
                "end_date": end_date,
                "eval_start_date": eval_start_date,
                "eval_end_date": eval_end_date,
                "data_period_days": (end_date - start_date).days,
                "eval_period_days": (eval_end_date - eval_start_date).days,
            }

            logger.info(f"Calculated dates: {calculated_dates}")
            return calculated_dates

        except Exception as e:
            logger.error(f"Date calculation failed: {e}")
            return {}

    def get_symbols(self) -> List[str]:
        """
        Get symbols based on universe configuration.

        Returns:
            List of symbols
        """
        try:
            # Use deterministic universe manager for known universe types
            if self.universe.universe_type in ["debug_1week", "nifty_50", "nifty_100"]:
                from core_functionality.universe_determinism import get_deterministic_universe

                symbols = get_deterministic_universe(self.universe.universe_type)
                logger.info(
                    f"Using deterministic universe '{self.universe.universe_type}': {len(symbols)} symbols"
                )

                # Apply max_symbols limit if specified
                if self.universe.max_symbols and len(symbols) > self.universe.max_symbols:
                    symbols = symbols[: self.universe.max_symbols]
                    logger.info(f"Limited to {self.universe.max_symbols} symbols")

                return symbols

            # Check if universe file is specified
            if hasattr(self.universe, "file") and self.universe.file:
                try:
                    with open(self.universe.file, "r") as f:
                        symbols = [line.strip() for line in f.readlines() if line.strip()]
                    logger.info(f"Loaded {len(symbols)} symbols from file: {self.universe.file}")
                except Exception as e:
                    logger.warning(f"Failed to load universe file {self.universe.file}: {e}")
                    # Use fallback symbols if available
                    if hasattr(self.universe, "fallback") and self.universe.fallback:
                        symbols = self.universe.fallback.copy()
                        logger.info(f"Using fallback symbols: {len(symbols)} symbols")
                    else:
                        symbols = []
            elif self.universe.universe_type == "custom" and self.universe.custom_symbols:
                symbols = self.universe.custom_symbols.copy()
            else:
                # Use NSE universe
                try:
                    from nse_universe import NSEUniverse

                    nse_universe = NSEUniverse()

                    if self.universe.universe_type == "large_cap":
                        symbols = nse_universe.get_recommended_universe("large_cap")
                    elif self.universe.universe_type == "mid_cap":
                        symbols = nse_universe.get_recommended_universe("mid_cap")
                    elif self.universe.universe_type == "small_cap":
                        symbols = nse_universe.get_recommended_universe("small_cap")
                    elif self.universe.universe_type == "all":
                        symbols = nse_universe.get_recommended_universe("all")
                    else:
                        symbols = nse_universe.get_recommended_universe("large_cap")

                    # Apply sector filters
                    if self.universe.sectors:
                        filtered_symbols = []
                        for symbol in symbols:
                            sector = nse_universe.get_symbol_sector(symbol)
                            if sector in self.universe.sectors:
                                filtered_symbols.append(symbol)
                        symbols = filtered_symbols

                    # Apply exclusion filters
                    if self.universe.exclude_sectors:
                        filtered_symbols = []
                        for symbol in symbols:
                            sector = nse_universe.get_symbol_sector(symbol)
                            if sector not in self.universe.exclude_sectors:
                                filtered_symbols.append(symbol)
                        symbols = filtered_symbols

                except ImportError:
                    # Fallback to sample NSE symbols
                    symbols = [
                        "RELIANCE",
                        "TCS",
                        "HDFCBANK",
                        "INFY",
                        "HINDUNILVR",
                        "ICICIBANK",
                        "KOTAKBANK",
                        "ITC",
                        "SBIN",
                        "BHARTIARTL",
                    ]
                    logger.warning("Using fallback NSE symbols")

            # Apply max symbols limit
            if self.universe.max_symbols and len(symbols) > self.universe.max_symbols:
                symbols = symbols[: self.universe.max_symbols]

            logger.info(
                f"Selected {len(symbols)} symbols for universe type: {self.universe.universe_type}"
            )
            return symbols

        except Exception as e:
            logger.error(f"Symbol selection failed: {e}")
            return []


class BacktestConfigManager:
    """Manager for backtest configurations."""

    def __init__(self, config_dir: str = "configs"):
        """Initialize configuration manager."""
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(exist_ok=True)

        # Predefined configurations
        self.predefined_configs = {
            "default": self._create_default_config(),
            "debug_1week": self._create_debug_1week_config(),
            "3_month": self._create_3_month_config(),
            "6_month": self._create_6_month_config(),
            "1_year": self._create_1_year_config(),
            "5_year": self._create_5_year_config(),
            "test_us": self._create_test_us_config(),
            "sector_focus": self._create_sector_focus_config(),
            "large_cap_only": self._create_large_cap_config(),
        }

        logger.info(
            f"BacktestConfigManager initialized with {len(self.predefined_configs)} predefined configs"
        )

    def _create_default_config(self) -> BacktestConfig:
        """Create default configuration."""
        return BacktestConfig(
            config_name="default",
            description="Default backtest configuration",
            dates=BacktestDateConfig(data_period_days=180, eval_period_days=90, relative_to="now"),
            universe=BacktestUniverseConfig(universe_type="large_cap", max_symbols=10),
        )

    def _create_debug_1week_config(self) -> BacktestConfig:
        """Create debug 1-week configuration for quick testing."""
        return BacktestConfig(
            config_name="debug_1week",
            description="Debug 1-week configuration for quick testing",
            dates=BacktestDateConfig(
                start_date=datetime(2024, 9, 1, tzinfo=timezone.utc),
                end_date=datetime(2024, 9, 8, tzinfo=timezone.utc),
                eval_period_days=5,
                data_period_days=10,
            ),
            universe=BacktestUniverseConfig(
                universe_type="nifty_50",
                max_symbols=5,
            ),
            parameters=BacktestParameterConfig(
                target_volatility=0.15,
                bps_cost=20,
                per_name_cap=0.10,
                cluster_cap=0.30,
            ),
        )

    def _create_3_month_config(self) -> BacktestConfig:
        """Create 3-month backtest configuration."""
        return BacktestConfig(
            config_name="3_month",
            description="3-month backtest configuration",
            dates=BacktestDateConfig(data_period_days=180, eval_period_days=90, relative_to="now"),
            universe=BacktestUniverseConfig(universe_type="large_cap", max_symbols=10),
        )

    def _create_6_month_config(self) -> BacktestConfig:
        """Create 6-month backtest configuration."""
        return BacktestConfig(
            config_name="6_month",
            description="6-month backtest configuration",
            dates=BacktestDateConfig(data_period_days=365, eval_period_days=180, relative_to="now"),
            universe=BacktestUniverseConfig(universe_type="large_cap", max_symbols=20),
        )

    def _create_1_year_config(self) -> BacktestConfig:
        """Create 1-year backtest configuration."""
        return BacktestConfig(
            config_name="1_year",
            description="1-year backtest configuration",
            dates=BacktestDateConfig(data_period_days=730, eval_period_days=365, relative_to="now"),
            universe=BacktestUniverseConfig(universe_type="large_cap", max_symbols=30),
        )

    def _create_5_year_config(self) -> BacktestConfig:
        """Create 5-year backtest configuration."""
        return BacktestConfig(
            config_name="5_year",
            description="5-year backtest configuration",
            dates=BacktestDateConfig(
                data_period_days=1825, eval_period_days=365, relative_to="now"
            ),
            universe=BacktestUniverseConfig(universe_type="all", max_symbols=50),
        )

    def _create_test_us_config(self) -> BacktestConfig:
        """Create test US configuration with expanded universe."""
        return BacktestConfig(
            config_name="test_us",
            description="Test US configuration with expanded universe",
            dates=BacktestDateConfig(data_period_days=180, eval_period_days=90, relative_to="now"),
            universe=BacktestUniverseConfig(universe_type="large_cap", max_symbols=30),
        )

    def _create_sector_focus_config(self) -> BacktestConfig:
        """Create sector-focused configuration."""
        return BacktestConfig(
            config_name="sector_focus",
            description="Sector-focused backtest configuration",
            dates=BacktestDateConfig(data_period_days=365, eval_period_days=180, relative_to="now"),
            universe=BacktestUniverseConfig(
                universe_type="large_cap", sectors=["Banking", "IT", "Pharma"], max_symbols=15
            ),
        )

    def _create_large_cap_config(self) -> BacktestConfig:
        """Create large cap only configuration."""
        return BacktestConfig(
            config_name="large_cap_only",
            description="Large cap only backtest configuration",
            dates=BacktestDateConfig(data_period_days=180, eval_period_days=90, relative_to="now"),
            universe=BacktestUniverseConfig(universe_type="large_cap", max_symbols=10),
        )

    def get_config(self, config_name: str) -> Optional[BacktestConfig]:
        """Get configuration by name."""
        if config_name in self.predefined_configs:
            return self.predefined_configs[config_name]

        # Try to load from file
        config_file = self.config_dir / f"{config_name}.yaml"
        if config_file.exists():
            return self.load_config_from_file(config_file)

        logger.warning(f"Configuration '{config_name}' not found")
        return None

    def save_config(self, config: BacktestConfig, filename: Optional[str] = None) -> bool:
        """Save configuration to file."""
        try:
            if filename is None:
                filename = f"{config.config_name}.yaml"

            config_file = self.config_dir / filename

            # Convert to dictionary for YAML serialization
            config_dict = {
                "config_name": config.config_name,
                "description": config.description,
                "dates": {
                    "start_date": config.dates.start_date.isoformat()
                    if config.dates.start_date
                    else None,
                    "end_date": config.dates.end_date.isoformat()
                    if config.dates.end_date
                    else None,
                    "eval_start_date": config.dates.eval_start_date.isoformat()
                    if config.dates.eval_start_date
                    else None,
                    "eval_end_date": config.dates.eval_end_date.isoformat()
                    if config.dates.eval_end_date
                    else None,
                    "data_period_days": config.dates.data_period_days,
                    "eval_period_days": config.dates.eval_period_days,
                    "warmup_period_days": config.dates.warmup_period_days,
                    "relative_to": config.dates.relative_to,
                    "relative_date": config.dates.relative_date.isoformat()
                    if config.dates.relative_date
                    else None,
                    "auto_calculate_eval": config.dates.auto_calculate_eval,
                    "ensure_historical_data": config.dates.ensure_historical_data,
                    "historical_start_date": config.dates.historical_start_date.isoformat(),
                },
                "universe": {
                    "universe_type": config.universe.universe_type,
                    "custom_symbols": config.universe.custom_symbols,
                    "max_symbols": config.universe.max_symbols,
                    "sectors": config.universe.sectors,
                    "exclude_sectors": config.universe.exclude_sectors,
                    "min_market_cap": config.universe.min_market_cap,
                    "max_market_cap": config.universe.max_market_cap,
                },
                "parameters": {
                    "target_volatility": config.parameters.target_volatility,
                    "enable_vol_targeting": config.parameters.enable_vol_targeting,
                    "bps_cost": config.parameters.bps_cost,
                    "max_positions": config.parameters.max_positions,
                    "per_name_cap": config.parameters.per_name_cap,
                    "cluster_cap": config.parameters.cluster_cap,
                    "signal_stability_threshold": config.parameters.signal_stability_threshold,
                    "min_ic_threshold": config.parameters.min_ic_threshold,
                    "enable_high_priority_patterns": config.parameters.enable_high_priority_patterns,
                    "enable_sector_analysis": config.parameters.enable_sector_analysis,
                },
            }

            with open(config_file, "w") as f:
                yaml.dump(config_dict, f, default_flow_style=False, indent=2)

            logger.info(f"Configuration saved to: {config_file}")
            return True

        except Exception as e:
            logger.error(f"Failed to save configuration: {e}")
            return False

    def load_config_from_file(self, config_file: Path) -> Optional[BacktestConfig]:
        """Load configuration from file."""
        try:
            with open(config_file, "r") as f:
                config_dict = yaml.safe_load(f)

            # Parse dates - check both 'dates' and 'backtest' sections
            dates_config = config_dict.get("dates", {})
            backtest_config = config_dict.get("backtest", {})

            # Use backtest section if dates section is empty
            if not dates_config and backtest_config:
                dates_config = backtest_config

            dates = BacktestDateConfig(
                start_date=datetime.fromisoformat(dates_config["start"])
                if dates_config.get("start")
                else None,
                end_date=datetime.fromisoformat(dates_config["end"])
                if dates_config.get("end")
                else None,
                eval_start_date=datetime.fromisoformat(dates_config["eval_start_date"])
                if dates_config.get("eval_start_date")
                else None,
                eval_end_date=datetime.fromisoformat(dates_config["eval_end_date"])
                if dates_config.get("eval_end_date")
                else None,
                data_period_days=dates_config.get("data_period_days"),
                eval_period_days=dates_config.get("eval_period_days"),
                warmup_period_days=dates_config.get("warmup_period_days"),
                relative_to=dates_config.get("relative_to", "now"),
                relative_date=datetime.fromisoformat(dates_config["relative_date"])
                if dates_config.get("relative_date")
                else None,
                auto_calculate_eval=dates_config.get("auto_calculate_eval", True),
                ensure_historical_data=dates_config.get(
                    "ensure_historical_data", False
                ),  # Default to False
                historical_start_date=datetime.fromisoformat(
                    dates_config.get(
                        "historical_start_date", "2023-01-01T00:00:00+00:00"
                    )  # Updated default
                ),
            )

            # Parse universe
            universe_config = config_dict.get("universe", {})
            universe = BacktestUniverseConfig(
                universe_type=universe_config.get("universe_type", "large_cap"),
                custom_symbols=universe_config.get("custom_symbols"),
                max_symbols=universe_config.get("max_symbols"),
                file=universe_config.get("file"),
                fallback=universe_config.get("fallback"),
                sectors=universe_config.get("sectors"),
                exclude_sectors=universe_config.get("exclude_sectors"),
                min_market_cap=universe_config.get("min_market_cap"),
                max_market_cap=universe_config.get("max_market_cap"),
            )

            # Parse parameters
            parameters_config = config_dict.get("parameters", {})
            parameters = BacktestParameterConfig(
                target_volatility=parameters_config.get("target_volatility") or 0.0007,
                enable_vol_targeting=parameters_config.get("enable_vol_targeting", True),
                bps_cost=parameters_config.get("bps_cost") or 5.0,
                max_positions=parameters_config.get("max_positions"),
                per_name_cap=parameters_config.get("per_name_cap") or 0.05,
                cluster_cap=parameters_config.get("cluster_cap") or 0.35,
                signal_stability_threshold=parameters_config.get("signal_stability_threshold", 0.9),
                min_ic_threshold=parameters_config.get("min_ic_threshold", 0.01),
                enable_high_priority_patterns=parameters_config.get(
                    "enable_high_priority_patterns", True
                ),
                enable_sector_analysis=parameters_config.get("enable_sector_analysis", True),
            )

            config = BacktestConfig(
                config_name=config_dict.get("config_name", "loaded"),
                description=config_dict.get("description", "Loaded configuration"),
                dates=dates,
                universe=universe,
                parameters=parameters,
            )

            logger.info(f"Configuration loaded from: {config_file}")
            return config

        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            return None

    def list_configs(self) -> List[str]:
        """List available configurations."""
        configs = list(self.predefined_configs.keys())

        # Add file-based configs
        for config_file in self.config_dir.glob("*.yaml"):
            configs.append(config_file.stem)

        return sorted(configs)

    def create_custom_config(
        self,
        config_name: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        eval_period_days: Optional[int] = None,
        universe_type: str = "large_cap",
        max_symbols: Optional[int] = None,
        **kwargs,
    ) -> BacktestConfig:
        """Create a custom configuration."""
        # Parse dates
        if start_date and end_date:
            dates = BacktestDateConfig(
                start_date=start_date,
                end_date=end_date,
                eval_period_days=eval_period_days,
                relative_to="specific_date",
                relative_date=end_date,
            )
        else:
            dates = BacktestDateConfig(
                data_period_days=kwargs.get("data_period_days", 180),
                eval_period_days=eval_period_days or kwargs.get("eval_period_days", 90),
                relative_to="now",
            )

        # Parse universe
        universe = BacktestUniverseConfig(
            universe_type=universe_type,
            max_symbols=max_symbols,
            sectors=kwargs.get("sectors"),
            exclude_sectors=kwargs.get("exclude_sectors"),
        )

        # Parse parameters
        parameters = BacktestParameterConfig(
            target_volatility=kwargs.get("target_volatility", 0.0007),
            enable_vol_targeting=kwargs.get("enable_vol_targeting", True),
            bps_cost=kwargs.get("bps_cost", 5.0),
            max_positions=kwargs.get("max_positions"),
            per_name_cap=kwargs.get("per_name_cap", 0.05),
            cluster_cap=kwargs.get("cluster_cap", 0.35),
        )

        config = BacktestConfig(
            config_name=config_name,
            description=f"Custom configuration: {config_name}",
            dates=dates,
            universe=universe,
            parameters=parameters,
        )

        return config


def main():
    """Test the configuration system."""
    # Initialize manager
    manager = BacktestConfigManager()

    # List available configs
    print("Available configurations:")
    for config_name in manager.list_configs():
        print(f"  - {config_name}")

    # Test default config
    config = manager.get_config("default")
    if config:
        print(f"\nDefault configuration:")
        print(f"  Name: {config.config_name}")
        print(f"  Description: {config.description}")

        # Calculate dates
        dates = config.calculate_dates()
        print(f"  Calculated dates: {dates}")

        # Get symbols
        symbols = config.get_symbols()
        print(f"  Symbols: {len(symbols)} symbols")
        print(f"  First 5 symbols: {symbols[:5]}")

    # Test custom config
    custom_config = manager.create_custom_config(
        "test_custom", universe_type="large_cap", max_symbols=5, eval_period_days=60
    )

    print(f"\nCustom configuration:")
    print(f"  Name: {custom_config.config_name}")
    print(f"  Universe: {custom_config.universe.universe_type}")
    print(f"  Max symbols: {custom_config.universe.max_symbols}")

    # Save custom config
    manager.save_config(custom_config)
    print("Custom configuration saved")


if __name__ == "__main__":
    main()
