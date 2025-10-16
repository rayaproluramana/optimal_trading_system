#!/usr/bin/env python3
"""
Correlation-cluster Cap (Stop "One Big Bet")
Prevents concentration in correlated assets by enforcing cluster-level caps
"""

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform
from typing import Tuple, Dict, List
import warnings
warnings.filterwarnings('ignore')

def cluster_ids(corr: np.ndarray, 
               max_dist: float = 0.7, 
               method: str = "ward") -> np.ndarray:
    """
    Generate cluster IDs based on correlation matrix
    
    Args:
        corr: Correlation matrix (n,n)
        max_dist: Maximum distance threshold for clustering
        method: Linkage method ("ward", "complete", "average")
        
    Returns:
        Cluster labels (n,) - same order as corr index/cols
    """
    # Convert correlation to distance
    # Distance = sqrt(0.5 * (1 - correlation))
    D = np.sqrt(0.5 * (1 - np.clip(corr, -1, 1)))
    
    # Convert to condensed distance matrix
    condensed_dist = squareform(D[np.triu_indices_from(D, k=1)])
    
    # Perform hierarchical clustering
    Z = linkage(condensed_dist, method=method)
    
    # Get cluster labels
    labels = fcluster(Z, t=max_dist, criterion='distance')
    
    return labels

def enforce_cluster_caps(weights_df: pd.DataFrame, 
                        corr: np.ndarray, 
                        cap: float = 0.30,
                        max_dist: float = 0.7) -> pd.DataFrame:
    """
    Enforce cluster-level position caps
    
    Args:
        weights_df: DataFrame with 'weight' column
        corr: Correlation matrix
        cap: Maximum weight per cluster
        max_dist: Clustering distance threshold
        
    Returns:
        DataFrame with adjusted weights
    """
    w = weights_df.copy()
    
    # Get cluster labels
    labels = cluster_ids(corr, max_dist=max_dist)
    w['cluster'] = labels
    
    # Apply cluster caps
    for cluster_id in np.unique(labels):
        cluster_mask = (w['cluster'] == cluster_id)
        cluster_weight = w.loc[cluster_mask, 'weight'].sum()
        
        if cluster_weight > cap:
            # Scale down cluster weights proportionally
            scale_factor = cap / cluster_weight
            w.loc[cluster_mask, 'weight'] *= scale_factor
    
    # Renormalize to maintain total weight
    original_total = weights_df['weight'].sum()
    w['weight'] = w['weight'] / w['weight'].sum() * original_total
    
    return w

def analyze_cluster_concentration(weights_df: pd.DataFrame, 
                                corr: np.ndarray,
                                max_dist: float = 0.7) -> Dict:
    """
    Analyze cluster concentration in portfolio
    
    Args:
        weights_df: DataFrame with weights
        corr: Correlation matrix
        max_dist: Clustering distance threshold
        
    Returns:
        Dictionary with cluster analysis
    """
    labels = cluster_ids(corr, max_dist=max_dist)
    
    cluster_analysis = []
    for cluster_id in np.unique(labels):
        cluster_mask = (labels == cluster_id)
        cluster_weight = weights_df.loc[cluster_mask, 'weight'].sum()
        cluster_size = np.sum(cluster_mask)
        
        cluster_analysis.append({
            'cluster_id': cluster_id,
            'weight': cluster_weight,
            'size': cluster_size,
            'avg_correlation': np.mean(corr[cluster_mask][:, cluster_mask])
        })
    
    cluster_df = pd.DataFrame(cluster_analysis)
    
    return {
        'cluster_summary': cluster_df,
        'max_cluster_weight': cluster_df['weight'].max(),
        'num_clusters': len(cluster_df),
        'concentration_ratio': cluster_df['weight'].max() / cluster_df['weight'].sum()
    }

