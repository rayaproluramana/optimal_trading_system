#!/usr/bin/env python3
"""
Breakout Failure Analysis & Fixes
=================================

Analyzes specific breakout failures and implements the surgical fixes
to transform "stable but wrong" -> "stable and right".
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings
from pathlib import Path
import json

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class BreakoutFailureAnalyzer:
    """Analyze breakout failures and implement surgical fixes."""
    
    def __init__(self, results_dir: str = "results"):
        """
        Initialize breakout failure analyzer.
        
        Args:
            results_dir: Directory containing persisted results
        """
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(exist_ok=True)
        logger.info(f"BreakoutFailureAnalyzer initialized with results_dir: {self.results_dir}")
    
    def analyze_breakout_proximity(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze breakout proximity to identify close misses.
        
        Args:
            signals_df: DataFrame with signals
            
        Returns:
            Dictionary with breakout proximity analysis
        """
        logger.info("Analyzing breakout proximity")
        
        try:
            analysis = {
                'total_signals': len(signals_df),
                'breakout_triggers': 0,
                'close_misses': 0,
                'proximity_stats': {},
                'gap_analysis': {}
            }
            
            # Calculate gap to reference high
            if 'ref_high' in signals_df.columns and 'close' in signals_df.columns:
                signals_df['gap_to_ref_high'] = (signals_df['close'] - signals_df['ref_high']) / signals_df['close']
                
                # Calculate gap in ATR terms
                if 'atr' in signals_df.columns:
                    signals_df['gap_to_ref_high_atr'] = signals_df['gap_to_ref_high'] / signals_df['atr']
                    
                    # Close misses (within 0.5 ATR)
                    close_misses = signals_df[
                        (signals_df['gap_to_ref_high_atr'] >= -0.5) & 
                        (signals_df['gap_to_ref_high_atr'] <= 0.5)
                    ]
                    analysis['close_misses'] = len(close_misses)
                    
                    # Proximity statistics
                    analysis['proximity_stats'] = {
                        'mean_gap_atr': signals_df['gap_to_ref_high_atr'].mean(),
                        'std_gap_atr': signals_df['gap_to_ref_high_atr'].std(),
                        'min_gap_atr': signals_df['gap_to_ref_high_atr'].min(),
                        'max_gap_atr': signals_df['gap_to_ref_high_atr'].max(),
                        'close_misses_pct': len(close_misses) / len(signals_df)
                    }
            
            # Count breakout triggers
            if 'breakout_up_score' in signals_df.columns:
                analysis['breakout_triggers'] = (signals_df['breakout_up_score'] > 0).sum()
            
            # Gap analysis by deciles
            if 'gap_to_ref_high_atr' in signals_df.columns:
                try:
                    signals_df['gap_decile'] = pd.qcut(
                        signals_df['gap_to_ref_high_atr'], 
                        q=10, 
                        labels=range(1, 11), 
                        duplicates='drop'
                    )
                    
                    gap_stats = signals_df.groupby('gap_decile').agg({
                        'gap_to_ref_high_atr': ['count', 'mean', 'std'],
                        'breakout_up_score': 'mean',
                        'volume_multiple': 'mean'
                    }).round(3)
                    
                    analysis['gap_analysis'] = gap_stats.to_dict()
                except Exception as e:
                    logger.warning(f"Could not create gap deciles: {e}")
                    analysis['gap_analysis'] = {}
            
            logger.info(f"Breakout proximity analysis complete: {analysis['breakout_triggers']} triggers, {analysis['close_misses']} close misses")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing breakout proximity: {e}")
            return {}
    
    def analyze_gate_failures(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze specific gate failures using the "Why did we miss this breakout?" checklist.
        
        Args:
            signals_df: DataFrame with signals
            
        Returns:
            Dictionary with gate failure analysis
        """
        logger.info("Analyzing gate failures")
        
        try:
            analysis = {
                'total_signals': len(signals_df),
                'gate_failures': {},
                'failure_patterns': {},
                'recommendations': []
            }
            
            # Analyze each gate
            gate_columns = [col for col in signals_df.columns if col.startswith('gate_')]
            
            for gate_col in gate_columns:
                if gate_col in signals_df.columns:
                    failures = (~signals_df[gate_col]).sum()
                    analysis['gate_failures'][gate_col] = failures
                    
                    # Analyze failure patterns
                    failed_signals = signals_df[~signals_df[gate_col]]
                    if not failed_signals.empty:
                        analysis['failure_patterns'][gate_col] = {
                            'count': len(failed_signals),
                            'avg_breakout_score': failed_signals.get('breakout_up_score', pd.Series()).mean(),
                            'avg_volume_multiple': failed_signals.get('volume_multiple', pd.Series()).mean(),
                            'avg_gap_atr': failed_signals.get('gap_to_ref_high_atr', pd.Series()).mean()
                        }
            
            # Specific breakout gate analysis
            if 'gate_breakout' in signals_df.columns:
                breakout_failures = signals_df[~signals_df['gate_breakout']]
                if not breakout_failures.empty:
                    # Check volume threshold failures
                    vol_threshold = 1.5  # Conservative pack threshold
                    vol_failures = breakout_failures[breakout_failures.get('volume_multiple', 0) < vol_threshold]
                    
                    analysis['failure_patterns']['volume_below_threshold'] = {
                        'count': len(vol_failures),
                        'pct_of_breakout_failures': len(vol_failures) / len(breakout_failures) if len(breakout_failures) > 0 else 0
                    }
                    
                    # Check breakout score failures
                    score_failures = breakout_failures[breakout_failures.get('breakout_up_score', 0) <= 0.55]
                    analysis['failure_patterns']['score_below_threshold'] = {
                        'count': len(score_failures),
                        'pct_of_breakout_failures': len(score_failures) / len(breakout_failures) if len(breakout_failures) > 0 else 0
                    }
            
            # Generate recommendations
            if analysis['gate_failures'].get('gate_breakout', 0) > 0:
                analysis['recommendations'].append("Lower breakout threshold from 0.55 to 0.30-0.40")
                analysis['recommendations'].append("Relax volume threshold from 1.5 to 1.0-1.2")
                analysis['recommendations'].append("Implement adaptive quantile gating")
            
            logger.info(f"Gate failure analysis complete: {len(analysis['gate_failures'])} gate types analyzed")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing gate failures: {e}")
            return {}
    
    def implement_adaptive_fixes(self, signals_df: pd.DataFrame) -> pd.DataFrame:
        """
        Implement adaptive fixes based on analysis.
        
        Args:
            signals_df: DataFrame with signals
            
        Returns:
            DataFrame with adaptive fixes applied
        """
        logger.info("Implementing adaptive fixes")
        
        try:
            fixed_df = signals_df.copy()
            
            # 1. Lower breakout threshold (from 0.55 to 0.30)
            if 'breakout_up_score' in fixed_df.columns:
                fixed_df['breakout_up_score_fixed'] = fixed_df['breakout_up_score']
                fixed_df['gate_breakout_fixed'] = fixed_df['breakout_up_score'] >= 0.30
            
            # 2. Relax volume threshold (from 1.5 to 1.0)
            if 'volume_multiple' in fixed_df.columns:
                fixed_df['volume_multiple_fixed'] = fixed_df['volume_multiple']
                fixed_df['gate_volume_fixed'] = fixed_df['volume_multiple'] >= 1.0
            
            # 3. Implement adaptive quantile gating
            def apply_adaptive_gating(group):
                """Apply adaptive quantile gating to each date."""
                if len(group) < 3:  # Need minimum signals for quantile
                    group['adaptive_pass'] = False
                    return group
                
                # Target top 20% by breakout score
                cutoff = group['breakout_up_score'].quantile(0.8)
                group['adaptive_pass'] = group['breakout_up_score'] >= cutoff
                return group
            
            # Apply adaptive gating by date
            if 'date' in fixed_df.columns:
                fixed_df = fixed_df.groupby('date', group_keys=False).apply(apply_adaptive_gating)
            
            # 4. Add gap analysis columns
            if 'ref_high' in fixed_df.columns and 'close' in fixed_df.columns:
                fixed_df['gap_to_ref_high'] = (fixed_df['close'] - fixed_df['ref_high']) / fixed_df['close']
                if 'atr' in fixed_df.columns:
                    fixed_df['gap_to_ref_high_atr'] = fixed_df['gap_to_ref_high'] / fixed_df['atr']
            
            logger.info("Adaptive fixes implemented successfully")
            return fixed_df
            
        except Exception as e:
            logger.error(f"Error implementing adaptive fixes: {e}")
            return signals_df
    
    def generate_fix_recommendations(self, analysis_results: Dict[str, Any]) -> List[str]:
        """
        Generate specific fix recommendations based on analysis.
        
        Args:
            analysis_results: Results from analysis functions
            
        Returns:
            List of specific recommendations
        """
        recommendations = []
        
        # Breakout proximity recommendations
        proximity = analysis_results.get('proximity_analysis', {})
        if proximity.get('close_misses', 0) > 0:
            close_misses_pct = proximity.get('proximity_stats', {}).get('close_misses_pct', 0)
            if close_misses_pct > 0.1:  # More than 10% close misses
                recommendations.append(f"High close miss rate ({close_misses_pct:.1%}): Consider lowering breakout threshold")
        
        # Gate failure recommendations
        gate_failures = analysis_results.get('gate_failure_analysis', {}).get('gate_failures', {})
        breakout_failures = gate_failures.get('gate_breakout', 0)
        if breakout_failures > 0:
            recommendations.append(f"Breakout gate blocking {breakout_failures} signals: Implement adaptive gating")
        
        # Volume failure recommendations
        failure_patterns = analysis_results.get('gate_failure_analysis', {}).get('failure_patterns', {})
        vol_failures = failure_patterns.get('volume_below_threshold', {}).get('count', 0)
        if vol_failures > 0:
            recommendations.append(f"Volume threshold blocking {vol_failures} signals: Lower from 1.5 to 1.0")
        
        # Score failure recommendations
        score_failures = failure_patterns.get('score_below_threshold', {}).get('count', 0)
        if score_failures > 0:
            recommendations.append(f"Breakout score threshold blocking {score_failures} signals: Lower from 0.55 to 0.30")
        
        # Default recommendations if no specific issues found
        if not recommendations:
            recommendations.extend([
                "Implement adaptive quantile gating (top 20% by score)",
                "Lower breakout threshold from 0.55 to 0.30",
                "Relax volume threshold from 1.5 to 1.0",
                "Add gap-to-reference analysis for close misses",
                "Implement rank-then-gate logic instead of gate-then-rank"
            ])
        
        return recommendations
    
    def export_analysis_results(self, analysis_results: Dict[str, Any]) -> Dict[str, str]:
        """
        Export analysis results to files.
        
        Args:
            analysis_results: Results from analysis functions
            
        Returns:
            Dictionary with exported file paths
        """
        logger.info("Exporting analysis results")
        
        try:
            exported_files = {}
            
            # Export proximity analysis
            if 'proximity_analysis' in analysis_results:
                proximity_file = self.results_dir / "breakout_proximity_analysis.json"
                with open(proximity_file, 'w') as f:
                    json.dump(analysis_results['proximity_analysis'], f, indent=2, default=str)
                exported_files['proximity_analysis'] = str(proximity_file)
            
            # Export gate failure analysis
            if 'gate_failure_analysis' in analysis_results:
                gate_file = self.results_dir / "gate_failure_analysis.json"
                with open(gate_file, 'w') as f:
                    json.dump(analysis_results['gate_failure_analysis'], f, indent=2, default=str)
                exported_files['gate_failure_analysis'] = str(gate_file)
            
            # Export recommendations
            if 'recommendations' in analysis_results:
                rec_file = self.results_dir / "fix_recommendations.txt"
                with open(rec_file, 'w') as f:
                    f.write("BREAKOUT FAILURE ANALYSIS & FIX RECOMMENDATIONS\n")
                    f.write("=" * 60 + "\n\n")
                    for i, rec in enumerate(analysis_results['recommendations'], 1):
                        f.write(f"{i}. {rec}\n")
                exported_files['recommendations'] = str(rec_file)
            
            logger.info(f"Analysis results exported to {len(exported_files)} files")
            return exported_files
            
        except Exception as e:
            logger.error(f"Error exporting analysis results: {e}")
            return {}


def run_breakout_failure_analysis(signals_df: pd.DataFrame, 
                                results_dir: str = "results") -> Dict[str, Any]:
    """
    Run complete breakout failure analysis.
    
    Args:
        signals_df: DataFrame with signals
        results_dir: Directory for results
        
    Returns:
        Dictionary with analysis results
    """
    analyzer = BreakoutFailureAnalyzer(results_dir)
    
    # Run all analyses
    proximity_analysis = analyzer.analyze_breakout_proximity(signals_df)
    gate_failure_analysis = analyzer.analyze_gate_failures(signals_df)
    
    # Implement fixes
    fixed_signals = analyzer.implement_adaptive_fixes(signals_df)
    
    # Generate recommendations
    analysis_results = {
        'proximity_analysis': proximity_analysis,
        'gate_failure_analysis': gate_failure_analysis,
        'fixed_signals': fixed_signals
    }
    
    recommendations = analyzer.generate_fix_recommendations(analysis_results)
    analysis_results['recommendations'] = recommendations
    
    # Export results
    exported_files = analyzer.export_analysis_results(analysis_results)
    analysis_results['exported_files'] = exported_files
    
    logger.info("Breakout failure analysis completed successfully")
    return analysis_results


if __name__ == "__main__":
    # Test the breakout failure analyzer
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
                'breakout_up_score': np.random.uniform(0, 1),
                'volume_multiple': np.random.uniform(0.5, 3.0),
                'gate_breakout': np.random.choice([True, False], p=[0.2, 0.8]),
                'gate_liquidity': np.random.choice([True, False], p=[0.8, 0.2]),
                'gate_market_trend': np.random.choice([True, False], p=[0.6, 0.4]),
                'passed_gates': np.random.choice([True, False], p=[0.1, 0.9]),
                'atr': np.random.uniform(1, 10)
            })
    
    df = pd.DataFrame(data)
    
    # Run analysis
    results = run_breakout_failure_analysis(df)
    
    print("Breakout failure analysis test completed!")
    print(f"Recommendations: {len(results['recommendations'])}")
    print(f"Exported files: {list(results['exported_files'].keys())}")
