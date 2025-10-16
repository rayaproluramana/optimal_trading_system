# scripts/compare_ultra_advanced_ta.py
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from typing import List, Tuple, Dict
from metrics_pack import kpis_from_equity, alpha_vs_bench, equal_weight_benchmark
from enhanced_ta_signals import (
    calculate_rsi, calculate_macd, calculate_bollinger_bands,
    calculate_supertrend, detect_inside_bars, detect_double_bottom,
    calculate_ema_bounce, multi_timeframe_crossover
)
from advanced_ta_indicators import (
    calculate_stochastic, calculate_williams_r, calculate_cci, calculate_roc,
    calculate_mfi, calculate_parabolic_sar, calculate_ichimoku, calculate_adx,
    calculate_aroon, calculate_obv, calculate_ad_line, calculate_chaikin_mf,
    calculate_keltner_channels, calculate_donchian_channels,
    detect_head_and_shoulders, detect_triangle_patterns, calculate_pivot_points,
    calculate_fibonacci_levels, detect_support_resistance, calculate_market_structure
)

RPT = Path("reports"); RPT.mkdir(parents=True, exist_ok=True)

def load_prices() -> pd.DataFrame:
    candidates = [
        RPT/"prices.parquet",
        Path("data")/"prices.parquet", 
        Path("data")/"prices"/"prices.parquet",
    ]
    for p in candidates:
        if p.exists():
            df = pd.read_parquet(p)
            break
    else:
        raise FileNotFoundError("prices parquet not found; expected long table ['date','symbol','adj_close']")
    df["date"] = pd.to_datetime(df["date"])
    return df[["date","symbol","adj_close"]].sort_values(["symbol","date"])

