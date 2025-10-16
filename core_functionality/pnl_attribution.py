from __future__ import annotations

# Thin shim module to provide stable entrypoints for attribution runners.
# It forwards to the UTC-hardened implementations in pnl_attribution_analysis.

from core_functionality.pnl_attribution_analysis import (
    PnLAttributionAnalysis as _PnLAttributionAnalysis,
    run_complete_attribution as _run_complete_attribution,
)


class PnLAttributionAnalysis(_PnLAttributionAnalysis):
    # Inherit all behavior; class method run_complete_attribution exists upstream
    pass


def run_complete_attribution(
    strategy_returns,
    factor_returns=None,
    exposures=None,
    prices=None,
    *args,
    **kwargs,
):
    """Module-level wrapper maintained for legacy runners."""
    return _run_complete_attribution(
        strategy_returns=strategy_returns,
        factor_returns=factor_returns,
        exposures=exposures,
        prices=prices,
        *args,
        **kwargs,
    )
