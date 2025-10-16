#!/usr/bin/env python3
"""
Edge-After-Costs Selection Logic for NSE Markets
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)

class EdgeAfterCostsSelector:
    """Selector that enforces edge-after-costs gate for NSE markets."""
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize selector with NSE cost configuration."""
        self.config = config
        self.cost_config = config.get('execution', {}).get('costs', {})
        self.impact_config = config.get('execution', {}).get('impact', {})
        self.edge_config = config.get('selection', {}).get('edge_after_costs', {})
        
        logger.info("Edge-after-costs selector initialized")
    
    def calculate_expected_costs(self, symbol: str, quantity: int, price: float, 
                               liq_bucket: str = 'mid') -> Dict[str, float]:
        """Calculate expected trading costs in bps."""
        
        # Base costs from config
        commission_bps = self.cost_config.get('commission_bps', 5.0)
        exchange_fees_bps = self.cost_config.get('exchange_fees_bps', 0.5)
        stt_bps = self.cost_config.get('stt_bps_sell', 0.1)  # Assume sell for now
        stamp_bps = self.cost_config.get('stamp_bps_buy', 0.015)
        sebi_bps = self.cost_config.get('sebi_bps', 0.0001)
        gst_bps = self.cost_config.get('gst_bps', 0.9)
        
        # Market impact (simplified square-root model)
        gamma = self.impact_config.get('gamma_by_liq', {}).get(liq_bucket, 0.08)
        psi = self.impact_config.get('psi', 0.5)
        
        # Estimate ADV (simplified - in real system this would come from data)
        adv = 1000000  # 1M shares average
        participation = quantity / adv
        impact_bps = gamma * (participation ** psi) * 10000  # Convert to bps
        
        # Spread floor
        spread_floor_bps = 2.0  # 2 bps minimum spread
        
        total_cost_bps = (commission_bps + exchange_fees_bps + stt_bps + 
                         stamp_bps + sebi_bps + gst_bps + impact_bps + spread_floor_bps)
        
        return {
            'commission_bps': commission_bps,
            'exchange_fees_bps': exchange_fees_bps,
            'stt_bps': stt_bps,
            'stamp_bps': stamp_bps,
            'sebi_bps': sebi_bps,
            'gst_bps': gst_bps,
            'impact_bps': impact_bps,
            'spread_floor_bps': spread_floor_bps,
            'total_cost_bps': total_cost_bps
        }
    
    def apply_cost_gate(self, candidates: pd.DataFrame) -> pd.DataFrame:
        """Apply edge-after-costs gate to candidates."""
        
        if candidates.empty:
            return candidates
        
        # Calculate expected costs for each candidate
        costs_list = []
        for _, row in candidates.iterrows():
            costs = self.calculate_expected_costs(
                row['symbol'], 
                row.get('quantity', 1000), 
                row.get('price', 100.0),
                row.get('liq_bucket', 'mid')
            )
            costs_list.append(costs)
        
        costs_df = pd.DataFrame(costs_list)
        
        # Calculate edge in bps (simplified - assume P50 return)
        candidates['edge_bps'] = candidates.get('expected_return', 0.0) * 10000  # Convert to bps
        
        # Add cost information
        candidates['expected_cost_bps'] = costs_df['total_cost_bps']
        candidates['commission_bps'] = costs_df['commission_bps']
        candidates['impact_bps'] = costs_df['impact_bps']
        
        # Apply cost gate
        margin_bps = self.edge_config.get('margin_bps', 2.0)
        candidates['passes_cost_gate'] = candidates['edge_bps'] > (candidates['expected_cost_bps'] + margin_bps)
        
        # Filter candidates
        filtered_candidates = candidates[candidates['passes_cost_gate']].copy()
        
        logger.info(f"Cost gate: {len(filtered_candidates)}/{len(candidates)} candidates passed")
        
        return filtered_candidates
    
    def select_candidates(self, candidates: pd.DataFrame, 
                         regime: str = 'bull_med',
                         max_positions: int = 30) -> pd.DataFrame:
        """Select candidates with edge-after-costs filtering."""
        
        # Apply cost gate first
        cost_filtered = self.apply_cost_gate(candidates)
        
        if cost_filtered.empty:
            logger.warning("No candidates passed cost gate")
            return cost_filtered
        
        # Apply regime-specific selection rules
        regime_config = self.config.get('selection', {}).get('regime_thresholds', {}).get(regime, {})
        
        min_score = regime_config.get('min_score', 0.5)
        min_p10 = regime_config.get('min_p10', 0.0)
        
        # Filter by score and P10
        regime_filtered = cost_filtered[
            (cost_filtered.get('score', 0) >= min_score) &
            (cost_filtered.get('p10', 0) >= min_p10)
        ].copy()
        
        # Sort by score and take top K
        regime_filtered = regime_filtered.sort_values('score', ascending=False)
        selected = regime_filtered.head(max_positions)
        
        logger.info(f"Selected {len(selected)} candidates after regime filtering")
        
        return selected



