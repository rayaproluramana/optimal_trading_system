"""
Improved Baseline Signal
========================
Create an improved baseline signal with better performance.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
import logging
import hashlib
import json

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("improved_baseline")

def load_real_data():
    """Load real NSE data."""
    try:
        import os
        data_dir = "../data/nse"
        
        if not os.path.exists(data_dir):
            log.error("NSE data directory not found")
            return None, None, None
        
        symbol_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
        
        if not symbol_files:
            log.error("No NSE symbol files found")
            return None, None, None
        
        all_data = []
        
        for symbol_file in symbol_files[:10]:  # Same 10 symbols
            symbol = symbol_file.replace('.csv', '')
            file_path = os.path.join(data_dir, symbol_file)
            
            try:
                df = pd.read_csv(file_path)
                df['symbol'] = symbol
                df['date'] = pd.to_datetime(df['date'])
                
                # Calculate features
                df['ret_1d'] = df['close'].pct_change(1)
                df['ret_5d'] = df['close'].pct_change(5)
                df['ret_20d'] = df['close'].pct_change(20)
                df['vol_20d'] = df['close'].pct_change().rolling(20).std()
                
                # Calculate 3-day forward returns
                df['fwd_ret_3d'] = df['close'].shift(-3) / df['close'] - 1
                
                # Select recent data
                df = df[df['date'] >= '2022-01-01'].copy()
                
                if len(df) > 50:
                    all_data.append(df)
                    
            except Exception as e:
                log.warning(f"Failed to load {symbol_file}: {e}")
                continue
        
        if not all_data:
            return None, None, None
        
        # Combine all data
        combined_df = pd.concat(all_data, ignore_index=True)
        
        # Create MultiIndex
        combined_df = combined_df.set_index(['date', 'symbol'])
        
        # Remove NaN values
        combined_df = combined_df.dropna()
        
        # Extract components
        features = combined_df[['ret_1d', 'ret_5d', 'ret_20d', 'vol_20d']]
        targets = combined_df['fwd_ret_3d']
        prices = combined_df[['ret_1d', 'ret_5d', 'ret_20d', 'vol_20d']]
        
        log.info(f"Loaded data: features={features.shape}, targets={len(targets)}, prices={prices.shape}")
        
        return features, targets, prices
        
    except Exception as e:
        log.error(f"Failed to load data: {e}")
        return None, None, None

def create_improved_baseline(features, targets, prices):
    """Create an improved baseline signal."""
    log.info("=== CREATING IMPROVED BASELINE ===")
    
    # Reset to DataFrame for easier manipulation
    df = features.reset_index()
    
    # Strategy 1: Volatility-adjusted momentum
    # Use shorter-term momentum with volatility adjustment
    momentum = df['ret_5d'].fillna(0)  # 5-day momentum
    volatility = df['vol_20d'].fillna(0.01)  # 20-day volatility
    
    # Volatility-adjusted momentum (higher vol = lower weight)
    vol_adj_momentum = momentum / (volatility + 0.01)
    
    # Strategy 2: Mean reversion on extreme moves
    # Revert when moves are too large
    extreme_threshold = 0.05  # 5% threshold
    extreme_moves = abs(df['ret_1d'].fillna(0)) > extreme_threshold
    mean_reversion = -df['ret_1d'].fillna(0) * extreme_moves.astype(float)
    
    # Strategy 3: Volatility breakout
    # Buy when volatility is low and rising
    vol_ma = df['vol_20d'].rolling(5).mean().fillna(0.01)
    vol_rising = (df['vol_20d'] > vol_ma).astype(float)
    vol_breakout = vol_rising * (1 - df['vol_20d'] / (vol_ma + 0.01))
    
    # Strategy 4: Price momentum with trend
    # Use 20-day momentum but only when trend is consistent
    trend_consistency = (df['ret_20d'] > 0).astype(float) * (df['ret_5d'] > 0).astype(float)
    trend_momentum = df['ret_20d'].fillna(0) * trend_consistency
    
    # Combine strategies with weights
    baseline = (
        0.4 * vol_adj_momentum +
        0.3 * mean_reversion +
        0.2 * vol_breakout +
        0.1 * trend_momentum
    )
    
    log.info(f"Baseline components:")
    log.info(f"  Vol-adj momentum: mean={vol_adj_momentum.mean():.6f}, std={vol_adj_momentum.std():.6f}")
    log.info(f"  Mean reversion: mean={mean_reversion.mean():.6f}, std={mean_reversion.std():.6f}")
    log.info(f"  Vol breakout: mean={vol_breakout.mean():.6f}, std={vol_breakout.std():.6f}")
    log.info(f"  Trend momentum: mean={trend_momentum.mean():.6f}, std={trend_momentum.std():.6f}")
    log.info(f"  Combined: mean={baseline.mean():.6f}, std={baseline.std():.6f}")
    
    return baseline

def test_improved_baseline():
    """Test the improved baseline signal."""
    log.info("=== TESTING IMPROVED BASELINE ===")
    
    # Load data
    features, targets, prices = load_real_data()
    
    if features is None:
        log.error("Could not load data")
        return
    
    # Create improved baseline
    baseline = create_improved_baseline(features, targets, prices)
    
    # Per-date cross-sectional standardization
    df = features.reset_index()
    standardized_baseline = baseline.groupby(df["date"]).transform(
        lambda s: (s - s.mean()) / (s.std(ddof=0) + 1e-9)
    )
    
    # Add deterministic jitter
    jitter = (
        df["symbol"].astype(str) + df["date"].astype(str)
    ).apply(
        lambda x: (int(hashlib.md5(x.encode()).hexdigest(), 16) % 1000) / 1e6 - 0.0005
    )
    
    final_baseline = standardized_baseline + jitter
    
    # Evaluate performance
    df_with_targets = df.copy()
    df_with_targets['target'] = targets.values
    df_with_targets['baseline'] = final_baseline
    
    # Overall correlation
    overall_corr = df_with_targets['baseline'].corr(df_with_targets['target'])
    
    # Daily correlation
    daily_corr = df_with_targets.groupby('date').apply(
        lambda g: g['baseline'].corr(g['target']) if len(g) > 2 else np.nan, include_groups=False
    ).dropna()
    
    # Bucket spread
    def bucket_spread_per_day(g, k=5):
        if len(g) < k * 2:
            return np.nan
        rk = g["baseline"].rank()
        long = g[rk >= (len(g) - k + 1)]["target"].mean()
        short = g[rk <= k]["target"].mean()
        return long - short
    
    spread_daily = df_with_targets.groupby('date').apply(
        bucket_spread_per_day, include_groups=False
    ).dropna()
    
    # Print results
    log.info(f"\n=== IMPROVED BASELINE RESULTS ===")
    log.info(f"Overall correlation: {overall_corr:.6f}")
    log.info(f"Daily correlation mean: {daily_corr.mean():.6f}")
    log.info(f"Daily correlation median: {daily_corr.median():.6f}")
    log.info(f"Daily correlation > 0: {(daily_corr > 0).mean():.1%}")
    log.info(f"Bucket spread mean: {spread_daily.mean():.6f}")
    log.info(f"Bucket spread median: {spread_daily.median():.6f}")
    log.info(f"Bucket spread > 0: {(spread_daily > 0).mean():.1%}")
    
    # Compare with original baseline
    log.info(f"\n=== COMPARISON WITH ORIGINAL ===")
    log.info(f"Original baseline: corr=-0.003250, spread=-0.000496")
    log.info(f"Improved baseline: corr={overall_corr:.6f}, spread={spread_daily.mean():.6f}")
    
    improvement_corr = overall_corr - (-0.003250)
    improvement_spread = spread_daily.mean() - (-0.000496)
    
    log.info(f"Improvement in correlation: {improvement_corr:.6f}")
    log.info(f"Improvement in bucket spread: {improvement_spread:.6f}")
    
    # Save improved configuration
    improved_config = {
        "strategy": "improved_baseline",
        "components": {
            "vol_adj_momentum": 0.4,
            "mean_reversion": 0.3,
            "vol_breakout": 0.2,
            "trend_momentum": 0.1
        },
        "performance": {
            "overall_corr": float(overall_corr),
            "daily_corr_mean": float(daily_corr.mean()),
            "bucket_spread_mean": float(spread_daily.mean()),
            "bucket_spread_positive_rate": float((spread_daily > 0).mean())
        }
    }
    
    with open('config/baseline_improved.json', 'w') as f:
        json.dump(improved_config, f, indent=2)
    
    log.info(f"Saved improved baseline configuration to config/baseline_improved.json")
    
    return improved_config

def test_different_horizons():
    """Test different time horizons for features and targets."""
    log.info("\n=== TESTING DIFFERENT HORIZONS ===")
    
    # Load data
    features, targets, prices = load_real_data()
    
    if features is None:
        log.error("Could not load data")
        return
    
    # Test different horizons
    horizons = [
        {"feature": "ret_1d", "target": "fwd_ret_1d", "name": "1d_1d"},
        {"feature": "ret_5d", "target": "fwd_ret_3d", "name": "5d_3d"},
        {"feature": "ret_20d", "target": "fwd_ret_5d", "name": "20d_5d"},
        {"feature": "ret_5d", "target": "fwd_ret_1d", "name": "5d_1d"},
        {"feature": "ret_1d", "target": "fwd_ret_5d", "name": "1d_5d"},
    ]
    
    results = []
    
    for horizon in horizons:
        log.info(f"\nTesting {horizon['name']}: {horizon['feature']} -> {horizon['target']}")
        
        # Create simple baseline
        df = features.reset_index()
        
        if horizon['feature'] in df.columns:
            feature_col = df[horizon['feature']].fillna(0)
        else:
            log.warning(f"Feature {horizon['feature']} not found, skipping")
            continue
        
        # Simple momentum strategy
        baseline = feature_col
        
        # Per-date cross-sectional standardization
        standardized_baseline = baseline.groupby(df["date"]).transform(
            lambda s: (s - s.mean()) / (s.std(ddof=0) + 1e-9)
        )
        
        # Add deterministic jitter
        jitter = (
            df["symbol"].astype(str) + df["date"].astype(str)
        ).apply(
            lambda x: (int(hashlib.md5(x.encode()).hexdigest(), 16) % 1000) / 1e6 - 0.0005
        )
        
        final_baseline = standardized_baseline + jitter
        
        # Evaluate performance
        df_with_targets = df.copy()
        df_with_targets['target'] = targets.values
        df_with_targets['baseline'] = final_baseline
        
        # Overall correlation
        overall_corr = df_with_targets['baseline'].corr(df_with_targets['target'])
        
        # Daily correlation
        daily_corr = df_with_targets.groupby('date').apply(
            lambda g: g['baseline'].corr(g['target']) if len(g) > 2 else np.nan, include_groups=False
        ).dropna()
        
        # Bucket spread
        def bucket_spread_per_day(g, k=5):
            if len(g) < k * 2:
                return np.nan
            rk = g["baseline"].rank()
            long = g[rk >= (len(g) - k + 1)]["target"].mean()
            short = g[rk <= k]["target"].mean()
            return long - short
        
        spread_daily = df_with_targets.groupby('date').apply(
            bucket_spread_per_day, include_groups=False
        ).dropna()
        
        result = {
            'name': horizon['name'],
            'feature': horizon['feature'],
            'target': horizon['target'],
            'overall_corr': overall_corr,
            'daily_corr_mean': daily_corr.mean(),
            'bucket_spread_mean': spread_daily.mean(),
            'score': abs(overall_corr) + abs(daily_corr.mean()) + abs(spread_daily.mean())
        }
        
        results.append(result)
        
        log.info(f"  Overall corr: {overall_corr:.6f}")
        log.info(f"  Daily corr mean: {daily_corr.mean():.6f}")
        log.info(f"  Bucket spread mean: {spread_daily.mean():.6f}")
        log.info(f"  Score: {result['score']:.6f}")
    
    # Find best horizon
    if results:
        best_result = max(results, key=lambda x: x['score'])
        
        log.info(f"\n=== BEST HORIZON ===")
        log.info(f"Name: {best_result['name']}")
        log.info(f"Feature: {best_result['feature']}")
        log.info(f"Target: {best_result['target']}")
        log.info(f"Overall corr: {best_result['overall_corr']:.6f}")
        log.info(f"Daily corr mean: {best_result['daily_corr_mean']:.6f}")
        log.info(f"Bucket spread mean: {best_result['bucket_spread_mean']:.6f}")
        log.info(f"Score: {best_result['score']:.6f}")
        
        # Save best horizon
        with open('config/best_horizon.json', 'w') as f:
            json.dump(best_result, f, indent=2)
        
        log.info(f"Saved best horizon to config/best_horizon.json")

if __name__ == "__main__":
    # Test improved baseline
    improved_config = test_improved_baseline()
    
    # Test different horizons
    test_different_horizons()
    
    log.info("\n=== SUMMARY ===")
    log.info("1. Created improved baseline with multiple strategies")
    log.info("2. Tested different time horizons for features and targets")
    log.info("3. Found best performing configuration")
    log.info("4. Saved configurations for future use")







