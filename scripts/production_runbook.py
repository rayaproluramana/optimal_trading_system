#!/usr/bin/env python3
"""
Production Runbook - Day-to-Day Operations
Zero-surprise live paper trading deployment
"""

import argparse
import logging
import sys
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd
import json

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.live_data_adapter import LiveDataAdapter
from scripts.run_operations import OperationsOrchestrator
from scripts.daily_eod_checklist import DailyEODChecklist
from scripts.kill_switch_manager import KillSwitchManager

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/production_ops.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ProductionRunbook:
    def __init__(self, config_path: str = "config/production_config.yaml"):
        self.config_path = config_path
        self.results_dir = Path("results")
        self.orchestrator = OperationsOrchestrator(self.results_dir)
        self.eod_checklist = DailyEODChecklist(self.results_dir)
        self.kill_switch = KillSwitchManager(self.results_dir)
        self.live_adapter = LiveDataAdapter(config_path)
        
    def pre_flight_checks(self) -> bool:
        """Run pre-flight sanity checks"""
        logger.info("Running pre-flight sanity checks...")
        
        results = self.live_adapter.pre_flight_sanity_checks()
        
        if results['overall_status'] == 'FAIL':
            logger.error("Pre-flight checks FAILED - cannot proceed to live deployment")
            failed_checks = results.get('failed_checks', [])
            for check in failed_checks:
                logger.error(f"  FAILED: {check}")
            return False
        
        logger.info("Pre-flight checks PASSED - ready for live deployment")
        return True
    
    def daily_operations(self) -> dict:
        """Daily EOD operations (once market data lands)"""
        logger.info("Starting daily production operations...")
        
        # Check kill switches first
        kill_status = self.kill_switch.get_current_status()
        if kill_status.get("paused", False):
            logger.error("System is PAUSED - cannot run daily operations")
            return {"status": "PAUSED", "reason": "Kill switch active"}
        
        # Run daily operations
        daily_result = self.orchestrator.daily_operations()
        
        # Run EOD checklist
        eod_result = self.eod_checklist.run_checklist()
        
        # Compile daily summary
        daily_summary = {
            "timestamp": datetime.now().isoformat(),
            "daily_operations": daily_result,
            "eod_checklist": eod_result,
            "kill_switch_status": kill_status,
            "overall_status": "SUCCESS" if daily_result.get("status") == "SUCCESS" and eod_result.get("overall_status") == "PASS" else "ATTENTION"
        }
        
        # Save daily summary
        self._save_daily_summary(daily_summary)
        
        # Check health thresholds
        self._check_health_thresholds(daily_summary)
        
        return daily_summary
    
    def weekly_operations(self) -> dict:
        """Weekly operations (Fri EOD)"""
        logger.info("Starting weekly production operations...")
        
        # Run weekly review
        from scripts.weekly_review import main as weekly_review
        weekly_review()
        
        # Check promotion gates
        promotion_status = self._check_promotion_gates()
        
        weekly_summary = {
            "timestamp": datetime.now().isoformat(),
            "promotion_gates": promotion_status,
            "weekly_review_completed": True
        }
        
        # Save weekly summary
        self._save_weekly_summary(weekly_summary)
        
        return weekly_summary
    
    def _check_health_thresholds(self, daily_summary: dict):
        """Check health thresholds for first 10 trading days"""
        health_config = self.config_path.get("health_thresholds", {})
        
        # Extract metrics from daily summary
        daily_ops = daily_summary.get("daily_operations", {})
        eod_checklist = daily_summary.get("eod_checklist", {})
        
        # Check flow thresholds
        flow_config = health_config.get("flow", {})
        candidates = daily_ops.get("candidates", {}).get("count", 0)
        
        if candidates < flow_config.get("min_pass_rate_all_days", 0.05) * 50:  # Assuming 50 symbol universe
            logger.warning(f"Low candidate count: {candidates}")
        
        # Check edge thresholds
        edge_config = health_config.get("edge", {})
        edge_metrics = daily_ops.get("edge_metrics", {})
        
        hit_rate_1d = edge_metrics.get("hit_rate_1d", 0)
        if hit_rate_1d < edge_config.get("min_hit_rate_1d", 0.45):
            logger.warning(f"Low 1D hit rate: {hit_rate_1d:.1%}")
        
        # Check risk/cost thresholds
        risk_config = health_config.get("risk_cost", {})
        safety_cost = eod_checklist.get("safety_cost", {})
        
        if not safety_cost.get("offside_clean", True):
            logger.error("OFFSIDE violations detected")
        
        if not safety_cost.get("cost_within_band", True):
            logger.warning("Cost bps outside tolerance band")
    
    def _check_promotion_gates(self) -> dict:
        """Check promotion gates"""
        promotion_config = self.config_path.get("promotion_gates", {})
        
        # Mock promotion gate check
        gate_1_config = promotion_config.get("gate_1", {})
        gate_2_config = promotion_config.get("gate_2", {})
        
        # In production, would check actual metrics
        gate_1_status = {
            "criteria_met": True,  # Mock
            "trading_days": 10,
            "action": "Scale Champion to 45%, Challenger to 12%"
        }
        
        gate_2_status = {
            "criteria_met": False,  # Mock
            "trading_days": 20,
            "action": "Continue A/B testing"
        }
        
        return {
            "gate_1": gate_1_status,
            "gate_2": gate_2_status
        }
    
    def _save_daily_summary(self, summary: dict):
        """Save daily summary"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = self.results_dir / f"daily_production_summary_{timestamp}.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=True)
        
        logger.info(f"Daily summary saved to: {output_file}")
    
    def _save_weekly_summary(self, summary: dict):
        """Save weekly summary"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = self.results_dir / f"weekly_production_summary_{timestamp}.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=True)
        
        logger.info(f"Weekly summary saved to: {output_file}")
    
    def troubleshoot(self, issue_type: str) -> dict:
        """Troubleshoot common issues"""
        troubleshooting_config = self.config_path.get("troubleshooting", {})
        
        if issue_type == "low_candidates":
            config = troubleshooting_config.get("low_candidates", {})
            actions = config.get("actions", [])
            
            logger.info("Troubleshooting low candidates...")
            for action in actions:
                logger.info(f"  Action: {action}")
            
            return {"issue": "low_candidates", "actions_taken": actions}
        
        elif issue_type == "high_costs":
            config = troubleshooting_config.get("high_costs", {})
            action = config.get("action", {})
            
            logger.info("Troubleshooting high costs...")
            logger.info(f"  Action: {action}")
            
            return {"issue": "high_costs", "actions_taken": [action]}
        
        elif issue_type == "negative_ir_20d":
            config = troubleshooting_config.get("negative_ir_20d", {})
            action = config.get("action", {})
            
            logger.info("Troubleshooting negative IR20D...")
            logger.info(f"  Action: {action}")
            
            # Trigger PAUSE
            self.kill_switch.pause_system("Negative IR20D for 3 consecutive checks")
            
            return {"issue": "negative_ir_20d", "actions_taken": [action], "system_paused": True}
        
        else:
            return {"issue": "unknown", "actions_taken": []}

