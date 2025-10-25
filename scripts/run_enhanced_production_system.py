#!/usr/bin/env python3
"""
Enhanced Live Recommendations with Production Hardening

Implements all hardening features: persistent gap-fill, rate limiting, 
holiday awareness, telemetry, and comprehensive monitoring.
"""

import sys
import os
import logging
import pandas as pd
import numpy as np
from typing import List, Dict, Any
from datetime import datetime

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from core_functionality.unified_production_screener import UnifiedProductionScreener
from core_functionality.persistent_gap_fill import PersistentGapFill, persist_gap_fill
from core_functionality.rate_limited_provider import RateLimitedProvider
from core_functionality.holiday_aware_freshness import NSECalendar, enhanced_freshness_info, generate_holiday_aware_report
from core_functionality.telemetry import TelemetryCollector, DeadManAlert, generate_telemetry_report, check_system_health
from core_functionality.providers.yf_nse import fetch_eod

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class ProductionTradingSystem:
    """Production-ready trading system with all hardening features."""
    
    def __init__(self, data_dir: str = "data_cache"):
        self.data_dir = data_dir
        
        # Initialize components
        self.persistent_store = PersistentGapFill(data_dir)
        self.rate_limited_provider = RateLimitedProvider(fetch_eod)
        self.nse_calendar = NSECalendar()
        self.telemetry_collector = TelemetryCollector()
        self.dead_man_alert = DeadManAlert()
        
        # Clean up any leftover temp files
        self.persistent_store.cleanup_old_temp_files()
        
        logger.info("Production Trading System initialized with all hardening features")
    
    def load_live_data_with_persistence(self, symbols: List[str]) -> Dict[str, pd.DataFrame]:
        """
        Load live data with persistent gap-fill and rate limiting.
        """
        logger.info(f"Loading live data for {len(symbols)} symbols with persistence")
        
        stock_universe = {}
        
        for symbol in symbols:
            try:
                logger.info(f"Processing {symbol}...")
                
                # Load existing data from persistent store
                existing_data = self.persistent_store.load_symbol_data(symbol)
                
                if existing_data is not None:
                    # Use existing data as base
                    df = existing_data
                    logger.info(f"Loaded {len(df)} cached bars for {symbol}")
                else:
                    # No existing data, fetch fresh
                    logger.info(f"No cached data for {symbol}, fetching fresh...")
                    end_date = pd.Timestamp.now(tz="UTC")
                    start_date = end_date - pd.Timedelta(days=30)
                    
                    df = self.rate_limited_provider.fetch_with_retry(symbol, start_date, end_date)
                    
                    if df is not None and not df.empty:
                        df = df.set_index('date')
                        # Save initial data
                        self.persistent_store.save_symbol_data(symbol, df, bars_added=len(df))
                        logger.info(f"Fetched and saved {len(df)} fresh bars for {symbol}")
                    else:
                        logger.warning(f"No data fetched for {symbol}")
                        continue
                
                # Apply gap-fill with persistence
                if not df.empty:
                    df_filled = persist_gap_fill(
                        df, symbol, 
                        self.rate_limited_provider.fetch_with_retry,
                        self.persistent_store,
                        max_days=15
                    )
                    
                    stock_universe[symbol] = df_filled
                    
                    # Record fetch attempt
                    bars_added = len(df_filled) - len(df) if len(df_filled) > len(df) else 0
                    self.telemetry_collector.record_fetch_attempt(symbol, True, bars_added)
                    
                    # Show latest price with holiday-aware freshness
                    freshness_info = enhanced_freshness_info(df_filled, symbol, self.nse_calendar)
                    latest_price = freshness_info["latest_price"]
                    freshness = freshness_info["status"]
                    trading_days_lag = freshness_info["trading_days_lag"]
                    
                    logger.info(f"{symbol}: ₹{latest_price:.2f} | {freshness} ({trading_days_lag} trading days lag)")
                else:
                    self.telemetry_collector.record_fetch_attempt(symbol, False)
                    
            except Exception as e:
                logger.error(f"Failed to process {symbol}: {e}")
                self.telemetry_collector.record_fetch_attempt(symbol, False)
        
        return stock_universe
    
    def create_market_data(self) -> pd.DataFrame:
        """Create market data from representative stocks."""
        logger.info("Creating market data from representative stocks")
        
        market_symbols = ['RELIANCE', 'TCS', 'HDFCBANK', 'ICICIBANK', 'INFY', 'SBIN']
        
        market_data_list = []
        for symbol in market_symbols:
            try:
                end_date = pd.Timestamp.now(tz="UTC")
                start_date = end_date - pd.Timedelta(days=30)
                df = self.rate_limited_provider.fetch_with_retry(symbol, start_date, end_date)
                if df is not None and not df.empty:
                    df = df.set_index('date')
                    market_data_list.append(df['close'].rename(symbol))
            except Exception as e:
                logger.warning(f"Failed to fetch market data for {symbol}: {e}")
        
        if market_data_list:
            market_data = pd.concat(market_data_list, axis=1)
            logger.info(f"Created market data with {len(market_data)} days")
            return market_data
        else:
            logger.error("Failed to create market data")
            return pd.DataFrame()
    
    def run_production_analysis(self, symbols: List[str]) -> List[Any]:
        """
        Run comprehensive production analysis with all hardening features.
        """
        logger.info("Starting Production Analysis with Hardening Features...")
        
        # Load data with persistence
        stock_universe = self.load_live_data_with_persistence(symbols)
        
        if not stock_universe:
            logger.error("No data loaded. Exiting.")
            return []
        
        # Create market data
        market_data = self.create_market_data()
        if market_data.empty:
            logger.error("Failed to create market data. Exiting.")
            return []
        
        # Create configuration
        config = {
            "data": {
                "start_date": "2025-09-01",
                "end_date": "2025-10-17"
            }
        }
        
        # Initialize screener
        screener = UnifiedProductionScreener(config)
        
        # Run analysis
        logger.info("Running comprehensive analysis...")
        results = []
        
        for symbol in symbols:
            stock_data = stock_universe.get(symbol)
            if stock_data is None or stock_data.empty:
                logger.warning(f"No data available for {symbol}. Skipping.")
                continue
            
            try:
                logger.info(f"Analyzing {symbol}...")
                analysis_result = screener.analyze_stock(symbol, stock_data, market_data)
                if analysis_result:
                    results.append(analysis_result)
                    logger.info(f"{symbol}: Score = {analysis_result.score:.1f}, Recommendation = {analysis_result.recommendation}")
                else:
                    logger.warning(f"Failed to analyze {symbol}")
            except Exception as e:
                logger.error(f"Error analyzing {symbol}: {e}")
        
        # Apply regime-aware scoring
        if results:
            logger.info("Applying regime-aware scoring...")
            current_regime = "neutral"  # Could be dynamically detected
            results = screener.apply_regime_scoring(results, current_regime)
            logger.info(f"Applied {current_regime} regime scoring to {len(results)} stocks.")
        
        return results
    
    def generate_comprehensive_report(self, results: List[Any]) -> str:
        """Generate comprehensive report with all hardening features."""
        
        # Calculate telemetry metrics
        cb_stats = self.rate_limited_provider.get_stats()["circuit_breaker"]
        rl_stats = self.rate_limited_provider.get_stats()["rate_limiter"]
        
        metrics = self.telemetry_collector.calculate_metrics(results, cb_stats, rl_stats)
        
        # Save metrics
        self.telemetry_collector.save_metrics(metrics)
        
        # Check system health
        health_status = check_system_health(metrics)
        
        # Generate reports
        holiday_report = generate_holiday_aware_report(results, self.nse_calendar)
        telemetry_report = generate_telemetry_report(metrics, self.telemetry_collector)
        
        # Check for dead man alert
        if self.dead_man_alert.should_alert():
            alert_message = self.dead_man_alert.send_alert(metrics)
            logger.critical("DEAD MAN ALERT TRIGGERED")
        
        # Combine all reports
        report_lines = [
            "=" * 80,
            "PRODUCTION TRADING SYSTEM - COMPREHENSIVE REPORT",
            "=" * 80,
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S %Z')}",
            f"System Health: {health_status['overall']}",
            "",
            "TRADING RECOMMENDATIONS:",
            ""
        ]
        
        if results:
            # Sort results by score
            results.sort(key=lambda x: x.score, reverse=True)
            
            report_lines.extend([
                f"Total Analyzed: {len(results)} stocks",
                f"Average Score: {np.mean([r.score for r in results]):.1f}",
                "",
                "TOP PICKS:"
            ])
            
            for i, result in enumerate(results[:15], 1):
                price_str = f"₹{result.price:.2f}"
                if result.price_change_pct > 0:
                    price_str += f" (+{result.price_change_pct:.1f}%)"
                elif result.price_change_pct < 0:
                    price_str += f" ({result.price_change_pct:.1f}%)"
                
                price_str += f" — {result.range_position}" if result.range_position else ""
                price_str += f" | {result.freshness}"
                
                report_lines.append(f"{i:2d}. {result.symbol:<12} | Score: {result.score:5.1f} | {result.recommendation} | {result.risk} | {price_str}")
            
            # Show buy recommendations
            buy_recommendations = [r for r in results if r.recommendation == 'BUY']
            if buy_recommendations:
                report_lines.extend([
                    "",
                    f"BUY RECOMMENDATIONS ({len(buy_recommendations)} stocks):"
                ])
                for rec in buy_recommendations:
                    price_str = f"₹{rec.price:.2f}"
                    if rec.price_change_pct > 0:
                        price_str += f" (+{rec.price_change_pct:.1f}%)"
                    elif rec.price_change_pct < 0:
                        price_str += f" ({rec.price_change_pct:.1f}%)"
                    report_lines.append(f"  {rec.symbol:<12} | Score: {rec.score:5.1f} | {price_str}")
            else:
                report_lines.append("\nNo BUY recommendations at this time.")
        
        # Add system reports
        report_lines.extend([
            "",
            holiday_report,
            "",
            telemetry_report
        ])
        
        # Add health status
        if health_status["issues"]:
            report_lines.extend([
                "",
                "SYSTEM ISSUES:",
                *[f"  ❌ {issue}" for issue in health_status["issues"]]
            ])
        
        if health_status["warnings"]:
            report_lines.extend([
                "",
                "SYSTEM WARNINGS:",
                *[f"  ⚠️  {warning}" for warning in health_status["warnings"]]
            ])
        
        if health_status["recommendations"]:
            report_lines.extend([
                "",
                "RECOMMENDATIONS:",
                *[f"  💡 {rec}" for rec in health_status["recommendations"]]
            ])
        
        return "\n".join(report_lines)


