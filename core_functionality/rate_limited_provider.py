"""
Rate-Limited Provider with Circuit Breaker

Implements exponential backoff, jitter, rate limiting, and circuit breaker pattern.
"""

import time
import random
import logging
from typing import Callable, Optional, Dict, Any
from datetime import datetime, timedelta
from functools import wraps
import pandas as pd

logger = logging.getLogger(__name__)


class RateLimiter:
    """Rate limiter with exponential backoff and jitter."""
    
    def __init__(self, max_calls_per_minute: int = 30, max_calls_per_hour: int = 1000):
        self.max_calls_per_minute = max_calls_per_minute
        self.max_calls_per_hour = max_calls_per_hour
        self.calls_minute = []
        self.calls_hour = []
    
    def _cleanup_old_calls(self):
        """Remove old call timestamps."""
        now = time.time()
        
        # Clean minute window
        self.calls_minute = [t for t in self.calls_minute if now - t < 60]
        
        # Clean hour window
        self.calls_hour = [t for t in self.calls_hour if now - t < 3600]
    
    def can_make_call(self) -> bool:
        """Check if we can make a call without exceeding rate limits."""
        self._cleanup_old_calls()
        
        if len(self.calls_minute) >= self.max_calls_per_minute:
            return False
        
        if len(self.calls_hour) >= self.max_calls_per_hour:
            return False
        
        return True
    
    def record_call(self):
        """Record a successful call."""
        now = time.time()
        self.calls_minute.append(now)
        self.calls_hour.append(now)
    
    def get_wait_time(self) -> float:
        """Get time to wait before next call."""
        self._cleanup_old_calls()
        
        if len(self.calls_minute) >= self.max_calls_per_minute:
            oldest_minute = min(self.calls_minute)
            return max(0, 60 - (time.time() - oldest_minute))
        
        if len(self.calls_hour) >= self.max_calls_per_hour:
            oldest_hour = min(self.calls_hour)
            return max(0, 3600 - (time.time() - oldest_hour))
        
        return 0


class CircuitBreaker:
    """Circuit breaker pattern for provider failures."""
    
    def __init__(self, failure_threshold: float = 0.5, recovery_timeout: int = 300):
        self.failure_threshold = failure_threshold  # 50% failure rate
        self.recovery_timeout = recovery_timeout  # 5 minutes
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    
    def record_success(self):
        """Record a successful call."""
        self.success_count += 1
        if self.state == "HALF_OPEN":
            self.state = "CLOSED"
            self.failure_count = 0
            logger.info("Circuit breaker: CLOSED (recovered)")
    
    def record_failure(self):
        """Record a failed call."""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        total_calls = self.failure_count + self.success_count
        failure_rate = self.failure_count / total_calls if total_calls > 0 else 0
        
        if failure_rate >= self.failure_threshold and self.state == "CLOSED":
            self.state = "OPEN"
            logger.warning(f"Circuit breaker: OPEN (failure rate {failure_rate:.1%})")
    
    def can_attempt(self) -> bool:
        """Check if we can attempt a call."""
        if self.state == "CLOSED":
            return True
        
        if self.state == "OPEN":
            if time.time() - self.last_failure_time > self.recovery_timeout:
                self.state = "HALF_OPEN"
                logger.info("Circuit breaker: HALF_OPEN (testing recovery)")
                return True
            return False
        
        if self.state == "HALF_OPEN":
            return True
        
        return False
    
    def get_status(self) -> Dict[str, Any]:
        """Get circuit breaker status."""
        total_calls = self.failure_count + self.success_count
        failure_rate = self.failure_count / total_calls if total_calls > 0 else 0
        
        return {
            "state": self.state,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "failure_rate": failure_rate,
            "last_failure_time": self.last_failure_time
        }


