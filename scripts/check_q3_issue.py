import pandas as pd
import numpy as np

def main():
    # Load the daily data
    df = pd.read_csv('results/daily_backtest_data_20251024_095243.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Focus on Q3 2023
    q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
    
    print("=== Q3 2023 Analysis ===")
    print(f"Total days: {len(q3)}")
    print(f"Days with orders > 0: {len(q3[q3['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q3[q3['ret'] != 0])}")
    print(f"ret std: {q3['ret'].std():.6f}")
    print(f"ret mean: {q3['ret'].mean():.6f}")
    print(f"ret min: {q3['ret'].min():.6f}")
    print(f"ret max: {q3['ret'].max():.6f}")
    
    print("\n=== Sample Q3 days ===")
    print(q3[['date', 'orders', 'ret', 'rt_cost_bps']].head(10))
    
    # Check if all returns are zero
    if q3['ret'].std() == 0:
        print("\n*** PROBLEM: All Q3 2023 returns are zero! ***")
        print("This explains why Sharpe is NaN (can't divide by zero)")
        
        # Check the specific days mentioned in the tripwire
        problem_dates = ['2023-09-18', '2023-09-22', '2023-09-26']
        for date_str in problem_dates:
            date_obj = pd.Timestamp(date_str)
            day_data = q3[q3['date'] == date_obj]
            if len(day_data) > 0:
                print(f"\n{date_str}: orders={day_data['orders'].iloc[0]}, ret={day_data['ret'].iloc[0]}")
    
    # Also check Q3 2025 and Q4 2025
    print("\n=== Q3 2025 Analysis ===")
    q3_2025 = df[(df['date'] >= '2025-07-01') & (df['date'] <= '2025-09-30')].copy()
    print(f"Total days: {len(q3_2025)}")
    print(f"Days with orders > 0: {len(q3_2025[q3_2025['orders'] > 0])}")
    print(f"ret std: {q3_2025['ret'].std():.6f}")
    
    print("\n=== Q4 2025 Analysis ===")
    q4_2025 = df[(df['date'] >= '2025-10-01') & (df['date'] <= '2025-10-21')].copy()
    print(f"Total days: {len(q4_2025)}")
    print(f"Days with orders > 0: {len(q4_2025[q4_2025['orders'] > 0])}")
    print(f"ret std: {q4_2025['ret'].std():.6f}")

if __name__ == "__main__":
    main()
