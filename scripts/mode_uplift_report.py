#!/usr/bin/env python3
"""
Mode Uplift Report - Core vs Overlay Performance Attribution
Analyzes whether RISK-ON mode adds risk-adjusted value vs SAFE mode.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ModeUpliftResult:
    """Results from mode uplift analysis"""
    pass_status: bool
    reasons: List[str]
    window_days: int
    core_stats: Dict[str, float]
    overlay_stats: Dict[str, float]
    portfolio_stats: Dict[str, float]
    tca_summary: Dict[str, float]
    beta_target: float
    beta_realized: float
    beta_error: float
    mode: str
    precision_at_k: Optional[float]

def rolling_beta(y: pd.Series, x: pd.Series, window: int = 60) -> float:
    """
    Calculate rolling beta using OLS regression
    
    Args:
        y: Dependent variable (portfolio returns)
        x: Independent variable (index returns)
        window: Rolling window size
        
    Returns:
        Latest beta estimate
    """
    if len(y) < window or len(x) < window:
        return 0.0
    
    # Align data
    aligned_data = pd.DataFrame({'y': y, 'x': x}).dropna()
    
    if len(aligned_data) < window:
        return 0.0
    
    # Rolling regression
    betas = []
    for i in range(window, len(aligned_data)):
        window_data = aligned_data.iloc[i-window:i]
        
        if window_data['x'].std() < 1e-9:
            continue
        
        # Simple OLS: y = alpha + beta * x
        cov = np.cov(window_data['y'], window_data['x'])[0, 1]
        var = np.var(window_data['x'])
        
        if var > 1e-9:
            beta = cov / var
            betas.append(beta)
    
    return float(np.median(betas)) if betas else 0.0

def precision_at_k(ev_data: pd.DataFrame, k: int) -> Optional[float]:
    """
    Calculate precision at K from EV data
    
    Args:
        ev_data: DataFrame with p_hat and ev columns
        k: Number of top signals to consider
        
    Returns:
        Precision at K (fraction of positive EV signals in top K)
    """
    if len(ev_data) == 0 or k <= 0:
        return None
    
    # Sort by p_hat descending
    sorted_data = ev_data.sort_values('p_hat', ascending=False)
    
    # Take top K
    top_k = sorted_data.head(k)
    
    # Calculate precision (fraction with positive EV)
    positive_ev_count = (top_k['ev'] > 0).sum()
    precision = positive_ev_count / len(top_k)
    
    return float(precision)

def calculate_performance_stats(returns: pd.Series, 
                              benchmark: pd.Series,
                              window: int = 20) -> Dict[str, float]:
    """
    Calculate performance statistics for a return series
    
    Args:
        returns: Return series
        benchmark: Benchmark return series
        window: Window for calculations
        
    Returns:
        Performance statistics
    """
    if len(returns) < window:
        return {
            'cagr': 0.0,
            'active_return': 0.0,
            'te_ann': 0.0,
            'ir': 0.0,
            'beta_realized': 0.0
        }
    
    # Use last window days
    recent_returns = returns.tail(window)
    recent_benchmark = benchmark.tail(window)
    
    # CAGR (annualized)
    total_return = (1 + recent_returns).prod() - 1
    cagr = (1 + total_return) ** (252 / window) - 1
    
    # Active return vs benchmark
    active_returns = recent_returns - recent_benchmark
    active_return = active_returns.mean() * 252
    
    # Tracking error (annualized)
    te_ann = active_returns.std() * np.sqrt(252)
    
    # Information ratio
    ir = active_return / te_ann if te_ann > 1e-9 else 0.0
    
    # Beta realized
    beta_realized = rolling_beta(recent_returns, recent_benchmark, min(window, 60))
    
    return {
        'cagr': float(cagr),
        'active_return': float(active_return),
        'te_ann': float(te_ann),
        'ir': float(ir),
        'beta_realized': float(beta_realized)
    }

def load_data(returns_csv: str,
              core_overlay_csv: Optional[str] = None,
              index_csv: Optional[str] = None,
              tca_csv: Optional[str] = None,
              ev_csv: Optional[str] = None) -> Tuple[pd.DataFrame, ...]:
    """
    Load all required data files with graceful handling of missing files
    
    Args:
        returns_csv: Path to returns data
        core_overlay_csv: Path to core/overlay data
        index_csv: Path to index returns
        tca_csv: Path to TCA data
        ev_csv: Path to EV data
        
    Returns:
        Tuple of loaded DataFrames
    """
    # Load returns data (required)
    try:
        returns_df = pd.read_csv(returns_csv, parse_dates=['date'])
        logger.info(f"Loaded returns data: {len(returns_df)} rows")
    except Exception as e:
        logger.error(f"Failed to load returns data: {e}")
        raise
    
    # Load core/overlay data (optional)
    core_overlay_df = None
    if core_overlay_csv and Path(core_overlay_csv).exists():
        try:
            core_overlay_df = pd.read_csv(core_overlay_csv, parse_dates=['date'])
            logger.info(f"Loaded core/overlay data: {len(core_overlay_df)} rows")
        except Exception as e:
            logger.warning(f"Failed to load core/overlay data: {e}")
    
    # Load index data (optional)
    index_df = None
    if index_csv and Path(index_csv).exists():
        try:
            index_df = pd.read_csv(index_csv, parse_dates=['date'])
            logger.info(f"Loaded index data: {len(index_df)} rows")
        except Exception as e:
            logger.warning(f"Failed to load index data: {e}")
    
    # Load TCA data (optional)
    tca_df = None
    if tca_csv and Path(tca_csv).exists():
        try:
            tca_df = pd.read_csv(tca_csv, parse_dates=['date'])
            logger.info(f"Loaded TCA data: {len(tca_df)} rows")
        except Exception as e:
            logger.warning(f"Failed to load TCA data: {e}")
    
    # Load EV data (optional)
    ev_df = None
    if ev_csv and Path(ev_csv).exists():
        try:
            ev_df = pd.read_csv(ev_csv)
            logger.info(f"Loaded EV data: {len(ev_df)} rows")
        except Exception as e:
            logger.warning(f"Failed to load EV data: {e}")
    
    return returns_df, core_overlay_df, index_df, tca_df, ev_df

def reconstruct_overlay_returns(core_overlay_df: pd.DataFrame,
                               index_df: pd.DataFrame) -> pd.DataFrame:
    """
    Reconstruct overlay returns from positions and index returns
    
    Args:
        core_overlay_df: Core/overlay data
        index_df: Index returns data
        
    Returns:
        DataFrame with reconstructed overlay returns
    """
    # Merge with index returns
    merged = core_overlay_df.merge(index_df, on='date', how='left')
    
    # Calculate overlay returns if missing
    if 'overlay_ret' not in merged.columns and 'overlay_contracts' in merged.columns:
        # Simple reconstruction: overlay_ret = overlay_contracts * index_ret * scaling_factor
        # This is a simplified model - in practice, you'd use more sophisticated attribution
        scaling_factor = 0.1  # Estimated beta per contract
        merged['overlay_ret'] = merged['overlay_contracts'] * merged['ret_index'] * scaling_factor
    
    return merged

def analyze_mode_uplift(returns_df: pd.DataFrame,
                       core_overlay_df: Optional[pd.DataFrame] = None,
                       index_df: Optional[pd.DataFrame] = None,
                       tca_df: Optional[pd.DataFrame] = None,
                       ev_df: Optional[pd.DataFrame] = None,
                       settings_json: Optional[str] = None,
                       window: int = 20) -> ModeUpliftResult:
    """
    Analyze mode uplift performance
    
    Args:
        returns_df: Portfolio returns data
        core_overlay_df: Core/overlay attribution data
        index_df: Index returns data
        tca_df: TCA data
        ev_df: EV data
        settings_json: Path to settings JSON
        window: Analysis window
        
    Returns:
        Mode uplift analysis results
    """
    
    # Load settings
    settings = {}
    if settings_json and Path(settings_json).exists():
        try:
            with open(settings_json, 'r') as f:
                settings = json.load(f)
            logger.info(f"Loaded settings: {settings.get('mode', 'unknown')} mode")
        except Exception as e:
            logger.warning(f"Failed to load settings: {e}")
    
    mode = settings.get('mode', 'unknown')
    beta_target = settings.get('beta_overlay_target', 0.0)
    
    # Prepare data
    if core_overlay_df is not None and index_df is not None:
        core_overlay_df = reconstruct_overlay_returns(core_overlay_df, index_df)
    
    # Calculate performance statistics
    benchmark = returns_df['ret_bench']
    
    # Core performance
    if core_overlay_df is not None and 'core_ret' in core_overlay_df.columns:
        core_returns = core_overlay_df['core_ret']
        core_stats = calculate_performance_stats(core_returns, benchmark, window)
    else:
        # Use portfolio returns as proxy for core
        core_stats = calculate_performance_stats(returns_df['ret_port'], benchmark, window)
    
    # Overlay performance
    if core_overlay_df is not None and 'overlay_ret' in core_overlay_df.columns:
        overlay_returns = core_overlay_df['overlay_ret']
        overlay_stats = calculate_performance_stats(overlay_returns, benchmark, window)
    else:
        overlay_stats = {
            'cagr': 0.0,
            'active_return': 0.0,
            'te_ann': 0.0,
            'ir': 0.0,
            'beta_realized': 0.0
        }
    
    # Portfolio performance
    portfolio_stats = calculate_performance_stats(returns_df['ret_port'], benchmark, window)
    
    # Beta analysis
    beta_realized = portfolio_stats['beta_realized']
    beta_error = abs(beta_target - beta_realized)
    
    # TCA analysis
    tca_summary = {'median_shortfall_bps': 0.0, 'median_impact_bps': 0.0}
    if tca_df is not None:
        overlay_tca = tca_df[tca_df['leg'] == 'overlay'] if 'leg' in tca_df.columns else tca_df
        if len(overlay_tca) > 0:
            tca_summary['median_shortfall_bps'] = float(overlay_tca['shortfall_bps'].median())
            tca_summary['median_impact_bps'] = float(overlay_tca['impact_bps'].median())
    
    # Precision at K
    precision_k = None
    if ev_df is not None and 'p_hat' in ev_df.columns and 'ev' in ev_df.columns:
        # Try to get K from settings or use default
        k_bounds = settings.get('k_bounds', [10, 60])
        k_default = (k_bounds[0] + k_bounds[1]) // 2 if isinstance(k_bounds, list) else 20
        precision_k = precision_at_k(ev_df, k_default)
    
    # Evaluate pass criteria
    reasons = []
    pass_status = True
    
    # 1. Net EV check
    if overlay_stats['active_return'] <= 0:
        reasons.append("Overlay active return ≤ 0")
        pass_status = False
    elif overlay_stats['active_return'] <= core_stats['active_return']:
        reasons.append("Overlay active return ≤ core active return")
        pass_status = False
    
    # 2. Precision@K check
    if precision_k is not None:
        # This would need core precision for comparison - simplified for now
        if precision_k < 0.6:  # Arbitrary threshold
            reasons.append(f"Precision@K too low: {precision_k:.1%}")
            pass_status = False
    
    # 3. IR check
    if overlay_stats['ir'] <= 0:
        reasons.append("Overlay IR ≤ 0")
        pass_status = False
    elif portfolio_stats['ir'] < core_stats['ir']:
        reasons.append("Portfolio IR < core IR")
        pass_status = False
    
    # 4. TCA bands
    if tca_summary['median_shortfall_bps'] > 10:
        reasons.append(f"TCA shortfall breach: {tca_summary['median_shortfall_bps']:.1f} bps")
        pass_status = False
    
    if tca_summary['median_impact_bps'] > 7:
        reasons.append(f"TCA impact breach: {tca_summary['median_impact_bps']:.1f} bps")
        pass_status = False
    
    # 5. Beta error
    if beta_error > 0.10:
        reasons.append(f"Beta error breach: {beta_error:.3f}")
        pass_status = False
    
    # 6. Rail breaches (simplified - would need actual rail status)
    # This would be checked against actual rail status in production
    
    if not reasons:
        reasons.append("All criteria passed")
    
    return ModeUpliftResult(
        pass_status=pass_status,
        reasons=reasons,
        window_days=window,
        core_stats=core_stats,
        overlay_stats=overlay_stats,
        portfolio_stats=portfolio_stats,
        tca_summary=tca_summary,
        beta_target=beta_target,
        beta_realized=beta_realized,
        beta_error=beta_error,
        mode=mode,
        precision_at_k=precision_k
    )

def write_outputs(result: ModeUpliftResult, outdir: str):
    """
    Write all output files
    
    Args:
        result: Mode uplift analysis result
        outdir: Output directory
    """
    outdir_path = Path(outdir)
    outdir_path.mkdir(parents=True, exist_ok=True)
    
    # JSON output
    json_output = {
        'pass': result.pass_status,
        'reasons': result.reasons,
        'window': result.window_days,
        'stats': {
            'core': result.core_stats,
            'overlay': result.overlay_stats,
            'portfolio': result.portfolio_stats
        },
        'tca_summary': result.tca_summary,
        'beta_target': result.beta_target,
        'beta_realized': result.beta_realized,
        'beta_error': result.beta_error,
        'mode': result.mode,
        'precision_at_k': result.precision_at_k
    }
    
    with open(outdir_path / 'mode_uplift_report.json', 'w') as f:
        json.dump(json_output, f, indent=2)
    
    # Markdown report
    markdown_content = f"""# Mode Uplift Report

