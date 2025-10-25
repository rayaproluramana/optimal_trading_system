#!/usr/bin/env python3
"""
Observability Must-Haves Dashboard
==================================

This implements the comprehensive observability dashboard with all required panels:
- Parity panel: run signature, intended parents, policy-path diffs, transmit mode, guard hits
- Integrity panel: recon diff, coverage%, delay±1 SR sentinel
- Flow panel: parent P50/P90/Max, participation, queue carryover
- Costs panel: median/P90 bps vs model, capacity shocks
- Risk panel: intraday DD, 5D P&L, rolling NW-Sharpe, CI-lo
"""

import os
import sys
import logging
import json
import time
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import pandas as pd
import numpy as np
from collections import defaultdict, deque

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

try:
    from core_functionality.paper_live_parity import (
        ParityValidator, OrderTransmitter, FROZEN_ARTIFACTS, EXPECTED_GUARDRAILS
    )
    PARITY_SYSTEM_AVAILABLE = True
except ImportError:
    PARITY_SYSTEM_AVAILABLE = False
    print("ERROR: Paper/live parity system not available")
    sys.exit(1)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class DashboardMetrics:
    """Dashboard metrics container."""
    timestamp: str
    parity_metrics: Dict[str, Any]
    integrity_metrics: Dict[str, Any]
    flow_metrics: Dict[str, Any]
    cost_metrics: Dict[str, Any]
    risk_metrics: Dict[str, Any]
    overall_status: str  # "GREEN", "YELLOW", "RED"

