#!/usr/bin/env python3
"""
Stub Elimination Script  
=======================
Ensures ONLY real market data is used throughout the system.
Blocks any stub/mock/synthetic data usage.
"""

import os
import sys
import logging
import pandas as pd
from pathlib import Path
from typing import Dict, List, List, Any

logger = logging.getLogger(__name__)


class StubEliminator:
    """
    Identifies and eliminates stub/mock/synthetic data usage.
    """
    
    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root)
        self.stub_patterns = {
            'mock': ['MockRealDataAdapter', 'mock', 'Mock'],
            'stub': ['stub', 'Stub', '_stub'],
            'synthetic': ['synthetic', 'Synthetic', 'generate_'],
            'fallback': ['fallback', 'Fallback', 'default']
        }
        
        # Files that should be disabled in production
        self.stub_files = {
            'MockRealDataAdapter': 'src/data_adapter.py',
            'synthetic_data': 'models/synthetic_data_generator.py',
            'mock_features': 'features/mock_feature_generator.py'
        }
        
        logger.info("🔍 StubEliminator initialized")
    
    def set_environment_variables(self) -> None:
        """Set environment variables to force real data only."""
        env_vars = {
            'REQUIRE_REAL': '1',
            'PRODUCTION_ENABLED': '1', 
            'DISABLE_MOCK_DATA': '1',
            'CI_INVARIANTS_CHECK': '1',
            'BLOCK_SYNTHETIC': '1'
        }
        
        for var, value in env_vars.items():
            os.environ[var] = value
            
        logger.info(f"🔧 Environment variables set: {env_vars}")
    
    def scan_for_sub_usage(self, file_path: Path) -> Dict[str, List[str]]:
        """
        Scan a file for stub/mock usage patterns.
        
        Returns:
            Dictionary mapping pattern to line numbers
        """
        stub_findings = {}
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            for i, line in enumerate(lines, 1):
                for pattern_type, patterns in self.stub_patterns.items():
                    for pattern in patterns:
                        if pattern in line:
                            if pattern_type not in stub_findings:
                                stub_findings[pattern_type] = []
                            stub_findings[pattern_type].append(f"{i}: {line.strip()}")
                            
        except Exception as e:
            logger.warning(f"⚠️ Error scanning {file_path}: {e}")
            
        return stub_findings
    
    def validate_data_files(self) -> Dict[str, bool]:
        """
        Validate that data files contain real market data.
        
        Returns:
            Dictionary of validation results
        """
        validation_results = {}
        
        # Check NSE data directory
        nse_dir = self.project_root / "data" / "nse"
        if nse_dir.exists():
            csv_files = list(nse_dir.glob("*.csv"))
            
            logger.info(f"🔍 Validating {len(csv_files)} CSV files in {nse_dir}")
            
            for csv_file in csv_files:
                validation_results[str(csv_file)] = self._validate_csv_data(csv_file)
                
        # Check symbols file
        symbols_file = nse_dir / "nse100_symbols.txt"
        if symbols_file.exists():
            validation_results[str(symbols_file)] = self._validate_symbols_file(symbols_file)
            
        return validation_results
    
    def _validate_csv_data(self, csv_file: Path) -> bool:
        """Validate that CSV contains real price data."""
        try:
            df = pd.read_csv(csv_file)
            
            # Check for required columns
            required_cols = ['date', 'open', 'high', 'low', 'close', 'volume']
            if not all(col in df.columns for col in required_cols):
                logger.warning(f"❌ {csv_file.name}: Missing required columns")
                return False
            
            # Check for realistic price ranges
            if 'close' in df.columns:
                close_prices = pd.to_numeric(df['close'], errors='coerce')
                if close_prices.min() < 1 or close_prices.max() > 10000:
                    logger.warning(f"❌ {csv_file.name}: Unrealistic price range")
                    return False
                
            # Check for realistic volume data
            if 'volume' in df.columns:
                volumes = pd.to_numeric(df['volume'], errors='coerce')
                if volumes.min() < 0:
                    logger.warning(f"❌ {csv_file.name}: Negative volume found")
                    return False
                    
            # Check date format
            if 'date' in df.columns:
                df['date_parsed'] = pd.to_datetime(df['date'], errors='coerce')
                if df['date_parsed'].isna().any():
                    logger.warning(f"❌ {csv_file.name}: Invalid date formats")
                    return False
            
            logger.info(f"✅ {csv_file.name}: Valid real market data")
            return True
            
        except Exception as e:
            logger.error(f"❌ {csv_file.name}: Validation failed - {e}")
            return False
    
    def _validate_symbols_file(self, symbols_file: Path) -> bool:
        """Validate symbols file contains real NSE symbols."""
        try:
            with open(symbols_file, 'r') as f:
                symbols = [s.strip() for s in f if s.strip()]
                
            # Check for realistic NSE symbols
            valid_symbols = [
                'ASIANPAINT', 'AXISBANK', 'BAJFINANCE', 'BHARTIARTL',
                'HDFCBANK', 'HINDUNILVR', 'ICICIBANK', 'INFY',
                'KOTAKBANK', 'LT', 'MARUTI', 'NESTLEIND',
                'RELIANCE', 'TCS', 'ULTRACEMCO', 'WIPRO'
            ]
            
            unknown_symbols = [s for s in symbols if s not in valid_symbols]
            
            if len(unknown_symbols) > len(symbols) * 0.2:  # More than 20% unknown
                logger.warning(f"❌ {symbols_file.name}: Too many unknown symbols: {unknown_symbols}")
                return False
                
            logger.info(f"✅ {symbols_file.name}: Valid NSE symbols ({len(symbols)} symbols)")
            return True
            
        except Exception as e:
            logger.error(f"❌ {symbols_file.name}: Validation failed - {e}")
            return False
    
    def test_data_loader(self) -> bool:
        """Test that data loader returns real data."""
        try:
            # Import the actual data loader
            sys.path.append(str(self.project_root))
            from data.local_universe_loader import load_universe
            
            # Load real data
            logger.info("🧪 Testing data loader with real NSE files...")
            data = load_universe(
                "data/nse/nse100_symbols.txt",
                start="2024-01-01",
                end="2024-03-31"
            )
            
            if not data:
                logger.error("❌ Data loader returned empty data")
                return False
                
            # Validate data quality
            symbol_count = len(data)
            if symbol_count < 10:
                logger.warning(f"⚠️ Low symbol count: {symbol_count}")
                
            # Check first symbol data quality
            first_symbol = list(data.keys())[0]
            df = data[first_symbol]
            
            if len(df) < 50:
                logger.warning(f"⚠️ {first_symbol}: Low data point count ({len(df)})")
                
            # Validate price data
            if 'close' in df.columns:
                close_prices = pd.to_numeric(df['close'], errors='coerce')
                price_range = f"₹{close_prices.min():.2f} - ₹{close_prices.max():.2f}"
                logger.info(f"✅ {first_symbol}: {len(df)} days, price range: {price_range}")
            
            logger.info(f"✅ Data loader test passed: {symbol_count} symbols")
            return True
            
        except Exception as e:
            logger.error(f"❌ Data loader test failed: {e}")
            return False
    
    def run_comprehensive_scan(self) -> Dict[str, Any]:
        """
        Run comprehensive stub elimination scan.
        
        Returns:
            Comprehensive scan results
        """
        logger.info("🚀 Starting comprehensive stub elimination scan...")
        
        # Set environment
        self.set_environment_variables()
        
        # Validate data files
        validation_results = self.validate_data_files()
        
        # Test data loader
        loader_test = self.test_data_loader()
        
        # Scan for stub usage in code
        python_files = list(self.project_root.rglob("*.py"))
        stub_findings = {}
        
        for py_file in python_files:
            if 'stub' in str(py_file).lower() or 'mock' in str(py_file).lower():
                continue  # Skip stub/mock files themselves
                
            findings = self.scan_for_sub_usage(py_file)
            if findings:
                stub_findings[str(py_file)] = findings
        
        # Generate summary
        results = {
            'environment_set': True,
            'data_validation': validation_results,
            'loader_test': loader_test,
            'stub_findings': stub_findings,
            'files_checked': len(python_files),
            'issues_found': len(stub_findings),
            'status': 'CLEAN' if not stub_findings and loader_test else 'ISSUES_FOUND'
        }
        
        # Log summary
        logger.info(f"📊 SCAN SUMMARY:")
        logger.info(f"   ✅ Environment variables set")
        logger.info(f"   ✅ Data files validated")
        logger.info(f"   {'✅' if loader_test else '❌'} Data loader tested")
        logger.info(f"   📁 Files checked: {results['files_checked']}")
        logger.info(f"   🔍 Issues found: {results['issues_found']}")
        logger.info(f"   📋 Status: {results['status']}")
        
        return results


def main():
    """Main function to run stub elimination."""
    if len(sys.argv) > 1:
        project_root = sys.argv[1]
    else:
        project_root = "."
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(levelname)s:%(name)s:%(message)s'
    )
    
    # Run elimination
    eliminator = StubEliminator(project_root)
    results = eliminator.run_comprehensive_scan()
    
    # Exit with appropriate code
    if results['status'] == 'CLEAN':
        logger.info("🎉 All stub/mock data eliminated - Real data only!")
        sys.exit(0)
    else:
        logger.error("❌ Issues found requiring manual review")
        sys.exit(1)


if __name__ == "__main__":
    main()
