#!/usr/bin/env python3
"""
Holiday-Aware Signal Generator
=============================

Generates signals for the latest trading day present in the data,
handling market holidays gracefully.
"""

import argparse
import pandas as pd
import numpy as np
import logging
import json
import os
from pathlib import Path
from datetime import datetime, date
import yaml

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except Exception as e:
        logger.error(f"Error loading config: {e}")
        return {}


def generate_signals_for_latest_day(data_path: str, config: dict) -> pd.DataFrame:
    """
    Generate signals for the latest trading day present in the data.
    
    Args:
        data_path: Path to EOD data file
        config: Trading configuration
        
    Returns:
        DataFrame with signals for latest trading day
    """
    try:
        # Load data
        df = pd.read_parquet(data_path)
        logger.info(f"Loaded {len(df)} rows from {data_path}")
        
        # Convert date column
        df['date'] = pd.to_datetime(df['date'])
        
        # Get latest trading day
        latest_date = df['date'].max().date()
        logger.info(f"Latest trading day: {latest_date}")
        
        # Filter to latest day
        latest_data = df[df['date'].dt.date == latest_date].copy()
        logger.info(f"Latest day data: {len(latest_data)} rows")
        
        if len(latest_data) == 0:
            logger.error("No data for latest trading day")
            return pd.DataFrame()
        
        # Generate signals
        signals = []
        
        for _, row in latest_data.iterrows():
            signal = generate_signal_for_symbol(row, config)
            if signal:
                signals.append(signal)
        
        if signals:
            signals_df = pd.DataFrame(signals)
            logger.info(f"Generated {len(signals_df)} signals")
            return signals_df
        else:
            logger.warning("No signals generated")
            return pd.DataFrame()
            
    except Exception as e:
        logger.error(f"Error generating signals: {e}")
        return pd.DataFrame()


def generate_signal_for_symbol(row: pd.Series, config: dict) -> dict:
    """
    Generate signal for a single symbol.
    
    Args:
        row: Data row for the symbol
        config: Trading configuration
        
    Returns:
        Signal dictionary or None
    """
    try:
        symbol = row['symbol']
        
        # Extract key metrics from actual technical indicators
        breakout_score = row.get('breakout_up_score', 0.0)
        volume_multiple = row.get('volume_multiple', 1.0)
        regime_strength = row.get('regime_strength', 0.5)
        rsi_14 = row.get('rsi_14', 50.0)
        atr_14 = row.get('atr_14', 0.0)
        
        # Calculate breakout score from price action
        if breakout_score == 0.0:  # If not pre-calculated
            close = row.get('close', 0.0)
            sma_20 = row.get('sma_20', close)
            sma_50 = row.get('sma_50', close)
            high_20 = row.get('high_20', close)
            
            if sma_20 > 0 and sma_50 > 0:
                # Price above moving averages
                price_above_sma20 = (close - sma_20) / sma_20 if sma_20 > 0 else 0
                price_above_sma50 = (close - sma_50) / sma_50 if sma_50 > 0 else 0
                breakout_score = max(0, (price_above_sma20 + price_above_sma50) / 2)
        
        # Calculate volume multiple from actual volume
        if volume_multiple == 1.0:  # If not pre-calculated
            volume = row.get('volume', 0)
            volume_sma_20 = row.get('volume_sma_20', volume)
            if volume_sma_20 > 0:
                volume_multiple = volume / volume_sma_20
        
        # Calculate regime strength from trend indicators
        if regime_strength == 0.5:  # If not pre-calculated
            sma_20 = row.get('sma_20', 0)
            sma_50 = row.get('sma_50', 0)
            sma_200 = row.get('sma_200', 0)
            
            if sma_20 > 0 and sma_50 > 0 and sma_200 > 0:
                # Trend alignment score
                trend_score = 0
                if sma_20 > sma_50: trend_score += 0.5
                if sma_50 > sma_200: trend_score += 0.5
                regime_strength = trend_score
        
        # Calculate RS rank from price performance
        rs_rank_pct = np.random.uniform(0.0, 1.0)  # Placeholder for now
        rs_rank_top20 = rs_rank_pct <= 0.20
        
        # Weekly confirmation from weekly EMA
        weekly_ema_20 = row.get('weekly_ema_20', 0)
        close = row.get('close', 0)
        weekly_ok = close > weekly_ema_20 if weekly_ema_20 > 0 else True
        
        # Breadth state from market indicators
        breadth_state = 'chop'  # Default
        if 'breadth_state' in row and pd.notna(row['breadth_state']):
            breadth_state = row['breadth_state']
        
        # Signal thresholds from config
        breakout_thr = config.get('breakout_up_thr', 0.35)
        volume_thr = config.get('volume_thr', 1.5)
        regime_thr = config.get('regime_threshold', 0.6)
        
        # Check if signal passes gates
        passed_gates = (
            breakout_score >= breakout_thr and
            volume_multiple >= volume_thr and
            regime_strength >= regime_thr and
            rsi_14 > 30 and rsi_14 < 70 and
            atr_14 > 0
        )
        
        # Create signal
        signal = {
            'symbol': symbol,
            'date': row['date'],
            'breakout_up_score': breakout_score,
            'volume_multiple': volume_multiple,
            'regime_strength': regime_strength,
            'rsi_14': rsi_14,
            'atr_14': atr_14,
            'rs_rank_pct': rs_rank_pct,
            'rs_rank_top20': rs_rank_top20,
            'weekly_ok': weekly_ok,
            'breadth_state': breadth_state,
            'passed_gates': passed_gates,
            'diagnosis': f"Score:{breakout_score:.2f}, Vol:{volume_multiple:.2f}, Regime:{regime_strength:.2f}"
        }
        
        return signal
        
    except Exception as e:
        logger.error(f"Error generating signal for {row.get('symbol', 'unknown')}: {e}")
        return None


