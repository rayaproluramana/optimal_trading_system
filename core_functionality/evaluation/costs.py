"""
Canonical Costs & Capacity Module

Handles:
- Brokerage/fees: parameterized per-side bps
- Spread model: half-spread * notional; symbol-level spreads optional default
- Impact model (square-root): impact_bps = k * sqrt( (|dollar_traded| / ADV) )
- ADV cap: default 10% ADV; if projected > cap, clip trade; log adv_clip
- Skip low-alpha trades: if expected_alpha_bps < cost_bps * (1 + buffer), skip
"""

from typing import Dict, Any, Optional
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


def estimate_costs(
    orders: pd.DataFrame,   # rows: date,symbol,qty,px,notional,adv,spread_bps
    params: Dict[str, float]
) -> pd.Series:            # daily realized cost in bps (negative)
    """
    Estimate costs for given orders.
    
    Args:
        orders: DataFrame with columns [date, symbol, qty, px, notional, adv, spread_bps]
        params: Dict with cost parameters:
            - fee_bps: per-side brokerage fee in bps
            - impact_k: impact model coefficient
            - spread_bps: default spread if not in orders
            - adv_cap_frac: ADV cap as fraction (default 0.1)
            - alpha_buffer: buffer for alpha vs cost comparison (default 1.0)
    
    Returns:
        Series of daily realized costs in bps (negative)
    """
    try:
        logger.info(f"Estimating costs for {len(orders)} orders...")
        
        # Extract parameters with defaults
        fee_bps = params.get('fee_bps', 3.0)
        impact_k = params.get('impact_k', 15.0)
        default_spread_bps = params.get('spread_bps', 5.0)
        adv_cap_frac = params.get('adv_cap_frac', 0.1)
        alpha_buffer = params.get('alpha_buffer', 1.0)
        
        if orders.empty:
            return pd.Series(dtype=float)
        
        # Initialize cost tracking
        orders_with_costs = orders.copy()
        
        # 1. Brokerage/fees: per-side bps
        orders_with_costs['fee_cost_bps'] = fee_bps * 2  # Round trip
        
        # 2. Spread costs: half-spread * notional
        orders_with_costs['spread_cost_bps'] = orders_with_costs.get('spread_bps', default_spread_bps) / 2
        
        # 3. Impact model: k * sqrt(|dollar_traded| / ADV)
        orders_with_costs['adv_frac'] = orders_with_costs['notional'].abs() / orders_with_costs['adv']
        orders_with_costs['impact_cost_bps'] = impact_k * np.sqrt(orders_with_costs['adv_frac'])
        
        # 4. ADV cap: clip trades that exceed cap
        adv_cap_mask = orders_with_costs['adv_frac'] > adv_cap_frac
        if adv_cap_mask.any():
            logger.info(f"ADV cap clipping {adv_cap_mask.sum()} trades")
            orders_with_costs.loc[adv_cap_mask, 'adv_frac'] = adv_cap_frac
            orders_with_costs.loc[adv_cap_mask, 'impact_cost_bps'] = impact_k * np.sqrt(adv_cap_frac)
        
        # 5. Total cost per order
        orders_with_costs['total_cost_bps'] = (
            orders_with_costs['fee_cost_bps'] + 
            orders_with_costs['spread_cost_bps'] + 
            orders_with_costs['impact_cost_bps']
        )
        
        # 6. Skip low-alpha trades (if alpha < cost * buffer)
        if 'expected_alpha_bps' in orders_with_costs.columns:
            skip_mask = orders_with_costs['expected_alpha_bps'] < orders_with_costs['total_cost_bps'] * alpha_buffer
            if skip_mask.any():
                logger.info(f"Skipping {skip_mask.sum()} low-alpha trades")
                orders_with_costs.loc[skip_mask, 'total_cost_bps'] = 0.0
        
        # Aggregate to daily costs
        daily_costs = orders_with_costs.groupby('date')['total_cost_bps'].sum()
        
        # Convert to negative (costs reduce returns)
        daily_costs = -daily_costs / 10000  # Convert bps to decimal
        
        logger.info(f"Cost estimation complete: avg daily cost = {daily_costs.mean()*10000:.1f} bps")
        
        return daily_costs
        
    except Exception as e:
        logger.warning(f"Cost estimation failed: {e}")
        return pd.Series(dtype=float)


