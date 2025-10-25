"""
Holiday-Aware Freshness with NSE Calendar

Implements NSE trading calendar awareness for accurate freshness classification.
"""

import pandas as pd
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

# NSE Trading Calendar (2025) - Key holidays
NSE_HOLIDAYS_2025 = [
    "2025-01-26",  # Republic Day
    "2025-03-08",  # Holi
    "2025-03-29",  # Good Friday
    "2025-04-11",  # Eid ul Fitr
    "2025-04-14",  # Ambedkar Jayanti
    "2025-04-17",  # Ram Navami
    "2025-05-01",  # Labour Day
    "2025-06-17",  # Eid ul Adha
    "2025-08-15",  # Independence Day
    "2025-08-26",  # Janmashtami
    "2025-10-02",  # Gandhi Jayanti
    "2025-10-12",  # Dussehra
    "2025-10-31",  # Diwali (Bhai Dooj)
    "2025-11-01",  # Diwali (Lakshmi Puja)
    "2025-11-14",  # Diwali (Govardhan Puja)
    "2025-11-15",  # Diwali (Bhai Dooj)
    "2025-12-25",  # Christmas
]

# Convert to datetime for easier comparison
NSE_HOLIDAYS_DT = [pd.Timestamp(holiday).date() for holiday in NSE_HOLIDAYS_2025]


class NSECalendar:
    """NSE Trading Calendar with holiday awareness."""
    
    def __init__(self):
        self.holidays = set(NSE_HOLIDAYS_DT)
    
    def is_trading_day(self, date: pd.Timestamp) -> bool:
        """
        Check if a date is a trading day.
        
        Args:
            date: Date to check
            
        Returns:
            True if trading day, False otherwise
        """
        # Convert to date for comparison
        date_only = date.date()
        
        # Check if it's a weekend
        if date.weekday() >= 5:  # Saturday = 5, Sunday = 6
            return False
        
        # Check if it's a holiday
        if date_only in self.holidays:
            return False
        
        return True
    
    def get_next_trading_day(self, date: pd.Timestamp) -> pd.Timestamp:
        """
        Get the next trading day after the given date.
        
        Args:
            date: Starting date
            
        Returns:
            Next trading day
        """
        next_day = date + timedelta(days=1)
        
        while not self.is_trading_day(next_day):
            next_day += timedelta(days=1)
        
        return next_day
    
    def get_previous_trading_day(self, date: pd.Timestamp) -> pd.Timestamp:
        """
        Get the previous trading day before the given date.
        
        Args:
            date: Starting date
            
        Returns:
            Previous trading day
        """
        prev_day = date - timedelta(days=1)
        
        while not self.is_trading_day(prev_day):
            prev_day -= timedelta(days=1)
        
        return prev_day
    
    def get_trading_days_between(self, start_date: pd.Timestamp, end_date: pd.Timestamp) -> int:
        """
        Count trading days between two dates.
        
        Args:
            start_date: Start date
            end_date: End date
            
        Returns:
            Number of trading days
        """
        count = 0
        current = start_date
        
        while current <= end_date:
            if self.is_trading_day(current):
                count += 1
            current += timedelta(days=1)
        
        return count
    
    def is_market_open_now(self) -> bool:
        """
        Check if market is currently open (IST timezone).
        
        Returns:
            True if market is open, False otherwise
        """
        now_ist = pd.Timestamp.now(tz="Asia/Kolkata")
        
        # Check if it's a trading day
        if not self.is_trading_day(now_ist):
            return False
        
        # Check market hours (9:15 AM to 3:30 PM IST)
        market_open = now_ist.replace(hour=9, minute=15, second=0, microsecond=0)
        market_close = now_ist.replace(hour=15, minute=30, second=0, microsecond=0)
        
        return market_open <= now_ist <= market_close


def classify_freshness_holiday_aware(last_bar_time: pd.Timestamp, 
                                   calendar: NSECalendar = None) -> Tuple[str, str, int]:
    """
    Classify data freshness with NSE calendar awareness.
    
    Args:
        last_bar_time: Timestamp of last available bar
        calendar: NSE calendar instance
        
    Returns:
        Tuple of (freshness_label, price_label, trading_days_lag)
    """
    if calendar is None:
        calendar = NSECalendar()
    
    now_ist = pd.Timestamp.now(tz="Asia/Kolkata")
    
    # Ensure last_bar_time is timezone-aware
    if last_bar_time.tz is None:
        last_bar_time = last_bar_time.tz_localize("UTC")
    last_bar_ist = last_bar_time.tz_convert("Asia/Kolkata")
    
    # Calculate trading days lag
    trading_days_lag = calendar.get_trading_days_between(
        last_bar_ist.normalize(), 
        now_ist.normalize()
    )
    
    # Classify freshness
    if trading_days_lag == 0:
        if calendar.is_market_open_now():
            freshness = "LIVE"
            price_label = "current"
        else:
            freshness = "LIVE"
            price_label = "last close"
    elif trading_days_lag == 1:
        freshness = "RECENT"
        price_label = "last close"
    elif trading_days_lag <= 3:
        freshness = "STALE"
        price_label = "last close"
    else:
        freshness = "VERY_STALE"
        price_label = "last close"
    
    return freshness, price_label, trading_days_lag


