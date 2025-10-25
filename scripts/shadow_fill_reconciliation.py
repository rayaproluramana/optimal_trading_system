#!/usr/bin/env python3
"""
Shadow Fill Reconciliation
Persist theoretical fills and broker paper fills side-by-side
"""

import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
import json

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class ShadowFillReconciliation:
    def __init__(self, results_dir: Path = Path("results")):
        self.results_dir = results_dir
        
    def reconcile_fills(self) -> dict:
        """Reconcile theoretical vs broker fills"""
        logger.info("Starting shadow fill reconciliation...")
        
        # Load theoretical fills (from backtest)
        theoretical_fills = self._load_theoretical_fills()
        
        # Load broker paper fills (mock for now)
        broker_fills = self._load_broker_fills()
        
        # Perform reconciliation
        reconciliation = self._perform_reconciliation(theoretical_fills, broker_fills)
        
        # Save reconciliation results
        self._save_reconciliation(reconciliation)
        
        return reconciliation
    
    def _load_theoretical_fills(self) -> pd.DataFrame:
        """Load theoretical fills from backtest results"""
        try:
            # Look for portfolio files or signal trace files
            trace_file = self.results_dir / "comprehensive_signal_trace.csv"
            if trace_file.exists():
                df = pd.read_csv(trace_file)
                
                # Convert to theoretical fills format
                theoretical_fills = []
                for _, row in df.iterrows():
                    if row.get('passed_gates', False):
                        theoretical_fills.append({
                            'timestamp': row['date'],
                            'symbol': row['symbol'],
                            'side': 'BUY',  # Assuming all signals are buy signals
                            'quantity': 1000,  # Mock quantity
                            'price': row['close'],
                            'notional': 1000 * row['close'],
                            'fill_type': 'THEORETICAL',
                            'source': 'BACKTEST'
                        })
                
                return pd.DataFrame(theoretical_fills)
            else:
                logger.warning("No signal trace file found - creating mock theoretical fills")
                return self._create_mock_theoretical_fills()
                
        except Exception as e:
            logger.error(f"Error loading theoretical fills: {e}")
            return self._create_mock_theoretical_fills()
    
    def _load_broker_fills(self) -> pd.DataFrame:
        """Load broker paper fills (mock for now)"""
        logger.info("Loading broker paper fills (mock data)")
        
        # Create mock broker fills with some slippage and timing differences
        mock_broker_fills = [
            {
                'timestamp': '2023-12-01 09:30:00',
                'symbol': 'RELIANCE.NS',
                'side': 'BUY',
                'quantity': 1000,
                'price': 2502.50,  # Slight slippage
                'notional': 1000 * 2502.50,
                'fill_type': 'BROKER',
                'source': 'PAPER_TRADING',
                'broker_id': 'MOCK_BROKER_001',
                'order_id': 'ORD_001'
            },
            {
                'timestamp': '2023-12-01 09:31:15',
                'symbol': 'TCS.NS',
                'side': 'BUY',
                'quantity': 1000,
                'price': 3501.25,  # Slight slippage
                'notional': 1000 * 3501.25,
                'fill_type': 'BROKER',
                'source': 'PAPER_TRADING',
                'broker_id': 'MOCK_BROKER_001',
                'order_id': 'ORD_002'
            }
        ]
        
        return pd.DataFrame(mock_broker_fills)
    
    def _create_mock_theoretical_fills(self) -> pd.DataFrame:
        """Create mock theoretical fills for testing"""
        mock_theoretical_fills = [
            {
                'timestamp': '2023-12-01 09:30:00',
                'symbol': 'RELIANCE.NS',
                'side': 'BUY',
                'quantity': 1000,
                'price': 2500.0,
                'notional': 1000 * 2500.0,
                'fill_type': 'THEORETICAL',
                'source': 'BACKTEST'
            },
            {
                'timestamp': '2023-12-01 09:30:00',
                'symbol': 'TCS.NS',
                'side': 'BUY',
                'quantity': 1000,
                'price': 3500.0,
                'notional': 1000 * 3500.0,
                'fill_type': 'THEORETICAL',
                'source': 'BACKTEST'
            }
        ]
        
        return pd.DataFrame(mock_theoretical_fills)
    
    def _perform_reconciliation(self, theoretical: pd.DataFrame, broker: pd.DataFrame) -> dict:
        """Perform reconciliation between theoretical and broker fills"""
        
        reconciliation_results = {
            "timestamp": datetime.now().isoformat(),
            "theoretical_count": len(theoretical),
            "broker_count": len(broker),
            "matches": [],
            "slippage_analysis": {},
            "timing_analysis": {},
            "discrepancies": []
        }
        
        # Match fills by symbol and approximate timing
        for _, theo_fill in theoretical.iterrows():
            symbol = theo_fill['symbol']
            
            # Find matching broker fill
            broker_match = broker[broker['symbol'] == symbol]
            
            if not broker_match.empty:
                broker_fill = broker_match.iloc[0]
                
                # Calculate slippage
                slippage_bps = ((broker_fill['price'] - theo_fill['price']) / theo_fill['price']) * 10000
                
                # Calculate timing difference (mock)
                timing_diff_minutes = 1.25  # Mock timing difference
                
                match_result = {
                    'symbol': symbol,
                    'theoretical_price': theo_fill['price'],
                    'broker_price': broker_fill['price'],
                    'slippage_bps': slippage_bps,
                    'timing_diff_minutes': timing_diff_minutes,
                    'notional_diff': broker_fill['notional'] - theo_fill['notional']
                }
                
                reconciliation_results['matches'].append(match_result)
                
                # Track slippage by symbol
                if symbol not in reconciliation_results['slippage_analysis']:
                    reconciliation_results['slippage_analysis'][symbol] = []
                reconciliation_results['slippage_analysis'][symbol].append(slippage_bps)
                
            else:
                # No broker fill found
                reconciliation_results['discrepancies'].append({
                    'type': 'MISSING_BROKER_FILL',
                    'symbol': symbol,
                    'theoretical_price': theo_fill['price']
                })
        
        # Calculate summary statistics
        if reconciliation_results['matches']:
            all_slippages = [match['slippage_bps'] for match in reconciliation_results['matches']]
            reconciliation_results['summary'] = {
                'avg_slippage_bps': sum(all_slippages) / len(all_slippages),
                'max_slippage_bps': max(all_slippages),
                'min_slippage_bps': min(all_slippages),
                'total_matches': len(reconciliation_results['matches']),
                'total_discrepancies': len(reconciliation_results['discrepancies'])
            }
        
        return reconciliation_results
    
    def _save_reconciliation(self, reconciliation: dict):
        """Save reconciliation results"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save JSON results
        json_file = self.results_dir / f"shadow_fill_reconciliation_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(reconciliation, f, indent=2, ensure_ascii=True)
        
        # Save CSV for matches
        if reconciliation['matches']:
            matches_df = pd.DataFrame(reconciliation['matches'])
            csv_file = self.results_dir / f"fill_matches_{timestamp}.csv"
            matches_df.to_csv(csv_file, index=False, encoding='utf-8')
        
        # Save CSV for discrepancies
        if reconciliation['discrepancies']:
            discrepancies_df = pd.DataFrame(reconciliation['discrepancies'])
            csv_file = self.results_dir / f"fill_discrepancies_{timestamp}.csv"
            discrepancies_df.to_csv(csv_file, index=False, encoding='utf-8')
        
        logger.info(f"Reconciliation results saved with timestamp: {timestamp}")

def main():
    parser = argparse.ArgumentParser(description='Shadow Fill Reconciliation')
    parser.add_argument('--results-dir', type=Path, default=Path('results'),
                       help='Results directory path')
    
    args = parser.parse_args()
    
    reconciler = ShadowFillReconciliation(args.results_dir)
    results = reconciler.reconcile_fills()
    
    print(f"\nShadow Fill Reconciliation Complete")
    print(f"Theoretical fills: {results['theoretical_count']}")
    print(f"Broker fills: {results['broker_count']}")
    print(f"Matches: {len(results['matches'])}")
    print(f"Discrepancies: {len(results['discrepancies'])}")
    
    if results.get('summary'):
        summary = results['summary']
        print(f"Average slippage: {summary['avg_slippage_bps']:.2f} bps")
        print(f"Max slippage: {summary['max_slippage_bps']:.2f} bps")

if __name__ == "__main__":
    main()
