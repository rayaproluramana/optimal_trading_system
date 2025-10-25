#!/usr/bin/env python3
"""
Institutional Screener Test Suite
Test all advanced technical indicators and chart patterns.
"""

import sys
import os
import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core_functionality.institutional_screener import InstitutionalScreener
from core_functionality.advanced_technical_indicators import AdvancedTechnicalIndicators
from core_functionality.chart_patterns import ChartPatternDetector
from core_functionality.data_loader import DataLoader

# Configure logging
logging.basicConfig(
    level=logging.INFO, 
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

def generate_test_data(symbol: str = "TEST", days: int = 252) -> pd.DataFrame:
    """Generate synthetic test data for validation."""
    np.random.seed(42)  # Reproducible results
    
    # Generate date range
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    date_range = pd.date_range(start=start_date, end=end_date, freq='D')
    date_range = date_range[date_range.weekday < 5]  # Weekdays only
    
    # Generate price data with realistic patterns
    n_days = len(date_range)
    base_price = 100.0
    
    # Create trend with some volatility
    trend = np.linspace(0, 0.2, n_days)  # 20% uptrend over period
    noise = np.random.normal(0, 0.02, n_days)  # 2% daily volatility
    returns = trend + noise
    
    # Generate OHLCV data
    data = []
    current_price = base_price
    
    for i, date in enumerate(date_range):
        # Calculate daily change
        daily_return = returns[i]
        new_price = current_price * (1 + daily_return)
        
        # Generate OHLC from close price
        volatility = abs(np.random.normal(0, 0.01))
        high = new_price * (1 + volatility)
        low = new_price * (1 - volatility)
        open_price = current_price * (1 + np.random.normal(0, 0.005))
        volume = int(np.random.lognormal(10, 1))
        
        data.append({
            'symbol': symbol,
            'date': date,
            'open': open_price,
            'high': high,
            'low': low,
            'close': new_price,
            'volume': volume
        })
        
        current_price = new_price
    
    df = pd.DataFrame(data)
    logger.info(f"Generated test data: {len(df)} rows for {symbol}")
    return df

def test_advanced_indicators():
    """Test advanced technical indicators."""
    print("=" * 60)
    print("TESTING ADVANCED TECHNICAL INDICATORS")
    print("=" * 60)
    
    # Generate test data
    test_data = generate_test_data("TEST_STOCK", 300)
    
    # Initialize analyzer
    config = {
        "advanced_indicators": {
            "parameters": {
                "adx_period": 14,
                "cci_period": 20,
                "mfi_period": 14,
                "obv_smoothing": 10,
                "vpt_smoothing": 5,
                "bb_width_period": 20,
                "keltner_period": 20,
                "keltner_multiplier": 2.0,
                "swing_lookback": 20,
                "volume_breakout_multiplier": 1.5,
                "volatility_squeeze_period": 20
            }
        }
    }
    
    analyzer = AdvancedTechnicalIndicators(config)
    
    # Test individual indicators
    print("\n1. Testing ADX/DMI...")
    result = analyzer.calculate_adx_dmi(test_data)
    if 'adx' in result.columns and 'di_plus' in result.columns and 'di_minus' in result.columns:
        print(f"   ✓ ADX/DMI calculated successfully")
        print(f"   ✓ ADX range: {result['adx'].min():.2f} - {result['adx'].max():.2f}")
    else:
        print("   ✗ ADX/DMI calculation failed")
    
    print("\n2. Testing CCI...")
    result = analyzer.calculate_cci(test_data)
    if 'cci' in result.columns:
        print(f"   ✓ CCI calculated successfully")
        print(f"   ✓ CCI range: {result['cci'].min():.2f} - {result['cci'].max():.2f}")
    else:
        print("   ✗ CCI calculation failed")
    
    print("\n3. Testing MFI...")
    result = analyzer.calculate_mfi(test_data)
    if 'mfi' in result.columns:
        print(f"   ✓ MFI calculated successfully")
        print(f"   ✓ MFI range: {result['mfi'].min():.2f} - {result['mfi'].max():.2f}")
    else:
        print("   ✗ MFI calculation failed")
    
    print("\n4. Testing OBV...")
    result = analyzer.calculate_obv(test_data)
    if 'obv' in result.columns:
        print(f"   ✓ OBV calculated successfully")
        print(f"   ✓ OBV range: {result['obv'].min():.2f} - {result['obv'].max():.2f}")
    else:
        print("   ✗ OBV calculation failed")
    
    print("\n5. Testing Bollinger Band Width...")
    result = analyzer.calculate_bollinger_width(test_data)
    if 'bb_width' in result.columns:
        print(f"   ✓ BB Width calculated successfully")
        print(f"   ✓ BB Width range: {result['bb_width'].min():.4f} - {result['bb_width'].max():.4f}")
    else:
        print("   ✗ BB Width calculation failed")
    
    print("\n6. Testing Volume Breakout...")
    result = analyzer.detect_volume_breakout(test_data)
    if 'volume_price_breakout' in result.columns:
        breakout_count = result['volume_price_breakout'].sum()
        print(f"   ✓ Volume Breakout calculated successfully")
        print(f"   ✓ Breakout signals: {breakout_count}")
    else:
        print("   ✗ Volume Breakout calculation failed")
    
    print("\n7. Testing All Advanced Indicators...")
    result = analyzer.calculate_all_advanced_indicators(test_data)
    indicator_count = len([col for col in result.columns if col not in test_data.columns])
    print(f"   ✓ All indicators calculated: {indicator_count} new columns")
    
    return result

def test_chart_patterns():
    """Test chart pattern detection."""
    print("\n" + "=" * 60)
    print("TESTING CHART PATTERNS")
    print("=" * 60)
    
    # Generate test data
    test_data = generate_test_data("TEST_PATTERN", 200)
    
    # Initialize detector
    config = {
        "chart_patterns": {
            "parameters": {
                "cup_handle_min_days": 20,
                "cup_handle_max_days": 65,
                "cup_depth_min": 0.12,
                "cup_depth_max": 0.33,
                "handle_depth_min": 0.03,
                "handle_depth_max": 0.12,
                "double_top_min_days": 10,
                "double_top_max_days": 40,
                "double_top_tolerance": 0.02,
                "triangle_min_days": 10,
                "triangle_max_days": 30,
                "flag_min_days": 5,
                "flag_max_days": 15,
                "flag_retracement_max": 0.5
            }
        }
    }
    
    detector = ChartPatternDetector(config)
    
    print("\n1. Testing Cup and Handle...")
    result = detector.detect_cup_and_handle(test_data)
    if 'cup_handle' in result.columns:
        cup_count = result['cup_handle'].sum()
        print(f"   ✓ Cup and Handle detection: {cup_count} patterns found")
    else:
        print("   ✗ Cup and Handle detection failed")
    
    print("\n2. Testing Double Top/Bottom...")
    result = detector.detect_double_top_bottom(test_data)
    if 'double_top' in result.columns and 'double_bottom' in result.columns:
        top_count = result['double_top'].sum()
        bottom_count = result['double_bottom'].sum()
        print(f"   ✓ Double Top: {top_count}, Double Bottom: {bottom_count}")
    else:
        print("   ✗ Double Top/Bottom detection failed")
    
    print("\n3. Testing Triangles...")
    result = detector.detect_triangles(test_data)
    if 'triangle_type' in result.columns:
        triangle_types = result['triangle_type'].value_counts()
        print(f"   ✓ Triangle detection: {triangle_types.to_dict()}")
    else:
        print("   ✗ Triangle detection failed")
    
    print("\n4. Testing Flags/Pennants...")
    result = detector.detect_flags_pennants(test_data)
    if 'flag_pattern' in result.columns and 'pennant_pattern' in result.columns:
        flag_count = result['flag_pattern'].sum()
        pennant_count = result['pennant_pattern'].sum()
        print(f"   ✓ Flags: {flag_count}, Pennants: {pennant_count}")
    else:
        print("   ✗ Flags/Pennants detection failed")
    
    print("\n5. Testing Advanced Candlestick Patterns...")
    result = detector.detect_advanced_candlestick_patterns(test_data)
    pattern_columns = ['morning_star', 'evening_star', 'three_white_soldiers', 'three_black_crows']
    pattern_counts = {}
    for col in pattern_columns:
        if col in result.columns:
            pattern_counts[col] = result[col].sum()
    print(f"   ✓ Candlestick patterns: {pattern_counts}")
    
    print("\n6. Testing All Chart Patterns...")
    result = detector.calculate_all_chart_patterns(test_data)
    pattern_count = len([col for col in result.columns if col not in test_data.columns])
    print(f"   ✓ All patterns calculated: {pattern_count} new columns")
    
    return result

def test_institutional_screener():
    """Test the complete institutional screener."""
    print("\n" + "=" * 60)
    print("TESTING INSTITUTIONAL SCREENER")
    print("=" * 60)
    
    # Generate test data
    test_data = generate_test_data("INSTITUTIONAL_TEST", 300)
    
    # Load production config
    config = {
        "institutional_screener": {
            "parameters": {
                "min_adx_trend": 25,
                "max_adx_ranging": 20,
                "min_obv_divergence": 0.1,
                "min_mfi_overbought": 80,
                "max_mfi_oversold": 20,
                "min_bb_width_squeeze": 0.02,
                "min_volume_breakout": 1.5,
                "min_pattern_strength": 0.6,
                "enable_trend_filter": True,
                "enable_volume_filter": True,
                "enable_pattern_filter": True,
                "enable_volatility_filter": True
            }
        },
        "advanced_indicators": {
            "parameters": {
                "adx_period": 14,
                "cci_period": 20,
                "mfi_period": 14,
                "obv_smoothing": 10,
                "vpt_smoothing": 5,
                "bb_width_period": 20,
                "keltner_period": 20,
                "keltner_multiplier": 2.0,
                "swing_lookback": 20,
                "volume_breakout_multiplier": 1.5,
                "volatility_squeeze_period": 20
            }
        },
        "chart_patterns": {
            "parameters": {
                "cup_handle_min_days": 20,
                "cup_handle_max_days": 65,
                "cup_depth_min": 0.12,
                "cup_depth_max": 0.33,
                "handle_depth_min": 0.03,
                "handle_depth_max": 0.12,
                "double_top_min_days": 10,
                "double_top_max_days": 40,
                "double_top_tolerance": 0.02,
                "triangle_min_days": 10,
                "triangle_max_days": 30,
                "flag_min_days": 5,
                "flag_max_days": 15,
                "flag_retracement_max": 0.5
            }
        }
    }
    
    screener = InstitutionalScreener(config)
    
    print("\n1. Testing Complete Analysis...")
    result = screener.run_complete_analysis(test_data)
    
    if not result.empty:
        print(f"   ✓ Complete analysis successful: {len(result)} rows, {len(result.columns)} columns")
        
        # Check key signals
        if 'institutional_signal' in result.columns:
            signal_range = f"{result['institutional_signal'].min():.3f} to {result['institutional_signal'].max():.3f}"
            print(f"   ✓ Institutional signal range: {signal_range}")
        
        if 'entry_signal' in result.columns:
            bullish_signals = (result['entry_signal'] == 1).sum()
            bearish_signals = (result['entry_signal'] == -1).sum()
            print(f"   ✓ Trading signals: {bullish_signals} bullish, {bearish_signals} bearish")
        
        if 'signal_quality' in result.columns:
            avg_quality = result['signal_quality'].mean()
            print(f"   ✓ Average signal quality: {avg_quality:.3f}")
        
        if 'risk_level' in result.columns:
            risk_distribution = result['risk_level'].value_counts()
            print(f"   ✓ Risk distribution: {risk_distribution.to_dict()}")
        
        # Check pattern detection
        pattern_columns = ['cup_handle', 'double_bottom', 'morning_star', 'three_white_soldiers']
        pattern_counts = {}
        for col in pattern_columns:
            if col in result.columns:
                pattern_counts[col] = result[col].sum()
        print(f"   ✓ Pattern detection: {pattern_counts}")
        
    else:
        print("   ✗ Complete analysis failed")
    
    return result

def main():
    """Run all tests."""
    print("INSTITUTIONAL SCREENER TEST SUITE")
    print("=" * 60)
    
    try:
        # Test 1: Advanced Technical Indicators
        indicators_result = test_advanced_indicators()
        
        # Test 2: Chart Patterns
        patterns_result = test_chart_patterns()
        
        # Test 3: Complete Institutional Screener
        screener_result = test_institutional_screener()
        
        # Summary
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        
        if not indicators_result.empty:
            print("✓ Advanced Technical Indicators: PASSED")
        else:
            print("✗ Advanced Technical Indicators: FAILED")
        
        if not patterns_result.empty:
            print("✓ Chart Patterns: PASSED")
        else:
            print("✗ Chart Patterns: FAILED")
        
        if not screener_result.empty:
            print("✓ Institutional Screener: PASSED")
        else:
            print("✗ Institutional Screener: FAILED")
        
        print("\n🎉 All tests completed!")
        
        # Show sample results
        if not screener_result.empty:
            print("\nSample Results:")
            sample_cols = ['date', 'close', 'adx', 'mfi', 'obv', 'bb_width', 
                          'institutional_signal', 'entry_signal', 'signal_quality']
            available_cols = [col for col in sample_cols if col in screener_result.columns]
            print(screener_result[available_cols].tail(5).to_string())
        
    except Exception as e:
        print(f"\n❌ Test suite failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()



