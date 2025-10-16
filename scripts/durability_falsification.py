#!/usr/bin/env python3
"""
Durability Falsification - Negative control battery
Prove we're not data-snooping by killing alpha under falsification.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class FalsificationConfig:
    """Falsification configuration"""
    n_permutations: int = 100  # Number of permutations for each test
    confidence_level: float = 0.95  # Confidence level for tests
    min_observations: int = 50  # Minimum observations for valid test

class DurabilityFalsification:
    """Durability falsification testing"""
    
    def __init__(self):
        self.config = FalsificationConfig()
        self.falsification_tests = [
            'label_shuffle',
            'calendar_shuffle', 
            'sign_flip'
        ]
    
    def load_equity_curves(self, curves_path: str) -> Optional[pd.DataFrame]:
        """Load equity curves data"""
        try:
            if Path(curves_path).exists():
                df = pd.read_csv(curves_path, parse_dates=['date'])
                logger.info(f"Loaded equity curves: {len(df)} rows")
                return df
            else:
                logger.warning(f"Equity curves not found: {curves_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load equity curves: {e}")
            return None
    
    def load_returns_data(self, returns_path: str) -> Optional[pd.DataFrame]:
        """Load returns data as fallback"""
        try:
            if Path(returns_path).exists():
                df = pd.read_csv(returns_path, parse_dates=['date'])
                logger.info(f"Loaded returns data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Returns data not found: {returns_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load returns data: {e}")
            return None
    
    def compute_capm_alpha(self, returns: np.ndarray, benchmark_returns: np.ndarray) -> Tuple[float, float]:
        """Compute CAPM alpha and t-statistic"""
        
        if len(returns) != len(benchmark_returns) or len(returns) < self.config.min_observations:
            return 0.0, 0.0
        
        # Remove NaN values
        valid_mask = ~(np.isnan(returns) | np.isnan(benchmark_returns))
        returns_clean = returns[valid_mask]
        benchmark_clean = benchmark_returns[valid_mask]
        
        if len(returns_clean) < self.config.min_observations:
            return 0.0, 0.0
        
        # CAPM regression: R_i = alpha + beta * R_m + epsilon
        X = np.column_stack([np.ones(len(benchmark_clean)), benchmark_clean])
        y = returns_clean
        
        try:
            # OLS regression
            beta = np.linalg.lstsq(X, y, rcond=None)[0]
            alpha = beta[0]
            
            # Compute residuals
            y_pred = X @ beta
            residuals = y - y_pred
            
            # Standard error of alpha
            mse = np.mean(residuals ** 2)
            var_alpha = mse * np.linalg.inv(X.T @ X)[0, 0]
            se_alpha = np.sqrt(var_alpha)
            
            # t-statistic
            t_stat = alpha / se_alpha if se_alpha > 0 else 0.0
            
            return alpha, t_stat
            
        except np.linalg.LinAlgError:
            return 0.0, 0.0
    
    def compute_information_ratio(self, returns: np.ndarray, benchmark_returns: np.ndarray) -> float:
        """Compute information ratio"""
        
        if len(returns) != len(benchmark_returns) or len(returns) < self.config.min_observations:
            return 0.0
        
        # Remove NaN values
        valid_mask = ~(np.isnan(returns) | np.isnan(benchmark_returns))
        returns_clean = returns[valid_mask]
        benchmark_clean = benchmark_returns[valid_mask]
        
        if len(returns_clean) < self.config.min_observations:
            return 0.0
        
        # Excess returns
        excess_returns = returns_clean - benchmark_clean
        
        # Information ratio
        ir = np.mean(excess_returns) / np.std(excess_returns) if np.std(excess_returns) > 0 else 0.0
        
        return ir
    
    def label_shuffle_test(self, returns: np.ndarray, benchmark_returns: np.ndarray) -> Dict[str, Any]:
        """Label shuffle test - permute forward returns"""
        
        logger.info("Running label shuffle test...")
        
        # Original metrics
        original_alpha, original_t_stat = self.compute_capm_alpha(returns, benchmark_returns)
        original_ir = self.compute_information_ratio(returns, benchmark_returns)
        
        # Permutation test
        permuted_alphas = []
        permuted_irs = []
        
        for _ in range(self.config.n_permutations):
            # Permute returns
            permuted_returns = np.random.permutation(returns)
            
            # Compute metrics
            alpha, t_stat = self.compute_capm_alpha(permuted_returns, benchmark_returns)
            ir = self.compute_information_ratio(permuted_returns, benchmark_returns)
            
            permuted_alphas.append(alpha)
            permuted_irs.append(ir)
        
        # Compute p-values
        alpha_pvalue = np.mean(np.array(permuted_alphas) >= original_alpha)
        ir_pvalue = np.mean(np.array(permuted_irs) >= original_ir)
        
        return {
            'test_name': 'label_shuffle',
            'original_alpha': original_alpha,
            'original_ir': original_ir,
            'original_t_stat': original_t_stat,
            'permuted_alpha_mean': np.mean(permuted_alphas),
            'permuted_ir_mean': np.mean(permuted_irs),
            'alpha_pvalue': alpha_pvalue,
            'ir_pvalue': ir_pvalue,
            'pass': alpha_pvalue > 0.05 and ir_pvalue > 0.05  # Should not be significant
        }
    
    def calendar_shuffle_test(self, returns: np.ndarray, benchmark_returns: np.ndarray) -> Dict[str, Any]:
        """Calendar shuffle test - permute dates"""
        
        logger.info("Running calendar shuffle test...")
        
        # Original metrics
        original_alpha, original_t_stat = self.compute_capm_alpha(returns, benchmark_returns)
        original_ir = self.compute_information_ratio(returns, benchmark_returns)
        
        # Permutation test
        permuted_alphas = []
        permuted_irs = []
        
        for _ in range(self.config.n_permutations):
            # Permute both returns and benchmark (maintain correlation)
            perm_indices = np.random.permutation(len(returns))
            permuted_returns = returns[perm_indices]
            permuted_benchmark = benchmark_returns[perm_indices]
            
            # Compute metrics
            alpha, t_stat = self.compute_capm_alpha(permuted_returns, permuted_benchmark)
            ir = self.compute_information_ratio(permuted_returns, permuted_benchmark)
            
            permuted_alphas.append(alpha)
            permuted_irs.append(ir)
        
        # Compute p-values
        alpha_pvalue = np.mean(np.array(permuted_alphas) >= original_alpha)
        ir_pvalue = np.mean(np.array(permuted_irs) >= original_ir)
        
        return {
            'test_name': 'calendar_shuffle',
            'original_alpha': original_alpha,
            'original_ir': original_ir,
            'original_t_stat': original_t_stat,
            'permuted_alpha_mean': np.mean(permuted_alphas),
            'permuted_ir_mean': np.mean(permuted_irs),
            'alpha_pvalue': alpha_pvalue,
            'ir_pvalue': ir_pvalue,
            'pass': alpha_pvalue > 0.05 and ir_pvalue > 0.05  # Should not be significant
        }
    
    def sign_flip_test(self, returns: np.ndarray, benchmark_returns: np.ndarray) -> Dict[str, Any]:
        """Sign flip test - random ±1 multipliers"""
        
        logger.info("Running sign flip test...")
        
        # Original metrics
        original_alpha, original_t_stat = self.compute_capm_alpha(returns, benchmark_returns)
        original_ir = self.compute_information_ratio(returns, benchmark_returns)
        
        # Permutation test
        permuted_alphas = []
        permuted_irs = []
        
        for _ in range(self.config.n_permutations):
            # Random sign flips
            sign_flips = np.random.choice([-1, 1], size=len(returns))
            permuted_returns = returns * sign_flips
            
            # Compute metrics
            alpha, t_stat = self.compute_capm_alpha(permuted_returns, benchmark_returns)
            ir = self.compute_information_ratio(permuted_returns, benchmark_returns)
            
            permuted_alphas.append(alpha)
            permuted_irs.append(ir)
        
        # Compute p-values
        alpha_pvalue = np.mean(np.array(permuted_alphas) >= original_alpha)
        ir_pvalue = np.mean(np.array(permuted_irs) >= original_ir)
        
        return {
            'test_name': 'sign_flip',
            'original_alpha': original_alpha,
            'original_ir': original_ir,
            'original_t_stat': original_t_stat,
            'permuted_alpha_mean': np.mean(permuted_alphas),
            'permuted_ir_mean': np.mean(permuted_irs),
            'alpha_pvalue': alpha_pvalue,
            'ir_pvalue': ir_pvalue,
            'pass': alpha_pvalue > 0.05 and ir_pvalue > 0.05  # Should not be significant
        }
    
    def run_falsification_tests(self,
                               curves_path: Optional[str] = None,
                               returns_path: Optional[str] = None,
                               outdir: str = 'outputs/wf_light') -> Dict[str, Any]:
        """Run complete falsification test suite"""
        
        logger.info("Starting durability falsification tests...")
        
        # Load data
        curves_df = self.load_equity_curves(curves_path) if curves_path else None
        returns_df = self.load_returns_data(returns_path) if returns_path else None
        
        # Use equity curves if available, otherwise returns data
        if curves_df is not None:
            data = curves_df
            data_source = 'equity_curves'
        elif returns_df is not None:
            data = returns_df
            data_source = 'returns'
        else:
            logger.warning("No data available, using demo data")
            # Create demo data
            dates = pd.date_range(start='2023-01-01', end='2024-01-01', freq='D')
            data = pd.DataFrame({
                'date': dates,
                'portfolio_return': np.random.normal(0.001, 0.02, len(dates)),
                'benchmark_return': np.random.normal(0.0005, 0.015, len(dates))
            })
            data_source = 'demo'
        
        # Extract returns
        if 'portfolio_return' in data.columns and 'benchmark_return' in data.columns:
            returns = data['portfolio_return'].values
            benchmark_returns = data['benchmark_return'].values
        elif 'ret' in data.columns:
            # Assume single return series
            returns = data['ret'].values
            benchmark_returns = np.random.normal(0.0005, 0.015, len(returns))  # Demo benchmark
        else:
            logger.error("No return columns found in data")
            return {}
        
        # Run falsification tests
        test_results = []
        
        for test_name in self.falsification_tests:
            if test_name == 'label_shuffle':
                result = self.label_shuffle_test(returns, benchmark_returns)
            elif test_name == 'calendar_shuffle':
                result = self.calendar_shuffle_test(returns, benchmark_returns)
            elif test_name == 'sign_flip':
                result = self.sign_flip_test(returns, benchmark_returns)
            else:
                continue
            
            test_results.append(result)
        
        # Overall assessment
        all_pass = all(result['pass'] for result in test_results)
        
        falsification_summary = {
            'data_source': data_source,
            'n_observations': len(returns),
            'n_permutations': self.config.n_permutations,
            'confidence_level': self.config.confidence_level,
            'test_results': test_results,
            'overall_pass': all_pass,
            'timestamp': datetime.now().isoformat()
        }
        
        # Write outputs
        self.write_outputs(falsification_summary, outdir)
        
        logger.info(f"Falsification tests completed: {'PASS' if all_pass else 'FAIL'}")
        
        return falsification_summary
    
    def write_outputs(self, summary: Dict[str, Any], outdir: str):
        """Write falsification test outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Write JSON summary
        with open(outdir_path / 'FALSIFICATION.json', 'w') as f:
            json.dump(summary, f, indent=2)
        
        # Write markdown report
        self.write_falsification_report(summary, outdir_path)
        
        logger.info(f"Falsification outputs written to {outdir_path}")
    
    def write_falsification_report(self, summary: Dict[str, Any], outdir_path: Path):
        """Write falsification markdown report"""
        
        report_lines = [
            "# Durability Falsification Report",
            "",
            f"**Data Source**: {summary['data_source']}",
            f"**Observations**: {summary['n_observations']}",
            f"**Permutations**: {summary['n_permutations']}",
            f"**Confidence Level**: {summary['confidence_level']:.1%}",
            "",
            "## Test Results",
            "",
            "| Test | Original α | Original IR | α P-value | IR P-value | Pass |",
            "|------|------------|-------------|-----------|------------|------|"
        ]
        
        for result in summary['test_results']:
            report_lines.append(
                f"| {result['test_name']} | "
                f"{result['original_alpha']:.4f} | "
                f"{result['original_ir']:.3f} | "
                f"{result['alpha_pvalue']:.3f} | "
                f"{result['ir_pvalue']:.3f} | "
                f"{'✓' if result['pass'] else '✗'} |"
            )
        
        report_lines.extend([
            "",
            "## Interpretation",
            "",
            "**Pass Criteria**: α and IR should not be statistically significant (p > 0.05) under falsification.",
            "",
            f"**Overall Result**: {'PASS' if summary['overall_pass'] else 'FAIL'}",
            "",
            "If any test fails (p ≤ 0.05), this suggests potential data snooping or overfitting.",
            "",
            f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ])
        
        with open(outdir_path / 'FALSIFICATION.md', 'w') as f:
            f.write('\n'.join(report_lines))
        
        logger.info("Falsification report written")

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Durability Falsification')
    parser.add_argument('--curves_csv', help='Path to equity curves CSV')
    parser.add_argument('--returns_csv', help='Path to returns CSV')
    parser.add_argument('--outdir', default='outputs/wf_light', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize falsification
        falsification = DurabilityFalsification()
        
        # Run falsification tests
        summary = falsification.run_falsification_tests(
            args.curves_csv,
            args.returns_csv,
            args.outdir
        )
        
        logger.info("Durability falsification completed successfully")
        
    except Exception as e:
        logger.error(f"Durability falsification failed: {e}")
        raise

if __name__ == '__main__':
    main()




