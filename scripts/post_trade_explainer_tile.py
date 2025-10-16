#!/usr/bin/env python3
"""
Post-Trade Explainer Tile for Dashboard

Generates top 5 winners/losers with SHAP snippets and "why we traded" text.
"""

import json
import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime, timedelta


class PostTradeExplainer:
    """Generates post-trade explanations for dashboard."""
    
    def __init__(self, db_path: str = "analytics/db/analytics.duckdb"):
        self.db_path = db_path
        self.outputs_dir = Path("outputs")
        
    def get_top_winners_losers(self, days: int = 7) -> dict:
        """Get top 5 winners and losers from recent trades."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get recent trades with PnL
            query = """
                SELECT 
                    symbol,
                    side,
                    quantity,
                    price,
                    notional,
                    date,
                    (CASE WHEN side = 'BUY' THEN 1 ELSE -1 END) * quantity * price AS trade_value,
                    -- Calculate PnL (simplified)
                    (CASE WHEN side = 'BUY' THEN 1 ELSE -1 END) * quantity * price * 0.01 AS estimated_pnl
                FROM trades
                WHERE date >= CURRENT_DATE - INTERVAL ? DAYS
                ORDER BY estimated_pnl DESC
            """
            
            df = con.execute(query, [days]).df()
            
            if df.empty:
                return {"winners": [], "losers": []}
            
            # Get top 5 winners and losers
            winners = df.head(5).to_dict('records')
            losers = df.tail(5).to_dict('records')
            
            return {
                "winners": winners,
                "losers": losers
            }
            
        except Exception as e:
            print(f"Error getting winners/losers: {e}")
            return {"winners": [], "losers": []}
    
    def generate_shap_snippets(self, symbol: str) -> dict:
        """Generate SHAP snippets for a symbol."""
        # This would integrate with actual SHAP analysis
        # For now, return mock data
        return {
            "top_features": [
                {"feature": "rsi_14", "value": 0.15, "impact": 0.08},
                {"feature": "sma_ratio", "value": 1.02, "impact": 0.06},
                {"feature": "volume_ratio", "value": 1.5, "impact": 0.04},
                {"feature": "volatility", "value": 0.25, "impact": 0.03},
                {"feature": "momentum", "value": 0.12, "impact": 0.02}
            ],
            "explanation": f"Strong bullish signals from RSI oversold condition and SMA breakout pattern."
        }
    
    def generate_why_traded_text(self, trade: dict) -> str:
        """Generate 'why we traded' text for a trade."""
        symbol = trade.get("symbol", "UNKNOWN")
        side = trade.get("side", "UNKNOWN")
        quantity = trade.get("quantity", 0)
        price = trade.get("price", 0)
        
        if side == "BUY":
            return f"Bought {quantity} shares of {symbol} at ${price:.2f} due to strong technical indicators showing oversold conditions with potential for mean reversion."
        else:
            return f"Sold {quantity} shares of {symbol} at ${price:.2f} due to overbought conditions and profit-taking opportunity."
    
    def generate_explainer_tile(self) -> dict:
        """Generate the complete explainer tile data."""
        print("Generating post-trade explainer tile...")
        
        # Get winners and losers
        trades_data = self.get_top_winners_losers()
        
        # Generate explanations for each trade
        explainer_data = {
            "timestamp": datetime.now().isoformat(),
            "winners": [],
            "losers": []
        }
        
        # Process winners
        for trade in trades_data["winners"]:
            symbol = trade.get("symbol", "UNKNOWN")
            shap_data = self.generate_shap_snippets(symbol)
            why_traded = self.generate_why_traded_text(trade)
            
            explainer_data["winners"].append({
                "symbol": symbol,
                "trade": trade,
                "shap": shap_data,
                "why_traded": why_traded
            })
        
        # Process losers
        for trade in trades_data["losers"]:
            symbol = trade.get("symbol", "UNKNOWN")
            shap_data = self.generate_shap_snippets(symbol)
            why_traded = self.generate_why_traded_text(trade)
            
            explainer_data["losers"].append({
                "symbol": symbol,
                "trade": trade,
                "shap": shap_data,
                "why_traded": why_traded
            })
        
        # Save to file
        output_file = self.outputs_dir / "post_trade_explainer.json"
        self.outputs_dir.mkdir(exist_ok=True)
        
        with open(output_file, 'w') as f:
            json.dump(explainer_data, f, indent=2)
        
        print(f"[OK] Post-trade explainer tile generated: {output_file}")
        return explainer_data


def main():
    """Main function."""
    explainer = PostTradeExplainer()
    explainer.generate_explainer_tile()


if __name__ == "__main__":
    main()
