#!/usr/bin/env python3
"""
Surgical Grid Test Runner
Runs the 9-combo grid test with different parameter combinations
"""

import subprocess
import sys
from pathlib import Path
import json
import pandas as pd
from datetime import datetime

def run_grid_test():
    """Run the 9-combo grid test."""
    
    # Grid parameters as specified
    grid_combinations = [
        # Common settings
        {
            'name': 'base_uptrend_5_12',
            'top_k': 5,
            'vol_target_annual': 0.12,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.30,
            'volume_thr': 1.3,
            'disable_nearbreak': False
        },
        {
            'name': 'base_uptrend_5_10',
            'top_k': 5,
            'vol_target_annual': 0.10,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.30,
            'volume_thr': 1.3,
            'disable_nearbreak': False
        },
        {
            'name': 'base_uptrend_7_12',
            'top_k': 7,
            'vol_target_annual': 0.12,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.30,
            'volume_thr': 1.3,
            'disable_nearbreak': False
        },
        {
            'name': 'base_uptrend_7_10',
            'top_k': 7,
            'vol_target_annual': 0.10,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.30,
            'volume_thr': 1.3,
            'disable_nearbreak': False
        },
        {
            'name': 'conservative_uptrend_5_12',
            'top_k': 5,
            'vol_target_annual': 0.12,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.35,
            'volume_thr': 1.5,
            'disable_nearbreak': False
        },
        {
            'name': 'conservative_uptrend_5_10',
            'top_k': 5,
            'vol_target_annual': 0.10,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.35,
            'volume_thr': 1.5,
            'disable_nearbreak': False
        },
        {
            'name': 'conservative_uptrend_7_12',
            'top_k': 7,
            'vol_target_annual': 0.12,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.35,
            'volume_thr': 1.5,
            'disable_nearbreak': False
        },
        {
            'name': 'conservative_uptrend_7_10',
            'top_k': 7,
            'vol_target_annual': 0.10,
            'regime_threshold': 0.60,
            'breakout_up_thr': 0.35,
            'volume_thr': 1.5,
            'disable_nearbreak': False
        },
        {
            'name': 'chop_posture_5_12',
            'top_k': 5,
            'vol_target_annual': 0.12,
            'regime_threshold': 0.55,
            'breakout_up_thr': 0.45,
            'volume_thr': 1.8,
            'disable_nearbreak': True
        }
    ]
    
    results = []
    
    print("="*80)
    print("SURGICAL GRID TEST - 9 COMBINATIONS")
    print("="*80)
    
    for i, combo in enumerate(grid_combinations, 1):
        print(f"\n[{i}/9] Running: {combo['name']}")
        print("-" * 50)
        
        # Build command
        cmd = [
            sys.executable, "scripts/run_configurable_backtest.py",
            "--start-date", "2022-01-01",
            "--end-date", "2023-12-31",
            "--universe", "nifty_200",
            "--max-symbols", "141",
            "--vol-target-annual", str(combo['vol_target_annual']),
            "--top-k", str(combo['top_k']),
            "--name-cap", "0.08",
            "--rebalance-epsilon-bps", "50",
            "--regime-threshold", str(combo['regime_threshold']),
            "--breakout-up-thr", str(combo['breakout_up_thr']),
            "--volume-thr", str(combo['volume_thr']),
            "--vol-lookback-days", "30",
            "--drawdown-throttle", "1.8",
            "--timing-neutralization",
            "--mtm-gate",
            "--sector-neutralization"
        ]
        
        if combo['disable_nearbreak']:
            cmd.append("--disable-nearbreak")
        
        try:
            # Run the backtest
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            if result.returncode == 0:
                # Parse the output to extract metrics
                output_lines = result.stdout.split('\n')
                metrics = {}
                
                for line in output_lines:
                    if 'Total Return:' in line:
                        metrics['total_return'] = float(line.split(':')[1].strip().replace('%', '')) / 100
                    elif 'Sharpe Ratio:' in line:
                        metrics['sharpe_ratio'] = float(line.split(':')[1].strip())
                    elif 'Volatility:' in line:
                        metrics['volatility'] = float(line.split(':')[1].strip().replace('%', '')) / 100
                    elif 'Max Drawdown:' in line:
                        metrics['max_drawdown'] = float(line.split(':')[1].strip().replace('%', '')) / 100
                    elif 'Win Rate:' in line:
                        metrics['win_rate'] = float(line.split(':')[1].strip().replace('%', '')) / 100
                    elif 'Signals Generated:' in line:
                        metrics['num_signals'] = int(line.split(':')[1].strip())
                
                # Add combo parameters
                metrics.update(combo)
                results.append(metrics)
                
                print(f"SUCCESS: Return={metrics['total_return']:.2%}, Sharpe={metrics['sharpe_ratio']:.2f}, Vol={metrics['volatility']:.2%}")
                
            else:
                print(f"FAILED: {result.stderr}")
                results.append({
                    **combo,
                    'total_return': None,
                    'sharpe_ratio': None,
                    'volatility': None,
                    'max_drawdown': None,
                    'win_rate': None,
                    'num_signals': None,
                    'error': result.stderr
                })
                
        except subprocess.TimeoutExpired:
            print(f"TIMEOUT: {combo['name']}")
            results.append({
                **combo,
                'total_return': None,
                'sharpe_ratio': None,
                'volatility': None,
                'max_drawdown': None,
                'win_rate': None,
                'num_signals': None,
                'error': 'Timeout'
            })
        except Exception as e:
            print(f"ERROR: {combo['name']} - {e}")
            results.append({
                **combo,
                'total_return': None,
                'sharpe_ratio': None,
                'volatility': None,
                'max_drawdown': None,
                'win_rate': None,
                'num_signals': None,
                'error': str(e)
            })
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = Path("results") / f"surgical_grid_results_{timestamp}.json"
    
    with open(results_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    # Create summary DataFrame
    df_results = pd.DataFrame(results)
    
    # Save CSV
    csv_file = Path("results") / f"surgical_grid_summary_{timestamp}.csv"
    df_results.to_csv(csv_file, index=False)
    
    # Print summary
    print("\n" + "="*80)
    print("SURGICAL GRID TEST SUMMARY")
    print("="*80)
    
    # Filter successful results
    successful_results = df_results[df_results['total_return'].notna()]
    
    if len(successful_results) > 0:
        print(f"\nSuccessful runs: {len(successful_results)}/9")
        print("\nTop 3 by Sharpe Ratio:")
        top_sharpe = successful_results.nlargest(3, 'sharpe_ratio')[['name', 'total_return', 'sharpe_ratio', 'volatility', 'max_drawdown']]
        for _, row in top_sharpe.iterrows():
            print(f"  {row['name']}: Return={row['total_return']:.2%}, Sharpe={row['sharpe_ratio']:.2f}, Vol={row['volatility']:.2%}, DD={row['max_drawdown']:.2%}")
        
        print("\nTop 3 by Total Return:")
        top_return = successful_results.nlargest(3, 'total_return')[['name', 'total_return', 'sharpe_ratio', 'volatility', 'max_drawdown']]
        for _, row in top_return.iterrows():
            print(f"  {row['name']}: Return={row['total_return']:.2%}, Sharpe={row['sharpe_ratio']:.2f}, Vol={row['volatility']:.2%}, DD={row['max_drawdown']:.2%}")
        
        print("\nParameter Analysis:")
        print(f"  Best Top K: {successful_results.groupby('top_k')['sharpe_ratio'].mean().idxmax()}")
        print(f"  Best Vol Target: {successful_results.groupby('vol_target_annual')['sharpe_ratio'].mean().idxmax()}")
        print(f"  Best Breakout Threshold: {successful_results.groupby('breakout_up_thr')['sharpe_ratio'].mean().idxmax()}")
        print(f"  Best Volume Threshold: {successful_results.groupby('volume_thr')['sharpe_ratio'].mean().idxmax()}")
        
        # Check if volatility targets are met
        vol_target_met = successful_results[successful_results['volatility'] <= 0.15]
        print(f"\nVolatility Target (≤15%) Met: {len(vol_target_met)}/{len(successful_results)} runs")
        
        if len(vol_target_met) > 0:
            print("Runs meeting volatility target:")
            for _, row in vol_target_met.iterrows():
                print(f"  {row['name']}: Vol={row['volatility']:.2%}, Sharpe={row['sharpe_ratio']:.2f}")
    
    else:
        print("No successful runs!")
    
    print(f"\nFiles saved:")
    print(f"  Results: {results_file}")
    print(f"  Summary: {csv_file}")
    print("="*80)
    
    return results

if __name__ == "__main__":
    run_grid_test()