def exponential_backoff(max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
    """Decorator for exponential backoff with jitter."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    result = func(*args, **kwargs)
                    return result
                except Exception as e:
                    last_exception = e
                    
                    if attempt == max_retries:
                        logger.error(f"Function {func.__name__} failed after {max_retries} retries: {e}")
                        raise e
                    
                    # Calculate delay with exponential backoff and jitter
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    jitter = random.uniform(0, delay * 0.1)  # 10% jitter
                    total_delay = delay + jitter
                    
                    logger.warning(f"Attempt {attempt + 1} failed for {func.__name__}: {e}. Retrying in {total_delay:.1f}s")
                    time.sleep(total_delay)
            
            raise last_exception
        
        return wrapper
    return decorator


class RateLimitedProvider:
    """Rate-limited provider wrapper with circuit breaker."""
    
    def __init__(self, fetch_func: Callable, max_calls_per_minute: int = 30, 
                 max_calls_per_hour: int = 1000, failure_threshold: float = 0.5):
        self.fetch_func = fetch_func
        self.rate_limiter = RateLimiter(max_calls_per_minute, max_calls_per_hour)
        self.circuit_breaker = CircuitBreaker(failure_threshold)
        self.call_count = 0
        self.error_count = 0
    
    @exponential_backoff(max_retries=3, base_delay=1.0, max_delay=30.0)
    def fetch_with_retry(self, symbol: str, start_utc: pd.Timestamp, 
                        end_utc: pd.Timestamp) -> Optional[pd.DataFrame]:
        """
        Fetch data with rate limiting, retries, and circuit breaker.
        
        Args:
            symbol: Symbol to fetch
            start_utc: Start date (UTC)
            end_utc: End date (UTC)
            
        Returns:
            DataFrame with data or None if failed
        """
        # Check circuit breaker
        if not self.circuit_breaker.can_attempt():
            logger.warning(f"Circuit breaker OPEN for {symbol}, skipping fetch")
            return None
        
        # Check rate limits
        if not self.rate_limiter.can_make_call():
            wait_time = self.rate_limiter.get_wait_time()
            logger.warning(f"Rate limit exceeded for {symbol}, waiting {wait_time:.1f}s")
            time.sleep(wait_time)
        
        # Make the call
        try:
            self.call_count += 1
            result = self.fetch_func(symbol, start_utc, end_utc)
            
            if result is not None and not result.empty:
                self.rate_limiter.record_call()
                self.circuit_breaker.record_success()
                logger.debug(f"Successfully fetched {symbol}: {len(result)} bars")
                return result
            else:
                self.circuit_breaker.record_failure()
                logger.warning(f"No data returned for {symbol}")
                return None
                
        except Exception as e:
            self.error_count += 1
            self.circuit_breaker.record_failure()
            logger.error(f"Failed to fetch {symbol}: {e}")
            raise e
    
    def get_stats(self) -> Dict[str, Any]:
        """Get provider statistics."""
        cb_status = self.circuit_breaker.get_status()
        
        return {
            "call_count": self.call_count,
            "error_count": self.error_count,
            "error_rate": self.error_count / self.call_count if self.call_count > 0 else 0,
            "circuit_breaker": cb_status,
            "rate_limiter": {
                "calls_last_minute": len(self.rate_limiter.calls_minute),
                "calls_last_hour": len(self.rate_limiter.calls_hour),
                "max_per_minute": self.rate_limiter.max_calls_per_minute,
                "max_per_hour": self.rate_limiter.max_calls_per_hour
            }
        }


def batch_fetch_symbols(symbols: list, fetch_func: Callable, 
                       start_utc: pd.Timestamp, end_utc: pd.Timestamp,
                       batch_size: int = 5) -> Dict[str, pd.DataFrame]:
    """
    Batch fetch multiple symbols to reduce API calls.
    
    Args:
        symbols: List of symbols to fetch
        fetch_func: Function to fetch data
        start_utc: Start date (UTC)
        end_utc: End date (UTC)
        batch_size: Number of symbols per batch
        
    Returns:
        Dictionary mapping symbols to DataFrames
    """
    results = {}
    
    for i in range(0, len(symbols), batch_size):
        batch_symbols = symbols[i:i + batch_size]
        logger.info(f"Fetching batch {i//batch_size + 1}: {batch_symbols}")
        
        for symbol in batch_symbols:
            try:
                df = fetch_func(symbol, start_utc, end_utc)
                if df is not None and not df.empty:
                    results[symbol] = df
                else:
                    logger.warning(f"No data for {symbol}")
            except Exception as e:
                logger.error(f"Failed to fetch {symbol}: {e}")
        
        # Small delay between batches
        if i + batch_size < len(symbols):
            time.sleep(1)
    
    return results



