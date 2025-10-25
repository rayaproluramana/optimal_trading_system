#!/usr/bin/env python3
"""
Quarterly Sharpe Comparison Test
Compares Sharpe ratios across different quarters using the current configuration
"""

import pandas as pd
import numpy as np
import yaml
import json
import argparse
import logging
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import sys

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def load_config(config_path):
    """Load configuration from YAML file"""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

def run_backtest_for_period(start_date, end_date, config_path, output_suffix):
    """Run backtest for a specific period and return results"""
    logger.info(f"Running backtest for {start_date} to {end_date}")
    
    cmd = [
        sys.executable, "scripts/run_execution_fixed_patch_kit.py",
        "--config", config_path,
        "--start-date", start_date,
        "--end-date", end_date
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            logger.error(f"Backtest failed for {start_date}-{end_date}: {result.stderr}")
            return None
        
        # Find the generated results file
        results_dir = Path("results")
        results_files = list(results_dir.glob(f"execution_fixed_results_*{output_suffix}*.json"))
        
        if not results_files:
            logger.error(f"No results file found for {start_date}-{end_date}")
            return None
            
        # Load the most recent results file
        latest_file = max(results_files, key=lambda x: x.stat().st_mtime)
        with open(latest_file, 'r') as f:
            results = json.load(f)
        
        return results
        
    except subprocess.TimeoutExpired:
        logger.error(f"Backtest timeout for {start_date}-{end_date}")
        return None
    except Exception as e:
        logger.error(f"Error running backtest for {start_date}-{end_date}: {e}")
        return None

def calculate_quarterly_periods(start_year=2023, end_year=2025):
    """Calculate quarterly periods"""
    quarters = []
    
    for year in range(start_year, end_year + 1):
        for q in range(1, 5):
            if q == 1:
                start = f"{year}-01-01"
                end = f"{year}-03-31"
            elif q == 2:
                start = f"{year}-04-01"
                end = f"{year}-06-30"
            elif q == 3:
                start = f"{year}-07-01"
                end = f"{year}-09-30"
            else:  # q == 4
                start = f"{year}-10-01"
                end = f"{year}-12-31"
            
            quarters.append({
                'quarter': f"{year}Q{q}",
                'start_date': start,
                'end_date': end
            })
    
    return quarters

def calculate_newey_west_sharpe(returns, lags=5):
    """Calculate Newey-West adjusted Sharpe ratio"""
    if len(returns) < 10:
        return np.nan
    
    returns = np.array(returns)
    returns = returns[~np.isnan(returns)]
    
    if len(returns) < 10:
        return np.nan
    
    mean_ret = np.mean(returns)
    std_ret = np.std(returns, ddof=1)
    
    if std_ret == 0:
        return np.nan
    
    # Calculate autocorrelation-adjusted standard error
    n = len(returns)
    autocorr_sum = 0
    
    for lag in range(1, min(lags + 1, n)):
        if n - lag > 0:
            autocorr = np.corrcoef(returns[:-lag], returns[lag:])[0, 1]
            if not np.isnan(autocorr):
                autocorr_sum += (1 - lag / n) * autocorr
    
    # Newey-West standard error
    nw_var = std_ret**2 * (1 + 2 * autocorr_sum)
    nw_std = np.sqrt(nw_var)
    
    # Annualized Sharpe ratio
    sharpe_nw = (mean_ret * 252) / (nw_std * np.sqrt(252))
    
    return sharpe_nw

def analyze_quarterly_results(results_data):
    """Analyze quarterly results and create comparison"""
    analysis = {
        'summary': {
            'total_quarters': len(results_data),
            'successful_quarters': len([r for r in results_data if r is not None]),
            'failed_quarters': len([r for r in results_data if r is None])
        },
        'quarterly_metrics': [],
        'statistics': {}
    }
    
    sharpe_ratios = []
    nw_sharpe_ratios = []
    volatilities = []
    returns = []
    orders_per_day = []
    costs = []
    
    for result in results_data:
        if result is None:
            continue
            
        quarter_data = result.get('quarterly_metrics', {})
        if not quarter_data:
            continue
        
        # Extract metrics
        sharpe = quarter_data.get('sharpe_ratio', np.nan)
        nw_sharpe = quarter_data.get('newey_west_sharpe', np.nan)
        vol = quarter_data.get('volatility', np.nan)
        ann_ret = quarter_data.get('annualized_return', np.nan)
        orders = quarter_data.get('orders_per_day', np.nan)
        cost = quarter_data.get('median_round_trip_cost', np.nan)
        
        analysis['quarterly_metrics'].append({
            'quarter': quarter_data.get('quarter', 'Unknown'),
            'sharpe_ratio': sharpe,
            'newey_west_sharpe': nw_sharpe,
            'volatility': vol,
            'annualized_return': ann_ret,
            'orders_per_day': orders,
            'median_round_trip_cost': cost,
            'total_return': quarter_data.get('total_return', np.nan),
            'max_drawdown': quarter_data.get('max_drawdown', np.nan),
            'win_rate': quarter_data.get('win_rate', np.nan)
        })
        
        if not np.isnan(sharpe):
            sharpe_ratios.append(sharpe)
        if not np.isnan(nw_sharpe):
            nw_sharpe_ratios.append(nw_sharpe)
        if not np.isnan(vol):
            volatilities.append(vol)
        if not np.isnan(ann_ret):
            returns.append(ann_ret)
        if not np.isnan(orders):
            orders_per_day.append(orders)
        if not np.isnan(cost):
            costs.append(cost)
    
    # Calculate statistics
    analysis['statistics'] = {
        'sharpe_ratio': {
            'mean': np.mean(sharpe_ratios) if sharpe_ratios else np.nan,
            'median': np.median(sharpe_ratios) if sharpe_ratios else np.nan,
            'std': np.std(sharpe_ratios) if sharpe_ratios else np.nan,
            'min': np.min(sharpe_ratios) if sharpe_ratios else np.nan,
            'max': np.max(sharpe_ratios) if sharpe_ratios else np.nan,
            'count': len(sharpe_ratios)
        },
        'newey_west_sharpe': {
            'mean': np.mean(nw_sharpe_ratios) if nw_sharpe_ratios else np.nan,
            'median': np.median(nw_sharpe_ratios) if nw_sharpe_ratios else np.nan,
            'std': np.std(nw_sharpe_ratios) if nw_sharpe_ratios else np.nan,
            'min': np.min(nw_sharpe_ratios) if nw_sharpe_ratios else np.nan,
            'max': np.max(nw_sharpe_ratios) if nw_sharpe_ratios else np.nan,
            'count': len(nw_sharpe_ratios)
        },
        'volatility': {
            'mean': np.mean(volatilities) if volatilities else np.nan,
            'median': np.median(volatilities) if volatilities else np.nan,
            'std': np.std(volatilities) if volatilities else np.nan,
            'min': np.min(volatilities) if volatilities else np.nan,
            'max': np.max(volatilities) if volatilities else np.nan,
            'count': len(volatilities)
        },
        'annualized_return': {
            'mean': np.mean(returns) if returns else np.nan,
            'median': np.median(returns) if returns else np.nan,
            'std': np.std(returns) if returns else np.nan,
            'min': np.min(returns) if returns else np.nan,
            'max': np.max(returns) if returns else np.nan,
            'count': len(returns)
        },
        'orders_per_day': {
            'mean': np.mean(orders_per_day) if orders_per_day else np.nan,
            'median': np.median(orders_per_day) if orders_per_day else np.nan,
            'std': np.std(orders_per_day) if orders_per_day else np.nan,
            'min': np.min(orders_per_day) if orders_per_day else np.nan,
            'max': np.max(orders_per_day) if orders_per_day else np.nan,
            'count': len(orders_per_day)
        },
        'median_round_trip_cost': {
            'mean': np.mean(costs) if costs else np.nan,
            'median': np.median(costs) if costs else np.nan,
            'std': np.std(costs) if costs else np.nan,
            'min': np.min(costs) if costs else np.nan,
            'max': np.max(costs) if costs else np.nan,
            'count': len(costs)
        }
    }
    
    return analysis

def create_comparison_report(analysis, output_path):
    """Create a detailed comparison report"""
    report = []
    report.append("# Quarterly Sharpe Comparison Report")
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("")
    
    # Summary
    report.append("## Summary")
    report.append(f"- Total Quarters: {analysis['summary']['total_quarters']}")
    report.append(f"- Successful Quarters: {analysis['summary']['successful_quarters']}")
    report.append(f"- Failed Quarters: {analysis['summary']['failed_quarters']}")
    report.append("")
    
    # Statistics
    report.append("## Statistics")
    stats = analysis['statistics']
    
    for metric_name, metric_stats in stats.items():
        report.append(f"### {metric_name.replace('_', ' ').title()}")
        report.append(f"- Mean: {metric_stats['mean']:.4f}")
        report.append(f"- Median: {metric_stats['median']:.4f}")
        report.append(f"- Std Dev: {metric_stats['std']:.4f}")
        report.append(f"- Min: {metric_stats['min']:.4f}")
        report.append(f"- Max: {metric_stats['max']:.4f}")
        report.append(f"- Count: {metric_stats['count']}")
        report.append("")
    
    # Quarterly Details
    report.append("## Quarterly Details")
    report.append("| Quarter | Sharpe | NW-Sharpe | Volatility | Ann Return | Orders/Day | Costs (bps) | Total Return | Max DD | Win Rate |")
    report.append("|---------|--------|-----------|------------|------------|------------|-------------|-------------|--------|----------|")
    
    for q in analysis['quarterly_metrics']:
        report.append(f"| {q['quarter']} | {q['sharpe_ratio']:.3f} | {q['newey_west_sharpe']:.3f} | {q['volatility']:.3f} | {q['annualized_return']:.3f} | {q['orders_per_day']:.2f} | {q['median_round_trip_cost']:.1f} | {q['total_return']:.3f} | {q['max_drawdown']:.3f} | {q['win_rate']:.3f} |")
    
    report.append("")
    
    # Analysis
    report.append("## Analysis")
    
    sharpe_stats = stats['sharpe_ratio']
    nw_sharpe_stats = stats['newey_west_sharpe']
    
    report.append("### Sharpe Ratio Analysis")
    report.append(f"- **Consistency**: {'High' if sharpe_stats['std'] < 1.0 else 'Medium' if sharpe_stats['std'] < 2.0 else 'Low'}")
    report.append(f"- **Range**: {sharpe_stats['min']:.3f} to {sharpe_stats['max']:.3f}")
    report.append(f"- **Median**: {sharpe_stats['median']:.3f}")
    
    positive_sharpe = len([q for q in analysis['quarterly_metrics'] if q['sharpe_ratio'] > 0])
    total_quarters = len(analysis['quarterly_metrics'])
    positive_rate = positive_sharpe / total_quarters if total_quarters > 0 else 0
    
    report.append(f"- **Positive Quarters**: {positive_sharpe}/{total_quarters} ({positive_rate:.1%})")
    report.append("")
    
    report.append("### Newey-West Sharpe Analysis")
    report.append(f"- **Consistency**: {'High' if nw_sharpe_stats['std'] < 1.0 else 'Medium' if nw_sharpe_stats['std'] < 2.0 else 'Low'}")
    report.append(f"- **Range**: {nw_sharpe_stats['min']:.3f} to {nw_sharpe_stats['max']:.3f}")
    report.append(f"- **Median**: {nw_sharpe_stats['median']:.3f}")
    
    positive_nw_sharpe = len([q for q in analysis['quarterly_metrics'] if q['newey_west_sharpe'] > 0])
    positive_nw_rate = positive_nw_sharpe / total_quarters if total_quarters > 0 else 0
    
    report.append(f"- **Positive Quarters**: {positive_nw_sharpe}/{total_quarters} ({positive_nw_rate:.1%})")
    report.append("")
    
    # Performance by quarter type
    report.append("### Performance by Quarter Type")
    q1_performance = [q for q in analysis['quarterly_metrics'] if 'Q1' in q['quarter']]
    q2_performance = [q for q in analysis['quarterly_metrics'] if 'Q2' in q['quarter']]
    q3_performance = [q for q in analysis['quarterly_metrics'] if 'Q3' in q['quarter']]
    q4_performance = [q for q in analysis['quarterly_metrics'] if 'Q4' in q['quarter']]
    
    for q_type, q_data in [("Q1", q1_performance), ("Q2", q2_performance), ("Q3", q3_performance), ("Q4", q4_performance)]:
        if q_data:
            avg_sharpe = np.mean([q['sharpe_ratio'] for q in q_data if not np.isnan(q['sharpe_ratio'])])
            avg_nw_sharpe = np.mean([q['newey_west_sharpe'] for q in q_data if not np.isnan(q['newey_west_sharpe'])])
            report.append(f"- **{q_type}**: Avg Sharpe {avg_sharpe:.3f}, Avg NW-Sharpe {avg_nw_sharpe:.3f}")
    
    report.append("")
    
    # Recommendations
    report.append("## Recommendations")
    
    if sharpe_stats['std'] > 2.0:
        report.append("- **High volatility in Sharpe ratios** - Consider more conservative parameters")
    
    if positive_rate < 0.6:
        report.append("- **Low positive quarter rate** - Review signal generation and risk management")
    
    if nw_sharpe_stats['median'] < 1.0:
        report.append("- **Low median NW-Sharpe** - Consider tightening execution controls")
    
    if stats['volatility']['mean'] > 0.20:
        report.append("- **High volatility** - Consider volatility targeting adjustments")
    
    if stats['orders_per_day']['mean'] > 3.0:
        report.append("- **High order frequency** - Consider increasing rebalance epsilon")
    
    if stats['median_round_trip_cost']['mean'] > 40:
        report.append("- **High costs** - Consider tightening participation caps")
    
    report.append("")
    report.append("---")
    report.append("*Report generated by Quarterly Sharpe Comparison Tool*")
    
    # Write report
    with open(output_path, 'w') as f:
        f.write('\n'.join(report))
    
    logger.info(f"Comparison report saved to: {output_path}")

def main():
    parser = argparse.ArgumentParser(description='Quarterly Sharpe Comparison Test')
    parser.add_argument('--config', default='config/champion_v2_execution_fixed_patch_kit.yaml',
                       help='Configuration file path')
    parser.add_argument('--start-year', type=int, default=2023,
                       help='Start year for analysis')
    parser.add_argument('--end-year', type=int, default=2025,
                       help='End year for analysis')
    parser.add_argument('--output-dir', default='results',
                       help='Output directory for results')
    parser.add_argument('--max-concurrent', type=int, default=2,
                       help='Maximum concurrent backtests')
    
    args = parser.parse_args()
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Load configuration
    config = load_config(args.config)
    logger.info(f"Loaded configuration from: {args.config}")
    
    # Calculate quarterly periods
    quarters = calculate_quarterly_periods(args.start_year, args.end_year)
    logger.info(f"Calculated {len(quarters)} quarterly periods")
    
    # Run backtests for each quarter
    results = []
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    for i, quarter in enumerate(quarters):
        logger.info(f"Processing quarter {i+1}/{len(quarters)}: {quarter['quarter']}")
        
        result = run_backtest_for_period(
            quarter['start_date'],
            quarter['end_date'],
            args.config,
            timestamp
        )
        
        if result:
            result['quarter'] = quarter['quarter']
            result['start_date'] = quarter['start_date']
            result['end_date'] = quarter['end_date']
        
        results.append(result)
    
    # Analyze results
    logger.info("Analyzing quarterly results...")
    analysis = analyze_quarterly_results(results)
    
    # Save results
    results_file = output_dir / f"quarterly_comparison_results_{timestamp}.json"
    with open(results_file, 'w') as f:
        json.dump(analysis, f, indent=2, default=str)
    
    # Create report
    report_file = output_dir / f"quarterly_comparison_report_{timestamp}.md"
    create_comparison_report(analysis, report_file)
    
    logger.info(f"Results saved to: {results_file}")
    logger.info(f"Report saved to: {report_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("QUARTERLY SHARPE COMPARISON SUMMARY")
    print("="*80)
    print(f"Total Quarters: {analysis['summary']['total_quarters']}")
    print(f"Successful Quarters: {analysis['summary']['successful_quarters']}")
    print(f"Failed Quarters: {analysis['summary']['failed_quarters']}")
    
    sharpe_stats = analysis['statistics']['sharpe_ratio']
    nw_sharpe_stats = analysis['statistics']['newey_west_sharpe']
    
    print(f"\nSharpe Ratio Statistics:")
    print(f"  Mean: {sharpe_stats['mean']:.3f}")
    print(f"  Median: {sharpe_stats['median']:.3f}")
    print(f"  Std Dev: {sharpe_stats['std']:.3f}")
    print(f"  Range: {sharpe_stats['min']:.3f} to {sharpe_stats['max']:.3f}")
    
    print(f"\nNewey-West Sharpe Statistics:")
    print(f"  Mean: {nw_sharpe_stats['mean']:.3f}")
    print(f"  Median: {nw_sharpe_stats['median']:.3f}")
    print(f"  Std Dev: {nw_sharpe_stats['std']:.3f}")
    print(f"  Range: {nw_sharpe_stats['min']:.3f} to {nw_sharpe_stats['max']:.3f}")
    
    positive_sharpe = len([q for q in analysis['quarterly_metrics'] if q['sharpe_ratio'] > 0])
    total_quarters = len(analysis['quarterly_metrics'])
    positive_rate = positive_sharpe / total_quarters if total_quarters > 0 else 0
    
    print(f"\nPositive Sharpe Quarters: {positive_sharpe}/{total_quarters} ({positive_rate:.1%})")
    print("="*80)

if __name__ == "__main__":
    main()

