"""
Live smoke test script.
"""
import json
import pathlib
import numpy as np
from datetime import datetime

def run_live_smoke_test(n_trades=30):
    """Run live smoke test with injected failures."""
    print(f"🚨 Running live smoke test with {n_trades} trades")
    
    # Simulate trades with some failures
    trades = []
    for i in range(n_trades):
        trade = {
            "timestamp": datetime.now().isoformat(),
            "symbol": f"SYMBOL_{i%10:02d}",
            "pnl_after_cost": np.random.normal(0, 50),
            "slippage_bps": np.random.uniform(1, 5),
            "coverage": np.random.uniform(0.85, 0.95),
            "success": np.random.choice([True, False], p=[0.7, 0.3])
        }
        trades.append(trade)
    
    trades_file = pathlib.Path("artifacts/live_smoke_trades.json")
    trades_file.parent.mkdir(parents=True, exist_ok=True)
    trades_file.write_text(json.dumps(trades, indent=2, default=str))
    
    success_rate = sum(t["success"] for t in trades) / len(trades)
    print(f"✅ Live smoke test completed: {success_rate:.1%} success rate")
    return success_rate

if __name__ == "__main__":
    import sys
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    run_live_smoke_test(n)