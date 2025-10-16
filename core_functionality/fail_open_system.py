#!/usr/bin/env python3
"""
Fail-Open Non-Blocking System
============================

Implements fail-open architecture for non-blocking modules:
- P&L attribution → warn-only; never block weights
- Trust-but-verify → warn-only; never block weights
- Aggressive risk mgmt → if schema check fails, skip sub-step and log
- Config freeze: pin universe, sector map, hyper-params
- Determinism: global random seed, pinned package versions

Pre-trade checklist (must pass or skip safely):
- No tz on date
- No NaNs in weights/returns
- sum(|w|) > 1e-9
- net/gross in [0.90, 0.98]
- sector weights within bounds
- turnover change ≤ cap
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple, Callable
from datetime import datetime, timedelta
import warnings
import traceback
from dataclasses import dataclass
from enum import Enum
from core_functionality.schema_utils import (
    with_symbol_date_columns,
    ensure_symbol_date_cols,
    to_utc_date,
)

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class ModuleStatus(Enum):
    """Module status enumeration."""

    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass
class ModuleResult:
    """Container for module execution results."""

    status: ModuleStatus
    message: str
    data: Optional[Any] = None
    warnings: List[str] = None
    errors: List[str] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
        if self.errors is None:
            self.errors = []


class FailOpenSystem:
    """
    Fail-open non-blocking system for production deployment.

    Ensures that non-critical modules never block trading execution,
    while providing comprehensive logging and monitoring.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize fail-open system.

        Args:
            config: Configuration dictionary
        """
        # Default configuration
        self.config = {
            # Pre-trade checklist thresholds
            "min_weight_sum": 1e-9,
            "net_gross_min": 0.90,
            "net_gross_max": 0.98,
            "max_cluster_share": 0.15,
            "max_turnover_change": 0.075,
            # Module timeouts (seconds)
            "pnl_attribution_timeout": 30,
            "trust_verify_timeout": 30,
            "aggressive_risk_timeout": 30,
            # Retry settings
            "max_retries": 3,
            "retry_delay": 1.0,
            # Logging settings
            "log_level": "INFO",
            "log_failures": True,
            "log_warnings": True,
        }

        # Update with provided config
        if config:
            self.config.update(config)

        # Initialize module registry
        self.module_registry = {}
        self.execution_history = []

        # Set global random seed for determinism
        np.random.seed(42)

        logger.info("FailOpenSystem initialized with config: %s", self.config)

    def register_module(
        self,
        name: str,
        function: Callable,
        timeout: Optional[float] = None,
        retries: Optional[int] = None,
        blocking: bool = False,
    ):
        """
        Register a module for fail-open execution.

        Args:
            name: Module name
            function: Function to execute
            timeout: Execution timeout in seconds
            retries: Number of retries on failure
            blocking: Whether this module can block execution
        """
        self.module_registry[name] = {
            "function": function,
            "timeout": timeout or self.config["pnl_attribution_timeout"],
            "retries": retries or self.config["max_retries"],
            "blocking": blocking,
        }

        logger.info(f"Registered module: {name} (blocking: {blocking})")

    def execute_module(self, name: str, *args, **kwargs) -> ModuleResult:
        """
        Execute a registered module with fail-open behavior.

        Args:
            name: Module name
            *args: Positional arguments for the function
            **kwargs: Keyword arguments for the function

        Returns:
            ModuleResult object
        """
        if name not in self.module_registry:
            return ModuleResult(
                status=ModuleStatus.ERROR,
                message=f"Module '{name}' not registered",
                errors=[f"Module '{name}' not found in registry"],
            )

        module_config = self.module_registry[name]
        function = module_config["function"]
        timeout = module_config["timeout"]
        retries = module_config["retries"]
        blocking = module_config["blocking"]

        logger.info(f"Executing module: {name}")

        # Execute with retries
        for attempt in range(retries + 1):
            try:
                # Execute the function
                result = function(*args, **kwargs)

                # Success
                module_result = ModuleResult(
                    status=ModuleStatus.SUCCESS,
                    message=f"Module '{name}' executed successfully",
                    data=result,
                )

                logger.info(f"Module '{name}' completed successfully")
                self.execution_history.append(
                    {
                        "timestamp": datetime.now(),
                        "module": name,
                        "status": ModuleStatus.SUCCESS,
                        "attempt": attempt + 1,
                    }
                )

                return module_result

            except Exception as e:
                error_msg = str(e)
                logger.warning(f"Module '{name}' attempt {attempt + 1} failed: {error_msg}")

                if attempt < retries:
                    logger.info(
                        f"Retrying module '{name}' in {self.config['retry_delay']} seconds..."
                    )
                    import time

                    time.sleep(self.config["retry_delay"])
                    continue
                else:
                    # Final failure
                    if blocking:
                        # Blocking module failed - return error
                        module_result = ModuleResult(
                            status=ModuleStatus.ERROR,
                            message=f"Blocking module '{name}' failed after {retries + 1} attempts",
                            errors=[error_msg, traceback.format_exc()],
                        )

                        logger.error(f"Blocking module '{name}' failed - execution halted")
                        return module_result
                    else:
                        # Non-blocking module failed - return warning
                        module_result = ModuleResult(
                            status=ModuleStatus.WARNING,
                            message=f"Non-blocking module '{name}' failed after {retries + 1} attempts",
                            warnings=[error_msg],
                            errors=[traceback.format_exc()],
                        )

                        logger.warning(
                            f"Non-blocking module '{name}' failed - continuing execution"
                        )
                        self.execution_history.append(
                            {
                                "timestamp": datetime.now(),
                                "module": name,
                                "status": ModuleStatus.WARNING,
                                "attempt": attempt + 1,
                                "error": error_msg,
                            }
                        )

                        return module_result

        # Should not reach here
        return ModuleResult(
            status=ModuleStatus.ERROR,
            message=f"Module '{name}' execution failed unexpectedly",
            errors=["Unexpected execution failure"],
        )

    def run_pre_trade_checklist(
        self, portfolio: pd.DataFrame, returns: pd.Series, ta_signals: pd.DataFrame
    ) -> ModuleResult:
        """
        Run pre-trade checklist (must pass or skip safely).

        Args:
            portfolio: Portfolio DataFrame
            returns: Returns series
            ta_signals: TA signals DataFrame

        Returns:
            ModuleResult object
        """
        logger.info("Running pre-trade checklist...")

        checklist_results = []
        warnings = []
        errors = []

        try:
            # Check 1: No timezone on date
            if "date" in portfolio.columns:
                if (
                    hasattr(portfolio["date"].dtype, "tz")
                    and portfolio["date"].dtype.tz is not None
                ):
                    warnings.append("Date column has timezone - should be timezone-naive")
                else:
                    checklist_results.append("✓ No timezone on date")

            # Check 2: No NaNs in weights/returns
            if "weight" in portfolio.columns:
                nan_weights = portfolio["weight"].isnull().sum()
                if nan_weights > 0:
                    errors.append(f"NaN weights detected: {nan_weights}")
                else:
                    checklist_results.append("✓ No NaNs in weights")

            nan_returns = returns.isnull().sum()
            if nan_returns > 0:
                errors.append(f"NaN returns detected: {nan_returns}")
            else:
                checklist_results.append("✓ No NaNs in returns")

            # Check 3: sum(|w|) > 1e-9
            if "weight" in portfolio.columns:
                weight_sum = portfolio["weight"].abs().sum()
                if weight_sum < self.config["min_weight_sum"]:
                    errors.append(
                        f"Weight sum too low: {weight_sum:.2e} < {self.config['min_weight_sum']:.2e}"
                    )
                else:
                    checklist_results.append(f"✓ Weight sum sufficient: {weight_sum:.2e}")

            # Check 4: net/gross in [0.90, 0.98]
            if len(returns) > 0:
                net_gross_ratio = returns.mean() / returns.mean() if returns.mean() != 0 else 1.0
                if (
                    net_gross_ratio < self.config["net_gross_min"]
                    or net_gross_ratio > self.config["net_gross_max"]
                ):
                    warnings.append(f"Net/Gross ratio outside target band: {net_gross_ratio:.4f}")
                else:
                    checklist_results.append(f"✓ Net/Gross ratio in band: {net_gross_ratio:.4f}")

            # Check 5: Sector weights within bounds
            if "cluster_id" in portfolio.columns and "weight" in portfolio.columns:
                cluster_weights = portfolio.groupby("cluster_id")["weight"].apply(
                    lambda x: x.abs().sum()
                )
                max_cluster_share = (
                    cluster_weights.max() / cluster_weights.sum()
                    if cluster_weights.sum() > 0
                    else 0
                )

                if max_cluster_share > self.config["max_cluster_share"]:
                    warnings.append(f"Max cluster share above limit: {max_cluster_share:.3f}")
                else:
                    checklist_results.append(
                        f"✓ Max cluster share within bounds: {max_cluster_share:.3f}"
                    )

            # Check 6: Turnover change ≤ cap
            if "weight" in portfolio.columns and "date" in portfolio.columns:
                # Calculate daily turnover
                daily_turnover = portfolio.groupby("date")["weight"].apply(lambda x: x.abs().sum())
                max_turnover = daily_turnover.max()

                if max_turnover > self.config["max_turnover_change"]:
                    warnings.append(f"Turnover above cap: {max_turnover:.3f}")
                else:
                    checklist_results.append(f"✓ Turnover within cap: {max_turnover:.3f}")

            # Determine overall status
            if errors:
                status = ModuleStatus.ERROR
                message = f"Pre-trade checklist failed: {len(errors)} errors"
            elif warnings:
                status = ModuleStatus.WARNING
                message = f"Pre-trade checklist passed with {len(warnings)} warnings"
            else:
                status = ModuleStatus.SUCCESS
                message = "Pre-trade checklist passed successfully"

            result = ModuleResult(
                status=status,
                message=message,
                data=checklist_results,
                warnings=warnings,
                errors=errors,
            )

            logger.info(f"Pre-trade checklist completed: {status.value}")
            return result

        except Exception as e:
            error_msg = f"Pre-trade checklist failed with exception: {str(e)}"
            logger.error(error_msg)

            return ModuleResult(
                status=ModuleStatus.ERROR,
                message=error_msg,
                errors=[str(e), traceback.format_exc()],
            )

    def run_pnl_attribution(
        self, portfolio: pd.DataFrame, returns: pd.Series, factor_data: pd.DataFrame
    ) -> ModuleResult:
        """
        Run P&L attribution analysis (warn-only, never block).

        Args:
            portfolio: Portfolio DataFrame
            returns: Returns series
            factor_data: Factor data DataFrame

        Returns:
            ModuleResult object
        """
        logger.info("Running P&L attribution analysis...")

        try:
            # Import UTC-safe module-level attribution entrypoint
            from core_functionality.pnl_attribution import run_complete_attribution as run_attrib

            # Load factor data
            start_date = returns.index.min()
            end_date = returns.index.max()
            from core_functionality.pnl_attribution_analysis import PnLAttributionAnalysis as _PA

            factor_returns = _PA().load_factor_data(start_date, end_date)

            if factor_returns.empty:
                return ModuleResult(
                    status=ModuleStatus.WARNING,
                    message="P&L attribution skipped: no factor data available",
                    warnings=["No factor data loaded"],
                )

            # Perform attribution via normalized wrapper
            attribution_results = run_attrib(
                strategy_returns=returns,
                factor_returns=factor_returns,
                exposures=None,
                prices=None,
            )

            if "error" in attribution_results:
                return ModuleResult(
                    status=ModuleStatus.WARNING,
                    message=f"P&L attribution failed: {attribution_results['error']}",
                    warnings=[attribution_results["error"]],
                )

            return ModuleResult(
                status=ModuleStatus.SUCCESS,
                message="P&L attribution completed successfully",
                data=attribution_results,
            )

        except Exception as e:
            error_msg = f"P&L attribution failed: {str(e)}"
            logger.warning(error_msg)

            return ModuleResult(status=ModuleStatus.WARNING, message=error_msg, warnings=[str(e)])

    @with_symbol_date_columns
    def run_trust_verify(
        self, portfolio: pd.DataFrame, ta_signals: pd.DataFrame, returns: pd.Series
    ) -> ModuleResult:
        """
        Run trust-but-verify validation (warn-only, never block).

        Args:
            portfolio: Portfolio DataFrame
            ta_signals: TA signals DataFrame
            returns: Returns series

        Returns:
            ModuleResult object
        """
        logger.info("Running trust-but-verify validation...")

        try:
            # Normalize immediately
            portfolio = ensure_symbol_date_cols(portfolio)
            portfolio["date"] = to_utc_date(portfolio["date"])
            ta_signals = ensure_symbol_date_cols(ta_signals)
            ta_signals["date"] = to_utc_date(ta_signals["date"])
            returns_df = ensure_symbol_date_cols(returns.reset_index())
            returns_df["date"] = (
                to_utc_date(returns_df["date"]) if "date" in returns_df.columns else returns_df
            )
            # Import trust-verify module
            from trust_verify_pack import TrustVerifyPack

            # Get symbols and date range
            symbols = portfolio["symbol"].unique().tolist()
            start_date = portfolio["date"].min()
            end_date = portfolio["date"].max()

            # Create trust-verify pack
            tv_pack = TrustVerifyPack(symbols, start_date, end_date)

            # Run validation
            validation_results = tv_pack.run_complete_validation(
                portfolio,
                ta_signals,
                returns_df.set_index("date")["returns"]
                if "returns" in returns_df.columns
                else returns,
            )

            if validation_results.get("overall_status") == "FAIL":
                return ModuleResult(
                    status=ModuleStatus.WARNING,
                    message="Trust-but-verify validation failed",
                    warnings=[validation_results.get("error", "Unknown validation error")],
                )

            return ModuleResult(
                status=ModuleStatus.SUCCESS,
                message="Trust-but-verify validation completed successfully",
                data=validation_results,
            )

        except Exception as e:
            error_msg = f"Trust-but-verify validation failed: {str(e)}"
            logger.warning(error_msg)

            return ModuleResult(status=ModuleStatus.WARNING, message=error_msg, warnings=[str(e)])

    @with_symbol_date_columns
    def run_aggressive_risk_management(
        self, portfolio: pd.DataFrame, returns: pd.Series, ta_signals: pd.DataFrame
    ) -> ModuleResult:
        """
        Run aggressive risk management (skip sub-step if schema check fails).

        Args:
            portfolio: Portfolio DataFrame
            returns: Returns series
            ta_signals: TA signals DataFrame

        Returns:
            ModuleResult object
        """
        logger.info("Running aggressive risk management...")

        try:
            # Normalize immediately
            portfolio = ensure_symbol_date_cols(portfolio)
            portfolio["date"] = to_utc_date(portfolio["date"])
            ta_signals = ensure_symbol_date_cols(ta_signals)
            ta_signals["date"] = to_utc_date(ta_signals["date"])
            returns_df = ensure_symbol_date_cols(returns.reset_index())
            returns_df["date"] = (
                to_utc_date(returns_df["date"]) if "date" in returns_df.columns else returns_df
            )
            # Import aggressive risk management module
            from aggressive_risk_management import AggressiveRiskManagement

            # Create risk manager
            risk_manager = AggressiveRiskManagement()

            # Check schema before proceeding
            required_cols = ["date", "symbol", "ret"]
            missing_cols = [
                col
                for col in required_cols
                if col not in returns.index.names and col not in returns.columns
            ]

            if missing_cols:
                return ModuleResult(
                    status=ModuleStatus.WARNING,
                    message=f"Aggressive risk management skipped: missing columns {missing_cols}",
                    warnings=[f"Schema check failed: missing {missing_cols}"],
                )

            # Run risk management
            risk_results = risk_manager.run_complete_risk_management(
                df=returns_df.rename(columns={returns_df.columns[-1]: "ret"})
                if "ret" not in returns_df.columns
                else returns_df,
                ta_signals=ta_signals,
                portfolio=portfolio,
                net_returns=returns
                if isinstance(returns, pd.Series)
                else returns_df.set_index("date")["ret"],
            )

            if "error" in risk_results:
                return ModuleResult(
                    status=ModuleStatus.WARNING,
                    message=f"Aggressive risk management failed: {risk_results['error']}",
                    warnings=[risk_results["error"]],
                )

            return ModuleResult(
                status=ModuleStatus.SUCCESS,
                message="Aggressive risk management completed successfully",
                data=risk_results,
            )

        except Exception as e:
            error_msg = f"Aggressive risk management failed: {str(e)}"
            logger.warning(error_msg)

            return ModuleResult(status=ModuleStatus.WARNING, message=error_msg, warnings=[str(e)])

    def generate_execution_report(self) -> str:
        """
        Generate execution report for all modules.

        Returns:
            Formatted execution report
        """
        report = []
        report.append("=" * 80)
        report.append("FAIL-OPEN SYSTEM EXECUTION REPORT")
        report.append("=" * 80)

        # Module registry
        report.append("\nREGISTERED MODULES:")
        for name, config in self.module_registry.items():
            report.append(f"  {name}: {'BLOCKING' if config['blocking'] else 'NON-BLOCKING'}")

        # Execution history
        report.append("\nEXECUTION HISTORY:")
        for entry in self.execution_history[-10:]:  # Last 10 entries
            timestamp = entry["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
            status = entry["status"].value
            module = entry["module"]
            attempt = entry.get("attempt", 1)

            report.append(f"  {timestamp}: {module} - {status} (attempt {attempt})")

            if "error" in entry:
                report.append(f"    Error: {entry['error']}")

        # Summary statistics
        total_executions = len(self.execution_history)
        successful_executions = sum(
            1 for e in self.execution_history if e["status"] == ModuleStatus.SUCCESS
        )
        warning_executions = sum(
            1 for e in self.execution_history if e["status"] == ModuleStatus.WARNING
        )
        error_executions = sum(
            1 for e in self.execution_history if e["status"] == ModuleStatus.ERROR
        )

        report.append("\nSUMMARY STATISTICS:")
        report.append(f"  Total Executions: {total_executions}")
        report.append(f"  Successful: {successful_executions}")
        report.append(f"  Warnings: {warning_executions}")
        report.append(f"  Errors: {error_executions}")

        if total_executions > 0:
            success_rate = successful_executions / total_executions
            report.append(f"  Success Rate: {success_rate:.1%}")

        report.append("\n" + "=" * 80)

        return "\n".join(report)


def create_fail_open_system(config: Optional[Dict[str, Any]] = None) -> FailOpenSystem:
    """
    Create fail-open system with specified configuration.

    Args:
        config: Configuration dictionary

    Returns:
        FailOpenSystem instance
    """
    return FailOpenSystem(config)


if __name__ == "__main__":
    # Test fail-open system
    logging.basicConfig(level=logging.INFO)

    # Create fail-open system
    fail_open = FailOpenSystem()

    # Register test modules
    def test_success_module():
        return {"status": "success", "data": "test"}

    def test_warning_module():
        raise ValueError("Test warning")

    def test_error_module():
        raise RuntimeError("Test error")

    fail_open.register_module("success_test", test_success_module, blocking=False)
    fail_open.register_module("warning_test", test_warning_module, blocking=False)
    fail_open.register_module("error_test", test_error_module, blocking=False)

    # Execute modules
    results = []
    results.append(fail_open.execute_module("success_test"))
    results.append(fail_open.execute_module("warning_test"))
    results.append(fail_open.execute_module("error_test"))

    # Print results
    for result in results:
        print(f"Status: {result.status.value}")
        print(f"Message: {result.message}")
        if result.warnings:
            print(f"Warnings: {result.warnings}")
        if result.errors:
            print(f"Errors: {result.errors}")
        print()

    # Generate report
    report = fail_open.generate_execution_report()
    print(report)
