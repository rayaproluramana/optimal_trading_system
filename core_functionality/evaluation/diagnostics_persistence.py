"""
Diagnostics Persistence Module

Persists daily diagnostics including:
- Daily passers count and symbols
- Gross/net exposure by date
- Turnover metrics
- OFFSIDE events and timing issues
- Corporate actions log
- Quality gate statistics
"""

from typing import Dict, Any, Optional, List
import pandas as pd
import numpy as np
import logging
import json
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


def persist_daily_diagnostics(
    portfolio_outputs,
    signals_with_gates: pd.DataFrame,
    quality_gate_stats: Dict[str, Any],
    output_dir: str = "results",
    prefix: str = "diagnostics"
) -> Dict[str, str]:
    """
    Persist daily diagnostics for later analysis and diffing.
    
    Args:
        portfolio_outputs: PortfolioOutputs object from build_portfolio
        signals_with_gates: Signals DataFrame with quality gate results
        quality_gate_stats: Statistics from quality gate evaluation
        output_dir: Directory to save files
        prefix: Prefix for filenames
        
    Returns:
        Dict mapping diagnostic types to file paths
    """
    # Create output directory if it doesn't exist
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    exported_files = {}
    
    try:
        # 1. Daily passers and exposure summary
        if hasattr(portfolio_outputs, 'weights_final') and portfolio_outputs.weights_final is not None:
            daily_summary = _create_daily_summary(portfolio_outputs, signals_with_gates)
            
            csv_path = output_path / f"{prefix}_daily_summary_{timestamp}.csv"
            daily_summary.to_csv(csv_path)
            exported_files['daily_summary'] = str(csv_path)
            
            logger.info(f"Exported daily summary: {len(daily_summary)} rows")
        
        # 2. Turnover analysis
        if hasattr(portfolio_outputs, 'net') and portfolio_outputs.net is not None:
            turnover_analysis = _create_turnover_analysis(portfolio_outputs)
            
            csv_path = output_path / f"{prefix}_turnover_{timestamp}.csv"
            turnover_analysis.to_csv(csv_path)
            exported_files['turnover'] = str(csv_path)
            
            logger.info(f"Exported turnover analysis: {len(turnover_analysis)} rows")
        
        # 3. Corporate actions log
        if hasattr(portfolio_outputs, 'corporate_actions_log') and portfolio_outputs.corporate_actions_log:
            corp_actions_df = pd.DataFrame(portfolio_outputs.corporate_actions_log)
            
            csv_path = output_path / f"{prefix}_corporate_actions_{timestamp}.csv"
            corp_actions_df.to_csv(csv_path, index=False)
            exported_files['corporate_actions'] = str(csv_path)
            
            logger.info(f"Exported corporate actions log: {len(corp_actions_df)} events")
        
        # 4. Quality gate statistics
        if quality_gate_stats:
            gate_stats_df = pd.DataFrame([quality_gate_stats])
            
            csv_path = output_path / f"{prefix}_quality_gates_{timestamp}.csv"
            gate_stats_df.to_csv(csv_path, index=False)
            exported_files['quality_gates'] = str(csv_path)
            
            logger.info("Exported quality gate statistics")
        
        # 5. Portfolio diagnostics summary
        portfolio_diagnostics = _create_portfolio_diagnostics(portfolio_outputs)
        
        json_path = output_path / f"{prefix}_portfolio_{timestamp}.json"
        with open(json_path, 'w') as f:
            json.dump(portfolio_diagnostics, f, indent=2, default=str)
        exported_files['portfolio_diagnostics'] = str(json_path)
        
        logger.info("Exported portfolio diagnostics")
        
        # 6. Signal coverage analysis
        if not signals_with_gates.empty:
            signal_coverage = _create_signal_coverage(signals_with_gates)
            
            csv_path = output_path / f"{prefix}_signal_coverage_{timestamp}.csv"
            signal_coverage.to_csv(csv_path)
            exported_files['signal_coverage'] = str(csv_path)
            
            logger.info(f"Exported signal coverage: {len(signal_coverage)} rows")
        
        logger.info(f"Diagnostics persistence complete: {len(exported_files)} files saved to {output_dir}")
        
    except Exception as e:
        logger.error(f"Error persisting diagnostics: {e}")
        raise
    
    return exported_files


def _create_daily_summary(portfolio_outputs, signals_with_gates: pd.DataFrame) -> pd.DataFrame:
    """Create daily summary of passers, exposure, and holdings."""
    summary_data = []
    
    if hasattr(portfolio_outputs, 'weights_final') and portfolio_outputs.weights_final is not None:
        weights = portfolio_outputs.weights_final
        
        for date in weights.index:
            # Count non-zero positions
            held_symbols = weights.loc[date][weights.loc[date] != 0].index.tolist()
            held_count = len(held_symbols)
            
            # Calculate gross/net exposure
            gross_exposure = weights.loc[date].abs().sum()
            net_exposure = weights.loc[date].sum()
            
            # Count passers for this date
            date_signals = signals_with_gates[signals_with_gates['asof'] == date]
            passers_count = len(date_signals[date_signals.get('passed_gates', False)])
            
            summary_data.append({
                'date': date,
                'held_count': held_count,
                'held_symbols': ','.join(held_symbols) if held_symbols else '',
                'gross_exposure': gross_exposure,
                'net_exposure': net_exposure,
                'passers_count': passers_count,
                'selection_rate': held_count / max(passers_count, 1) if passers_count > 0 else 0
            })
    
    return pd.DataFrame(summary_data)


