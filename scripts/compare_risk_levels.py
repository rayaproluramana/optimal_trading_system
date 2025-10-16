"""
Compare backtest results across different risk strictness levels.
"""

import argparse
import json
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


def load_results(exp_id: str, results_dir: str = "artifacts/validation_results") -> dict:
    """Load results for a specific experiment ID."""
    results_path = Path(results_dir) / f"{exp_id}.json"
    
    if not results_path.exists():
        logger.warning(f"Results file not found: {results_path}")
        return None
    
    with open(results_path, 'r') as f:
        return json.load(f)


def compare_metrics(results_dict: dict) -> pd.DataFrame:
    """
    Compare key metrics across experiments.
    
    Args:
        results_dict: Dictionary mapping exp_id to results
    
    Returns:
        DataFrame with metrics comparison
    """
    metrics = []
    
    for exp_id, results in results_dict.items():
        if results is None:
            continue
        
        # Extract risk analytics if available
        risk_analytics = results.get('risk_analytics', {})
        
        metric_row = {
            'exp_id': exp_id,
            'strictness': risk_analytics.get('strictness_level', 'N/A'),
            'total_trades': results.get('total_trades', 0),
            'total_blocks': risk_analytics.get('total_blocks', 0),
            'block_rate': risk_analytics.get('total_blocks', 0) / max(1, risk_analytics.get('total_blocks', 0) + results.get('total_trades', 1)),
            'total_pnl': results.get('total_pnl', 0),
            'sharpe_ratio': results.get('sharpe_ratio', 0),
            'sharpe_nw': results.get('sharpe_nw', 0),
            'hit_rate': results.get('hit_rate', 0),
            'precision_at_k': results.get('avg_precision_at_k', 0),
            'rank_ic': risk_analytics.get('rank_ic', 0),
            'turnover': risk_analytics.get('turnover', 0)
        }
        
        metrics.append(metric_row)
    
    return pd.DataFrame(metrics)


def plot_comparison(df: pd.DataFrame, output_dir: str = "artifacts/risk_comparison"):
    """Plot comparison charts."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    fig.suptitle('Risk Strictness Comparison', fontsize=16)
    
    # Plot 1: Block Rate
    ax = axes[0, 0]
    ax.bar(df['strictness'].astype(str), df['block_rate'])
    ax.set_title('Block Rate by Strictness')
    ax.set_xlabel('Strictness Level')
    ax.set_ylabel('Block Rate')
    ax.set_ylim(0, 1)
    
    # Plot 2: Total Trades
    ax = axes[0, 1]
    ax.bar(df['strictness'].astype(str), df['total_trades'])
    ax.set_title('Total Trades by Strictness')
    ax.set_xlabel('Strictness Level')
    ax.set_ylabel('Number of Trades')
    
    # Plot 3: Total P&L
    ax = axes[0, 2]
    ax.bar(df['strictness'].astype(str), df['total_pnl'])
    ax.set_title('Total P&L by Strictness')
    ax.set_xlabel('Strictness Level')
    ax.set_ylabel('P&L')
    
    # Plot 4: Sharpe Ratio
    ax = axes[1, 0]
    ax.bar(df['strictness'].astype(str), df['sharpe_ratio'], label='Plain Sharpe')
    ax.bar(df['strictness'].astype(str), df['sharpe_nw'], alpha=0.7, label='NW Sharpe')
    ax.set_title('Sharpe Ratio by Strictness')
    ax.set_xlabel('Strictness Level')
    ax.set_ylabel('Sharpe Ratio')
    ax.legend()
    
    # Plot 5: Hit Rate & Precision
    ax = axes[1, 1]
    x = range(len(df))
    width = 0.35
    ax.bar([i - width/2 for i in x], df['hit_rate'], width, label='Hit Rate')
    ax.bar([i + width/2 for i in x], df['precision_at_k'], width, label='Precision@K')
    ax.set_title('Hit Rate & Precision@K by Strictness')
    ax.set_xlabel('Strictness Level')
    ax.set_xticks(x)
    ax.set_xticklabels(df['strictness'].astype(str))
    ax.set_ylabel('Rate')
    ax.legend()
    
    # Plot 6: Turnover
    ax = axes[1, 2]
    ax.bar(df['strictness'].astype(str), df['turnover'])
    ax.set_title('Turnover by Strictness')
    ax.set_xlabel('Strictness Level')
    ax.set_ylabel('Turnover')
    
    plt.tight_layout()
    plt.savefig(Path(output_dir) / 'risk_comparison.png', dpi=300, bbox_inches='tight')
    logger.info(f"Saved comparison plot to {output_dir}/risk_comparison.png")
    plt.close()


def plot_block_reasons(results_dict: dict, output_dir: str = "artifacts/risk_comparison"):
    """Plot blocking reasons breakdown."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    fig, axes = plt.subplots(1, len(results_dict), figsize=(6*len(results_dict), 6))
    if len(results_dict) == 1:
        axes = [axes]
    
    fig.suptitle('Blocking Reasons by Strictness Level', fontsize=16)
    
    for idx, (exp_id, results) in enumerate(results_dict.items()):
        if results is None:
            continue
        
        risk_analytics = results.get('risk_analytics', {})
        block_reasons = risk_analytics.get('block_rate_by_reason', {})
        
        if not block_reasons:
            continue
        
        # Filter out zero values
        block_reasons = {k: v for k, v in block_reasons.items() if v > 0}
        
        ax = axes[idx]
        ax.pie(block_reasons.values(), labels=block_reasons.keys(), autopct='%1.1f%%')
        strictness = risk_analytics.get('strictness_level', 'N/A')
        ax.set_title(f'Strictness {strictness}')
    
    plt.tight_layout()
    plt.savefig(Path(output_dir) / 'block_reasons.png', dpi=300, bbox_inches='tight')
    logger.info(f"Saved block reasons plot to {output_dir}/block_reasons.png")
    plt.close()


def main():
    parser = argparse.ArgumentParser(description='Compare risk strictness levels')
    parser.add_argument('--exp-ids', nargs='+', required=True,
                       help='Experiment IDs to compare')
    parser.add_argument('--results-dir', default='artifacts/validation_results',
                       help='Directory containing results')
    parser.add_argument('--output-dir', default='artifacts/risk_comparison',
                       help='Directory for output plots')
    
    args = parser.parse_args()
    
    # Load all results
    results_dict = {}
    for exp_id in args.exp_ids:
        results = load_results(exp_id, args.results_dir)
        if results is not None:
            results_dict[exp_id] = results
    
    if not results_dict:
        logger.error("No valid results found")
        return
    
    # Compare metrics
    df = compare_metrics(results_dict)
    print("\n" + "="*80)
    print("RISK STRICTNESS COMPARISON")
    print("="*80)
    print(df.to_string(index=False))
    print("="*80)
    
    # Save to CSV
    csv_path = Path(args.output_dir) / 'comparison.csv'
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv_path, index=False)
    logger.info(f"Saved comparison to {csv_path}")
    
    # Create plots
    plot_comparison(df, args.output_dir)
    plot_block_reasons(results_dict, args.output_dir)
    
    print(f"\nPlots saved to {args.output_dir}/")


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    main()



