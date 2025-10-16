#!/usr/bin/env python3
"""
Configurable Backtest Runner
============================

Command-line interface for running configurable backtests with different
date ranges, universes, and parameters.

P0 Fixes Applied:
- Fixed custom config handling with proper in-memory vs persisted configs
- Added subparsers for exclusive command modes
- Added timezone-aware date handling with validation
- Added comprehensive parameter validation
- Fixed import path issues
- Added proper error handling and exit codes
"""

import argparse
import json
import logging
import math
import platform
import random
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Add project root to path - TODO: Convert to proper package
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.backtest_config import BacktestConfig, BacktestConfigManager
from core_functionality.three_month_backtest import run_configurable_backtest
from core_functionality.run_manifest import write_manifest, create_config_hash, validate_manifest

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Exit codes
EXIT_SUCCESS = 0
EXIT_INVALID_ARGS = 2
EXIT_CONFIG_IO_FAILURE = 3
EXIT_ENGINE_FAILURE = 4


def _take(d, *names, default="N/A"):
    """Schema adapter: get first available value from candidates in dict."""
    for n in names:
        if n in d and d[n] is not None:
            return d[n]
    return default


def has_overrides(args: argparse.Namespace) -> bool:
    """Check if any configuration overrides are present."""
    return any(
        [
            hasattr(args, "start_date") and args.start_date,
            hasattr(args, "end_date") and args.end_date,
            hasattr(args, "eval_days") and args.eval_days,
            hasattr(args, "data_days") and args.data_days,
            hasattr(args, "universe") and args.universe,
            hasattr(args, "symbols") and args.symbols,
            hasattr(args, "max_symbols") and args.max_symbols,
            hasattr(args, "target_vol") and args.target_vol,
            hasattr(args, "bps_cost") and args.bps_cost,
            hasattr(args, "per_name_cap") and args.per_name_cap,
            hasattr(args, "cluster_cap") and args.cluster_cap,
            hasattr(args, "sectors") and args.sectors,
            hasattr(args, "exclude_sectors") and args.exclude_sectors,
        ]
    )


def resolve_results_path(args: argparse.Namespace, filename: str) -> str:
    """Resolve absolute path for results files."""
    if hasattr(args, "results_dir") and args.results_dir:
        results_dir = Path(args.results_dir).resolve()
        results_dir.mkdir(parents=True, exist_ok=True)
        return str(results_dir / filename)
    return filename


def format_pct(value, default="N/A"):
    """Format percentage values consistently."""
    if value == "N/A" or value is None:
        return default
    try:
        if isinstance(value, (int, float)):
            # Check for NaN/Inf values
            if math.isnan(value) or math.isinf(value):
                return default
            # If value is already a percentage (0.1 = 10%), format as percentage
            if abs(value) <= 1:
                return f"{value:.2%}"
            # If value is already a percentage string or large number, return as is
            return f"{value:.2f}"
        return str(value)
    except (ValueError, TypeError):
        return default


def parse_date(date_str: str) -> datetime:
    """Parse date string with timezone validation."""
    try:
        # Parse ISO format date
        dt = datetime.fromisoformat(date_str)

        # Ensure timezone-aware (default to UTC)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt
    except ValueError as e:
        raise ValueError(f"Invalid date format '{date_str}'. Use YYYY-MM-DD format.") from e


def validate_date_range(start_date: datetime | None, end_date: datetime | None) -> None:
    """Validate date range."""
    if start_date and end_date and start_date >= end_date:
        raise ValueError(
            f"Start date {start_date.date()} must be before end date {end_date.date()}"
        )

    # Check reasonable bounds (not too far in past/future)
    now = datetime.now(timezone.utc)
    if start_date and start_date > now:
        raise ValueError(f"Start date {start_date.date()} cannot be in the future")

    if end_date and end_date > now:
        raise ValueError(f"End date {end_date.date()} cannot be in the future")


