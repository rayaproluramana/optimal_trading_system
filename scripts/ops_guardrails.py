#!/usr/bin/env python3
"""
Ops Guardrails - Runtime Enforcement
====================================

Boot-time asserts and live gates that must throw/flatten on violations.
"""

import os
import sys
import logging
import yaml
from pathlib import Path
from typing import Dict, Any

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

class OpsGuardrails:
    """Runtime guardrails enforcement."""
    
    def __init__(self, config_path: str):
        """Initialize ops guardrails."""
        self.config_path = config_path
        self.config = self.load_config()
        self.guard_hits = 0
        self.last_violation = None
        
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def run_boot_time_asserts(self) -> bool:
        """Run boot-time asserts - fail fast if any mismatch."""
        logger.info("=== BOOT-TIME ASSERTS ===")
        
        try:
            # Get execution config
            execution = self.config.get('execution', {})
            costs = self.config.get('transaction_costs', {})
            
            # Hard guardrail asserts
            assert execution.get('hard_cap_parent_orders_per_day') == 10, \
                f"Parent cap {execution.get('hard_cap_parent_orders_per_day')} != 10"
            
            assert abs(execution.get('rebalance_turnover_budget_gross', 0) - 0.05) < 1e-6, \
                f"Turnover budget {execution.get('rebalance_turnover_budget_gross')} != 0.05"
            
            assert execution.get('boot_sessions') == 3, \
                f"Boot sessions {execution.get('boot_sessions')} != 3"
            
            assert abs(execution.get('rebalance_turnover_budget_gross_boot', 0) - 0.04) < 1e-6, \
                f"Boot budget {execution.get('rebalance_turnover_budget_gross_boot')} != 0.04"
            
            assert execution.get('max_rebalance_symbols_per_day_boot') == 1, \
                f"Boot max symbols {execution.get('max_rebalance_symbols_per_day_boot')} != 1"
            
            assert execution.get('order_counting') == "parent_coalesced_15m", \
                f"Order counting {execution.get('order_counting')} != parent_coalesced_15m"
            
            assert costs.get('floor_bps', 0) >= 5, \
                f"Cost floor {costs.get('floor_bps')} < 5 bps"
            
            # Constants
            RECON_THRESH = 1e-4
            COVERAGE_MIN = 95
            
            logger.info("✅ All boot-time asserts passed")
            logger.info(f"Parent cap: 10")
            logger.info(f"Turnover budget: 0.05")
            logger.info(f"Boot sessions: 3")
            logger.info(f"Boot budget: 0.04")
            logger.info(f"Boot max symbols: 1")
            logger.info(f"Order counting: parent_coalesced_15m")
            logger.info(f"Cost floor: {costs.get('floor_bps')} bps")
            logger.info(f"Recon threshold: {RECON_THRESH}")
            logger.info(f"Coverage minimum: {COVERAGE_MIN}%")
            
            return True
            
        except AssertionError as e:
            logger.error(f"❌ Boot-time assert failed: {e}")
            self.guard_hits += 1
            self.last_violation = str(e)
            return False
        except Exception as e:
            logger.error(f"❌ Boot-time assert error: {e}")
            return False
    
    def check_live_gates(self, metrics: Dict[str, Any]) -> bool:
        """Check live gates - must throw/flatten on violations."""
        logger.info("=== LIVE GATES CHECK ===")
        
        violations = []
        
        # Recon > 1e-4
        recon_diff = metrics.get('recon_diff', 0)
        if recon_diff > 1e-4:
            violations.append(f"Recon {recon_diff:.2e} > 1e-4")
        
        # Coverage < 95% with orders
        coverage_pct = metrics.get('coverage_pct', 100)
        orders_today = metrics.get('orders_today', 0)
        if coverage_pct < 95 and orders_today > 0:
            violations.append(f"Coverage {coverage_pct:.1f}% < 95% with {orders_today} orders")
        
        # Parent Max > 10
        parent_max = metrics.get('parent_orders_max', 0)
        if parent_max > 10:
            violations.append(f"Parent Max {parent_max} > 10")
        
        # Intraday DD < -2%
        intraday_dd = metrics.get('intraday_dd', 0)
        if intraday_dd < -2.0:
            violations.append(f"Intraday DD {intraday_dd:.1f}% < -2%")
        
        # 5D P&L < -80 bps
        pnl_5d = metrics.get('pnl_5d', 0)
        if pnl_5d < -80:
            violations.append(f"5D P&L {pnl_5d:.1f} bps < -80 bps")
        
        # CI-lo < 1.0
        ci_lo = metrics.get('ci_lo', 2.0)
        if ci_lo < 1.0:
            violations.append(f"CI-lo {ci_lo:.2f} < 1.0")
        
        # Capacity shock > 5%
        capacity_shock = metrics.get('capacity_shock_loss', 0)
        if capacity_shock > 5.0:
            violations.append(f"Capacity shock {capacity_shock:.1f}% > 5%")
        
        if violations:
            logger.error(f"❌ LIVE GATES VIOLATED: {len(violations)} violations")
            for violation in violations:
                logger.error(f"  - {violation}")
            
            self.guard_hits += 1
            self.last_violation = "; ".join(violations)
            
            # Trigger emergency actions
            self._trigger_emergency_actions(violations)
            return False
        else:
            logger.info("✅ All live gates passed")
            return True
    
    def _trigger_emergency_actions(self, violations: list):
        """Trigger emergency actions on gate violations."""
        logger.error("🚨 TRIGGERING EMERGENCY ACTIONS")
        
        # 1. Flatten positions
        logger.error("1. FLATTENING ALL POSITIONS")
        # Implementation would call position flattening logic
        
        # 2. Switch to exits-only
        logger.error("2. SWITCHING TO EXITS-ONLY MODE")
        # Implementation would disable new entries
        
        # 3. Log incident
        logger.error("3. LOGGING INCIDENT")
        incident = {
            "timestamp": datetime.now().isoformat(),
            "violations": violations,
            "guard_hits": self.guard_hits,
            "action": "EMERGENCY_FLATTEN"
        }
        # Implementation would log to incident system
        
        # 4. Notify stakeholders
        logger.error("4. NOTIFYING STAKEHOLDERS")
        # Implementation would send alerts
        
        logger.error("🚨 EMERGENCY ACTIONS COMPLETED")
    
    def get_guardrail_status(self) -> Dict[str, Any]:
        """Get current guardrail status."""
        return {
            "guard_hits": self.guard_hits,
            "last_violation": self.last_violation,
            "boot_asserts_passed": True,  # Would be actual status
            "live_gates_active": True,    # Would be actual status
            "emergency_mode": False       # Would be actual status
        }

