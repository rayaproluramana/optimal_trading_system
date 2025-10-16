#!/usr/bin/env python3
"""
Symbol Validation and Universe Management Script
Validates symbols for data availability over the last two years and adds valid ones to the universe
"""

import os
import sys
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
import logging
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

class SymbolValidator:
    """
    Validates symbols for data availability and manages universe updates
    """
    
    def __init__(self):
        self.universe_file = "configs/universe_nse_100.txt"
        self.sector_map_file = "configs/sector_map.csv"
        # Use timezone-aware datetime
        from datetime import timezone
        self.two_years_ago = datetime.now(timezone.utc) - timedelta(days=730)
        self.min_data_points = 400  # Minimum data points for 2 years (accounting for weekends/holidays)
        
    def validate_symbol(self, symbol: str) -> dict:
        """
        Validate a single symbol for data availability
        
        Args:
            symbol: Stock symbol to validate
            
        Returns:
            Dict with validation results
        """
        try:
            # Add .NS suffix if not present
            if not symbol.endswith('.NS'):
                symbol_with_suffix = f"{symbol}.NS"
            else:
                symbol_with_suffix = symbol
                symbol = symbol.replace('.NS', '')
            
            logger.info(f"Validating symbol: {symbol_with_suffix}")
            
            # Download data for the last 2 years
            ticker = yf.Ticker(symbol_with_suffix)
            from datetime import timezone
            end_date = datetime.now(timezone.utc)
            hist = ticker.history(start=self.two_years_ago, end=end_date)
            
            if hist.empty:
                return {
                    "symbol": symbol,
                    "symbol_with_suffix": symbol_with_suffix,
                    "valid": False,
                    "reason": "No data available",
                    "data_points": 0,
                    "start_date": None,
                    "end_date": None
                }
            
            # Check data quality
            data_points = len(hist)
            start_date = hist.index.min().strftime('%Y-%m-%d')
            end_date = hist.index.max().strftime('%Y-%m-%d')
            
            # Check for sufficient data
            if data_points < self.min_data_points:
                return {
                    "symbol": symbol,
                    "symbol_with_suffix": symbol_with_suffix,
                    "valid": False,
                    "reason": f"Insufficient data points: {data_points} < {self.min_data_points}",
                    "data_points": data_points,
                    "start_date": start_date,
                    "end_date": end_date
                }
            
            # Check for recent data (within last 30 days)
            last_date = hist.index.max()
            from datetime import timezone
            days_since_last = (datetime.now(timezone.utc) - last_date).days
            
            if days_since_last > 30:
                return {
                    "symbol": symbol,
                    "symbol_with_suffix": symbol_with_suffix,
                    "valid": False,
                    "reason": f"Stale data: last update {days_since_last} days ago",
                    "data_points": data_points,
                    "start_date": start_date,
                    "end_date": end_date
                }
            
            # Check for missing values
            missing_pct = hist['Close'].isna().sum() / len(hist) * 100
            if missing_pct > 5:  # More than 5% missing data
                return {
                    "symbol": symbol,
                    "symbol_with_suffix": symbol_with_suffix,
                    "valid": False,
                    "reason": f"Too many missing values: {missing_pct:.1f}%",
                    "data_points": data_points,
                    "start_date": start_date,
                    "end_date": end_date
                }
            
            # Symbol is valid
            return {
                "symbol": symbol,
                "symbol_with_suffix": symbol_with_suffix,
                "valid": True,
                "reason": "Valid data available",
                "data_points": data_points,
                "start_date": start_date,
                "end_date": end_date,
                "missing_pct": missing_pct,
                "days_since_last": days_since_last
            }
            
        except Exception as e:
            return {
                "symbol": symbol,
                "symbol_with_suffix": symbol_with_suffix if 'symbol_with_suffix' in locals() else f"{symbol}.NS",
                "valid": False,
                "reason": f"Error: {str(e)}",
                "data_points": 0,
                "start_date": None,
                "end_date": None
            }
    
    def validate_symbols(self, symbols: list) -> dict:
        """
        Validate multiple symbols
        
        Args:
            symbols: List of symbols to validate
            
        Returns:
            Dict with validation results for all symbols
        """
        results = {
            "valid_symbols": [],
            "invalid_symbols": [],
            "validation_details": {}
        }
        
        logger.info(f"Validating {len(symbols)} symbols...")
        
        for symbol in symbols:
            result = self.validate_symbol(symbol)
            results["validation_details"][symbol] = result
            
            if result["valid"]:
                results["valid_symbols"].append(result["symbol_with_suffix"])
                logger.info(f"[VALID] {symbol}: Valid ({result['data_points']} data points)")
            else:
                results["invalid_symbols"].append(symbol)
                logger.warning(f"[INVALID] {symbol}: {result['reason']}")
        
        logger.info(f"Validation complete: {len(results['valid_symbols'])} valid, {len(results['invalid_symbols'])} invalid")
        return results
    
    def load_current_universe(self) -> list:
        """Load current universe symbols"""
        try:
            with open(self.universe_file, 'r') as f:
                symbols = [line.strip() for line in f.readlines() if line.strip()]
            logger.info(f"Loaded {len(symbols)} symbols from current universe")
            return symbols
        except Exception as e:
            logger.error(f"Failed to load current universe: {e}")
            return []
    
    def update_universe(self, valid_symbols: list) -> bool:
        """
        Update universe file with valid symbols
        
        Args:
            valid_symbols: List of valid symbols to add
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Load current universe
            current_symbols = self.load_current_universe()
            
            # Add new symbols (avoid duplicates)
            all_symbols = list(set(current_symbols + valid_symbols))
            all_symbols.sort()  # Sort alphabetically
            
            # Write updated universe
            with open(self.universe_file, 'w') as f:
                for symbol in all_symbols:
                    f.write(f"{symbol}\n")
            
            logger.info(f"Updated universe with {len(all_symbols)} symbols")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update universe: {e}")
            return False
    
    def update_sector_map(self, symbol_sector_mapping: dict) -> bool:
        """
        Update sector mapping file
        
        Args:
            symbol_sector_mapping: Dict mapping symbols to sectors
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Load current sector map
            if os.path.exists(self.sector_map_file):
                current_df = pd.read_csv(self.sector_map_file)
            else:
                current_df = pd.DataFrame(columns=['symbol', 'sector'])
            
            # Add new mappings
            new_mappings = []
            for symbol, sector in symbol_sector_mapping.items():
                # Remove .NS suffix for sector mapping
                clean_symbol = symbol.replace('.NS', '')
                new_mappings.append({'symbol': clean_symbol, 'sector': sector})
            
            # Combine with existing mappings
            new_df = pd.DataFrame(new_mappings)
            combined_df = pd.concat([current_df, new_df], ignore_index=True)
            
            # Remove duplicates
            combined_df = combined_df.drop_duplicates(subset=['symbol'], keep='last')
            combined_df = combined_df.sort_values('symbol')
            
            # Write updated sector map
            combined_df.to_csv(self.sector_map_file, index=False)
            
            logger.info(f"Updated sector map with {len(new_mappings)} new mappings")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update sector map: {e}")
            return False

