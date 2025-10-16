#!/usr/bin/env python3
"""
Capacity Guard - Order capacity management and ADV compliance
Caps orders by %ADV and turnover targets to prevent market impact.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class CapacityConfig:
    """Capacity guard configuration"""
    max_pct_adv: float = 0.03  # 3% of ADV per name per day
    turnover_target: float = 0.03  # 3% daily turnover target
    min_adv_threshold: float = 1000000  # Minimum ADV threshold (₹10L)

class CapacityGuard:
    """Order capacity management and ADV compliance"""
    
    def __init__(self, config: Optional[CapacityConfig] = None):
        self.config = config or CapacityConfig()
    
    def load_adv_data(self, adv_path: str) -> Optional[pd.DataFrame]:
        """Load ADV data"""
        try:
            if Path(adv_path).exists():
                df = pd.read_csv(adv_path)
                logger.info(f"Loaded ADV data: {len(df)} symbols")
                return df
            else:
                logger.warning(f"ADV data not found: {adv_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load ADV data: {e}")
            return None
    
    def load_orders(self, orders_path: str) -> Optional[pd.DataFrame]:
        """Load orders data"""
        try:
            if Path(orders_path).exists():
                df = pd.read_csv(orders_path)
                logger.info(f"Loaded orders data: {len(df)} orders")
                return df
            else:
                logger.warning(f"Orders data not found: {orders_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load orders data: {e}")
            return None
    
    def validate_data(self, adv_df: Optional[pd.DataFrame], 
                     orders_df: Optional[pd.DataFrame]) -> Tuple[bool, List[str]]:
        """Validate input data"""
        errors = []
        
        if adv_df is None:
            errors.append("ADV data not available")
            return False, errors
        
        if orders_df is None:
            errors.append("Orders data not available")
            return False, errors
        
        # Check ADV data columns
        required_adv_cols = ['symbol', 'adv_value']
        missing_adv_cols = [col for col in required_adv_cols if col not in adv_df.columns]
        if missing_adv_cols:
            errors.append(f"ADV data missing columns: {missing_adv_cols}")
        
        # Check orders data columns
        required_order_cols = ['symbol', 'notional', 'side']
        missing_order_cols = [col for col in required_order_cols if col not in orders_df.columns]
        if missing_order_cols:
            errors.append(f"Orders data missing columns: {missing_order_cols}")
        
        return len(errors) == 0, errors
    
    def calculate_symbol_capacity(self, adv_df: pd.DataFrame, 
                                orders_df: pd.DataFrame) -> pd.DataFrame:
        """Calculate capacity metrics per symbol"""
        
        # Merge orders with ADV data
        merged_df = orders_df.merge(adv_df, on='symbol', how='left')
        
        # Fill missing ADV with minimum threshold
        merged_df['adv_value'] = merged_df['adv_value'].fillna(self.config.min_adv_threshold)
        
        # Calculate total notional per symbol
        symbol_totals = orders_df.groupby('symbol')['notional'].sum().reset_index()
        symbol_totals.columns = ['symbol', 'total_notional']
        
        # Merge with ADV data
        capacity_df = symbol_totals.merge(adv_df, on='symbol', how='left')
        capacity_df['adv_value'] = capacity_df['adv_value'].fillna(self.config.min_adv_threshold)
        
        # Calculate capacity metrics
        capacity_df['pct_adv'] = (capacity_df['total_notional'] / capacity_df['adv_value']) * 100
        capacity_df['adv_limit'] = capacity_df['adv_value'] * self.config.max_pct_adv
        capacity_df['excess_notional'] = np.maximum(0, capacity_df['total_notional'] - capacity_df['adv_limit'])
        capacity_df['capacity_breach'] = capacity_df['pct_adv'] > (self.config.max_pct_adv * 100)
        
        return capacity_df
    
    def calculate_portfolio_turnover(self, orders_df: pd.DataFrame) -> Dict[str, float]:
        """Calculate portfolio turnover metrics"""
        
        # Calculate total notional
        total_notional = orders_df['notional'].sum()
        
        # Calculate turnover (simplified - in practice you'd use portfolio value)
        # For this implementation, we'll assume a base portfolio value
        base_portfolio_value = 100_000_000  # ₹100 crores
        daily_turnover = total_notional / base_portfolio_value
        
        return {
            'total_notional': total_notional,
            'daily_turnover': daily_turnover,
            'turnover_target': self.config.turnover_target,
            'turnover_breach': daily_turnover > self.config.turnover_target,
            'base_portfolio_value': base_portfolio_value
        }
    
    def apply_capacity_caps(self, orders_df: pd.DataFrame, 
                           capacity_df: pd.DataFrame) -> pd.DataFrame:
        """Apply capacity caps to orders"""
        
        # Create capped orders dataframe
        capped_orders = orders_df.copy()
        
        # Calculate scaling factors per symbol
        scaling_factors = {}
        for _, row in capacity_df.iterrows():
            symbol = row['symbol']
            if row['capacity_breach']:
                # Scale down to ADV limit
                scaling_factor = row['adv_limit'] / row['total_notional']
                scaling_factors[symbol] = scaling_factor
            else:
                # No scaling needed
                scaling_factors[symbol] = 1.0
        
        # Apply scaling factors
        capped_orders['scaling_factor'] = capped_orders['symbol'].map(scaling_factors)
        capped_orders['notional_capped'] = capped_orders['notional'] * capped_orders['scaling_factor']
        
        # Drop original notional and rename capped notional
        capped_orders = capped_orders.drop('notional', axis=1)
        capped_orders = capped_orders.rename(columns={'notional_capped': 'notional'})
        
        return capped_orders
    
    def generate_capacity_report(self, 
                               capacity_df: pd.DataFrame,
                               turnover_metrics: Dict[str, float]) -> Dict[str, Any]:
        """Generate capacity compliance report"""
        
        # Symbol-level metrics
        total_symbols = len(capacity_df)
        breached_symbols = capacity_df['capacity_breach'].sum()
        total_excess_notional = capacity_df['excess_notional'].sum()
        
        # Portfolio-level metrics
        portfolio_turnover_breach = turnover_metrics['turnover_breach']
        
        # Overall pass/fail
        overall_pass = (breached_symbols == 0) and (not portfolio_turnover_breach)
        
        # Top violators
        top_violators = capacity_df.nlargest(5, 'pct_adv')[
            ['symbol', 'pct_adv', 'total_notional', 'adv_value', 'excess_notional']
        ].to_dict('records')
        
        report = {
            'overall_pass': overall_pass,
            'symbol_metrics': {
                'total_symbols': total_symbols,
                'breached_symbols': breached_symbols,
                'breach_rate': breached_symbols / total_symbols if total_symbols > 0 else 0.0,
                'total_excess_notional': total_excess_notional
            },
            'portfolio_metrics': turnover_metrics,
            'top_violators': top_violators,
            'config': {
                'max_pct_adv': self.config.max_pct_adv,
                'turnover_target': self.config.turnover_target,
                'min_adv_threshold': self.config.min_adv_threshold
            },
            'timestamp': pd.Timestamp.now().isoformat()
        }
        
        return report
    
    def run_capacity_check(self,
                          orders_path: str,
                          adv_path: str,
                          outdir: str) -> Dict[str, Any]:
        """Run complete capacity check"""
        
        logger.info("Starting capacity guard check...")
        
        # Load data
        adv_df = self.load_adv_data(adv_path)
        orders_df = self.load_orders(orders_path)
        
        # Validate data
        is_valid, errors = self.validate_data(adv_df, orders_df)
        if not is_valid:
            logger.error(f"Data validation failed: {errors}")
            raise ValueError(f"Data validation failed: {errors}")
        
        # Calculate capacity metrics
        capacity_df = self.calculate_symbol_capacity(adv_df, orders_df)
        
        # Calculate turnover metrics
        turnover_metrics = self.calculate_portfolio_turnover(orders_df)
        
        # Apply capacity caps
        capped_orders = self.apply_capacity_caps(orders_df, capacity_df)
        
        # Generate report
        capacity_report = self.generate_capacity_report(capacity_df, turnover_metrics)
        
        # Write outputs
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Write capacity report
        with open(outdir_path / 'capacity_report.json', 'w') as f:
            json.dump(capacity_report, f, indent=2)
        
        # Write capped orders
        orders_out_path = Path('outputs/orders')
        orders_out_path.mkdir(parents=True, exist_ok=True)
        capped_orders.to_csv(orders_out_path / 'orders_capped.csv', index=False)
        
        # Log summary
        breached_symbols = capacity_report['symbol_metrics']['breached_symbols']
        turnover_breach = capacity_report['portfolio_metrics']['turnover_breach']
        
        logger.info(f"Capacity check completed:")
        logger.info(f"  Symbols with breaches: {breached_symbols}")
        logger.info(f"  Turnover breach: {turnover_breach}")
        logger.info(f"  Overall pass: {capacity_report['overall_pass']}")
        
        return capacity_report

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Capacity Guard')
    parser.add_argument('--orders', 
                       required=True,
                       help='Path to orders CSV')
    parser.add_argument('--adv', 
                       required=True,
                       help='Path to ADV CSV')
    parser.add_argument('--max_pct_adv', 
                       type=float, 
                       default=0.03,
                       help='Maximum %ADV per symbol per day')
    parser.add_argument('--turnover_target', 
                       type=float, 
                       default=0.03,
                       help='Daily turnover target')
    parser.add_argument('--min_adv_threshold', 
                       type=float, 
                       default=1000000,
                       help='Minimum ADV threshold')
    parser.add_argument('--outdir', 
                       default='outputs/guards',
                       help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Create configuration
        config = CapacityConfig(
            max_pct_adv=args.max_pct_adv,
            turnover_target=args.turnover_target,
            min_adv_threshold=args.min_adv_threshold
        )
        
        # Initialize guard
        guard = CapacityGuard(config)
        
        # Run capacity check
        report = guard.run_capacity_check(
            args.orders,
            args.adv,
            args.outdir
        )
        
        logger.info("Capacity guard completed successfully")
        
    except Exception as e:
        logger.error(f"Capacity guard failed: {e}")
        raise

if __name__ == '__main__':
    main()




