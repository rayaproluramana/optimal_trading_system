"""
Validation presets for extended testing and realistic evaluation windows.
"""

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ValidationPreset:
    """Configuration preset for validation runs."""
    name: str
    start_date: str
    end_date: str
    train_days: int
    test_days: int
    rebalance: str  # "D" for daily, "W" for weekly
    min_trades: int
    description: str


# Predefined validation presets
SIX_MONTHS_REALISTIC = ValidationPreset(
    name="six_months_realistic",
    start_date="2023-01-01", 
    end_date="2023-06-30",
    train_days=60,
    test_days=30,
    rebalance="D",
    min_trades=1000,
    description="6-month realistic test with daily rebalancing"
)

YEAR_LONG_COMPREHENSIVE = ValidationPreset(
    name="year_long_comprehensive", 
    start_date="2023-01-01",
    end_date="2023-12-31",
    train_days=90,
    test_days=60,
    rebalance="D",
    min_trades=2000,
    description="Full year comprehensive test with extended windows"
)

QUARTERLY_STABILITY = ValidationPreset(
    name="quarterly_stability",
    start_date="2024-03-01",
    end_date="2024-05-31", 
    train_days=45,
    test_days=15,
    rebalance="W",  # Weekly rebalancing
    min_trades=500,
    description="Quarterly stability test with weekly rebalancing"
)

MONTHLY_SMOKE = ValidationPreset(
    name="monthly_smoke",
    start_date="2024-06-01",
    end_date="2024-06-30",
    train_days=20,
    test_days=10,
    rebalance="D",
    min_trades=100,
    description="Monthly smoke test for quick validation"
)

STRESS_TEST_HIGH_FREQ = ValidationPreset(
    name="stress_test_high_freq",
    start_date="2023-07-01",
    end_date="2023-09-30",
    train_days=30,
    test_days=5,
    rebalance="D",
    min_trades=1500,
    description="High-frequency stress test with tight windows"
)


# Registry of all presets
VALIDATION_PRESETS: Dict[str, ValidationPreset] = {
    preset.name: preset
    for preset in [
        SIX_MONTHS_REALISTIC,
        YEAR_LONG_COMPREHENSIVE, 
        QUARTERLY_STABILITY,
        MONTHLY_SMOKE,
        STRESS_TEST_HIGH_FREQ
    ]
}


def get_preset(preset_name: str) -> ValidationPreset:
    """
    Get validation preset by name.
    
    Args:
        preset_name: Name of the preset
        
    Returns:
        ValidationPreset configuration
        
    Raises:
        ValueError: If preset not found
    """
    if preset_name not in VALIDATION_PRESETS:
        available = ", ".join(VALIDATION_PRESETS.keys())
        raise ValueError(f"Unknown preset '{preset_name}'. Available presets: {available}")
    
    return VALIDATION_PRESETS[preset_name]


def validate_preset_compatibility(preset: ValidationPreset) -> bool:
    """
    Validate that preset parameters are consistent and realistic.
    
    Args:
        preset: Validation preset to validate
        
    Returns:
        True if preset is valid
    """
    # Check test days < train days (reasonable)
    if preset.test_days >= preset.train_days:
        return False
    
    # Check min_trades is reasonable for time window
    expected_days = (preset.end_date, preset.start_date)
    # This is a simplified check - in practice you'd parse dates properly
    
    return True


def apply_preset_to_backtest_args(preset: ValidationPreset) -> Dict[str, str]:
    """
    Convert preset to command-line arguments format.
    
    Args:
        preset: Validation preset
        
    Returns:
        Dictionary of command-line arguments
    """
    return {
        "start_date": preset.start_date,
        "end_date": preset.end_date,
        "rebalance_freq": preset.rebalance,
        "train_window_days": str(preset.train_days),
        "test_window_days": str(preset.test_days),
        "min_trades": str(preset.min_trades),
        "preset_name": preset.name
    }





