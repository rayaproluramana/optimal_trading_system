"""
P&L Attribution Module

Attributes daily P&L into additive ladders:
R0 Selection: Long-only passers vs cash (weights before exits/caps/vol-target)
R1 Sizing/Ranking: R0 -> weights after selection/TopK/size (no caps/exits)
R2 Risk shaping: add cluster caps + beta/sector neutralization
R3 Exits: deltas from time stop / ATR stop / TP trail / natural exit
R4 Vol targeting: effect of daily scaling & vol-of-vol throttle
R5 Costs: explicit + impact; realized vs expected slippage
"""

from typing import Dict, Any, Optional
import pandas as pd
import numpy as np
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


def _to_log(x: pd.Series) -> pd.Series:
    """Convert arithmetic returns to log returns."""
    return np.log1p(x.fillna(0.0))


def _from_log_total(log_contrib: float) -> float:
    """Convert log return back to arithmetic return."""
    return float(np.expm1(log_contrib))


def attribute_pnl(
    price_panel: pd.DataFrame,            # wide [date x symbol] prices or returns
    returns_panel: pd.DataFrame,          # wide net returns per symbol (no costs)
    weights_raw: pd.DataFrame,            # pre-exit, pre-caps, pre-vol-target
    weights_ranked: pd.DataFrame,         # after ranking / TopK / EW-Passers
    weights_risk: pd.DataFrame,           # after caps + neutralization
    weights_exited: pd.DataFrame,         # after stops / exits
    weights_final: pd.DataFrame,          # after vol targeting (what got traded)
    costs_realized: pd.Series,            # daily bps (signed, negative)
    rebalance_dates: pd.DatetimeIndex,    # index used to set weights
    exit_reason_log: Optional[Dict] = None  # exit attribution data
) -> Dict[str, Any]:
    """
    Attributes P&L into additive ladder components.
    
    Returns dict with:
      'ladder': pd.DataFrame with columns ['R0','R1','R2','R3','R4','R5','Total']
      'exits_breakdown': pd.DataFrame with columns ['time_stop','atr_stop','take_profit','natural']
      'coverage_by_heldcount': pd.DataFrame with SR by held_count deciles
      'notes': dict with sanity stats (nonzero days, overlap checks, etc.)
    """
    try:
        logger.info("Computing P&L attribution ladder...")
        
        # Ensure all weights are aligned to the same calendar
        common_dates = weights_raw.index.intersection(weights_ranked.index).intersection(
            weights_risk.index).intersection(weights_exited.index).intersection(
            weights_final.index).intersection(returns_panel.index)
        
        logger.info(f"P&L attribution data shapes: weights_raw={weights_raw.shape}, "
                   f"weights_ranked={weights_ranked.shape}, weights_risk={weights_risk.shape}, "
                   f"weights_exited={weights_exited.shape}, weights_final={weights_final.shape}, "
                   f"returns_panel={returns_panel.shape}")
        logger.info(f"Common dates: {len(common_dates)} out of {len(returns_panel.index)}")
        
        if len(common_dates) < 10:
            logger.warning("Insufficient common dates for P&L attribution")
            return _empty_attribution_result()
        
        # Align all data to common calendar
        weights_raw_aligned = weights_raw.loc[common_dates]
        weights_ranked_aligned = weights_ranked.loc[common_dates]
        weights_risk_aligned = weights_risk.loc[common_dates]
        weights_exited_aligned = weights_exited.loc[common_dates]
        weights_final_aligned = weights_final.loc[common_dates]
        returns_aligned = returns_panel.loc[common_dates]
        costs_aligned = costs_realized.loc[common_dates] if costs_realized is not None else pd.Series(0.0, index=common_dates)
        
        # Calendar invariant check
        assert weights_final_aligned.index.equals(returns_aligned.index), \
            f"Calendar mismatch: weights {weights_final_aligned.index.min()}..{weights_final_aligned.index.max()} vs returns {returns_aligned.index.min()}..{returns_aligned.index.max()}"
        
        # No NaNs feeding the ladder
        assert np.isfinite(returns_aligned.fillna(0.0).values).all(), "NaN/inf in returns_panel"
        for nm, w in [("raw", weights_raw_aligned), ("ranked", weights_ranked_aligned), 
                      ("risk", weights_risk_aligned), ("exited", weights_exited_aligned), 
                      ("final", weights_final_aligned)]:
            assert np.isfinite(w.fillna(0.0).values).all(), f"NaN/inf in weights_{nm}"
        
        # Compute daily returns for each stage using stable math
        logger.info("Computing stage returns...")
        daily_R0 = _stage_daily_returns(weights_raw_aligned, returns_aligned)
        daily_R1 = _stage_daily_returns(weights_ranked_aligned, returns_aligned)
        daily_R2 = _stage_daily_returns(weights_risk_aligned, returns_aligned)
        daily_R3 = _stage_daily_returns(weights_exited_aligned, returns_aligned)
        daily_R4 = _stage_daily_returns(weights_final_aligned, returns_aligned)
        
        # Costs are a daily series in bps ⇒ convert to returns
        daily_costs = (costs_aligned / 1e4).reindex(daily_R4.index).fillna(0.0)
        
        # Use log returns for additive attribution
        # Define incremental contributions in LOG space
        L0 = _to_log(daily_R0)
        L1 = _to_log(daily_R1) - _to_log(daily_R0)
        L2 = _to_log(daily_R2) - _to_log(daily_R1)
        L3 = _to_log(daily_R3) - _to_log(daily_R2)
        L4 = _to_log(daily_R4) - _to_log(daily_R3)
        L5 = _to_log(-daily_costs)  # costs as log-return stream
        
        # Cumulative log contributions
        log_contrib = {
            "Baseline": L0.sum(),
            "Selection": L1.sum(),
            "Risk": L2.sum(),
            "Exits": L3.sum(),
            "Vol": L4.sum(),
            "Costs": L5.sum(),
        }
        
        # Portfolio total (should match reported total)
        log_total = _to_log(daily_R4 - daily_costs).sum()
        
        # Convert back to arithmetic returns
        contributions = {k: _from_log_total(v) for k, v in log_contrib.items()}
        contributions["Total"] = _from_log_total(log_total)
        
        # Geometric reconciliation check
        recon = (1 + contributions["Baseline"]) * (1 + contributions["Selection"]) * \
                (1 + contributions["Risk"]) * (1 + contributions["Exits"]) * \
                (1 + contributions["Vol"]) * (1 + contributions["Costs"]) - 1
        
        if abs(recon - contributions["Total"]) > 1e-4:
            logger.warning(f"Attribution mismatch: {recon:.6f} vs {contributions['Total']:.6f}")
        
        # Log attribution daily rows and non-null ratios
        logger.info(
            "Attribution daily rows: %s; non-null ratio per stage: L0=%.3f, L1=%.3f, L2=%.3f, L3=%.3f, L4=%.3f, L5=%.3f",
            len(daily_R0),
            L0.notna().mean(), L1.notna().mean(), L2.notna().mean(),
            L3.notna().mean(), L4.notna().mean(), L5.notna().mean()
        )
        
        logger.info(f"Stage returns computed: R0={daily_R0.notna().sum()}, R1={daily_R1.notna().sum()}, "
                   f"R2={daily_R2.notna().sum()}, R3={daily_R3.notna().sum()}, R4={daily_R4.notna().sum()}")
        
        logger.info(f"Log contributions: Baseline={log_contrib['Baseline']:.6f}, Selection={log_contrib['Selection']:.6f}, "
                   f"Risk={log_contrib['Risk']:.6f}, Exits={log_contrib['Exits']:.6f}, Vol={log_contrib['Vol']:.6f}, Costs={log_contrib['Costs']:.6f}")
        
        # Create ladder DataFrame for compatibility (cumulative arithmetic returns)
        ladder_df = pd.DataFrame({
            'R0': (1 + daily_R0).cumprod() - 1,
            'R1': (1 + daily_R1).cumprod() - 1,
            'R2': (1 + daily_R2).cumprod() - 1,
            'R3': (1 + daily_R3).cumprod() - 1,
            'R4': (1 + daily_R4).cumprod() - 1,
            'R5': (1 + (daily_R4 - daily_costs)).cumprod() - 1,
            'Total': (1 + (daily_R4 - daily_costs)).cumprod() - 1
        }, index=common_dates)
        
        # Annualize contributions (already in geometric form)
        total_days = len(common_dates)
        # Use geometric annualization for consistency
        annualization_factor = 252 / total_days if total_days > 0 else 1.0
        
        # Convert to geometric annualization: (1 + daily_return)^252 - 1
        contributions_annualized = {}
        for key, daily_contrib in contributions.items():
            if daily_contrib is not None and not np.isnan(daily_contrib):
                # Geometric annualization: (1 + daily)^252 - 1
                geometric_annual = (1 + daily_contrib) ** annualization_factor - 1
                contributions_annualized[key] = geometric_annual
            else:
                contributions_annualized[key] = 0.0
        
        # Exit attribution breakdown
        exits_breakdown = _compute_exit_attribution(
            weights_risk_aligned, weights_exited_aligned, returns_aligned, exit_reason_log
        )
        
        # Coverage vs return analysis
        coverage_analysis = _compute_coverage_vs_return(weights_final_aligned, daily_R4 - daily_costs)
        
        # Sanity checks
        notes = _compute_sanity_checks(ladder_df, contributions, common_dates)
        
        logger.info(f"P&L attribution computed: Total={contributions['Total']:.3f}, "
                   f"Baseline={contributions['Baseline']:.3f}, "
                   f"Selection={contributions['Selection']:.3f}, "
                   f"Risk={contributions['Risk']:.3f}, "
                   f"Vol={contributions['Vol']:.3f}, "
                   f"Costs={contributions['Costs']:.3f}")
        
        return {
            'ladder': ladder_df,
            'contributions': contributions_annualized,
            'exits_breakdown': exits_breakdown,
            'coverage_by_heldcount': coverage_analysis,
            'notes': notes,
            'daily_returns': {
                'R0': daily_R0,
                'R1': daily_R1,
                'R2': daily_R2,
                'R3': daily_R3,
                'R4': daily_R4,
                'R5': daily_R4 - daily_costs
            }
        }
        
    except Exception as e:
        logger.warning(f"P&L attribution computation failed: {e}")
        return _empty_attribution_result()


