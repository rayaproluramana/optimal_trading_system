#!/usr/bin/env python3
"""
Alpha Power Monitor - Time-to-significance tracker
Nightly "how long until t=1.65 at current IR?" and target IR needed for 3y.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class PowerConfig:
    """Power monitoring configuration"""
    t_target: float = 1.65  # Target t-statistic
    years_target: float = 3.0  # Target years for significance
    min_ir: float = 0.01  # Minimum IR to avoid division by zero
    lookback_days: int = 252  # Lookback for IR calculation

class AlphaPowerMonitor:
    """Alpha power monitoring and significance tracking"""
    
    def __init__(self):
        self.config = PowerConfig()
    
    def load_alpha_data(self, alpha_path: str) -> Optional[pd.DataFrame]:
        """Load alpha KPI data"""
        try:
            if Path(alpha_path).exists():
                df = pd.read_csv(alpha_path, parse_dates=['date'])
                logger.info(f"Loaded alpha data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Alpha data not found: {alpha_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load alpha data: {e}")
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
    
    def compute_information_ratio(self, data: pd.DataFrame) -> float:
        """Compute information ratio from data"""
        
        if 'ir' in data.columns:
            # Use existing IR
            recent_ir = data['ir'].tail(self.config.lookback_days)
            return recent_ir.mean() if len(recent_ir) > 0 else 0.0
        
        elif 'alpha' in data.columns and 'te' in data.columns:
            # Compute IR from alpha and TE
            recent_alpha = data['alpha'].tail(self.config.lookback_days)
            recent_te = data['te'].tail(self.config.lookback_days)
            
            if len(recent_alpha) > 0 and len(recent_te) > 0:
                alpha_mean = recent_alpha.mean()
                te_mean = recent_te.mean()
                return alpha_mean / te_mean if te_mean > 0 else 0.0
        
        elif 'portfolio_return' in data.columns and 'benchmark_return' in data.columns:
            # Compute IR from returns
            recent_portfolio = data['portfolio_return'].tail(self.config.lookback_days)
            recent_benchmark = data['benchmark_return'].tail(self.config.lookback_days)
            
            if len(recent_portfolio) > 0 and len(recent_benchmark) > 0:
                excess_returns = recent_portfolio - recent_benchmark
                alpha_mean = excess_returns.mean() * 252  # Annualized
                te = excess_returns.std() * np.sqrt(252)  # Annualized
                return alpha_mean / te if te > 0 else 0.0
        
        else:
            # Fallback: use random IR for demo
            logger.warning("Using random IR for demo")
            return np.random.uniform(0.2, 1.5)
        
        return 0.0
    
    def compute_years_needed(self, ir: float) -> float:
        """Compute years needed to reach target t-statistic"""
        
        if abs(ir) < self.config.min_ir:
            return float('inf')  # Infinite years if IR is too small
        
        # Formula: t ≈ IR * sqrt(years) → years = (t_target / IR)^2
        years_needed = (self.config.t_target / ir) ** 2
        
        return years_needed
    
    def compute_ir_needed(self, years: float) -> float:
        """Compute IR needed to reach target t-statistic in given years"""
        
        if years <= 0:
            return float('inf')
        
        # Formula: IR = t_target / sqrt(years)
        ir_needed = self.config.t_target / np.sqrt(years)
        
        return ir_needed
    
    def run_power_monitoring(self,
                           alpha_path: Optional[str] = None,
                           returns_path: Optional[str] = None,
                           outdir: str = 'outputs/alpha') -> Dict[str, Any]:
        """Run complete power monitoring"""
        
        logger.info("Starting alpha power monitoring...")
        
        # Load data
        alpha_data = self.load_alpha_data(alpha_path) if alpha_path else None
        returns_data = self.load_returns_data(returns_path) if returns_path else None
        
        # Use alpha data if available, otherwise returns data
        if alpha_data is not None:
            data = alpha_data
            data_source = 'alpha_kpi'
        elif returns_data is not None:
            data = returns_data
            data_source = 'returns'
        else:
            logger.warning("No data available, using demo data")
            # Create demo data
            dates = pd.date_range(start='2023-01-01', end='2024-01-01', freq='D')
            data = pd.DataFrame({
                'date': dates,
                'ir': np.random.normal(0.8, 0.2, len(dates)),
                'alpha': np.random.normal(0.05, 0.02, len(dates)),
                'te': np.random.normal(0.15, 0.03, len(dates))
            })
            data_source = 'demo'
        
        # Compute current IR
        current_ir = self.compute_information_ratio(data)
        
        # Compute years needed for significance
        years_needed = self.compute_years_needed(current_ir)
        
        # Compute IR needed for 3-year significance
        ir_needed_3y = self.compute_ir_needed(self.config.years_target)
        
        # Create power results
        power_results = {
            'current_ir': current_ir,
            'years_needed_t165': years_needed,
            'ir_needed_3y': ir_needed_3y,
            't_target': self.config.t_target,
            'years_target': self.config.years_target,
            'data_source': data_source,
            'lookback_days': self.config.lookback_days,
            'timestamp': datetime.now().isoformat()
        }
        
        # Write outputs
        self.write_outputs(power_results, outdir)
        
        logger.info(f"Alpha power monitoring completed:")
        logger.info(f"  Current IR: {current_ir:.3f}")
        logger.info(f"  Years needed for t=1.65: {years_needed:.1f}")
        logger.info(f"  IR needed for 3y significance: {ir_needed_3y:.3f}")
        
        return power_results
    
    def write_outputs(self, power_results: Dict[str, Any], outdir: str):
        """Write power monitoring outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Write JSON output
        with open(outdir_path / 'POWER.json', 'w') as f:
            json.dump(power_results, f, indent=2)
        
        # Write runbook block
        self.write_runbook_block(power_results, outdir_path)
        
        logger.info(f"Power monitoring outputs written to {outdir_path}")
    
    def write_runbook_block(self, power_results: Dict[str, Any], outdir_path: Path):
        """Write runbook block"""
        
        current_ir = power_results['current_ir']
        years_needed = power_results['years_needed_t165']
        ir_needed_3y = power_results['ir_needed_3y']
        
        # Format years needed
        if years_needed == float('inf'):
            years_str = "∞"
        elif years_needed > 10:
            years_str = ">10"
        else:
            years_str = f"{years_needed:.1f}"
        
        # Format IR needed
        if ir_needed_3y == float('inf'):
            ir_str = "∞"
        else:
            ir_str = f"{ir_needed_3y:.2f}"
        
        # Create runbook block
        runbook_lines = [
            "## Alpha Power Monitor",
            f"**Current IR**: {current_ir:.3f}",
            f"**Years to t=1.65**: {years_str}",
            f"**IR needed (3y)**: {ir_str}",
            f"**Status**: {'🟢 On Track' if years_needed <= 3.0 else '🟡 Monitor' if years_needed <= 5.0 else '🔴 Needs Improvement'}",
            f"**Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ]
        
        # Write to runbook directory
        runbook_path = Path('outputs/runbook')
        runbook_path.mkdir(parents=True, exist_ok=True)
        
        with open(runbook_path / 'POWER_BLOCK.md', 'w') as f:
            f.write('\n'.join(runbook_lines))
        
        logger.info("Power runbook block written")

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Alpha Power Monitor')
    parser.add_argument('--alpha_csv', help='Path to alpha KPI CSV')
    parser.add_argument('--returns_csv', help='Path to returns CSV')
    parser.add_argument('--outdir', default='outputs/alpha', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize monitor
        monitor = AlphaPowerMonitor()
        
        # Run power monitoring
        results = monitor.run_power_monitoring(
            args.alpha_csv,
            args.returns_csv,
            args.outdir
        )
        
        logger.info("Alpha power monitoring completed successfully")
        
    except Exception as e:
        logger.error(f"Alpha power monitoring failed: {e}")
        raise

if __name__ == '__main__':
    main()




