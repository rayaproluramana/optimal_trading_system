#!/usr/bin/env python3
"""
Simple Paper Trading Execution
Generates actual orders from signals and simulates execution
"""

import argparse
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta
import json
import sys

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SimplePaperTrader:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        self.results_dir = Path("results/paper_trading_execution")
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Load configuration
        import yaml
        with open(self.config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Trading parameters
        self.position_size = 0.10  # 10% per position
        self.max_positions = 5
        self.commission_bps = 7.5
        self.slippage_bps = 2.5
        
    def load_candidates(self, candidates_file: str) -> pd.DataFrame:
        """Load trading candidates from CSV file."""
        df = pd.read_csv(candidates_file)
        logger.info(f"Loaded {len(df)} candidates from {candidates_file}")
        return df
    
    def generate_orders(self, candidates_df: pd.DataFrame, date: str) -> pd.DataFrame:
        """Generate buy orders from candidates."""
        orders = []
        
        # Sort by score and take top candidates
        top_candidates = candidates_df.nlargest(self.max_positions, 'breakout_up_score')
        
        for _, candidate in top_candidates.iterrows():
            order = {
                'order_id': f"ORD_{date}_{candidate['symbol']}",
                'symbol': candidate['symbol'],
                'side': 'BUY',
                'quantity': 100,  # Fixed quantity for paper trading
                'price': 0,  # Market order
                'order_type': 'MARKET',
                'status': 'PENDING',
                'timestamp': datetime.now().isoformat(),
                'signal_score': candidate['breakout_up_score'],
                'volume_multiple': candidate['volume_multiple'],
                'regime_strength': candidate['regime_strength'],
                'expected_return_5d': candidate['expected_return_5d']
            }
            orders.append(order)
        
        orders_df = pd.DataFrame(orders)
        logger.info(f"Generated {len(orders_df)} orders")
        return orders_df
    
    def simulate_execution(self, orders_df: pd.DataFrame, date: str) -> pd.DataFrame:
        """Simulate order execution with realistic fills."""
        executions = []
        
        for _, order in orders_df.iterrows():
            # Simulate execution delay and fill
            execution_time = datetime.now() + timedelta(minutes=np.random.randint(1, 5))
            
            # Simulate fill price with slippage
            base_price = 1000  # Mock price for simulation
            slippage = np.random.uniform(0.001, 0.005)  # 0.1% to 0.5% slippage
            fill_price = base_price * (1 + slippage)
            
            # Calculate costs
            notional = order['quantity'] * fill_price
            commission = notional * (self.commission_bps / 10000)
            total_cost = commission + (notional * (self.slippage_bps / 10000))
            
            execution = {
                'execution_id': f"EXEC_{order['order_id']}",
                'order_id': order['order_id'],
                'symbol': order['symbol'],
                'side': order['side'],
                'quantity': order['quantity'],
                'fill_price': round(fill_price, 2),
                'notional': round(notional, 2),
                'commission': round(commission, 2),
                'slippage_cost': round(notional * (self.slippage_bps / 10000), 2),
                'total_cost': round(total_cost, 2),
                'execution_time': execution_time.isoformat(),
                'status': 'FILLED',
                'signal_score': order['signal_score'],
                'expected_return_5d': order['expected_return_5d']
            }
            executions.append(execution)
        
        executions_df = pd.DataFrame(executions)
        logger.info(f"Simulated {len(executions_df)} executions")
        return executions_df
    
    def calculate_positions(self, executions_df: pd.DataFrame) -> pd.DataFrame:
        """Calculate current positions."""
        positions = []
        
        for _, execution in executions_df.iterrows():
            position = {
                'symbol': execution['symbol'],
                'quantity': execution['quantity'],
                'avg_price': execution['fill_price'],
                'market_value': execution['notional'],
                'unrealized_pnl': 0.0,  # Will be updated with market prices
                'signal_score': execution['signal_score'],
                'expected_return_5d': execution['expected_return_5d'],
                'entry_time': execution['execution_time']
            }
            positions.append(position)
        
        positions_df = pd.DataFrame(positions)
        logger.info(f"Calculated {len(positions_df)} positions")
        return positions_df
    
    def generate_trading_summary(self, orders_df: pd.DataFrame, executions_df: pd.DataFrame, positions_df: pd.DataFrame) -> dict:
        """Generate trading summary."""
        total_notional = executions_df['notional'].sum()
        total_costs = executions_df['total_cost'].sum()
        avg_signal_score = executions_df['signal_score'].mean()
        avg_expected_return = executions_df['expected_return_5d'].mean()
        
        summary = {
            'trading_date': datetime.now().strftime('%Y-%m-%d'),
            'total_orders': len(orders_df),
            'total_executions': len(executions_df),
            'fill_rate': len(executions_df) / len(orders_df) if len(orders_df) > 0 else 0,
            'total_notional': round(total_notional, 2),
            'total_costs': round(total_costs, 2),
            'cost_bps': round((total_costs / total_notional * 10000) if total_notional > 0 else 0, 2),
            'avg_signal_score': round(avg_signal_score, 3),
            'avg_expected_return_5d': round(avg_expected_return, 4),
            'positions_count': len(positions_df),
            'symbols_traded': positions_df['symbol'].tolist()
        }
        
        return summary
    
    def save_results(self, orders_df: pd.DataFrame, executions_df: pd.DataFrame, positions_df: pd.DataFrame, summary: dict):
        """Save all trading results."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save orders
        orders_file = self.results_dir / f"orders_{timestamp}.csv"
        orders_df.to_csv(orders_file, index=False)
        
        # Save executions
        executions_file = self.results_dir / f"executions_{timestamp}.csv"
        executions_df.to_csv(executions_file, index=False)
        
        # Save positions
        positions_file = self.results_dir / f"positions_{timestamp}.csv"
        positions_df.to_csv(positions_file, index=False)
        
        # Save summary
        summary_file = self.results_dir / f"trading_summary_{timestamp}.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)
        
        logger.info(f"Results saved:")
        logger.info(f"  Orders: {orders_file}")
        logger.info(f"  Executions: {executions_file}")
        logger.info(f"  Positions: {positions_file}")
        logger.info(f"  Summary: {summary_file}")
        
        return summary
    
    def run_paper_trading(self, candidates_file: str, date: str):
        """Run complete paper trading simulation."""
        logger.info(f"Starting paper trading simulation for {date}")
        
        # Load candidates
        candidates_df = self.load_candidates(candidates_file)
        
        if candidates_df.empty:
            logger.warning("No candidates to trade")
            return
        
        # Generate orders
        orders_df = self.generate_orders(candidates_df, date)
        
        # Simulate execution
        executions_df = self.simulate_execution(orders_df, date)
        
        # Calculate positions
        positions_df = self.calculate_positions(executions_df)
        
        # Generate summary
        summary = self.generate_trading_summary(orders_df, executions_df, positions_df)
        
        # Save results
        self.save_results(orders_df, executions_df, positions_df, summary)
        
        # Print summary
        print("\n" + "="*60)
        print("PAPER TRADING EXECUTION SUMMARY")
        print("="*60)
        print(f"Trading Date: {summary['trading_date']}")
        print(f"Orders Generated: {summary['total_orders']}")
        print(f"Orders Executed: {summary['total_executions']}")
        print(f"Fill Rate: {summary['fill_rate']:.1%}")
        print(f"Total Notional: Rs.{summary['total_notional']:,.2f}")
        print(f"Total Costs: Rs.{summary['total_costs']:,.2f}")
        print(f"Cost (bps): {summary['cost_bps']:.1f}")
        print(f"Avg Signal Score: {summary['avg_signal_score']:.3f}")
        print(f"Avg Expected Return (5D): {summary['avg_expected_return_5d']:.2%}")
        print(f"Positions: {summary['positions_count']}")
        print(f"Symbols: {', '.join(summary['symbols_traded'])}")
        print("="*60)
        
        return summary

def main():
    parser = argparse.ArgumentParser(description="Run paper trading execution")
    parser.add_argument("--config", default="config/production_config.yaml", help="Configuration file")
    parser.add_argument("--candidates", default="results/next_day_candidates.csv", help="Candidates CSV file")
    parser.add_argument("--date", help="Trading date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    date = args.date or datetime.now().strftime('%Y-%m-%d')
    
    try:
        trader = SimplePaperTrader(args.config)
        trader.run_paper_trading(args.candidates, date)
        
        logger.info("Paper trading execution completed successfully!")
        
    except Exception as e:
        logger.error(f"Paper trading execution failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
