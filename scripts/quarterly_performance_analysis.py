#!/usr/bin/env python3
"""
Quarterly Performance Analysis from Daily CSV
Analyzes quarterly Sharpe ratios from existing daily backtest data
"""

import pandas as pd
import numpy as np
import json
import argparse
import logging
from datetime import datetime
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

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

def analyze_quarterly_performance(daily_csv_path):
    """Analyze quarterly performance from daily CSV"""
    logger.info(f"Loading daily data from: {daily_csv_path}")
    
    # Load daily data
    df = pd.read_csv(daily_csv_path)
    df['date'] = pd.to_datetime(df['date'])
    
    # Add quarter information
    df['year'] = df['date'].dt.year
    df['quarter'] = df['date'].dt.quarter
    df['quarter_label'] = df['year'].astype(str) + 'Q' + df['quarter'].astype(str)
    
    # Calculate quarterly metrics
    quarterly_results = []
    
    for quarter_label in sorted(df['quarter_label'].unique()):
        quarter_data = df[df['quarter_label'] == quarter_label].copy()
        
        if len(quarter_data) < 10:  # Skip quarters with insufficient data
            continue
        
        # Calculate returns
        returns = quarter_data['basket_ret'].dropna()
        
        if len(returns) < 10:
            continue
        
        # Basic metrics
        total_return = (1 + returns).prod() - 1
        annualized_return = (1 + total_return) ** (252 / len(returns)) - 1
        volatility = returns.std() * np.sqrt(252)
        
        # Sharpe ratios
        sharpe_classical = annualized_return / volatility if volatility > 0 else np.nan
        sharpe_nw = calculate_newey_west_sharpe(returns)
        
        # Execution metrics
        orders_per_day = quarter_data['orders_parent'].mean()
        costs_median = quarter_data['costs_bps_median'].median()
        costs_mean = quarter_data['costs_bps_median'].mean()
        
        # Coverage metrics
        coverage_mean = quarter_data['join_coverage_pct'].mean()
        
        # Drawdown calculation
        cumulative_returns = (1 + returns).cumprod()
        running_max = cumulative_returns.expanding().max()
        drawdown = (cumulative_returns - running_max) / running_max
        max_drawdown = drawdown.min()
        
        # Win rate
        win_rate = (returns > 0).mean()
        
        quarterly_results.append({
            'quarter': quarter_label,
            'n_days': len(quarter_data),
            'start_date': quarter_data['date'].min().strftime('%Y-%m-%d'),
            'end_date': quarter_data['date'].max().strftime('%Y-%m-%d'),
            'total_return': total_return,
            'annualized_return': annualized_return,
            'volatility': volatility,
            'sharpe_classical': sharpe_classical,
            'sharpe_newey_west': sharpe_nw,
            'max_drawdown': max_drawdown,
            'win_rate': win_rate,
            'orders_per_day': orders_per_day,
            'costs_median': costs_median,
            'costs_mean': costs_mean,
            'coverage_mean': coverage_mean
        })
    
    return quarterly_results