def get_target_session_close(calendar: NSECalendar = None) -> pd.Timestamp:
    """
    Get the target session close time for freshness calculation.
    
    Args:
        calendar: NSE calendar instance
        
    Returns:
        Target session close timestamp
    """
    if calendar is None:
        calendar = NSECalendar()
    
    now_ist = pd.Timestamp.now(tz="Asia/Kolkata")
    
    # If market is open, target is today's close
    if calendar.is_market_open_now():
        target_close = now_ist.replace(hour=15, minute=30, second=0, microsecond=0)
    else:
        # If market is closed, find next trading day's close
        next_trading_day = calendar.get_next_trading_day(now_ist)
        target_close = next_trading_day.replace(hour=15, minute=30, second=0, microsecond=0)
    
    return target_close


def enhanced_freshness_info(df: pd.DataFrame, symbol: str, 
                          calendar: NSECalendar = None) -> Dict[str, Any]:
    """
    Enhanced freshness information with holiday awareness.
    
    Args:
        df: DataFrame with price data
        symbol: Symbol name
        calendar: NSE calendar instance
        
    Returns:
        Dictionary with comprehensive freshness info
    """
    if calendar is None:
        calendar = NSECalendar()
    
    if df.empty:
        return {
            "status": "NO_DATA",
            "warning": f"No data available for {symbol}",
            "trading_days_lag": None,
            "latest_price": None,
            "latest_date": None,
            "market_status": "unknown"
        }
    
    # Get latest data
    latest_date = df.index.max()
    latest_price = float(df["close"].iloc[-1])
    
    # Classify freshness
    freshness, price_label, trading_days_lag = classify_freshness_holiday_aware(
        latest_date, calendar
    )
    
    # Market status
    market_status = "OPEN" if calendar.is_market_open_now() else "CLOSED"
    
    # Generate warning if needed
    warning = None
    if trading_days_lag > 1:
        warning = f"Data is {trading_days_lag} trading days old"
    elif trading_days_lag == 1 and market_status == "OPEN":
        warning = "Data is from previous trading day"
    
    return {
        "status": freshness,
        "warning": warning,
        "trading_days_lag": trading_days_lag,
        "latest_price": latest_price,
        "latest_date": latest_date.strftime("%Y-%m-%d"),
        "price_label": price_label,
        "market_status": market_status,
        "is_trading_day": calendar.is_trading_day(pd.Timestamp.now(tz="Asia/Kolkata")),
        "next_trading_day": calendar.get_next_trading_day(
            pd.Timestamp.now(tz="Asia/Kolkata")
        ).strftime("%Y-%m-%d")
    }


def generate_holiday_aware_report(results: list, calendar: NSECalendar = None) -> str:
    """
    Generate freshness report with holiday awareness.
    
    Args:
        results: List of analysis results
        calendar: NSE calendar instance
        
    Returns:
        Formatted report string
    """
    if calendar is None:
        calendar = NSECalendar()
    
    if not results:
        return "No results to analyze"
    
    now_ist = pd.Timestamp.now(tz="Asia/Kolkata")
    market_status = "OPEN" if calendar.is_market_open_now() else "CLOSED"
    is_trading_day = calendar.is_trading_day(now_ist)
    
    # Analyze freshness
    live_count = 0
    recent_count = 0
    stale_count = 0
    very_stale_count = 0
    
    for result in results:
        freshness = getattr(result, "freshness", "UNKNOWN")
        if freshness == "LIVE":
            live_count += 1
        elif freshness == "RECENT":
            recent_count += 1
        elif freshness == "STALE":
            stale_count += 1
        else:
            very_stale_count += 1
    
    report_lines = [
        "=" * 60,
        "HOLIDAY-AWARE FRESHNESS REPORT",
        "=" * 60,
        f"Market Status: {market_status}",
        f"Trading Day: {'Yes' if is_trading_day else 'No'}",
        f"Current Time: {now_ist.strftime('%Y-%m-%d %H:%M %Z')}",
        "",
        f"Total stocks analyzed: {len(results)}",
        f"LIVE data: {live_count}",
        f"RECENT data (1 trading day): {recent_count}",
        f"STALE data (2-3 trading days): {stale_count}",
        f"VERY_STALE data (>3 trading days): {very_stale_count}",
    ]
    
    if not is_trading_day:
        next_trading_day = calendar.get_next_trading_day(now_ist)
        report_lines.extend([
            "",
            f"⚠️  Market is closed. Next trading day: {next_trading_day.strftime('%Y-%m-%d')}",
            "   All data classified as 'last close' until market reopens."
        ])
    
    if stale_count > 0 or very_stale_count > 0:
        report_lines.extend([
            "",
            "⚠️  WARNING: Stale data detected",
            "   • Consider updating data source",
            "   • Verify current prices before trading",
            "   • Use stop-losses for stale data trades"
        ])
    else:
        report_lines.extend([
            "",
            "✅ All data freshness is acceptable for trading decisions"
        ])
    
    return "\n".join(report_lines)



