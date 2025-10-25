"""
Comprehensive Telemetry System

Implements monitoring, alerting, and performance tracking for the trading system.
"""

import pandas as pd
import json
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger(__name__)


@dataclass
class TelemetryMetrics:
    """Telemetry metrics container."""
    timestamp: str
    stale_count: int
    avg_lag_days: float
    bars_fetched: int
    fetch_error_rate: float
    distinct_symbols_live: int
    top_10_laggards: List[Dict[str, Any]]
    circuit_breaker_status: Dict[str, Any]
    rate_limiter_status: Dict[str, Any]
    processing_time_ms: float
    memory_usage_mb: float


class TelemetryCollector:
    """Collects and manages telemetry data."""
    
    def __init__(self, telemetry_file: str = "telemetry.json"):
        self.telemetry_file = telemetry_file
        self.metrics_history = []
        self.session_start = time.time()
        self.fetch_stats = {
            "total_calls": 0,
            "successful_calls": 0,
            "failed_calls": 0,
            "bars_fetched": 0,
            "symbols_processed": set()
        }
    
    def record_fetch_attempt(self, symbol: str, success: bool, bars_count: int = 0):
        """Record a fetch attempt."""
        self.fetch_stats["total_calls"] += 1
        self.fetch_stats["symbols_processed"].add(symbol)
        
        if success:
            self.fetch_stats["successful_calls"] += 1
            self.fetch_stats["bars_fetched"] += bars_count
        else:
            self.fetch_stats["failed_calls"] += 1
    
    def calculate_metrics(self, results: List[Any], 
                         circuit_breaker_stats: Dict[str, Any] = None,
                         rate_limiter_stats: Dict[str, Any] = None) -> TelemetryMetrics:
        """Calculate comprehensive telemetry metrics."""
        
        # Analyze freshness
        stale_count = 0
        lag_days = []
        laggards = []
        
        for result in results:
            freshness = getattr(result, "freshness", "UNKNOWN")
            if freshness in ["STALE", "VERY_STALE"]:
                stale_count += 1
            
            # Calculate lag (simplified)
            lag_days.append(0 if freshness == "LIVE" else (1 if freshness == "RECENT" else 3))
            
            # Track laggards
            symbol = getattr(result, "symbol", "UNKNOWN")
            laggards.append({
                "symbol": symbol,
                "freshness": freshness,
                "lag_days": lag_days[-1]
            })
        
        # Sort laggards by lag
        laggards.sort(key=lambda x: x["lag_days"], reverse=True)
        top_10_laggards = laggards[:10]
        
        # Calculate averages
        avg_lag_days = sum(lag_days) / len(lag_days) if lag_days else 0
        
        # Fetch error rate
        total_calls = self.fetch_stats["total_calls"]
        fetch_error_rate = (self.fetch_stats["failed_calls"] / total_calls) if total_calls > 0 else 0
        
        # Count live symbols
        distinct_symbols_live = len([r for r in results if getattr(r, "freshness", "") == "LIVE"])
        
        # Processing time
        processing_time_ms = (time.time() - self.session_start) * 1000
        
        # Memory usage (simplified)
        import psutil
        process = psutil.Process()
        memory_usage_mb = process.memory_info().rss / 1024 / 1024
        
        return TelemetryMetrics(
            timestamp=datetime.now().isoformat(),
            stale_count=stale_count,
            avg_lag_days=avg_lag_days,
            bars_fetched=self.fetch_stats["bars_fetched"],
            fetch_error_rate=fetch_error_rate,
            distinct_symbols_live=distinct_symbols_live,
            top_10_laggards=top_10_laggards,
            circuit_breaker_status=circuit_breaker_stats or {},
            rate_limiter_status=rate_limiter_stats or {},
            processing_time_ms=processing_time_ms,
            memory_usage_mb=memory_usage_mb
        )
    
    def save_metrics(self, metrics: TelemetryMetrics):
        """Save metrics to file."""
        try:
            # Load existing metrics
            try:
                with open(self.telemetry_file, 'r') as f:
                    existing_data = json.load(f)
            except FileNotFoundError:
                existing_data = {"metrics": []}
            
            # Add new metrics
            existing_data["metrics"].append(asdict(metrics))
            
            # Keep only last 100 entries
            if len(existing_data["metrics"]) > 100:
                existing_data["metrics"] = existing_data["metrics"][-100:]
            
            # Save back
            with open(self.telemetry_file, 'w') as f:
                json.dump(existing_data, f, indent=2)
            
            logger.info(f"Telemetry metrics saved: {metrics.stale_count} stale, {metrics.distinct_symbols_live} live")
            
        except Exception as e:
            logger.error(f"Failed to save telemetry metrics: {e}")
    
    def get_metrics_summary(self, last_n: int = 10) -> Dict[str, Any]:
        """Get summary of recent metrics."""
        try:
            with open(self.telemetry_file, 'r') as f:
                data = json.load(f)
            
            recent_metrics = data["metrics"][-last_n:] if data["metrics"] else []
            
            if not recent_metrics:
                return {"message": "No metrics available"}
            
            # Calculate trends
            avg_stale_count = sum(m["stale_count"] for m in recent_metrics) / len(recent_metrics)
            avg_lag_days = sum(m["avg_lag_days"] for m in recent_metrics) / len(recent_metrics)
            avg_error_rate = sum(m["fetch_error_rate"] for m in recent_metrics) / len(recent_metrics)
            
            return {
                "period": f"Last {len(recent_metrics)} runs",
                "avg_stale_count": avg_stale_count,
                "avg_lag_days": avg_lag_days,
                "avg_error_rate": avg_error_rate,
                "total_bars_fetched": sum(m["bars_fetched"] for m in recent_metrics),
                "recent_metrics": recent_metrics
            }
            
        except Exception as e:
            logger.error(f"Failed to get metrics summary: {e}")
            return {"error": str(e)}


