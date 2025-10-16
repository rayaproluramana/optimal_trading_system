#!/usr/bin/env python3
"""
Execution Timing - POV/VWAP/TWAP scheduler with spread gate
Reduces shortfall variance and exploits benign states.
"""

import argparse
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ExecutionConfig:
    """Execution timing configuration"""
    pov_benign: float = 0.12  # 12% participation in benign state
    pov_normal: float = 0.08  # 8% participation in normal state
    pov_stressed: float = 0.04  # 4% participation in stressed state
    spread_gate_pctl: float = 0.95  # Skip names above 95th percentile spread
    trading_hours_start: int = 9  # 9 AM
    trading_hours_end: int = 15   # 3 PM
    slice_duration_minutes: int = 15  # 15-minute slices

class ExecutionTiming:
    """Execution timing and algorithm selection"""
    
    def __init__(self):
        self.config = ExecutionConfig()
        self.algorithms = ['POV', 'VWAP', 'TWAP']
    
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
    
    def load_orders(self, orders_path: str) -> Optional[pd.DataFrame]:
        """Load orders data"""
        try:
            if Path(orders_path).exists():
                df = pd.read_csv(orders_path)
                logger.info(f"Loaded orders: {len(df)} rows")
                return df
            else:
                logger.warning(f"Orders not found: {orders_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load orders: {e}")
            return None
    
    def load_intraday_profile(self, profile_path: str) -> Optional[pd.DataFrame]:
        """Load intraday volume profile"""
        try:
            if Path(profile_path).exists():
                df = pd.read_csv(profile_path)
                logger.info(f"Loaded intraday profile: {len(df)} rows")
                return df
            else:
                logger.warning(f"Intraday profile not found: {profile_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load intraday profile: {e}")
            return None
    
    def get_current_state(self, micro_state: Optional[pd.DataFrame], current_date: str = None) -> str:
        """Get current microstructure state"""
        if micro_state is None:
            return 'NORMAL'
        
        if current_date:
            state_row = micro_state[micro_state['date'] == current_date]
            if len(state_row) > 0:
                return state_row.iloc[0]['state']
        
        # Use most recent state
        return micro_state.iloc[-1]['state']
    
    def select_algorithm(self, state: str, spread_pctl: float = 0.5) -> str:
        """Select execution algorithm based on state and spread"""
        
        # Skip high spread names in stressed state
        if state == 'STRESSED' and spread_pctl > self.config.spread_gate_pctl:
            return 'SKIP'
        
        # Algorithm selection based on state
        if state == 'BENIGN':
            return 'POV'  # Higher participation in benign state
        elif state == 'STRESSED':
            return 'TWAP'  # Lower footprint in stressed state
        else:
            return 'VWAP'  # Default for normal state
    
    def get_participation_rate(self, state: str) -> float:
        """Get participation rate based on state"""
        if state == 'BENIGN':
            return self.config.pov_benign
        elif state == 'STRESSED':
            return self.config.pov_stressed
        else:
            return self.config.pov_normal
    
    def create_default_profile(self) -> pd.DataFrame:
        """Create default intraday volume profile"""
        # Create hour-bucket VWAP profile
        hours = list(range(self.config.trading_hours_start, self.config.trading_hours_end + 1))
        
        # Simple U-shaped profile (higher at open/close)
        profile_data = []
        for hour in hours:
            if hour == self.config.trading_hours_start or hour == self.config.trading_hours_end:
                weight = 0.15  # Higher at open/close
            else:
                weight = 0.10  # Lower in middle
            
            profile_data.append({
                'hour': hour,
                'weight': weight
            })
        
        # Normalize weights
        total_weight = sum(p['weight'] for p in profile_data)
        for p in profile_data:
            p['weight'] = p['weight'] / total_weight
        
        return pd.DataFrame(profile_data)
    
    def generate_execution_schedule(self, 
                                  orders_df: pd.DataFrame,
                                  micro_state: Optional[pd.DataFrame],
                                  intraday_profile: Optional[pd.DataFrame] = None,
                                  current_date: str = None) -> pd.DataFrame:
        """Generate execution schedule for orders"""
        
        if len(orders_df) == 0:
            return pd.DataFrame()
        
        # Get current state
        current_state = self.get_current_state(micro_state, current_date)
        
        # Use default profile if not provided
        if intraday_profile is None:
            intraday_profile = self.create_default_profile()
            logger.info("Using default intraday profile")
        
        # Generate schedule
        schedule_data = []
        
        for _, order in orders_df.iterrows():
            symbol = order['symbol']
            notional = order['notional']
            side = order['side']
            
            # Get spread percentile (simplified - use random for demo)
            spread_pctl = np.random.uniform(0.1, 0.9)
            
            # Select algorithm
            algo = self.select_algorithm(current_state, spread_pctl)
            
            if algo == 'SKIP':
                continue  # Skip this order
            
            # Get participation rate
            participation_rate = self.get_participation_rate(current_state)
            
            # Generate slices based on algorithm
            if algo == 'POV':
                # POV: slice based on participation rate
                num_slices = max(1, int(1.0 / participation_rate))
                slice_notional = notional / num_slices
                
                for i in range(num_slices):
                    # Distribute across trading hours
                    hour_idx = i % len(intraday_profile)
                    hour = intraday_profile.iloc[hour_idx]['hour']
                    
                    # Create timestamp
                    ts = datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
                    ts += timedelta(minutes=i * self.config.slice_duration_minutes)
                    
                    schedule_data.append({
                        'ts': ts,
                        'symbol': symbol,
                        'child_notional': slice_notional,
                        'algo': algo
                    })
            
            elif algo == 'VWAP':
                # VWAP: distribute according to volume profile
                for _, profile_row in intraday_profile.iterrows():
                    hour = profile_row['hour']
                    weight = profile_row['weight']
                    
                    slice_notional = notional * weight
                    
                    # Create timestamp
                    ts = datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
                    
                    schedule_data.append({
                        'ts': ts,
                        'symbol': symbol,
                        'child_notional': slice_notional,
                        'algo': algo
                    })
            
            elif algo == 'TWAP':
                # TWAP: equal distribution across time
                num_slices = 4  # 4 slices for TWAP
                slice_notional = notional / num_slices
                
                for i in range(num_slices):
                    # Distribute evenly across trading hours
                    hour = self.config.trading_hours_start + (i * (self.config.trading_hours_end - self.config.trading_hours_start) // num_slices)
                    
                    # Create timestamp
                    ts = datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
                    
                    schedule_data.append({
                        'ts': ts,
                        'symbol': symbol,
                        'child_notional': slice_notional,
                        'algo': algo
                    })
        
        schedule_df = pd.DataFrame(schedule_data)
        
        # Sort by timestamp
        schedule_df = schedule_df.sort_values('ts').reset_index(drop=True)
        
        logger.info(f"Generated execution schedule: {len(schedule_df)} slices for {current_state} state")
        
        return schedule_df
    
    def run_execution_timing(self,
                            orders_path: str,
                            micro_path: Optional[str] = None,
                            profile_path: Optional[str] = None,
                            outdir: str = 'outputs/orders') -> pd.DataFrame:
        """Run complete execution timing"""
        
        logger.info("Starting execution timing...")
        
        # Load data
        orders_df = self.load_orders(orders_path)
        if orders_df is None:
            raise ValueError("Orders data is required")
        
        micro_state = self.load_micro_state(micro_path) if micro_path else None
        intraday_profile = self.load_intraday_profile(profile_path) if profile_path else None
        
        # Generate execution schedule
        schedule_df = self.generate_execution_schedule(orders_df, micro_state, intraday_profile)
        
        # Write output
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        schedule_df.to_csv(outdir_path / 'orders_timed.csv', index=False)
        
        # Log summary
        if len(schedule_df) > 0:
            algo_counts = schedule_df['algo'].value_counts()
            avg_pov = self.get_participation_rate(self.get_current_state(micro_state))
            
            logger.info(f"Execution timing completed:")
            logger.info(f"  Total slices: {len(schedule_df)}")
            logger.info(f"  Algorithm distribution: {dict(algo_counts)}")
            logger.info(f"  Average POV: {avg_pov:.1%}")
        
        return schedule_df

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Execution Timing')
    parser.add_argument('--orders', required=True, help='Path to orders CSV')
    parser.add_argument('--micro_csv', help='Path to microstructure state CSV')
    parser.add_argument('--profile_csv', help='Path to intraday profile CSV')
    parser.add_argument('--outdir', default='outputs/orders', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize timing
        timing = ExecutionTiming()
        
        # Run execution timing
        schedule_df = timing.run_execution_timing(
            args.orders,
            args.micro_csv,
            args.profile_csv,
            args.outdir
        )
        
        logger.info("Execution timing completed successfully")
        
    except Exception as e:
        logger.error(f"Execution timing failed: {e}")
        raise

if __name__ == '__main__':
    main()