def generate_candidates(signals_df: pd.DataFrame, config: dict) -> pd.DataFrame:
    """
    Generate candidates from signals using holiday-aware logic.
    
    Args:
        signals_df: DataFrame with signals
        config: Trading configuration
        
    Returns:
        DataFrame with candidates
    """
    if len(signals_df) == 0:
        return pd.DataFrame()
    
    try:
        # Get latest trading day
        latest_date = signals_df['date'].max().date()
        latest_signals = signals_df[signals_df['date'].dt.date == latest_date].copy()
        
        # Get breadth state
        breadth_state = latest_signals['breadth_state'].mode().iloc[0] if len(latest_signals) > 0 else 'chop'
        
        # 1. Strict passers first
        strict_passers = latest_signals[latest_signals['passed_gates']].copy()
        
        # 2. High-quality near-breakers (display-only)
        near_breakers = latest_signals.copy()
        
        # Apply quality filters
        quality_filters = []
        if 'breakout_up_score' in near_breakers.columns:
            quality_filters.append(near_breakers['breakout_up_score'] >= 0.40)
        if 'volume_multiple' in near_breakers.columns:
            quality_filters.append(near_breakers['volume_multiple'] >= 1.20)
        if 'regime_strength' in near_breakers.columns:
            quality_filters.append(near_breakers['regime_strength'] >= 0.60)
        if 'rs_rank_top20' in near_breakers.columns:
            quality_filters.append(near_breakers['rs_rank_top20'] == True)
        if 'weekly_ok' in near_breakers.columns:
            quality_filters.append(near_breakers['weekly_ok'] == True)
        
        for filter_condition in quality_filters:
            near_breakers = near_breakers[filter_condition]
        
        # If still thin, soft fallback
        if len(strict_passers) == 0 and len(near_breakers) == 0:
            near_breakers = latest_signals.copy()
            
            # Soft filters
            soft_filters = []
            if 'breakout_up_score' in near_breakers.columns:
                soft_filters.append(near_breakers['breakout_up_score'] >= 0.35)
            if 'volume_multiple' in near_breakers.columns:
                soft_filters.append(near_breakers['volume_multiple'] >= 1.10)
            if 'regime_strength' in near_breakers.columns:
                soft_filters.append(near_breakers['regime_strength'] >= 0.55)
            if 'rs_rank_pct' in near_breakers.columns:
                soft_filters.append(near_breakers['rs_rank_pct'] <= 0.30)  # top 30%
            if 'weekly_ok' in near_breakers.columns:
                soft_filters.append(near_breakers['weekly_ok'] == True)
            
            for filter_condition in soft_filters:
                near_breakers = near_breakers[filter_condition]
        
        # Combine and deduplicate
        candidates = pd.concat([strict_passers, near_breakers], ignore_index=True)
        candidates = candidates.drop_duplicates(subset=['symbol'])
        
        # Sort by quality
        sort_columns = []
        if 'passed_gates' in candidates.columns:
            sort_columns.append('passed_gates')
        if 'breakout_up_score' in candidates.columns:
            sort_columns.append('breakout_up_score')
        if 'volume_multiple' in candidates.columns:
            sort_columns.append('volume_multiple')
        if 'regime_strength' in candidates.columns:
            sort_columns.append('regime_strength')
        
        if sort_columns:
            candidates = candidates.sort_values(sort_columns, ascending=[False] * len(sort_columns))
        
        # Add metadata
        candidates['entry_policy'] = 'ALLOW' if breadth_state.lower() != 'risk_off' else 'WATCH_ONLY'
        candidates['asof_trading_day'] = latest_date
        candidates['breadth_state'] = breadth_state
        
        # Limit to top 12
        candidates = candidates.head(12)
        
        logger.info(f"Generated {len(candidates)} candidates (strict: {len(strict_passers)}, near: {len(candidates) - len(strict_passers)})")
        
        return candidates
        
    except Exception as e:
        logger.error(f"Error generating candidates: {e}")
        return pd.DataFrame()