def main():
    """Main execution function."""
    logger.info("Starting Enhanced Production Trading System...")
    
    # Define symbols to analyze
    symbols = [
        'RELIANCE', 'TCS', 'HDFCBANK', 'ICICIBANK', 'INFY', 'SBIN', 
        'HINDUNILVR', 'ITC', 'BHARTIARTL', 'KOTAKBANK', 'ADANIPOWER',
        'TATAMOTORS', 'MARUTI', 'BAJFINANCE', 'ASIANPAINT', 'NESTLEIND',
        'SUNPHARMA', 'TITAN', 'ULTRACEMCO', 'POWERGRID'
    ]
    
    try:
        # Initialize production system
        system = ProductionTradingSystem()
        
        # Run analysis
        results = system.run_production_analysis(symbols)
        
        # Generate comprehensive report
        report = system.generate_comprehensive_report(results)
        
        # Display report
        logger.info("\n" + report)
        
        # Summary
        if results:
            buy_count = len([r for r in results if r.recommendation == 'BUY'])
            hold_count = len([r for r in results if r.recommendation == 'HOLD'])
            avoid_count = len([r for r in results if r.recommendation == 'AVOID'])
            
            logger.info(f"\nSUMMARY: {len(results)} stocks analyzed")
            logger.info(f"Buy: {buy_count}, Hold: {hold_count}, Avoid: {avoid_count}")
        
        logger.info("\nEnhanced Production Trading System completed successfully!")
        
    except Exception as e:
        logger.error(f"Error in production system: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()



