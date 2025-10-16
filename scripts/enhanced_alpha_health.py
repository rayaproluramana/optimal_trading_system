#!/usr/bin/env python3
"""
Enhanced Alpha Health Monitor - Comprehensive alpha optimization dashboard
Integrates Dynamic K, FDR gating, HAR-RV, and execution metrics.
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Import our alpha enhancement modules
from dynamic_k import dynamic_k_analysis
from fdr_gate import fdr_gate_analysis
from har_rv import har_rv_analysis, execution_timing_analysis

class EnhancedAlphaHealthMonitor:
    """Enhanced Alpha Health Monitoring with optimization components"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._default_config()
        self.health_status = {}
        
    def _default_config(self) -> Dict[str, Any]:
        """Default configuration for enhanced monitoring"""
        return {
            "dynamic_k": {
                "cost_bps": 5,
                "k_min": 5,
                "k_max": 60
            },
            "fdr_gate": {
                "q": 0.10
            },
            "har_rv": {
                "wD": 1,
                "wW": 5,
                "wM": 22,
                "vol_threshold": 0.25
            },
            "execution_slos": {
                "max_shortfall_bps": 10,
                "max_impact_bps": 7
            }
        }
    
    def check_dynamic_k(self, signals_df: pd.DataFrame) -> Dict[str, Any]:
        """Check dynamic K selection status"""
        try:
            if len(signals_df) == 0:
                return {"status": "⚠️", "error": "No signals data"}
            
            analysis = dynamic_k_analysis(
                signals_df,
                cost_bps=self.config["dynamic_k"]["cost_bps"],
                k_min=self.config["dynamic_k"]["k_min"],
                k_max=self.config["dynamic_k"]["k_max"]
            )
            
            if "error" in analysis:
                return {"status": "❌", "error": analysis["error"]}
            
            # Determine status based on performance
            ev_positive = analysis["total_ev"] > 0
            improvement_significant = analysis["improvement_pct"] > 5
            
            status = "✅" if ev_positive and improvement_significant else ("⚠️" if ev_positive else "❌")
            
            return {
                "status": status,
                "optimal_k": analysis["optimal_k"],
                "total_ev": analysis["total_ev"],
                "ev_improvement": analysis["ev_improvement"],
                "improvement_pct": analysis["improvement_pct"],
                "selection_rate": analysis["selection_rate"]
            }
        except Exception as e:
            return {"status": "❌", "error": str(e)}
    
    def check_fdr_gating(self, factor_pvals: Dict[str, float]) -> Dict[str, Any]:
        """Check FDR gating status"""
        try:
            if not factor_pvals:
                return {"status": "⚠️", "error": "No factor p-values"}
            
            analysis = fdr_gate_analysis(factor_pvals, q=self.config["fdr_gate"]["q"])
            
            if "error" in analysis:
                return {"status": "❌", "error": analysis["error"]}
            
            # Determine status
            significant_factors = analysis["significant_count"]
            rejection_rate = analysis["rejection_rate"]
            
            if significant_factors >= 3 and rejection_rate >= 0.3:
                status = "✅"
            elif significant_factors >= 1 and rejection_rate >= 0.1:
                status = "⚠️"
            else:
                status = "❌"
            
            return {
                "status": status,
                "significant_factors": analysis["significant_factors"],
                "significant_count": significant_factors,
                "rejection_rate": rejection_rate,
                "fdr_level": analysis["fdr_level"]
            }
        except Exception as e:
            return {"status": "❌", "error": str(e)}
    
    def check_har_rv(self, price_data: pd.DataFrame) -> Dict[str, Any]:
        """Check HAR-RV volatility forecasting"""
        try:
            if len(price_data) == 0:
                return {"status": "⚠️", "error": "No price data"}
            
            analysis = har_rv_analysis(price_data)
            
            if "error" in analysis:
                return {"status": "❌", "error": analysis["error"]}
            
            # Execution timing analysis
            timing = execution_timing_analysis(
                analysis["rv_forecast"], 
                self.config["har_rv"]["vol_threshold"]
            )
            
            # Determine status
            current_scaling = analysis["current_scaling"]
            vol_forecast = analysis["mean_vol_forecast"]
            
            if 0.5 <= current_scaling <= 2.0 and vol_forecast <= 0.30:
                status = "✅"
            elif 0.2 <= current_scaling <= 3.0 and vol_forecast <= 0.40:
                status = "⚠️"
            else:
                status = "❌"
            
            return {
                "status": status,
                "current_scaling": current_scaling,
                "vol_forecast": vol_forecast,
                "high_vol_fraction": timing["high_vol_fraction"],
                "size_reduction_recommended": timing["size_reduction_recommended"],
                "reduce_size_days": timing["reduce_size_days"]
            }
        except Exception as e:
            return {"status": "❌", "error": str(e)}
    
    def check_execution_slos(self, execution_data: pd.DataFrame) -> Dict[str, Any]:
        """Check execution SLOs"""
        try:
            if len(execution_data) == 0:
                return {"status": "⚠️", "error": "No execution data"}
            
            # Calculate execution metrics
            median_shortfall = execution_data.get("shortfall_bps", pd.Series([0])).median()
            median_impact = execution_data.get("impact_bps", pd.Series([0])).median()
            
            # Check SLOs
            shortfall_ok = median_shortfall <= self.config["execution_slos"]["max_shortfall_bps"]
            impact_ok = median_impact <= self.config["execution_slos"]["max_impact_bps"]
            
            status = "✅" if shortfall_ok and impact_ok else ("⚠️" if shortfall_ok or impact_ok else "❌")
            
            return {
                "status": status,
                "median_shortfall_bps": float(median_shortfall),
                "median_impact_bps": float(median_impact),
                "shortfall_ok": shortfall_ok,
                "impact_ok": impact_ok,
                "within_bands": shortfall_ok and impact_ok
            }
        except Exception as e:
            return {"status": "❌", "error": str(e)}
    
    def generate_enhanced_health_summary(self, 
                                       signals_df: pd.DataFrame = None,
                                       factor_pvals: Dict[str, float] = None,
                                       price_data: pd.DataFrame = None,
                                       execution_data: pd.DataFrame = None) -> Dict[str, Any]:
        """Generate comprehensive enhanced alpha health summary"""
        
        # Run all enhanced health checks
        enhanced_checks = {
            "dynamic_k": self.check_dynamic_k(signals_df) if signals_df is not None else {"status": "⚠️", "error": "No signals data"},
            "fdr_gating": self.check_fdr_gating(factor_pvals) if factor_pvals else {"status": "⚠️", "error": "No factor p-values"},
            "har_rv": self.check_har_rv(price_data) if price_data is not None else {"status": "⚠️", "error": "No price data"},
            "execution_slos": self.check_execution_slos(execution_data) if execution_data is not None else {"status": "⚠️", "error": "No execution data"}
        }
        
        # Calculate overall health score
        status_scores = {"✅": 1, "⚠️": 0.5, "❌": 0}
        total_score = sum(status_scores.get(check.get("status", "❌"), 0) for check in enhanced_checks.values())
        max_score = len(enhanced_checks)
        health_percentage = (total_score / max_score) * 100
        
        # Determine overall status
        if health_percentage >= 80:
            overall_status = "✅ HEALTHY"
        elif health_percentage >= 60:
            overall_status = "⚠️ CAUTION"
        else:
            overall_status = "❌ CRITICAL"
        
        # Compile summary
        summary = {
            "timestamp": pd.Timestamp.now().isoformat(),
            "overall_status": overall_status,
            "health_percentage": health_percentage,
            "enhanced_checks": enhanced_checks,
            "alerts": [],
            "recommendations": []
        }
        
        # Generate alerts and recommendations
        for check_name, check_result in enhanced_checks.items():
            if check_result.get("status") == "❌":
                summary["alerts"].append(f"CRITICAL: {check_name.upper()} failing")
            elif check_result.get("status") == "⚠️":
                summary["alerts"].append(f"WARNING: {check_name.upper()} needs attention")
        
        # Add specific recommendations
        if enhanced_checks["dynamic_k"].get("status") == "❌":
            summary["recommendations"].append("Optimize signal selection and EV thresholds")
        
        if enhanced_checks["fdr_gating"].get("status") == "❌":
            summary["recommendations"].append("Review factor significance and FDR threshold")
        
        if enhanced_checks["har_rv"].get("status") == "❌":
            summary["recommendations"].append("Adjust volatility forecasting and position sizing")
        
        if enhanced_checks["execution_slos"].get("status") == "❌":
            summary["recommendations"].append("Improve execution quality and reduce costs")
        
        return summary
    
    def format_enhanced_runbook_block(self, summary: Dict[str, Any]) -> str:
        """Format enhanced health summary for runbook inclusion"""
        
        dk = summary["enhanced_checks"]["dynamic_k"]
        fdr = summary["enhanced_checks"]["fdr_gating"]
        har = summary["enhanced_checks"]["har_rv"]
        exec_slos = summary["enhanced_checks"]["execution_slos"]
        
        runbook_text = f"""
## 📊 ENHANCED ALPHA HEALTH DASHBOARD

**Overall Status: {summary['overall_status']} ({summary['health_percentage']:.0f}%)**

### Dynamic K Selection {dk.get('status', '❌')}
- K* = {dk.get('optimal_k', 'N/A')}
- EV@K*: {dk.get('total_ev', 0):.6f}
- Improvement: {dk.get('improvement_pct', 0):.1f}%

### FDR Factor Gating {fdr.get('status', '❌')}
- Kept Factors: {', '.join(fdr.get('significant_factors', [])[:5])}
- Count: {fdr.get('significant_count', 0)} (q={fdr.get('fdr_level', 0.10):.0%})
- Rejection Rate: {fdr.get('rejection_rate', 0):.1%}

### HAR-RV Volatility {har.get('status', '❌')}
- RV Forecast: {har.get('vol_forecast', 0):.2%}
- TE Scaler: {har.get('current_scaling', 1.0):.2f}
- High Vol Days: {har.get('reduce_size_days', 0)}

### Execution SLOs {exec_slos.get('status', '❌')}
- Median Shortfall: {exec_slos.get('median_shortfall_bps', 0):.1f} bps
- Median Impact: {exec_slos.get('median_impact_bps', 0):.1f} bps
- Within Bands: {'✅' if exec_slos.get('within_bands', False) else '❌'}

### 🚨 Active Alerts
{chr(10).join('- ' + alert for alert in summary.get('alerts', []))}

### 💡 Recommendations  
{chr(10).join('- ' + rec for rec in summary.get('recommendations', []))}
"""
        return runbook_text