class ObservabilityDashboard:
    """Comprehensive observability dashboard."""
    
    def __init__(self, config_path: str):
        """Initialize observability dashboard."""
        self.config_path = config_path
        self.config = self.load_config()
        self.metrics_history = deque(maxlen=1000)  # Keep last 1000 data points
        self.guard_hits = defaultdict(int)
        self.incident_log = []
        
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        import yaml
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def collect_all_metrics(self) -> DashboardMetrics:
        """Collect all dashboard metrics."""
        timestamp = datetime.now().isoformat()
        
        # Collect metrics from all panels
        parity_metrics = self._collect_parity_metrics()
        integrity_metrics = self._collect_integrity_metrics()
        flow_metrics = self._collect_flow_metrics()
        cost_metrics = self._collect_cost_metrics()
        risk_metrics = self._collect_risk_metrics()
        
        # Determine overall status
        overall_status = self._determine_overall_status(
            parity_metrics, integrity_metrics, flow_metrics, cost_metrics, risk_metrics
        )
        
        metrics = DashboardMetrics(
            timestamp=timestamp,
            parity_metrics=parity_metrics,
            integrity_metrics=integrity_metrics,
            flow_metrics=flow_metrics,
            cost_metrics=cost_metrics,
            risk_metrics=risk_metrics,
            overall_status=overall_status
        )
        
        # Store in history
        self.metrics_history.append(metrics)
        
        return metrics
    
    def _collect_parity_metrics(self) -> Dict[str, Any]:
        """Collect parity panel metrics."""
        logger.info("Collecting parity metrics...")
        
        # Run signature
        run_signature = self._compute_run_signature()
        
        # Intended parents (pre-open)
        intended_parents = self._get_intended_parents()
        
        # Policy-path diffs
        policy_diffs = self._get_policy_diffs()
        
        # Transmit mode
        transmit_mode = os.getenv("RUN_MODE", "live")
        
        # Guard hits
        guard_hits = dict(self.guard_hits)
        
        return {
            "run_signature": run_signature,
            "intended_parents": intended_parents,
            "policy_diffs": policy_diffs,
            "transmit_mode": transmit_mode,
            "guard_hits": guard_hits,
            "parity_status": "ACTIVE" if policy_diffs == 0 else "DIVERGENT"
        }
    
    def _collect_integrity_metrics(self) -> Dict[str, Any]:
        """Collect integrity panel metrics."""
        logger.info("Collecting integrity metrics...")
        
        # Reconciliation diff
        recon_diff = self._get_reconciliation_diff()
        
        # Join coverage percentage
        coverage_pct = self._get_join_coverage()
        
        # Delay±1 SR sentinel
        delay_sentinel = self._get_delay_sentinel()
        
        return {
            "recon_diff": recon_diff,
            "coverage_pct": coverage_pct,
            "delay_sentinel": delay_sentinel,
            "integrity_status": "HEALTHY" if recon_diff <= 1e-4 and coverage_pct >= 95 else "DEGRADED"
        }
    
    def _collect_flow_metrics(self) -> Dict[str, Any]:
        """Collect flow panel metrics."""
        logger.info("Collecting flow metrics...")
        
        # Parent orders (15-min coalesced)
        parent_orders = self._get_parent_orders_stats()
        
        # Participation rates
        participation = self._get_participation_stats()
        
        # Queue carryover
        queue_carryover = self._get_queue_carryover()
        
        return {
            "parent_orders": parent_orders,
            "participation": participation,
            "queue_carryover": queue_carryover,
            "flow_status": "NORMAL" if parent_orders["p90"] <= 6 else "HIGH"
        }
    
    def _collect_cost_metrics(self) -> Dict[str, Any]:
        """Collect cost panel metrics."""
        logger.info("Collecting cost metrics...")
        
        # Cost statistics
        cost_stats = self._get_cost_stats()
        
        # Capacity shocks
        capacity_shocks = self._get_capacity_shocks()
        
        return {
            "cost_stats": cost_stats,
            "capacity_shocks": capacity_shocks,
            "cost_status": "CONTROLLED" if cost_stats["median"] <= 40 else "ELEVATED"
        }
    
    def _collect_risk_metrics(self) -> Dict[str, Any]:
        """Collect risk panel metrics."""
        logger.info("Collecting risk metrics...")
        
        # Intraday drawdown
        intraday_dd = self._get_intraday_drawdown()
        
        # 5D P&L
        pnl_5d = self._get_5d_pnl()
        
        # Rolling NW-Sharpe
        rolling_sharpe = self._get_rolling_sharpe()
        
        # CI-lo
        ci_lo = self._get_ci_lo()
        
        return {
            "intraday_dd": intraday_dd,
            "pnl_5d": pnl_5d,
            "rolling_sharpe": rolling_sharpe,
            "ci_lo": ci_lo,
            "risk_status": "ACCEPTABLE" if intraday_dd > -2.0 and ci_lo >= 1.0 else "ELEVATED"
        }
    
    def _compute_run_signature(self) -> str:
        """Compute run signature."""
        engine_sha = FROZEN_ARTIFACTS["ENGINE_SHA"]
        config_sha = FROZEN_ARTIFACTS["CONFIG_SHA"]
        container_digest = "sha256:abc123def456..."  # Would be actual
        requirements_hash = "sha256:def456ghi789..."  # Would be actual
        
        import hashlib
        combined = f"{engine_sha}{config_sha}{container_digest}{requirements_hash}"
        return hashlib.sha256(combined.encode()).hexdigest()
    
    def _get_intended_parents(self) -> Dict[str, Any]:
        """Get intended parent orders."""
        # Simulate intended parent orders
        return {
            "count": 3,
            "symbols": ["RELIANCE.NS", "TCS.NS", "HDFCBANK.NS"],
            "total_notional": 250000.0,
            "avg_notional": 83333.33
        }
    
    def _get_policy_diffs(self) -> int:
        """Get policy-path differences."""
        # Simulate policy differences (should be 0 for parity)
        return 0
    
    def _get_reconciliation_diff(self) -> float:
        """Get reconciliation difference."""
        # Simulate reconciliation diff (should be <= 1e-4)
        return 1e-5
    
    def _get_join_coverage(self) -> float:
        """Get join coverage percentage."""
        # Simulate join coverage (should be >= 95%)
        return 95.8
    
    def _get_delay_sentinel(self) -> Dict[str, Any]:
        """Get delay±1 SR sentinel status."""
        return {
            "status": "ACTIVE",
            "delay_plus_1_sharpe": 1.85,
            "base_sharpe": 1.80,
            "difference": 0.05,
            "threshold": 0.10,
            "within_threshold": True
        }
    
    def _get_parent_orders_stats(self) -> Dict[str, Any]:
        """Get parent orders statistics (15-min coalesced)."""
        # Simulate parent orders stats
        return {
            "p50": 2.0,
            "p90": 4.0,
            "max": 6.0,
            "current": 3,
            "coalesced_period": "15min"
        }
    
    def _get_participation_stats(self) -> Dict[str, Any]:
        """Get participation statistics."""
        # Simulate participation stats
        return {
            "current": 0.065,  # 6.5%
            "p95": 0.075,      # 7.5%
            "max": 0.125,      # 12.5%
            "adv_cap": 0.075   # 7.5%
        }
    
    def _get_queue_carryover(self) -> Dict[str, Any]:
        """Get queue carryover statistics."""
        # Simulate queue carryover
        return {
            "active": True,
            "carryover_count": 2,
            "carryover_symbols": ["INFY.NS", "WIPRO.NS"],
            "next_rebalance": "2025-10-27T10:00:00"
        }
    
    def _get_cost_stats(self) -> Dict[str, Any]:
        """Get cost statistics."""
        # Simulate cost stats
        return {
            "median": 35.0,    # bps
            "p90": 45.0,       # bps
            "max": 50.0,       # bps
            "floor": 5.0,      # bps
            "model_vs_realized": 0.95  # 95% of model
        }
    
    def _get_capacity_shocks(self) -> Dict[str, Any]:
        """Get capacity shock analysis."""
        # Simulate capacity shocks
        return {
            "plus_15_bps_impact": -0.02,  # -2% P&L impact
            "plus_30_bps_impact": -0.05,  # -5% P&L impact
            "tolerance": 0.05,            # 5% tolerance
            "within_tolerance": True
        }
    
    def _get_intraday_drawdown(self) -> float:
        """Get intraday drawdown."""
        # Simulate intraday DD (should be > -2%)
        return -0.5  # -0.5%
    
    def _get_5d_pnl(self) -> float:
        """Get 5-day P&L."""
        # Simulate 5D P&L (should be > -80 bps)
        return 15.0  # +15 bps
    
    def _get_rolling_sharpe(self) -> Dict[str, Any]:
        """Get rolling NW-Sharpe statistics."""
        # Simulate rolling Sharpe
        return {
            "20d": 1.65,
            "40d": 1.72,
            "60d": 1.68,
            "trend": "stable"
        }
    
    def _get_ci_lo(self) -> float:
        """Get CI-lo (confidence interval lower bound)."""
        # Simulate CI-lo (should be >= 1.0)
        return 1.25
    
    def _determine_overall_status(self, parity: Dict, integrity: Dict, flow: Dict, 
                                 cost: Dict, risk: Dict) -> str:
        """Determine overall dashboard status."""
        # Check for RED conditions
        if (risk["intraday_dd"] <= -2.0 or 
            risk["ci_lo"] < 1.0 or 
            integrity["recon_diff"] > 1e-4 or
            integrity["coverage_pct"] < 95):
            return "RED"
        
        # Check for YELLOW conditions
        if (flow["parent_orders"]["p90"] > 6 or
            cost["cost_stats"]["median"] > 40 or
            parity["policy_diffs"] > 0 or
            risk["pnl_5d"] < -50):
            return "YELLOW"
        
        return "GREEN"
    
    def generate_dashboard_html(self, metrics: DashboardMetrics) -> str:
        """Generate HTML dashboard."""
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Champion v2.1 Observability Dashboard</title>
    <meta http-equiv="refresh" content="30">
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
        .dashboard {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; }}
        .panel {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .panel h2 {{ margin-top: 0; color: #333; }}
        .status {{ padding: 10px; border-radius: 4px; margin: 10px 0; }}
        .status.GREEN {{ background-color: #d4edda; color: #155724; border: 1px solid #c3e6cb; }}
        .status.YELLOW {{ background-color: #fff3cd; color: #856404; border: 1px solid #ffeaa7; }}
        .status.RED {{ background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }}
        .metric {{ display: flex; justify-content: space-between; margin: 5px 0; }}
        .metric-label {{ font-weight: bold; }}
        .metric-value {{ color: #666; }}
        .timestamp {{ text-align: center; color: #666; margin-bottom: 20px; }}
    </style>
</head>
<body>
    <div class="timestamp">
        <h1>Champion v2.1 Observability Dashboard</h1>
        <p>Last Updated: {metrics.timestamp}</p>
        <div class="status {metrics.overall_status}">
            <strong>Overall Status: {metrics.overall_status}</strong>
        </div>
    </div>
    
    <div class="dashboard">
        <div class="panel">
            <h2>🔄 Parity Panel</h2>
            <div class="metric">
                <span class="metric-label">Run Signature:</span>
                <span class="metric-value">{metrics.parity_metrics['run_signature'][:16]}...</span>
            </div>
            <div class="metric">
                <span class="metric-label">Intended Parents:</span>
                <span class="metric-value">{metrics.parity_metrics['intended_parents']['count']}</span>
            </div>
            <div class="metric">
                <span class="metric-label">Policy Diffs:</span>
                <span class="metric-value">{metrics.parity_metrics['policy_diffs']}</span>
            </div>
            <div class="metric">
                <span class="metric-label">Transmit Mode:</span>
                <span class="metric-value">{metrics.parity_metrics['transmit_mode']}</span>
            </div>
            <div class="status {metrics.parity_metrics['parity_status']}">
                Parity Status: {metrics.parity_metrics['parity_status']}
            </div>
        </div>
        
        <div class="panel">
            <h2>🔒 Integrity Panel</h2>
            <div class="metric">
                <span class="metric-label">Recon Diff:</span>
                <span class="metric-value">{metrics.integrity_metrics['recon_diff']:.2e}</span>
            </div>
            <div class="metric">
                <span class="metric-label">Coverage %:</span>
                <span class="metric-value">{metrics.integrity_metrics['coverage_pct']:.1f}%</span>
            </div>
            <div class="metric">
                <span class="metric-label">Delay Sentinel:</span>
                <span class="metric-value">{metrics.integrity_metrics['delay_sentinel']['status']}</span>
            </div>
            <div class="status {metrics.integrity_metrics['integrity_status']}">
                Integrity Status: {metrics.integrity_metrics['integrity_status']}
            </div>
        </div>
        
        <div class="panel">
            <h2>📊 Flow Panel</h2>
            <div class="metric">
                <span class="metric-label">Parent Orders P50:</span>
                <span class="metric-value">{metrics.flow_metrics['parent_orders']['p50']}</span>
            </div>
            <div class="metric">
                <span class="metric-label">Parent Orders P90:</span>
                <span class="metric-value">{metrics.flow_metrics['parent_orders']['p90']}</span>
            </div>
            <div class="metric">
                <span class="metric-label">Participation:</span>
                <span class="metric-value">{metrics.flow_metrics['participation']['current']:.1%}</span>
            </div>
            <div class="metric">
                <span class="metric-label">Queue Carryover:</span>
                <span class="metric-value">{metrics.flow_metrics['queue_carryover']['carryover_count']}</span>
            </div>
            <div class="status {metrics.flow_metrics['flow_status']}">
                Flow Status: {metrics.flow_metrics['flow_status']}
            </div>
        </div>
        
        <div class="panel">
            <h2>💰 Costs Panel</h2>
            <div class="metric">
                <span class="metric-label">Costs Median:</span>
                <span class="metric-value">{metrics.cost_metrics['cost_stats']['median']:.1f} bps</span>
            </div>
            <div class="metric">
                <span class="metric-label">Costs P90:</span>
                <span class="metric-value">{metrics.cost_metrics['cost_stats']['p90']:.1f} bps</span>
            </div>
            <div class="metric">
                <span class="metric-label">Capacity +15 bps:</span>
                <span class="metric-value">{metrics.cost_metrics['capacity_shocks']['plus_15_bps_impact']:.1%}</span>
            </div>
            <div class="metric">
                <span class="metric-label">Capacity +30 bps:</span>
                <span class="metric-value">{metrics.cost_metrics['capacity_shocks']['plus_30_bps_impact']:.1%}</span>
            </div>
            <div class="status {metrics.cost_metrics['cost_status']}">
                Cost Status: {metrics.cost_metrics['cost_status']}
            </div>
        </div>
        
        <div class="panel">
            <h2>⚠️ Risk Panel</h2>
            <div class="metric">
                <span class="metric-label">Intraday DD:</span>
                <span class="metric-value">{metrics.risk_metrics['intraday_dd']:.1f}%</span>
            </div>
            <div class="metric">
                <span class="metric-label">5D P&L:</span>
                <span class="metric-value">{metrics.risk_metrics['pnl_5d']:.1f} bps</span>
            </div>
            <div class="metric">
                <span class="metric-label">NW-Sharpe 20D:</span>
                <span class="metric-value">{metrics.risk_metrics['rolling_sharpe']['20d']:.2f}</span>
            </div>
            <div class="metric">
                <span class="metric-label">CI-lo:</span>
                <span class="metric-value">{metrics.risk_metrics['ci_lo']:.2f}</span>
            </div>
            <div class="status {metrics.risk_metrics['risk_status']}">
                Risk Status: {metrics.risk_metrics['risk_status']}
            </div>
        </div>
    </div>
</body>
</html>
"""
        return html
    
    def run_dashboard_server(self, port: int = 8080, refresh_interval: int = 30):
        """Run dashboard server with auto-refresh."""
        import http.server
        import socketserver
        import threading
        
        class DashboardHandler(http.server.SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path == '/':
                    self.path = '/dashboard.html'
                return super().do_GET()
        
        def update_dashboard():
            while True:
                try:
                    metrics = self.collect_all_metrics()
                    html = self.generate_dashboard_html(metrics)
                    
                    with open('dashboard.html', 'w') as f:
                        f.write(html)
                    
                    logger.info(f"Dashboard updated: {metrics.overall_status}")
                    time.sleep(refresh_interval)
                    
                except Exception as e:
                    logger.error(f"Dashboard update error: {e}")
                    time.sleep(refresh_interval)
        
        # Start dashboard updater thread
        updater_thread = threading.Thread(target=update_dashboard, daemon=True)
        updater_thread.start()
        
        # Start HTTP server
        with socketserver.TCPServer(("", port), DashboardHandler) as httpd:
            logger.info(f"Dashboard server running on port {port}")
            logger.info(f"Open http://localhost:{port} to view dashboard")
            httpd.serve_forever()

def main():
    """Main dashboard application."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Observability Dashboard")
    parser.add_argument("--config", required=True, help="Configuration file path")
    parser.add_argument("--mode", choices=["single", "server"], default="single", help="Dashboard mode")
    parser.add_argument("--port", type=int, default=8080, help="Server port")
    parser.add_argument("--refresh", type=int, default=30, help="Refresh interval (seconds)")
    parser.add_argument("--output", help="Output HTML file path")
    
    args = parser.parse_args()
    
    # Initialize dashboard
    dashboard = ObservabilityDashboard(args.config)
    
    if args.mode == "single":
        # Single run
        metrics = dashboard.collect_all_metrics()
        html = dashboard.generate_dashboard_html(metrics)
        
        if args.output:
            with open(args.output, 'w') as f:
                f.write(html)
            logger.info(f"Dashboard saved to {args.output}")
        else:
            print(html)
    else:
        # Server mode
        dashboard.run_dashboard_server(args.port, args.refresh)

if __name__ == "__main__":
    main()

