import pandas as pd

def main():
    df = pd.read_csv('results/daily_backtest_data_20251024_102155.csv')
    print(f"Orders per day: median={df['orders'].median():.1f}, P90={df['orders'].quantile(0.9):.1f}, Max={df['orders'].max():.1f}")
    print(f"Targets: median ≤ 3.0, P90 ≤ 6.0, Max ≤ 10")
    
    # Check if targets are met
    median_ok = df['orders'].median() <= 3.0
    p90_ok = df['orders'].quantile(0.9) <= 6.0
    max_ok = df['orders'].max() <= 10
    
    print(f"Status: median={'PASS' if median_ok else 'FAIL'}, P90={'PASS' if p90_ok else 'FAIL'}, Max={'PASS' if max_ok else 'FAIL'}")

if __name__ == "__main__":
    main()

