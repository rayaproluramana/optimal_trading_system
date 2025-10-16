#!/usr/bin/env python3
"""
EV Costs Model - State-dependent EV and Dynamic-K optimization
Upgrades EV and Top-K using microstructure-aware costs.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class EVCostsConfig:
    """EV costs model configuration"""
    turnover_cap: float = 0.03  # 3% daily turnover cap
    min_k: int = 10
    max_k: int = 60
    atr_multiplier: float = 2.0  # For estimating exp_abs_pnl

class EVCostsModel:
    """State-dependent EV and Dynamic-K optimization"""
    
    def __init__(self):
        self.config = EVCostsConfig()
        self.state_cost_bps = {
            'BENIGN': 4.0,
            'NORMAL': 6.0,
            'STRESSED': 8.0
        }
    
    def load_micro_state(self, micro_path: str) -> Optional[pd.DataFrame]:
        """Load microstructure state data"""
        try:
            if Path(micro_path).exists():
                df = pd.read_csv(micro_path, parse_dates=['date'])
                logger.info(f"Loaded microstructure state: {len(df)} rows")
                return df
            else:
                logger.warning(f"Microstructure state not found: {micro_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load microstructure state: {e}")
            return None
    
    def load_signals(self, signals_path: str) -> Optional[pd.DataFrame]:
        """Load signals data"""
        try:
            if Path(signals_path).exists():
                df = pd.read_csv(signals_path)
                logger.info(f"Loaded signals: {len(df)} rows")
                return df
            else:
                logger.warning(f"Signals not found: {signals_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load signals: {e}")
            return None
    
    def load_mode_settings(self, settings_path: str) -> Optional[Dict[str, Any]]:
        """Load mode settings for K bounds"""
        try:
            if Path(settings_path).exists():
                with open(settings_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning(f"Mode settings not found: {settings_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load mode settings: {e}")
            return None
    
    def estimate_exp_abs_pnl(self, signals_df: pd.DataFrame) -> pd.DataFrame:
        """Estimate expected absolute PnL if not present"""
        
        if 'exp_abs_pnl' in signals_df.columns:
            return signals_df
        
        logger.info("Estimating exp_abs_pnl from available data")
        
        # Try to estimate from ATR and price
        if 'atr' in signals_df.columns and 'price' in signals_df.columns:
            signals_df['exp_abs_pnl'] = signals_df['atr'] * signals_df['price'] * self.config.atr_multiplier
        elif 'price' in signals_df.columns:
            # Fallback: use 2% of price as volatility proxy
            signals_df['exp_abs_pnl'] = signals_df['price'] * 0.02 * self.config.atr_multiplier
        else:
            # Last resort: use constant value
            signals_df['exp_abs_pnl'] = 1000.0
            logger.warning("Using constant exp_abs_pnl due to missing price data")
        
        return signals_df
    
    def compute_enhanced_ev(self, 
                           signals_df: pd.DataFrame,
                           micro_state: Optional[pd.DataFrame],
                           current_date: str = None) -> pd.DataFrame:
        """Compute enhanced EV with state-dependent costs"""
        
        enhanced_df = signals_df.copy()
        
        # Get current microstructure state
        current_state = 'NORMAL'  # Default
        if micro_state is not None:
            if current_date:
                # Find state for current date
                state_row = micro_state[micro_state['date'] == current_date]
                if len(state_row) > 0:
                    current_state = state_row.iloc[0]['state']
            else:
                # Use most recent state
                current_state = micro_state.iloc[-1]['state']
        
        # Get cost for current state
        cost_bps = self.state_cost_bps.get(current_state, self.state_cost_bps['NORMAL'])
        
        # Compute enhanced EV
        # EV_enhanced = (2p-1) * |PnL| - cost_bps/1e4
        enhanced_df['cost_bps'] = cost_bps
        enhanced_df['ev_enhanced'] = (
            (2 * enhanced_df['p_hat'] - 1) * enhanced_df['exp_abs_pnl'] - 
            cost_bps / 1e4
        )
        
        # Add state information
        enhanced_df['state'] = current_state
        
        logger.info(f"Computed enhanced EV for {len(enhanced_df)} signals in {current_state} state")
        
        return enhanced_df
    
    def optimize_k(self, 
                   enhanced_df: pd.DataFrame,
                   mode_settings: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Optimize K* to maximize cumulative EV subject to turnover cap"""
        
        # Get K bounds from mode settings or use defaults
        if mode_settings and 'k_bounds' in mode_settings:
            k_bounds = mode_settings['k_bounds']
            min_k = k_bounds[0] if len(k_bounds) > 0 else self.config.min_k
            max_k = k_bounds[1] if len(k_bounds) > 1 else self.config.max_k
        else:
            min_k = self.config.min_k
            max_k = self.config.max_k
        
        # Sort by enhanced EV (descending)
        sorted_df = enhanced_df.sort_values('ev_enhanced', ascending=False).reset_index(drop=True)
        
        # Test different K values
        k_results = []
        
        for k in range(min_k, min(max_k + 1, len(sorted_df) + 1)):
            # Get top K signals
            top_k_df = sorted_df.head(k)
            
            # Compute cumulative EV
            cumulative_ev = top_k_df['ev_enhanced'].sum()
            
            # Estimate turnover (simplified)
            turnover = k / len(sorted_df)  # Assume proportional to K
            
            # Check turnover cap
            turnover_ok = turnover <= self.config.turnover_cap
            
            k_results.append({
                'k': k,
                'cumulative_ev': cumulative_ev,
                'turnover': turnover,
                'turnover_ok': turnover_ok
            })
        
        # Find optimal K
        valid_k_results = [r for r in k_results if r['turnover_ok']]
        
        if valid_k_results:
            # Choose K with highest cumulative EV
            optimal_k = max(valid_k_results, key=lambda x: x['cumulative_ev'])
            k_star = optimal_k['k']
            ev_at_k = optimal_k['cumulative_ev']
        else:
            # Fallback to K that just meets turnover cap
            k_star = min_k
            ev_at_k = k_results[0]['cumulative_ev']
            logger.warning("No K found within turnover cap, using minimum K")
        
        # Get state
        current_state = enhanced_df.iloc[0]['state'] if len(enhanced_df) > 0 else 'NORMAL'
        
        result = {
            'k_star': k_star,
            'ev_at_k': ev_at_k,
            'state': current_state,
            'turnover_cap': self.config.turnover_cap,
            'k_bounds': [min_k, max_k],
            'total_signals': len(enhanced_df)
        }
        
        logger.info(f"Optimized K*: {k_star} with EV: {ev_at_k:.2f} in {current_state} state")
        
        return result
    
    def run_ev_costs_model(self,
                          signals_path: str,
                          micro_path: Optional[str] = None,
                          settings_path: Optional[str] = None,
                          outdir: str = 'outputs/ev') -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Run complete EV costs model"""
        
        logger.info("Starting EV costs model...")
        
        # Load data
        signals_df = self.load_signals(signals_path)
        if signals_df is None:
            raise ValueError("Signals data is required")
        
        micro_state = self.load_micro_state(micro_path) if micro_path else None
        mode_settings = self.load_mode_settings(settings_path) if settings_path else None
        
        # Estimate exp_abs_pnl if missing
        signals_df = self.estimate_exp_abs_pnl(signals_df)
        
        # Compute enhanced EV
        enhanced_df = self.compute_enhanced_ev(signals_df, micro_state)
        
        # Optimize K
        k_decision = self.optimize_k(enhanced_df, mode_settings)
        
        # Write outputs
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Write enhanced EV
        enhanced_df.to_csv(outdir_path / 'EV_TODAY_ENHANCED.csv', index=False)
        
        # Write K decision
        with open(outdir_path / 'K_DECISION.json', 'w') as f:
            json.dump(k_decision, f, indent=2)
        
        logger.info("EV costs model completed successfully")
        
        return enhanced_df, k_decision

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='EV Costs Model')
    parser.add_argument('--signals', required=True, help='Path to signals CSV')
    parser.add_argument('--micro_csv', help='Path to microstructure state CSV')
    parser.add_argument('--settings_json', help='Path to mode settings JSON')
    parser.add_argument('--outdir', default='outputs/ev', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize model
        model = EVCostsModel()
        
        # Run EV costs model
        enhanced_df, k_decision = model.run_ev_costs_model(
            args.signals,
            args.micro_csv,
            args.settings_json,
            args.outdir
        )
        
        logger.info("EV costs model completed successfully")
        
    except Exception as e:
        logger.error(f"EV costs model failed: {e}")
        raise

if __name__ == '__main__':
    main()