def validate_parameters(args: argparse.Namespace) -> None:
    """Validate all parameters with proper bounds checking."""
    errors = []

    def warn_or_error(msg):
        """Helper to warn or error based on strict validation flag."""
        if getattr(args, "strict_validation", False):
            errors.append(msg)
        else:
            logger.warning(msg)

    # Date validation
    try:
        start_date = parse_date(args.start_date) if args.start_date else None
        end_date = parse_date(args.end_date) if args.end_date else None
        validate_date_range(start_date, end_date)
    except ValueError as e:
        errors.append(str(e))

    # Parameter bounds validation
    if args.target_vol is not None:
        if args.target_vol <= 0:
            errors.append(f"target_vol must be > 0, got {args.target_vol}")
        if args.target_vol > 1.0:
            warn_or_error(f"target_vol should be <= 1.0 (100%), got {args.target_vol}")

    if args.bps_cost is not None and args.bps_cost < 0:
        errors.append(f"bps_cost must be >= 0, got {args.bps_cost}")
    if args.bps_cost is not None and args.bps_cost > 1000:  # 10% seems excessive
        warn_or_error(f"bps_cost seems too high: {args.bps_cost} bps")

    if args.per_name_cap is not None and not (0 <= args.per_name_cap <= 1):
        errors.append(f"per_name_cap must be in [0, 1], got {args.per_name_cap}")

    if args.cluster_cap is not None and not (0 <= args.cluster_cap <= 1):
        errors.append(f"cluster_cap must be in [0, 1], got {args.cluster_cap}")

    if args.max_symbols is not None and args.max_symbols <= 0:
        errors.append(f"max_symbols must be > 0, got {args.max_symbols}")
    if args.max_symbols is not None and args.max_symbols > 10000:  # Reasonable upper bound
        warn_or_error(f"max_symbols seems too high: {args.max_symbols}")

    if args.eval_days is not None and args.eval_days <= 0:
        errors.append(f"eval_days must be > 0, got {args.eval_days}")
    if args.eval_days is not None and args.eval_days > 3650:  # 10 years seems excessive for eval
        warn_or_error(f"eval_days seems too high: {args.eval_days}")

    if args.data_days is not None and args.data_days <= 0:
        errors.append(f"data_days must be > 0, got {args.data_days}")
    if args.data_days is not None and args.data_days > 10000:  # ~27 years seems excessive
        warn_or_error(f"data_days seems too high: {args.data_days}")

    # Cross-argument validation
    if args.universe == "custom" and not args.symbols:
        errors.append("--universe custom requires --symbols to be specified")

    if args.symbols and args.universe and args.universe != "custom":
        errors.append("--symbols can only be used with --universe custom")

    # Sector conflict check with normalization
    if args.sectors and args.exclude_sectors:

        def _norm(xs):
            return [x.strip().upper() for x in xs] if xs else None

        sectors = _norm(args.sectors)
        exclude = _norm(args.exclude_sectors)
        overlap = set(sectors) & set(exclude)
        if overlap:
            errors.append(f"Sectors appear in both lists: {sorted(overlap)}")

    if errors:
        raise ValueError("Parameter validation failed:\n" + "\n".join(f"  - {e}" for e in errors))


def create_config_from_args(args: argparse.Namespace) -> BacktestConfig:
    """Create a BacktestConfig from command line arguments."""
    # Parse dates with timezone
    start_date = parse_date(args.start_date) if args.start_date else None
    end_date = parse_date(args.end_date) if args.end_date else None

    # Handle compatibility flag for legacy engines
    if getattr(args, "compat_naive_dates", False):
        if start_date:
            start_date = start_date.replace(tzinfo=None)
        if end_date:
            end_date = end_date.replace(tzinfo=None)

    # Create config manager
    config_manager = BacktestConfigManager()

    # Create configuration
    config = config_manager.create_custom_config(
        config_name="cli_custom",
        start_date=start_date,
        end_date=end_date,
        eval_period_days=args.eval_days,
        universe_type=args.universe or "large_cap",
        max_symbols=args.max_symbols,
        data_period_days=args.data_days,
        sectors=args.sectors,
        exclude_sectors=args.exclude_sectors,
        target_volatility=args.target_vol,
        bps_cost=args.bps_cost,
        per_name_cap=args.per_name_cap,
        cluster_cap=args.cluster_cap,
    )

    # Set custom symbols if provided
    if args.symbols:
        config.universe.universe_type = "custom"
        config.universe.custom_symbols = args.symbols

    return config


