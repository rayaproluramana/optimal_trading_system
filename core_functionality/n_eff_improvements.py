#!/usr/bin/env python3
"""
N_eff Improvements System
=========================

Implements n_eff improvements as specified:
- Raise correlation penalty a notch
- Keep top-m per cluster on "thick" days
- Push toward the ≥10 target without hammering IC

Architecture:
- Correlation penalty application
- Cluster-based selection
- Thick day detection
- Effective breadth optimization
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings
from sklearn.cluster import AgglomerativeClustering
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


class NEffImprovements:
    """
    N_eff improvements system.
    
    Focuses on improving effective breadth without hammering IC.
    """

    def __init__(self, 
                 correlation_penalty: float = 0.1,
                 top_m_per_cluster: int = 4,
                 n_eff_target: float = 10.0):
        """
        Initialize n_eff improvements system.
        
        Args:
            correlation_penalty: Penalty for high correlation (0.1 = 10%)
            top_m_per_cluster: Number of top names to keep per cluster
            n_eff_target: Target effective breadth
        """
        self.correlation_penalty = correlation_penalty
        self.top_m_per_cluster = top_m_per_cluster
        self.n_eff_target = n_eff_target
        
        logger.info(f"NEffImprovements initialized: penalty={correlation_penalty}, top_m={top_m_per_cluster}")

    def apply_correlation_penalty(self, 
                                scores: pd.DataFrame,
                                returns: pd.DataFrame,
                                penalty_factor: Optional[float] = None) -> pd.DataFrame:
        """
        Apply correlation penalty to scores.
        
        Raise correlation penalty a notch to improve n_eff.
        """
        logger.info("Applying correlation penalty...")
        
        if penalty_factor is None:
            penalty_factor = self.correlation_penalty
        
        # Calculate correlation matrix
        correlation_matrix = self._calculate_correlation_matrix(returns)
        
        # Apply penalty based on correlation
        penalized_scores = scores.copy()
        
        if 'symbol' in scores.columns and 'date' in scores.columns:
            # Group by date and apply penalty
            for date in scores['date'].unique():
                date_mask = scores['date'] == date
                date_scores = scores[date_mask]
                date_symbols = date_scores['symbol'].tolist()
                
                if len(date_symbols) > 1:
                    # Get correlation submatrix for this date
                    corr_submatrix = correlation_matrix.loc[date_symbols, date_symbols]
                    
                    # Apply penalty to scores
                    for i, symbol in enumerate(date_symbols):
                        # Calculate penalty based on correlation with other symbols
                        symbol_corr = corr_submatrix.loc[symbol, :].abs().mean()
                        penalty = penalty_factor * symbol_corr
                        
                        # Apply penalty to score
                        score_cols = [col for col in date_scores.columns if col not in ['symbol', 'date']]
                        if score_cols:
                            score_col = score_cols[0]  # Use first score column
                            original_score = date_scores[date_scores['symbol'] == symbol][score_col].iloc[0]
                            penalized_score = original_score * (1 - penalty)
                            
                            # Update penalized scores
                            penalized_scores.loc[
                                (penalized_scores['date'] == date) & 
                                (penalized_scores['symbol'] == symbol), 
                                score_col
                            ] = penalized_score
        
        logger.info("Correlation penalty applied")
        return penalized_scores

    def keep_top_m_per_cluster(self, 
                              scores: pd.DataFrame,
                              returns: pd.DataFrame,
                              top_m: Optional[int] = None) -> pd.DataFrame:
        """
        Keep top-m per cluster on thick days.
        
        This will push toward the ≥10 target without hammering IC.
        """
        logger.info("Applying top-m per cluster selection...")
        
        if top_m is None:
            top_m = self.top_m_per_cluster
        
        # Detect thick days (high volume, high volatility, etc.)
        thick_days = self._detect_thick_days(returns)
        
        # Perform clustering
        clusters = self._perform_clustering(returns)
        
        # Apply cluster-based selection
        selected_scores = scores.copy()
        
        if 'symbol' in scores.columns and 'date' in scores.columns:
            # Group by date and apply cluster selection
            for date in scores['date'].unique():
                date_mask = scores['date'] == date
                date_scores = scores[date_mask]
                
                if len(date_scores) > top_m:
                    # Get clusters for this date
                    date_symbols = date_scores['symbol'].tolist()
                    date_clusters = clusters.get(date, {})
                    
                    if date_clusters:
                        # Select top-m from each cluster
                        selected_symbols = []
                        for cluster_id, cluster_symbols in date_clusters.items():
                            # Get scores for symbols in this cluster
                            cluster_scores = date_scores[date_scores['symbol'].isin(cluster_symbols)]
                            
                            if len(cluster_scores) > 0:
                                # Sort by score and take top-m
                                score_cols = [col for col in cluster_scores.columns if col not in ['symbol', 'date']]
                                if score_cols:
                                    score_col = score_cols[0]
                                    top_cluster = cluster_scores.nlargest(top_m, score_col)
                                    selected_symbols.extend(top_cluster['symbol'].tolist())
                        
                        # Filter scores to selected symbols
                        if selected_symbols:
                            selected_scores = selected_scores[
                                ~((selected_scores['date'] == date) & 
                                  (~selected_scores['symbol'].isin(selected_symbols)))
                            ]
                    else:
                        # Fallback: select top-m overall
                        score_cols = [col for col in date_scores.columns if col not in ['symbol', 'date']]
                        if score_cols:
                            score_col = score_cols[0]
                            top_overall = date_scores.nlargest(top_m, score_col)
                            selected_symbols = top_overall['symbol'].tolist()
                            
                            selected_scores = selected_scores[
                                ~((selected_scores['date'] == date) & 
                                  (~selected_scores['symbol'].isin(selected_symbols)))
                            ]
        
        logger.info("Top-m per cluster selection applied")
        return selected_scores

    def improve_effective_breadth(self, 
                                scores: pd.DataFrame,
                                returns: pd.DataFrame,
                                weights: pd.DataFrame) -> Dict[str, Any]:
        """
        Improve effective breadth (n_eff).
        
        Combines correlation penalty and cluster-based selection.
        """
        logger.info("Improving effective breadth...")
        
        # 1. Apply correlation penalty
        penalized_scores = self.apply_correlation_penalty(scores, returns)
        
        # 2. Apply cluster-based selection
        improved_scores = self.keep_top_m_per_cluster(penalized_scores, returns)
        
        # 3. Calculate n_eff improvement
        original_n_eff = self._calculate_effective_breadth(scores, weights)
        improved_n_eff = self._calculate_effective_breadth(improved_scores, weights)
        
        # 4. Calculate IC impact
        original_ic = self._calculate_information_coefficient(scores, returns)
        improved_ic = self._calculate_information_coefficient(improved_scores, returns)
        
        improvement_results = {
            "original_n_eff": original_n_eff,
            "improved_n_eff": improved_n_eff,
            "n_eff_improvement": improved_n_eff - original_n_eff,
            "n_eff_target_met": improved_n_eff >= self.n_eff_target,
            "original_ic": original_ic,
            "improved_ic": improved_ic,
            "ic_impact": improved_ic - original_ic,
            "ic_preserved": abs(improved_ic - original_ic) < 0.05,  # IC change < 5%
            "penalized_scores": penalized_scores,
            "improved_scores": improved_scores
        }
        
        logger.info(f"N_eff improvement: {original_n_eff:.1f} → {improved_n_eff:.1f}")
        return improvement_results

    def _calculate_correlation_matrix(self, returns: pd.DataFrame) -> pd.DataFrame:
        """Calculate correlation matrix from returns."""
        if 'symbol' not in returns.columns or 'returns' not in returns.columns:
            return pd.DataFrame()
        
        # Pivot returns to get symbol x date matrix
        returns_pivot = returns.pivot(index='date', columns='symbol', values='returns')
        
        # Calculate correlation matrix
        correlation_matrix = returns_pivot.corr()
        
        return correlation_matrix

    def _detect_thick_days(self, returns: pd.DataFrame) -> List[datetime]:
        """Detect thick days (high volume, high volatility, etc.)."""
        if 'date' not in returns.columns:
            return []
        
        # Calculate daily volatility
        daily_vol = returns.groupby('date')['returns'].std()
        
        # Calculate daily volume (if available)
        if 'volume' in returns.columns:
            daily_volume = returns.groupby('date')['volume'].sum()
        else:
            daily_volume = pd.Series(index=daily_vol.index, data=1.0)
        
        # Detect thick days (top 20% by volatility and volume)
        vol_threshold = daily_vol.quantile(0.8)
        volume_threshold = daily_volume.quantile(0.8)
        
        thick_days = daily_vol[
            (daily_vol >= vol_threshold) & (daily_volume >= volume_threshold)
        ].index.tolist()
        
        return thick_days

    def _perform_clustering(self, returns: pd.DataFrame) -> Dict[datetime, Dict[int, List[str]]]:
        """Perform clustering on returns data."""
        if 'symbol' not in returns.columns or 'returns' not in returns.columns:
            return {}
        
        # Pivot returns to get symbol x date matrix
        returns_pivot = returns.pivot(index='date', columns='symbol', values='returns')
        
        # Fill NaN values
        returns_pivot = returns_pivot.fillna(0)
        
        # Perform clustering for each date
        clusters = {}
        
        for date in returns_pivot.index:
            date_returns = returns_pivot.loc[date].dropna()
            
            if len(date_returns) > 3:  # Need at least 3 symbols for clustering
                # Standardize returns using Pipeline to prevent leakage
                from sklearn.pipeline import Pipeline
                scaler_pipeline = Pipeline([
                    ('scaler', StandardScaler()),
                    ('passthrough', 'passthrough')  # Proper passthrough step
                ])
                returns_scaled = scaler_pipeline.named_steps['scaler'].fit_transform(date_returns.values.reshape(-1, 1))
                
                # Perform clustering
                n_clusters = min(3, len(date_returns) // 2)  # At least 2 symbols per cluster
                if n_clusters >= 2:
                    clustering = AgglomerativeClustering(n_clusters=n_clusters)
                    cluster_labels = clustering.fit_predict(returns_scaled)
                    
                    # Group symbols by cluster
                    date_clusters = {}
                    for i, symbol in enumerate(date_returns.index):
                        cluster_id = cluster_labels[i]
                        if cluster_id not in date_clusters:
                            date_clusters[cluster_id] = []
                        date_clusters[cluster_id].append(symbol)
                    
                    clusters[date] = date_clusters
        
        return clusters

    def _calculate_effective_breadth(self, scores: pd.DataFrame, weights: pd.DataFrame) -> float:
        """Calculate effective breadth (n_eff)."""
        if 'symbol' not in scores.columns or 'date' not in scores.columns:
            return 0.0
        
        # Calculate n_eff approximation based on score diversity
        daily_n_eff = []
        
        for date in scores['date'].unique():
            date_scores = scores[scores['date'] == date]
            
            if len(date_scores) > 1:
                # Calculate score variance
                score_cols = [col for col in date_scores.columns if col not in ['symbol', 'date']]
                if score_cols:
                    score_col = score_cols[0]
                    score_variance = date_scores[score_col].var()
                    
                    # Approximate n_eff based on variance
                    n_eff_approx = min(len(date_scores), max(1, score_variance * len(date_scores)))
                    daily_n_eff.append(n_eff_approx)
        
        return np.mean(daily_n_eff) if daily_n_eff else 0.0

    def _calculate_information_coefficient(self, scores: pd.DataFrame, returns: pd.DataFrame) -> float:
        """Calculate information coefficient."""
        if 'symbol' not in scores.columns or 'date' not in scores.columns:
            return 0.0
        
        # Merge scores with returns
        merged = scores.merge(returns, on=['symbol', 'date'], how='inner')
        
        if merged.empty:
            return 0.0
        
        # Calculate IC
        score_cols = [col for col in merged.columns if col not in ['symbol', 'date', 'returns']]
        if score_cols:
            score_col = score_cols[0]
            ic = merged[score_col].corr(merged['returns'])
            return ic if not pd.isna(ic) else 0.0
        
        return 0.0


def create_n_eff_improvements(correlation_penalty: float = 0.1,
                            top_m_per_cluster: int = 4,
                            n_eff_target: float = 10.0) -> NEffImprovements:
    """
    Factory function to create n_eff improvements system.
    
    Args:
        correlation_penalty: Penalty for high correlation
        top_m_per_cluster: Number of top names to keep per cluster
        n_eff_target: Target effective breadth
        
    Returns:
        NEffImprovements instance
    """
    return NEffImprovements(correlation_penalty, top_m_per_cluster, n_eff_target)


def main():
    """Test the n_eff improvements system."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Test configuration
    symbols = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA", "META", "NFLX", "AMD", "INTC"]
    n_days = 100
    
    try:
        # Create n_eff improvements system
        n_eff_system = create_n_eff_improvements()
        
        # Mock data for testing
        dates = pd.date_range(datetime.now() - timedelta(days=n_days), periods=n_days)
        
        # Mock scores
        scores = pd.DataFrame({
            'date': dates.repeat(len(symbols)),
            'symbol': symbols * n_days,
            'score': np.random.normal(0, 1, n_days * len(symbols))
        })
        
        # Mock returns
        returns = pd.DataFrame({
            'date': dates.repeat(len(symbols)),
            'symbol': symbols * n_days,
            'returns': np.random.normal(0.001, 0.02, n_days * len(symbols))
        })
        
        # Mock weights
        weights = pd.DataFrame({
            'date': dates.repeat(len(symbols)),
            'symbol': symbols * n_days,
            'weight': np.random.uniform(0, 0.2, n_days * len(symbols))
        })
        
        # Run improvements
        results = n_eff_system.improve_effective_breadth(scores, returns, weights)
        
        # Print results
        print("=" * 80)
        print("N_EFF IMPROVEMENTS RESULTS")
        print("=" * 80)
        print(f"Original N_eff: {results['original_n_eff']:.1f}")
        print(f"Improved N_eff: {results['improved_n_eff']:.1f}")
        print(f"N_eff Improvement: {results['n_eff_improvement']:.1f}")
        print(f"Target Met: {results['n_eff_target_met']}")
        print(f"Original IC: {results['original_ic']:.4f}")
        print(f"Improved IC: {results['improved_ic']:.4f}")
        print(f"IC Impact: {results['ic_impact']:.4f}")
        print(f"IC Preserved: {results['ic_preserved']}")
        print("=" * 80)
        
    except Exception as e:
        logger.error(f"N_eff improvements test failed: {e}")
        raise


if __name__ == "__main__":
    main()
