#!/usr/bin/env python3
"""
CLI Dashboard
=============

A tiny CLI dashboard using metrics.json + tripwire.json + logs.ndjson against DASHBOARD_SCHEMA.json.

Usage:
    python scripts/cli_dashboard.py --config pilot_kit/dashboard/DASHBOARD_SCHEMA.json
"""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class CLIDashboard:
    """CLI Dashboard implementation."""
    
    def __init__(self, config_path: str):
        """Initialize CLI dashboard."""
        self.config_path = config_path
        self.config = self._load_config()
        self.metrics = {}
        self.tripwires = {}
        self.logs = []
        
        logger.info("CLI Dashboard initialized")
    
    def _load_config(self) -> Dict[str, Any]:
        """Load dashboard configuration."""
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            return config
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            raise
    
    def load_data(self) -> None:
        """Load metrics, tripwires, and logs data."""
        logger.info("Loading dashboard data...")
        
        # Load metrics
        self._load_metrics()
        
        # Load tripwires
        self._load_tripwires()
        
        # Load logs
        self._load_logs()
        
        logger.info("Dashboard data loaded successfully")
    
    def _load_metrics(self) -> None:
        """Load metrics data."""
        try:
            metrics_file = Path("artifacts/metrics.json")
            if metrics_file.exists():
                with open(metrics_file, 'r') as f:
                    self.metrics = json.load(f)
            else:
                logger.warning("Metrics file not found, using empty data")
                self.metrics = {}
        except Exception as e:
            logger.error(f"Failed to load metrics: {e}")
            self.metrics = {}
    
    def _load_tripwires(self) -> None:
        """Load tripwires data."""
        try:
            tripwires_file = Path("artifacts/tripwire.json")
            if tripwires_file.exists():
                with open(tripwires_file, 'r') as f:
                    self.tripwires = json.load(f)
            else:
                logger.warning("Tripwires file not found, using empty data")
                self.tripwires = {}
        except Exception as e:
            logger.error(f"Failed to load tripwires: {e}")
            self.tripwires = {}
    
    def _load_logs(self) -> None:
        """Load logs data."""
        try:
            logs_file = Path("artifacts/logs.ndjson")
            if logs_file.exists():
                with open(logs_file, 'r') as f:
                    self.logs = [json.loads(line) for line in f if line.strip()]
            else:
                logger.warning("Logs file not found, using empty data")
                self.logs = []
        except Exception as e:
            logger.error(f"Failed to load logs: {e}")
            self.logs = []
    
    def render_dashboard(self) -> None:
        """Render the CLI dashboard."""
        print("\n" + "="*80)
        print("PILOT DASHBOARD")
        print("="*80)
        print(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*80)
        
        # Render performance summary
        self._render_performance_summary()
        
        # Render risk metrics
        self._render_risk_metrics()
        
        # Render operational status
        self._render_operational_status()
        
        # Render tripwire status
        self._render_tripwire_status()
        
        # Render recent logs
        self._render_recent_logs()
        
        print("="*80)
    
    def _render_performance_summary(self) -> None:
        """Render performance summary widget."""
        print("\n📊 PERFORMANCE SUMMARY")
        print("-" * 40)
        
        performance_metrics = [
            "sharpe_ratio",
            "information_ratio", 
            "max_drawdown",
            "win_rate"
        ]
        
        for metric in performance_metrics:
            value = self.metrics.get(metric, "N/A")
            target = self._get_metric_target(metric)
            status = self._get_metric_status(metric, value)
            
            print(f"{metric.replace('_', ' ').title():<20}: {value:<10} {status} (Target: {target})")
    
    def _render_risk_metrics(self) -> None:
        """Render risk metrics widget."""
        print("\n⚠️  RISK METRICS")
        print("-" * 40)
        
        risk_metrics = [
            "volatility",
            "beta",
            "tracking_error"
        ]
        
        for metric in risk_metrics:
            value = self.metrics.get(metric, "N/A")
            target = self._get_metric_target(metric)
            status = self._get_metric_status(metric, value)
            
            print(f"{metric.replace('_', ' ').title():<20}: {value:<10} {status} (Target: {target})")
    
    def _render_operational_status(self) -> None:
        """Render operational status widget."""
        print("\n🔧 OPERATIONAL STATUS")
        print("-" * 40)
        
        operational_metrics = [
            "signal_latency",
            "data_freshness",
            "system_uptime"
        ]
        
        for metric in operational_metrics:
            value = self.metrics.get(metric, "N/A")
            target = self._get_metric_target(metric)
            status = self._get_metric_status(metric, value)
            
            print(f"{metric.replace('_', ' ').title():<20}: {value:<10} {status} (Target: {target})")
    
    def _render_tripwire_status(self) -> None:
        """Render tripwire status widget."""
        print("\n🚨 TRIPWIRE STATUS")
        print("-" * 40)
        
        tripwire_metrics = [
            "placebo_ir",
            "extra_lag_ir",
            "jackknife_variance"
        ]
        
        for metric in tripwire_metrics:
            value = self.tripwires.get(metric, "N/A")
            target = self._get_metric_target(metric)
            status = self._get_metric_status(metric, value)
            
            print(f"{metric.replace('_', ' ').title():<20}: {value:<10} {status} (Target: {target})")
    
    def _render_recent_logs(self) -> None:
        """Render recent logs widget."""
        print("\n📝 RECENT LOGS")
        print("-" * 40)
        
        # Show last 5 logs
        recent_logs = self.logs[-5:] if self.logs else []
        
        if not recent_logs:
            print("No logs available")
            return
        
        for log in recent_logs:
            timestamp = log.get("timestamp", "N/A")
            level = log.get("level", "INFO")
            message = log.get("message", "No message")
            
            # Truncate message if too long
            if len(message) > 50:
                message = message[:47] + "..."
            
            print(f"{timestamp} [{level}] {message}")
    
    def _get_metric_target(self, metric: str) -> str:
        """Get metric target from config."""
        try:
            metric_def = self.config["metrics_definitions"].get(metric, {})
            target = metric_def.get("target", "N/A")
            return str(target)
        except Exception:
            return "N/A"
    
    def _get_metric_status(self, metric: str, value: Any) -> str:
        """Get metric status indicator."""
        if value == "N/A":
            return "❓"
        
        try:
            metric_def = self.config["metrics_definitions"].get(metric, {})
            target = metric_def.get("target")
            warning = metric_def.get("warning")
            critical = metric_def.get("critical")
            
            if isinstance(value, (int, float)):
                if critical is not None and value >= critical:
                    return "🔴"
                elif warning is not None and value >= warning:
                    return "🟡"
                elif target is not None and value >= target:
                    return "🟢"
                else:
                    return "🟡"
            else:
                return "❓"
                
        except Exception:
            return "❓"
    
    def export_data(self, format: str, output_path: str) -> None:
        """Export dashboard data."""
        logger.info(f"Exporting data in {format} format to {output_path}")
        
        if format == "json":
            self._export_json(output_path)
        elif format == "csv":
            self._export_csv(output_path)
        elif format == "txt":
            self._export_txt(output_path)
        else:
            logger.error(f"Unsupported export format: {format}")
    
    def _export_json(self, output_path: str) -> None:
        """Export data as JSON."""
        data = {
            "timestamp": datetime.now().isoformat(),
            "metrics": self.metrics,
            "tripwires": self.tripwires,
            "logs": self.logs
        }
        
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def _export_csv(self, output_path: str) -> None:
        """Export data as CSV."""
        import csv
        
        with open(output_path, 'w', newline='') as f:
            writer = csv.writer(f)
            
            # Write metrics
            writer.writerow(["Type", "Metric", "Value", "Target", "Status"])
            for metric, value in self.metrics.items():
                target = self._get_metric_target(metric)
                status = self._get_metric_status(metric, value)
                writer.writerow(["Metric", metric, value, target, status])
            
            # Write tripwires
            for metric, value in self.tripwires.items():
                target = self._get_metric_target(metric)
                status = self._get_metric_status(metric, value)
                writer.writerow(["Tripwire", metric, value, target, status])
    
    def _export_txt(self, output_path: str) -> None:
        """Export data as text."""
        with open(output_path, 'w') as f:
            f.write("PILOT DASHBOARD EXPORT\n")
            f.write("=" * 50 + "\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 50 + "\n\n")
            
            # Write metrics
            f.write("METRICS:\n")
            f.write("-" * 20 + "\n")
            for metric, value in self.metrics.items():
                target = self._get_metric_target(metric)
                status = self._get_metric_status(metric, value)
                f.write(f"{metric}: {value} {status} (Target: {target})\n")
            
            f.write("\nTRIPWIRES:\n")
            f.write("-" * 20 + "\n")
            for metric, value in self.tripwires.items():
                target = self._get_metric_target(metric)
                status = self._get_metric_status(metric, value)
                f.write(f"{metric}: {value} {status} (Target: {target})\n")
    
    def filter_data(self, filters: Dict[str, Any]) -> None:
        """Filter dashboard data."""
        logger.info("Applying filters to dashboard data")
        
        # Filter by time range
        if "time_range" in filters:
            self._filter_by_time_range(filters["time_range"])
        
        # Filter by symbols
        if "symbols" in filters:
            self._filter_by_symbols(filters["symbols"])
        
        # Filter by sectors
        if "sectors" in filters:
            self._filter_by_sectors(filters["sectors"])
    
    def _filter_by_time_range(self, time_range: str) -> None:
        """Filter data by time range."""
        # Implementation would filter logs and metrics by time
        logger.info(f"Filtering by time range: {time_range}")
    
    def _filter_by_symbols(self, symbols: List[str]) -> None:
        """Filter data by symbols."""
        # Implementation would filter data by symbols
        logger.info(f"Filtering by symbols: {symbols}")
    
    def _filter_by_sectors(self, sectors: List[str]) -> None:
        """Filter data by sectors."""
        # Implementation would filter data by sectors
        logger.info(f"Filtering by sectors: {sectors}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="CLI Dashboard")
    parser.add_argument("--config", default="pilot_kit/dashboard/DASHBOARD_SCHEMA.json", help="Dashboard configuration file")
    parser.add_argument("--export", choices=["json", "csv", "txt"], help="Export format")
    parser.add_argument("--output", help="Output file path")
    parser.add_argument("--filter", help="Filter options (JSON)")
    
    args = parser.parse_args()
    
    try:
        # Initialize dashboard
        dashboard = CLIDashboard(args.config)
        
        # Load data
        dashboard.load_data()
        
        # Apply filters if specified
        if args.filter:
            filters = json.loads(args.filter)
            dashboard.filter_data(filters)
        
        # Render dashboard
        dashboard.render_dashboard()
        
        # Export if requested
        if args.export and args.output:
            dashboard.export_data(args.export, args.output)
            logger.info(f"Data exported to {args.output}")
        
    except Exception as e:
        logger.error(f"Dashboard failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