class DeadManAlert:
    """Dead man's switch for monitoring system health."""
    
    def __init__(self, alert_time: str = "16:10", timezone: str = "Asia/Kolkata"):
        self.alert_time = alert_time
        self.timezone = timezone
        self.last_alert_sent = None
    
    def should_alert(self) -> bool:
        """Check if dead man alert should be triggered."""
        now_ist = pd.Timestamp.now(tz=self.timezone)
        
        # Parse alert time
        alert_hour, alert_minute = map(int, self.alert_time.split(":"))
        alert_today = now_ist.replace(hour=alert_hour, minute=alert_minute, second=0, microsecond=0)
        
        # Check if we're past alert time today
        if now_ist >= alert_today:
            # Check if we've already sent alert today
            if self.last_alert_sent is None or self.last_alert_sent.date() != now_ist.date():
                return True
        
        return False
    
    def send_alert(self, metrics: TelemetryMetrics):
        """Send dead man alert."""
        alert_message = f"""
🚨 DEAD MAN ALERT - Trading System Health Check

Time: {datetime.now().strftime('%Y-%m-%d %H:%M %Z')}

System Status:
- Stale Data: {metrics.stale_count} stocks
- Average Lag: {metrics.avg_lag_days:.1f} days
- Live Symbols: {metrics.distinct_symbols_live}
- Fetch Error Rate: {metrics.fetch_error_rate:.1%}
- Processing Time: {metrics.processing_time_ms:.0f}ms
- Memory Usage: {metrics.memory_usage_mb:.1f}MB

Top Laggards:
{chr(10).join([f"- {l['symbol']}: {l['lag_days']} days ({l['freshness']})" for l in metrics.top_10_laggards[:5]])}

Action Required: Check system health and data feeds.
        """
        
        logger.critical(alert_message)
        self.last_alert_sent = datetime.now()
        
        # In production, this would send to monitoring system (PagerDuty, Slack, etc.)
        return alert_message