def list_configs_command(args: argparse.Namespace) -> int:
    """List available configurations."""
    try:
        config_manager = BacktestConfigManager()

        # Handle --print-config option
        if hasattr(args, "print_config") and args.print_config:
            config = config_manager.get_config(args.print_config)
            if not config:
                logger.error(f"Configuration '{args.print_config}' not found")
                return EXIT_CONFIG_IO_FAILURE

            print(f"Configuration: {args.print_config}")
            print("=" * 50)
            print(f"Description: {config.description}")

            if hasattr(config, "calculate_dates"):
                dates = config.calculate_dates()
                print(f"Start Date: {dates.get('start_date', 'N/A')}")
                print(f"End Date: {dates.get('end_date', 'N/A')}")
                print(f"Eval Start: {dates.get('eval_start_date', 'N/A')}")
                print(f"Eval End: {dates.get('eval_end_date', 'N/A')}")
                print(f"Data Period: {dates.get('data_period_days', 'N/A')} days")
                print(f"Eval Period: {dates.get('eval_period_days', 'N/A')} days")

            print(f"Universe: {config.universe.universe_type}")
            print(f"Max Symbols: {config.universe.max_symbols}")
            if hasattr(config.universe, "custom_symbols") and config.universe.custom_symbols:
                print(f"Custom Symbols: {', '.join(config.universe.custom_symbols)}")

            print(f"Target Volatility: {config.parameters.target_volatility or 'N/A'}")
            print(f"Transaction Cost: {config.parameters.bps_cost or 'N/A'} bps")
            print(f"Per Name Cap: {config.parameters.per_name_cap or 'N/A'}")
            print(f"Cluster Cap: {config.parameters.cluster_cap or 'N/A'}")
            return EXIT_SUCCESS

        # Regular list command
        configs = config_manager.list_configs()

        if not configs:
            print("No configurations found.")
            return EXIT_SUCCESS

        print("Available configurations:")
        for config_name in configs:
            config = config_manager.get_config(config_name)
            if config:
                print(f"  {config_name}: {config.description}")

        return EXIT_SUCCESS

    except Exception as e:
        logger.error(f"Failed to list configurations: {e}")
        if args.verbose:
            logger.exception("Full traceback:")
        return EXIT_CONFIG_IO_FAILURE


def create_config_command(args: argparse.Namespace) -> int:
    """Create a new configuration."""
    try:
        # Validate parameters
        validate_parameters(args)

        # Create configuration
        config = create_config_from_args(args)

        # Save configuration
        config_manager = BacktestConfigManager()
        config_manager.save_config(config, f"{args.name}.yaml")

        print(f"Configuration '{args.name}' created and saved.")
        return EXIT_SUCCESS

    except ValueError as e:
        logger.error(f"Invalid parameters: {e}")
        return EXIT_INVALID_ARGS
    except Exception as e:
        logger.error(f"Failed to create configuration: {e}")
        if args.verbose:
            logger.exception("Full traceback:")
        return EXIT_CONFIG_IO_FAILURE


