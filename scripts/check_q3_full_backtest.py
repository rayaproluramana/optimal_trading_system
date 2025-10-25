import pandas as pd

def main():
    # Load the full backtest CSV
    df = pd.read_csv('results/daily_backtest_data_20251024_101737.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Check Q3 2023 in the full backtest
    q3_2023 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')]
    
    print("Q3 2023 in full backtest:")
    print(f"Days: {len(q3_2023)}")
    print(f"Days with orders > 0: {len(q3_2023[q3_2023['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q3_2023[q3_2023['ret'] != 0])}")
    print(f"ret std: {q3_2023['ret'].std():.6f}")
    print(f"ret mean: {q3_2023['ret'].mean():.6f}")
    
    # Check Q3 2025
    q3_2025 = df[(df['date'] >= '2025-07-01') & (df['date'] <= '2025-09-30')]
    print("\nQ3 2025 in full backtest:")
    print(f"Days: {len(q3_2025)}")
    print(f"Days with orders > 0: {len(q3_2025[q3_2025['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q3_2025[q3_2025['ret'] != 0])}")
    print(f"ret std: {q3_2025['ret'].std():.6f}")
    print(f"ret mean: {q3_2025['ret'].mean():.6f}")
    
    # Check Q4 2025
    q4_2025 = df[(df['date'] >= '2025-10-01') & (df['date'] <= '2025-12-31')]
    print("\nQ4 2025 in full backtest:")
    print(f"Days: {len(q4_2025)}")
    print(f"Days with orders > 0: {len(q4_2025[q4_2025['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q4_2025[q4_2025['ret'] != 0])}")
    print(f"ret std: {q4_2025['ret'].std():.6f}")
    print(f"ret mean: {q4_2025['ret'].mean():.6f}")

if __name__ == "__main__":
    main()