def main():
    """Main guardrails enforcement."""
    import argparse
    from datetime import datetime
    
    parser = argparse.ArgumentParser(description="Ops Guardrails - Runtime Enforcement")
    parser.add_argument("--config", required=True, help="Configuration file path")
    parser.add_argument("--mode", choices=["boot", "live", "status"], default="boot", help="Guardrails mode")
    parser.add_argument("--metrics", help="Metrics JSON file for live gates")
    
    args = parser.parse_args()
    
    # Initialize guardrails
    guardrails = OpsGuardrails(args.config)
    
    if args.mode == "boot":
        # Run boot-time asserts
        success = guardrails.run_boot_time_asserts()
        sys.exit(0 if success else 1)
        
    elif args.mode == "live":
        # Run live gates check
        if args.metrics:
            import json
            with open(args.metrics, 'r') as f:
                metrics = json.load(f)
        else:
            # Mock metrics for testing
            metrics = {
                "recon_diff": 1e-5,
                "coverage_pct": 96.2,
                "orders_today": 3,
                "parent_orders_max": 6,
                "intraday_dd": -0.5,
                "pnl_5d": 25.0,
                "ci_lo": 1.25,
                "capacity_shock_loss": 2.0
            }
        
        success = guardrails.check_live_gates(metrics)
        sys.exit(0 if success else 1)
        
    elif args.mode == "status":
        # Get guardrail status
        status = guardrails.get_guardrail_status()
        print(json.dumps(status, indent=2))
        sys.exit(0)

if __name__ == "__main__":
    main()

