#!/usr/bin/env python3
"""
AUM Capacity Report - Capacity and order guards with AUM calculations
Computes safe AUM and enforces %ADV/turnover targets before orders go out.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class AUMCapacityReport:
    """AUM capacity report"""
    total_symbols: int
    aum_max: float
    aum_safe: float
    portfolio_turnover: float
    turnover_target: float
    per_symbol_capacity: List[Dict[str, Any]]
    top_violators: List[Dict[str, Any]]
    orders_scaled: bool
    overall_pass: bool
    summary: Dict[str, Any]
    timestamp: str

class AUMCapacityReporter:
    """AUM capacity and order management reporter"""
    
    def __init__(self):
        self.defaults = {
            'max_pct_adv': 0.03,
            'turnover_target': 0.03,
            'min_adv': 1e6,  # ₹10L
            'haircut_factor': 0.5
        }
    
    def load_adv_data(self, adv_path: str) -> Optional[pd.DataFrame]:
        """Load ADV data"""
        try:
            if Path(adv_path).exists():
                df = pd.read_csv(adv_path)
                logger.info(f"Loaded ADV data: {len(df)} symbols")
                return df
            else:
                logger.warning(f"ADV file not found: {adv_path}")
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
                logger.warning(f"Orders file not found: {orders_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load orders data: {e}")
            return None
    
    def load_historical_trades(self, trades_path: str) -> Optional[pd.DataFrame]:
        """Load historical trades for turnover estimation"""
        try:
            if Path(trades_path).exists():
                df = pd.read_csv(trades_path, parse_dates=['date'])
                logger.info(f"Loaded historical trades: {len(df)} trades")
                return df
            else:
                logger.warning(f"Historical trades file not found: {trades_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load historical trades: {e}")
            return None
    
    def calculate_per_symbol_capacity(self, 
                                    orders_df: pd.DataFrame,
                                    adv_df: pd.DataFrame,
                                    max_pct_adv: float,
                                    min_adv: float) -> List[Dict[str, Any]]:
        """Calculate per-symbol capacity metrics"""
        
        # Merge orders with ADV data
        merged_df = orders_df.merge(adv_df, on='symbol', how='left')
        
        # Fill missing ADV with minimum threshold
        merged_df['adv_value'] = merged_df['adv_value'].fillna(min_adv)
        
        # Calculate total notional per symbol
        symbol_totals = orders_df.groupby('symbol')['notional'].sum().reset_index()
        symbol_totals.columns = ['symbol', 'total_notional']
        
        # Merge with ADV data
        capacity_df = symbol_totals.merge(adv_df, on='symbol', how='left')
        capacity_df['adv_value'] = capacity_df['adv_value'].fillna(min_adv)
        
        # Calculate capacity metrics
        capacity_df['pct_adv'] = (capacity_df['total_notional'] / capacity_df['adv_value']) * 100
        capacity_df['adv_limit'] = capacity_df['adv_value'] * max_pct_adv
        capacity_df['excess_notional'] = np.maximum(0, capacity_df['total_notional'] - capacity_df['adv_limit'])
        capacity_df['capacity_breach'] = capacity_df['pct_adv'] > (max_pct_adv * 100)
        capacity_df['scaling_factor'] = np.minimum(1.0, capacity_df['adv_limit'] / capacity_df['total_notional'])
        
        # Convert to list of dictionaries
        capacity_list = []
        for _, row in capacity_df.iterrows():
            capacity_list.append({
                'symbol': row['symbol'],
                'total_notional': float(row['total_notional']),
                'adv_value': float(row['adv_value']),
                'pct_adv': float(row['pct_adv']),
                'adv_limit': float(row['adv_limit']),
                'excess_notional': float(row['excess_notional']),
                'capacity_breach': bool(row['capacity_breach']),
                'scaling_factor': float(row['scaling_factor'])
            })
        
        return capacity_list
    
    def calculate_portfolio_turnover(self, 
                                   orders_df: pd.DataFrame,
                                   historical_trades: Optional[pd.DataFrame] = None) -> float:
        """Calculate portfolio turnover"""
        
        # Calculate total notional from orders
        total_notional = orders_df['notional'].sum()
        
        # Estimate portfolio value
        # In practice, this would come from actual portfolio value
        # For this implementation, we'll use a base portfolio value
        base_portfolio_value = 100_000_000  # ₹100 crores
        
        # Calculate turnover from orders
        orders_turnover = total_notional / base_portfolio_value
        
        # If historical trades available, use realized turnover
        if historical_trades is not None and len(historical_trades) > 0:
            # Calculate daily turnover from historical trades
            daily_trades = historical_trades.groupby('date')['notional'].sum()
            avg_daily_turnover = daily_trades.mean() / base_portfolio_value
            
            # Use the higher of orders turnover or historical average
            portfolio_turnover = max(orders_turnover, avg_daily_turnover)
        else:
            portfolio_turnover = orders_turnover
        
        return portfolio_turnover
    
    def calculate_aum_capacity(self, 
                             per_symbol_capacity: List[Dict[str, Any]],
                             portfolio_turnover: float,
                             turnover_target: float,
                             haircut_factor: float) -> Tuple[float, float]:
        """Calculate AUM capacity"""
        
        # Calculate total ADV capacity
        total_adv_capacity = sum(
            cap['adv_limit'] for cap in per_symbol_capacity
        )
        
        # Calculate AUM max based on turnover target
        if portfolio_turnover > 0:
            aum_max = total_adv_capacity / portfolio_turnover
        else:
            aum_max = total_adv_capacity / turnover_target
        
        # Apply haircut for safe AUM
        aum_safe = aum_max * haircut_factor
        
        return aum_max, aum_safe
    
    def scale_orders(self, 
                    orders_df: pd.DataFrame,
                    per_symbol_capacity: List[Dict[str, Any]]) -> pd.DataFrame:
        """Scale orders to respect capacity limits"""
        
        # Create scaling factor mapping
        scaling_factors = {
            cap['symbol']: cap['scaling_factor']
            for cap in per_symbol_capacity
        }
        
        # Apply scaling factors
        scaled_orders = orders_df.copy()
        scaled_orders['scaling_factor'] = scaled_orders['symbol'].map(scaling_factors).fillna(1.0)
        scaled_orders['notional_scaled'] = scaled_orders['notional'] * scaled_orders['scaling_factor']
        
        # Drop original notional and rename scaled notional
        scaled_orders = scaled_orders.drop('notional', axis=1)
        scaled_orders = scaled_orders.rename(columns={'notional_scaled': 'notional'})
        
        return scaled_orders
    
    def run_aum_capacity_analysis(self,
                                 orders_path: str,
                                 adv_path: str,
                                 trades_path: Optional[str] = None,
                                 max_pct_adv: float = 0.03,
                                 turnover_target: float = 0.03,
                                 min_adv: float = 1e6,
                                 haircut_factor: float = 0.5,
                                 outdir: str = 'outputs/guards') -> AUMCapacityReport:
        """Run complete AUM capacity analysis"""
        
        logger.info("Starting AUM capacity analysis...")
        
        # Load data
        adv_df = self.load_adv_data(adv_path)
        orders_df = self.load_orders(orders_path)
        historical_trades = self.load_historical_trades(trades_path) if trades_path else None
        
        if adv_df is None or orders_df is None:
            logger.error("Required data files not available")
            raise ValueError("ADV and orders data required")
        
        # Calculate per-symbol capacity
        per_symbol_capacity = self.calculate_per_symbol_capacity(
            orders_df, adv_df, max_pct_adv, min_adv
        )
        
        # Calculate portfolio turnover
        portfolio_turnover = self.calculate_portfolio_turnover(
            orders_df, historical_trades
        )
        
        # Calculate AUM capacity
        aum_max, aum_safe = self.calculate_aum_capacity(
            per_symbol_capacity, portfolio_turnover, turnover_target, haircut_factor
        )
        
        # Identify top violators
        top_violators = sorted(
            [cap for cap in per_symbol_capacity if cap['capacity_breach']],
            key=lambda x: x['pct_adv'],
            reverse=True
        )[:5]
        
        # Scale orders
        scaled_orders = self.scale_orders(orders_df, per_symbol_capacity)
        
        # Determine overall pass/fail
        capacity_breaches = len([cap for cap in per_symbol_capacity if cap['capacity_breach']])
        turnover_breach = portfolio_turnover > turnover_target
        overall_pass = (capacity_breaches == 0) and (not turnover_breach)
        
        # Create summary
        summary = {
            'total_symbols': len(per_symbol_capacity),
            'capacity_breaches': capacity_breaches,
            'turnover_breach': turnover_breach,
            'portfolio_turnover': portfolio_turnover,
            'turnover_target': turnover_target,
            'total_adv_capacity': sum(cap['adv_limit'] for cap in per_symbol_capacity),
            'total_notional': sum(cap['total_notional'] for cap in per_symbol_capacity),
            'scaling_applied': any(cap['scaling_factor'] < 1.0 for cap in per_symbol_capacity)
        }
        
        # Create report
        report = AUMCapacityReport(
            total_symbols=len(per_symbol_capacity),
            aum_max=aum_max,
            aum_safe=aum_safe,
            portfolio_turnover=portfolio_turnover,
            turnover_target=turnover_target,
            per_symbol_capacity=per_symbol_capacity,
            top_violators=top_violators,
            orders_scaled=summary['scaling_applied'],
            overall_pass=overall_pass,
            summary=summary,
            timestamp=datetime.now().isoformat()
        )
        
        # Write outputs
        self.write_outputs(report, scaled_orders, outdir)
        
        logger.info(f"AUM capacity analysis completed: AUM_max=₹{aum_max:,.0f}, AUM_safe=₹{aum_safe:,.0f}")
        logger.info(f"Overall pass: {overall_pass}, Capacity breaches: {capacity_breaches}")
        
        return report
    
    def write_outputs(self, 
                     report: AUMCapacityReport,
                     scaled_orders: pd.DataFrame,
                     outdir: str):
        """Write AUM capacity report outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # JSON output
        report_dict = {
            'total_symbols': report.total_symbols,
            'aum_max': report.aum_max,
            'aum_safe': report.aum_safe,
            'portfolio_turnover': report.portfolio_turnover,
            'turnover_target': report.turnover_target,
            'per_symbol_capacity': report.per_symbol_capacity,
            'top_violators': report.top_violators,
            'orders_scaled': report.orders_scaled,
            'overall_pass': report.overall_pass,
            'summary': report.summary,
            'timestamp': report.timestamp
        }
        
        with open(outdir_path / 'AUM_REPORT.json', 'w') as f:
            json.dump(report_dict, f, indent=2)
        
        # Markdown summary
        markdown_content = self.generate_markdown_summary(report)
        
        with open(outdir_path / 'AUM_REPORT.md', 'w') as f:
            f.write(markdown_content)
        
        # Write scaled orders
        orders_out_path = Path('outputs/orders')
        orders_out_path.mkdir(parents=True, exist_ok=True)
        scaled_orders.to_csv(orders_out_path / 'orders_capped.csv', index=False)
        
        logger.info(f"AUM capacity report outputs written to {outdir_path}")
    
    def generate_markdown_summary(self, report: AUMCapacityReport) -> str:
        """Generate markdown summary of AUM capacity report"""
        
        markdown = f"""# AUM Capacity Report

## AUM Capacity Analysis
- **AUM Max**: ₹{report.aum_max:,.0f}
- **AUM Safe (50% haircut)**: ₹{report.aum_safe:,.0f}
- **Portfolio Turnover**: {report.portfolio_turnover:.1%}
- **Turnover Target**: {report.turnover_target:.1%}

## Capacity Compliance
- **Total Symbols**: {report.total_symbols}
- **Capacity Breaches**: {report.summary['capacity_breaches']}
- **Turnover Breach**: {'Yes' if report.summary['turnover_breach'] else 'No'}
- **Orders Scaled**: {'Yes' if report.orders_scaled else 'No'}

## Top Violators
"""
        
        if report.top_violators:
            for violator in report.top_violators:
                markdown += f"- **{violator['symbol']}**: {violator['pct_adv']:.1f}% ADV (limit: {report.turnover_target*100:.1f}%)\n"
        else:
            markdown += "- No capacity violations\n"
        
        markdown += f"""
## Capacity Metrics
- **Total ADV Capacity**: ₹{report.summary['total_adv_capacity']:,.0f}
- **Total Notional**: ₹{report.summary['total_notional']:,.0f}
- **Capacity Utilization**: {report.summary['total_notional']/report.summary['total_adv_capacity']:.1%}

## Overall Status
**Result**: {'✅ CAPACITY COMPLIANT' if report.overall_pass else '❌ CAPACITY BREACHES DETECTED'}
**Timestamp**: {report.timestamp}
"""
        
        return markdown

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='AUM Capacity Report')
    parser.add_argument('--orders', required=True, help='Orders CSV file')
    parser.add_argument('--adv', required=True, help='ADV CSV file')
    parser.add_argument('--trades', help='Historical trades CSV file')
    parser.add_argument('--max-pct-adv', type=float, default=0.03, help='Max %ADV per symbol')
    parser.add_argument('--turnover-target', type=float, default=0.03, help='Turnover target')
    parser.add_argument('--min-adv', type=float, default=1e6, help='Minimum ADV threshold')
    parser.add_argument('--haircut-factor', type=float, default=0.5, help='Haircut factor for safe AUM')
    parser.add_argument('--outdir', default='outputs/guards', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize reporter
        reporter = AUMCapacityReporter()
        
        # Run AUM capacity analysis
        report = reporter.run_aum_capacity_analysis(
            args.orders,
            args.adv,
            args.trades,
            args.max_pct_adv,
            args.turnover_target,
            args.min_adv,
            args.haircut_factor,
            args.outdir
        )
        
        logger.info("AUM capacity report completed successfully")
        
    except Exception as e:
        logger.error(f"AUM capacity report failed: {e}")
        raise

if __name__ == '__main__':
    main()