def run_backtest_command(args: argparse.Namespace) -> int:
    """Run a backtest."""
    try:
        # Validate parameters if any overrides provided
        if has_overrides(args):
            validate_parameters(args)

        # Set random seed for reproducibility (broader seeding)
        if hasattr(args, "seed") and args.seed is not None:
            random.seed(args.seed)
            logger.info(f"Random seed set to: {args.seed}")

            # Optional: seed NumPy if available
            try:
                import numpy as np

                np.random.seed(args.seed)
                logger.debug("NumPy random seed set")
            except ImportError:
                pass

            # Optional: seed PyTorch if available
            try:
                import torch

                torch.manual_seed(args.seed)
                torch.cuda.manual_seed_all(args.seed)
                torch.backends.cudnn.deterministic = True
                torch.backends.cudnn.benchmark = False
                logger.debug("PyTorch random seed set")
            except ImportError:
                pass

        # Determine configuration source
        if has_overrides(args):
            # Create in-memory configuration
            config = create_config_from_args(args)

            # Echo resolved configuration
            echo_resolved_config(config)

            # Create and save run manifest
            if hasattr(args, "manifest_out") and args.manifest_out:
                manifest_path = resolve_results_path(args, args.manifest_out)
                manifest = create_run_manifest(args, config)
                with open(manifest_path, "w") as f:
                    json.dump(manifest, f, indent=2)
                logger.info(f"Run manifest saved to: {manifest_path}")

            # Dry run mode
            if hasattr(args, "dry_run") and args.dry_run:
                logger.info("Dry run mode - configuration resolved, not executing")
                return EXIT_SUCCESS

            # Save if requested
            if args.save_config:
                config_manager = BacktestConfigManager()
                config_manager.save_config(config, "cli_custom.yaml")
                logger.info("Configuration saved as 'cli_custom.yaml'")

            # Run with in-memory config (we'll modify the runner to accept this)
            logger.info("Running backtest with in-memory configuration...")
            
            # Create run manifest for reproducibility (NON-NEGOTIABLE)
            logger.info("Creating run manifest for reproducibility...")
            
            # Define config and data paths
            config_paths = [
                "config/trading_config.yaml",
                "config/model.py", 
                "config/app.yaml",
                "config/config.yaml"
            ]
            
            data_paths = [
                "data/prices.parquet",
                "data/returns.parquet",
                "data/comprehensive_returns.parquet"
            ]
            
            # Create config hash
            config_hash = create_config_hash(config_paths)
            
            # Create manifest
            manifest = write_manifest(
                output_path="artifacts/run_manifest.json",
                config_hash=config_hash,
                data_paths=data_paths,
                additional_info={
                    "command": args.command,
                    "config_name": "custom",
                    "start_date": getattr(args, "start_date", "default"),
                    "end_date": getattr(args, "end_date", "default"),
                    "universe": getattr(args, "universe", "default"),
                    "symbols": getattr(args, "symbols", []),
                    "debug_mode": getattr(args, "debug_save_intermediates", False)
                }
            )
            
            logger.info(f"Run manifest created: {manifest['run_id']}")
            
            result = run_configurable_backtest_with_config(
                config,
                debug_save_intermediates=getattr(args, "debug_save_intermediates", False),
            )
        else:
            # Use predefined configuration
            logger.info(f"Running backtest with configuration: {args.config}")
            
            # Create run manifest for reproducibility (NON-NEGOTIABLE)
            logger.info("Creating run manifest for reproducibility...")
            
            # Define config and data paths
            config_paths = [
                "config/trading_config.yaml",
                "config/model.py", 
                "config/app.yaml",
                "config/config.yaml"
            ]
            
            data_paths = [
                "data/prices.parquet",
                "data/returns.parquet",
                "data/comprehensive_returns.parquet"
            ]
            
            # Create config hash
            config_hash = create_config_hash(config_paths)
            
            # Create manifest
            manifest = write_manifest(
                output_path="artifacts/run_manifest.json",
                config_hash=config_hash,
                data_paths=data_paths,
                additional_info={
                    "command": args.command,
                    "config_name": args.config,
                    "start_date": "default",
                    "end_date": "default",
                    "universe": "default",
                    "symbols": [],
                    "debug_mode": getattr(args, "debug_save_intermediates", False)
                }
            )
            
            logger.info(f"Run manifest created: {manifest['run_id']}")
            
            result = run_configurable_backtest(
                args.config,
                debug_save_intermediates=getattr(args, "debug_save_intermediates", False),
            )

        # Handle results output and display
        if result is None:
            logger.error("Engine returned no results (None).")
            return EXIT_ENGINE_FAILURE

        # Check for core KPIs - fail if missing
        required = ["total_return", "sharpe_ratio", "max_drawdown", "win_rate"]
        if result.get("status") == "error" or all(k not in result for k in required):
            logger.error("Backtest did not produce core KPIs. Failing run.")
            # Write JSON if requested
            if getattr(args, "json_out", None):
                with open(args.json_out, "w") as f:
                    json.dump(result, f, indent=2, default=str)
            return EXIT_ENGINE_FAILURE

        # Map keys using schema adapter
        total_return = _take(result, "total_return", "portfolio_return", "total_return_pct")
        sharpe_ratio = _take(result, "sharpe_ratio", "sharpe", "strategy_sharpe")
        max_drawdown = _take(result, "max_drawdown", "max_dd")
        win_rate = _take(result, "win_rate", "winrate")
        avg_turnover = _take(result, "avg_turnover", "turnover_avg", "avg_turnover_pct")
        net_gross_ratio = _take(result, "net_gross_ratio", "net_gross")
        cost_bias_bps = _take(result, "cost_bias_bps", "cost_bias")
        effective_breadth = _take(result, "effective_breadth", "breadth")
        max_cluster_share = _take(result, "max_cluster_share", "cluster_share_max")
        composite_ic = _take(result, "composite_ic", "ic_composite")
        signal_stability = _take(result, "signal_stability", "signal_stability_ic")

        # P&L attribution
        pnl = result.get("pnl_attribution") or result.get("attribution") or {}
        r_squared = _take(pnl, "r_squared", "r2")
        alpha = _take(pnl, "alpha")
        strategy_sharpe = _take(pnl, "strategy_sharpe", "sharpe")

        # Degenerate run detection
        def _is_zero(x):
            return isinstance(x, (int, float)) and (abs(x) < 1e-12)

        if (
            getattr(args, "fail_on_degenerate", False)
            and _is_zero(total_return)
            and _is_zero(avg_turnover)
        ):
            logger.error("Degenerate run: zero turnover and zero return.")
            if hasattr(args, "json_out") and args.json_out:
                try:
                    with open(args.json_out, "w") as f:
                        json.dump(result, f, indent=2, default=str)
                except Exception as e:
                    logger.warning(f"Failed to write JSON output: {e}")
            return EXIT_ENGINE_FAILURE

        # Check for errors in structured result
        if result.get("status") == "error":
            logger.error("Analysis failed. See 'errors' in results JSON and logs.")
            if hasattr(args, "json_out") and args.json_out:
                try:
                    with open(args.json_out, "w") as f:
                        json.dump(result, f, indent=2, default=str)
                    logger.info(f"Error details written to: {args.json_out}")
                except Exception as e:
                    logger.error(f"Failed to write error details: {e}")
            return EXIT_ENGINE_FAILURE

        # 1) Write JSON output if requested
        if hasattr(args, "json_out") and args.json_out:
            json_path = resolve_results_path(args, args.json_out)
            try:
                with open(json_path, "w") as f:
                    json.dump(result, f, indent=2, default=str)
                logger.info(f"Wrote JSON results to: {json_path}")
            except Exception as e:
                logger.error(f"Failed to write --json-out file: {e}")
                return EXIT_ENGINE_FAILURE

        # 2) Determine correct configuration label
        cfg_label = (
            result.get("config_name")
            or getattr(locals().get("config", None), "config_name", None)
            or args.config
        )

        # Print enhanced results summary with observability metrics
        print("\n" + "=" * 80)
        print("BACKTEST RESULTS SUMMARY")
        print("=" * 80)

        # Core Performance Metrics
        print("PERFORMANCE METRICS:")
        print(f"  Total Return: {format_pct(total_return)}")
        print(f"  Sharpe Ratio: {sharpe_ratio}")
        print(f"  Max Drawdown: {format_pct(max_drawdown)}")
        print(f"  Win Rate: {format_pct(win_rate)}")

        # Risk & Cost Metrics
        print("\nCOST & RISK METRICS:")
        print(f"  Average Turnover: {format_pct(avg_turnover)}")
        print(f"  Net/Gross Ratio: {net_gross_ratio}")
        print(f"  Cost Bias: {cost_bias_bps} bps")
        print(f"  Effective Breadth: {effective_breadth}")
        print(f"  Max Cluster Share: {format_pct(max_cluster_share)}")

        # Signal Quality
        print("\nSIGNAL QUALITY:")
        print(f"  Composite IC: {composite_ic}")
        print(f"  Signal Stability: {signal_stability}")

        # P&L Attribution
        print("\nP&L ATTRIBUTION:")
        if pnl:
            print(f"  R²: {r_squared}")
            print(f"  Alpha: {alpha}")
            print(f"  Strategy Sharpe: {strategy_sharpe}")
        else:
            print("  Not available (module skipped or failed).")
            # Show engine notes/errors when attribution is absent
            engine_notes = result.get("errors") or result.get("warnings") or []
            if engine_notes:
                print("  Engine notes:")
                for msg in engine_notes[:5]:  # Show first 5 messages
                    print(f"    - {msg}")

        # Results Location
        print("\nRESULTS LOCATION:")
        print(f"  Configuration: {cfg_label}")
        if hasattr(args, "json_out") and args.json_out:
            print(f"  JSON Output: {json_path}")
        if hasattr(args, "manifest_out") and args.manifest_out:
            manifest_path = resolve_results_path(args, args.manifest_out)
            print(f"  Manifest: {manifest_path}")
        if hasattr(args, "debug_save_intermediates") and args.debug_save_intermediates:
            debug_portfolio_path = resolve_results_path(args, "debug_portfolio.csv")
            debug_signals_path = resolve_results_path(args, "debug_signals.csv")
            print(f"  Debug Portfolio: {debug_portfolio_path}")
            print(f"  Debug Signals: {debug_signals_path}")
        print("=" * 80)
        
        # Validate manifest hasn't changed during run (NON-NEGOTIABLE)
        try:
            validate_manifest("artifacts/run_manifest.json")
            logger.info("Run manifest validation passed - reproducibility maintained")
        except Exception as e:
            logger.error(f"Run manifest validation failed: {e}")
            return EXIT_ENGINE_FAILURE

        return EXIT_SUCCESS

    except ValueError as e:
        logger.error(f"Invalid parameters: {e}")
        return EXIT_INVALID_ARGS
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        if args.verbose:
            logger.exception("Full traceback:")
        print("\n" + "=" * 60)
        print("BACKTEST FAILED")
        print("=" * 60)
        print(f"Error: {e}")
        print("Check logs above for details.")
        print("=" * 60)
        return EXIT_ENGINE_FAILURE


