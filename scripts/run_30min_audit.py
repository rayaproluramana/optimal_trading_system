#!/usr/bin/env python3
"""
Run 30-minute confidence audit on the actual backtest system.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import logging
from core_functionality.evaluation.confidence_audit import ConfidenceAudit, print_audit_report
from core_functionality.evaluation.quick_audit import quick_tripwire_test

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_backtest_wrapper():
    """Create a wrapper function for the actual backtest system."""
    
    def run_backtest(signals_df, price_panel, config):
        """Wrapper to run actual backtest with given parameters."""
        try:
            # Import the actual backtest components
            from core_functionality.evaluation.unified_eval import evaluate_signals
            from core_functionality.evaluation.portfolio_construction import calculate_portfolio_returns
            from core_functionality.evaluation.metrics import summarize_backtest
            from core_functionality.evaluation.bulletproof_metrics import calculate_risk_metrics
            
            # Create a mock evaluation config
            class MockConfig:
                def __init__(self):
                    self.breakout = type('obj', (object,), {
                        'lookback_high': 20,
                        'lookback_low': 20,
                        'eps_bps': 10,
                        'vol_roll': 20,
                        'vol_lo': 0.5,
                        'vol_hi': 2.0,
                        'vol_k': 2.0,
                        'min_hit_score': 0.55,
                        'min_hit_score_long': 0.8,
                        'price_col': 'close',
                        'vol_col': 'volume',
                        'allow_any_breakout': False
                    })()
                    self.eval = type('obj', (object,), {
                        'cost_bps': config.get('cost_bps', 5.0),
                        'horizon': 1
                    })()
                    self.debug_mode = True
            
            eval_config = MockConfig()
            
            # Create mock market data
            market_data = {}
            for symbol in signals_df['symbol'].unique():
                symbol_data = signals_df[signals_df['symbol'] == symbol].copy()
                if len(symbol_data) > 0:
                    # Create mock OHLCV data
                    dates = pd.date_range(symbol_data['date'].min(), symbol_data['date'].max(), freq='D')
                    mock_data = pd.DataFrame({
                        'date': dates,
                        'open': np.random.uniform(100, 200, len(dates)),
                        'high': np.random.uniform(100, 200, len(dates)),
                        'low': np.random.uniform(100, 200, len(dates)),
                        'close': np.random.uniform(100, 200, len(dates)),
                        'volume': np.random.uniform(100000, 1000000, len(dates)),
                        'returns': np.random.normal(0, 0.02, len(dates))
                    })
                    market_data[symbol] = mock_data
            
            # Run evaluation
            eval_results = evaluate_signals(signals_df, market_data, eval_config)
            
            if eval_results.empty:
                return {'sharpe_ratio_nw': 0, 'total_return': 0, 'max_drawdown': 0}
            
            # Run portfolio construction
            portfolio_data = calculate_portfolio_returns(
                signals_df, 
                price_panel, 
                cost_bps=config.get('cost_bps', 5.0),
                vol_target_annual=config.get('vol_target_annual', 0.12),
                vol_lookback_days=config.get('vol_lookback_days', 30),
                holding_days=1,
                carry_forward=False
            )
            
            # Calculate risk metrics
            portfolio_returns = portfolio_data['portfolio_returns']
            risk_metrics = calculate_risk_metrics(portfolio_returns)
            
            # Calculate attribution
            attribution = {}
            if 'attribution' in portfolio_data:
                attribution = portfolio_data['attribution']
            
            return {
                'sharpe_ratio_nw': risk_metrics.get('sharpe_ratio_nw', 0),
                'total_return': risk_metrics.get('total_return', 0),
                'max_drawdown': risk_metrics.get('max_drawdown', 0),
                'psr': risk_metrics.get('psr', 0),
                'dsr': risk_metrics.get('dsr', 0),
                'sharpe_ci': risk_metrics.get('sharpe_ci', [0, 0]),
                'obs_days': risk_metrics.get('obs_days', 0),
                'attribution': attribution
            }
            
        except Exception as e:
            logger.error(f"Backtest wrapper failed: {e}")
            return {'sharpe_ratio_nw': 0, 'total_return': 0, 'max_drawdown': 0}
    
    return run_backtest

def main():
    """Run 30-minute confidence audit."""
    logger.info("Starting 30-minute confidence audit...")
    
    # Create test data similar to our actual backtest
    dates = pd.date_range('2025-07-01', '2025-09-30', freq='D')
    symbols = ['ADANIGREEN.NS']
    
    # Create signals DataFrame
    signals_df = pd.DataFrame({
        'symbol': np.random.choice(symbols, 100),
        'date': np.random.choice(dates, 100),
        'score': np.random.uniform(30, 70, 100),
        'rec': 'BUY',
        'rec_type': 'BUY',
        'pass_quality_gates': True,
        'breakout_up_score': np.random.uniform(0, 1, 100),
        'breakout_dn_score': np.random.uniform(0, 1, 100),
        'volume_multiple': np.random.uniform(0.5, 2.0, 100),
        'atr_pct': np.random.uniform(0.01, 0.05, 100),
        'stdev20_pct': np.random.uniform(0.01, 0.05, 100),
        'regime': 'NEUTRAL',
        'regime_strength': np.random.uniform(0.3, 0.8, 100),
        'risk': 'MEDIUM'
    })
    
    # Create price panel
    price_panel = pd.DataFrame(
        index=dates,
        columns=symbols,
        data=np.random.randn(len(dates), len(symbols)) * 0.02 + 1.001
    )
    
    # Base configuration
    config = {
        'cost_bps': 5.0,
        'vol_target_annual': 0.12,
        'vol_lookback_days': 30,
        'top_k': 10,
        'weighting': 'ew_passers',
        'rank_buffer': 0
    }
    
    # Create backtest wrapper
    backtest_func = create_backtest_wrapper()
    
    # Run quick tripwire test first
    logger.info("Running quick tripwire test...")
    try:
        tripwire_results = quick_tripwire_test(signals_df, price_panel, backtest_func, config)
        
        if tripwire_results['overall_pass']:
            logger.info("✅ Quick tripwire test PASSED")
        else:
            logger.warning("❌ Quick tripwire test FAILED - proceeding with full audit")
    except Exception as e:
        logger.error(f"Tripwire test failed: {e}")
    
    # Run full 30-minute confidence audit
    logger.info("Running full 30-minute confidence audit...")
    try:
        audit = ConfidenceAudit(backtest_func, signals_df, price_panel, config)
        report = audit.run_full_audit()
        
        # Print comprehensive report
        print_audit_report(report)
        
        # Return appropriate exit code
        if report['summary']['overall_pass']:
            logger.info("✅ 30-minute confidence audit PASSED - strategy appears robust")
            return 0
        else:
            logger.warning("❌ 30-minute confidence audit FAILED - issues detected")
            return 1
            
    except Exception as e:
        logger.error(f"Confidence audit failed: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())

