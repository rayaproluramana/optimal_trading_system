#!/usr/bin/env python3
"""
Adaptive Quantile Selector
==========================

Implements adaptive gating to maintain target pass-rate while preserving ranking information.
Addresses the "gate first, rank second" problem by ranking daily then gating.
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import warnings

warnings.filterwarnings("ignore")
logger = logging.getLogger(__name__)


class AdaptiveQuantileSelector:
    """Adaptive quantile selector for maintaining target pass-rate."""
    
    def __init__(self, 
                 q_target: float = 0.20,
                 k_cap: int = 5,
                 min_pass: int = 1,
                 linger_days: int = 3,
                 rebalance_epsilon: float = 0.003):
        """
        Initialize the adaptive quantile selector.
        
        Args:
            q_target: Target quantile for pass-rate (0.20 = top 20%)
            k_cap: Maximum number of names to select
            min_pass: Minimum number of names to pass
            linger_days: Days to keep eligibility after first pass
            rebalance_epsilon: Minimum weight change to trigger rebalance
        """
        self.q_target = q_target
        self.k_cap = k_cap
        self.min_pass = min_pass
        self.linger_days = linger_days
        self.rebalance_epsilon = rebalance_epsilon
        
        logger.info(f"AdaptiveQuantileSelector initialized: q_target={q_target}, k_cap={k_cap}, min_pass={min_pass}")
    
    def calculate_adaptive_passers(self, df_day: pd.DataFrame, 
                                 score_col: str = 'composite_signal',
                                 volume_col: str = 'volume',
                                 price_col: str = 'close') -> pd.DataFrame:
        """
        Calculate adaptive passers for a single day.
        
        Args:
            df_day: DataFrame for a single day
            score_col: Column name for scoring
            volume_col: Column name for volume
            price_col: Column name for price
            
        Returns:
            DataFrame with selected passers
        """
        if df_day.empty:
            return df_day
        
        try:
            # Basic hygiene screen first
            base_candidates = df_day.copy()
            
            # Volume filter (z_vol >= 1.0, relax to 0.9 if thin)
            if volume_col in df_day.columns:
                vol_median = df_day[volume_col].rolling(20).median()
                z_vol = df_day[volume_col] / (vol_median + 1e-8)
                base_candidates = base_candidates[z_vol >= 1.0]
                
                # Relax volume filter if too few candidates
                if len(base_candidates) < self.min_pass:
                    base_candidates = df_day[z_vol >= 0.9]
            
            # Price filter (basic liquidity)
            if price_col in df_day.columns:
                base_candidates = base_candidates[base_candidates[price_col] > 1.0]
            
            if base_candidates.empty:
                return base_candidates
            
            # Quantile cutoff on score
            if score_col in base_candidates.columns:
                cutoff = base_candidates[score_col].quantile(1 - self.q_target)
                candidates = base_candidates[base_candidates[score_col] >= cutoff]
            else:
                candidates = base_candidates
            
            # Apply cap and floor
            if len(candidates) > self.k_cap:
                candidates = candidates.nlargest(self.k_cap, score_col)
            
            # Ensure minimum passers
            if len(candidates) < self.min_pass and len(base_candidates) >= self.min_pass:
                candidates = base_candidates.nlargest(self.min_pass, score_col)
            
            logger.debug(f"Adaptive passers: {len(candidates)}/{len(df_day)} selected")
            return candidates
            
        except Exception as e:
            logger.error(f"Error calculating adaptive passers: {e}")
            return df_day.head(self.min_pass)
    
    def apply_eligibility_linger(self, signals_df: pd.DataFrame,
                               eligibility_col: str = 'eligible') -> pd.DataFrame:
        """
        Apply eligibility linger logic.
        
        If a name passes today, keep it eligible for L=3 days unless a hard fail occurs.
        
        Args:
            signals_df: DataFrame with signals
            eligibility_col: Column name for eligibility status
            
        Returns:
            DataFrame with updated eligibility
        """
        logger.info("Applying eligibility linger logic")
        
        try:
            signals_df = signals_df.copy()
            
            if eligibility_col not in signals_df.columns:
                signals_df[eligibility_col] = False
            
            # Group by symbol and apply linger logic
            def apply_linger_to_symbol(group):
                group = group.sort_index()
                eligible = pd.Series(False, index=group.index)
                
                for i, (date, row) in enumerate(group.iterrows()):
                    if i == 0:
                        # First day: eligible if passes gates
                        eligible.iloc[i] = row.get('passes_gates', False)
                    else:
                        # Subsequent days: eligible if passes gates OR was eligible recently
                        passes_today = row.get('passes_gates', False)
                        was_eligible_recently = eligible.iloc[max(0, i-self.linger_days):i].any()
                        hard_fail = row.get('hard_fail', False)
                        
                        eligible.iloc[i] = passes_today or (was_eligible_recently and not hard_fail)
                
                group[eligibility_col] = eligible
                return group
            
            # Apply to each symbol
            signals_df = signals_df.groupby('symbol', group_keys=False).apply(apply_linger_to_symbol)
            
            logger.info(f"Eligibility linger applied: {signals_df[eligibility_col].sum()}/{len(signals_df)} eligible")
            return signals_df
            
        except Exception as e:
            logger.error(f"Error applying eligibility linger: {e}")
            return signals_df
    
    def rank_then_gate(self, signals_df: pd.DataFrame,
                      score_col: str = 'composite_signal',
                      date_col: str = 'date') -> pd.DataFrame:
        """
        Implement rank-then-gate logic instead of gate-then-rank.
        
        Args:
            signals_df: DataFrame with signals
            score_col: Column name for scoring
            date_col: Column name for date
            
        Returns:
            DataFrame with ranking and gating applied
        """
        logger.info("Applying rank-then-gate logic")
        
        try:
            signals_df = signals_df.copy()
            
            # Add ranking columns
            signals_df['daily_rank'] = signals_df.groupby(date_col)[score_col].rank(ascending=False, method='dense')
            signals_df['daily_percentile'] = signals_df.groupby(date_col)[score_col].rank(pct=True)
            
            # Apply adaptive gating
            def apply_daily_gating(group):
                date = group[date_col].iloc[0]
                passers = self.calculate_adaptive_passers(group, score_col)
                
                # Mark passers
                group['passes_gates'] = group.index.isin(passers.index)
                group['gate_reason'] = 'failed'
                group.loc[group['passes_gates'], 'gate_reason'] = 'passed'
                
                return group
            
            # Apply to each date
            signals_df = signals_df.groupby(date_col, group_keys=False).apply(apply_daily_gating)
            
            # Apply eligibility linger
            signals_df = self.apply_eligibility_linger(signals_df)
            
            logger.info(f"Rank-then-gate applied: {signals_df['passes_gates'].sum()}/{len(signals_df)} passed")
            return signals_df
            
        except Exception as e:
            logger.error(f"Error applying rank-then-gate: {e}")
            return signals_df
    
    def calculate_rebalance_weights(self, signals_df: pd.DataFrame,
                                  score_col: str = 'composite_signal',
                                  date_col: str = 'date') -> pd.DataFrame:
        """
        Calculate rebalance weights with epsilon threshold.
        
        Args:
            signals_df: DataFrame with signals
            score_col: Column name for scoring
            date_col: Column name for date
            
        Returns:
            DataFrame with rebalance weights
        """
        logger.info("Calculating rebalance weights with epsilon threshold")
        
        try:
            signals_df = signals_df.copy()
            
            def calculate_daily_weights(group):
                date = group[date_col].iloc[0]
                eligible = group[group['eligible'] == True]
                
                if eligible.empty:
                    group['weight'] = 0.0
                    group['rebalance'] = False
                    return group
                
                # Calculate weights based on scores
                scores = eligible[score_col]
                weights = scores / scores.sum()
                
                # Apply to group
                group['weight'] = 0.0
                group.loc[eligible.index, 'weight'] = weights
                
                # Check rebalance threshold
                group['rebalance'] = group['weight'].diff().abs().max() > self.rebalance_epsilon
                
                return group
            
            # Apply to each date
            signals_df = signals_df.groupby(date_col, group_keys=False).apply(calculate_daily_weights)
            
            logger.info(f"Rebalance weights calculated: {signals_df['rebalance'].sum()} rebalance days")
            return signals_df
            
        except Exception as e:
            logger.error(f"Error calculating rebalance weights: {e}")
            return signals_df


def apply_adaptive_selection(signals_df: pd.DataFrame,
                           score_col: str = 'composite_signal',
                           config: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    """
    Apply adaptive selection to signals DataFrame.
    
    Args:
        signals_df: DataFrame with signals
        score_col: Column name for scoring
        config: Optional configuration dictionary
        
    Returns:
        DataFrame with adaptive selection applied
    """
    if config is None:
        config = {
            'q_target': 0.20,
            'k_cap': 5,
            'min_pass': 1,
            'linger_days': 3,
            'rebalance_epsilon': 0.003
        }
    
    selector = AdaptiveQuantileSelector(**config)
    
    # Apply rank-then-gate logic
    signals_df = selector.rank_then_gate(signals_df, score_col)
    
    # Calculate rebalance weights
    signals_df = selector.calculate_rebalance_weights(signals_df, score_col)
    
    logger.info("Adaptive selection applied successfully")
    return signals_df


if __name__ == "__main__":
    # Test the adaptive quantile selector
    import pandas as pd
    import numpy as np
    
    # Create sample data
    dates = pd.date_range('2024-01-01', periods=100, freq='D')
    symbols = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA']
    
    data = []
    for date in dates:
        for symbol in symbols:
            data.append({
                'date': date,
                'symbol': symbol,
                'composite_signal': np.random.normal(0, 1),
                'volume': np.random.uniform(1000000, 10000000),
                'close': np.random.uniform(100, 500)
            })
    
    df = pd.DataFrame(data)
    
    # Apply adaptive selection
    result = apply_adaptive_selection(df)
    
    print("Adaptive selection test completed!")
    print(f"Pass rate: {result['passes_gates'].mean():.1%}")
    print(f"Rebalance days: {result['rebalance'].sum()}")

