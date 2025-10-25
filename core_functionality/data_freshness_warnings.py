"""
Data Freshness Warning System

Utilities to warn users about stale data and provide context about data gaps.
"""

import pandas as pd
import sys
from typing import Dict, List
from datetime import datetime, timedelta

# --- Windows/console Unicode safety ---
def _supports_unicode_stdout() -> bool:
    enc = (sys.stdout.encoding or "").upper()
    return "UTF-8" in enc or "UTF8" in enc

UNICODE_OK = _supports_unicode_stdout()

# Unicode-safe emoji fallbacks
EMOJI = {
    "check": "✅" if UNICODE_OK else "[OK]",
    "antenna": "📡" if UNICODE_OK else "[DATA]",
    "refresh": "🔄" if UNICODE_OK else "[REFRESH]",
    "zap": "⚡" if UNICODE_OK else "[LIVE]",
    "warn": "⚠️" if UNICODE_OK else "[WARN]",
    "bullet": "•" if UNICODE_OK else "-",
}


def check_data_freshness(df: pd.DataFrame, symbol: str) -> Dict[str, any]:
    """
    Check data freshness and provide warnings for stale data.
    
    Args:
        df: OHLCV DataFrame
        symbol: Symbol name
        
    Returns:
        Dictionary with freshness analysis and warnings
    """
    if df.empty:
        return {
            "status": "NO_DATA",
            "warning": f"No data available for {symbol}",
            "days_behind": None,
            "latest_price": None,
            "latest_date": None
        }
    
    # Get latest data
    latest_date = df.index.max()
    latest_price = float(df["close"].iloc[-1])
    
    # Calculate days behind
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    if latest_date.tz is None:
        latest_date = latest_date.tz_localize("Asia/Kolkata")
    else:
        latest_date = latest_date.tz_convert("Asia/Kolkata")
    
    days_behind = (now.normalize() - latest_date.normalize()).days
    
    # Determine status and warning
    if days_behind == 0:
        status = "FRESH"
        warning = None
    elif days_behind <= 2:
        status = "RECENT"
        warning = f"Data is {days_behind} day(s) old"
    elif days_behind <= 7:
        status = "STALE"
        warning = f"⚠️ Data is {days_behind} days old - prices may have changed significantly"
    else:
        status = "VERY_STALE"
        warning = f"🚨 Data is {days_behind} days old - prices likely very different from current market"
    
    return {
        "status": status,
        "warning": warning,
        "days_behind": days_behind,
        "latest_price": latest_price,
        "latest_date": latest_date.strftime("%Y-%m-%d"),
        "symbol": symbol
    }


def generate_freshness_report(results: List, threshold_days: int = 3) -> str:
    """
    Generate a comprehensive freshness report for screening results.
    
    Args:
        results: List of ScreenerResult objects
        threshold_days: Days threshold for warning
        
    Returns:
        Formatted report string
    """
    if not results:
        return "No results to analyze"
    
    stale_count = 0
    very_stale_count = 0
    warnings = []
    
    for result in results:
        symbol = getattr(result, "symbol", result["symbol"])
        freshness = getattr(result, "freshness", "UNKNOWN")
        days_lag = getattr(result, "days_lag", 0)
        
        if freshness == "STALE":
            stale_count += 1
            if days_lag > threshold_days:
                very_stale_count += 1
                warnings.append(f"  {EMOJI['bullet']} {symbol}: {days_lag} days old")
    
    report_lines = [
        "=" * 60,
        "DATA FRESHNESS REPORT",
        "=" * 60,
        f"Total stocks analyzed: {len(results)}",
        f"Stale data (>2 days): {stale_count}",
        f"Very stale data (>{threshold_days} days): {very_stale_count}",
    ]
    
    if warnings:
        report_lines.extend([
            "",
            f"{EMOJI['warn']}  WARNING: Very stale data detected:",
            *warnings,
            "",
            f"{EMOJI['zap']} RECOMMENDATION:",
            f"   {EMOJI['bullet']} Consider updating data source for current prices",
            f"   {EMOJI['bullet']} Use these recommendations with caution",
            f"   {EMOJI['bullet']} Verify current prices before trading"
        ])
    else:
        report_lines.extend([
            "",
            f"{EMOJI['check']} Data freshness is acceptable for trading decisions"
        ])
    
    return "\n".join(report_lines)


def suggest_data_update(symbols: List[str], days_behind: int) -> str:
    """
    Suggest data update strategies based on staleness.
    
    Args:
        symbols: List of symbols with stale data
        days_behind: Number of days behind
        
    Returns:
        Suggestions for data update
    """
    suggestions = [
        "=" * 50,
        "DATA UPDATE SUGGESTIONS",
        "=" * 50,
        f"Data is {days_behind} days behind current market",
        "",
        "Options to get current data:",
        "",
        f"1. {EMOJI['antenna']} Real-time Data Feeds:",
        f"   {EMOJI['bullet']} NSE API (if available)",
        f"   {EMOJI['bullet']} Yahoo Finance (yfinance)",
        f"   {EMOJI['bullet']} Alpha Vantage",
        f"   {EMOJI['bullet']} IEX Cloud",
        "",
        f"2. {EMOJI['refresh']} Manual Update:",
        f"   {EMOJI['bullet']} Download latest data from NSE website",
        f"   {EMOJI['bullet']} Update parquet files with recent data",
        "",
        f"3. {EMOJI['zap']} Live Integration:",
        f"   {EMOJI['bullet']} Implement gap-fill functionality",
        f"   {EMOJI['bullet']} Use real-time price feeds",
        "",
        f"4. {EMOJI['warn']}  Trading Considerations:",
        f"   {EMOJI['bullet']} Verify all prices before trading",
        f"   {EMOJI['bullet']} Consider market volatility since last update",
        f"   {EMOJI['bullet']} Use stop-losses for stale data trades"
    ]
    
    if symbols:
        suggestions.extend([
            "",
            f"Symbols needing update ({len(symbols)}):",
            *[f"  {EMOJI['bullet']} {symbol}" for symbol in symbols[:10]],  # Show first 10
            "..." if len(symbols) > 10 else ""
        ])
    
    return "\n".join(suggestions)