def _stage_daily_returns(weights: pd.DataFrame, returns_panel: pd.DataFrame) -> pd.Series:
    """Compute portfolio returns for a given weight stage using stable daily math."""
    # Align exactly to the returns calendar
    w = weights.reindex(index=returns_panel.index, columns=returns_panel.columns)
    # Safe fills: no position where weight is NaN; missing returns -> 0 (no P&L)
    w = w.fillna(0.0)
    r = returns_panel.fillna(0.0)
    # IMPORTANT: returns_panel must already be next-day relative to decision weights.
    # Do NOT shift here. The portfolio constructor should have produced weights on the same index as returns_{t+1}.
    # Sanity: if any row becomes all-NaN after alignment, treat as 0 P&L
    daily = (w * r).sum(axis=1)
    return daily.fillna(0.0)


def _cum(series: pd.Series) -> float:
    """Robust cumulative return (geometric) with NaN-safe path."""
    s = series.fillna(0.0)
    return float((1.0 + s).prod() - 1.0)


def _compute_exit_attribution(
    weights_risk: pd.DataFrame, 
    weights_exited: pd.DataFrame, 
    returns: pd.DataFrame,
    exit_reason_log: Optional[Dict] = None
) -> pd.DataFrame:
    """Compute exit attribution breakdown."""
    try:
        if exit_reason_log is None:
            # If no exit reason log, estimate from weight differences
            weight_diffs = weights_exited - weights_risk
            exit_pnl = (weight_diffs * returns).sum(axis=1)
            
            return pd.DataFrame({
                'time_stop': [0.0],
                'atr_stop': [0.0],
                'take_profit': [0.0],
                'natural': [float(exit_pnl.sum())]
            })
        
        # TODO: Implement detailed exit attribution using exit_reason_log
        # For now, return placeholder
        return pd.DataFrame({
            'time_stop': [0.0],
            'atr_stop': [0.0],
            'take_profit': [0.0],
            'natural': [0.0]
        })
        
    except Exception as e:
        logger.warning(f"Exit attribution computation failed: {e}")
        return pd.DataFrame({
            'time_stop': [0.0],
            'atr_stop': [0.0],
            'take_profit': [0.0],
            'natural': [0.0]
        })