def main():
    """Main function to validate and add symbols"""
    
    # Define the symbols to validate (from your example)
    symbols_to_validate = [
        "INFY", "RELIANCE", "TCS", "HDFCBANK", 
        "BHARTIARTL", "MARUTI", "SUNPHARMA", "ASIANPAINT"
    ]
    
    # Define sector mappings
    sector_mappings = {
        "INFY.NS": "IT",
        "RELIANCE.NS": "Energy", 
        "TCS.NS": "IT",
        "HDFCBANK.NS": "Financial Services",
        "BHARTIARTL.NS": "Telecom",
        "MARUTI.NS": "Auto",
        "SUNPHARMA.NS": "Healthcare",
        "ASIANPAINT.NS": "FMCG"
    }
    
    # Initialize validator
    validator = SymbolValidator()
    
    # Validate symbols
    logger.info("Starting symbol validation...")
    results = validator.validate_symbols(symbols_to_validate)
    
    # Print validation summary
    print("\n" + "="*60)
    print("SYMBOL VALIDATION SUMMARY")
    print("="*60)
    
    print(f"\n[VALID] SYMBOLS ({len(results['valid_symbols'])}):")
    for symbol in results['valid_symbols']:
        details = results['validation_details'][symbol.replace('.NS', '')]
        print(f"  {symbol}: {details['data_points']} data points, {details['start_date']} to {details['end_date']}")
    
    print(f"\n[INVALID] SYMBOLS ({len(results['invalid_symbols'])}):")
    for symbol in results['invalid_symbols']:
        details = results['validation_details'][symbol]
        print(f"  {symbol}: {details['reason']}")
    
    # Update universe with valid symbols
    if results['valid_symbols']:
        logger.info("Updating universe with valid symbols...")
        success = validator.update_universe(results['valid_symbols'])
        
        if success:
            print(f"\n[SUCCESS] Universe updated successfully with {len(results['valid_symbols'])} valid symbols")
        else:
            print("\n[ERROR] Failed to update universe")
    
    # Update sector mappings for valid symbols
    valid_sector_mappings = {symbol: sector for symbol, sector in sector_mappings.items() 
                           if symbol in results['valid_symbols']}
    
    if valid_sector_mappings:
        logger.info("Updating sector mappings...")
        success = validator.update_sector_map(valid_sector_mappings)
        
        if success:
            print(f"[SUCCESS] Sector mappings updated successfully")
        else:
            print("[ERROR] Failed to update sector mappings")
    
    # Show final universe
    print("\n" + "="*60)
    print("FINAL UNIVERSE")
    print("="*60)
    
    final_universe = validator.load_current_universe()
    print(f"\nTotal symbols in universe: {len(final_universe)}")
    for symbol in sorted(final_universe):
        print(f"  {symbol}")
    
    print("\n" + "="*60)
    print("VALIDATION COMPLETE")
    print("="*60)

if __name__ == "__main__":
    main()