def optimize_cluster_caps(weights_df: pd.DataFrame,
                         corr: np.ndarray,
                         target_cap: float = 0.30,
                         max_dist_range: Tuple[float, float] = (0.5, 0.9)) -> Dict:
    """
    Find optimal cluster cap parameters
    
    Args:
        weights_df: DataFrame with weights
        corr: Correlation matrix
        target_cap: Target cluster cap
        max_dist_range: Range of distance thresholds to test
        
    Returns:
        Dictionary with optimization results
    """
    distances = np.linspace(max_dist_range[0], max_dist_range[1], 10)
    results = []
    
    for max_dist in distances:
        analysis = analyze_cluster_concentration(weights_df, corr, max_dist)
        
        results.append({
            'max_dist': max_dist,
            'num_clusters': analysis['num_clusters'],
            'max_cluster_weight': analysis['max_cluster_weight'],
            'concentration_ratio': analysis['concentration_ratio']
        })
    
    results_df = pd.DataFrame(results)
    
    # Find optimal distance threshold
    # Balance between number of clusters and concentration
    optimal_idx = results_df['concentration_ratio'].idxmin()
    optimal_dist = results_df.loc[optimal_idx, 'max_dist']
    
    return {
        'results': results_df,
        'optimal_max_dist': optimal_dist,
        'recommended_cap': target_cap
    }

def demo_cluster_caps():
    """Demonstrate correlation cluster caps"""
    print("=== Correlation Cluster Caps Demo ===")
    
    # Generate synthetic data
    np.random.seed(42)
    n_assets = 30
    
    # Create correlated groups
    groups = {
        'Tech': 8,
        'Finance': 6,
        'Healthcare': 5,
        'Energy': 4,
        'Consumer': 7
    }
    
    # Generate correlation matrix with intra-group correlation
    corr = np.eye(n_assets)
    asset_names = []
    
    start_idx = 0
    for group_name, group_size in groups.items():
        end_idx = start_idx + group_size
        
        # High intra-group correlation
        group_corr = np.random.uniform(0.6, 0.8, (group_size, group_size))
        group_corr = (group_corr + group_corr.T) / 2
        np.fill_diagonal(group_corr, 1.0)
        
        corr[start_idx:end_idx, start_idx:end_idx] = group_corr
        
        # Add asset names
        asset_names.extend([f"{group_name}_{i}" for i in range(group_size)])
        
        start_idx = end_idx
    
    # Add some cross-group correlation
    for i in range(n_assets):
        for j in range(i+1, n_assets):
            if corr[i, j] == 0:  # Different groups
                corr[i, j] = corr[j, i] = np.random.uniform(0.1, 0.3)
    
    # Create concentrated portfolio (heavily weighted in Tech)
    weights_data = []
    for i, name in enumerate(asset_names):
        if 'Tech' in name:
            weight = np.random.uniform(0.08, 0.12)  # High tech concentration
        else:
            weight = np.random.uniform(0.01, 0.03)  # Low other weights
        
        weights_data.append({'symbol': name, 'weight': weight})
    
    weights_df = pd.DataFrame(weights_data)
    weights_df['weight'] = weights_df['weight'] / weights_df['weight'].sum()  # Normalize
    
    print(f"Assets: {n_assets}")
    print(f"Original portfolio concentration:")
    print(f"  Max position: {weights_df['weight'].max():.3f}")
    print(f"  Top 5 positions: {weights_df.nlargest(5, 'weight')['weight'].sum():.3f}")
    
    # Analyze clusters
    analysis = analyze_cluster_concentration(weights_df, corr)
    print(f"\nCluster Analysis:")
    print(f"  Number of clusters: {analysis['num_clusters']}")
    print(f"  Max cluster weight: {analysis['max_cluster_weight']:.3f}")
    print(f"  Concentration ratio: {analysis['concentration_ratio']:.3f}")
    
    # Apply cluster caps
    capped_weights = enforce_cluster_caps(weights_df, corr, cap=0.30)
    
    print(f"\nAfter Cluster Caps:")
    print(f"  Max position: {capped_weights['weight'].max():.3f}")
    print(f"  Top 5 positions: {capped_weights.nlargest(5, 'weight')['weight'].sum():.3f}")
    
    # Show cluster breakdown
    print(f"\nCluster Breakdown:")
    cluster_summary = analysis['cluster_summary']
    for _, row in cluster_summary.iterrows():
        print(f"  Cluster {row['cluster_id']}: {row['weight']:.3f} ({row['size']} assets)")
    
    # Optimization analysis
    print(f"\n=== Optimization Analysis ===")
    opt_results = optimize_cluster_caps(weights_df, corr)
    print(f"Optimal distance threshold: {opt_results['optimal_max_dist']:.3f}")
    print(f"Recommended cluster cap: {opt_results['recommended_cap']:.3f}")

if __name__ == "__main__":
    demo_cluster_caps()




