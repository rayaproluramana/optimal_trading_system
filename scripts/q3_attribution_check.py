import pandas as pd

def main():
    # Load the latest CSV
    df = pd.read_csv('results/daily_backtest_data_20251024_102729.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Q3 2023 data
    q3 = df[(df['date'] >= '2023-09-05') & (df['date'] <= '2023-09-29')]
    
    print("=== Q3 2023 ATTRIBUTION CHECK TABLE ===")
    print("date        orders  gross_eod_notional  join_coverage_%  ret     pnl")
    print("-" * 70)
    
    for _, row in q3.iterrows():
        print(f"{row['date'].strftime('%Y-%m-%d')}    {row['orders']:5d}           ?                 ?            {row['ret']:8.6f}   ?")
    
    print(f"\nQ3 2023 Summary:")
    print(f"Days with orders > 0: {len(q3[q3['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q3[q3['ret'] != 0])}")
    print(f"Days with orders > 0 AND ret = 0: {len(q3[(q3['orders'] > 0) & (q3['ret'] == 0)])}")
    print(f"Returns std: {q3['ret'].std():.6f}")

if __name__ == "__main__":
    main()
