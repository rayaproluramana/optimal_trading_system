#!/usr/bin/env python3
"""
Sector/Cap Audit Export
Daily sector_exposure_daily.csv + reasons when caps zero a name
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

class SectorCapAudit:
    def __init__(self, results_dir: Path = Path("results")):
        self.results_dir = results_dir
        
    def export_audit(self) -> dict:
        """Export sector/cap audit with daily exposure and cap reasons"""
        logger.info("Starting sector/cap audit export...")
        
        # Load current portfolio data
        portfolio_data = self._load_portfolio_data()
        
        # Calculate sector exposures
        sector_exposures = self._calculate_sector_exposures(portfolio_data)
        
        # Analyze cap violations
        cap_analysis = self._analyze_cap_violations(portfolio_data)
        
        # Generate audit report
        audit_report = {
            "timestamp": datetime.now().isoformat(),
            "sector_exposures": sector_exposures,
            "cap_analysis": cap_analysis,
            "summary": self._generate_summary(sector_exposures, cap_analysis)
        }
        
        # Save audit files
        self._save_audit_files(audit_report)
        
        return audit_report
    
    def _load_portfolio_data(self) -> pd.DataFrame:
        """Load current portfolio data"""
        try:
            # Look for attribution files
            attribution_files = list(self.results_dir.glob("attribution_*_ladder.csv"))
            if attribution_files:
                latest_attribution = max(attribution_files, key=lambda f: f.stat().st_mtime)
                df = pd.read_csv(latest_attribution, index_col=0)
                
                # Convert to portfolio format
                portfolio_data = []
                for symbol, row in df.iterrows():
                    portfolio_data.append({
                        'symbol': symbol,
                        'weight': row.get('weight', 0),
                        'sector': self._get_sector_for_symbol(symbol),
                        'market_cap': self._get_market_cap_for_symbol(symbol),
                        'adv': self._get_adv_for_symbol(symbol)
                    })
                
                return pd.DataFrame(portfolio_data)
            else:
                logger.warning("No attribution file found - creating mock portfolio data")
                return self._create_mock_portfolio_data()
                
        except Exception as e:
            logger.error(f"Error loading portfolio data: {e}")
            return self._create_mock_portfolio_data()
    
    def _get_sector_for_symbol(self, symbol: str) -> str:
        """Get sector for symbol (mock implementation)"""
        sector_mapping = {
            'RELIANCE.NS': 'Energy',
            'TCS.NS': 'Technology',
            'HDFCBANK.NS': 'Financial Services',
            'INFY.NS': 'Technology',
            'HINDUNILVR.NS': 'Consumer Goods',
            'ITC.NS': 'Consumer Goods',
            'SBIN.NS': 'Financial Services',
            'BHARTIARTL.NS': 'Telecommunications',
            'KOTAKBANK.NS': 'Financial Services',
            'LT.NS': 'Engineering'
        }
        return sector_mapping.get(symbol, 'Unknown')
    
    def _get_market_cap_for_symbol(self, symbol: str) -> float:
        """Get market cap for symbol (mock implementation)"""
        market_cap_mapping = {
            'RELIANCE.NS': 15.5e12,  # 15.5 lakh crores
            'TCS.NS': 12.8e12,
            'HDFCBANK.NS': 8.2e12,
            'INFY.NS': 6.5e12,
            'HINDUNILVR.NS': 5.2e12,
            'ITC.NS': 4.8e12,
            'SBIN.NS': 4.2e12,
            'BHARTIARTL.NS': 3.8e12,
            'KOTAKBANK.NS': 3.5e12,
            'LT.NS': 2.8e12
        }
        return market_cap_mapping.get(symbol, 1e12)  # Default 1 lakh crore
    
    def _get_adv_for_symbol(self, symbol: str) -> float:
        """Get ADV for symbol (mock implementation)"""
        adv_mapping = {
            'RELIANCE.NS': 2.5e9,  # 250 crores
            'TCS.NS': 1.8e9,
            'HDFCBANK.NS': 1.2e9,
            'INFY.NS': 1.0e9,
            'HINDUNILVR.NS': 0.8e9,
            'ITC.NS': 0.7e9,
            'SBIN.NS': 0.6e9,
            'BHARTIARTL.NS': 0.5e9,
            'KOTAKBANK.NS': 0.4e9,
            'LT.NS': 0.3e9
        }
        return adv_mapping.get(symbol, 0.2e9)  # Default 20 crores
    
    def _create_mock_portfolio_data(self) -> pd.DataFrame:
        """Create mock portfolio data for testing"""
        mock_data = [
            {'symbol': 'RELIANCE.NS', 'weight': 0.08, 'sector': 'Energy', 'market_cap': 15.5e12, 'adv': 2.5e9},
            {'symbol': 'TCS.NS', 'weight': 0.07, 'sector': 'Technology', 'market_cap': 12.8e12, 'adv': 1.8e9},
            {'symbol': 'HDFCBANK.NS', 'weight': 0.06, 'sector': 'Financial Services', 'market_cap': 8.2e12, 'adv': 1.2e9},
            {'symbol': 'INFY.NS', 'weight': 0.05, 'sector': 'Technology', 'market_cap': 6.5e12, 'adv': 1.0e9},
            {'symbol': 'HINDUNILVR.NS', 'weight': 0.04, 'sector': 'Consumer Goods', 'market_cap': 5.2e12, 'adv': 0.8e9}
        ]
        return pd.DataFrame(mock_data)
    
    def _calculate_sector_exposures(self, portfolio_data: pd.DataFrame) -> dict:
        """Calculate sector exposures"""
        sector_exposures = portfolio_data.groupby('sector')['weight'].sum().to_dict()
        
        # Add sector caps and violations
        sector_caps = {
            'Energy': 0.15,
            'Technology': 0.25,
            'Financial Services': 0.30,
            'Consumer Goods': 0.20,
            'Telecommunications': 0.15,
            'Engineering': 0.15
        }
        
        sector_analysis = {}
        for sector, exposure in sector_exposures.items():
            cap = sector_caps.get(sector, 0.20)  # Default 20% cap
            sector_analysis[sector] = {
                'exposure': exposure,
                'cap': cap,
                'utilization_pct': (exposure / cap) * 100,
                'within_cap': exposure <= cap,
                'excess': max(0, exposure - cap)
            }
        
        return sector_analysis
    
    def _analyze_cap_violations(self, portfolio_data: pd.DataFrame) -> dict:
        """Analyze cap violations and reasons"""
        cap_analysis = {
            'name_caps': {},
            'sector_caps': {},
            'adv_caps': {},
            'violations': []
        }
        
        # Name cap analysis (10% max per name)
        name_cap = 0.10
        for _, row in portfolio_data.iterrows():
            symbol = row['symbol']
            weight = row['weight']
            
            cap_analysis['name_caps'][symbol] = {
                'weight': weight,
                'cap': name_cap,
                'within_cap': weight <= name_cap,
                'excess': max(0, weight - name_cap)
            }
            
            if weight > name_cap:
                cap_analysis['violations'].append({
                    'type': 'NAME_CAP',
                    'symbol': symbol,
                    'weight': weight,
                    'cap': name_cap,
                    'excess': weight - name_cap,
                    'reason': f'Name weight {weight:.1%} exceeds {name_cap:.1%} cap'
                })
        
        # ADV cap analysis (mock implementation)
        adv_cap_pct = 0.20  # 20% of ADV
        for _, row in portfolio_data.iterrows():
            symbol = row['symbol']
            adv = row['adv']
            weight = row['weight']
            
            # Mock notional calculation
            portfolio_value = 1e9  # Mock 1000 crores portfolio
            notional = weight * portfolio_value
            adv_cap = adv * adv_cap_pct
            
            cap_analysis['adv_caps'][symbol] = {
                'notional': notional,
                'adv_cap': adv_cap,
                'within_cap': notional <= adv_cap,
                'utilization_pct': (notional / adv_cap) * 100
            }
            
            if notional > adv_cap:
                cap_analysis['violations'].append({
                    'type': 'ADV_CAP',
                    'symbol': symbol,
                    'notional': notional,
                    'adv_cap': adv_cap,
                    'excess': notional - adv_cap,
                    'reason': f'Notional {notional/1e7:.1f}Cr exceeds ADV cap {adv_cap/1e7:.1f}Cr'
                })
        
        return cap_analysis
    
    def _generate_summary(self, sector_exposures: dict, cap_analysis: dict) -> dict:
        """Generate audit summary"""
        total_violations = len(cap_analysis['violations'])
        
        # Count sector cap violations
        sector_violations = sum(1 for sector_data in sector_exposures.values() 
                              if not sector_data['within_cap'])
        
        # Count name cap violations
        name_violations = sum(1 for name_data in cap_analysis['name_caps'].values() 
                             if not name_data['within_cap'])
        
        # Count ADV cap violations
        adv_violations = sum(1 for adv_data in cap_analysis['adv_caps'].values() 
                           if not adv_data['within_cap'])
        
        return {
            'total_violations': total_violations,
            'sector_violations': sector_violations,
            'name_violations': name_violations,
            'adv_violations': adv_violations,
            'overall_status': 'PASS' if total_violations == 0 else 'FAIL',
            'max_sector_exposure': max(sector_data['exposure'] for sector_data in sector_exposures.values()),
            'max_name_exposure': max(name_data['weight'] for name_data in cap_analysis['name_caps'].values())
        }
    
    def _save_audit_files(self, audit_report: dict):
        """Save audit files"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save sector exposure daily CSV
        sector_exposures = audit_report['sector_exposures']
        sector_df = pd.DataFrame([
            {
                'sector': sector,
                'exposure': data['exposure'],
                'cap': data['cap'],
                'utilization_pct': data['utilization_pct'],
                'within_cap': data['within_cap'],
                'excess': data['excess']
            }
            for sector, data in sector_exposures.items()
        ])
        
        sector_file = self.results_dir / f"sector_exposure_daily_{timestamp}.csv"
        sector_df.to_csv(sector_file, index=False, encoding='utf-8')
        
        # Save cap violations CSV
        violations = audit_report['cap_analysis']['violations']
        if violations:
            violations_df = pd.DataFrame(violations)
            violations_file = self.results_dir / f"cap_violations_{timestamp}.csv"
            violations_df.to_csv(violations_file, index=False, encoding='utf-8')
        
        # Save JSON audit report
        json_file = self.results_dir / f"sector_cap_audit_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(audit_report, f, indent=2, ensure_ascii=True)
        
        logger.info(f"Sector/Cap audit files saved with timestamp: {timestamp}")

def main():
    parser = argparse.ArgumentParser(description='Sector/Cap Audit Export')
    parser.add_argument('--results-dir', type=Path, default=Path('results'),
                       help='Results directory path')
    
    args = parser.parse_args()
    
    auditor = SectorCapAudit(args.results_dir)
    results = auditor.export_audit()
    
    summary = results['summary']
    print(f"\nSector/Cap Audit Complete")
    print(f"Overall Status: {summary['overall_status']}")
    print(f"Total Violations: {summary['total_violations']}")
    print(f"Sector Violations: {summary['sector_violations']}")
    print(f"Name Violations: {summary['name_violations']}")
    print(f"ADV Violations: {summary['adv_violations']}")
    print(f"Max Sector Exposure: {summary['max_sector_exposure']:.1%}")
    print(f"Max Name Exposure: {summary['max_name_exposure']:.1%}")

if __name__ == "__main__":
    main()