def generate_telemetry_report(metrics: TelemetryMetrics, 
                            collector: TelemetryCollector) -> str:
    """Generate comprehensive telemetry report."""
    
    report_lines = [
        "=" * 60,
        "SYSTEM TELEMETRY REPORT",
        "=" * 60,
        f"Timestamp: {metrics.timestamp}",
        "",
        "DATA FRESHNESS:",
        f"  Stale Count: {metrics.stale_count}",
        f"  Average Lag: {metrics.avg_lag_days:.1f} days",
        f"  Live Symbols: {metrics.distinct_symbols_live}",
        "",
        "FETCH PERFORMANCE:",
        f"  Bars Fetched: {metrics.bars_fetched}",
        f"  Error Rate: {metrics.fetch_error_rate:.1%}",
        f"  Total Calls: {collector.fetch_stats['total_calls']}",
        f"  Successful: {collector.fetch_stats['successful_calls']}",
        f"  Failed: {collector.fetch_stats['failed_calls']}",
        "",
        "SYSTEM PERFORMANCE:",
        f"  Processing Time: {metrics.processing_time_ms:.0f}ms",
        f"  Memory Usage: {metrics.memory_usage_mb:.1f}MB",
        "",
        "TOP 10 LAGGARDS:",
    ]
    
    for i, laggard in enumerate(metrics.top_10_laggards[:10], 1):
        report_lines.append(f"  {i:2d}. {laggard['symbol']:<12} | {laggard['lag_days']} days | {laggard['freshness']}")
    
    # Circuit breaker status
    if metrics.circuit_breaker_status:
        cb_status = metrics.circuit_breaker_status
        report_lines.extend([
            "",
            "CIRCUIT BREAKER:",
            f"  State: {cb_status.get('state', 'UNKNOWN')}",
            f"  Failure Rate: {cb_status.get('failure_rate', 0):.1%}",
            f"  Success Count: {cb_status.get('success_count', 0)}",
            f"  Failure Count: {cb_status.get('failure_count', 0)}",
        ])
    
    # Rate limiter status
    if metrics.rate_limiter_status:
        rl_status = metrics.rate_limiter_status
        report_lines.extend([
            "",
            "RATE LIMITER:",
            f"  Calls Last Minute: {rl_status.get('calls_last_minute', 0)}",
            f"  Calls Last Hour: {rl_status.get('calls_last_hour', 0)}",
            f"  Max Per Minute: {rl_status.get('max_per_minute', 0)}",
            f"  Max Per Hour: {rl_status.get('max_per_hour', 0)}",
        ])
    
    return "\n".join(report_lines)


def check_system_health(metrics: TelemetryMetrics) -> Dict[str, Any]:
    """Check system health and return status."""
    
    health_status = {
        "overall": "HEALTHY",
        "issues": [],
        "warnings": [],
        "recommendations": []
    }
    
    # Check stale data
    if metrics.stale_count > len(metrics.top_10_laggards) * 0.5:
        health_status["issues"].append(f"High stale data count: {metrics.stale_count}")
        health_status["overall"] = "DEGRADED"
    
    # Check error rate
    if metrics.fetch_error_rate > 0.1:  # 10% error rate
        health_status["issues"].append(f"High fetch error rate: {metrics.fetch_error_rate:.1%}")
        health_status["overall"] = "DEGRADED"
    
    # Check processing time
    if metrics.processing_time_ms > 30000:  # 30 seconds
        health_status["warnings"].append(f"Slow processing: {metrics.processing_time_ms:.0f}ms")
    
    # Check memory usage
    if metrics.memory_usage_mb > 1000:  # 1GB
        health_status["warnings"].append(f"High memory usage: {metrics.memory_usage_mb:.1f}MB")
    
    # Check circuit breaker
    if metrics.circuit_breaker_status.get("state") == "OPEN":
        health_status["issues"].append("Circuit breaker is OPEN")
        health_status["overall"] = "CRITICAL"
    
    # Generate recommendations
    if metrics.stale_count > 0:
        health_status["recommendations"].append("Consider updating data sources for stale symbols")
    
    if metrics.fetch_error_rate > 0.05:
        health_status["recommendations"].append("Investigate fetch failures and improve error handling")
    
    if metrics.processing_time_ms > 10000:
        health_status["recommendations"].append("Optimize processing pipeline for better performance")
    
    return health_status