def ultra_advanced_ta_signals(prices: pd.DataFrame, symbols: List[str], 
                             start: str|None = None, end: str|None = None,
                             min_signal_strength: int = 5) -> pd.DataFrame:
    """Generate ultra-advanced TA signals with comprehensive indicator suite"""
    px = prices[prices["symbol"].isin(symbols)].copy()
    if start: px = px[px["date"] >= pd.to_datetime(start)]
    if end: px = px[px["date"] <= pd.to_datetime(end)]
    
    # Add OHLC data (simulate from adj_close if not available)
    if 'high' not in px.columns:
        np.random.seed(42)
        px['high'] = px['adj_close'] * (1 + np.random.uniform(0, 0.02, len(px)))
        px['low'] = px['adj_close'] * (1 - np.random.uniform(0, 0.02, len(px)))
        px['open'] = px['adj_close'].shift(1) * (1 + np.random.uniform(-0.01, 0.01, len(px)))
    
    # Add volume if not available
    if 'volume' not in px.columns:
        px['volume'] = np.random.randint(100000, 1000000, len(px))
    
    out = []
    for symbol, data in px.groupby("symbol"):
        df = data.sort_values("date").copy().reset_index(drop=True)
        df = df.set_index('date')
        
        if len(df) < 100:  # Need sufficient data for advanced indicators
            continue
            
        print(f"[INFO] Processing {symbol} with {len(df)} bars...")
        
        # === 1. ENHANCED TREND INDICATORS ===
        mtf_cross = multi_timeframe_crossover(df)
        supertrend = calculate_supertrend(df)
        
        # Parabolic SAR
        psar = calculate_parabolic_sar(df)
        psar_bullish = df['adj_close'] > psar
        
        # Ichimoku Cloud
        ichimoku = calculate_ichimoku(df)
        above_cloud = df['adj_close'] > np.maximum(ichimoku['senkou_span_a'], ichimoku['senkou_span_b'])
        tenkan_kijun_cross = ichimoku['tenkan_sen'] > ichimoku['kijun_sen']
        
        # ADX for trend strength
        adx, di_plus, di_minus = calculate_adx(df)
        strong_trend = adx > 25
        bullish_di = di_plus > di_minus
        
        # Aroon
        aroon_up, aroon_down = calculate_aroon(df)
        aroon_bullish = aroon_up > aroon_down
        
        # === 2. ENHANCED MOMENTUM INDICATORS ===
        df['rsi'] = calculate_rsi(df['adj_close'], 14)
        df['macd'], df['macd_signal'] = calculate_macd(df['adj_close'])
        
        # Stochastic
        stoch_k, stoch_d = calculate_stochastic(df)
        stoch_bullish = (stoch_k > stoch_d) & (stoch_k < 80)
        
        # Williams %R
        williams_r = calculate_williams_r(df)
        williams_bullish = williams_r > -80
        
        # CCI
        cci = calculate_cci(df)
        cci_bullish = (cci > -100) & (cci < 100)
        
        # ROC
        roc = calculate_roc(df['adj_close'])
        roc_bullish = roc > 0
        
        # MFI
        mfi = calculate_mfi(df)
        mfi_bullish = mfi < 80
        
        # === 3. VOLUME INDICATORS ===
        obv = calculate_obv(df)
        obv_trend = obv > obv.rolling(20).mean()
        
        ad_line = calculate_ad_line(df)
        ad_trend = ad_line > ad_line.rolling(20).mean()
        
        cmf = calculate_chaikin_mf(df)
        cmf_bullish = cmf > 0
        
        # === 4. VOLATILITY & CHANNEL INDICATORS ===
        df['bb_upper'], df['bb_lower'] = calculate_bollinger_bands(df['adj_close'])
        bb_squeeze = (df['bb_upper'] - df['bb_lower']) < (df['bb_upper'] - df['bb_lower']).rolling(20).mean()
        bb_oversold = df['adj_close'] < df['bb_lower']
        
        kc_upper, kc_middle, kc_lower = calculate_keltner_channels(df)
        kc_breakout = df['adj_close'] > kc_upper
        
        dc_upper, dc_middle, dc_lower = calculate_donchian_channels(df)
        dc_breakout = df['adj_close'] > dc_upper.shift(1)
        
        # === 5. PATTERN RECOGNITION ===
        two_inside_bars = detect_inside_bars(df)
        double_bottom = detect_double_bottom(df)
        head_shoulders = detect_head_and_shoulders(df)
        triangle_break = detect_triangle_patterns(df)
        
        # === 6. SUPPORT/RESISTANCE & MARKET STRUCTURE ===
        sr_levels = detect_support_resistance(df)
        market_structure = calculate_market_structure(df)
        
        # Pivot points
        pivots = calculate_pivot_points(df)
        near_pivot_support = abs(df['adj_close'] - pivots['s1']) / df['adj_close'] < 0.02
        near_pivot_resistance = abs(df['adj_close'] - pivots['r1']) / df['adj_close'] < 0.02
        
        # Fibonacci levels  
        fib_levels = calculate_fibonacci_levels(df)
        near_fib_support = (abs(df['adj_close'] - fib_levels['fib_618']) / df['adj_close'] < 0.015) | \
                          (abs(df['adj_close'] - fib_levels['fib_500']) / df['adj_close'] < 0.015)
        
        # === 7. ENHANCED SIGNAL SCORING ===
        
        # BULLISH SIGNALS (30+ indicators)
        bullish_signals = [
            # Trend signals
            mtf_cross['cross_daily'].fillna(False),
            mtf_cross['cross_weekly'].fillna(False), 
            mtf_cross['cross_monthly'].fillna(False),
            supertrend['direction'] == 1,
            psar_bullish,
            above_cloud,
            tenkan_kijun_cross,
            strong_trend & bullish_di,
            aroon_bullish,
            
            # Momentum signals
            df['rsi'] < 30,  # Oversold RSI
            df['macd'] > df['macd_signal'],
            stoch_bullish,
            williams_bullish,
            cci_bullish,
            roc_bullish,
            mfi_bullish,
            
            # Volume signals
            obv_trend,
            ad_trend,
            cmf_bullish,
            df['volume'] > df['volume'].rolling(20).mean() * 1.5,
            
            # Volatility/Channel signals
            bb_squeeze,  # Volatility compression
            bb_oversold,  # Bollinger oversold
            kc_breakout,  # Keltner breakout
            dc_breakout,  # Donchian breakout
            
            # Pattern signals
            two_inside_bars,
            double_bottom,
            triangle_break,
            market_structure['bullish_structure'],
            
            # Support/Resistance signals
            sr_levels['near_support'],
            near_pivot_support,
            near_fib_support,
        ]
        
        # BEARISH SIGNALS (20+ indicators)
        bearish_signals = [
            # Trend signals
            ~psar_bullish,
            ~above_cloud,
            ~tenkan_kijun_cross,
            strong_trend & ~bullish_di,
            ~aroon_bullish,
            
            # Momentum signals
            df['rsi'] > 70,  # Overbought RSI
            df['macd'] < df['macd_signal'],
            ~stoch_bullish,
            ~williams_bullish,
            ~cci_bullish,
            ~roc_bullish,
            ~mfi_bullish,
            
            # Volume signals
            ~obv_trend,
            ~ad_trend,
            ~cmf_bullish,
            
            # Pattern signals
            head_shoulders,
            market_structure['bearish_structure'],
            
            # Resistance signals
            sr_levels['near_resistance'],
            near_pivot_resistance,
        ]
        
        # Calculate comprehensive signal strength
        bullish_score = sum(sig.astype(int) for sig in bullish_signals)
        bearish_score = sum(sig.astype(int) for sig in bearish_signals)
        net_signal = bullish_score - bearish_score
        
        # Enhanced position sizing based on signal confluence
        signals = pd.DataFrame(index=df.index)
        signals['target_pos'] = np.where(
            net_signal >= min_signal_strength, 1,      # Strong bullish (min_signal_strength+ signals)
            np.where(net_signal <= -(min_signal_strength-2), -1,  # Bearish (min_signal_strength-2+ signals)
                     0)                                  # Neutral
        )
        
        # Add comprehensive metadata for analysis
        signals['bullish_score'] = bullish_score
        signals['bearish_score'] = bearish_score  
        signals['net_signal'] = net_signal
        signals['trend_strength'] = adx
        signals['momentum_score'] = (df['rsi'] - 50) / 50  # Normalized RSI
        signals['volume_ratio'] = df['volume'] / df['volume'].rolling(20).mean()
        signals['volatility'] = (df['bb_upper'] - df['bb_lower']) / df['adj_close']
        signals['symbol'] = symbol
        signals['adj_close'] = df['adj_close']
        
        signals = signals.reset_index()
        out.append(signals)
        
        print(f"[INFO] {symbol}: Generated signals with max bullish={bullish_score.max()}, max bearish={bearish_score.max()}")
    
    if not out:
        return pd.DataFrame()
    
    result = pd.concat(out).sort_values(["date", "symbol"])
    return result