def create_quarterly_report(quarterly_results, output_path):
    """Create detailed quarterly report"""
    report = []
    report.append("# Quarterly Performance Analysis")
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("")
    
    # Summary statistics
    sharpe_classical = [q['sharpe_classical'] for q in quarterly_results if not np.isnan(q['sharpe_classical'])]
    sharpe_nw = [q['sharpe_newey_west'] for q in quarterly_results if not np.isnan(q['sharpe_newey_west'])]
    volatilities = [q['volatility'] for q in quarterly_results if not np.isnan(q['volatility'])]
    returns = [q['annualized_return'] for q in quarterly_results if not np.isnan(q['annualized_return'])]
    orders = [q['orders_per_day'] for q in quarterly_results if not np.isnan(q['orders_per_day'])]
    costs = [q['costs_median'] for q in quarterly_results if not np.isnan(q['costs_median'])]
    
    report.append("## Summary Statistics")
    report.append(f"- Total Quarters Analyzed: {len(quarterly_results)}")
    report.append(f"- Quarters with Valid Sharpe: {len(sharpe_classical)}")
    report.append("")
    
    if sharpe_classical:
        report.append("### Sharpe Ratio (Classical)")
        report.append(f"- Mean: {np.mean(sharpe_classical):.3f}")
        report.append(f"- Median: {np.median(sharpe_classical):.3f}")
        report.append(f"- Std Dev: {np.std(sharpe_classical):.3f}")
        report.append(f"- Min: {np.min(sharpe_classical):.3f}")
        report.append(f"- Max: {np.max(sharpe_classical):.3f}")
        report.append("")
    
    if sharpe_nw:
        report.append("### Sharpe Ratio (Newey-West)")
        report.append(f"- Mean: {np.mean(sharpe_nw):.3f}")
        report.append(f"- Median: {np.median(sharpe_nw):.3f}")
        report.append(f"- Std Dev: {np.std(sharpe_nw):.3f}")
        report.append(f"- Min: {np.min(sharpe_nw):.3f}")
        report.append(f"- Max: {np.max(sharpe_nw):.3f}")
        report.append("")
    
    # Quarterly details table
    report.append("## Quarterly Details")
    report.append("| Quarter | Days | Sharpe | NW-Sharpe | Vol | Ann Ret | Orders/Day | Costs (bps) | Max DD | Win Rate | Coverage |")
    report.append("|---------|------|--------|-----------|-----|---------|------------|-------------|--------|----------|----------|")
    
    for q in quarterly_results:
        report.append(f"| {q['quarter']} | {q['n_days']} | {q['sharpe_classical']:.3f} | {q['sharpe_newey_west']:.3f} | {q['volatility']:.3f} | {q['annualized_return']:.3f} | {q['orders_per_day']:.2f} | {q['costs_median']:.1f} | {q['max_drawdown']:.3f} | {q['win_rate']:.3f} | {q['coverage_mean']:.1f}% |")
    
    report.append("")
    
    # Analysis by quarter type
    report.append("## Performance by Quarter Type")
    
    q1_data = [q for q in quarterly_results if 'Q1' in q['quarter']]
    q2_data = [q for q in quarterly_results if 'Q2' in q['quarter']]
    q3_data = [q for q in quarterly_results if 'Q3' in q['quarter']]
    q4_data = [q for q in quarterly_results if 'Q4' in q['quarter']]
    
    for q_type, q_data in [("Q1", q1_data), ("Q2", q2_data), ("Q3", q3_data), ("Q4", q4_data)]:
        if q_data:
            avg_sharpe = np.mean([q['sharpe_classical'] for q in q_data if not np.isnan(q['sharpe_classical'])])
            avg_nw_sharpe = np.mean([q['sharpe_newey_west'] for q in q_data if not np.isnan(q['sharpe_newey_west'])])
            avg_vol = np.mean([q['volatility'] for q in q_data if not np.isnan(q['volatility'])])
            avg_orders = np.mean([q['orders_per_day'] for q in q_data if not np.isnan(q['orders_per_day'])])
            
            report.append(f"- **{q_type}** ({len(q_data)} quarters): Avg Sharpe {avg_sharpe:.3f}, Avg NW-Sharpe {avg_nw_sharpe:.3f}, Avg Vol {avg_vol:.3f}, Avg Orders {avg_orders:.2f}")
    
    report.append("")
    
    # Positive quarter analysis
    positive_sharpe = len([q for q in quarterly_results if q['sharpe_classical'] > 0])
    positive_nw_sharpe = len([q for q in quarterly_results if q['sharpe_newey_west'] > 0])
    total_quarters = len(quarterly_results)
    
    report.append("## Positive Performance Analysis")
    report.append(f"- **Classical Sharpe > 0**: {positive_sharpe}/{total_quarters} ({positive_sharpe/total_quarters:.1%})")
    report.append(f"- **NW-Sharpe > 0**: {positive_nw_sharpe}/{total_quarters} ({positive_nw_sharpe/total_quarters:.1%})")
    report.append("")
    
    # Consistency analysis
    if sharpe_classical:
        sharpe_std = np.std(sharpe_classical)
        consistency = "High" if sharpe_std < 1.0 else "Medium" if sharpe_std < 2.0 else "Low"
        report.append(f"- **Sharpe Consistency**: {consistency} (std: {sharpe_std:.3f})")
    
    if sharpe_nw:
        nw_sharpe_std = np.std(sharpe_nw)
        nw_consistency = "High" if nw_sharpe_std < 1.0 else "Medium" if nw_sharpe_std < 2.0 else "Low"
        report.append(f"- **NW-Sharpe Consistency**: {nw_consistency} (std: {nw_sharpe_std:.3f})")
    
    report.append("")
    
    # Recommendations
    report.append("## Recommendations")
    
    if sharpe_classical and np.std(sharpe_classical) > 2.0:
        report.append("- **High Sharpe volatility** - Consider more conservative parameters")
    
    if positive_sharpe / total_quarters < 0.6:
        report.append("- **Low positive quarter rate** - Review signal generation and risk management")
    
    if sharpe_nw and np.median(sharpe_nw) < 1.0:
        report.append("- **Low median NW-Sharpe** - Consider tightening execution controls")
    
    if volatilities and np.mean(volatilities) > 0.20:
        report.append("- **High volatility** - Consider volatility targeting adjustments")
    
    if orders and np.mean(orders) > 3.0:
        report.append("- **High order frequency** - Consider increasing rebalance epsilon")
    
    if costs and np.mean(costs) > 40:
        report.append("- **High costs** - Consider tightening participation caps")
    
    report.append("")
    report.append("---")
    report.append("*Report generated by Quarterly Performance Analysis Tool*")
    
    # Write report
    with open(output_path, 'w') as f:
        f.write('\n'.join(report))
    
    logger.info(f"Quarterly report saved to: {output_path}")