def main():
    parser = argparse.ArgumentParser(description='Production Runbook')
    parser.add_argument('action', choices=['preflight', 'daily', 'weekly', 'troubleshoot'], 
                       help='Action to perform')
    parser.add_argument('--config', type=str, default='config/production_config.yaml',
                       help='Config file path')
    parser.add_argument('--issue', type=str, choices=['low_candidates', 'high_costs', 'negative_ir_20d'],
                       help='Issue type for troubleshooting')
    
    args = parser.parse_args()
    
    runbook = ProductionRunbook(args.config)
    
    if args.action == 'preflight':
        success = runbook.pre_flight_checks()
        return 0 if success else 1
    
    elif args.action == 'daily':
        result = runbook.daily_operations()
        print(f"\nDaily Operations: {result['overall_status']}")
        
        # Print key metrics
        daily_ops = result.get('daily_operations', {})
        candidates = daily_ops.get('candidates', {})
        print(f"Candidates: {candidates.get('count', 0)}")
        
        eod_checklist = result.get('eod_checklist', {})
        print(f"EOD Checklist: {eod_checklist.get('overall_status', 'UNKNOWN')}")
        
        return 0
    
    elif args.action == 'weekly':
        result = runbook.weekly_operations()
        print(f"\nWeekly Operations: COMPLETED")
        
        promotion_gates = result.get('promotion_gates', {})
        gate_1 = promotion_gates.get('gate_1', {})
        gate_2 = promotion_gates.get('gate_2', {})
        
        print(f"Gate 1: {gate_1.get('action', 'N/A')}")
        print(f"Gate 2: {gate_2.get('action', 'N/A')}")
        
        return 0
    
    elif args.action == 'troubleshoot':
        if not args.issue:
            print("Error: --issue required for troubleshoot action")
            return 1
        
        result = runbook.troubleshoot(args.issue)
        print(f"\nTroubleshooting {result['issue']}: COMPLETED")
        print(f"Actions taken: {result['actions_taken']}")
        
        if result.get('system_paused'):
            print("WARNING: System has been PAUSED")
        
        return 0

if __name__ == "__main__":
    main()
