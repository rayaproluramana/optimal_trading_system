#!/usr/bin/env python3
"""
Signal Trace Diagnostics
========================

Diagnostic tools to trace signal -> gate -> portfolio path and identify bottlenecks.
Implements the "Why did we miss this breakout?" checklist.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class SignalTraceDiagnostics:
    """Diagnostic tools for tracing signal flow and identifying bottlenecks."""
    
    def __init__(self, results_dir: str = "results"):
        """
        Initialize signal trace diagnostics.
        
        Args:
            results_dir: Directory containing persisted results
        """
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(exist_ok=True)
        logger.info(f"SignalTraceDiagnostics initialized with results_dir: {self.results_dir}")
    
    def verify_indicators_exist(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Verify that all required indicators exist in the DataFrame.
        
        Args:
            df: DataFrame with technical indicators
            
        Returns:
            Dictionary with indicator verification results
        """
        logger.info("Verifying technical indicators exist")
        
        required_indicators = {
            'trend': ['sma_50', 'sma_200', 'ema_12', 'ema_26'],
            'momentum': ['rsi_14', 'macd', 'macd_signal', 'macd_histogram'],
            'volatility': ['atr_14', 'bb_upper', 'bb_lower', 'bb_middle'],
            'volume': ['volume_sma', 'volume_ratio', 'obv'],
            'breakout': ['donchian_high', 'donchian_low', 'ref_high', 'ref_low']
        }
        
        results = {
            'total_columns': len(df.columns),
            'column_list': list(df.columns),
            'missing_indicators': {},
            'present_indicators': {},
            'coverage': {}
        }
        
        for category, indicators in required_indicators.items():
            missing = []
            present = []
            
            for indicator in indicators:
                # Check for exact match or partial match
                matches = [col for col in df.columns if indicator.lower() in col.lower()]
                if matches:
                    present.extend(matches)
                else:
                    missing.append(indicator)
            
            results['missing_indicators'][category] = missing
            results['present_indicators'][category] = present
            results['coverage'][category] = len(present) / len(indicators)
        
        logger.info(f"Indicator verification complete: {results['total_columns']} total columns")
        for category, coverage in results['coverage'].items():
            logger.info(f"  {category}: {coverage:.1%} coverage")
        
        return results
    
    def trace_signal_flow(self, signals_df: pd.DataFrame, 
                         portfolio_outputs: Optional[Any] = None) -> pd.DataFrame:
        """
        Trace the complete signal flow from generation to portfolio construction.
        
        Args:
            signals_df: DataFrame with signals and gate results
            portfolio_outputs: Optional portfolio construction outputs
            
        Returns:
            DataFrame with complete signal trace
        """
        logger.info("Tracing complete signal flow")
        
        try:
            trace_df = signals_df.copy()
            
            # Add gap analysis
            if 'ref_high' in trace_df.columns and 'close' in trace_df.columns:
                trace_df['gap_to_ref_high'] = (trace_df['close'] - trace_df['ref_high']) / trace_df['close']
            
            if 'atr_14' in trace_df.columns:
                trace_df['gap_to_ref_high_atr'] = trace_df['gap_to_ref_high'] / trace_df['atr_14']
            
            # Add breakout proximity analysis
            if 'breakout_up_score' in trace_df.columns:
                trace_df['breakout_proximity'] = np.where(
                    trace_df['breakout_up_score'] > 0,
                    'triggered',
                    'missed'
                )
            
            # Add gate failure analysis
            gate_columns = [col for col in trace_df.columns if col.startswith('gate_')]
            if gate_columns:
                trace_df['gate_failures'] = trace_df[gate_columns].apply(
                    lambda row: [col for col in gate_columns if not row[col]], axis=1
                )
                trace_df['gate_failure_count'] = trace_df['gate_failures'].apply(len)
            
            # Add portfolio construction analysis
            if portfolio_outputs is not None:
                # This would need to be implemented based on PortfolioOutputs structure
                pass
            
            logger.info(f"Signal flow trace complete: {len(trace_df)} signals analyzed")
            return trace_df
            
        except Exception as e:
            logger.error(f"Error tracing signal flow: {e}")
            return signals_df
    
    def analyze_breakout_misses(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze why breakouts were missed using the "Why did we miss this breakout?" checklist.
        
        Args:
            signals_df: DataFrame with signals and gate results
            
        Returns:
            Dictionary with breakout miss analysis
        """
        logger.info("Analyzing breakout misses")
        
        try:
            analysis = {
                'total_signals': len(signals_df),
                'breakout_triggers': 0,
                'gate_failures': {},
                'portfolio_failures': {},
                'execution_failures': {},
                'summary': {}
            }
            
            # Count breakout triggers
            if 'breakout_up_score' in signals_df.columns:
                analysis['breakout_triggers'] = (signals_df['breakout_up_score'] > 0).sum()
            
            # Analyze gate failures
            gate_columns = [col for col in signals_df.columns if col.startswith('gate_')]
            for gate_col in gate_columns:
                if gate_col in signals_df.columns:
                    failures = (~signals_df[gate_col]).sum()
                    analysis['gate_failures'][gate_col] = failures
            
            # Analyze passed gates
            if 'passed_gates' in signals_df.columns:
                passed_count = signals_df['passed_gates'].sum()
                analysis['summary']['pass_rate'] = passed_count / len(signals_df)
                analysis['summary']['total_passed'] = passed_count
            
            # Analyze volume failures
            if 'volume_multiple' in signals_df.columns:
                vol_threshold = 1.5  # Conservative pack threshold
                vol_failures = (signals_df['volume_multiple'] < vol_threshold).sum()
                analysis['gate_failures']['volume_below_threshold'] = vol_failures
            
            # Analyze market trend failures
            if 'gate_market_trend' in signals_df.columns:
                trend_failures = (~signals_df['gate_market_trend']).sum()
                analysis['gate_failures']['market_trend_failed'] = trend_failures
            
            logger.info(f"Breakout miss analysis complete: {analysis['breakout_triggers']} triggers, {analysis['summary'].get('pass_rate', 0):.1%} pass rate")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing breakout misses: {e}")
            return {}
    
    def identify_daily_chokepoints(self, signals_df: pd.DataFrame) -> pd.DataFrame:
        """
        Identify daily chokepoints where breadth collapses.
        
        Args:
            signals_df: DataFrame with signals
            
        Returns:
            DataFrame with daily chokepoint analysis
        """
        logger.info("Identifying daily chokepoints")
        
        try:
            # Group by date and analyze
            daily_analysis = signals_df.groupby('date').agg({
                'symbol': 'count',
                'passed_gates': 'sum',
                'breakout_up_score': lambda x: (x > 0).sum(),
                'volume_multiple': lambda x: (x >= 1.5).sum(),
                'gate_market_trend': lambda x: x.sum() if 'gate_market_trend' in signals_df.columns else 0
            }).rename(columns={
                'symbol': 'total_signals',
                'passed_gates': 'passed_gates',
                'breakout_up_score': 'breakout_triggers',
                'volume_multiple': 'volume_passed',
                'gate_market_trend': 'trend_passed'
            })
            
            # Calculate pass rates
            daily_analysis['pass_rate'] = daily_analysis['passed_gates'] / daily_analysis['total_signals']
            daily_analysis['breakout_rate'] = daily_analysis['breakout_triggers'] / daily_analysis['total_signals']
            daily_analysis['volume_rate'] = daily_analysis['volume_passed'] / daily_analysis['total_signals']
            
            # Identify chokepoints
            daily_analysis['is_chokepoint'] = (
                (daily_analysis['passed_gates'] <= 1) |
                (daily_analysis['pass_rate'] < 0.1)
            )
            
            chokepoints = daily_analysis[daily_analysis['is_chokepoint']]
            
            logger.info(f"Daily chokepoint analysis complete: {len(chokepoints)} chokepoint days identified")
            return daily_analysis
            
        except Exception as e:
            logger.error(f"Error identifying daily chokepoints: {e}")
            return pd.DataFrame()
    
    def analyze_symbol_performance(self, signals_df: pd.DataFrame, 
                                 symbol: str) -> Dict[str, Any]:
        """
        Analyze performance for a specific symbol.
        
        Args:
            signals_df: DataFrame with signals
            symbol: Symbol to analyze
            
        Returns:
            Dictionary with symbol analysis
        """
        logger.info(f"Analyzing performance for symbol: {symbol}")
        
        try:
            symbol_data = signals_df[signals_df['symbol'] == symbol].copy()
            
            if symbol_data.empty:
                return {'error': f'No data found for symbol {symbol}'}
            
            analysis = {
                'symbol': symbol,
                'total_signals': len(symbol_data),
                'breakout_triggers': (symbol_data['breakout_up_score'] > 0).sum(),
                'gate_failures': {},
                'recent_signals': symbol_data.tail(5).to_dict('records')
            }
            
            # Analyze gate failures
            gate_columns = [col for col in symbol_data.columns if col.startswith('gate_')]
            for gate_col in gate_columns:
                failures = (~symbol_data[gate_col]).sum()
                analysis['gate_failures'][gate_col] = failures
            
            # Analyze recent performance
            recent = symbol_data.tail(10)
            analysis['recent_breakout_rate'] = (recent['breakout_up_score'] > 0).mean()
            analysis['recent_pass_rate'] = recent['passed_gates'].mean()
            
            logger.info(f"Symbol analysis complete for {symbol}: {analysis['breakout_triggers']} triggers")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing symbol {symbol}: {e}")
            return {'error': str(e)}
    
    def generate_diagnostic_report(self, signals_df: pd.DataFrame,
                                 portfolio_outputs: Optional[Any] = None) -> str:
        """
        Generate a comprehensive diagnostic report.
        
        Args:
            signals_df: DataFrame with signals
            portfolio_outputs: Optional portfolio construction outputs
            
        Returns:
            String with diagnostic report
        """
        logger.info("Generating comprehensive diagnostic report")
        
        try:
            report = []
            report.append("=" * 80)
            report.append("SIGNAL TRACE DIAGNOSTIC REPORT")
            report.append("=" * 80)
            
            # 1. Indicator verification
            indicator_results = self.verify_indicators_exist(signals_df)
            report.append("\n1. TECHNICAL INDICATORS VERIFICATION")
            report.append("-" * 50)
            report.append(f"Total columns: {indicator_results['total_columns']}")
            for category, coverage in indicator_results['coverage'].items():
                report.append(f"{category.title()}: {coverage:.1%} coverage")
            
            # 2. Breakout miss analysis
            breakout_analysis = self.analyze_breakout_misses(signals_df)
            report.append("\n2. BREAKOUT MISS ANALYSIS")
            report.append("-" * 50)
            report.append(f"Total signals: {breakout_analysis['total_signals']}")
            report.append(f"Breakout triggers: {breakout_analysis['breakout_triggers']}")
            report.append(f"Pass rate: {breakout_analysis['summary'].get('pass_rate', 0):.1%}")
            
            if breakout_analysis['gate_failures']:
                report.append("\nGate failures:")
                for gate, failures in breakout_analysis['gate_failures'].items():
                    report.append(f"  {gate}: {failures}")
            
            # 3. Daily chokepoints
            chokepoints = self.identify_daily_chokepoints(signals_df)
            if not chokepoints.empty:
                chokepoint_days = chokepoints[chokepoints['is_chokepoint']]
                report.append("\n3. DAILY CHOKEPOINTS")
                report.append("-" * 50)
                report.append(f"Chokepoint days: {len(chokepoint_days)}")
                if len(chokepoint_days) > 0:
                    report.append("Recent chokepoint dates:")
                    for date, row in chokepoint_days.tail(5).iterrows():
                        report.append(f"  {date}: {row['passed_gates']} passers, {row['pass_rate']:.1%} pass rate")
            
            # 4. Signal flow trace
            trace_df = self.trace_signal_flow(signals_df, portfolio_outputs)
            report.append("\n4. SIGNAL FLOW TRACE")
            report.append("-" * 50)
            report.append(f"Signals with gap analysis: {len(trace_df)}")
            
            if 'gap_to_ref_high_atr' in trace_df.columns:
                close_misses = trace_df[trace_df['gap_to_ref_high_atr'].between(-0.5, 0)]
                report.append(f"Close misses (within 0.5 ATR): {len(close_misses)}")
            
            report.append("\n" + "=" * 80)
            
            report_text = "\n".join(report)
            logger.info("Diagnostic report generated successfully")
            return report_text
            
        except Exception as e:
            logger.error(f"Error generating diagnostic report: {e}")
            return f"Error generating diagnostic report: {e}"
    
    def export_diagnostic_data(self, signals_df: pd.DataFrame,
                             portfolio_outputs: Optional[Any] = None) -> Dict[str, str]:
        """
        Export diagnostic data to files.
        
        Args:
            signals_df: DataFrame with signals
            portfolio_outputs: Optional portfolio construction outputs
            
        Returns:
            Dictionary with exported file paths
        """
        logger.info("Exporting diagnostic data")
        
        try:
            exported_files = {}
            
            # Export signal trace
            trace_df = self.trace_signal_flow(signals_df, portfolio_outputs)
            trace_file = self.results_dir / "signal_trace_diagnostics.csv"
            trace_df.to_csv(trace_file, index=False)
            exported_files['signal_trace'] = str(trace_file)
            
            # Export daily chokepoints
            chokepoints = self.identify_daily_chokepoints(signals_df)
            if not chokepoints.empty:
                chokepoint_file = self.results_dir / "daily_chokepoints.csv"
                chokepoints.to_csv(chokepoint_file)
                exported_files['daily_chokepoints'] = str(chokepoint_file)
            
            # Export breakout miss analysis
            breakout_analysis = self.analyze_breakout_misses(signals_df)
            breakout_file = self.results_dir / "breakout_miss_analysis.json"
            import json
            with open(breakout_file, 'w') as f:
                json.dump(breakout_analysis, f, indent=2, default=str)
            exported_files['breakout_analysis'] = str(breakout_file)
            
            # Export diagnostic report
            report = self.generate_diagnostic_report(signals_df, portfolio_outputs)
            report_file = self.results_dir / "diagnostic_report.txt"
            with open(report_file, 'w') as f:
                f.write(report)
            exported_files['diagnostic_report'] = str(report_file)
            
            logger.info(f"Diagnostic data exported to {len(exported_files)} files")
            return exported_files
            
        except Exception as e:
            logger.error(f"Error exporting diagnostic data: {e}")
            return {}


def run_signal_trace_diagnostics(signals_df: pd.DataFrame,
                               portfolio_outputs: Optional[Any] = None,
                               results_dir: str = "results") -> Dict[str, Any]:
    """
    Run complete signal trace diagnostics.
    
    Args:
        signals_df: DataFrame with signals
        portfolio_outputs: Optional portfolio construction outputs
        results_dir: Directory for results
        
    Returns:
        Dictionary with diagnostic results
    """
    diagnostics = SignalTraceDiagnostics(results_dir)
    
    # Run all diagnostics
    results = {
        'indicator_verification': diagnostics.verify_indicators_exist(signals_df),
        'breakout_analysis': diagnostics.analyze_breakout_misses(signals_df),
        'daily_chokepoints': diagnostics.identify_daily_chokepoints(signals_df),
        'signal_trace': diagnostics.trace_signal_flow(signals_df, portfolio_outputs),
        'diagnostic_report': diagnostics.generate_diagnostic_report(signals_df, portfolio_outputs),
        'exported_files': diagnostics.export_diagnostic_data(signals_df, portfolio_outputs)
    }
    
    logger.info("Signal trace diagnostics completed successfully")
    return results


if __name__ == "__main__":
    # Test the signal trace diagnostics
    import pandas as pd
    import numpy as np
    
    # Create sample data
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    symbols = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    
    data = []
    for date in dates:
        for symbol in symbols:
            data.append({
                'date': date,
                'symbol': symbol,
                'close': np.random.uniform(100, 500),
                'ref_high': np.random.uniform(100, 500),
                'breakout_up_score': np.random.choice([0, 1], p=[0.8, 0.2]),
                'volume_multiple': np.random.uniform(0.5, 3.0),
                'gate_breakout': np.random.choice([True, False], p=[0.3, 0.7]),
                'gate_liquidity': np.random.choice([True, False], p=[0.8, 0.2]),
                'gate_market_trend': np.random.choice([True, False], p=[0.6, 0.4]),
                'passed_gates': np.random.choice([True, False], p=[0.2, 0.8]),
                'atr_14': np.random.uniform(1, 10),
                'sma_50': np.random.uniform(100, 500),
                'sma_200': np.random.uniform(100, 500),
                'rsi_14': np.random.uniform(20, 80)
            })
    
    df = pd.DataFrame(data)
    
    # Run diagnostics
    results = run_signal_trace_diagnostics(df)
    
    print("Signal trace diagnostics test completed!")
    print(f"Exported files: {list(results['exported_files'].keys())}")