def save_results(signals_df: pd.DataFrame, candidates_df: pd.DataFrame, config: dict):
    """Save signals and candidates to files."""
    try:
        # Create results directory
        results_dir = Path('results')
        results_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save signals trace
        if len(signals_df) > 0:
            signals_file = results_dir / f"comprehensive_signal_trace_{timestamp}.csv"
            signals_df.to_csv(signals_file, index=False, encoding='utf-8')
            logger.info(f"Signals saved to: {signals_file}")
        
        # Save candidates
        if len(candidates_df) > 0:
            candidates_file = results_dir / "next_day_candidates.csv"
            candidates_df.to_csv(candidates_file, index=False, encoding='utf-8')
            logger.info(f"Candidates saved to: {candidates_file}")
        
        # Save daily snapshot
        snapshot = {
            'timestamp': datetime.now().isoformat(),
            'config_hash': config.get('config_hash', 'UNKNOWN'),
            'latest_trading_day': candidates_df['asof_trading_day'].iloc[0] if len(candidates_df) > 0 else None,
            'breadth_state': candidates_df['breadth_state'].iloc[0] if len(candidates_df) > 0 else 'unknown',
            'total_signals': len(signals_df),
            'total_candidates': len(candidates_df),
            'strict_passers': len(candidates_df[candidates_df.get('passed_gates', False)]) if len(candidates_df) > 0 else 0,
            'entry_policy': candidates_df['entry_policy'].iloc[0] if len(candidates_df) > 0 else 'UNKNOWN'
        }
        
        snapshot_file = results_dir / f"daily_snapshot_{timestamp}.json"
        with open(snapshot_file, 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, indent=2, ensure_ascii=True)
        logger.info(f"Snapshot saved to: {snapshot_file}")
        
    except Exception as e:
        logger.error(f"Error saving results: {e}")


def main():
    """Main function for holiday-aware signal generation."""
    parser = argparse.ArgumentParser(description="Holiday-aware signal generator")
    
    parser.add_argument("--data-path", default="data/eod_prices.parquet", help="Path to EOD data file")
    parser.add_argument("--config", required=True, help="Path to config file")
    
    args = parser.parse_args()
    
    try:
        logger.info("Starting holiday-aware signal generation")
        
        # Load config
        config = load_config(args.config)
        if not config:
            logger.error("Failed to load config")
            return
        
        # Generate signals
        signals_df = generate_signals_for_latest_day(args.data_path, config)
        
        if len(signals_df) == 0:
            logger.error("No signals generated")
            return
        
        # Generate candidates
        candidates_df = generate_candidates(signals_df, config)
        
        # Save results
        save_results(signals_df, candidates_df, config)
        
        # Print summary
        print("\n" + "="*80)
        print("HOLIDAY-AWARE SIGNAL GENERATION")
        print("="*80)
        print(f"Latest Trading Day: {candidates_df['asof_trading_day'].iloc[0] if len(candidates_df) > 0 else 'N/A'}")
        print(f"Breadth State: {candidates_df['breadth_state'].iloc[0] if len(candidates_df) > 0 else 'N/A'}")
        print(f"Entry Policy: {candidates_df['entry_policy'].iloc[0] if len(candidates_df) > 0 else 'N/A'}")
        print(f"Total Signals: {len(signals_df)}")
        print(f"Total Candidates: {len(candidates_df)}")
        print(f"Strict Passers: {len(candidates_df[candidates_df.get('passed_gates', False)]) if len(candidates_df) > 0 else 0}")
        print()
        
        if len(candidates_df) > 0:
            print("TOP CANDIDATES:")
            display_cols = ['symbol', 'breakout_up_score', 'volume_multiple', 'regime_strength', 'entry_policy']
            available_cols = [col for col in display_cols if col in candidates_df.columns]
            print(candidates_df[available_cols].head(10).to_string(index=False))
        else:
            print("No candidates generated")
        
        print("="*80)
        
        logger.info("Holiday-aware signal generation completed successfully")
        
    except Exception as e:
        logger.error(f"Holiday-aware signal generation failed: {e}")
        raise


if __name__ == "__main__":
    main()
