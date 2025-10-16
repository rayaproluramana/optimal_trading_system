"""
Freeze status CLI for visibility into system health and gates.
Shows freeze run results, gate status, and key metrics.
"""
import json
import pathlib
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import argparse

logger = logging.getLogger(__name__)

class FreezeStatusCLI:
    """CLI for displaying freeze status and system health."""
    
    def __init__(self):
        """Initialize freeze status CLI."""
        self.artifacts_dir = pathlib.Path("artifacts")
        self.freeze_dir = self.artifacts_dir / "final_freeze"
        self.last_run_file = self.freeze_dir / "last_run.json"
        
        logger.info("FreezeStatusCLI initialized")
    
    def load_last_run(self) -> Optional[Dict[str, Any]]:
        """Load the last freeze run data."""
        if not self.last_run_file.exists():
            logger.warning(f"No freeze run found at {self.last_run_file}")
            return None
        
        try:
            with open(self.last_run_file, 'r') as f:
                data = json.load(f)
            logger.info(f"Loaded freeze run data from {self.last_run_file}")
            return data
        except Exception as e:
            logger.error(f"Failed to load freeze run data: {e}")
            return None
    
    def format_gate_status(self, gate_name: str, gate_data: Dict[str, Any]) -> str:
        """Format individual gate status."""
        status_icon = "✅" if gate_data.get('pass_', False) else "❌"
        value = gate_data.get('value', 0)
        threshold = gate_data.get('threshold', 0)
        
        if isinstance(value, float):
            value_str = f"{value:.4f}"
        else:
            value_str = str(value)
        
        if isinstance(threshold, float):
            threshold_str = f"{threshold:.4f}"
        else:
            threshold_str = str(threshold)
        
        return f"{status_icon} {gate_name:20s} -> {value_str:>8s} / {threshold_str:>8s}"
    
    def display_freeze_status(self, data: Dict[str, Any]):
        """Display freeze status information."""
        print("🔒 Freeze Status Report")
        print("=" * 50)
        
        # Overall status
        overall_status = "PASS" if data.get("all_pass", False) else "FAIL"
        status_icon = "✅" if data.get("all_pass", False) else "❌"
        print(f"Overall Status: {status_icon} {overall_status}")
        
        # Timestamp
        timestamp = data.get("timestamp", "Unknown")
        print(f"Last Run: {timestamp}")
        
        # Scenario
        scenario = data.get("scenario", "Unknown")
        print(f"Scenario: {scenario}")
        
        # Window days
        window_days = data.get("window_days", "Unknown")
        print(f"Window: {window_days} days")
        
        print("\n📊 Gate Status:")
        print("-" * 50)
        
        # Display gates
        gates = data.get("gates", {})
        if gates:
            for gate_name, gate_data in gates.items():
                if isinstance(gate_data, dict) and 'pass_' in gate_data:
                    print(self.format_gate_status(gate_name, gate_data))
        else:
            print("No gate data available")
        
        # Key metrics
        metrics = data.get("metrics", {})
        if metrics:
            print("\n📈 Key Metrics:")
            print("-" * 30)
            
            key_metrics = [
                'after_cost_pf', 'coverage', 'turnover_drop', 'annualized_runrate',
                'sharpe_ratio', 'max_drawdown', 'win_rate', 'avg_trade_pnl'
            ]
            
            for metric in key_metrics:
                if metric in metrics:
                    value = metrics[metric]
                    if isinstance(value, float):
                        print(f"{metric:20s}: {value:8.4f}")
                    else:
                        print(f"{metric:20s}: {value}")
        
        # Recommendations
        self._display_recommendations(data)
    
    def _display_recommendations(self, data: Dict[str, Any]):
        """Display recommendations based on freeze status."""
        print("\n💡 Recommendations:")
        print("-" * 30)
        
        all_pass = data.get("all_pass", False)
        gates = data.get("gates", {})
        metrics = data.get("metrics", {})
        
        if all_pass:
            print("✅ All gates passed - system ready for production")
            
            # Check if we're close to 15% YoY target
            annualized_runrate = metrics.get('annualized_runrate', 0)
            if annualized_runrate >= 0.15:
                print("🎯 Target achieved - consider risk scaling")
            elif annualized_runrate >= 0.12:
                print("📈 Close to target - continue optimization")
            else:
                print("🔧 Below target - run parameter sweeps")
        else:
            print("❌ Some gates failed - investigate issues:")
            
            failed_gates = []
            for gate_name, gate_data in gates.items():
                if isinstance(gate_data, dict) and not gate_data.get('pass_', True):
                    failed_gates.append(gate_name)
            
            if failed_gates:
                for gate in failed_gates:
                    print(f"  - Fix {gate}")
            
            # Specific recommendations
            if 'coverage' in failed_gates:
                print("  - Increase universe size or relax selection criteria")
            
            if 'turnover_drop' in failed_gates:
                print("  - Reduce position sizing or increase holding periods")
            
            if 'yoy_runrate' in failed_gates:
                print("  - Run parameter optimization sweeps")
    
    def display_recent_runs(self, num_runs: int = 5):
        """Display recent freeze runs."""
        print(f"\n📋 Recent Freeze Runs (Last {num_runs}):")
        print("-" * 40)
        
        # Look for freeze run files
        freeze_files = list(self.freeze_dir.glob("freeze_run_*.json"))
        freeze_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        
        if not freeze_files:
            print("No freeze run files found")
            return
        
        for i, file_path in enumerate(freeze_files[:num_runs]):
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                
                timestamp = data.get("timestamp", "Unknown")
                scenario = data.get("scenario", "Unknown")
                all_pass = data.get("all_pass", False)
                status_icon = "✅" if all_pass else "❌"
                
                print(f"{i+1:2d}. {status_icon} {timestamp} - {scenario}")
                
            except Exception as e:
                print(f"{i+1:2d}. ❌ Error loading {file_path.name}: {e}")
    
    def display_system_health(self):
        """Display overall system health summary."""
        print("\n🏥 System Health Summary:")
        print("-" * 30)
        
        # Check for various health indicators
        health_checks = []
        
        # Check if freeze run exists
        if self.last_run_file.exists():
            health_checks.append(("Freeze Run", "✅ Available"))
        else:
            health_checks.append(("Freeze Run", "❌ Missing"))
        
        # Check artifacts directory
        if self.artifacts_dir.exists():
            health_checks.append(("Artifacts Dir", "✅ Available"))
        else:
            health_checks.append(("Artifacts Dir", "❌ Missing"))
        
        # Check config files
        config_files = [
            "configs/imminence.yaml",
            "configs/entry_policy.yaml",
            "configs/execution_nse.yaml"
        ]
        
        for config_file in config_files:
            config_path = pathlib.Path(config_file)
            if config_path.exists():
                health_checks.append((f"Config: {config_path.name}", "✅ Available"))
            else:
                health_checks.append((f"Config: {config_path.name}", "❌ Missing"))
        
        # Display health checks
        for check_name, status in health_checks:
            print(f"{check_name:20s}: {status}")
    
    def run_status_check(self):
        """Run comprehensive status check."""
        print("🔍 Freeze Status Check")
        print("=" * 50)
        
        # Load last run data
        data = self.load_last_run()
        
        if data:
            self.display_freeze_status(data)
        else:
            print("❌ No freeze run data found")
            print("Run: python evaluation/final_freeze_runner.py --scenarios B3")
        
        # Display recent runs
        self.display_recent_runs()
        
        # Display system health
        self.display_system_health()
        
        print("\n" + "=" * 50)
        print("Status check complete")

def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(description="Freeze Status CLI")
    parser.add_argument("--recent", type=int, default=5, 
                       help="Number of recent runs to display")
    parser.add_argument("--health-only", action="store_true",
                       help="Show only system health")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Verbose output")
    
    args = parser.parse_args()
    
    # Set up logging
    if args.verbose:
        logging.basicConfig(level=logging.INFO)
    else:
        logging.basicConfig(level=logging.WARNING)
    
    # Initialize CLI
    cli = FreezeStatusCLI()
    
    if args.health_only:
        cli.display_system_health()
    else:
        cli.run_status_check()

if __name__ == "__main__":
    main()