def main():
    parser = argparse.ArgumentParser(description='Quarterly Performance Analysis from Daily CSV')
    parser.add_argument('--daily_csv', required=True,
                       help='Path to daily backtest CSV file')
    parser.add_argument('--output_dir', default='results',
                       help='Output directory for results')
    
    args = parser.parse_args()
    
    # Create output directory
    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)
    
    # Analyze quarterly performance
    logger.info("Analyzing quarterly performance...")
    quarterly_results = analyze_quarterly_performance(args.daily_csv)
    
    # Save results
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    results_file = output_dir / f"quarterly_analysis_results_{timestamp}.json"
    with open(results_file, 'w') as f:
        json.dump(quarterly_results, f, indent=2, default=str)
    
    # Create report
    report_file = output_dir / f"quarterly_analysis_report_{timestamp}.md"
    create_quarterly_report(quarterly_results, report_file)
    
    logger.info(f"Results saved to: {results_file}")
    logger.info(f"Report saved to: {report_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("QUARTERLY PERFORMANCE ANALYSIS SUMMARY")
    print("="*80)
    print(f"Total Quarters Analyzed: {len(quarterly_results)}")
    
    sharpe_classical = [q['sharpe_classical'] for q in quarterly_results if not np.isnan(q['sharpe_classical'])]
    sharpe_nw = [q['sharpe_newey_west'] for q in quarterly_results if not np.isnan(q['sharpe_newey_west'])]
    
    if sharpe_classical:
        print(f"\nClassical Sharpe Statistics:")
        print(f"  Mean: {np.mean(sharpe_classical):.3f}")
        print(f"  Median: {np.median(sharpe_classical):.3f}")
        print(f"  Std Dev: {np.std(sharpe_classical):.3f}")
        print(f"  Range: {np.min(sharpe_classical):.3f} to {np.max(sharpe_classical):.3f}")
    
    if sharpe_nw:
        print(f"\nNewey-West Sharpe Statistics:")
        print(f"  Mean: {np.mean(sharpe_nw):.3f}")
        print(f"  Median: {np.median(sharpe_nw):.3f}")
        print(f"  Std Dev: {np.std(sharpe_nw):.3f}")
        print(f"  Range: {np.min(sharpe_nw):.3f} to {np.max(sharpe_nw):.3f}")
    
    positive_sharpe = len([q for q in quarterly_results if q['sharpe_classical'] > 0])
    total_quarters = len(quarterly_results)
    positive_rate = positive_sharpe / total_quarters if total_quarters > 0 else 0
    
    print(f"\nPositive Sharpe Quarters: {positive_sharpe}/{total_quarters} ({positive_rate:.1%})")
    print("="*80)

if __name__ == "__main__":
    main()