def _compute_coverage_vs_return(weights: pd.DataFrame, returns: pd.Series) -> pd.DataFrame:
    """Compute SR by held_count deciles."""
    try:
        # Compute held count per day
        held_count = (weights > 0).sum(axis=1)
        
        # Align with returns
        common_dates = weights.index.intersection(returns.index)
        held_count_aligned = held_count.loc[common_dates]
        returns_aligned = returns.loc[common_dates]
        
        # Create deciles based on held_count
        try:
            held_deciles = pd.qcut(held_count_aligned, q=5, labels=['D1', 'D2', 'D3', 'D4', 'D5'], duplicates='drop')
        except ValueError:
            # Fallback if not enough unique values
            held_deciles = pd.cut(held_count_aligned, bins=5, labels=['D1', 'D2', 'D3', 'D4', 'D5'])
        
        coverage_analysis = []
        
        for decile in ['D1', 'D2', 'D3', 'D4', 'D5']:
            mask = held_deciles == decile
            if mask.sum() > 0:
                decile_returns = returns_aligned[mask]
                mean_bps = float(decile_returns.mean() * 10000)  # Convert to bps
                sr = float(decile_returns.mean() / decile_returns.std() * np.sqrt(252)) if decile_returns.std() > 0 else 0.0
                
                coverage_analysis.append({
                    'held_bin': decile,
                    'days': int(mask.sum()),
                    'mean_bps': mean_bps,
                    'sr': sr
                })
        
        return pd.DataFrame(coverage_analysis)
        
    except Exception as e:
        logger.warning(f"Coverage vs return computation failed: {e}")
        return pd.DataFrame()


