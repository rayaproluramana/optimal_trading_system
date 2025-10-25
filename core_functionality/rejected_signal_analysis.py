#!/usr/bin/env python3
"""
Forward Returns Analysis for Rejected Signals
============================================

Analyzes how rejected signals performed over multiple horizons to identify
if gates are too tight or mis-specified.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


def compute_forward_returns(price_panel: pd.DataFrame,
                          horizons=(1, 3, 5, 7),
                          exec_shift: int = 1) -> Dict[str, pd.DataFrame]:
    """
    Compute forward returns for multiple horizons.
    
    Args:
        price_panel: Adjusted close prices, DateTimeIndex (UTC), columns=symbols
        horizons: Tuple of horizon days to compute
        exec_shift: Execution shift (1 for next-bar execution)
        
    Returns:
        Dictionary: {"H1": df, "H3": df, ...} of compounded forward returns
    """
    logger.info(f"Computing forward returns for horizons: {horizons}")
    
    try:
        # Compute log returns
        log_ret = np.log(price_panel / price_panel.shift(1))
        
        # Compute forward returns for each horizon
        out = {}
        for H in horizons:
            # Forward log returns (shifted by exec_shift, then rolled)
            fwd_log = log_ret.shift(-exec_shift).rolling(H, min_periods=H).sum()
            # Convert back to arithmetic returns
            out[f"H{H}"] = np.exp(fwd_log) - 1.0
            
        logger.info(f"Forward returns computed for {len(out)} horizons")
        return out
        
    except Exception as e:
        logger.error(f"Error computing forward returns: {e}")
        return {}


def rejected_signal_outcomes(signals_post: pd.DataFrame,
                           price_panel: pd.DataFrame,
                           horizons=(1, 3, 5, 7),
                           side_col="rec_type",
                           side_map={"BUY": 1, "SELL": -1},
                           exec_shift: int = 1) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Evaluate forward returns for REJECTED signals and compare to PASSED signals.
    
    Args:
        signals_post: Signals with gate results
        price_panel: Adjusted close prices, DateTimeIndex (UTC), columns=symbols
        horizons: Tuple of horizon days to compute
        side_col: Column name for signal side
        side_map: Mapping for signal sides
        exec_shift: Execution shift (1 for next-bar execution)
        
    Returns:
        Tuple of (rej_df_with_outcomes, summary_by_reason, overall_vs_passed)
    """
    logger.info("Analyzing rejected signal outcomes...")
    
    try:
        df = signals_post.copy()
        
        # Ensure boolean gate columns exist
        for g in ["gate_breakout", "gate_liquidity", "gate_regime", "passed_gates"]:
            if g not in df.columns:
                df[g] = True if g != "passed_gates" else False
        
        # Define failure reason (multi-fail -> joined tag)
        def fail_reason(row):
            r = []
            if not row["gate_breakout"]:
                r.append("breakout")
            if not row["gate_liquidity"]:
                r.append("liquidity")
            if not row["gate_regime"]:
                r.append("regime")
            return "+".join(r) if r else "other"
        
        df["failure_reason"] = df.apply(fail_reason, axis=1)
        
        # Split into rejected and passed
        rej = df.loc[~df["passed_gates"]].copy()
        pas = df.loc[df["passed_gates"]].copy()
        
        logger.info(f"Rejected signals: {len(rej)}, Passed signals: {len(pas)}")
        
        # Compute forward returns
        fwd = compute_forward_returns(price_panel, horizons=horizons, exec_shift=exec_shift)
        
        # Lookup helper for forward returns
        def lx(dframe, dt, sym):
            try:
                return dframe.at[pd.Timestamp(dt), sym]
            except Exception:
                return np.nan
        
        # Attach forward return outcomes
        for H in horizons:
            col = f"ret_H{H}"
            rej[col] = [lx(fwd[f"H{H}"], d, s) for d, s in zip(rej["date"], rej["symbol"])]
            pas[col] = [lx(fwd[f"H{H}"], d, s) for d, s in zip(pas["date"], pas["symbol"])]
        
        # Compute signed outcomes & hit rates
        side_rej = rej.get(side_col, pd.Series(index=rej.index, dtype=object)).map(side_map).fillna(1.0)
        side_pas = pas.get(side_col, pd.Series(index=pas.index, dtype=object)).map(side_map).fillna(1.0)
        
        for H in horizons:
            rcol = f"ret_H{H}"
            rej[f"signed_H{H}"] = rej[rcol] * side_rej
            pas[f"signed_H{H}"] = pas[rcol] * side_pas
            rej[f"hit_H{H}"] = (rej[f"signed_H{H}"] > 0.0).astype(float)
            pas[f"hit_H{H}"] = (pas[f"signed_H{H}"] > 0.0).astype(float)
        
        # Summary by failure reason
        ret_cols = [f"ret_H{H}" for H in horizons]
        hit_cols = [f"hit_H{H}" for H in horizons]
        agg_spec = {**{c: ["count", "mean", "median"] for c in ret_cols},
                   **{c: "mean" for c in hit_cols}}
        
        by_reason = rej.groupby("failure_reason").agg(agg_spec).sort_index()
        
        # Overall comparison: rejected vs passed
        def _summary(block: pd.DataFrame, label: str):
            if block.empty:
                return pd.Series(name=label, dtype=float)
            s = {}
            for H in horizons:
                s[f"mean_ret_H{H}"] = block[f"ret_H{H}"].mean(skipna=True)
                s[f"median_ret_H{H}"] = block[f"ret_H{H}"].median(skipna=True)
                s[f"hit_H{H}"] = block[f"hit_H{H}"].mean(skipna=True)
                s[f"n_H{H}"] = block[f"ret_H{H}"].notna().sum()
            return pd.Series(s, name=label)
        
        overall = pd.concat([
            _summary(rej, "rejected"),
            _summary(pas, "passed")
        ], axis=1)
        
        logger.info("Rejected signal outcomes analysis completed successfully")
        return rej, by_reason, overall
        
    except Exception as e:
        logger.error(f"Error analyzing rejected signal outcomes: {e}")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()


