import pandas as pd
import numpy as np

def main():
    # Load the daily data
    df = pd.read_csv('results/daily_backtest_data_20251024_093915.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Focus on Q3 2023
    q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
    
    print("=== Q3 2023 Analysis ===")
    print(f"Total days: {len(q3)}")
    print(f"Days with orders > 0: {len(q3[q3['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q3[q3['ret'] != 0])}")
    print(f"Days with both orders > 0 AND ret = 0: {len(q3[(q3['orders'] > 0) & (q3['ret'] == 0)])}")
    print(f"Days with ret_port != 0: {len(q3[q3['ret_port'] != 0])}")
    print(f"Days with both orders > 0 AND ret_port = 0: {len(q3[(q3['orders'] > 0) & (q3['ret_port'] == 0)])}")
    
    print("\n=== Sample Q3 days with orders ===")
    orders_days = q3[q3['orders'] > 0]
    if len(orders_days) > 0:
        print(orders_days[['date', 'orders', 'ret', 'ret_port', 'rt_cost_bps']].head(10))
    else:
        print("No days with orders found!")
    
    print("\n=== Q3 2023 Return Statistics ===")
    print(f"ret_port mean: {q3['ret_port'].mean():.6f}")
    print(f"ret_port std: {q3['ret_port'].std():.6f}")
    print(f"ret_port min: {q3['ret_port'].min():.6f}")
    print(f"ret_port max: {q3['ret_port'].max():.6f}")
    print(f"ret_port non-zero count: {(q3['ret_port'] != 0).sum()}")
    
    # Check if all returns are zero
    if q3['ret_port'].std() == 0:
        print("\n*** PROBLEM: All Q3 2023 returns are zero! ***")
        print("This explains why Sharpe is NaN (can't divide by zero)")
        
        # Check the specific days mentioned in the tripwire
        problem_dates = ['2023-09-18', '2023-09-22', '2023-09-26']
        for date_str in problem_dates:
            date_obj = pd.Timestamp(date_str)
            day_data = q3[q3['date'] == date_obj]
            if len(day_data) > 0:
                print(f"\n{date_str}: orders={day_data['orders'].iloc[0]}, ret_port={day_data['ret_port'].iloc[0]}")
    
    # Also check Q3 2025 and Q4 2025
    print("\n=== Q3 2025 Analysis ===")
    q3_2025 = df[(df['date'] >= '2025-07-01') & (df['date'] <= '2025-09-30')].copy()
    print(f"Total days: {len(q3_2025)}")
    print(f"Days with orders > 0: {len(q3_2025[q3_2025['orders'] > 0])}")
    print(f"ret_port std: {q3_2025['ret_port'].std():.6f}")
    
    print("\n=== Q4 2025 Analysis ===")
    q4_2025 = df[(df['date'] >= '2025-10-01') & (df['date'] <= '2025-10-21')].copy()
    print(f"Total days: {len(q4_2025)}")
    print(f"Days with orders > 0: {len(q4_2025[q4_2025['orders'] > 0])}")
    print(f"ret_port std: {q4_2025['ret_port'].std():.6f}")

if __name__ == "__main__":
    main()

