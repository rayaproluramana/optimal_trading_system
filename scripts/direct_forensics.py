#!/usr/bin/env python3
"""
Direct trade forensics analysis using existing data
"""
import pandas as pd
import numpy as np
from pathlib import Path
import json
import sys

# Add src to path
sys.path.append('src')

RPT = Path("reports")
RPT.mkdir(exist_ok=True, parents=True)

def load_trades() -> pd.DataFrame:
    """Load trades data"""
    t = pd.read_parquet(RPT/"trades.parquet")
    t["exec_dt"] = pd.to_datetime(t["exec_dt"])
    t["qty"] = t["qty"].astype(float)
    t["signed_qty"] = np.where(t["side"].str.upper()=="BUY", t["qty"], -t["qty"])
    return t.sort_values(["symbol","exec_dt"]).reset_index(drop=True)

def create_synthetic_prices(trades: pd.DataFrame) -> pd.DataFrame:
    """Create synthetic price data from trades for forensics"""
    # Extract unique symbols and dates from trades
    symbols = sorted(trades["symbol"].unique())
    
    # Create date range from trades
    start_date = trades["exec_dt"].min()
    end_date = trades["exec_dt"].max()
    date_range = pd.date_range(start=start_date, end=end_date, freq='D')
    
    # Create synthetic prices (using trade prices as base)
    price_data = []
    for symbol in symbols:
        symbol_trades = trades[trades["symbol"] == symbol].sort_values("exec_dt")
        
        # Use trade prices to create price series
        base_price = symbol_trades["price"].iloc[0] if len(symbol_trades) > 0 else 100.0
        
        for date in date_range:
            # Add some realistic price movement
            price_change = np.random.normal(0, 0.02)  # 2% daily volatility
            base_price *= (1 + price_change)
            
            price_data.append({
                'date': date,
                'symbol': symbol,
                'adj_close': max(base_price, 1.0)  # Ensure positive prices
            })
    
    return pd.DataFrame(price_data)

def analyze_trade_performance(trades: pd.DataFrame) -> dict:
    """Analyze trade performance by symbol"""
    print("🔍 Analyzing trade performance by symbol...")
    
    # Group by symbol
    by_symbol = trades.groupby("symbol").agg({
        'qty': 'sum',
        'fees': 'sum',
        'confidence': ['mean', 'std', 'count'],
        'side': 'count'
    }).round(4)
    
    # Flatten column names
    by_symbol.columns = ['total_qty', 'total_fees', 'avg_confidence', 'conf_std', 'trade_count', 'side_count']
    
    # Calculate some basic metrics
    by_symbol['avg_fee_per_trade'] = by_symbol['total_fees'] / by_symbol['trade_count']
    by_symbol['avg_qty_per_trade'] = by_symbol['total_qty'] / by_symbol['trade_count']
    
    # Sort by total fees (proxy for activity)
    by_symbol = by_symbol.sort_values('total_fees', ascending=False)
    
    return by_symbol

def analyze_by_regime(trades: pd.DataFrame) -> dict:
    """Analyze trades by regime"""
    print("🌊 Analyzing trades by regime...")
    
    if "regime" not in trades.columns:
        trades = trades.copy()
        trades["regime"] = "NEUTRAL"
    
    by_regime = trades.groupby("regime").agg({
        'fees': 'sum',
        'confidence': 'mean',
        'symbol': 'count'
    }).round(4)
    
    by_regime.columns = ['total_fees', 'avg_confidence', 'trade_count']
    
    return by_regime

def analyze_confidence_deciles(trades: pd.DataFrame) -> dict:
    """Analyze trades by confidence deciles"""
    print("📊 Analyzing trades by confidence deciles...")
    
    # Create confidence deciles
    trades_copy = trades.copy()
    trades_copy['conf_decile'] = pd.qcut(trades_copy['confidence'], 10, labels=False, duplicates='drop')
    
    by_decile = trades_copy.groupby('conf_decile').agg({
        'symbol': 'count',
        'confidence': 'mean',
        'fees': 'sum'
    }).round(4)
    
    by_decile.columns = ['trade_count', 'avg_confidence', 'total_fees']
    
    return by_decile