def backtest_target_positions(prices: pd.DataFrame, target_pos: pd.DataFrame, 
                             capital: float = 1_000_000.0, fee_bps: float = 5.0, 
                             slippage_bps: float = 10.0, allow_shorts: bool=True) -> Tuple[pd.Series, pd.DataFrame]:
    # Equal-weight each day across non-zero target positions
    px = prices.pivot(index="date", columns="symbol", values="adj_close").sort_index().ffill()
    tgt = target_pos.pivot(index="date", columns="symbol", values="target_pos").reindex(px.index).fillna(0.0)
    if not allow_shorts:
        tgt = tgt.clip(lower=0.0, upper=1.0)
    # Normalize weights by count of active positions
    active = (tgt != 0).astype(float)
    denom = active.sum(axis=1).replace(0.0, np.nan)
    weights = active.div(denom, axis=0).fillna(0.0) * np.sign(tgt)

    rets = px.pct_change().fillna(0.0)
    gross = (weights.shift(1).fillna(0.0) * rets).sum(axis=1)
    # Turnover cost: sum |Δweights| * bps
    dw = (weights - weights.shift(1).fillna(0.0)).abs().sum(axis=1)
    cost = dw * ((fee_bps + slippage_bps) * 1e-4)
    net = gross - cost
    eq = (1.0 + net).cumprod() * (capital)
    eq.name = "equity"
    return eq, weights