## Summary
**Mode Uplift: {'✅ PASS' if result.pass_status else '❌ FAIL'}**

**Mode**: {result.mode.upper()}
**Analysis Window**: {result.window_days} trading days

## Performance Attribution

### Core Performance
- **CAGR**: {result.core_stats['cagr']:.1%}
- **Active Return**: {result.core_stats['active_return']:.1%}
- **Tracking Error**: {result.core_stats['te_ann']:.1%}
- **Information Ratio**: {result.core_stats['ir']:.2f}
- **Beta Realized**: {result.core_stats['beta_realized']:.3f}

### Overlay Performance
- **CAGR**: {result.overlay_stats['cagr']:.1%}
- **Active Return**: {result.overlay_stats['active_return']:.1%}
- **Tracking Error**: {result.overlay_stats['te_ann']:.1%}
- **Information Ratio**: {result.overlay_stats['ir']:.2f}
- **Beta Realized**: {result.overlay_stats['beta_realized']:.3f}

### Portfolio Performance
- **CAGR**: {result.portfolio_stats['cagr']:.1%}
- **Active Return**: {result.portfolio_stats['active_return']:.1%}
- **Tracking Error**: {result.portfolio_stats['te_ann']:.1%}
- **Information Ratio**: {result.portfolio_stats['ir']:.2f}
- **Beta Realized**: {result.portfolio_stats['beta_realized']:.3f}

