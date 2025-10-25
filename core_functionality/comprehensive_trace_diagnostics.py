#!/usr/bin/env python3
"""
Comprehensive Signal -> Gate -> Trade Trace Diagnostics
====================================================

Implements drop-in diagnostic checks to trace exactly where/why each candidate dies
and why some breakouts weren't traded.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from pathlib import Path

# Import calibration analysis
from core_functionality.score_calibration_analysis import run_comprehensive_calibration_analysis

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class ComprehensiveTraceDiagnostics:
    """Comprehensive diagnostics for signal -> gate -> trade tracing."""
    
    def __init__(self, results_dir: str = "results"):
        """
        Initialize comprehensive trace diagnostics.
        
        Args:
            results_dir: Directory for diagnostic outputs
        """
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(exist_ok=True)
        logger.info(f"ComprehensiveTraceDiagnostics initialized with results_dir: {self.results_dir}")
    
    def prove_indicators_exist(self, ti_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Prove the indicators exist (once per run).
        
        Args:
            ti_df: DataFrame with technical indicators
            
        Returns:
            Dictionary with indicator verification results
        """
        logger.info("Proving technical indicators exist...")
        
        try:
            # Core indicator keywords to check
            indicator_keywords = ["sma", "ema", "dma", "rsi", "macd", "atr", "bb", "donchian", "stdev"]
            
            # Find columns matching indicator keywords
            indicator_columns = []
            for col in sorted(ti_df.columns):
                if any(keyword in col.lower() for keyword in indicator_keywords):
                    indicator_columns.append(col)
            
            result = {
                'total_columns': len(ti_df.columns),
                'indicator_columns': indicator_columns,
                'indicator_count': len(indicator_columns),
                'coverage': len(indicator_columns) / len(ti_df.columns) if len(ti_df.columns) > 0 else 0
            }
            
            # Print detailed indicator list
            logger.info(f"TA columns (count={len(ti_df.columns)}):")
            for col in sorted(ti_df.columns):
                if any(k in col.lower() for k in indicator_keywords):
                    logger.info(f"  {col}")
            
            logger.info(f"Found {len(indicator_columns)} indicator columns out of {len(ti_df.columns)} total")
            return result
            
        except Exception as e:
            logger.error(f"Error proving indicators exist: {e}")
            return {}
    
    def create_signal_gate_trade_trace(self, signals_pre: pd.DataFrame, 
                                     signals_post: pd.DataFrame) -> pd.DataFrame:
        """
        Create full signal -> gate -> trade trace.
        
        Args:
            signals_pre: Raw signals DataFrame
            signals_post: Signals with gate results
            
        Returns:
            DataFrame with complete trace
        """
        logger.info("Creating signal -> gate -> trade trace...")
        
        try:
            # Core columns for analysis
            cols_core = ["date", "symbol", "close", "volume", "atr", "stdev20_pct", "score",
                        "breakout_up_score", "volume_multiple", "regime_strength"]
            
            # Gate columns
            cols_gates = ["gate_breakout", "gate_regime", "gate_liquidity", "passed_gates"]
            
            # Ensure we have the required columns
            available_core = [col for col in cols_core if col in signals_pre.columns]
            available_gates = [col for col in cols_gates if col in signals_post.columns]
            
            # Create trace DataFrame
            dbg = signals_pre[available_core].merge(
                signals_post[["date", "symbol"] + available_gates], 
                on=["date", "symbol"], 
                how="left"
            )
            
            # Add gap to breakout if ref_high/current_price available
            if {"ref_high", "current_price"}.issubset(dbg.columns):
                dbg["gap_to_ref_high_atr"] = (dbg["current_price"] - dbg["ref_high"]) / dbg["atr"]
            elif "ref_high" in dbg.columns and "close" in dbg.columns:
                dbg["gap_to_ref_high_atr"] = (dbg["close"] - dbg["ref_high"]) / dbg["atr"]
            
            # Add diagnosis column
            def reason(row):
                if not row.get("gate_breakout", True): 
                    return "blocked: breakout gate"
                if not row.get("gate_liquidity", True): 
                    return "blocked: liquidity gate"
                if not row.get("gate_regime", True):   
                    return "blocked: regime gate"
                return "passed gates"
            
            dbg["diagnosis"] = dbg.apply(reason, axis=1)
            
            logger.info(f"Signal trace created: {len(dbg)} signals traced")
            return dbg
            
        except Exception as e:
            logger.error(f"Error creating signal trace: {e}")
            return pd.DataFrame()
    
    def analyze_missed_breakouts(self, trace_df: pd.DataFrame) -> pd.DataFrame:
        """
        Analyze missed breakouts with high scores.
        
        Args:
            trace_df: DataFrame with signal trace
            
        Returns:
            DataFrame with missed breakouts analysis
        """
        logger.info("Analyzing missed breakouts...")
        
        try:
            # Find high-score signals that didn't pass gates
            missed = trace_df.query("breakout_up_score >= 0.8 and passed_gates == False")
            
            if not missed.empty:
                analysis_cols = ["date", "symbol", "breakout_up_score", "volume_multiple",
                               "gate_breakout", "gate_liquidity", "gate_regime", "diagnosis"]
                
                # Add gap analysis if available
                if "gap_to_ref_high_atr" in missed.columns:
                    analysis_cols.append("gap_to_ref_high_atr")
                
                missed_analysis = missed[analysis_cols].sort_values(
                    ["date", "breakout_up_score"], 
                    ascending=[True, False]
                )
                
                logger.info(f"Found {len(missed_analysis)} missed breakouts with score >= 0.8")
                return missed_analysis
            else:
                logger.info("No missed breakouts found with score >= 0.8")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Error analyzing missed breakouts: {e}")
            return pd.DataFrame()
    
    def analyze_daily_chokepoints(self, signals_post: pd.DataFrame, 
                                breadth_floor: int = 1) -> Dict[str, Any]:
        """
        Analyze daily chokepoints (breadth & rebalancing).
        
        Args:
            signals_post: Signals with gate results
            breadth_floor: Minimum breadth floor
            
        Returns:
            Dictionary with daily chokepoint analysis
        """
        logger.info("Analyzing daily chokepoints...")
        
        try:
            # Get passers
            passers = signals_post.loc[signals_post["passed_gates"]]
            
            if passers.empty:
                return {"error": "No passers found"}
            
            # Daily passers count
            daily_pass = passers.groupby("date").size().rename("n_passers")
            
            # Statistics
            stats = daily_pass.describe()
            
            # Dates where breadth killed trading
            dates_below = daily_pass[daily_pass < breadth_floor]
            
            result = {
                'daily_passers_stats': stats.to_dict(),
                'breadth_floor': breadth_floor,
                'dates_below_floor': dates_below.index.tolist(),
                'total_days': len(daily_pass),
                'days_below_floor': len(dates_below),
                'min_passers': daily_pass.min(),
                'max_passers': daily_pass.max(),
                'mean_passers': daily_pass.mean()
            }
            
            logger.info(f"Daily chokepoints analysis: {len(dates_below)} days below breadth floor")
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing daily chokepoints: {e}")
            return {}
    
    def check_execution_sanity(self, portfolio_outputs: Any) -> Dict[str, Any]:
        """
        Check OFFSIDE / execution sanity (weights must lead returns by 1 bar).
        
        Args:
            portfolio_outputs: Portfolio construction outputs
            
        Returns:
            Dictionary with execution sanity check results
        """
        logger.info("Checking execution sanity...")
        
        try:
            result = {}
            
            # Check weight/return alignment
            if hasattr(portfolio_outputs, 'weights_final') and hasattr(portfolio_outputs, 'returns_panel'):
                w_idx = portfolio_outputs.weights_final.index
                r_idx = portfolio_outputs.returns_panel.index
                
                # Find overlaps (should be empty with strict next-bar)
                overlaps = w_idx.intersection(r_idx)
                result['offside_overlaps'] = list(overlaps)[:5]
                result['offside_count'] = len(overlaps)
                
                logger.info(f"OFFSIDE overlaps: {list(overlaps)[:5]}")
            
            # Check portfolio construction results
            if hasattr(portfolio_outputs, 'weights_final'):
                weights_shape = portfolio_outputs.weights_final.shape
                result['targets_built'] = weights_shape
                
                if hasattr(portfolio_outputs, 'gross'):
                    gross_stats = {
                        'min': portfolio_outputs.gross.min(),
                        'max': portfolio_outputs.gross.max(),
                        'mean': portfolio_outputs.gross.mean()
                    }
                    result['gross_exposure'] = gross_stats
                    
                    logger.info(f"Targets built: {weights_shape}")
                    logger.info(f"Gross exposure (min/max/mean): {gross_stats['min']:.3f}/{gross_stats['max']:.3f}/{gross_stats['mean']:.3f}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error checking execution sanity: {e}")
            return {}
    
    def drilldown_symbol_date(self, trace_df: pd.DataFrame, 
                            symbol: str, date: str) -> pd.DataFrame:
        """
        Per-stock/date "missed breakout" drilldown.
        
        Args:
            trace_df: DataFrame with signal trace
            symbol: Symbol to analyze
            date: Date to analyze
            
        Returns:
            DataFrame with drilldown analysis
        """
        logger.info(f"Drilling down on {symbol} for {date}...")
        
        try:
            view_cols = ["date", "symbol", "close", "breakout_up_score", "volume_multiple",
                        "gate_breakout", "gate_liquidity", "gate_regime", "passed_gates", "diagnosis"]
            
            # Add technical indicators if available
            tech_indicators = ["rsi14", "sma50", "sma200"]
            for indicator in tech_indicators:
                if indicator in trace_df.columns:
                    view_cols.append(indicator)
            
            # Add gap analysis if available
            gap_cols = ["ref_high", "current_price", "gap_to_ref_high_atr"]
            for col in gap_cols:
                if col in trace_df.columns:
                    view_cols.append(col)
            
            # Filter and select
            view = trace_df.query(f"symbol == '{symbol}' and date == '{date}'")[view_cols]
            
            logger.info(f"Drilldown complete: {len(view)} records found")
            return view
            
        except Exception as e:
            logger.error(f"Error drilling down on {symbol}/{date}: {e}")
            return pd.DataFrame()
    
    def generate_comprehensive_report(self, trace_df: pd.DataFrame,
                                    daily_chokepoints: Dict[str, Any],
                                    execution_sanity: Dict[str, Any],
                                    missed_breakouts: pd.DataFrame) -> str:
        """
        Generate comprehensive diagnostic report.
        
        Args:
            trace_df: DataFrame with signal trace
            daily_chokepoints: Daily chokepoint analysis results
            execution_sanity: Execution sanity check results
            missed_breakouts: Missed breakouts analysis
            
        Returns:
            String with comprehensive report
        """
        logger.info("Generating comprehensive diagnostic report...")
        
        try:
            report = []
            report.append("=" * 80)
            report.append("COMPREHENSIVE SIGNAL -> GATE -> TRADE TRACE REPORT")
            report.append("=" * 80)
            
            # Signal trace summary
            report.append("\n1. SIGNAL TRACE SUMMARY")
            report.append("-" * 50)
            report.append(f"Total signals traced: {len(trace_df)}")
            
            if not trace_df.empty:
                diagnosis_counts = trace_df['diagnosis'].value_counts()
                report.append("\nSignal outcomes:")
                for diagnosis, count in diagnosis_counts.items():
                    report.append(f"  {diagnosis}: {count}")
            
            # Missed breakouts
            report.append("\n2. MISSED BREAKOUTS ANALYSIS")
            report.append("-" * 50)
            if not missed_breakouts.empty:
                report.append(f"High-score signals that didn't trade: {len(missed_breakouts)}")
                report.append("\nTop missed breakouts:")
                for _, row in missed_breakouts.head(10).iterrows():
                    report.append(f"  {row['date']} {row['symbol']}: score={row['breakout_up_score']:.3f}, {row['diagnosis']}")
            else:
                report.append("No high-score signals missed")
            
            # Daily chokepoints
            report.append("\n3. DAILY CHOKEPOINTS")
            report.append("-" * 50)
            if daily_chokepoints and 'error' not in daily_chokepoints:
                report.append(f"Days below breadth floor: {daily_chokepoints.get('days_below_floor', 0)}")
                report.append(f"Mean daily passers: {daily_chokepoints.get('mean_passers', 0):.1f}")
                report.append(f"Min/Max daily passers: {daily_chokepoints.get('min_passers', 0)}/{daily_chokepoints.get('max_passers', 0)}")
            
            # Execution sanity
            report.append("\n4. EXECUTION SANITY CHECK")
            report.append("-" * 50)
            if execution_sanity:
                offside_count = execution_sanity.get('offside_count', 0)
                report.append(f"OFFSIDE overlaps: {offside_count}")
                if offside_count > 0:
                    overlaps = execution_sanity.get('offside_overlaps', [])
                    report.append(f"Overlap dates: {overlaps}")
                
                targets_built = execution_sanity.get('targets_built', (0, 0))
                report.append(f"Targets built: {targets_built}")
            
            report.append("\n" + "=" * 80)
            
            report_text = "\n".join(report)
            logger.info("Comprehensive report generated successfully")
            return report_text
            
        except Exception as e:
            logger.error(f"Error generating comprehensive report: {e}")
            return f"Error generating report: {e}"
    
    def export_diagnostic_data(self, trace_df: pd.DataFrame,
                             daily_chokepoints: Dict[str, Any],
                             execution_sanity: Dict[str, Any],
                             missed_breakouts: pd.DataFrame) -> Dict[str, str]:
        """
        Export diagnostic data to files.
        
        Args:
            trace_df: DataFrame with signal trace
            daily_chokepoints: Daily chokepoint analysis results
            execution_sanity: Execution sanity check results
            missed_breakouts: Missed breakouts analysis
            
        Returns:
            Dictionary with exported file paths
        """
        logger.info("Exporting comprehensive diagnostic data...")
        
        try:
            exported_files = {}
            
            # Export signal trace
            if not trace_df.empty:
                trace_file = self.results_dir / "comprehensive_signal_trace.csv"
                trace_df.to_csv(trace_file, index=False)
                exported_files['signal_trace'] = str(trace_file)
            
            # Export missed breakouts
            if not missed_breakouts.empty:
                missed_file = self.results_dir / "missed_breakouts_analysis.csv"
                missed_breakouts.to_csv(missed_file, index=False)
                exported_files['missed_breakouts'] = str(missed_file)
            
            # Export daily chokepoints
            if daily_chokepoints and 'error' not in daily_chokepoints:
                chokepoint_file = self.results_dir / "daily_chokepoints_analysis.json"
                import json
                with open(chokepoint_file, 'w') as f:
                    json.dump(daily_chokepoints, f, indent=2, default=str)
                exported_files['daily_chokepoints'] = str(chokepoint_file)
            
            # Export execution sanity
            if execution_sanity:
                sanity_file = self.results_dir / "execution_sanity_check.json"
                import json
                with open(sanity_file, 'w') as f:
                    json.dump(execution_sanity, f, indent=2, default=str)
                exported_files['execution_sanity'] = str(sanity_file)
            
            logger.info(f"Comprehensive diagnostic data exported to {len(exported_files)} files")
            return exported_files
            
        except Exception as e:
            logger.error(f"Error exporting diagnostic data: {e}")
            return {}


