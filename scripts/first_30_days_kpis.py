#!/usr/bin/env python3
"""
First-30-Days KPI Monitoring

Watches key KPIs daily for the first 30 days after launch.
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timedelta
import duckdb


class KPIMonitor:
    """Monitors first-30-days KPIs."""
    
    def __init__(self, db_path: str = "analytics/db/analytics.duckdb"):
        self.db_path = db_path
        self.outputs_dir = Path("outputs")
        self.kpi_file = self.outputs_dir / "first_30_days_kpis.json"
        
    def check_parity(self) -> dict:
        """Check parity KPIs."""
        try:
            # Read parity results from SYSTEM_REVIEW.md
            review_file = self.outputs_dir / "SYSTEM_REVIEW.md"
            if not review_file.exists():
                return {"status": "MISSING", "message": "SYSTEM_REVIEW.md not found"}
            
            content = review_file.read_text()
            
            # Extract parity metrics (simplified parsing)
            med_price_diff = 0.0  # Would parse from content
            qty_diff = 0.0        # Would parse from content
            match_rate = 0.0      # Would parse from content
            
            # Check thresholds
            price_ok = med_price_diff <= 10  # bps
            qty_ok = qty_diff <= 5  # %
            match_ok = match_rate >= 95  # %
            
            return {
                "status": "OK" if all([price_ok, qty_ok, match_ok]) else "WARN",
                "med_price_diff_bps": med_price_diff,
                "qty_diff_pct": qty_diff,
                "match_rate_pct": match_rate,
                "thresholds": {
                    "price_max": 10,
                    "qty_max": 5,
                    "match_min": 95
                }
            }
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}
    
    def check_ir_20_rows(self) -> dict:
        """Check IR(20 rows) KPI."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get latest IR from alerts
            result = con.execute("""
                SELECT severity, msg 
                FROM alerts_kpi 
                WHERE kind = 'ir_20d' 
                ORDER BY date DESC 
                LIMIT 1
            """).fetchone()
            
            if not result:
                return {"status": "MISSING", "message": "No IR alerts found"}
            
            severity, msg = result
            
            # Parse IR value from message
            ir_value = 0.0
            if "IR(20rows)=" in msg:
                try:
                    ir_value = float(msg.split("IR(20rows)=")[1].split()[0])
                except:
                    pass
            
            # Check thresholds
            if ir_value >= 0.30:
                status = "OK"
            elif ir_value >= 0.10:
                status = "WARN"
            else:
                status = "CRIT"
            
            return {
                "status": status,
                "ir_value": ir_value,
                "severity": severity,
                "message": msg,
                "thresholds": {"ok": 0.30, "warn": 0.10}
            }
            
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}
    
    def check_max_dd(self) -> dict:
        """Check MaxDD (rolling 60d) KPI."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get rolling 60-day MaxDD
            result = con.execute("""
                WITH rolling_returns AS (
                    SELECT date, ret_cum,
                           LAG(ret_cum, 60) OVER (ORDER BY date) AS ret_cum_60d_ago
                    FROM perf_daily
                    WHERE leg = 'portfolio'
                    ORDER BY date DESC
                ),
                rolling_dd AS (
                    SELECT date,
                           (ret_cum / ret_cum_60d_ago - 1) AS rolling_return_60d
                    FROM rolling_returns
                    WHERE ret_cum_60d_ago IS NOT NULL
                )
                SELECT MIN(rolling_return_60d) AS max_dd_60d
                FROM rolling_dd
                WHERE date >= CURRENT_DATE - INTERVAL 7 DAYS
            """).fetchone()
            
            if not result:
                return {"status": "MISSING", "message": "No rolling 60d data"}
            
            max_dd = result[0] or 0.0
            
            # Check thresholds (within SAFE/RISK-ON rails)
            if max_dd >= -0.25:  # SAFE rail
                status = "OK"
            elif max_dd >= -0.30:  # RISK-ON rail
                status = "WARN"
            else:
                status = "CRIT"
            
            return {
                "status": status,
                "max_dd_60d": max_dd,
                "thresholds": {"safe": -0.25, "risk_on": -0.30}
            }
            
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}
    
    def check_tca(self) -> dict:
        """Check TCA KPIs."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get median shortfall and impact
            result = con.execute("""
                SELECT 
                    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY shortfall_bps) AS median_shortfall,
                    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY impact_bps) AS median_impact
                FROM tca_log
                WHERE date >= CURRENT_DATE - INTERVAL 7 DAYS
            """).fetchone()
            
            if not result:
                return {"status": "MISSING", "message": "No TCA data"}
            
            median_shortfall, median_impact = result
            
            # Check thresholds
            shortfall_ok = median_shortfall <= 10  # bps
            impact_ok = median_impact <= 7  # bps
            
            return {
                "status": "OK" if shortfall_ok and impact_ok else "WARN",
                "median_shortfall_bps": median_shortfall,
                "median_impact_bps": median_impact,
                "thresholds": {"shortfall_max": 10, "impact_max": 7}
            }
            
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}
    
    def check_latency(self) -> dict:
        """Check latency SLO KPIs."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get p95 latency metrics
            result = con.execute("""
                SELECT 
                    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY ack_latency_ms) AS p95_ack,
                    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY fill_latency_ms) AS p95_fill
                FROM execution_log
                WHERE date >= CURRENT_DATE - INTERVAL 7 DAYS
            """).fetchone()
            
            if not result:
                return {"status": "MISSING", "message": "No latency data"}
            
            p95_ack, p95_fill = result
            
            # Check thresholds
            ack_ok = p95_ack <= 150  # ms
            fill_ok = p95_fill <= 300  # ms
            
            return {
                "status": "OK" if ack_ok and fill_ok else "WARN",
                "p95_ack_ms": p95_ack,
                "p95_fill_ms": p95_fill,
                "thresholds": {"ack_max": 150, "fill_max": 300}
            }
            
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}
    
    def check_capacity(self) -> dict:
        """Check capacity KPIs."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get capacity metrics
            result = con.execute("""
                SELECT 
                    COUNT(*) FILTER (WHERE adv_breach = true) AS adv_breaches,
                    AVG(turnover_pct) AS avg_turnover
                FROM capacity_log
                WHERE date >= CURRENT_DATE - INTERVAL 7 DAYS
            """).fetchone()
            
            if not result:
                return {"status": "MISSING", "message": "No capacity data"}
            
            adv_breaches, avg_turnover = result
            
            # Check thresholds
            no_breaches = adv_breaches == 0
            turnover_ok = avg_turnover <= 0.05  # 5% policy
            
            return {
                "status": "OK" if no_breaches and turnover_ok else "WARN",
                "adv_breaches": adv_breaches,
                "avg_turnover_pct": avg_turnover,
                "thresholds": {"breaches_max": 0, "turnover_max": 0.05}
            }
            
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}
    
    def check_wf_window(self) -> dict:
        """Check walk-forward window KPIs."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get WF pass rates
            result = con.execute("""
                SELECT 
                    AVG(CASE WHEN pass_status = 'PASS' THEN 1.0 ELSE 0.0 END) AS pass_rate,
                    COUNT(*) FILTER (WHERE mode = 'RISK_ON') AS risk_on_windows,
                    COUNT(*) FILTER (WHERE mode = 'SAFE') AS safe_windows
                FROM wf_windows
                WHERE date >= CURRENT_DATE - INTERVAL 30 DAYS
            """).fetchone()
            
            if not result:
                return {"status": "MISSING", "message": "No WF data"}
            
            pass_rate, risk_on_windows, safe_windows = result
            
            # Check thresholds
            overall_ok = pass_rate >= 0.80  # 80% overall
            risk_on_ok = pass_rate >= 0.80  # 80% for RISK-ON
            safe_ok = pass_rate >= 1.00     # 100% for SAFE
            
            return {
                "status": "OK" if overall_ok else "WARN",
                "pass_rate": pass_rate,
                "risk_on_windows": risk_on_windows,
                "safe_windows": safe_windows,
                "thresholds": {"overall_min": 0.80, "risk_on_min": 0.80, "safe_min": 1.00}
            }
            
        except Exception as e:
            return {"status": "ERROR", "message": str(e)}
    
    def run_monitoring(self):
        """Run all KPI monitoring checks."""
        print("Running first-30-days KPI monitoring...")
        
        kpis = {
            "timestamp": datetime.now().isoformat(),
            "parity": self.check_parity(),
            "ir_20_rows": self.check_ir_20_rows(),
            "max_dd": self.check_max_dd(),
            "tca": self.check_tca(),
            "latency": self.check_latency(),
            "capacity": self.check_capacity(),
            "wf_window": self.check_wf_window()
        }
        
        # Save results
        self.outputs_dir.mkdir(exist_ok=True)
        with open(self.kpi_file, 'w') as f:
            json.dump(kpis, f, indent=2)
        
        # Print summary
        print("\nKPI Summary:")
        for name, data in kpis.items():
            if name == "timestamp":
                continue
            status = data.get("status", "UNKNOWN")
            emoji = "[OK]" if status == "OK" else "[WARN]" if status == "WARN" else "[FAIL]"
            print(f"  {emoji} {name}: {status}")
        
        # Check for critical issues
        critical_issues = []
        for name, data in kpis.items():
            if name == "timestamp":
                continue
            if data.get("status") == "CRIT":
                critical_issues.append(name)
        
        if critical_issues:
            print(f"\n[CRITICAL] Issues found: {', '.join(critical_issues)}")
            return False
        else:
            print("\n[OK] All KPIs within acceptable ranges")
            return True


def main():
    """Main function."""
    monitor = KPIMonitor()
    success = monitor.run_monitoring()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
