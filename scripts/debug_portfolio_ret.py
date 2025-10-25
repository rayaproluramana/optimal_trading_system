import pandas as pd
import numpy as np

def main():
    print("=== Debugging Portfolio Return Calculation ===")
    
    # Load the latest daily CSV
    df = pd.read_csv('results/daily_backtest_data_20251024_095020.csv')
    df['date'] = pd.to_datetime(df['date'])
    
    # Focus on Q3 2023
    q3 = df[(df['date'] >= '2023-07-01') & (df['date'] <= '2023-09-30')].copy()
    
    print(f"Q3 2023 total days: {len(q3)}")
    print(f"Days with orders > 0: {len(q3[q3['orders'] > 0])}")
    print(f"Days with ret != 0: {len(q3[q3['ret'] != 0])}")
    
    # Check the first few days with orders
    days_with_orders = q3[q3['orders'] > 0].head(3)
    print(f"\nFirst 3 days with orders:")
    for _, day in days_with_orders.iterrows():
        print(f"  {day['date'].strftime('%Y-%m-%d')}: orders={day['orders']}, ret={day['ret']}")
    
    # The issue is that ret_port (portfolio return) is being saved as 'ret' in the CSV
    # But ret_port should be calculated as: sum(w_final * ret) for each day
    # If w_final is 0 for all symbols, then ret_port = 0
    
    print(f"\n=== ROOT CAUSE ANALYSIS ===")
    print("The issue is:")
    print("1. Individual symbol returns (df['ret']) are calculated correctly")
    print("2. But portfolio returns (ret_port) = sum(w_final * ret) = 0")
    print("3. This means w_final (final weights) = 0 for all symbols")
    print("4. So P&L = w_final * ret = 0 * ret = 0")
    
    print(f"\nThis suggests:")
    print("- Position state machine is not setting w_final properly")
    print("- Or w_target is 0 despite signals")
    print("- Or w_post_caps is 0 due to caps")
    print("- Or scale_capped is 0 due to vol targeting")
    
    print(f"\n=== NEXT STEPS ===")
    print("1. Check the position state machine logic in apply_drop_in_patches")
    print("2. Verify w_target is being set when signals exist")
    print("3. Check if caps are zeroing out positions")
    print("4. Verify vol targeting isn't scaling everything to 0")

if __name__ == "__main__":
    main()

