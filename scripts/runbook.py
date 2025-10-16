#!/usr/bin/env python3
"""
Daily Runbook Emitter
Generate comprehensive daily operational reports
"""

from datetime import datetime
import json
from pathlib import Path
from typing import Dict, Any
import warnings
warnings.filterwarnings('ignore')

def emit_runbook(summary: Dict[str, Any], path: str = "outputs/RUNBOOK.md"):
    """
    Emit daily runbook with operational summary
    
    Args:
        summary: Dictionary with operational summary:
            - model_ver: Model version
            - data_ver: Data version
            - state: Risk state (GREEN/AMBER/RED)
            - risk_budget: Current risk budget
            - exposures: Portfolio exposures
            - kpis: Key performance indicators (dd, ulcer, es95, brier, psi)
            - orders_n: Number of orders
            - fills_n: Number of fills
            - tca_stats: TCA statistics
        path: Output file path
    """
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, "w") as f:
        f.write(f"# Daily Runbook {datetime.utcnow().strftime('%Y-%m-%d')}\n\n")
        
        # Header information
        f.write(f"- **State**: {summary['state']} | **Risk Budget**: {summary['risk_budget']:.2%}\n")
        f.write(f"- **Model/Data**: {summary['model_ver']} / {summary['data_ver']}\n")
        
        # KPIs
        kpis = summary['kpis']
        f.write(f"- **KPIs**: DD {kpis['dd']:.1%}, ES95 {kpis['es95']:.1%}, "
                f"Brier {kpis['brier']:.3f}, PSI {kpis['psi']:.2f}\n")
        
        # Trading activity
        f.write(f"- **Orders**: {summary['orders_n']} | **Fills**: {summary['fills_n']}\n")
        
        # Exposures
        exposures = summary['exposures']
        f.write(f"- **Exposures**: {exposures}\n")
        
        # TCA stats
        tca_stats = summary['tca_stats']
        f.write(f"- **TCA**: {tca_stats}\n\n")
        
        # Detailed sections
        f.write("## Risk Metrics\n\n")
        f.write(f"- **Max Drawdown**: {kpis['dd']:.1%}\n")
        f.write(f"- **Expected Shortfall (95%)**: {kpis['es95']:.1%}\n")
        f.write(f"- **Ulcer Index**: {kpis.get('ulcer', 'N/A')}\n")
        f.write(f"- **PSI Drift**: {kpis['psi']:.2f}\n")
        f.write(f"- **Brier Score**: {kpis['brier']:.3f}\n\n")
        
        f.write("## Portfolio Exposures\n\n")
        if isinstance(exposures, dict):
            for key, value in exposures.items():
                f.write(f"- **{key}**: {value}\n")
        else:
            f.write(f"- {exposures}\n\n")
        
        f.write("## Trading Activity\n\n")
        f.write(f"- **Total Orders**: {summary['orders_n']}\n")
        f.write(f"- **Total Fills**: {summary['fills_n']}\n")
        f.write(f"- **Fill Rate**: {summary['fills_n'] / max(summary['orders_n'], 1):.1%}\n\n")
        
        f.write("## Transaction Cost Analysis\n\n")
        f.write(f"- **TCA Summary**: {tca_stats}\n\n")
        
        f.write("## Operational Status\n\n")
        state = summary['state']
        if state == "GREEN":
            f.write("✅ **Normal Operations** - All systems functioning within normal parameters\n")
        elif state == "AMBER":
            f.write("⚠️ **Caution** - Some metrics outside normal range, monitoring closely\n")
        else:
            f.write("🚨 **Alert** - Risk metrics exceeded thresholds, immediate attention required\n")
        
        f.write(f"\n---\n")
        f.write(f"*Generated at {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC*\n")

def create_daily_summary(model_ver: str = "v1.3.0",
                        data_ver: str = "2024-09-25",
                        state: str = "GREEN",
                        risk_budget: float = 0.20,
                        exposures: Dict[str, Any] = None,
                        kpis: Dict[str, float] = None,
                        orders_n: int = 150,
                        fills_n: int = 142,
                        tca_stats: str = "Avg shortfall: 8.2 bps") -> Dict[str, Any]:
    """
    Create standardized daily summary
    
    Args:
        model_ver: Model version
        data_ver: Data version
        state: Risk state
        risk_budget: Risk budget
        exposures: Portfolio exposures
        kpis: Key performance indicators
        orders_n: Number of orders
        fills_n: Number of fills
        tca_stats: TCA statistics
        
    Returns:
        Daily summary dictionary
    """
    if exposures is None:
        exposures = {
            "Total Exposure": "20.0%",
            "Sector Exposures": "Tech 30%, Finance 25%, Healthcare 20%",
            "Position Count": 18,
            "Max Position": "5.0%"
        }
    
    if kpis is None:
        kpis = {
            "dd": -0.08,
            "es95": -0.12,
            "ulcer": 0.15,
            "brier": 0.18,
            "psi": 0.22
        }
    
    return {
        "model_ver": model_ver,
        "data_ver": data_ver,
        "state": state,
        "risk_budget": risk_budget,
        "exposures": exposures,
        "kpis": kpis,
        "orders_n": orders_n,
        "fills_n": fills_n,
        "tca_stats": tca_stats
    }

def demo_runbook():
    """Demonstrate runbook generation"""
    print("=== Daily Runbook Emitter Demo ===")
    
    # Create sample daily summary
    summary = create_daily_summary(
        model_ver="v1.3.0",
        data_ver="2024-09-25",
        state="GREEN",
        risk_budget=0.20,
        orders_n=150,
        fills_n=142,
        tca_stats="Avg shortfall: 8.2 bps, Impact: 5.0 bps"
    )
    
    print("Generated daily summary:")
    print(f"  Model Version: {summary['model_ver']}")
    print(f"  Data Version: {summary['data_ver']}")
    print(f"  State: {summary['state']}")
    print(f"  Risk Budget: {summary['risk_budget']:.1%}")
    print(f"  Orders: {summary['orders_n']}")
    print(f"  Fills: {summary['fills_n']}")
    
    # Emit runbook
    emit_runbook(summary, "outputs/RUNBOOK_demo.md")
    print("\nRunbook emitted to: outputs/RUNBOOK_demo.md")
    
    # Show runbook content
    print("\nRunbook Preview:")
    with open("outputs/RUNBOOK_demo.md", "r") as f:
        content = f.read()
        print(content[:500] + "..." if len(content) > 500 else content)

if __name__ == "__main__":
    demo_runbook()




