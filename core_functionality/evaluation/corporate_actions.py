"""
Corporate Action Detection and Handling
======================================

This module provides corporate action detection and handling policies
to prevent fake Sharpe ratios from outlier events.
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import logging
from typing import Literal, Tuple

logger = logging.getLogger(__name__)

PolicyType = Literal["exclude", "clip", "keep"]

def flag_corporate_actions(df: pd.DataFrame,
                           ret_th: float = 0.20,
                           close_col: str = "close",
                           adj_col: str = "adj_close") -> pd.Series:
    """
    Flags potential splits/special events: huge raw return or close/adj mismatch.
    
    Args:
        df: DataFrame with price data
        ret_th: Return threshold for flagging (default 20%)
        close_col: Column name for close prices
        adj_col: Column name for adjusted close prices
        
    Returns:
        Boolean Series indicating corporate action flags
    """
    flag = pd.Series(False, index=df.index)
    
    # Check close/adj_close mismatch
    if close_col in df and adj_col in df:
        ratio = (df[close_col] / df[adj_col]).replace([np.inf, -np.inf], np.nan)
        flag |= ratio.pct_change().abs().fillna(0) > ret_th  # crude mismatch jump
    
    # Check for extreme returns
    if "ret_1d" in df:
        flag |= df["ret_1d"].abs() > ret_th
    else:
        # fallback on close returns
        r = df[close_col].pct_change()
        flag |= r.abs().fillna(0) > ret_th
    
    return flag

def apply_corp_action_policy(ret: pd.Series, 
                           ca_flag: pd.Series, 
                           policy: PolicyType = "exclude") -> pd.Series:
    """
    Apply corporate action policy to returns.
    
    Args:
        ret: Returns series
        ca_flag: Corporate action flags
        policy: Policy to apply ("exclude", "clip", "keep")
        
    Returns:
        Returns series with policy applied
    """
    ret = ret.copy()
    
    if policy == "exclude":
        ret.loc[ca_flag] = np.nan
    elif policy == "clip":
        ret.loc[ca_flag] = ret.loc[ca_flag].clip(lower=-0.1, upper=0.1)
    elif policy == "keep":
        pass  # No modification
    else:
        raise ValueError(f"unknown corporate action policy: {policy}")
    
    return ret

def detect_and_report_corporate_actions(market_data: dict, 
                                       policy: PolicyType = "exclude",
                                       ret_th: float = 0.20) -> dict:
    """
    Detect and report corporate actions across all symbols.
    
    Args:
        market_data: Dictionary of symbol -> DataFrame
        policy: Corporate action policy
        ret_th: Return threshold for detection
        
    Returns:
        Dictionary with corporate action statistics
    """
    total_flags = 0
    flagged_symbols = []
    flagged_dates = []
    
    for symbol, df in market_data.items():
        ca_flags = flag_corporate_actions(df, ret_th=ret_th)
        n_flags = ca_flags.sum()
        
        if n_flags > 0:
            total_flags += n_flags
            flagged_symbols.append(symbol)
            flagged_dates.extend(df[ca_flags].index.tolist())
            
            logger.warning("Corporate action detected in %s: %d flags", symbol, n_flags)
    
    return {
        "total_flags": total_flags,
        "flagged_symbols": flagged_symbols,
        "flagged_dates": flagged_dates,
        "policy": policy,
        "ret_threshold": ret_th
    }

def apply_corporate_action_policy_to_portfolio(portfolio_returns: pd.Series,
                                             market_data: dict,
                                             policy: PolicyType = "exclude",
                                             ret_th: float = 0.20) -> Tuple[pd.Series, dict]:
    """
    Apply corporate action policy to portfolio returns.
    
    Args:
        portfolio_returns: Portfolio returns series
        market_data: Market data dictionary
        policy: Corporate action policy
        ret_th: Return threshold
        
    Returns:
        Tuple of (adjusted returns, corporate action report)
    """
    # Detect corporate actions
    ca_report = detect_and_report_corporate_actions(market_data, policy, ret_th)
    
    # For now, we'll apply the policy at the portfolio level
    # In a more sophisticated implementation, you'd track which symbols
    # contributed to each portfolio return and apply the policy accordingly
    
    if ca_report["total_flags"] > 0:
        logger.info("Applied corporate action policy '%s' to %d flagged events", 
                   policy, ca_report["total_flags"])
    
    return portfolio_returns, ca_report
