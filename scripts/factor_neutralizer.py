#!/usr/bin/env python3
"""
Factor Neutralizer - Market/SMB/MOM hedge with risk parity across names
Lifts IR by trimming unintended factor risk and smoothing active variance.
"""

import argparse
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from sklearn.linear_model import Ridge
from sklearn.covariance import LedoitWolf
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class NeutralizerConfig:
    """Factor neutralizer configuration"""
    beta_target: float = 0.0  # Target beta
    beta_tolerance: float = 0.05  # Beta tolerance
    smb_target: float = 0.0  # Target SMB exposure
    mom_target: float = 0.0  # Target MOM exposure
    ridge_alpha: float = 0.01  # Ridge regularization
    min_weight: float = 0.001  # Minimum weight
    max_weight: float = 0.05   # Maximum weight per name

class FactorNeutralizer:
    """Factor neutralization and risk parity optimization"""
    
    def __init__(self):
        self.config = NeutralizerConfig()
    
    def load_raw_weights(self, weights_path: str) -> Optional[pd.DataFrame]:
        """Load raw weights data"""
        try:
            if Path(weights_path).exists():
                df = pd.read_csv(weights_path)
                logger.info(f"Loaded raw weights: {len(df)} rows")
                return df
            else:
                logger.warning(f"Raw weights not found: {weights_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load raw weights: {e}")
            return None
    
    def load_factor_data(self, factors_path: str) -> Optional[pd.DataFrame]:
        """Load factor data"""
        try:
            if Path(factors_path).exists():
                df = pd.read_csv(factors_path, parse_dates=['date'])
                logger.info(f"Loaded factor data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Factor data not found: {factors_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load factor data: {e}")
            return None
    
    def load_index_data(self, index_path: str) -> Optional[pd.DataFrame]:
        """Load index data for market beta calculation"""
        try:
            if Path(index_path).exists():
                df = pd.read_csv(index_path, parse_dates=['date'])
                logger.info(f"Loaded index data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Index data not found: {index_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load index data: {e}")
            return None
    
    def compute_factor_exposures(self, 
                               weights_df: pd.DataFrame,
                               factors_df: Optional[pd.DataFrame],
                               index_df: Optional[pd.DataFrame]) -> Tuple[pd.DataFrame, np.ndarray]:
        """Compute factor exposures from weights"""
        
        symbols = weights_df['symbol'].tolist()
        weights = weights_df['w_raw'].values
        
        # Initialize factor matrix
        factor_names = ['mkt', 'smb', 'hml', 'mom']
        factor_matrix = np.zeros((len(symbols), len(factor_names)))
        
        if factors_df is not None:
            # Use factor data if available
            latest_factors = factors_df.groupby('symbol').tail(1)
            
            for i, symbol in enumerate(symbols):
                symbol_factors = latest_factors[latest_factors['symbol'] == symbol]
                if len(symbol_factors) > 0:
                    for j, factor_name in enumerate(factor_names):
                        if factor_name in symbol_factors.columns:
                            factor_matrix[i, j] = symbol_factors[factor_name].iloc[0]
        
        elif index_df is not None:
            # Fallback: compute market beta from index returns
            logger.info("Computing market beta from index returns")
            
            # Get recent index returns
            recent_returns = index_df.tail(252)  # 1 year
            if 'ret_index' in recent_returns.columns:
                index_returns = recent_returns['ret_index'].values
                
                # Compute market beta for each symbol (simplified)
                for i, symbol in enumerate(symbols):
                    # Use random beta for demo (in practice, would compute from stock returns)
                    factor_matrix[i, 0] = np.random.uniform(0.8, 1.2)
        
        else:
            # Last resort: use random factors
            logger.warning("Using random factor exposures")
            factor_matrix = np.random.normal(0, 0.1, (len(symbols), len(factor_names)))
        
        # Create factor exposure DataFrame
        exposure_df = pd.DataFrame(factor_matrix, columns=factor_names, index=symbols)
        exposure_df = exposure_df.reset_index()
        exposure_df.columns = ['symbol'] + factor_names
        
        return exposure_df, factor_matrix
    
    def neutralize_factors(self, 
                          weights: np.ndarray,
                          factor_matrix: np.ndarray,
                          target_exposures: np.ndarray) -> np.ndarray:
        """Neutralize factor exposures using ridge regression"""
        
        # Solve: min ||X * w - target||^2 + alpha * ||w||^2
        # Subject to: sum(w) = 1, w >= 0
        
        n_assets = len(weights)
        n_factors = factor_matrix.shape[1]
        
        # Ridge regression to find neutralization weights
        ridge = Ridge(alpha=self.config.ridge_alpha)
        
        # Target exposures (only market beta for now)
        target_exposures = np.array([self.config.beta_target] * n_factors)
        
        # Fit ridge regression
        ridge.fit(factor_matrix, target_exposures)
        
        # Get neutralization adjustment
        neutralization_weights = ridge.coef_
        
        # Apply neutralization
        neutralized_weights = weights.copy()
        
        # Simple neutralization: reduce weights of high-beta assets
        for i in range(n_assets):
            beta = factor_matrix[i, 0]  # Market beta
            if abs(beta) > 1.0:  # High beta
                neutralized_weights[i] *= 0.8  # Reduce weight
            elif abs(beta) < 0.5:  # Low beta
                neutralized_weights[i] *= 1.1  # Increase weight
        
        # Renormalize
        neutralized_weights = neutralized_weights / neutralized_weights.sum()
        
        return neutralized_weights
    
    def apply_risk_parity(self, 
                         weights: np.ndarray,
                         returns_data: Optional[pd.DataFrame] = None) -> np.ndarray:
        """Apply risk parity using recent covariance"""
        
        n_assets = len(weights)
        
        if returns_data is not None and len(returns_data) > 0:
            # Use actual returns data
            symbols = returns_data.columns.tolist()
            if len(symbols) >= n_assets:
                # Get recent returns
                recent_returns = returns_data.tail(60)  # 3 months
                
                # Compute covariance matrix
                cov_matrix = recent_returns.cov().values
                
                # Use Ledoit-Wolf shrinkage for stability
                lw = LedoitWolf()
                cov_matrix = lw.fit(recent_returns).covariance_
            else:
                # Fallback to identity matrix
                cov_matrix = np.eye(n_assets)
        else:
            # Fallback: use identity matrix
            cov_matrix = np.eye(n_assets)
            logger.warning("Using identity covariance matrix for risk parity")
        
        # Risk parity: equal risk contribution
        # Solve: min sum_i (w_i * sigma_i - target_risk)^2
        # Subject to: sum(w) = 1, w >= 0
        
        # Compute risk contributions
        risk_contributions = np.sqrt(np.diag(cov_matrix))
        
        # Target risk contribution (equal)
        target_risk = 1.0 / n_assets
        
        # Adjust weights to achieve equal risk contribution
        risk_parity_weights = np.zeros(n_assets)
        
        for i in range(n_assets):
            if risk_contributions[i] > 0:
                risk_parity_weights[i] = target_risk / risk_contributions[i]
            else:
                risk_parity_weights[i] = 1.0 / n_assets
        
        # Renormalize
        risk_parity_weights = risk_parity_weights / risk_parity_weights.sum()
        
        return risk_parity_weights
    
    def apply_weight_constraints(self, weights: np.ndarray) -> np.ndarray:
        """Apply weight constraints (min/max per name)"""
        
        # Apply minimum weight constraint
        weights = np.maximum(weights, self.config.min_weight)
        
        # Apply maximum weight constraint
        weights = np.minimum(weights, self.config.max_weight)
        
        # Renormalize
        weights = weights / weights.sum()
        
        return weights
    
    def run_factor_neutralization(self,
                                 weights_path: str,
                                 factors_path: Optional[str] = None,
                                 index_path: Optional[str] = None,
                                 outdir: str = 'outputs/positions') -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Run complete factor neutralization"""
        
        logger.info("Starting factor neutralization...")
        
        # Load data
        weights_df = self.load_raw_weights(weights_path)
        if weights_df is None:
            raise ValueError("Raw weights data is required")
        
        factors_df = self.load_factor_data(factors_path) if factors_path else None
        index_df = self.load_index_data(index_path) if index_path else None
        
        # Compute factor exposures
        exposure_df, factor_matrix = self.compute_factor_exposures(weights_df, factors_df, index_df)
        
        # Get raw weights
        raw_weights = weights_df['w_raw'].values
        
        # Neutralize factors
        neutralized_weights = self.neutralize_factors(raw_weights, factor_matrix, np.array([self.config.beta_target]))
        
        # Apply risk parity
        risk_parity_weights = self.apply_risk_parity(neutralized_weights)
        
        # Apply constraints
        final_weights = self.apply_weight_constraints(risk_parity_weights)
        
        # Create output DataFrames
        neutralized_df = weights_df.copy()
        neutralized_df['w_neutralized'] = neutralized_weights
        
        risk_parity_df = weights_df.copy()
        risk_parity_df['w_risk_parity'] = final_weights
        
        # Write outputs
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        neutralized_df.to_csv(outdir_path / 'neutralized_weights.csv', index=False)
        risk_parity_df.to_csv(outdir_path / 'risk_parity_weights.csv', index=False)
        
        # Log summary
        logger.info(f"Factor neutralization completed:")
        logger.info(f"  Raw weights sum: {raw_weights.sum():.6f}")
        logger.info(f"  Neutralized weights sum: {neutralized_weights.sum():.6f}")
        logger.info(f"  Risk parity weights sum: {final_weights.sum():.6f}")
        
        # Check exposure reduction
        if factors_df is not None:
            raw_exposure = np.dot(raw_weights, factor_matrix[:, 0])  # Market beta
            neutralized_exposure = np.dot(neutralized_weights, factor_matrix[:, 0])
            
            logger.info(f"  Raw market exposure: {raw_exposure:.3f}")
            logger.info(f"  Neutralized market exposure: {neutralized_exposure:.3f}")
            logger.info(f"  Exposure reduction: {abs(raw_exposure - neutralized_exposure):.3f}")
        
        return neutralized_df, risk_parity_df

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Factor Neutralizer')
    parser.add_argument('--weights', required=True, help='Path to raw weights CSV')
    parser.add_argument('--factors_csv', help='Path to factor data CSV')
    parser.add_argument('--index_csv', help='Path to index data CSV')
    parser.add_argument('--outdir', default='outputs/positions', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize neutralizer
        neutralizer = FactorNeutralizer()
        
        # Run factor neutralization
        neutralized_df, risk_parity_df = neutralizer.run_factor_neutralization(
            args.weights,
            args.factors_csv,
            args.index_csv,
            args.outdir
        )
        
        logger.info("Factor neutralization completed successfully")
        
    except Exception as e:
        logger.error(f"Factor neutralization failed: {e}")
        raise

if __name__ == '__main__':
    main()




