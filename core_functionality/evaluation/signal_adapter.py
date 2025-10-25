#!/usr/bin/env python3
"""
Signal Adapter for Unified Screener Results

This module provides functions to adapt screener results to the expected signals schema
for quality gates and portfolio construction.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional
import sys
from pathlib import Path

# Add project root to path for imports
sys.path.append(str(Path(__file__).parent.parent.parent))

logger = logging.getLogger(__name__)

def adapt_screener_result_to_signal_dict(result: Dict[str, Any], asof: pd.Timestamp) -> Dict[str, Any]:
    """
    Adapt screener result to signal dictionary with flat fields expected by quality gates.
    
    Args:
        result: Screener result dictionary
        asof: Timestamp for the signal date
        
    Returns:
        Dictionary with flat fields suitable for quality gates
    """
    if not result:
        return {}
    
    # Top-level fields
    row = {
        'date': asof,                        # <- REQUIRED for every signal row
        'symbol': result.get('symbol', ''),
        'score': float(result.get('score', 0.0)),
        'rec_type': result.get('recommendation', 'HOLD'),
        'risk': result.get('risk_level', 'MEDIUM'),
        'price': float(result.get('price', np.nan)),
    }
    
    # Flatten key gates features from patterns
    pat = result.get('patterns', {}) or {}
    row['breakout_up_score'] = float(pat.get('breakout_up_score', np.nan))
    row['breakout_dn_score'] = float(pat.get('breakout_dn_score', np.nan))
    
    # If indicators dict has these, surface them
    ind = result.get('indicators', {}) or {}
    for k in ('volume', 'atr_pct', 'stdev20_pct', 'volume_multiple'):
        if k in ind:
            row[k] = ind[k]
    
    # Regime snapshot
    reg = result.get('market_regime', {}) or {}
    row['regime'] = reg.get('name', 'NEUTRAL')
    row['regime_strength'] = reg.get('strength', 0.5)  # Default to 0.5 instead of NaN
    row['regime_str'] = reg.get('regime_str', row['regime'])
    
    # Add compatibility fields
    row['rec'] = row['rec_type']  # Add 'rec' for evaluation compatibility
    row['asof'] = asof
    
    return row

def adapt_screener_results_to_signals_df(results: list, asof: pd.Timestamp) -> pd.DataFrame:
    """
    Adapt multiple screener results to signals DataFrame.
    
    Args:
        results: List of screener result dictionaries
        asof: Timestamp for the signal date
        
    Returns:
        DataFrame with adapted signals
    """
    if not results:
        return pd.DataFrame()
    
    adapted_rows = []
    for result in results:
        adapted_row = adapt_screener_result_to_signal_dict(result, asof)
        if adapted_row:
            adapted_rows.append(adapted_row)
    
    if not adapted_rows:
        return pd.DataFrame()
    
    return pd.DataFrame(adapted_rows)

def validate_signals_schema(signals_df: pd.DataFrame) -> bool:
    """
    Validate that signals DataFrame has the required schema for quality gates.
    
    Args:
        signals_df: Signals DataFrame to validate
        
    Returns:
        True if schema is valid, False otherwise
    """
    required_columns = [
        'date', 'symbol', 'score', 'rec_type', 'price',
        'breakout_up_score', 'breakout_dn_score'
    ]
    
    missing_columns = [col for col in required_columns if col not in signals_df.columns]
    
    if missing_columns:
        logger.error(f"Missing required columns in signals DataFrame: {missing_columns}")
        return False
    
    logger.info(f"Signals schema validation passed. Columns: {list(signals_df.columns)}")
    return True

def validate_signals_contract(signals_df: pd.DataFrame) -> pd.DataFrame:
    """
    Validate signals DataFrame against the contract schema.
    
    Args:
        signals_df: Signals DataFrame to validate
        
    Returns:
        Validated DataFrame
        
    Raises:
        Exception: If validation fails
    """
    try:
        # Import contract validation
        from tests.contracts.test_signals_schema import validate_signals
        validated_df = validate_signals(signals_df, strict=True)
        logger.info(f"Signals contract validation passed: {len(signals_df)} signals")
        return validated_df
    except ImportError:
        logger.warning("Contract validation not available - skipping validation")
        return signals_df
    except Exception as e:
        logger.error(f"Signals contract validation failed: {e}")
        raise

def enrich_signals_with_market_data(signals_df: pd.DataFrame, market_data: Dict[str, pd.DataFrame]) -> pd.DataFrame:
    """
    Enrich signals DataFrame with additional market data columns.
    
    Args:
        signals_df: Signals DataFrame
        market_data: Dictionary of symbol -> DataFrame with market data
        
    Returns:
        Enriched signals DataFrame
    """
    enriched_signals = []
    
    for _, signal in signals_df.iterrows():
        symbol = signal['symbol']
        date = signal['date']
        
        if symbol in market_data:
            symbol_data = market_data[symbol]
            # Find the row closest to the signal date
            signal_date = pd.to_datetime(date)
            symbol_data['date'] = pd.to_datetime(symbol_data['date'])
            
            # Find the closest date
            closest_idx = (symbol_data['date'] - signal_date).abs().idxmin()
            closest_row = symbol_data.loc[closest_idx]
            
            # Enrich signal with market data
            enriched_signal = signal.to_dict()
            enriched_signal.update({
                'volume': closest_row.get('volume', 0.0),
                'close': closest_row.get('close', signal['price']),
                'high': closest_row.get('high', signal['price']),
                'low': closest_row.get('low', signal['price']),
                'open': closest_row.get('open', signal['price']),
                'atr': closest_row.get('atr', 0.0),
                'atr_pct': closest_row.get('atr_pct', 0.0),
                'stdev20_pct': closest_row.get('stdev20_pct', 0.0),
                'volume_multiple': closest_row.get('volume_multiple', 1.0),
                'regime_strength': closest_row.get('regime_strength', 0.5),
            })
            enriched_signals.append(enriched_signal)
        else:
            # Keep original signal if no market data
            enriched_signals.append(signal.to_dict())
    
    return pd.DataFrame(enriched_signals)