def demo_enhanced_alpha_health():
    """Demonstrate enhanced alpha health monitoring"""
    print("=== Enhanced Alpha Health Monitor Demo ===")
    
    # Initialize monitor
    monitor = EnhancedAlphaHealthMonitor()
    
    # Generate sample data
    np.random.seed(42)
    
    # Sample signals data
    n_signals = 100
    signals_df = pd.DataFrame({
        'signal_id': range(n_signals),
        'p_hat': np.random.beta(2, 3, n_signals),
        'exp_abs_pnl': np.random.lognormal(-3, 0.5, n_signals)
    })
    
    # Sample factor p-values
    factor_pvals = {
        "momentum": 0.02,
        "mean_reversion": 0.15,
        "quality": 0.03,
        "volatility": 0.25,
        "size": 0.08
    }
    
    # Sample price data
    n_days = 252
    returns = np.random.normal(0, 0.02, n_days)
    prices = 100 * np.cumprod(1 + returns)
    
    price_data = pd.DataFrame({
        'date': pd.date_range('2023-01-01', periods=n_days),
        'high': prices * 1.01,
        'low': prices * 0.99,
        'close': prices
    })
    
    # Sample execution data
    execution_data = pd.DataFrame({
        'shortfall_bps': np.random.normal(5, 3, 50),
        'impact_bps': np.random.normal(4, 2, 50)
    })
    
    print(f"Generated sample data:")
    print(f"  Signals: {len(signals_df)}")
    print(f"  Factors: {len(factor_pvals)}")
    print(f"  Price data: {len(price_data)} days")
    print(f"  Execution data: {len(execution_data)} trades")
    
    # Generate enhanced health summary
    summary = monitor.generate_enhanced_health_summary(
        signals_df, factor_pvals, price_data, execution_data
    )
    
    print(f"\nEnhanced Health Summary:")
    print(f"Overall Status: {summary['overall_status']}")
    print(f"Health Percentage: {summary['health_percentage']:.0f}%")
    
    print(f"\nEnhanced Checks:")
    for check_name, result in summary['enhanced_checks'].items():
        status = result.get('status', '❌')
        print(f"  {check_name}: {status}")
    
    if summary['alerts']:
        print(f"\nAlerts:")
        for alert in summary['alerts']:
            print(f"  - {alert}")
    
    if summary['recommendations']:
        print(f"\nRecommendations:")
        for rec in summary['recommendations']:
            print(f"  - {rec}")
    
    # Format runbook block
    runbook_block = monitor.format_enhanced_runbook_block(summary)
    print(f"\nEnhanced Runbook Block Generated:")
    print(runbook_block[:800] + "..." if len(runbook_block) > 800 else runbook_block)
    
    print("\nEnhanced Alpha Health Monitor ready! ✓")

if __name__ == "__main__":
    demo_enhanced_alpha_health()