## Beta Analysis
- **Target Beta**: {result.beta_target:.3f}
- **Realized Beta**: {result.beta_realized:.3f}
- **Beta Error**: {result.beta_error:.3f}

## TCA Summary
- **Median Shortfall**: {result.tca_summary['median_shortfall_bps']:.1f} bps
- **Median Impact**: {result.tca_summary['median_impact_bps']:.1f} bps

## Precision Analysis
- **Precision@K**: {result.precision_at_k:.1% if result.precision_at_k is not None else 'N/A'}

## Evaluation Results
"""
    
    for reason in result.reasons:
        markdown_content += f"- {reason}\n"
    
    with open(outdir_path / 'PHASE_MODE_UPLIFT.md', 'w') as f:
        f.write(markdown_content)
    
    # One-liner output
    status_text = "PASS" if result.pass_status else "FAIL"
    reason_text = "; ".join(result.reasons[:2])  # First 2 reasons
    one_liner = f"Mode Uplift: {status_text} — {reason_text}"
    
    with open(outdir_path / 'mode_one_liner.txt', 'w') as f:
        f.write(one_liner)
    
    logger.info(f"Outputs written to {outdir_path}")
    logger.info(f"Mode Uplift: {status_text}")

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Mode Uplift Report')
    parser.add_argument('--returns_csv', required=True, help='Path to returns CSV')
    parser.add_argument('--core_overlay_csv', help='Path to core/overlay CSV')
    parser.add_argument('--index_csv', help='Path to index returns CSV')
    parser.add_argument('--tca_csv', help='Path to TCA CSV')
    parser.add_argument('--ev_csv', help='Path to EV CSV')
    parser.add_argument('--settings_json', help='Path to settings JSON')
    parser.add_argument('--window', type=int, default=20, help='Analysis window')
    parser.add_argument('--outdir', default='outputs/mode', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Load data
        returns_df, core_overlay_df, index_df, tca_df, ev_df = load_data(
            args.returns_csv,
            args.core_overlay_csv,
            args.index_csv,
            args.tca_csv,
            args.ev_csv
        )
        
        # Analyze mode uplift
        result = analyze_mode_uplift(
            returns_df,
            core_overlay_df,
            index_df,
            tca_df,
            ev_df,
            args.settings_json,
            args.window
        )
        
        # Write outputs
        write_outputs(result, args.outdir)
        
        logger.info("Mode uplift analysis completed successfully")
        
    except Exception as e:
        logger.error(f"Mode uplift analysis failed: {e}")
        raise

if __name__ == '__main__':
    main()




