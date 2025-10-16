#!/usr/bin/env python3
"""
Comprehensive NSE Symbol Universe Builder
=========================================

This script downloads and validates all NSE symbols, categorizes them by sectors,
and builds a comprehensive universe for backtesting with proper data validation.
"""

import os
import sys
import pandas as pd
import yfinance as yf
import requests
from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
import time
from typing import Dict, List, Optional, Tuple
import concurrent.futures
from dataclasses import dataclass

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

@dataclass
class SymbolInfo:
    """Information about a symbol."""
    symbol: str
    company_name: str
    sector: str
    market_cap: Optional[float] = None
    is_valid: bool = False
    data_points: int = 0
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    last_price: Optional[float] = None

class NSEUniverseBuilder:
    """
    Builds comprehensive NSE universe with sector categorization
    """
    
    def __init__(self):
        self.universe_file = "configs/universe_nse_100.txt"
        self.sector_map_file = "configs/sector_map.csv"
        self.two_years_ago = datetime.now(timezone.utc) - timedelta(days=730)
        self.min_data_points = 400  # Minimum data points for 2 years
        self.max_workers = 10  # Concurrent validation workers
        
        # NSE sector mappings (comprehensive list)
        self.sector_mappings = {
            # Banking & Financial Services
            "Banking": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "BANDHANBNK", "FEDERALBNK", "IDFCFIRSTB", "RBLBANK"],
            "Financial Services": ["HDFCAMC", "ICICIGI", "BAJFINANCE", "BAJAJFINSV", "CHOLAFIN", "LICHSGFIN", "MFSL", "MOTILALOFS", "PFC", "RECLTD"],
            
            # Technology
            "IT": ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM", "LTTS", "MINDTREE", "MPHASIS", "PERSISTENT", "COFORGE"],
            
            # Energy & Utilities
            "Energy": ["RELIANCE", "ONGC", "GAIL", "BPCL", "HPCL", "IOC", "PETRONET", "ADANIGREEN", "TATAPOWER", "NTPC"],
            "Utilities": ["NTPC", "POWERGRID", "TATAPOWER", "ADANIPOWER", "CESC", "TORNTPOWER", "ADANITRANS", "SUZLON"],
            
            # Healthcare & Pharma
            "Healthcare": ["SUNPHARMA", "DRREDDY", "CIPLA", "BIOCON", "DIVISLAB", "LUPIN", "AUROPHARMA", "GLENMARK", "CADILAHC", "TORNTPHARM"],
            "Pharma": ["SUNPHARMA", "DRREDDY", "CIPLA", "BIOCON", "DIVISLAB", "LUPIN", "AUROPHARMA", "GLENMARK", "CADILAHC", "TORNTPHARM"],
            
            # Consumer Goods
            "FMCG": ["HINDUNILVR", "ITC", "NESTLEIND", "BRITANNIA", "DABUR", "GODREJCP", "MARICO", "COLPAL", "PGHH", "UBL"],
            "Consumer Durables": ["TITAN", "VOLTAS", "WHIRLPOOL", "BLUEDART", "CROMPTON", "ORIENTELEC", "VGUARD", "AMBER"],
            
            # Auto & Transportation
            "Auto": ["MARUTI", "TATAMOTORS", "BAJAJ-AUTO", "HEROMOTOCO", "EICHERMOT", "MOTHERSON", "BOSCHLTD", "MRF", "APOLLOTYRE", "CEAT"],
            "Transportation": ["IRCTC", "CONCOR", "BLUEDART", "SPANDANA", "MAHLOG", "SNOWMAN"],
            
            # Telecom & Media
            "Telecom": ["BHARTIARTL", "RCOM", "TATACOMM", "RAILTEL"],
            "Media": ["ZEEL", "NETWORK18", "TV18BRDCST", "SUNTV", "DISHTV"],
            
            # Metals & Mining
            "Metals": ["TATASTEEL", "JSWSTEEL", "SAIL", "HINDALCO", "VEDL", "JINDALSTEL", "NMDC", "COALINDIA", "MOIL"],
            "Mining": ["COALINDIA", "NMDC", "MOIL", "HINDZINC", "WELCORP"],
            
            # Infrastructure & Construction
            "Infrastructure": ["LT", "ADANIPORTS", "IRCON", "NBCC", "HUDCO", "RVNL", "IRFC", "SJVN"],
            "Construction": ["LT", "NBCC", "HUDCO", "IRCON", "RVNL", "IRFC"],
            
            # Real Estate
            "Real Estate": ["DLF", "GODREJPROP", "BRIGADE", "MAHLIFE", "SOBHA", "PURAVANKARA", "PRESTIGE", "SUNTECK"],
            
            # Chemicals & Fertilizers
            "Chemicals": ["UPL", "RALLIS", "DEEPAKFERT", "CHAMBLFERT", "GSFC", "GNFC", "FACT", "RCF"],
            "Fertilizers": ["UPL", "RALLIS", "DEEPAKFERT", "CHAMBLFERT", "GSFC", "GNFC", "FACT", "RCF"],
            
            # Textiles & Apparel
            "Textiles": ["WELSPUNIND", "ARVIND", "TRIDENT", "KPRMILL", "VARDHMAN", "GRASIM", "RAYMOND", "BOMDYEING"],
            "Apparel": ["TRENT", "SHOPERSTOP", "ADITYABIRLA", "V-MART", "FABINDIA"],
            
            # Others
            "Others": ["INDIGO", "SIEMENS", "ABB", "SCHNEIDER", "CROMPTON", "HAVELLS", "BAJAJHLDNG", "PIDILITIND", "PAGEIND", "RELAXO"]
        }
        
        # Reverse mapping: symbol -> sector
        self.symbol_to_sector = {}
        for sector, symbols in self.sector_mappings.items():
            for symbol in symbols:
                self.symbol_to_sector[symbol] = sector
    
    def get_nse_symbols(self) -> List[str]:
        """
        Get comprehensive list of NSE symbols from various sources
        """
        symbols = set()
        
        # Method 1: From NSE website (if available)
        try:
            nse_symbols = self._fetch_nse_symbols()
            symbols.update(nse_symbols)
            logger.info(f"Fetched {len(nse_symbols)} symbols from NSE")
        except Exception as e:
            logger.warning(f"Failed to fetch NSE symbols: {e}")
        
        # Method 2: Add known major NSE symbols
        major_symbols = [
            # Large Cap
            "RELIANCE", "TCS", "HDFCBANK", "INFY", "HINDUNILVR", "ICICIBANK", "KOTAKBANK", "ITC", "SBIN", "BHARTIARTL",
            "LT", "ASIANPAINT", "MARUTI", "AXISBANK", "SUNPHARMA", "TITAN", "NESTLEIND", "ULTRACEMCO", "WIPRO", "POWERGRID",
            "NTPC", "ONGC", "COALINDIA", "TATAMOTORS", "BAJFINANCE", "HCLTECH", "DRREDDY", "CIPLA", "BRITANNIA", "TECHM",
            
            # Mid Cap
            "ADANIPORTS", "ADANIGREEN", "ADANITRANS", "ADANIPOWER", "APOLLOHOSP", "BAJAJHLDNG", "BAJAJFINSV", "DIVISLAB",
            "EICHERMOT", "GRASIM", "HDFCAMC", "HDFCLIFE", "HEROMOTOCO", "HINDALCO", "ICICIGI", "INDUSINDBK", "JSWSTEEL",
            "LUPIN", "M&M", "MARICO", "NMDC", "PIDILITIND", "PAGEIND", "RELAXO", "SHREECEM", "TATASTEEL", "TITAN",
            
            # Small Cap
            "ABB", "ACC", "AMBUJACEM", "AUROPHARMA", "BANDHANBNK", "BERGEPAINT", "BIOCON", "BOSCHLTD", "CADILAHC",
            "CHOLAFIN", "COLPAL", "CONCOR", "CROMPTON", "DABUR", "DEEPAKFERT", "DLF", "FEDERALBNK", "GAIL", "GODREJCP",
            "GODREJPROP", "HAVELLS", "HDFC", "HINDZINC", "IDFCFIRSTB", "IGL", "INDIGO", "IRCTC", "JINDALSTEL", "LICHSGFIN",
            "MFSL", "MINDTREE", "MOTHERSON", "MRF", "MPHASIS", "MOTILALOFS", "NESTLEIND", "ORIENTELEC", "PERSISTENT",
            "PETRONET", "PFC", "PGHH", "POWERGRID", "RALLIS", "RBLBANK", "RECLTD", "SAIL", "SCHNEIDER", "SIEMENS",
            "SNOWMAN", "SPANDANA", "SUZLON", "TATACOMM", "TATACONSUM", "TATAPOWER", "TORNTPHARM", "TORNTPOWER",
            "TV18BRDCST", "UBL", "UPL", "VARDHMAN", "VGUARD", "VOLTAS", "WELSPUNIND", "WHIRLPOOL", "ZEEL"
        ]
        
        symbols.update(major_symbols)
        logger.info(f"Added {len(major_symbols)} major symbols")
        
        # Method 3: Add sector-specific symbols
        for sector_symbols in self.sector_mappings.values():
            symbols.update(sector_symbols)
        
        # Convert to list and sort
        symbol_list = sorted(list(symbols))
        logger.info(f"Total unique symbols collected: {len(symbol_list)}")
        
        return symbol_list
    
    def _fetch_nse_symbols(self) -> List[str]:
        """
        Fetch symbols from NSE website (placeholder implementation)
        """
        # This would typically fetch from NSE API or website
        # For now, return empty list as we're using predefined symbols
        return []
    
    def validate_symbol_batch(self, symbols: List[str]) -> List[SymbolInfo]:
        """
        Validate a batch of symbols concurrently
        """
        symbol_infos = []
        
        def validate_single(symbol: str) -> SymbolInfo:
            """Validate a single symbol"""
            try:
                # Add .NS suffix if not present
                if not symbol.endswith('.NS'):
                    symbol_with_suffix = f"{symbol}.NS"
                else:
                    symbol_with_suffix = symbol
                    symbol = symbol.replace('.NS', '')
                
                # Download data for the last 2 years
                ticker = yf.Ticker(symbol_with_suffix)
                hist = ticker.history(start=self.two_years_ago, end=datetime.now(timezone.utc))
                
                if hist.empty:
                    return SymbolInfo(
                        symbol=symbol,
                        company_name=symbol,
                        sector=self.symbol_to_sector.get(symbol, "Others"),
                        is_valid=False
                    )
                
                # Check data quality
                data_points = len(hist)
                start_date = hist.index.min().strftime('%Y-%m-%d')
                end_date = hist.index.max().strftime('%Y-%m-%d')
                last_price = hist['Close'].iloc[-1] if not hist.empty else None
                
                # Check for sufficient data
                if data_points < self.min_data_points:
                    return SymbolInfo(
                        symbol=symbol,
                        company_name=symbol,
                        sector=self.symbol_to_sector.get(symbol, "Others"),
                        is_valid=False,
                        data_points=data_points,
                        start_date=start_date,
                        end_date=end_date,
                        last_price=last_price
                    )
                
                # Check for recent data (within last 30 days)
                last_date = hist.index.max()
                days_since_last = (datetime.now(timezone.utc) - last_date).days
                
                if days_since_last > 30:
                    return SymbolInfo(
                        symbol=symbol,
                        company_name=symbol,
                        sector=self.symbol_to_sector.get(symbol, "Others"),
                        is_valid=False,
                        data_points=data_points,
                        start_date=start_date,
                        end_date=end_date,
                        last_price=last_price
                    )
                
                # Check for missing values
                missing_pct = hist['Close'].isna().sum() / len(hist) * 100
                if missing_pct > 5:  # More than 5% missing data
                    return SymbolInfo(
                        symbol=symbol,
                        company_name=symbol,
                        sector=self.symbol_to_sector.get(symbol, "Others"),
                        is_valid=False,
                        data_points=data_points,
                        start_date=start_date,
                        end_date=end_date,
                        last_price=last_price
                    )
                
                # Symbol is valid
                return SymbolInfo(
                    symbol=symbol,
                    company_name=symbol,
                    sector=self.symbol_to_sector.get(symbol, "Others"),
                    is_valid=True,
                    data_points=data_points,
                    start_date=start_date,
                    end_date=end_date,
                    last_price=last_price
                )
                
            except Exception as e:
                logger.debug(f"Error validating {symbol}: {e}")
                return SymbolInfo(
                    symbol=symbol,
                    company_name=symbol,
                    sector=self.symbol_to_sector.get(symbol, "Others"),
                    is_valid=False
                )
        
        # Validate symbols concurrently
        logger.info(f"Validating {len(symbols)} symbols with {self.max_workers} workers...")
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = [executor.submit(validate_single, symbol) for symbol in symbols]
            
            for i, future in enumerate(concurrent.futures.as_completed(futures)):
                try:
                    symbol_info = future.result()
                    symbol_infos.append(symbol_info)
                    
                    if (i + 1) % 50 == 0:
                        logger.info(f"Validated {i + 1}/{len(symbols)} symbols...")
                        
                except Exception as e:
                    logger.error(f"Error in validation: {e}")
        
        logger.info(f"Validation complete: {len(symbol_infos)} symbols processed")
        return symbol_infos
    
    def build_universe(self) -> Tuple[List[str], Dict[str, str]]:
        """
        Build comprehensive universe with sector categorization
        """
        logger.info("Building comprehensive NSE universe...")
        
        # Get all symbols
        all_symbols = self.get_nse_symbols()
        
        # Validate symbols in batches
        batch_size = 100
        all_valid_symbols = []
        all_sector_mappings = {}
        
        for i in range(0, len(all_symbols), batch_size):
            batch = all_symbols[i:i + batch_size]
            logger.info(f"Processing batch {i//batch_size + 1}/{(len(all_symbols) + batch_size - 1)//batch_size}")
            
            symbol_infos = self.validate_symbol_batch(batch)
            
            # Collect valid symbols
            for info in symbol_infos:
                if info.is_valid:
                    all_valid_symbols.append(f"{info.symbol}.NS")
                    all_sector_mappings[f"{info.symbol}.NS"] = info.sector
            
            # Small delay to avoid rate limiting
            time.sleep(1)
        
        logger.info(f"Universe built: {len(all_valid_symbols)} valid symbols")
        return all_valid_symbols, all_sector_mappings
    
    def save_universe(self, symbols: List[str], sector_mappings: Dict[str, str]) -> bool:
        """
        Save universe and sector mappings to files
        """
        try:
            # Save universe
            with open(self.universe_file, 'w') as f:
                for symbol in sorted(symbols):
                    f.write(f"{symbol}\n")
            
            # Save sector mappings
            sector_df = pd.DataFrame([
                {"symbol": symbol.replace('.NS', ''), "sector": sector}
                for symbol, sector in sector_mappings.items()
            ])
            sector_df = sector_df.sort_values('symbol')
            sector_df.to_csv(self.sector_map_file, index=False)
            
            logger.info(f"Saved {len(symbols)} symbols to {self.universe_file}")
            logger.info(f"Saved {len(sector_mappings)} sector mappings to {self.sector_map_file}")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to save universe: {e}")
            return False

def main():
    """Main function to build comprehensive NSE universe"""
    
    logger.info("Starting comprehensive NSE universe build...")
    
    # Initialize builder
    builder = NSEUniverseBuilder()
    
    # Build universe
    symbols, sector_mappings = builder.build_universe()
    
    # Save universe
    success = builder.save_universe(symbols, sector_mappings)
    
    if success:
        print("\n" + "="*80)
        print("NSE UNIVERSE BUILD COMPLETE")
        print("="*80)
        print(f"✅ Total valid symbols: {len(symbols)}")
        print(f"✅ Sector mappings: {len(sector_mappings)}")
        
        # Show sector distribution
        sector_counts = {}
        for symbol, sector in sector_mappings.items():
            sector_counts[sector] = sector_counts.get(sector, 0) + 1
        
        print(f"\n📊 SECTOR DISTRIBUTION:")
        for sector, count in sorted(sector_counts.items()):
            print(f"  {sector}: {count} symbols")
        
        print(f"\n📁 Files updated:")
        print(f"  - {builder.universe_file}")
        print(f"  - {builder.sector_map_file}")
        
        print("\n" + "="*80)
    else:
        print("\n❌ Failed to build universe")

if __name__ == "__main__":
    main()