def run_comprehensive_trace_diagnostics(signals_pre: pd.DataFrame,
                                      signals_post: pd.DataFrame,
                                      ti_df: pd.DataFrame,
                                      portfolio_outputs: Any,
                                      breadth_floor: int = 1,
                                      results_dir: str = "results") -> Dict[str, Any]:
    """
    Run comprehensive trace diagnostics.
    
    Args:
        signals_pre: Raw signals DataFrame
        signals_post: Signals with gate results
        ti_df: Technical indicators DataFrame
        portfolio_outputs: Portfolio construction outputs
        breadth_floor: Minimum breadth floor
        results_dir: Directory for results
        
    Returns:
        Dictionary with comprehensive diagnostic results
    """
    diagnostics = ComprehensiveTraceDiagnostics(results_dir)
    
    # Run all diagnostics
    results = {}
    
    # 1. Prove indicators exist
    results['indicator_verification'] = diagnostics.prove_indicators_exist(ti_df)
    
    # 2. Create signal trace
    trace_df = diagnostics.create_signal_gate_trade_trace(signals_pre, signals_post)
    results['signal_trace'] = trace_df
    
    # 3. Analyze missed breakouts
    missed_breakouts = diagnostics.analyze_missed_breakouts(trace_df)
    results['missed_breakouts'] = missed_breakouts
    
    # 4. Analyze daily chokepoints
    daily_chokepoints = diagnostics.analyze_daily_chokepoints(signals_post, breadth_floor)
    results['daily_chokepoints'] = daily_chokepoints
    
    # 5. Check execution sanity
    execution_sanity = diagnostics.check_execution_sanity(portfolio_outputs)
    results['execution_sanity'] = execution_sanity
    
    # 6. Run comprehensive calibration analysis
    logger.info("Running comprehensive calibration analysis...")
    try:
        if portfolio_outputs and hasattr(portfolio_outputs, 'price_panel'):
            price_panel = portfolio_outputs.price_panel
            
            # Run calibration analysis
            calibration_results = run_comprehensive_calibration_analysis(
                signals_df=signals_pre,
                signals_post=signals_post,
                price_panel=price_panel,
                market_data=None,  # Will be passed if available
                results_dir=results_dir
            )
            results['calibration_analysis'] = calibration_results
            
            # Log key insights
            if calibration_results and 'recommendations' in calibration_results:
                recommendations = calibration_results['recommendations']
                logger.info("=== CALIBRATION ANALYSIS RECOMMENDATIONS ===")
                for i, rec in enumerate(recommendations, 1):
                    logger.info(f"{i}. {rec}")
            
            # Also run rejected signal analysis
            rejected_results = run_rejected_signal_analysis(
                signals_post=signals_post,
                price_panel=price_panel,
                horizons=(1, 3, 5, 7),
                results_dir=results_dir
            )
            results['rejected_signal_analysis'] = rejected_results
            
            if rejected_results and rejected_results.get('overall_comparison') is not None:
                overall = rejected_results['overall_comparison']
                logger.info("Rejected signal analysis completed successfully")
                
                # Log key insights
                if not overall.empty:
                    logger.info("=== REJECTED SIGNAL OUTCOMES ===")
                    for col in overall.columns:
                        if col in overall.index:
                            logger.info(f"{col}: {overall.loc[col, col] if col in overall.columns else 'N/A'}")
            else:
                logger.warning("Rejected signal analysis returned no results")
        else:
            logger.warning("No price panel available for calibration analysis")
    except Exception as e:
        logger.error(f"Error running calibration analysis: {e}")
        import traceback
        traceback.print_exc()
        results['calibration_analysis'] = {}
        results['rejected_signal_analysis'] = {}
    
    # 7. Generate comprehensive report
    comprehensive_report = diagnostics.generate_comprehensive_report(
        trace_df, daily_chokepoints, execution_sanity, missed_breakouts
    )
    results['comprehensive_report'] = comprehensive_report
    
    # 8. Export data
    exported_files = diagnostics.export_diagnostic_data(
        trace_df, daily_chokepoints, execution_sanity, missed_breakouts
    )
    results['exported_files'] = exported_files
    
    logger.info("Comprehensive trace diagnostics completed successfully")
    return results


