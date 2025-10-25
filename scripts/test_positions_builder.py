import pandas as pd
import numpy as np

def test_positions_builder():
    """Test the positions builder logic with sample data"""
    
    # Create sample data
    dates = pd.date_range('2023-09-05', '2023-09-10', freq='D')
    symbols = ['SYMBOL1', 'SYMBOL2', 'SYMBOL3']
    
    # Create DataFrame
    data = []
    for date in dates:
        for symbol in symbols:
            data.append({
                'date': date,
                'symbol': symbol,
                'close': 100.0 + np.random.randn() * 5,  # Random price
                'signal': 1 if symbol == 'SYMBOL1' and date == dates[0] else 0  # Signal on first day for SYMBOL1
            })
    
    df = pd.DataFrame(data)
    
    # Create sample signals DataFrame
    signals_data = [{
        'date': dates[0],
        'symbol': 'SYMBOL1',
        'rec_type': 'BUY',
        'score': 0.8
    }]
    signals_df = pd.DataFrame(signals_data)
    
    print("=== TESTING POSITIONS BUILDER ===")
    print(f"Input DataFrame shape: {df.shape}")
    print(f"Signals DataFrame shape: {signals_df.shape}")
    
    # Initialize position tracking
    df["pos_prev_sh"] = 0.0
    df["fills_sh"] = 0.0
    df["pos_eod_sh"] = 0.0
    df["notional_eod"] = 0.0
    df["w_final"] = 0.0
    
    # Track positions across days (symbol -> shares)
    positions_shares = {}
    
    for d, day in df.groupby("date"):
        print(f"\nProcessing date: {d}")
        
        for idx, row in day.iterrows():
            sym = row["symbol"]
            
            # Carry forward previous position
            df.at[idx, "pos_prev_sh"] = positions_shares.get(sym, 0.0)
            
            # Apply fills based on signals
            signal_value = 0
            symbol_signals = signals_df[
                (signals_df['symbol'] == sym) & 
                (signals_df['date'] == d)
            ]
            if len(symbol_signals) > 0:
                signal_value = 1 if symbol_signals.iloc[0]['rec_type'] == 'BUY' else -1
            
            if signal_value > 0:  # BUY signal
                df.at[idx, "fills_sh"] = 1.0
                print(f"  {sym}: BUY signal -> fills_sh = 1.0")
            elif signal_value < 0:  # SELL signal
                df.at[idx, "fills_sh"] = -positions_shares.get(sym, 0.0)
                print(f"  {sym}: SELL signal -> fills_sh = {df.at[idx, 'fills_sh']}")
            else:
                df.at[idx, "fills_sh"] = 0.0
            
            # Update EOD position
            df.at[idx, "pos_eod_sh"] = df.at[idx, "pos_prev_sh"] + df.at[idx, "fills_sh"]
            
            # Update positions tracking
            positions_shares[sym] = df.at[idx, "pos_eod_sh"]
            
            print(f"  {sym}: pos_prev_sh={df.at[idx, 'pos_prev_sh']:.1f}, fills_sh={df.at[idx, 'fills_sh']:.1f}, pos_eod_sh={df.at[idx, 'pos_eod_sh']:.1f}")
        
        # Compute EOD notional & weights
        for idx, row in day.iterrows():
            df.at[idx, "notional_eod"] = df.at[idx, "pos_eod_sh"] * df.at[idx, "close"]
        
        # Calculate portfolio value from the updated DataFrame
        day_notional = df.loc[day.index, "notional_eod"]
        portfolio_value = day_notional.abs().sum()
        
        if portfolio_value > 1e-9:
            for idx, row in day.iterrows():
                df.at[idx, "w_final"] = df.at[idx, "notional_eod"] / portfolio_value
        else:
            for idx, row in day.iterrows():
                df.at[idx, "w_final"] = 0.0
        
        print(f"  Portfolio value: {portfolio_value:.2f}")
        print(f"  Weights: {[df.at[idx, 'w_final'] for idx in day.index]}")
    
    print(f"\n=== RESULTS ===")
    print(f"Final positions_shares: {positions_shares}")
    print(f"Final w_final sum: {df['w_final'].sum():.6f}")
    print(f"Final notional_eod sum: {df['notional_eod'].abs().sum():.2f}")
    
    # Check if w_final is non-zero when there are signals
    signal_days = df[df['signal'] != 0]
    if len(signal_days) > 0:
        w_final_sum = signal_days['w_final'].sum()
        print(f"w_final sum on signal days: {w_final_sum:.6f}")
        if w_final_sum > 0:
            print("✓ SUCCESS: w_final is non-zero when there are signals")
        else:
            print("✗ FAILURE: w_final is zero despite signals")

if __name__ == "__main__":
    test_positions_builder()
