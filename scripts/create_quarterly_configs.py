#!/usr/bin/env python3
"""
Create Quarterly Backtest Configurations for 2025
Creates separate config files for Q1, Q2, and Q3 of 2025
"""

import yaml
from datetime import datetime, timezone
from pathlib import Path

def create_quarterly_configs():
    """Create quarterly backtest configurations."""
    
    # Base configuration template
    base_config = {
        "universe": {
            "universe_type": "custom",
            "file": "configs/universe_nse_100.txt",
            "max_symbols": 40,
            "fallback": [
                "SBIN.NS",
                "ICICIBANK.NS", 
                "RELIANCE.NS",
                "HDFCBANK.NS",
                "TCS.NS"
            ]
        },
        "signals": {
            "smoothing": {
                "ema_halflife_days": 5
            },
            "sign_latch": {
                "window": 60,
                "neg_thresh": -0.005,
                "min_days": 10
            }
        },
        "sizing": {
            "kelly_fraction": 0.2,
            "max_positions": 40,
            "max_pct_capital_per_trade": 0.08,
            "max_pct_sector": 0.35,
            "target_gross": 1.0,
            "volatility_target": 0.12
        },
        "portfolio": {
            "anchor": {
                "rho_min": 0.05,
                "blend": 0.80
            },
            "neutrality": {
                "net_abs_max": 0.02,
                "beta_abs_max": 0.02
            }
        },
        "rebalance": {
            "frequency_days": 5,
            "decay": 0.5
        },
        "risk_management": {
            "max_positions": 40,
            "target_vol": 0.12
        },
        "costs": {
            "per_trade_bps": 5,
            "turnover_penalty": 0.0005
        },
        "dates": {
            "relative_to": "now",
            "auto_calculate_eval": True,
            "ensure_historical_data": False,
            "historical_start_date": "2023-01-01T00:00:00+00:00"
        }
    }
    
    # Quarterly date ranges for 2024 (using historical data)
    quarters = {
        "Q1_2024": {
            "start_date": "2024-01-01T00:00:00+00:00",
            "end_date": "2024-03-31T23:59:59+00:00",
            "description": "Q1 2024 (Jan-Mar)"
        },
        "Q2_2024": {
            "start_date": "2024-04-01T00:00:00+00:00", 
            "end_date": "2024-06-30T23:59:59+00:00",
            "description": "Q2 2024 (Apr-Jun)"
        },
        "Q3_2024": {
            "start_date": "2024-07-01T00:00:00+00:00",
            "end_date": "2024-09-30T23:59:59+00:00", 
            "description": "Q3 2024 (Jul-Sep)"
        },
        "Q4_2024": {
            "start_date": "2024-10-01T00:00:00+00:00",
            "end_date": "2024-12-31T23:59:59+00:00", 
            "description": "Q4 2024 (Oct-Dec)"
        }
    }
    
    # Create config files for each quarter
    for quarter_name, quarter_info in quarters.items():
        config = base_config.copy()
        config["dates"]["start_date"] = quarter_info["start_date"]
        config["dates"]["end_date"] = quarter_info["end_date"]
        
        # Add quarter-specific metadata
        config["metadata"] = {
            "quarter": quarter_name,
            "description": quarter_info["description"],
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        
        # Save config file
        config_file = Path(f"configs/{quarter_name.lower()}.yaml")
        with open(config_file, 'w') as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False)
        
        print(f"[SUCCESS] Created {config_file}")
        print(f"  Period: {quarter_info['description']}")
        print(f"  Date range: {quarter_info['start_date']} to {quarter_info['end_date']}")
        print()
    
    print(f"[SUCCESS] Created {len(quarters)} quarterly configurations")
    return quarters

if __name__ == "__main__":
    create_quarterly_configs()
