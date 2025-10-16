"""
Data Quality Assurance Script
----------------------------
Quick data QA to check symbol coverage, date ranges, and forward return calculations.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from data.local_universe_loader import load_universe
from data.forward_returns import add_forward_return
import pandas as pd

def main():
    print("🔍 DATA QUALITY ASSURANCE")
    print("=" * 50)
    
    # Load universe
    try:
        u = load_universe("data/nse/nse100_symbols.txt")
        print(f"✅ Loaded symbols: {len(u)}")
    except Exception as e:
        print(f"❌ Failed to load universe: {e}")
        return
    
    if not u:
        print("❌ No symbols loaded")
        return
    
    # Check forward returns
    n_missing = 0
    last_dates = []
    forward_return_issues = []
    
    for s, df in u.items():
        # Get last date
        last_dates.append((s, df["date"].max()))
        
        # Test forward return calculation
        try:
            df_with_fwd = add_forward_return(df, horizon_days=30)
            if len(df_with_fwd) == 0:
                forward_return_issues.append(f"{s}: Empty after forward return calculation")
            elif df_with_fwd[f"fwd_ret_30d"].isna().all():
                forward_return_issues.append(f"{s}: All forward returns are NaN")
        except Exception as e:
            n_missing += 1
            forward_return_issues.append(f"{s}: {str(e)}")
    
    print(f"📊 Symbols with add_forward_return issues: {n_missing}")
    
    if forward_return_issues:
        print("⚠️  Forward return issues:")
        for issue in forward_return_issues[:10]:  # Show first 10
            print(f"   {issue}")
        if len(forward_return_issues) > 10:
            print(f"   ... and {len(forward_return_issues) - 10} more")
    
    # Show last data dates
    print("\n📅 Last data dates (top 10):")
    sorted_dates = sorted(last_dates, key=lambda x: x[1], reverse=True)
    for symbol, last_date in sorted_dates[:10]:
        print(f"   {symbol}: {last_date.strftime('%Y-%m-%d')}")
    
    # Data coverage summary
    if last_dates:
        earliest = min(last_dates, key=lambda x: x[1])[1]
        latest = max(last_dates, key=lambda x: x[1])[1]
        print(f"\n📈 Data coverage:")
        print(f"   Earliest: {earliest.strftime('%Y-%m-%d')}")
        print(f"   Latest: {latest.strftime('%Y-%m-%d')}")
        print(f"   Span: {(latest - earliest).days} days")
    
    # Sample data check
    if u:
        sample_symbol = list(u.keys())[0]
        sample_df = u[sample_symbol]
        print(f"\n📋 Sample data ({sample_symbol}):")
        print(f"   Rows: {len(sample_df)}")
        print(f"   Columns: {list(sample_df.columns)}")
        print(f"   Date range: {sample_df['date'].min()} to {sample_df['date'].max()}")
        
        # Check for required columns
        required_cols = ['date', 'open', 'high', 'low', 'close', 'volume']
        missing_cols = [col for col in required_cols if col not in sample_df.columns]
        if missing_cols:
            print(f"   ⚠️  Missing columns: {missing_cols}")
        else:
            print(f"   ✅ All required columns present")
    
    print("\n✅ Data QA completed")

if __name__ == "__main__":
    main()