def load_ml_equity() -> pd.Series|None:
    cand = [RPT/"equity_curve.parquet", RPT/"equity_curve.csv"]
    for p in cand:
        if Path(p).exists():
            df = pd.read_parquet(p) if str(p).endswith(".parquet") else pd.read_csv(p)
            if "date" in df.columns and "equity" in df.columns:
                s = pd.Series(df["equity"].values, index=pd.to_datetime(df["date"]))
            elif "equity" in df.columns:
                s = df["equity"]
                s.index = pd.to_datetime(s.index)
            else:
                s = df.squeeze("columns")
                s.index = pd.to_datetime(s.index)
            s.name = "ml_equity"
            return s.sort_index()
    return None

def load_benchmark(prices: pd.DataFrame, symbols: List[str], bench_kind: str) -> pd.Series:
    if bench_kind == "equal_weight_universe":
        return equal_weight_benchmark(prices, symbols)
    return equal_weight_benchmark(prices, sorted(prices["symbol"].unique())[:50])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", type=str, default="", help="Comma-separated symbols for debugging subset")
    ap.add_argument("--start", type=str, default="", help="YYYY-MM-DD")
    ap.add_argument("--end", type=str, default="", help="YYYY-MM-DD")
    ap.add_argument("--allow_shorts", action="store_true", help="Allow short positions")
    ap.add_argument("--bench", type=str, default="equal_weight_universe")
    ap.add_argument("--capital", type=float, default=1_000_000.0)
    ap.add_argument("--fee_bps", type=float, default=5.0)
    ap.add_argument("--slippage_bps", type=float, default=10.0)
    ap.add_argument("--min_signal_strength", type=int, default=5, help="Minimum signal strength for position")
    args = ap.parse_args()

    prices = load_prices()
    syms = [s.strip() for s in args.symbols.split(",") if s.strip()] or sorted(prices["symbol"].unique())
    
    print(f"[INFO] Running ULTRA-ADVANCED TA strategy on {len(syms)} symbols...")
    print(f"[INFO] 30+ indicators: Multi-timeframe EMA, SuperTrend, Parabolic SAR, Ichimoku, ADX, Aroon")
    print(f"[INFO] Momentum: RSI, MACD, Stochastic, Williams %R, CCI, ROC, MFI") 
    print(f"[INFO] Volume: OBV, A/D Line, Chaikin Money Flow")
    print(f"[INFO] Channels: Bollinger, Keltner, Donchian")
    print(f"[INFO] Patterns: Inside bars, Double bottom, Head & shoulders, Triangles")
    print(f"[INFO] Structure: Support/Resistance, Pivot points, Fibonacci, Market structure")
    print(f"[INFO] Minimum signal strength: {args.min_signal_strength}")
    
    # Generate ultra-advanced TA signals
    ta = ultra_advanced_ta_signals(prices, syms, args.start or None, args.end or None, args.min_signal_strength)
    
    if ta.empty:
        print("[ERROR] No TA signals generated. Check data availability.")
        return
        
    print(f"[INFO] Generated {len(ta)} signal rows")
    
    # Backtest ultra-advanced TA
    eq_ta, w_ta = backtest_target_positions(
        prices[prices["symbol"].isin(syms)], ta, 
        capital=args.capital, fee_bps=args.fee_bps, slippage_bps=args.slippage_bps, 
        allow_shorts=args.allow_shorts
    )
    k_ta = kpis_from_equity(eq_ta)

    # ML equity comparison
    eq_ml = load_ml_equity()
    k_ml = kpis_from_equity(eq_ml) if eq_ml is not None else None

    # Benchmark
    bench = load_benchmark(prices[prices["symbol"].isin(syms)], syms, args.bench)
    k_alpha_ta = alpha_vs_bench(eq_ta, bench)
    k_alpha_ml = alpha_vs_bench(eq_ml, bench) if eq_ml is not None else None

    # Persist artifacts
    (RPT/"ultra_advanced").mkdir(parents=True, exist_ok=True)
    eq_ta.rename("equity").to_frame().to_parquet(RPT/"ultra_advanced/ultra_ta_equity.parquet")
    bench.rename("bench").to_frame().to_parquet(RPT/"ultra_advanced/bench_equity.parquet")
    if eq_ml is not None:
        eq_ml.rename("equity").to_frame().to_parquet(RPT/"ultra_advanced/ml_equity.parquet")

    rows = [{"track":"ULTRA_ADVANCED_TA", **k_ta, **k_alpha_ta}]
    if k_ml is not None and k_alpha_ml is not None:
        rows.append({"track":"ML_PIPELINE", **k_ml, **k_alpha_ml})
    pd.DataFrame(rows).to_csv(RPT/"ultra_advanced/summary_metrics.csv", index=False)

    # Enhanced analysis
    ta_trades = ta.copy()
    ta_trades["prev_pos"] = ta_trades.groupby("symbol")["target_pos"].shift(1).fillna(0)
    ta_trades = ta_trades[ta_trades["target_pos"] != ta_trades["prev_pos"]].copy()
    ta_trades["action"] = np.where(ta_trades["target_pos"] > 0, "BUY", 
                                  np.where(ta_trades["target_pos"] < 0, "SELL", "FLAT"))
    
    # Comprehensive signal analysis
    signal_analysis = ta_trades.groupby(['action', 'net_signal']).agg({
        'symbol': 'count',
        'trend_strength': 'mean',
        'momentum_score': 'mean',
        'volume_ratio': 'mean'
    }).round(3)
    signal_analysis.to_csv(RPT/"ultra_advanced/ultra_signal_analysis.csv")
    
    # Detailed trades with all indicators
    trade_cols = ["date","symbol","action","adj_close","target_pos","bullish_score","bearish_score",
                  "net_signal","trend_strength","momentum_score","volume_ratio","volatility"]
    ta_trades[trade_cols].to_csv(RPT/"ultra_advanced/ultra_ta_trades.csv", index=False)

    print("\n[OK] ULTRA-ADVANCED TA Analysis Complete!")
    print(" - reports/ultra_advanced/summary_metrics.csv")
    print(" - reports/ultra_advanced/ultra_ta_equity.parquet") 
    print(" - reports/ultra_advanced/ultra_ta_trades.csv")
    print(" - reports/ultra_advanced/ultra_signal_analysis.csv")
    
    # Print results
    print(f"\n=== ULTRA-ADVANCED TA RESULTS ===")
    print(f"CAGR: {k_ta['CAGR']*100:.2f}%")
    print(f"Sharpe: {k_ta['Sharpe']:.2f}")
    print(f"MaxDD: {k_ta['MaxDD']*100:.2f}%")
    print(f"Alpha_AR: {k_alpha_ta['Alpha_AR']*100:.2f}%")
    print(f"Trades: {len(ta_trades)}")
    
    if k_ml is not None:
        print(f"\n=== ML PIPELINE COMPARISON ===")
        print(f"ML CAGR: {k_ml['CAGR']*100:.2f}%")
        print(f"ML Sharpe: {k_ml['Sharpe']:.2f}")
        print(f"ML Alpha_AR: {k_alpha_ml['Alpha_AR']*100:.2f}%")

if __name__ == "__main__":
    main()


