def get_git_sha() -> str:
    """Get current git SHA for reproducibility."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        )
        return result.stdout.strip()[:8]  # Short SHA
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def create_run_manifest(args: argparse.Namespace, config: BacktestConfig) -> dict[str, Any]:
    """Create a run manifest for reproducibility."""
    # Convert datetime objects to ISO strings for JSON serialization
    dates = {}
    if hasattr(config, "calculate_dates"):
        raw_dates = config.calculate_dates()
        for key, value in raw_dates.items():
            if hasattr(value, "isoformat"):
                dates[key] = value.isoformat()
            else:
                dates[key] = str(value)

    # Get resolved config snapshot (even if calculate_dates doesn't exist)
    config_snapshot = {
        "config_name": config.config_name,
        "description": config.description,
        "dates": dates,
        "universe": {
            "universe_type": config.universe.universe_type,
            "max_symbols": config.universe.max_symbols,
            "custom_symbols": getattr(config.universe, "custom_symbols", None),
        },
        "parameters": {
            "target_volatility": config.parameters.target_volatility,
            "bps_cost": config.parameters.bps_cost,
            "per_name_cap": config.parameters.per_name_cap,
            "cluster_cap": config.parameters.cluster_cap,
        },
    }

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "git_sha": get_git_sha(),
        "system": {
            "python_version": sys.version,
            "platform": platform.platform(),
            "architecture": platform.architecture(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        },
        "args": vars(args),
        "config": config_snapshot,
    }


def echo_resolved_config(config: BacktestConfig) -> None:
    """Echo the resolved configuration for transparency."""
    print("\n" + "=" * 60)
    print("RESOLVED CONFIGURATION")
    print("=" * 60)
    print(f"Config Name: {config.config_name}")
    print(f"Description: {config.description}")

    if hasattr(config, "calculate_dates"):
        dates = config.calculate_dates()
        print(f"Start Date: {dates.get('start_date', 'N/A')}")
        print(f"End Date: {dates.get('end_date', 'N/A')}")
        print(f"Eval Start: {dates.get('eval_start_date', 'N/A')}")
        print(f"Eval End: {dates.get('eval_end_date', 'N/A')}")
        print(f"Data Period: {dates.get('data_period_days', 'N/A')} days")
        print(f"Eval Period: {dates.get('eval_period_days', 'N/A')} days")

    print(f"Universe: {config.universe.universe_type}")
    print(f"Max Symbols: {config.universe.max_symbols}")
    if hasattr(config.universe, "custom_symbols") and config.universe.custom_symbols:
        print(f"Custom Symbols: {', '.join(config.universe.custom_symbols)}")

    print(f"Target Volatility: {config.parameters.target_volatility or 'N/A'}")
    print(f"Transaction Cost: {config.parameters.bps_cost or 'N/A'} bps")
    print(f"Per Name Cap: {config.parameters.per_name_cap or 'N/A'}")
    print(f"Cluster Cap: {config.parameters.cluster_cap or 'N/A'}")
    print("=" * 60)


def run_configurable_backtest_with_config(
    config: BacktestConfig, debug_save_intermediates: bool = False
) -> dict[str, Any] | None:
    """Run backtest with a BacktestConfig object directly."""
    # Defensive: ensure engine supports object-based call
    try:
        return run_configurable_backtest(config, debug_save_intermediates=debug_save_intermediates)
    except TypeError as e:
        logger.error(
            "Engine does not accept BacktestConfig objects. "
            "Update core_functionality.three_month_backtest.run_configurable_backtest "
            "to support both config-name and BacktestConfig."
        )
        logger.error(f"Original error: {e}")
        raise


def run_fat_validation_command(args) -> int:
    """Run FAT validation command."""
    logger.info("Running Final Acceptance Tests (FAT) validation...")
    
    try:
        from core_functionality.fat_validation_system import FATValidationSystem
        
        fat_system = FATValidationSystem(args.config)
        results = fat_system.run_all_tests()
        
        overall_passed = results.get("overall", {}).get("passed", False)
        
        if overall_passed:
            logger.info("✅ FAT validation PASSED - System ready for controlled pilot")
            return EXIT_SUCCESS
        else:
            logger.error("❌ FAT validation FAILED - System not ready for production")
            return EXIT_ENGINE_FAILURE
            
    except Exception as e:
        logger.error(f"FAT validation failed: {e}")
        return EXIT_ENGINE_FAILURE


def main():
    """Main CLI function with subparsers."""
    parser = argparse.ArgumentParser(
        description="Configurable Backtest Runner",
        epilog="""
