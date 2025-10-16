"""
Real Data Enforcer - Prevents mock/synthetic data usage in production.
"""

import os
import logging
import pandas as pd
from typing import Any, Dict

logger = logging.getLogger(__name__)


class RealDataEnforcer:
    """Enforces real data usage and prevents mock data in production."""

    def __init__(self):
        """Initialize the real data enforcer."""
        self.production_env = os.getenv("PRODUCTION_ENV", "0") == "1"
        self.require_real = os.getenv("REQUIRE_REAL_DATA", "1") == "1"
        self.ci_check = os.getenv("CI_INVARIANTS_CHECK", "0") == "1"

        # Log enforcement status
        if self.production_env:
            logger.info("🏭 Production environment detected - real data only")
        if self.require_real:
            logger.info("🔒 Real data requirement enforced")
        if self.ci_check:
            logger.info("🧪 CI invariants check active - real data only")

    def validate_data_mode(self, mode: str) -> None:
        """Validate that data mode is real data only."""
        if mode.lower() in ["mock", "sandbox", "synthetic", "fake", "dummy"]:
            error_msg = f"Mock data mode '{mode}' not allowed in real data system"
            logger.error(f"❌ {error_msg}")
            raise RuntimeError(error_msg)

        if mode.lower() != "real":
            logger.warning(f"⚠️ Non-standard data mode '{mode}' - ensure it uses real data")

    def validate_adapter_type(self, adapter_class_name: str) -> None:
        """Validate that adapter is not a mock adapter."""
        mock_indicators = ["mock", "synthetic", "fake", "dummy", "sandbox", "test"]

        for indicator in mock_indicators:
            if indicator.lower() in adapter_class_name.lower():
                error_msg = f"Mock adapter '{adapter_class_name}' not allowed in real data system"
                logger.error(f"❌ {error_msg}")
                raise RuntimeError(error_msg)

    def validate_data_quality(self, data: Any, source: str = "unknown") -> None:
        """Validate that data appears to be real market data."""
        if data is None:
            raise ValueError(f"Null data from {source} - real data required")

        # Check for obvious synthetic patterns
        if hasattr(data, "shape") and data.shape[0] == 0:
            raise ValueError(f"Empty data from {source} - real data required")

        # Additional validation can be added here
        logger.debug(f"✅ Data quality validated for {source}")

    def enforce_real_data_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Enforce real data configuration."""
        if not config:
            config = {}

        # Ensure data mode is real
        if "data" not in config:
            config["data"] = {}

        if "mode" not in config["data"]:
            config["data"]["mode"] = "real"
        else:
            self.validate_data_mode(config["data"]["mode"])

        # Add real data enforcement flags
        config["data"]["require_real"] = True
        config["data"]["no_mock_fallback"] = True

        logger.info("✅ Real data configuration enforced")
        return config

    def check_environment_compliance(self) -> None:
        """Check that environment is compliant with real data requirements."""
        violations = []

        # Check for mock data environment variables
        mock_env_vars = [
            "USE_MOCK_DATA",
            "ENABLE_SYNTHETIC",
            "ALLOW_FAKE_DATA",
            "MOCK_MODE",
            "SANDBOX_MODE",
            "TEST_DATA_MODE",
        ]

        for var in mock_env_vars:
            if os.getenv(var, "").lower() in ["1", "true", "yes", "on"]:
                violations.append(f"Mock data environment variable {var} is enabled")

        # Check for real data requirements
        if self.require_real and not self.production_env:
            logger.warning("⚠️ Real data required but not in production environment")

        if violations:
            error_msg = f"Environment violations detected: {'; '.join(violations)}"
            logger.error(f"❌ {error_msg}")
            raise RuntimeError(error_msg)

        logger.info("✅ Environment compliance check passed")

    def log_data_source(self, source: str, data_type: str = "market") -> None:
        """Log data source for audit trail."""
        logger.info(f"📊 Using real {data_type} data from: {source}")

        # In production, log to audit trail
        if self.production_env:
            audit_msg = (
                f"REAL_DATA_SOURCE: {source} | TYPE: {data_type} | TIMESTAMP: {pd.Timestamp.now()}"
            )
            logger.info(f"🔍 AUDIT: {audit_msg}")


# Global enforcer instance
_real_data_enforcer = RealDataEnforcer()


def enforce_real_data_only():
    """Global function to enforce real data only."""
    _real_data_enforcer.check_environment_compliance()
    return _real_data_enforcer


def validate_real_data_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and enforce real data configuration."""
    return _real_data_enforcer.enforce_real_data_config(config)


def log_real_data_source(source: str, data_type: str = "market") -> None:
    """Log real data source for audit trail."""
    _real_data_enforcer.log_data_source(source, data_type)