def create_orders_from_rebalance(
    weights_prev: pd.DataFrame,
    weights_target: pd.DataFrame,
    price_panel: pd.DataFrame,
    adv_panel: Optional[pd.DataFrame] = None,
    spread_panel: Optional[pd.DataFrame] = None
) -> pd.DataFrame:
    """
    Create orders DataFrame from weight changes.
    
    Args:
        weights_prev: Previous period weights
        weights_target: Target weights
        price_panel: Price data for notional calculation
        adv_panel: ADV data (optional)
        spread_panel: Spread data (optional)
    
    Returns:
        DataFrame with columns [date, symbol, qty, px, notional, adv, spread_bps]
    """
    try:
        logger.info("Creating orders from rebalance...")
        
        # Align data
        common_dates = weights_prev.index.intersection(weights_target.index).intersection(price_panel.index)
        if len(common_dates) < 2:
            return pd.DataFrame(columns=['date', 'symbol', 'qty', 'px', 'notional', 'adv', 'spread_bps'])
        
        weights_prev_aligned = weights_prev.loc[common_dates]
        weights_target_aligned = weights_target.loc[common_dates]
        price_aligned = price_panel.loc[common_dates]
        
        orders_list = []
        
        for date in common_dates:
            w_prev = weights_prev_aligned.loc[date]
            w_target = weights_target_aligned.loc[date]
            prices = price_aligned.loc[date]
            
            # Compute weight changes
            weight_changes = w_target - w_prev
            
            # Only process non-zero changes
            changed_symbols = weight_changes[weight_changes != 0].index
            
            for symbol in changed_symbols:
                weight_change = weight_changes[symbol]
                price = prices[symbol]
                
                if pd.notna(price) and price > 0:
                    # Convert weight change to notional (assuming $1M portfolio)
                    notional = weight_change * 1_000_000
                    qty = notional / price
                    
                    # Get ADV and spread data
                    adv = adv_panel.loc[date, symbol] if adv_panel is not None and symbol in adv_panel.columns else 1_000_000
                    spread_bps = spread_panel.loc[date, symbol] if spread_panel is not None and symbol in spread_panel.columns else 5.0
                    
                    orders_list.append({
                        'date': date,
                        'symbol': symbol,
                        'qty': qty,
                        'px': price,
                        'notional': notional,
                        'adv': adv,
                        'spread_bps': spread_bps
                    })
        
        orders_df = pd.DataFrame(orders_list)
        
        logger.info(f"Created {len(orders_df)} orders from rebalance")
        
        return orders_df
        
    except Exception as e:
        logger.warning(f"Order creation failed: {e}")
        return pd.DataFrame(columns=['date', 'symbol', 'qty', 'px', 'notional', 'adv', 'spread_bps'])


def apply_costs_to_returns(
    returns_gross: pd.Series,
    costs_realized: pd.Series,
    expected_costs: Optional[pd.Series] = None
) -> Dict[str, pd.Series]:
    """
    Apply costs to gross returns and compute cost metrics.
    
    Args:
        returns_gross: Gross returns before costs
        costs_realized: Realized costs (negative)
        expected_costs: Expected costs at decision time (optional)
    
    Returns:
        Dict with net returns and cost metrics
    """
    try:
        # Align data
        common_dates = returns_gross.index.intersection(costs_realized.index)
        
        returns_gross_aligned = returns_gross.loc[common_dates]
        costs_aligned = costs_realized.loc[common_dates]
        
        # Compute net returns
        returns_net = returns_gross_aligned + costs_aligned
        
        # Compute cost metrics
        cost_metrics = {
            'avg_daily_cost_bps': float(costs_aligned.mean() * 10000),
            'max_daily_cost_bps': float(costs_aligned.min() * 10000),  # Most negative
            'total_cost_bps': float(costs_aligned.sum() * 10000)
        }
        
        # Compare expected vs realized if available
        if expected_costs is not None:
            expected_aligned = expected_costs.loc[common_dates]
            cost_gap = expected_aligned - costs_aligned
            cost_metrics['cost_gap_bps'] = float(cost_gap.mean() * 10000)
            cost_metrics['cost_gap_std_bps'] = float(cost_gap.std() * 10000)
        
        logger.info(f"Applied costs: avg={cost_metrics['avg_daily_cost_bps']:.1f} bps, "
                   f"total={cost_metrics['total_cost_bps']:.1f} bps")
        
        return {
            'returns_net': returns_net,
            'cost_metrics': cost_metrics
        }
        
    except Exception as e:
        logger.warning(f"Cost application failed: {e}")
        return {
            'returns_net': returns_gross,
            'cost_metrics': {}
        }

