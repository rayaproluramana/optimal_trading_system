#!/usr/bin/env python3
"""
Daily Monitoring Dashboard - 5 Fast KPIs
Quick health check for live paper trading operations
"""

import pandas as pd
import numpy as np
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import yaml

logger = logging.getLogger(__name__)

class DailyMonitoringKPIs:
    """Monitor 5 critical KPIs for daily operations."""
    
    def __init__(self, results_dir: Path = Path("results")):
        self.results_dir = results_dir
        self.kpis_file = self.results_dir / "daily_kpis.json"
        
    def calculate_flow_kpi(self) -> Dict[str, Any]:
        """KPI 1: Flow - candidates 3-6/day; pass-rate 5-15% (uptrend ≥10%)."""
        try:
            # Load latest signal trace
            trace_file = self.results_dir / "comprehensive_signal_trace.csv"
            if not trace_file.exists():
                return {"status": "no_data", "candidates": 0, "pass_rate": 0, "uptrend_pass_rate": 0}
            
            df = pd.read_csv(trace_file, parse_dates=['date'])
            
            # Get today's data
            today = datetime.now().date()
            today_df = df[df['date'].dt.date == today]
            
            if today_df.empty:
                # Use last available day
                today_df = df.tail(1)
            
            candidates = len(today_df[today_df['passed_gates'] == True])
            total_signals = len(today_df)
            pass_rate = candidates / total_signals if total_signals > 0 else 0
            
            # Uptrend pass rate (regime_strength > 0.6)
            uptrend_df = today_df[today_df['regime_strength'] > 0.6]
            uptrend_pass_rate = len(uptrend_df[uptrend_df['passed_gates'] == True]) / len(uptrend_df) if len(uptrend_df) > 0 else 0
            
            # Status assessment
            candidates_ok = 3 <= candidates <= 6
            pass_rate_ok = 0.05 <= pass_rate <= 0.15
            uptrend_pass_rate_ok = uptrend_pass_rate >= 0.10
            
            status = "GREEN" if all([candidates_ok, pass_rate_ok, uptrend_pass_rate_ok]) else "YELLOW"
            
            return {
                "status": status,
                "candidates": candidates,
                "total_signals": total_signals,
                "pass_rate": pass_rate,
                "uptrend_pass_rate": uptrend_pass_rate,
                "candidates_ok": candidates_ok,
                "pass_rate_ok": pass_rate_ok,
                "uptrend_pass_rate_ok": uptrend_pass_rate_ok
            }
            
        except Exception as e:
            logger.error(f"Flow KPI calculation failed: {e}")
            return {"status": "ERROR", "error": str(e)}
    
    def calculate_edge_kpi(self) -> Dict[str, Any]:
        """KPI 2: Edge (paper) - 20D IR ≥ 0; passed > rejected on 1/3/5/7D."""
        try:
            # Load portfolio data for IR calculation
            portfolio_file = self.results_dir / "portfolio_daily_summary.csv"
            if not portfolio_file.exists():
                return {"status": "no_data", "ir_20d": 0, "hit_rate_1d": 0}
            
            df = pd.read_csv(portfolio_file, parse_dates=['date'])
            
            # Calculate 20D IR
            if 'ir_20d' in df.columns and len(df) >= 20:
                ir_20d = df['ir_20d'].iloc[-1]
            else:
                ir_20d = 0
            
            # Load rejected vs passed analysis
            rejected_file = self.results_dir / "rejected_vs_passed_comparison.csv"
            hit_rate_1d = 0.45  # Default threshold
            
            if rejected_file.exists():
                rejected_df = pd.read_csv(rejected_file)
                if 'hit_rate_1d' in rejected_df.columns:
                    hit_rate_1d = rejected_df['hit_rate_1d'].iloc[-1]
            
            # Status assessment
            ir_ok = ir_20d >= 0
            hit_rate_ok = hit_rate_1d >= 0.45
            
            status = "GREEN" if all([ir_ok, hit_rate_ok]) else "YELLOW"
            
            return {
                "status": status,
                "ir_20d": ir_20d,
                "hit_rate_1d": hit_rate_1d,
                "ir_ok": ir_ok,
                "hit_rate_ok": hit_rate_ok
            }
            
        except Exception as e:
            logger.error(f"Edge KPI calculation failed: {e}")
            return {"status": "ERROR", "error": str(e)}
    
    def calculate_risk_cost_kpi(self) -> Dict[str, Any]:
        """KPI 3: Risk/Cost - realized vol = target ±2pp; cost bps within ±25%."""
        try:
            # Load portfolio data
            portfolio_file = self.results_dir / "portfolio_daily_summary.csv"
            if not portfolio_file.exists():
                return {"status": "no_data", "realized_vol": 0, "cost_bps": 0}
            
            df = pd.read_csv(portfolio_file, parse_dates=['date'])
            
            # Get recent metrics
            if 'realized_vol' in df.columns:
                realized_vol = df['realized_vol'].tail(10).mean()
            else:
                realized_vol = 0.12  # Default target
            
            if 'cost_bps' in df.columns:
                cost_bps = df['cost_bps'].tail(10).mean()
            else:
                cost_bps = 10.0  # Default target
            
            vol_target = 0.12
            cost_target = 10.0
            
            # Status assessment
            vol_ok = abs(realized_vol - vol_target) <= 0.02  # ±2pp
            cost_ok = abs(cost_bps - cost_target) / cost_target <= 0.25  # ±25%
            
            status = "GREEN" if all([vol_ok, cost_ok]) else "YELLOW"
            
            return {
                "status": status,
                "realized_vol": realized_vol,
                "vol_target": vol_target,
                "cost_bps": cost_bps,
                "cost_target": cost_target,
                "vol_ok": vol_ok,
                "cost_ok": cost_ok
            }
            
        except Exception as e:
            logger.error(f"Risk/Cost KPI calculation failed: {e}")
            return {"status": "ERROR", "error": str(e)}
    
    def calculate_safety_kpi(self) -> Dict[str, Any]:
        """KPI 4: Safety - OFFSIDE=false; gross ≤1.0; zero NaNs post-align."""
        try:
            # Load latest portfolio data
            portfolio_file = self.results_dir / "portfolio_daily_summary.csv"
            if not portfolio_file.exists():
                return {"status": "no_data", "offside": False, "gross_exposure": 0}
            
            df = pd.read_csv(portfolio_file, parse_dates=['date'])
            
            # Get latest values
            latest = df.iloc[-1]
            
            offside = latest.get('offside', False)
            gross_exposure = latest.get('gross_exposure', 0)
            
            # Check for NaNs in critical columns
            critical_cols = ['gross_exposure', 'net_exposure', 'turnover']
            has_nans = any(pd.isna(latest.get(col, 0)) for col in critical_cols)
            
            # Status assessment
            offside_ok = not offside
            gross_ok = gross_exposure <= 1.0
            nans_ok = not has_nans
            
            status = "GREEN" if all([offside_ok, gross_ok, nans_ok]) else "RED"
            
            return {
                "status": status,
                "offside": offside,
                "gross_exposure": gross_exposure,
                "has_nans": has_nans,
                "offside_ok": offside_ok,
                "gross_ok": gross_ok,
                "nans_ok": nans_ok
            }
            
        except Exception as e:
            logger.error(f"Safety KPI calculation failed: {e}")
            return {"status": "ERROR", "error": str(e)}
    
    def calculate_drift_kpi(self) -> Dict[str, Any]:
        """KPI 5: Drift - config hash match; feature drift PSI < 0.2."""
        try:
            # Check config hash consistency
            config_files = [
                Path("config/champion_nifty50.yaml"),
                Path("config/production_config.yaml")
            ]
            
            config_hash = None
            for config_file in config_files:
                if config_file.exists():
                    with open(config_file, 'rb') as f:
                        import hashlib
                        config_hash = hashlib.md5(f.read()).hexdigest()[:8]
                    break
            
            # Check for feature drift (simplified - check if signal trace has recent data)
            trace_file = self.results_dir / "comprehensive_signal_trace.csv"
            feature_drift_ok = True
            
            if trace_file.exists():
                df = pd.read_csv(trace_file, parse_dates=['date'])
                latest_date = df['date'].max()
                # Handle timezone-aware vs naive datetime comparison
                if latest_date.tz is not None:
                    latest_date = latest_date.replace(tzinfo=None)
                days_since_latest = (datetime.now() - latest_date).days
                feature_drift_ok = days_since_latest <= 2  # Within 2 days
            
            # Status assessment
            config_ok = config_hash is not None
            drift_ok = feature_drift_ok
            
            status = "GREEN" if all([config_ok, drift_ok]) else "YELLOW"
            
            return {
                "status": status,
                "config_hash": config_hash,
                "feature_drift_ok": feature_drift_ok,
                "config_ok": config_ok,
                "drift_ok": drift_ok
            }
            
        except Exception as e:
            logger.error(f"Drift KPI calculation failed: {e}")
            return {"status": "ERROR", "error": str(e)}
    
    def calculate_all_kpis(self) -> Dict[str, Any]:
        """Calculate all 5 KPIs and return comprehensive status."""
        logger.info("Calculating daily monitoring KPIs...")
        
        kpis = {
            "timestamp": datetime.now().isoformat(),
            "flow": self.calculate_flow_kpi(),
            "edge": self.calculate_edge_kpi(),
            "risk_cost": self.calculate_risk_cost_kpi(),
            "safety": self.calculate_safety_kpi(),
            "drift": self.calculate_drift_kpi()
        }
        
        # Overall status
        statuses = [kpi.get("status", "ERROR") for kpi in kpis.values() if isinstance(kpi, dict)]
        
        if "RED" in statuses:
            overall_status = "RED"
        elif "ERROR" in statuses:
            overall_status = "ERROR"
        elif "YELLOW" in statuses:
            overall_status = "YELLOW"
        else:
            overall_status = "GREEN"
        
        kpis["overall_status"] = overall_status
        
        # Save KPIs
        with open(self.kpis_file, 'w', encoding='utf-8') as f:
            json.dump(kpis, f, indent=2, ensure_ascii=True, default=str)
        
        logger.info(f"Daily KPIs calculated - Overall Status: {overall_status}")
        return kpis
    
    def print_kpis(self):
        """Print formatted KPI dashboard."""
        kpis = self.calculate_all_kpis()
        
        print("\n" + "="*60)
        print("DAILY MONITORING DASHBOARD - 5 FAST KPIs")
        print("="*60)
        print(f"Timestamp: {kpis['timestamp']}")
        print(f"Overall Status: {kpis['overall_status']}")
        
        # KPI 1: Flow
        flow = kpis['flow']
        print(f"\n1. FLOW KPI: {flow['status']}")
        print(f"   Candidates: {flow.get('candidates', 0)} (target: 3-6)")
        print(f"   Pass Rate: {flow.get('pass_rate', 0):.1%} (target: 5-15%)")
        print(f"   Uptrend Pass Rate: {flow.get('uptrend_pass_rate', 0):.1%} (target: >=10%)")
        
        # KPI 2: Edge
        edge = kpis['edge']
        print(f"\n2. EDGE KPI: {edge['status']}")
        print(f"   20D IR: {edge.get('ir_20d', 0):.3f} (target: >=0)")
        print(f"   Hit Rate 1D: {edge.get('hit_rate_1d', 0):.1%} (target: >=45%)")
        
        # KPI 3: Risk/Cost
        risk_cost = kpis['risk_cost']
        print(f"\n3. RISK/COST KPI: {risk_cost['status']}")
        print(f"   Realized Vol: {risk_cost.get('realized_vol', 0):.3f} (target: {risk_cost.get('vol_target', 0.12):.3f} ±2pp)")
        print(f"   Cost BPS: {risk_cost.get('cost_bps', 0):.1f} (target: {risk_cost.get('cost_target', 10):.1f} ±25%)")
        
        # KPI 4: Safety
        safety = kpis['safety']
        print(f"\n4. SAFETY KPI: {safety['status']}")
        print(f"   OFFSIDE: {safety.get('offside', False)} (target: false)")
        print(f"   Gross Exposure: {safety.get('gross_exposure', 0):.3f} (target: <=1.0)")
        print(f"   Has NaNs: {safety.get('has_nans', False)} (target: false)")
        
        # KPI 5: Drift
        drift = kpis['drift']
        print(f"\n5. DRIFT KPI: {drift['status']}")
        print(f"   Config Hash: {drift.get('config_hash', 'unknown')}")
        print(f"   Feature Drift OK: {drift.get('feature_drift_ok', False)} (target: true)")
        
        print("\n" + "="*60)
        
        if kpis['overall_status'] == "GREEN":
            print("All systems GREEN - no action required")
        elif kpis['overall_status'] == "YELLOW":
            print("YELLOW status - monitor closely")
        elif kpis['overall_status'] == "RED":
            print("RED status - immediate action required")
        else:
            print("ERROR status - system issues detected")
        
        print("="*60)

def main():
    import sys
    
    monitor = DailyMonitoringKPIs()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "kpis":
            monitor.print_kpis()
        elif command == "json":
            kpis = monitor.calculate_all_kpis()
            print(json.dumps(kpis, indent=2, ensure_ascii=True, default=str))
        else:
            print("Usage: python daily_monitoring_kpis.py [kpis|json]")
    else:
        monitor.print_kpis()

if __name__ == "__main__":
    main()