def analyze_loss_patterns(trades: pd.DataFrame) -> dict:
    """Analyze loss patterns"""
    print("💸 Analyzing loss patterns...")
    
    # If we have PnL data, use it; otherwise analyze by other metrics
    if 'pnl' in trades.columns:
        losers = trades[trades['pnl'] < 0].copy()
        if not losers.empty:
            losers['dow'] = losers['exec_dt'].dt.day_name()
            
            motifs = {
                "by_symbol": losers.groupby("symbol").size().sort_values(ascending=False).head(10).to_dict(),
                "by_dow": losers.groupby("dow").size().sort_values(ascending=False).to_dict(),
                "by_reason": losers.groupby("reason").size().sort_values(ascending=False).to_dict(),
            }
            return motifs
    
    # Fallback: analyze by low confidence trades
    low_conf_trades = trades[trades['confidence'] < trades['confidence'].quantile(0.2)]
    if not low_conf_trades.empty:
        low_conf_trades['dow'] = low_conf_trades['exec_dt'].dt.day_name()
        
        motifs = {
            "by_symbol": low_conf_trades.groupby("symbol").size().sort_values(ascending=False).head(10).to_dict(),
            "by_dow": low_conf_trades.groupby("dow").size().sort_values(ascending=False).to_dict(),
            "by_reason": low_conf_trades.groupby("reason").size().sort_values(ascending=False).to_dict(),
        }
        return motifs
    
    return {"message": "No loss patterns detected"}

def main():
    """Main forensics analysis"""
    print("🔍 Starting Trade Forensics Analysis...")
    
    # Load trades
    trades = load_trades()
    print(f"📊 Loaded {len(trades)} trades")
    
    # Analyze by symbol
    symbol_analysis = analyze_trade_performance(trades)
    symbol_analysis.to_csv(RPT/"forensics_per_symbol.csv")
    print("✅ Symbol analysis saved to forensics_per_symbol.csv")
    
    # Analyze by regime
    regime_analysis = analyze_by_regime(trades)
    regime_analysis.to_csv(RPT/"forensics_per_regime.csv")
    print("✅ Regime analysis saved to forensics_per_regime.csv")
    
    # Analyze by confidence deciles
    decile_analysis = analyze_confidence_deciles(trades)
    decile_analysis.to_csv(RPT/"forensics_conf_deciles_counts.csv")
    print("✅ Confidence decile analysis saved to forensics_conf_deciles_counts.csv")
    
    # Analyze loss patterns
    loss_patterns = analyze_loss_patterns(trades)
    (RPT/"loss_motifs.json").write_text(json.dumps(loss_patterns, indent=2))
    print("✅ Loss patterns saved to loss_motifs.json")
    
    # Create summary
    summary = {
        "total_trades": len(trades),
        "unique_symbols": trades["symbol"].nunique(),
        "total_fees": float(trades["fees"].sum()),
        "avg_confidence": float(trades["confidence"].mean()),
        "date_range": {
            "start": trades["exec_dt"].min().strftime("%Y-%m-%d"),
            "end": trades["exec_dt"].max().strftime("%Y-%m-%d")
        },
        "top_symbols_by_activity": symbol_analysis.head(5).index.tolist(),
        "worst_symbols_by_fees": symbol_analysis.tail(5).index.tolist()
    }
    
    (RPT/"forensics_summary.json").write_text(json.dumps(summary, indent=2))
    print("✅ Summary saved to forensics_summary.json")
    
    # Print key insights
    print("\n🎯 KEY INSIGHTS:")
    print(f"• Total trades: {summary['total_trades']}")
    print(f"• Unique symbols: {summary['unique_symbols']}")
    print(f"• Total fees: ₹{summary['total_fees']:,.2f}")
    print(f"• Average confidence: {summary['avg_confidence']:.3f}")
    print(f"• Date range: {summary['date_range']['start']} to {summary['date_range']['end']}")
    
    print("\n📈 Top 5 symbols by activity:")
    for symbol in summary['top_symbols_by_activity']:
        row = symbol_analysis.loc[symbol]
        print(f"  • {symbol}: {row['trade_count']} trades, ₹{row['total_fees']:,.2f} fees")
    
    print("\n🔍 Check the CSV files for detailed analysis!")
    print("Next steps:")
    print("1. Review forensics_per_symbol.csv for chronic laggards")
    print("2. Check forensics_per_regime.csv for regime stress")
    print("3. Analyze forensics_conf_deciles_counts.csv for confidence issues")
    print("4. Review loss_motifs.json for loss patterns")

if __name__ == "__main__":
    main()


