if __name__ == "__main__":
    # Test the comprehensive trace diagnostics
    import pandas as pd
    import numpy as np
    
    # Create sample data
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    symbols = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    
    signals_pre_data = []
    signals_post_data = []
    ti_data = []
    
    for date in dates:
        for symbol in symbols:
            signals_pre_data.append({
                'date': date,
                'symbol': symbol,
                'close': np.random.uniform(100, 500),
                'volume': np.random.uniform(1000000, 10000000),
                'atr': np.random.uniform(1, 10),
                'stdev20_pct': np.random.uniform(0.01, 0.05),
                'score': np.random.uniform(0, 1),
                'breakout_up_score': np.random.uniform(0, 1),
                'volume_multiple': np.random.uniform(0.5, 3.0),
                'regime_strength': np.random.uniform(0, 1)
            })
            
            signals_post_data.append({
                'date': date,
                'symbol': symbol,
                'gate_breakout': np.random.choice([True, False], p=[0.2, 0.8]),
                'gate_regime': np.random.choice([True, False], p=[0.8, 0.2]),
                'gate_liquidity': np.random.choice([True, False], p=[0.9, 0.1]),
                'passed_gates': np.random.choice([True, False], p=[0.1, 0.9])
            })
    
    signals_pre = pd.DataFrame(signals_pre_data)
    signals_post = pd.DataFrame(signals_post_data)
    
    # Create technical indicators DataFrame
    ti_data = []
    for date in dates:
        for symbol in symbols:
            ti_data.append({
                'date': date,
                'symbol': symbol,
                'sma_50': np.random.uniform(100, 500),
                'sma_200': np.random.uniform(100, 500),
                'ema_12': np.random.uniform(100, 500),
                'rsi_14': np.random.uniform(20, 80),
                'macd': np.random.uniform(-5, 5),
                'atr_14': np.random.uniform(1, 10),
                'bb_upper': np.random.uniform(100, 500),
                'bb_lower': np.random.uniform(100, 500),
                'donchian_high': np.random.uniform(100, 500),
                'stdev_20': np.random.uniform(1, 10)
            })
    
    ti_df = pd.DataFrame(ti_data)
    
    # Mock portfolio outputs
    class MockPortfolioOutputs:
        def __init__(self):
            self.weights_final = pd.DataFrame(
                np.random.uniform(0, 0.1, (100, 5)),
                index=pd.date_range('2024-01-01', periods=100),
                columns=['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
            )
            self.returns_panel = pd.DataFrame(
                np.random.uniform(-0.05, 0.05, (100, 5)),
                index=pd.date_range('2024-01-02', periods=100),  # Offset by 1 day
                columns=['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
            )
            self.gross = pd.Series(np.random.uniform(0.5, 1.0, 100), index=self.weights_final.index)
    
    portfolio_outputs = MockPortfolioOutputs()
    
    # Run diagnostics
    results = run_comprehensive_trace_diagnostics(
        signals_pre, signals_post, ti_df, portfolio_outputs
    )
    
    print("Comprehensive trace diagnostics test completed!")
    print(f"Signal trace: {len(results['signal_trace'])} signals")
    print(f"Missed breakouts: {len(results['missed_breakouts'])}")
    print(f"Exported files: {list(results['exported_files'].keys())}")
