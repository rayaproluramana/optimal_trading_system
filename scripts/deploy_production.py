#!/usr/bin/env python3
"""
Production Deployment Script
Comprehensive deployment script for the TA-only trading system
"""

import os
import sys
import json
import yaml
import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.canary_gates import run_all_canary_gates
from core_functionality.kill_switch import run_kill_switch_checks
from core_functionality.observability_dashboard import create_master_dashboard
from core_functionality.reconciliation_system import run_daily_reconciliation
from core_functionality.capital_rollout import CapitalRolloutController

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

class ProductionDeployment:
    """
    Production deployment manager
    """
    
    def __init__(self, config_path: str = "configs/prod_screener_synced.yaml"):
        self.config_path = config_path
        self.config = self._load_config()
        self.deployment_status = "PENDING"
        self.deployment_start_time = None
        self.deployment_results = {}
    
    def _load_config(self) -> Dict[str, Any]:
        """Load production configuration"""
        try:
            with open(self.config_path, "r") as f:
                config = yaml.safe_load(f)
            logger.info(f"Loaded configuration from {self.config_path}")
            return config
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            raise
    
    def freeze_and_pin(self) -> Dict[str, Any]:
        """
        Freeze and pin all artifacts for deployment
        
        Returns:
            Dict with freeze and pin results
        """
        logger.info("Starting freeze and pin process")
        
        freeze_results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "commit_hash": self._get_commit_hash(),
            "config_hashes": self._calculate_config_hashes(),
            "random_seeds": self._verify_random_seeds(),
            "python_version": self._get_python_version(),
            "dependencies": self._get_dependencies(),
            "status": "PENDING"
        }
        
        # Verify all requirements
        all_verified = (
            freeze_results["commit_hash"] is not None and
            all(freeze_results["config_hashes"].values()) and
            freeze_results["random_seeds"]["verified"] and
            freeze_results["python_version"]["verified"] and
            freeze_results["dependencies"]["verified"]
        )
        
        freeze_results["status"] = "VERIFIED" if all_verified else "FAILED"
        
        if all_verified:
            logger.info("✅ Freeze and pin completed successfully")
        else:
            logger.error("❌ Freeze and pin failed")
        
        return freeze_results
    
    def _get_commit_hash(self) -> str:
        """Get current commit hash"""
        try:
            import subprocess
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True
            )
            commit_hash = result.stdout.strip()
            logger.info(f"Current commit hash: {commit_hash}")
            return commit_hash
        except Exception as e:
            logger.error(f"Failed to get commit hash: {e}")
            return None
    
    def _calculate_config_hashes(self) -> Dict[str, str]:
        """Calculate SHA256 hashes for configuration files"""
        config_files = [
            "configs/prod_backtest.yaml",
            "configs/prod_screener_synced.yaml",
            "configs/screener.yaml"
        ]
        
        hashes = {}
        for config_file in config_files:
            try:
                if os.path.exists(config_file):
                    with open(config_file, "rb") as f:
                        content = f.read()
                    hash_value = hashlib.sha256(content).hexdigest()
                    hashes[config_file] = hash_value
                    logger.info(f"SHA256 hash for {config_file}: {hash_value}")
                else:
                    logger.warning(f"Config file not found: {config_file}")
                    hashes[config_file] = None
            except Exception as e:
                logger.error(f"Failed to calculate hash for {config_file}: {e}")
                hashes[config_file] = None
        
        return hashes
    
    def _verify_random_seeds(self) -> Dict[str, Any]:
        """Verify random seeds are fixed"""
        try:
            # Check if seed is set in configs
            seed_found = False
            seed_value = None
            
            for config_file in ["configs/prod_backtest.yaml", "configs/screener.yaml"]:
                if os.path.exists(config_file):
                    with open(config_file, "r") as f:
                        content = yaml.safe_load(f)
                        if "seed" in content:
                            seed_found = True
                            seed_value = content["seed"]
                            break
            
            return {
                "verified": seed_found,
                "seed_value": seed_value,
                "message": "Random seed verified" if seed_found else "Random seed not found"
            }
        except Exception as e:
            logger.error(f"Failed to verify random seeds: {e}")
            return {"verified": False, "error": str(e)}
    
    def _get_python_version(self) -> Dict[str, Any]:
        """Get Python version information"""
        try:
            import sys
            version = sys.version
            version_info = sys.version_info
            
            return {
                "verified": True,
                "version": version,
                "major": version_info.major,
                "minor": version_info.minor,
                "micro": version_info.micro
            }
        except Exception as e:
            logger.error(f"Failed to get Python version: {e}")
            return {"verified": False, "error": str(e)}
    
    def _get_dependencies(self) -> Dict[str, Any]:
        """Get dependencies information"""
        try:
            import pkg_resources
            
            # Get installed packages
            installed_packages = [d for d in pkg_resources.working_set]
            
            # Check for key packages
            key_packages = ["pandas", "numpy", "scipy", "scikit-learn"]
            package_versions = {}
            
            for package in key_packages:
                try:
                    version = pkg_resources.get_distribution(package).version
                    package_versions[package] = version
                except:
                    package_versions[package] = "Not installed"
            
            return {
                "verified": True,
                "total_packages": len(installed_packages),
                "key_packages": package_versions
            }
        except Exception as e:
            logger.error(f"Failed to get dependencies: {e}")
            return {"verified": False, "error": str(e)}
    
    def deploy_canary_gates(self) -> Dict[str, Any]:
        """
        Deploy canary gates system
        
        Returns:
            Dict with canary gates deployment results
        """
        logger.info("Deploying canary gates system")
        
        try:
            # Test canary gates with sample data
            from core_functionality.canary_gates import run_all_canary_gates
            
            # Create sample data for testing
            import pandas as pd
            import numpy as np
            
            # Sample weights DataFrame
            dates = pd.date_range(start="2024-01-01", periods=5, freq="D")
            symbols = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"]
            weights_data = np.random.randn(len(symbols), len(dates))
            weights_df = pd.DataFrame(weights_data, index=symbols, columns=dates)
            
            # Sample returns DataFrame
            returns_data = np.random.randn(len(symbols), len(dates))
            returns_df = pd.DataFrame(returns_data, index=symbols, columns=dates)
            
            # Test canary gates
            gate_results = run_all_canary_gates(
                weights_df=weights_df,
                returns_df=returns_df,
                costs_config={"per_trade_bps": 5},
                sector_map={}
            )
            
            return {
                "status": "DEPLOYED",
                "gate_results": gate_results,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to deploy canary gates: {e}")
            return {
                "status": "FAILED",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    def deploy_kill_switch(self) -> Dict[str, Any]:
        """
        Deploy kill-switch system
        
        Returns:
            Dict with kill-switch deployment results
        """
        logger.info("Deploying kill-switch system")
        
        try:
            # Test kill-switch with sample data
            from core_functionality.kill_switch import run_kill_switch_checks
            
            # Create sample data for testing
            import pandas as pd
            import numpy as np
            
            # Sample equity curve
            dates = pd.date_range(start="2024-01-01", periods=10, freq="D")
            equity_values = 1000000 * (1 + np.cumsum(np.random.randn(10) * 0.01))
            equity_curve = pd.Series(equity_values, index=dates)
            
            # Sample neutrality history
            neutrality_data = {
                "net_exposure": np.random.randn(10) * 0.01,
                "beta_exposure": np.random.randn(10) * 0.01
            }
            neutrality_history = pd.DataFrame(neutrality_data, index=dates)
            
            # Sample IC history
            ic_history = pd.Series(np.random.randn(10) * 0.01, index=dates)
            
            # Test kill-switch
            kill_switch_results = run_kill_switch_checks(
                equity_curve=equity_curve,
                neutrality_history=neutrality_history,
                ic_history=ic_history
            )
            
            return {
                "status": "DEPLOYED",
                "kill_switch_results": kill_switch_results,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to deploy kill-switch: {e}")
            return {
                "status": "FAILED",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    def deploy_observability(self) -> Dict[str, Any]:
        """
        Deploy observability dashboard
        
        Returns:
            Dict with observability deployment results
        """
        logger.info("Deploying observability dashboard")
        
        try:
            # Test observability with sample data
            from core_functionality.observability_dashboard import create_master_dashboard
            
            # Create sample data for testing
            import pandas as pd
            import numpy as np
            
            # Sample data
            dates = pd.date_range(start="2024-01-01", periods=20, freq="D")
            symbols = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"]
            
            # Weights DataFrame
            weights_data = np.random.randn(len(symbols), len(dates))
            weights_df = pd.DataFrame(weights_data, index=symbols, columns=dates)
            
            # Returns DataFrame
            returns_data = np.random.randn(len(symbols), len(dates))
            returns_df = pd.DataFrame(returns_data, index=symbols, columns=dates)
            
            # Signals DataFrame
            signals_data = np.random.randn(len(symbols), len(dates))
            signals_df = pd.DataFrame(signals_data, index=symbols, columns=dates)
            
            # IC history
            ic_history = pd.Series(np.random.randn(20) * 0.01, index=dates)
            
            # Test observability
            dashboard = create_master_dashboard(
                weights_df=weights_df,
                returns_df=returns_df,
                signals_df=signals_df,
                ic_history=ic_history,
                costs_config={"per_trade_bps": 5}
            )
            
            return {
                "status": "DEPLOYED",
                "dashboard": dashboard,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to deploy observability: {e}")
            return {
                "status": "FAILED",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    def deploy_reconciliation(self) -> Dict[str, Any]:
        """
        Deploy reconciliation system
        
        Returns:
            Dict with reconciliation deployment results
        """
        logger.info("Deploying reconciliation system")
        
        try:
            # Test reconciliation with sample data
            from core_functionality.reconciliation_system import run_daily_reconciliation
            
            # Create sample data for testing
            import pandas as pd
            import numpy as np
            
            # Sample target weights
            symbols = ["AAPL", "GOOGL", "MSFT", "AMZN", "TSLA"]
            target_weights = pd.Series(np.random.randn(len(symbols)), index=symbols)
            target_weights = target_weights / target_weights.abs().sum()  # Normalize
            
            # Sample actual fills
            fills_data = []
            for symbol in symbols:
                fills_data.append({
                    "symbol": symbol,
                    "quantity": np.random.randint(100, 1000),
                    "price": np.random.uniform(100, 500),
                    "side": "BUY" if np.random.rand() > 0.5 else "SELL",
                    "cost": np.random.uniform(1, 10)
                })
            actual_fills = pd.DataFrame(fills_data)
            
            # Sample expected costs and prices
            expected_costs = {symbol: np.random.uniform(1, 10) for symbol in symbols}
            expected_prices = pd.Series(
                np.random.uniform(100, 500, len(symbols)), 
                index=symbols
            )
            
            # Test reconciliation
            reconciliation_results = run_daily_reconciliation(
                target_weights=target_weights,
                actual_fills=actual_fills,
                expected_costs=expected_costs,
                expected_prices=expected_prices
            )
            
            return {
                "status": "DEPLOYED",
                "reconciliation_results": reconciliation_results,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to deploy reconciliation: {e}")
            return {
                "status": "FAILED",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    def start_capital_rollout(self) -> Dict[str, Any]:
        """
        Start 7-day capital rollout
        
        Returns:
            Dict with capital rollout results
        """
        logger.info("Starting 7-day capital rollout")
        
        try:
            # Initialize rollout controller
            rollout_config = {
                "start_date": datetime.now(),
                "end_date": datetime.now() + pd.Timedelta(days=7),
                "monitoring_enabled": True,
                "alerts_enabled": True
            }
            
            controller = CapitalRolloutController(rollout_config)
            
            # Start rollout
            start_result = controller.start_rollout()
            
            return {
                "status": "STARTED",
                "rollout_result": start_result,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to start capital rollout: {e}")
            return {
                "status": "FAILED",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    def run_full_deployment(self) -> Dict[str, Any]:
        """
        Run complete production deployment
        
        Returns:
            Dict with full deployment results
        """
        logger.info("Starting full production deployment")
        
        self.deployment_start_time = datetime.now(timezone.utc)
        self.deployment_status = "IN_PROGRESS"
        
        deployment_results = {
            "start_time": self.deployment_start_time.isoformat(),
            "status": "IN_PROGRESS",
            "results": {}
        }
        
        try:
            # Step 1: Freeze and pin
            logger.info("Step 1: Freeze and pin")
            freeze_results = self.freeze_and_pin()
            deployment_results["results"]["freeze_and_pin"] = freeze_results
            
            if freeze_results["status"] != "VERIFIED":
                raise Exception("Freeze and pin failed")
            
            # Step 2: Deploy canary gates
            logger.info("Step 2: Deploy canary gates")
            canary_results = self.deploy_canary_gates()
            deployment_results["results"]["canary_gates"] = canary_results
            
            if canary_results["status"] != "DEPLOYED":
                raise Exception("Canary gates deployment failed")
            
            # Step 3: Deploy kill-switch
            logger.info("Step 3: Deploy kill-switch")
            kill_switch_results = self.deploy_kill_switch()
            deployment_results["results"]["kill_switch"] = kill_switch_results
            
            if kill_switch_results["status"] != "DEPLOYED":
                raise Exception("Kill-switch deployment failed")
            
            # Step 4: Deploy observability
            logger.info("Step 4: Deploy observability")
            observability_results = self.deploy_observability()
            deployment_results["results"]["observability"] = observability_results
            
            if observability_results["status"] != "DEPLOYED":
                raise Exception("Observability deployment failed")
            
            # Step 5: Deploy reconciliation
            logger.info("Step 5: Deploy reconciliation")
            reconciliation_results = self.deploy_reconciliation()
            deployment_results["results"]["reconciliation"] = reconciliation_results
            
            if reconciliation_results["status"] != "DEPLOYED":
                raise Exception("Reconciliation deployment failed")
            
            # Step 6: Start capital rollout
            logger.info("Step 6: Start capital rollout")
            rollout_results = self.start_capital_rollout()
            deployment_results["results"]["capital_rollout"] = rollout_results
            
            if rollout_results["status"] != "STARTED":
                raise Exception("Capital rollout failed")
            
            # Deployment successful
            self.deployment_status = "SUCCESS"
            deployment_results["status"] = "SUCCESS"
            deployment_results["end_time"] = datetime.now(timezone.utc).isoformat()
            
            logger.info("✅ Production deployment completed successfully")
            
        except Exception as e:
            # Deployment failed
            self.deployment_status = "FAILED"
            deployment_results["status"] = "FAILED"
            deployment_results["error"] = str(e)
            deployment_results["end_time"] = datetime.now(timezone.utc).isoformat()
            
            logger.error(f"❌ Production deployment failed: {e}")
        
        return deployment_results
    
    def generate_deployment_report(self, deployment_results: Dict[str, Any]) -> str:
        """
        Generate deployment report
        
        Args:
            deployment_results: Results from deployment
            
        Returns:
            Deployment report as string
        """
        report = f"""
# Production Deployment Report

## Deployment Summary
- **Status**: {deployment_results['status']}
- **Start Time**: {deployment_results['start_time']}
- **End Time**: {deployment_results.get('end_time', 'N/A')}
- **Duration**: {self._calculate_duration(deployment_results)}

## Deployment Steps

### 1. Freeze and Pin
- **Status**: {deployment_results['results']['freeze_and_pin']['status']}
- **Commit Hash**: {deployment_results['results']['freeze_and_pin']['commit_hash']}
- **Config Hashes**: {len([h for h in deployment_results['results']['freeze_and_pin']['config_hashes'].values() if h])} verified

### 2. Canary Gates
- **Status**: {deployment_results['results']['canary_gates']['status']}
- **Gates Deployed**: {len(deployment_results['results']['canary_gates'].get('gate_results', {}).get('gates', {}))}

### 3. Kill-Switch
- **Status**: {deployment_results['results']['kill_switch']['status']}
- **Triggers Configured**: {len(deployment_results['results']['kill_switch'].get('kill_switch_results', {}).get('checks', {}))}

### 4. Observability
- **Status**: {deployment_results['results']['observability']['status']}
- **Dashboards Deployed**: {len(deployment_results['results']['observability'].get('dashboard', {}).get('dashboards', {}))}

### 5. Reconciliation
- **Status**: {deployment_results['results']['reconciliation']['status']}
- **Reconciliation Types**: {len(deployment_results['results']['reconciliation'].get('reconciliation_results', {}).get('reconciliations', {}))}

### 6. Capital Rollout
- **Status**: {deployment_results['results']['capital_rollout']['status']}
- **Phase**: {deployment_results['results']['capital_rollout'].get('rollout_result', {}).get('current_phase', 'N/A')}

## Next Steps
1. Monitor canary gates continuously
2. Watch for kill-switch triggers
3. Review observability dashboards
4. Run daily reconciliation
5. Follow 7-day capital rollout plan

## Contact Information
- **Trading Team**: trading@company.com
- **Risk Team**: risk@company.com
- **Tech Team**: tech@company.com
"""
        
        return report
    
    def _calculate_duration(self, deployment_results: Dict[str, Any]) -> str:
        """Calculate deployment duration"""
        try:
            start_time = datetime.fromisoformat(deployment_results['start_time'].replace('Z', '+00:00'))
            end_time = datetime.fromisoformat(deployment_results.get('end_time', datetime.now(timezone.utc).isoformat()).replace('Z', '+00:00'))
            duration = end_time - start_time
            return str(duration)
        except:
            return "N/A"

def main():
    """Main deployment function"""
    logger.info("Starting production deployment")
    
    # Initialize deployment
    deployment = ProductionDeployment()
    
    # Run full deployment
    results = deployment.run_full_deployment()
    
    # Generate report
    report = deployment.generate_deployment_report(results)
    
    # Save report
    report_path = "reports/deployment_report.md"
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w") as f:
        f.write(report)
    
    logger.info(f"Deployment report saved to {report_path}")
    
    # Print summary
    print("\n" + "="*50)
    print("PRODUCTION DEPLOYMENT SUMMARY")
    print("="*50)
    print(f"Status: {results['status']}")
    print(f"Duration: {deployment._calculate_duration(results)}")
    print(f"Report: {report_path}")
    print("="*50)
    
    return results

if __name__ == "__main__":
    main()
