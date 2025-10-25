#!/usr/bin/env python3
"""
Simplified Risk Management, Cost Model, and Portfolio Constructor
For the proper expanded backtest with original system parameters
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

class RiskManager:
    """Simplified risk manager with original system parameters."""
    
    def __init__(self, vol_target_annual: float = 0.12, drawdown_throttle: float = 1.8,
                 name_cap: float = 0.10, sector_cap: float = 0.30):
        self.vol_target_annual = vol_target_annual
        self.drawdown_throttle = drawdown_throttle
        self.name_cap = name_cap
        self.sector_cap = sector_cap
        
        logger.info(f"RiskManager initialized: vol_target={vol_target_annual}, name_cap={name_cap}")
    
    def calculate_position_size(self, symbol: str, price: float, portfolio_value: float, 
                               volatility: float) -> float:
        """Calculate position size with original risk management."""
        # Simple position sizing based on volatility targeting
        target_vol_daily = self.vol_target_annual / np.sqrt(252)
        
        if volatility > 0:
            # Position size to achieve target volatility
            position_size = (portfolio_value * target_vol_daily) / (volatility * price)
            
            # Apply name cap
            max_position_value = portfolio_value * self.name_cap
            max_position_size = max_position_value / price
            
            return min(position_size, max_position_size)
        
        return 0.0

class CostModel:
    """Simplified cost model with original system parameters."""
    
    def __init__(self, base_bps: float = 7.5, spread_bps: float = 2.5, impact_on: bool = False):
        self.base_bps = base_bps
        self.spread_bps = spread_bps
        self.impact_on = impact_on
        self.total_bps = base_bps + spread_bps
        
        logger.info(f"CostModel initialized: base={base_bps}bps, spread={spread_bps}bps")
    
    def calculate_costs(self, turnover: float, price: float) -> float:
        """Calculate transaction costs."""
        # Simple cost calculation
        notional = turnover * price
        cost_bps = self.total_bps / 10000  # Convert bps to decimal
        return notional * cost_bps

class PortfolioConstructor:
    """Simplified portfolio constructor with original system parameters."""
    
    def __init__(self, top_k_cap: int = 7, breadth_floor: int = 1, 
                 rebalance_epsilon_bps: float = 40, min_hold_days: int = 3):
        self.top_k_cap = top_k_cap
        self.breadth_floor = breadth_floor
        self.rebalance_epsilon_bps = rebalance_epsilon_bps
        self.min_hold_days = min_hold_days
        
        logger.info(f"PortfolioConstructor initialized: top_k={top_k_cap}, min_hold={min_hold_days}")
    
    def construct_portfolio(self, signals: List[dict], current_positions: Dict[str, Any],
                          portfolio_value: float) -> Dict[str, Any]:
        """Construct portfolio with original parameters."""
        # Sort signals by score
        sorted_signals = sorted(signals, key=lambda x: x.get('score', 0), reverse=True)
        
        # Apply top_k_cap
        selected_signals = sorted_signals[:self.top_k_cap]
        
        # Apply breadth_floor (minimum number of positions)
        if len(selected_signals) < self.breadth_floor:
            # If we don't have enough signals, we might skip rebalancing
            pass
        
        return {
            'selected_signals': selected_signals,
            'num_positions': len(selected_signals),
            'rebalance_needed': len(selected_signals) > 0
        }