Examples:
  %(prog)s list
  %(prog)s create my_config --start-date 2024-01-01 --end-date 2024-12-31 --universe large_cap
  %(prog)s run 3_month
  %(prog)s run --start-date 2024-01-01 --end-date 2024-12-31 --universe custom --symbols AAPL MSFT
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose output with full tracebacks",
    )

    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")

    # Create subparsers for exclusive commands
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # List command
    list_parser = subparsers.add_parser("list", help="List available configurations")
    list_parser.add_argument(
        "--print-config",
        type=str,
        help="Print the contents of a specific configuration",
    )

    # Create command
    create_parser = subparsers.add_parser("create", help="Create a new configuration")
    create_parser.add_argument("name", help="Configuration name")

    # Walk-forward command
    wf_parser = subparsers.add_parser("walkforward", help="Run walk-forward backtest")
    wf_parser.add_argument("--years", type=int, default=3, help="Number of years to backtest")
    wf_parser.add_argument("--embargo", type=int, default=1, help="Embargo days between train/test")
    wf_parser.add_argument("--config", default="3_month", help="Base configuration name")
    
    # Report command
    report_parser = subparsers.add_parser("report", help="Generate backtest report")
    report_parser.add_argument("artifact", help="Run ID or artifact path")
    report_parser.add_argument("--format", choices=["html", "json", "csv"], default="html", help="Report format")
    
    # FAT validation command
    fat_parser = subparsers.add_parser("fat", help="Run Final Acceptance Tests (FAT) validation")
    fat_parser.add_argument("--config", default="config/fat_config.yaml", help="FAT configuration file")
    fat_parser.add_argument("--output", help="Output directory for artifacts")
    
    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate configuration")
    validate_parser.add_argument("config", help="Configuration name to validate")
    
    # Run command
    run_parser = subparsers.add_parser("run", help="Run a backtest")
    run_parser.add_argument(
        "config",
        nargs="?",
        default="3_month",
        help="Configuration name (default: 3_month)",
    )
    run_parser.add_argument(
        "--debug-save-intermediates",
        action="store_true",
        help="Save intermediate series (returns/signals/weights) to CSV for debugging",
    )
    run_parser.add_argument(
        "--compat-naive-dates",
        action="store_true",
        help="Pass naive datetimes to engine (temporary workaround for legacy engines)",
    )
    run_parser.add_argument(
        "--results-dir",
        type=str,
        help="Directory to save results (JSON, manifest, debug files)",
    )

    # Common arguments for create and run
    for subparser in [create_parser, run_parser]:
        # Date options
        subparser.add_argument(
            "--start-date",
            type=str,
            help="Start date (YYYY-MM-DD format, UTC timezone)",
        )

        subparser.add_argument(
            "--end-date", type=str, help="End date (YYYY-MM-DD format, UTC timezone)"
        )

        subparser.add_argument("--eval-days", type=int, help="Evaluation period in days")

        subparser.add_argument("--data-days", type=int, help="Data period in days")

        # Universe options
        subparser.add_argument(
            "--universe",
            type=str,
            choices=["large_cap", "mid_cap", "small_cap", "all", "custom"],
            help="Universe type",
        )

        subparser.add_argument("--max-symbols", type=int, help="Maximum number of symbols")

        subparser.add_argument("--symbols", nargs="+", help="Custom symbols (for custom universe)")

        subparser.add_argument("--sectors", nargs="+", help="Filter by sectors")

        subparser.add_argument("--exclude-sectors", nargs="+", help="Exclude sectors")

        # Parameter options
        subparser.add_argument("--target-vol", type=float, help="Target volatility (0.0-1.0)")

        subparser.add_argument(
            "--bps-cost", type=float, help="Transaction cost in basis points (>=0)"
        )

        subparser.add_argument("--per-name-cap", type=float, help="Per name cap (0.0-1.0)")

        subparser.add_argument("--cluster-cap", type=float, help="Cluster cap (0.0-1.0)")

        # Validation options
        subparser.add_argument(
            "--strict-validation",
            action="store_true",
            help="Error on extreme values; otherwise warn",
        )

    # Run-specific options
    run_parser.add_argument(
        "--save-config", action="store_true", help="Save the configuration to file"
    )

    run_parser.add_argument("--json-out", type=str, help="Output results to JSON file")

    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print resolved configuration without executing",
    )

    # Reproducibility controls
    run_parser.add_argument("--seed", type=int, help="Random seed for reproducible results")

    run_parser.add_argument(
        "--manifest-out",
        type=str,
        help="Output run manifest to file (args + git SHA + timestamp + config)",
    )

    run_parser.add_argument(
        "--fail-on-degenerate",
        action="store_true",
        help="Fail if both turnover and total return are ~0 across eval window",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Handle missing command
    if not args.command:
        parser.print_help()
        return EXIT_INVALID_ARGS

    # Route to appropriate command
    try:
        if args.command == "list":
            return list_configs_command(args)
        elif args.command == "create":
            return create_config_command(args)
        elif args.command == "run":
            return run_backtest_command(args)
        elif args.command == "fat":
            return run_fat_validation_command(args)
        else:
            logger.error(f"Unknown command: {args.command}")
            return EXIT_INVALID_ARGS

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        return EXIT_SUCCESS
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        if args.verbose:
            logger.exception("Full traceback:")
        return EXIT_ENGINE_FAILURE


if __name__ == "__main__":
    exit(main())