def analyze_gate_effectiveness(rej_df: pd.DataFrame,
                             by_reason: pd.DataFrame,
                             overall: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyze gate effectiveness based on rejected signal outcomes.
    
    Args:
        rej_df: Rejected signals with outcomes
        by_reason: Summary by failure reason
        overall: Overall comparison (rejected vs passed)
        
    Returns:
        Dictionary with gate effectiveness analysis
    """
    logger.info("Analyzing gate effectiveness...")
    
    try:
        analysis = {
            'gate_effectiveness': {},
            'recommendations': [],
            'insights': {}
        }
        
        # Check if rejects outperform passers
        if not overall.empty and 'rejected' in overall.columns and 'passed' in overall.columns:
            for H in [1, 3, 5, 7]:
                if f"mean_ret_H{H}" in overall.index:
                    rej_mean = overall.loc[f"mean_ret_H{H}", 'rejected']
                    pas_mean = overall.loc[f"mean_ret_H{H}", 'passed']
                    
                    if not pd.isna(rej_mean) and not pd.isna(pas_mean):
                        if rej_mean > pas_mean:
                            analysis['insights'][f'H{H}_rejects_outperform'] = {
                                'rejected_mean': rej_mean,
                                'passed_mean': pas_mean,
                                'difference': rej_mean - pas_mean
                            }
                            analysis['recommendations'].append(f"H{H}: Rejects outperform passers - gates may be too tight")
        
        # Analyze failure reason clusters
        if not by_reason.empty:
            failure_reasons = by_reason.index.tolist()
            analysis['gate_effectiveness']['failure_reasons'] = failure_reasons
            
            # Check for breakout failures
            breakout_failures = [r for r in failure_reasons if 'breakout' in r]
            if breakout_failures:
                analysis['recommendations'].append("Breakout gate failures detected - consider lowering/reshaping breakout threshold")
            
            # Check for liquidity failures
            liquidity_failures = [r for r in failure_reasons if 'liquidity' in r]
            if liquidity_failures:
                analysis['recommendations'].append("Liquidity gate failures detected - consider relaxing liquidity threshold")
            
            # Check for regime failures
            regime_failures = [r for r in failure_reasons if 'regime' in r]
            if regime_failures:
                analysis['recommendations'].append("Regime gate failures detected - consider adjusting regime threshold")
        
        # Analyze horizon shape
        if not rej_df.empty:
            horizon_cols = [f"ret_H{H}" for H in [1, 3, 5, 7] if f"ret_H{H}" in rej_df.columns]
            if len(horizon_cols) > 1:
                horizon_means = [rej_df[col].mean(skipna=True) for col in horizon_cols]
                if len(horizon_means) >= 3:
                    h1_mean = horizon_means[0] if len(horizon_means) > 0 else 0
                    h3_mean = horizon_means[1] if len(horizon_means) > 1 else 0
                    h5_mean = horizon_means[2] if len(horizon_means) > 2 else 0
                    
                    if h1_mean < h3_mean < h5_mean:
                        analysis['insights']['horizon_shape'] = "H1 weak but H3/H5 strong - min-hold/exit may be too tight"
                        analysis['recommendations'].append("Consider extending minimum holding period")
        
        # Coverage analysis
        coverage_analysis = {}
        for H in [1, 3, 5, 7]:
            col = f"ret_H{H}"
            if col in rej_df.columns:
                total_signals = len(rej_df)
                valid_returns = rej_df[col].notna().sum()
                coverage_pct = valid_returns / total_signals if total_signals > 0 else 0
                coverage_analysis[f'H{H}_coverage'] = {
                    'total_signals': total_signals,
                    'valid_returns': valid_returns,
                    'coverage_pct': coverage_pct
                }
                
                if coverage_pct < 0.8:  # Less than 80% coverage
                    analysis['recommendations'].append(f"H{H}: Low coverage ({coverage_pct:.1%}) - check date alignment and price panel window")
        
        analysis['gate_effectiveness']['coverage'] = coverage_analysis
        
        logger.info(f"Gate effectiveness analysis completed: {len(analysis['recommendations'])} recommendations")
        return analysis
        
    except Exception as e:
        logger.error(f"Error analyzing gate effectiveness: {e}")
        return {}


def export_rejected_signal_analysis(rej_df: pd.DataFrame,
                                  by_reason: pd.DataFrame,
                                  overall: pd.DataFrame,
                                  analysis: Dict[str, Any],
                                  results_dir: str = "results") -> Dict[str, str]:
    """
    Export rejected signal analysis results to files.
    
    Args:
        rej_df: Rejected signals with outcomes
        by_reason: Summary by failure reason
        overall: Overall comparison (rejected vs passed)
        analysis: Gate effectiveness analysis
        results_dir: Directory for results
        
    Returns:
        Dictionary with exported file paths
    """
    logger.info("Exporting rejected signal analysis...")
    
    try:
        results_path = Path(results_dir)
        results_path.mkdir(exist_ok=True)
        
        exported_files = {}
        
        # Export rejected signals with outcomes
        if not rej_df.empty:
            rej_file = results_path / "rejected_signals_outcomes.csv"
            rej_df.to_csv(rej_file, index=False)
            exported_files['rejected_signals'] = str(rej_file)
        
        # Export summary by failure reason
        if not by_reason.empty:
            reason_file = results_path / "rejected_signals_by_reason.csv"
            by_reason.to_csv(reason_file)
            exported_files['by_reason'] = str(reason_file)
        
        # Export overall comparison
        if not overall.empty:
            overall_file = results_path / "rejected_vs_passed_comparison.csv"
            overall.to_csv(overall_file)
            exported_files['overall_comparison'] = str(overall_file)
        
        # Export gate effectiveness analysis
        if analysis:
            analysis_file = results_path / "gate_effectiveness_analysis.json"
            import json
            with open(analysis_file, 'w') as f:
                json.dump(analysis, f, indent=2, default=str)
            exported_files['gate_analysis'] = str(analysis_file)
        
        logger.info(f"Rejected signal analysis exported to {len(exported_files)} files")
        return exported_files
        
    except Exception as e:
        logger.error(f"Error exporting rejected signal analysis: {e}")
        return {}


def run_rejected_signal_analysis(signals_post: pd.DataFrame,
                               price_panel: pd.DataFrame,
                               horizons=(1, 3, 5, 7),
                               results_dir: str = "results") -> Dict[str, Any]:
    """
    Run complete rejected signal analysis.
    
    Args:
        signals_post: Signals with gate results
        price_panel: Adjusted close prices, DateTimeIndex (UTC), columns=symbols
        horizons: Tuple of horizon days to compute
        results_dir: Directory for results
        
    Returns:
        Dictionary with complete analysis results
    """
    logger.info("Running rejected signal analysis...")
    
    try:
        # Run rejected signal outcomes analysis
        rej_df, by_reason, overall = rejected_signal_outcomes(
            signals_post=signals_post,
            price_panel=price_panel,
            horizons=horizons,
            exec_shift=1
        )
        
        # Analyze gate effectiveness
        analysis = analyze_gate_effectiveness(rej_df, by_reason, overall)
        
        # Export results
        exported_files = export_rejected_signal_analysis(
            rej_df, by_reason, overall, analysis, results_dir
        )
        
        # Prepare results
        results = {
            'rejected_signals': rej_df,
            'summary_by_reason': by_reason,
            'overall_comparison': overall,
            'gate_effectiveness': analysis,
            'exported_files': exported_files
        }
        
        logger.info("Rejected signal analysis completed successfully")
        return results
        
    except Exception as e:
        logger.error(f"Error running rejected signal analysis: {e}")
        return {}


if __name__ == "__main__":
    # Test the rejected signal analysis
    import pandas as pd
    import numpy as np
    
    # Create sample data
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    symbols = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    
    # Create sample signals
    signals_data = []
    for date in dates:
        for symbol in symbols:
            signals_data.append({
                'date': date,
                'symbol': symbol,
                'rec_type': 'BUY',
                'gate_breakout': np.random.choice([True, False], p=[0.2, 0.8]),
                'gate_liquidity': np.random.choice([True, False], p=[0.8, 0.2]),
                'gate_regime': np.random.choice([True, False], p=[0.9, 0.1]),
                'passed_gates': np.random.choice([True, False], p=[0.1, 0.9]),
                'breakout_up_score': np.random.uniform(0, 1),
                'volume_multiple': np.random.uniform(0.5, 3.0)
            })
    
    signals_post = pd.DataFrame(signals_data)
    
    # Create sample price panel
    price_data = {}
    for symbol in symbols:
        price_data[symbol] = np.random.uniform(100, 500, len(dates))
    
    price_panel = pd.DataFrame(price_data, index=dates)
    
    # Run analysis
    results = run_rejected_signal_analysis(signals_post, price_panel)
    
    print("Rejected signal analysis test completed!")
    print(f"Rejected signals: {len(results['rejected_signals'])}")
    print(f"Recommendations: {len(results['gate_effectiveness'].get('recommendations', []))}")
    print(f"Exported files: {list(results['exported_files'].keys())}")