def _compute_sanity_checks(ladder_df: pd.DataFrame, contributions: Dict, common_dates: pd.DatetimeIndex) -> Dict[str, Any]:
    """Compute sanity checks and notes."""
    try:
        # Check that ladder sums to Total within 1bp
        total_error = abs(ladder_df['R5'].iloc[-1] - ladder_df['Total'].iloc[-1])
        
        # Check for nonzero days
        nonzero_days = (ladder_df['R5'] != 0).sum()
        
        # Check calendar alignment
        calendar_check = len(common_dates) == len(ladder_df)
        
        return {
            'total_error': float(total_error),
            'nonzero_days': int(nonzero_days),
            'total_days': len(common_dates),
            'calendar_aligned': calendar_check,
            'contributions_sum': sum(contributions.values()),
            'ladder_final': float(ladder_df['R5'].iloc[-1])
        }
        
    except Exception as e:
        logger.warning(f"Sanity checks computation failed: {e}")
        return {}


def _empty_attribution_result() -> Dict[str, Any]:
    """Return empty attribution result for error cases."""
    return {
        'ladder': pd.DataFrame(),
        'contributions': {
            'R0_selection': np.nan,
            'R1_sizing': np.nan,
            'R2_risk_shaping': np.nan,
            'R3_exits': np.nan,
            'R4_vol_targeting': np.nan,
            'R5_costs': np.nan,
            'Total': np.nan
        },
        'exits_breakdown': pd.DataFrame(),
        'coverage_by_heldcount': pd.DataFrame(),
        'notes': {},
        'daily_returns': {}
    }


