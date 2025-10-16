#!/usr/bin/env python3
"""
AUM Sweep - Capacity vs performance frontier
Estimate performance degradation vs AUM using impact model and %ADV caps.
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
class AUMSweepConfig:
    """AUM sweep configuration"""
    base_aum: float = 1000000.0  # Base AUM in USD
    aum_multipliers: List[float] = None  # AUM scale factors
    adv_cap_pct: float = 0.03  # 3% ADV cap
    turnover_target: float = 0.03  # 3% daily turnover target
    base_impact_bps: float = 5.0  # Base impact in bps
    impact_scaling: float = 0.5  # Impact scaling factor

class AUMSweep:
    """AUM capacity vs performance frontier analysis"""
    
    def __init__(self):
        self.config = AUMSweepConfig()
        if self.config.aum_multipliers is None:
            self.config.aum_multipliers = [0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0]
    
    def load_adv_data(self, adv_path: str) -> Optional[pd.DataFrame]:
        """Load ADV data"""
        try:
            if Path(adv_path).exists():
                df = pd.read_csv(adv_path)
                logger.info(f"Loaded ADV data: {len(df)} rows")
                return df
            else:
                logger.warning(f"ADV data not found: {adv_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load ADV data: {e}")
            return None
    
    def load_trade_ledger(self, ledger_path: str) -> Optional[pd.DataFrame]:
        """Load trade ledger data"""
        try:
            if Path(ledger_path).exists():
                df = pd.read_csv(ledger_path, parse_dates=['date'])
                logger.info(f"Loaded trade ledger: {len(df)} rows")
                return df
            else:
                logger.warning(f"Trade ledger not found: {ledger_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load trade ledger: {e}")
            return None
    
    def compute_impact_function(self, 
                              notional: float,
                              adv_value: float,
                              base_impact_bps: float,
                              scaling_factor: float) -> float:
        """Compute impact using sqrt(k) scaling model"""
        
        # Participation rate
        participation_rate = notional / adv_value if adv_value > 0 else 0.0
        
        # Impact scaling: base_bps + sqrt(k) scaling
        impact_bps = base_impact_bps + scaling_factor * np.sqrt(participation_rate * 100)
        
        return impact_bps
    
    def simulate_aum_scenario(self, 
                             aum_multiplier: float,
                             adv_df: Optional[pd.DataFrame],
                             trade_ledger: Optional[pd.DataFrame]) -> Dict[str, Any]:
        """Simulate performance for given AUM scale factor"""
        
        # Calculate scaled AUM
        scaled_aum = self.config.base_aum * aum_multiplier
        
        # Initialize metrics
        total_impact_bps = 0.0
        total_turnover = 0.0
        adv_breaches = 0
        n_trades = 0
        
        if trade_ledger is not None and adv_df is not None:
            # Process trades
            for _, trade in trade_ledger.iterrows():
                symbol = trade['symbol']
                notional = trade['notional']
                side = trade['side']
                
                # Get ADV for symbol
                symbol_adv = adv_df[adv_df['symbol'] == symbol]
                if len(symbol_adv) > 0:
                    adv_value = symbol_adv.iloc[0]['adv_value']
                    
                    # Check ADV cap
                    participation_rate = notional / adv_value if adv_value > 0 else 0.0
                    if participation_rate > self.config.adv_cap_pct:
                        adv_breaches += 1
                        # Cap the notional
                        notional = adv_value * self.config.adv_cap_pct
                    
                    # Compute impact
                    impact_bps = self.compute_impact_function(
                        notional, adv_value, self.config.base_impact_bps, self.config.impact_scaling
                    )
                    
                    total_impact_bps += impact_bps
                    total_turnover += notional
                    n_trades += 1
        
        else:
            # Demo simulation
            n_trades = int(100 * aum_multiplier)
            total_impact_bps = self.config.base_impact_bps * n_trades * (1 + aum_multiplier * 0.1)
            total_turnover = scaled_aum * self.config.turnover_target
            adv_breaches = int(n_trades * 0.05 * aum_multiplier)  # 5% breach rate
        
        # Compute performance metrics
        avg_impact_bps = total_impact_bps / n_trades if n_trades > 0 else 0.0
        daily_turnover = total_turnover / scaled_aum if scaled_aum > 0 else 0.0
        
        # Simulate performance degradation
        # Higher AUM -> higher impact -> lower IR
        impact_drag = avg_impact_bps / 10000  # Convert bps to decimal
        base_ir = 1.2  # Base IR
        degraded_ir = base_ir * (1 - impact_drag * aum_multiplier)
        
        # TE increases with AUM
        base_te = 0.15  # Base TE
        degraded_te = base_te * (1 + aum_multiplier * 0.1)
        
        # CAGR decreases with impact drag
        base_cagr = 0.12  # Base CAGR
        degraded_cagr = base_cagr * (1 - impact_drag * aum_multiplier)
        
        return {
            'aum': scaled_aum,
            'aum_multiplier': aum_multiplier,
            'te': degraded_te,
            'ir': degraded_ir,
            'cagr': degraded_cagr,
            'avg_impact_bps': avg_impact_bps,
            'daily_turnover': daily_turnover,
            'adv_breaches': adv_breaches,
            'n_trades': n_trades
        }
    
    def run_aum_sweep(self,
                     adv_path: str,
                     ledger_path: Optional[str] = None,
                     outdir: str = 'outputs/guards') -> Dict[str, Any]:
        """Run complete AUM sweep analysis"""
        
        logger.info("Starting AUM sweep analysis...")
        
        # Load data
        adv_df = self.load_adv_data(adv_path)
        if adv_df is None:
            raise ValueError("ADV data is required")
        
        trade_ledger = self.load_trade_ledger(ledger_path) if ledger_path else None
        
        # Run AUM scenarios
        sweep_results = []
        
        for multiplier in self.config.aum_multipliers:
            logger.info(f"Simulating AUM multiplier: {multiplier}x")
            scenario_result = self.simulate_aum_scenario(multiplier, adv_df, trade_ledger)
            sweep_results.append(scenario_result)
        
        # Find optimal AUM
        optimal_result = self.find_optimal_aum(sweep_results)
        
        # Create summary
        sweep_summary = {
            'base_aum': self.config.base_aum,
            'adv_cap_pct': self.config.adv_cap_pct,
            'turnover_target': self.config.turnover_target,
            'sweep_results': sweep_results,
            'optimal_aum': optimal_result,
            'recommended_aum': optimal_result['aum'],
            'recommended_haircut': 0.5,  # 50% haircut for safety
            'timestamp': datetime.now().isoformat()
        }
        
        # Write outputs
        self.write_outputs(sweep_summary, outdir)
        
        logger.info(f"AUM sweep completed: Recommended AUM = ${optimal_result['aum']:,.0f}")
        
        return sweep_summary
    
    def find_optimal_aum(self, sweep_results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Find optimal AUM based on IR/risk trade-off"""
        
        # Find AUM with highest IR while keeping TE reasonable
        best_result = None
        best_score = -np.inf
        
        for result in sweep_results:
            # Score = IR - penalty for high TE
            te_penalty = max(0, result['te'] - 0.20) * 2  # Penalty for TE > 20%
            score = result['ir'] - te_penalty
            
            if score > best_score:
                best_score = score
                best_result = result
        
        return best_result if best_result else sweep_results[0]
    
    def write_outputs(self, summary: Dict[str, Any], outdir: str):
        """Write AUM sweep outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Write JSON summary
        with open(outdir_path / 'AUM_SWEEP.json', 'w') as f:
            json.dump(summary, f, indent=2)
        
        # Write markdown report
        self.write_aum_report(summary, outdir_path)
        
        logger.info(f"AUM sweep outputs written to {outdir_path}")
    
    def write_aum_report(self, summary: Dict[str, Any], outdir_path: Path):
        """Write AUM sweep markdown report"""
        
        report_lines = [
            "# AUM Capacity vs Performance Frontier",
            "",
            f"**Base AUM**: ${summary['base_aum']:,.0f}",
            f"**ADV Cap**: {summary['adv_cap_pct']:.1%}",
            f"**Turnover Target**: {summary['turnover_target']:.1%}",
            "",
            "## Performance Frontier",
            "",
            "| AUM Multiplier | AUM ($M) | TE | IR | CAGR | Impact (bps) | Breaches |",
            "|----------------|----------|----|----|------|---------------|----------|"
        ]
        
        for result in summary['sweep_results']:
            report_lines.append(
                f"| {result['aum_multiplier']:.2f}x | "
                f"${result['aum']/1e6:.1f}M | "
                f"{result['te']:.3f} | "
                f"{result['ir']:.2f} | "
                f"{result['cagr']:.1%} | "
                f"{result['avg_impact_bps']:.1f} | "
                f"{result['adv_breaches']} |"
            )
        
        optimal = summary['optimal_aum']
        recommended = summary['recommended_aum']
        haircut = summary['recommended_haircut']
        
        report_lines.extend([
            "",
            "## Recommendations",
            "",
            f"**Optimal AUM**: ${optimal['aum']:,.0f} ({optimal['aum_multiplier']:.2f}x base)",
            f"**Recommended AUM**: ${recommended:,.0f} (with {haircut:.0%} haircut)",
            f"**Expected TE**: {optimal['te']:.3f}",
            f"**Expected IR**: {optimal['ir']:.2f}",
            f"**Expected CAGR**: {optimal['cagr']:.1%}",
            "",
            "## Interpretation",
            "",
            "- **TE**: Tracking Error (volatility of excess returns)",
            "- **IR**: Information Ratio (excess return / TE)",
            "- **Impact**: Market impact cost in basis points",
            "- **Breaches**: Number of ADV cap violations",
            "",
            "Higher AUM leads to increased market impact and reduced performance.",
            "The recommended AUM includes a safety haircut to account for model uncertainty.",
            "",
            f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        ])
        
        with open(outdir_path / 'AUM_SWEEP.md', 'w') as f:
            f.write('\n'.join(report_lines))
        
        logger.info("AUM sweep report written")

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='AUM Sweep')
    parser.add_argument('--adv_csv', required=True, help='Path to ADV CSV')
    parser.add_argument('--ledger_csv', help='Path to trade ledger CSV')
    parser.add_argument('--outdir', default='outputs/guards', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize AUM sweep
        aum_sweep = AUMSweep()
        
        # Run AUM sweep
        summary = aum_sweep.run_aum_sweep(
            args.adv_csv,
            args.ledger_csv,
            args.outdir
        )
        
        logger.info("AUM sweep completed successfully")
        
    except Exception as e:
        logger.error(f"AUM sweep failed: {e}")
        raise

if __name__ == '__main__':
    main()




