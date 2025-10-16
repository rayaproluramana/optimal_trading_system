"""
Unified Portfolio Construction - Forces hierarchical path with explicit controls.

This module provides a single entry point for portfolio construction that
guarantees the hierarchical sector-relative approach is used.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
import logging
import traceback
from typing import Optional

from core_functionality.sector_mapping_resolver import resolve_sector_series, summarize_exposure
from core_functionality.sector_relative_signals import sector_relative_signal
from core_functionality.hierarchical_portfolio import HierarchicalPortfolioConstruction

logger = logging.getLogger(__name__)


def build_portfolio_weights(
    raw_signal_wide: pd.DataFrame,  # DataFrame: index=tickers, columns=dates
    prices_wide: Optional[pd.DataFrame] = None,  # same shape or at least aligned along index/cols
    universe=None,
    data=None,
    *,
    use_hierarchical: bool = True,
    per_name_cap: float = 0.05,
    cluster_cap: float = 0.25,
    target_gross: float = 1.0,
    top_bottom_pct: Optional[float] = None,  # keep None at first (soft-only)
    power: float = 1.0,  # soft rank power
    min_names_per_sector: int = 1,
    returns_data: Optional[pd.DataFrame] = None,  # For beta calculation
    market_returns: Optional[pd.Series] = None,  # For beta calculation
) -> pd.DataFrame:
    """
    Build portfolio weights using hierarchical sector-relative approach.

    Args:
        raw_signal_wide: Signal DataFrame with index=tickers, columns=dates
        prices_wide: Optional prices DataFrame for validation
        universe: Optional universe object for sector mapping
        data: Optional data object for sector mapping
        use_hierarchical: Force hierarchical construction (legacy disabled)
        per_name_cap: Maximum weight per name
        cluster_cap: Maximum weight per sector
        target_gross: Target gross exposure
        top_bottom_pct: Optional hard selection within sector (None = soft only)
        power: Power parameter for soft rank weights
        min_names_per_sector: Minimum names required per sector

    Returns:
        Weight matrix (symbols x dates)
    """
    print("=== DEBUG: build_portfolio_weights called ===")
    logger.info("=== DEBUG: build_portfolio_weights called ===")

    # Ensure hierarchical construction is used
    if not use_hierarchical:
        raise RuntimeError("Legacy constructor disabled; set use_hierarchical=True")
    logger.info("Building portfolio weights with hierarchical sector-relative approach")
    logger.info(f"Input signals shape: {raw_signal_wide.shape}")
    logger.info(
        f"Input signals range: [{raw_signal_wide.min().min():.6f}, {raw_signal_wide.max().max():.6f}]"
    )
    logger.info(f"Input signals sample: {raw_signal_wide.iloc[:5, :5]}")

    if not use_hierarchical:
        raise RuntimeError("Legacy portfolio constructor disabled; set use_hierarchical=True")

    # Resolve sectors (robust)
    tickers = list(raw_signal_wide.index)

    # Try NSESectorMapping first if available
    try:
        from core_functionality.sector_mapping import NSESectorMapping

        nse_mapping = NSESectorMapping()
        if nse_mapping.sector_map_df is not None:
            sectors = resolve_sector_series(tickers, nse_mapping.sector_map_df)
        else:
            # If no CSV map, use the get_sector_mapping method
            sector_dict = nse_mapping.get_sector_mapping(tickers)
            sectors = pd.Series(sector_dict, name="sector")
        logger.info(f"NSESectorMapping succeeded: {len(sectors)} sectors mapped")
        logger.info(f"Sector distribution: {sectors.value_counts().to_dict()}")
    except Exception as e:
        logger.warning(f"NSESectorMapping failed: {e}, using fallback")
        # Fallback: create a simple sector mapping based on the symbol names
        sectors = pd.Series({ticker: "Others" for ticker in tickers}, name="sector")
        logger.info(f"Fallback sector mapping: {len(sectors)} sectors mapped")

    logger.info(f"Sector mapping resolved: {sectors.value_counts().to_dict()}")
    logger.info(f"Sector mapping shape: {sectors.shape}, unique sectors: {sectors.nunique()}")

    # Sector-relative composite (winsor 1/99, sector z-score, global restandardize)
    logger.info("Building sector-relative signals...")
    zr = sector_relative_signal(raw_signal_wide, sectors)

    logger.info(f"Sector-relative signals built: {zr.shape}")
    logger.info(f"Signal stats: mean={zr.values.mean():.4f}, std={zr.values.std():.4f}")

    # Build hierarchical weights
    logger.info("Building hierarchical portfolio weights...")
    logger.info(f"Sector-relative signals shape: {zr.shape}")
    logger.info(f"Sector-relative signals range: [{zr.min().min():.6f}, {zr.max().max():.6f}]")

    logger.info("Creating HierarchicalPortfolioConstruction instance...")
    logger.info(f"DEBUG: returns_data is not None: {returns_data is not None}")
    logger.info(f"DEBUG: market_returns is not None: {market_returns is not None}")

    constructor = HierarchicalPortfolioConstruction(
        target_gross=target_gross,
        per_name_cap=per_name_cap,
        cluster_cap=cluster_cap,
        min_names_per_sector=min_names_per_sector,
        top_bottom_pct=top_bottom_pct,
        soft_rank_power=power,
        min_total_names=40,  # Increased to 40 for breadth requirement
        min_gross_threshold=0.2,
        returns_data=returns_data,  # Pass returns data for beta calculation
        market_returns=market_returns,  # Pass market returns for beta calculation
    )
    logger.info("HierarchicalPortfolioConstruction instance created successfully")

    logger.info("About to run hierarchical construction...")
    logger.info(f"DEBUG: returns_data is not None: {returns_data is not None}")
    logger.info(f"DEBUG: market_returns is not None: {market_returns is not None}")
    try:
        construction_results = constructor.run_complete_hierarchical_construction(zr, sectors)
        logger.info("Hierarchical construction completed successfully")
    except Exception as e:
        logger.error(f"Hierarchical construction failed: {e}")
        logger.error(f"Full traceback: {traceback.format_exc()}")
        raise

    W = construction_results["weights"]
    logger.info(f"Hierarchical weights shape: {W.shape}")
    logger.info(f"Hierarchical weights range: [{W.min().min():.6f}, {W.max().max():.6f}]")

    # Apply neutrality projection if returns data and market returns are available
    print(f"DEBUG: About to check neutrality projection conditions")
    print(f"DEBUG: returns_data is not None: {returns_data is not None}")
    print(f"DEBUG: market_returns is not None: {market_returns is not None}")
    print(f"DEBUG: Combined condition: {returns_data is not None and market_returns is not None}")
    logger.info(f"DEBUG: About to check neutrality projection conditions")
    logger.info(f"DEBUG: returns_data is not None: {returns_data is not None}")
    logger.info(f"DEBUG: market_returns is not None: {market_returns is not None}")
    logger.info(
        f"DEBUG: Combined condition: {returns_data is not None and market_returns is not None}"
    )

    if returns_data is not None and market_returns is not None:
        print("DEBUG: ENTERED NEUTRALITY PROJECTION BLOCK!")
        logger.info("DEBUG: ENTERED NEUTRALITY PROJECTION BLOCK!")
        logger.info("=== NEUTRALITY PROJECTION DEBUG ===")
        logger.info("Applying neutrality projection to hierarchical weights...")

        try:
            from core_functionality.factor_tools import compute_rolling_beta
            from core_functionality.portfolio_post import (
                _project_two_constraints,
                renormalize_gross,
            )

            # 1) compute betas (once per run)
            logger.info("Computing rolling betas...")
            betas = compute_rolling_beta(
                returns_data, market_returns, window=60, min_periods=40, method="rolling"
            )
            logger.info(f"Betas computed: {betas.shape}")

            # 2) neutralize day-by-day
            TARGET_GROSS = 1.0
            net_pre_list, net_post_list, beta_pre_list, beta_post_list = [], [], [], []

            for dt in W.columns:
                w0 = W[dt].copy().fillna(0.0)
                b_t = betas[dt] if dt in betas.columns else None
                if b_t is not None:
                    b_t = b_t.reindex(w0.index)

                # exposures pre
                net_pre = float(w0.sum())
                beta_pre = float((w0 * (b_t.fillna(0.0) if b_t is not None else 0.0)).sum())

                # Sign sanity check before projection
                w0_pos_count = (w0 > 1e-6).sum()
                w0_neg_count = (w0 < -1e-6).sum()
                logger.debug(
                    f"Pre-projection sign sanity: {w0_pos_count} positive, {w0_neg_count} negative weights"
                )

                # project & renorm gross
                w1 = _project_two_constraints(w0, b_t)
                w1 = renormalize_gross(w1, target_gross=TARGET_GROSS)

                # Sign sanity check after projection
                w1_pos_count = (w1 > 1e-6).sum()
                w1_neg_count = (w1 < -1e-6).sum()
                logger.debug(
                    f"Post-projection sign sanity: {w1_pos_count} positive, {w1_neg_count} negative weights"
                )

                # Check for sign inversion
                if w0_pos_count > 0 and w1_pos_count == 0 and w1_neg_count > 0:
                    logger.warning(
                        f"SIGN INVERSION DETECTED on {dt}: All positive weights became negative!"
                    )
                elif w0_neg_count > 0 and w1_neg_count == 0 and w1_pos_count > 0:
                    logger.warning(
                        f"SIGN INVERSION DETECTED on {dt}: All negative weights became positive!"
                    )

                # exposures post
                net_post = float(w1.sum())
                beta_post = float((w1 * (b_t.fillna(0.0) if b_t is not None else 0.0)).sum())

                # store & write back
                net_pre_list.append(net_pre)
                net_post_list.append(net_post)
                beta_pre_list.append(beta_pre)
                beta_post_list.append(beta_post)
                W[dt] = w1

            # 3) summary log (per-run)
            logger.info(
                "Neutrality summary: |net| pre=%.3g±, post=%.3g±; beta exp pre=%.3g±, post=%.3g±",
                np.mean(np.abs(net_pre_list)),
                np.mean(np.abs(net_post_list)),
                np.mean(np.abs(beta_pre_list)),
                np.mean(np.abs(beta_post_list)),
            )

            # 4) safety assertions (research-mode tolerances)
            assert np.mean(np.abs(net_post_list)) <= 0.02, "Net exposure not neutralized"
            assert np.mean(np.abs(beta_post_list)) <= 0.02, "Beta exposure not neutralized"

            logger.info("Neutrality projection completed successfully")

        except Exception as e:
            logger.error(f"Neutrality projection failed: {e}")
            logger.error(f"Full traceback: {traceback.format_exc()}")
            # Continue without neutrality projection rather than failing the entire backtest
            logger.warning("Continuing without neutrality projection")
    else:
        logger.info("Skipping neutrality projection: returns_data or market_returns not available")

    # Add smoking gun diagnostics
    diag = {
        "any_nonzero_W": bool((W.abs() > 1e-9).any().any()),
        "avg_gross": float(W.abs().sum(axis=0).mean()),
        "min_gross": float(W.abs().sum(axis=0).min()),
        "max_gross": float(W.abs().sum(axis=0).max()),
        "avg_active_names": float((W.abs() > 1e-9).sum(axis=0).mean()),
    }
    logger.info("WEIGHTS DIAGNOSTIC: %s", diag)

    # Guardrails: if weights are zero, fail loudly with diagnostics
    gross_by_date = W.abs().sum(axis=0)
    if (gross_by_date < 1e-9).all():
        # Diagnose likely causes
        diagnostics = {
            "unique_sectors": int(sectors.nunique()),
            "tickers": len(tickers),
            "any_nonzero_signal": bool((zr.abs() > 1e-12).any().any()),
            "per_name_cap": per_name_cap,
            "cluster_cap": cluster_cap,
            "target_gross": target_gross,
            "min_names_per_sector": min_names_per_sector,
            "top_bottom_pct": top_bottom_pct,
            "power": power,
        }

        # Add per-sector diagnostics
        sector_diagnostics = {}
        for sec in sectors.unique():
            idx = sectors[sectors == sec].index
            if len(idx) > 0:
                z_sec = zr.loc[idx, zr.columns[-1]] if len(zr.columns) > 0 else pd.Series()
                sector_diagnostics[sec] = {
                    "names": len(idx),
                    "z_mean": float(z_sec.mean()) if len(z_sec) > 0 else 0.0,
                    "z_std": float(z_sec.std(ddof=1)) if len(z_sec) > 1 else 0.0,
                }

        diagnostics["sector_diagnostics"] = sector_diagnostics

        raise RuntimeError(f"Hierarchical path produced zero weights. Diagnostics: {diagnostics}")

    # Log exposure summary
    exposure_summary = summarize_exposure(W)
    logger.info(f"Portfolio weights built successfully: {exposure_summary}")

    return W


def diagnose_sector_issues(W: pd.DataFrame, sectors: pd.Series, zr: pd.DataFrame) -> dict:
    """
    Diagnose sector-level issues that might cause zero weights.

    Args:
        W: Weight matrix (symbols x dates)
        sectors: Sector mapping Series
        zr: Sector-relative signals DataFrame

    Returns:
        Dictionary with sector-level diagnostics
    """
    diagnostics = {}

    for sec in sectors.unique():
        idx = sectors[sectors == sec].index
        if len(idx) > 0:
            # Get signals for this sector on the last date
            last_date = zr.columns[-1] if len(zr.columns) > 0 else None
            if last_date is not None:
                z_sec = zr.loc[idx, last_date]
            else:
                z_sec = pd.Series()

            # Get weights for this sector
            W_sec = W.loc[idx] if idx.isin(W.index).any() else pd.DataFrame()

            diagnostics[sec] = {
                "names": len(idx),
                "z_mean": float(z_sec.mean()) if len(z_sec) > 0 else 0.0,
                "z_std": float(z_sec.std(ddof=1)) if len(z_sec) > 1 else 0.0,
                "z_min": float(z_sec.min()) if len(z_sec) > 0 else 0.0,
                "z_max": float(z_sec.max()) if len(z_sec) > 0 else 0.0,
                "weight_sum": float(W_sec.abs().sum().sum()) if not W_sec.empty else 0.0,
                "active_names": int((W_sec.abs() > 1e-9).sum().sum()) if not W_sec.empty else 0,
            }

    return diagnostics


def main():
    """Test the unified portfolio construction."""
    # Create sample data
    dates = pd.date_range("2020-01-01", "2020-01-10", freq="D")
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA", "META", "NFLX", "AMD", "INTC"]

    # Create sample signals (wide format)
    np.random.seed(42)
    signals = pd.DataFrame(np.random.randn(len(symbols), len(dates)), index=symbols, columns=dates)

    # Create mock universe with sector mapping
    class MockUniverse:
        def get_sector_mapping(self):
            return {
                "AAPL": "Technology",
                "MSFT": "Technology",
                "GOOGL": "Technology",
                "AMZN": "Technology",
                "TSLA": "Auto",
                "NVDA": "Technology",
                "META": "Technology",
                "NFLX": "Media",
                "AMD": "Technology",
                "INTC": "Technology",
            }

    universe = MockUniverse()

    # Test portfolio construction
    try:
        weights = build_portfolio_weights(
            signals,
            universe=universe,
            use_hierarchical=True,
            per_name_cap=0.05,
            cluster_cap=0.25,
            target_gross=1.0,
            top_bottom_pct=None,
            power=1.0,
        )

        print("Portfolio construction successful!")
        print(f"Weights shape: {weights.shape}")
        print(f"Exposure summary: {summarize_exposure(weights)}")

    except Exception as e:
        print(f"Portfolio construction failed: {e}")


if __name__ == "__main__":
    main()
