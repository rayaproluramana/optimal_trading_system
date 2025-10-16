"""
Trade Logging Module
====================

Tracks individual trades for real win rate calculation.
"""

from __future__ import annotations
import pandas as pd
import numpy as np
from typing import List, Dict, Any


class TradeLogger:
    """Logs individual trades for win rate calculation."""

    def __init__(self):
        self.trades: List[Dict[str, Any]] = []
        self.active_trades: Dict[str, Dict[str, Any]] = {}

    def log_entry(
        self, symbol: str, entry_dt: pd.Timestamp, entry_px: float, risk_atr: float, weight: float
    ):
        """Log a trade entry."""
        trade_id = f"{symbol}_{entry_dt.strftime('%Y%m%d')}"

        self.active_trades[trade_id] = {
            "symbol": symbol,
            "entry_dt": entry_dt,
            "entry_px": entry_px,
            "risk_atr": risk_atr,
            "weight": weight,
            "status": "active",
        }

    def log_exit(self, symbol: str, exit_dt: pd.Timestamp, exit_px: float):
        """Log a trade exit."""
        # Find active trade for this symbol
        active_trade = None
        trade_id = None

        for tid, trade in self.active_trades.items():
            if trade["symbol"] == symbol and trade["status"] == "active":
                active_trade = trade
                trade_id = tid
                break

        if active_trade is None:
            return  # No active trade found

        # Calculate trade metrics
        ret = (exit_px / active_trade["entry_px"]) - 1.0
        R = ret / (active_trade["risk_atr"] / active_trade["entry_px"])

        # Complete the trade
        completed_trade = active_trade.copy()
        completed_trade.update(
            {"exit_dt": exit_dt, "exit_px": exit_px, "ret": ret, "R": R, "status": "completed"}
        )

        self.trades.append(completed_trade)
        del self.active_trades[trade_id]

    def get_trade_summary(self) -> Dict[str, Any]:
        """Get summary statistics of completed trades."""
        if not self.trades:
            return {
                "total_trades": 0,
                "win_rate": 0.0,
                "avg_R": 0.0,
                "avg_return": 0.0,
                "max_return": 0.0,
                "min_return": 0.0,
            }

        trade_df = pd.DataFrame(self.trades)

        return {
            "total_trades": len(trade_df),
            "win_rate": (trade_df["ret"] > 0).mean(),
            "avg_R": trade_df["R"].mean(),
            "avg_return": trade_df["ret"].mean(),
            "max_return": trade_df["ret"].max(),
            "min_return": trade_df["ret"].min(),
            "avg_winner_R": trade_df[trade_df["ret"] > 0]["R"].mean()
            if (trade_df["ret"] > 0).any()
            else 0.0,
            "avg_loser_R": trade_df[trade_df["ret"] <= 0]["R"].mean()
            if (trade_df["ret"] <= 0).any()
            else 0.0,
        }

    def get_trades_df(self) -> pd.DataFrame:
        """Get all completed trades as DataFrame."""
        return pd.DataFrame(self.trades) if self.trades else pd.DataFrame()

    def clear(self):
        """Clear all trades."""
        self.trades.clear()
        self.active_trades.clear()