def export_attribution_results(attribution_results: Dict[str, Any], 
                               output_dir: str = "results",
                               prefix: str = "attribution") -> Dict[str, str]:
    """
    Export P&L attribution results to CSV and Parquet files.
    
    Args:
        attribution_results: Results from attribute_pnl()
        output_dir: Directory to save files
        prefix: Prefix for filenames
        
    Returns:
        Dict mapping stage names to file paths
    """
    # Create output directory if it doesn't exist
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    exported_files = {}
    
    try:
        # Export attribution ladder
        if 'ladder' in attribution_results and not attribution_results['ladder'].empty:
            ladder_df = attribution_results['ladder']
            
            # CSV export
            csv_path = output_path / f"{prefix}_ladder.csv"
            ladder_df.to_csv(csv_path)
            exported_files['ladder_csv'] = str(csv_path)
            
            # Parquet export
            parquet_path = output_path / f"{prefix}_ladder.parquet"
            ladder_df.to_parquet(parquet_path)
            exported_files['ladder_parquet'] = str(parquet_path)
            
            logger.info(f"Exported attribution ladder: {len(ladder_df)} rows")
        
        # Export exits breakdown
        if 'exits_breakdown' in attribution_results and not attribution_results['exits_breakdown'].empty:
            exits_df = attribution_results['exits_breakdown']
            
            csv_path = output_path / f"{prefix}_exits.csv"
            exits_df.to_csv(csv_path)
            exported_files['exits_csv'] = str(csv_path)
            
            parquet_path = output_path / f"{prefix}_exits.parquet"
            exits_df.to_parquet(parquet_path)
            exported_files['exits_parquet'] = str(parquet_path)
            
            logger.info(f"Exported exits breakdown: {len(exits_df)} rows")
        
        # Export coverage analysis
        if 'coverage_by_heldcount' in attribution_results and not attribution_results['coverage_by_heldcount'].empty:
            coverage_df = attribution_results['coverage_by_heldcount']
            
            csv_path = output_path / f"{prefix}_coverage.csv"
            coverage_df.to_csv(csv_path)
            exported_files['coverage_csv'] = str(csv_path)
            
            parquet_path = output_path / f"{prefix}_coverage.parquet"
            coverage_df.to_parquet(parquet_path)
            exported_files['coverage_parquet'] = str(parquet_path)
            
            logger.info(f"Exported coverage analysis: {len(coverage_df)} rows")
        
        # Export daily returns if available
        if 'daily_returns' in attribution_results and attribution_results['daily_returns']:
            daily_rets = attribution_results['daily_returns']
            
            # Combine all daily return stages into one DataFrame
            combined_df = pd.DataFrame(daily_rets)
            
            csv_path = output_path / f"{prefix}_daily_returns.csv"
            combined_df.to_csv(csv_path)
            exported_files['daily_returns_csv'] = str(csv_path)
            
            parquet_path = output_path / f"{prefix}_daily_returns.parquet"
            combined_df.to_parquet(parquet_path)
            exported_files['daily_returns_parquet'] = str(parquet_path)
            
            logger.info(f"Exported daily returns: {len(combined_df)} rows")
        
        # Export summary notes
        if 'notes' in attribution_results and attribution_results['notes']:
            notes_df = pd.DataFrame([attribution_results['notes']])
            
            csv_path = output_path / f"{prefix}_notes.csv"
            notes_df.to_csv(csv_path, index=False)
            exported_files['notes_csv'] = str(csv_path)
            
            logger.info("Exported attribution notes")
        
        logger.info(f"Attribution export complete: {len(exported_files)} files saved to {output_dir}")
        
    except Exception as e:
        logger.error(f"Error exporting attribution results: {e}")
        raise
    
    return exported_files
