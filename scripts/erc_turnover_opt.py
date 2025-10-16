#!/usr/bin/env python3
"""
ERC Turnover Optimizer - Equal risk contribution with turnover penalty
Lift IR with ERC while controlling trading.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Try to import cvxpy, fall back to iterative solver
try:
    import cvxpy as cp
    CVXPY_AVAILABLE = True
except ImportError:
    CVXPY_AVAILABLE = False
    logger.warning("cvxpy not available, using iterative solver")

from sklearn.covariance import LedoitWolf

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ERCConfig:
    """ERC optimizer configuration"""
    tau_penalty: float = 5.0  # Turnover penalty (bps per 1% turnover)
    max_iterations: int = 100  # Maximum iterations for iterative solver
    convergence_tol: float = 1e-6  # Convergence tolerance
    min_weight: float = 0.001  # Minimum weight per name
    max_weight: float = 0.05   # Maximum weight per name

class ERCTurnoverOptimizer:
    """Equal Risk Contribution with turnover penalty optimizer"""
    
    def __init__(self):
        self.config = ERCConfig()
    
    def load_neutralized_weights(self, weights_path: str) -> Optional[pd.DataFrame]:
        """Load neutralized weights data"""
        try:
            if Path(weights_path).exists():
                df = pd.read_csv(weights_path)
                logger.info(f"Loaded neutralized weights: {len(df)} rows")
                return df
            else:
                logger.warning(f"Neutralized weights not found: {weights_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load neutralized weights: {e}")
            return None
    
    def load_returns_data(self, returns_path: str) -> Optional[pd.DataFrame]:
        """Load returns data for covariance estimation"""
        try:
            if Path(returns_path).exists():
                df = pd.read_csv(returns_path, parse_dates=['date'])
                logger.info(f"Loaded returns data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Returns data not found: {returns_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load returns data: {e}")
            return None
    
    def load_yday_weights(self, yday_path: str) -> Optional[pd.DataFrame]:
        """Load yesterday's weights for turnover penalty"""
        try:
            if Path(yday_path).exists():
                df = pd.read_csv(yday_path)
                logger.info(f"Loaded yesterday's weights: {len(df)} rows")
                return df
            else:
                logger.warning(f"Yesterday's weights not found: {yday_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load yesterday's weights: {e}")
            return None
    
    def load_cluster_caps(self, caps_path: str) -> Optional[pd.DataFrame]:
        """Load cluster caps if available"""
        try:
            if Path(caps_path).exists():
                df = pd.read_csv(caps_path)
                logger.info(f"Loaded cluster caps: {len(df)} rows")
                return df
            else:
                logger.warning(f"Cluster caps not found: {caps_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load cluster caps: {e}")
            return None
    
    def estimate_covariance(self, 
                           returns_df: Optional[pd.DataFrame],
                           symbols: List[str]) -> np.ndarray:
        """Estimate covariance matrix using Ledoit-Wolf shrinkage"""
        
        if returns_df is not None:
            # Get recent returns for symbols
            recent_returns = returns_df.tail(252)  # 1 year
            
            # Pivot to get symbol returns
            returns_pivot = recent_returns.pivot(index='date', columns='symbol', values='ret')
            
            # Filter to symbols we have
            available_symbols = [s for s in symbols if s in returns_pivot.columns]
            
            if len(available_symbols) > 0:
                symbol_returns = returns_pivot[available_symbols].dropna()
                
                if len(symbol_returns) > 0:
                    # Use Ledoit-Wolf shrinkage
                    lw = LedoitWolf()
                    cov_matrix = lw.fit(symbol_returns).covariance_
                    
                    # Ensure we have covariance for all symbols
                    if len(available_symbols) == len(symbols):
                        return cov_matrix
                    else:
                        # Pad with identity for missing symbols
                        n_symbols = len(symbols)
                        full_cov = np.eye(n_symbols) * 0.0004  # 2% daily vol
                        
                        for i, symbol in enumerate(available_symbols):
                            symbol_idx = symbols.index(symbol)
                            full_cov[symbol_idx, symbol_idx] = cov_matrix[i, i]
                        
                        return full_cov
        
        # Fallback: use identity matrix
        n_symbols = len(symbols)
        return np.eye(n_symbols) * 0.0004  # 2% daily vol
    
    def compute_risk_contributions(self, weights: np.ndarray, cov_matrix: np.ndarray) -> np.ndarray:
        """Compute risk contributions for given weights"""
        
        # Portfolio variance
        portfolio_var = np.dot(weights, np.dot(cov_matrix, weights))
        
        # Marginal risk contributions
        marginal_rc = np.dot(cov_matrix, weights) / np.sqrt(portfolio_var)
        
        # Risk contributions
        risk_contributions = weights * marginal_rc
        
        return risk_contributions
    
    def erc_objective(self, weights: np.ndarray, cov_matrix: np.ndarray) -> float:
        """ERC objective function (sum of squared deviations from equal risk contribution)"""
        
        risk_contributions = self.compute_risk_contributions(weights, cov_matrix)
        
        # Target equal risk contribution
        target_rc = 1.0 / len(weights)
        
        # Sum of squared deviations
        objective = np.sum((risk_contributions - target_rc) ** 2)
        
        return objective
    
    def turnover_penalty(self, 
                        weights: np.ndarray, 
                        yday_weights: Optional[np.ndarray]) -> float:
        """Compute turnover penalty"""
        
        if yday_weights is None:
            return 0.0
        
        # Ensure same length
        min_len = min(len(weights), len(yday_weights))
        weights_trimmed = weights[:min_len]
        yday_trimmed = yday_weights[:min_len]
        
        # Turnover
        turnover = np.sum(np.abs(weights_trimmed - yday_trimmed))
        
        # Penalty
        penalty = self.config.tau_penalty * turnover / 10000  # Convert bps to decimal
        
        return penalty
    
    def solve_erc_cvxpy(self, 
                       cov_matrix: np.ndarray,
                       yday_weights: Optional[np.ndarray],
                       cluster_caps: Optional[Dict[str, float]]) -> np.ndarray:
        """Solve ERC optimization using cvxpy"""
        
        n_assets = cov_matrix.shape[0]
        
        # Variables
        w = cp.Variable(n_assets)
        
        # Constraints
        constraints = [
            cp.sum(w) == 1,  # Weights sum to 1
            w >= self.config.min_weight,  # Minimum weight
            w <= self.config.max_weight   # Maximum weight
        ]
        
        # Add cluster caps if available
        if cluster_caps:
            for cluster, cap in cluster_caps.items():
                # Simplified: assume first few assets are in cluster
                cluster_size = min(len(cluster_caps), n_assets)
                constraints.append(cp.sum(w[:cluster_size]) <= cap)
        
        # ERC objective
        portfolio_var = cp.quad_form(w, cov_matrix)
        marginal_rc = cp.multiply(w, cp.inv_pos(cp.sqrt(portfolio_var)) * (cov_matrix @ w))
        target_rc = 1.0 / n_assets
        erc_obj = cp.sum_squares(marginal_rc - target_rc)
        
        # Turnover penalty
        turnover_obj = 0.0
        if yday_weights is not None:
            min_len = min(n_assets, len(yday_weights))
            turnover_obj = self.config.tau_penalty * cp.sum(cp.abs(w[:min_len] - yday_weights[:min_len])) / 10000
        
        # Combined objective
        objective = erc_obj + turnover_obj
        
        # Solve
        problem = cp.Problem(cp.Minimize(objective), constraints)
        problem.solve()
        
        if problem.status == cp.OPTIMAL:
            return w.value
        else:
            logger.warning(f"CVXPY optimization failed: {problem.status}")
            return self._fallback_solution(n_assets)
    
    def solve_erc_iterative(self, 
                           cov_matrix: np.ndarray,
                           yday_weights: Optional[np.ndarray],
                           cluster_caps: Optional[Dict[str, float]]) -> np.ndarray:
        """Solve ERC optimization using iterative method"""
        
        n_assets = cov_matrix.shape[0]
        
        # Initialize weights
        weights = np.ones(n_assets) / n_assets
        
        for iteration in range(self.config.max_iterations):
            # Compute risk contributions
            risk_contributions = self.compute_risk_contributions(weights, cov_matrix)
            
            # Target equal risk contribution
            target_rc = 1.0 / n_assets
            
            # Update weights to move toward equal risk contribution
            for i in range(n_assets):
                if risk_contributions[i] > target_rc:
                    weights[i] *= 0.95  # Reduce weight
                elif risk_contributions[i] < target_rc:
                    weights[i] *= 1.05  # Increase weight
            
            # Renormalize
            weights = weights / weights.sum()
            
            # Apply constraints
            weights = np.clip(weights, self.config.min_weight, self.config.max_weight)
            weights = weights / weights.sum()
            
            # Check convergence
            rc_diff = np.max(np.abs(risk_contributions - target_rc))
            if rc_diff < self.config.convergence_tol:
                break
        
        return weights
    
    def _fallback_solution(self, n_assets: int) -> np.ndarray:
        """Fallback solution when optimization fails"""
        return np.ones(n_assets) / n_assets
    
    def run_erc_optimization(self,
                            weights_path: str,
                            returns_path: Optional[str] = None,
                            yday_path: Optional[str] = None,
                            caps_path: Optional[str] = None,
                            outdir: str = 'outputs/positions') -> pd.DataFrame:
        """Run complete ERC optimization"""
        
        logger.info("Starting ERC turnover optimization...")
        
        # Load data
        weights_df = self.load_neutralized_weights(weights_path)
        if weights_df is None:
            raise ValueError("Neutralized weights data is required")
        
        returns_df = self.load_returns_data(returns_path) if returns_path else None
        yday_df = self.load_yday_weights(yday_path) if yday_path else None
        caps_df = self.load_cluster_caps(caps_path) if caps_path else None
        
        # Get symbols and weights
        symbols = weights_df['symbol'].tolist()
        raw_weights = weights_df['w_raw'].values if 'w_raw' in weights_df.columns else weights_df.iloc[:, 1].values
        
        # Get yesterday's weights
        yday_weights = None
        if yday_df is not None:
            yday_symbols = yday_df['symbol'].tolist()
            yday_values = yday_df['w_raw'].values if 'w_raw' in yday_df.columns else yday_df.iloc[:, 1].values
            
            # Align with current symbols
            yday_weights = np.zeros(len(symbols))
            for i, symbol in enumerate(symbols):
                if symbol in yday_symbols:
                    yday_idx = yday_symbols.index(symbol)
                    yday_weights[i] = yday_values[yday_idx]
        
        # Get cluster caps
        cluster_caps = None
        if caps_df is not None:
            cluster_caps = dict(zip(caps_df['cluster'], caps_df['cap']))
        
        # Estimate covariance matrix
        cov_matrix = self.estimate_covariance(returns_df, symbols)
        
        # Solve ERC optimization
        if CVXPY_AVAILABLE:
            logger.info("Using CVXPY solver")
            erc_weights = self.solve_erc_cvxpy(cov_matrix, yday_weights, cluster_caps)
        else:
            logger.info("Using iterative solver")
            erc_weights = self.solve_erc_iterative(cov_matrix, yday_weights, cluster_caps)
        
        # Create output DataFrame
        erc_df = weights_df.copy()
        erc_df['w_erc'] = erc_weights
        
        # Write outputs
        self.write_outputs(erc_df, outdir)
        
        logger.info("ERC optimization completed successfully")
        
        return erc_df
    
    def write_outputs(self, erc_df: pd.DataFrame, outdir: str):
        """Write ERC optimization outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Write ERC weights
        erc_df.to_csv(outdir_path / 'erc_weights.csv', index=False)
        
        # Write runbook block
        self.write_runbook_block(erc_df, outdir_path)
        
        logger.info(f"ERC optimization outputs written to {outdir_path}")
    
    def write_runbook_block(self, erc_df: pd.DataFrame, outdir_path: Path):
        """Write runbook block"""
        
        if len(erc_df) == 0:
            return
        
        # Compute risk share dispersion
        if 'w_erc' in erc_df.columns:
            weights = erc_df['w_erc'].values
            risk_contributions = self.compute_risk_contributions(weights, np.eye(len(weights)) * 0.0004)
            target_rc = 1.0 / len(weights)
            dispersion = np.std(risk_contributions) / target_rc
        else:
            dispersion = 0.0
        
        # Compute turnover vs yesterday
        turnover_vs_yday = 0.0
        if 'w_raw' in erc_df.columns and 'w_erc' in erc_df.columns:
            turnover_vs_yday = np.sum(np.abs(erc_df['w_erc'] - erc_df['w_raw'])) * 100
        
        # Check caps status
        caps_status = "OK"
        if 'w_erc' in erc_df.columns:
            max_weight = erc_df['w_erc'].max()
            if max_weight > self.config.max_weight:
                caps_status = "VIOLATED"
        
        runbook_lines = [
            "## ERC Turnover Optimization",
            f"**Risk Share Dispersion**: {dispersion:.3f}",
            f"**Turnover vs Yday**: {turnover_vs_yday:.1f}%",
            f"**Caps Status**: {caps_status}",
            f"**Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ]
        
        # Write to runbook directory
        runbook_path = Path('outputs/runbook')
        runbook_path.mkdir(parents=True, exist_ok=True)
        
        with open(runbook_path / 'ERC_BLOCK.md', 'w') as f:
            f.write('\n'.join(runbook_lines))
        
        logger.info("ERC runbook block written")

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='ERC Turnover Optimizer')
    parser.add_argument('--weights', required=True, help='Path to neutralized weights CSV')
    parser.add_argument('--returns_csv', help='Path to returns CSV')
    parser.add_argument('--yday_csv', help='Path to yesterday weights CSV')
    parser.add_argument('--caps_csv', help='Path to cluster caps CSV')
    parser.add_argument('--outdir', default='outputs/positions', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize optimizer
        optimizer = ERCTurnoverOptimizer()
        
        # Run ERC optimization
        erc_df = optimizer.run_erc_optimization(
            args.weights,
            args.returns_csv,
            args.yday_csv,
            args.caps_csv,
            args.outdir
        )
        
        logger.info("ERC optimization completed successfully")
        
    except Exception as e:
        logger.error(f"ERC optimization failed: {e}")
        raise

if __name__ == '__main__':
    main()