def _create_turnover_analysis(portfolio_outputs) -> pd.DataFrame:
    """Create turnover analysis from portfolio returns."""
    turnover_data = []
    
    if hasattr(portfolio_outputs, 'net') and portfolio_outputs.net is not None:
        returns = portfolio_outputs.net
        
        # Calculate rolling turnover metrics
        window = min(20, len(returns))
        if window > 1:
            rolling_vol = returns.rolling(window).std() * np.sqrt(252)
            rolling_mean = returns.rolling(window).mean() * 252
            
            for i, date in enumerate(returns.index):
                turnover_data.append({
                    'date': date,
                    'daily_return': returns.loc[date],
                    'rolling_vol_20d': rolling_vol.loc[date] if not pd.isna(rolling_vol.loc[date]) else np.nan,
                    'rolling_mean_20d': rolling_mean.loc[date] if not pd.isna(rolling_mean.loc[date]) else np.nan,
                    'cumulative_return': (1 + returns.loc[:date]).prod() - 1,
                    'max_drawdown': _calculate_max_drawdown(returns.loc[:date])
                })
    
    return pd.DataFrame(turnover_data)


def _create_portfolio_diagnostics(portfolio_outputs) -> Dict[str, Any]:
    """Create portfolio diagnostics summary."""
    diagnostics = {
        'timestamp': datetime.now().isoformat(),
        'data_hash': getattr(portfolio_outputs, 'data_hash', None),
        'sample_span': {
            'start': str(portfolio_outputs.price_panel.index.min()) if hasattr(portfolio_outputs, 'price_panel') else None,
            'end': str(portfolio_outputs.price_panel.index.max()) if hasattr(portfolio_outputs, 'price_panel') else None
        },
        'portfolio_stats': {}
    }
    
    if hasattr(portfolio_outputs, 'net') and portfolio_outputs.net is not None:
        returns = portfolio_outputs.net
        diagnostics['portfolio_stats'] = {
            'total_return': float((1 + returns).prod() - 1),
            'annualized_return': float(returns.mean() * 252),
            'annualized_volatility': float(returns.std() * np.sqrt(252)),
            'sharpe_ratio': float(returns.mean() / returns.std() * np.sqrt(252)) if returns.std() > 0 else np.nan,
            'max_drawdown': float(_calculate_max_drawdown(returns)),
            'hit_rate': float((returns > 0).mean()),
            'n_days': len(returns),
            'n_trades': len(returns[returns != 0])
        }
    
    if hasattr(portfolio_outputs, 'weights_final') and portfolio_outputs.weights_final is not None:
        weights = portfolio_outputs.weights_final
        diagnostics['exposure_stats'] = {
            'max_gross_exposure': float(weights.abs().sum(axis=1).max()),
            'mean_gross_exposure': float(weights.abs().sum(axis=1).mean()),
            'max_net_exposure': float(weights.sum(axis=1).max()),
            'min_net_exposure': float(weights.sum(axis=1).min()),
            'max_held_count': int(weights.astype(bool).sum(axis=1).max()),
            'mean_held_count': float(weights.astype(bool).sum(axis=1).mean())
        }
    
    return diagnostics


def _create_signal_coverage(signals_with_gates: pd.DataFrame) -> pd.DataFrame:
    """Create signal coverage analysis."""
    coverage_data = []
    
    # Group by date and analyze signal coverage
    for date in signals_with_gates['asof'].unique():
        date_signals = signals_with_gates[signals_with_gates['asof'] == date]
        
        total_signals = len(date_signals)
        passed_signals = len(date_signals[date_signals.get('passed_gates', False)])
        
        # Break down by gate
        breakout_passed = len(date_signals[date_signals.get('gate_breakout', False)])
        regime_passed = len(date_signals[date_signals.get('gate_regime', False)])
        liquidity_passed = len(date_signals[date_signals.get('gate_liquidity', False)])
        
        coverage_data.append({
            'date': date,
            'total_signals': total_signals,
            'passed_signals': passed_signals,
            'pass_rate': passed_signals / max(total_signals, 1),
            'breakout_passed': breakout_passed,
            'regime_passed': regime_passed,
            'liquidity_passed': liquidity_passed,
            'breakout_rate': breakout_passed / max(total_signals, 1),
            'regime_rate': regime_passed / max(total_signals, 1),
            'liquidity_rate': liquidity_passed / max(total_signals, 1)
        })
    
    return pd.DataFrame(coverage_data)


def _calculate_max_drawdown(returns: pd.Series) -> float:
    """Calculate maximum drawdown from returns series."""
    if len(returns) == 0:
        return 0.0
    
    cumulative = (1 + returns).cumprod()
    running_max = cumulative.expanding().max()
    drawdown = (cumulative - running_max) / running_max
    return float(drawdown.min())

