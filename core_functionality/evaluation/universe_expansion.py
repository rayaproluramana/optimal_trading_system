"""
Universe Expansion Framework
===========================

Implements broader NSE coverage with liquidity gates and capacity tracking.
Includes ADV caps, price filters, and IPO age requirements.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional, Set
from datetime import datetime, timedelta
import yfinance as yf

logger = logging.getLogger(__name__)

class UniverseExpansion:
    """Framework for expanding universe with liquidity gates."""
    
    def __init__(self, base_universe: str = "nifty_50"):
        """
        Initialize universe expansion.
        
        Args:
            base_universe: Base universe to expand from
        """
        self.base_universe = base_universe
        self.expanded_universe = set()
        self.liquidity_metrics = {}
        self.capacity_tracking = {}
        
    def expand_universe(self, 
                       target_size: int = 500,
                       min_adv_crores: float = 10.0,
                       min_price: float = 50.0,
                       min_days_since_ipo: int = 365,
                       max_atr_pct: float = 0.15) -> Set[str]:
        """
        Expand universe with liquidity gates.
        
        Args:
            target_size: Target number of symbols
            min_adv_crores: Minimum ADV in crores
            min_price: Minimum stock price in INR
            min_days_since_ipo: Minimum days since IPO
            max_atr_pct: Maximum ATR percentage
            
        Returns:
            Set of expanded universe symbols
        """
        logger.info(f"Expanding universe from {self.base_universe} to ~{target_size} symbols")
        
        # Start with base universe
        base_symbols = self._get_base_universe_symbols()
        self.expanded_universe.update(base_symbols)
        
        # Get candidate symbols for expansion
        candidate_symbols = self._get_candidate_symbols()
        
        # Apply liquidity gates
        filtered_symbols = self._apply_liquidity_gates(
            candidate_symbols,
            min_adv_crores=min_adv_crores,
            min_price=min_price,
            min_days_since_ipo=min_days_since_ipo,
            max_atr_pct=max_atr_pct
        )
        
        # Add filtered symbols to universe
        self.expanded_universe.update(filtered_symbols)
        
        # Ensure we don't exceed target size
        if len(self.expanded_universe) > target_size:
            # Rank by liquidity and keep top N
            ranked_symbols = self._rank_by_liquidity(list(self.expanded_universe))
            self.expanded_universe = set(ranked_symbols[:target_size])
        
        logger.info(f"Expanded universe: {len(self.expanded_universe)} symbols")
        
        return self.expanded_universe
    
    def _get_base_universe_symbols(self) -> List[str]:
        """Get symbols from base universe."""
        try:
            # NIFTY 50 symbols
            nifty_50_symbols = [
                'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'HINDUNILVR.NS',
                'ICICIBANK.NS', 'KOTAKBANK.NS', 'HDFC.NS', 'ITC.NS', 'BHARTIARTL.NS',
                'SBIN.NS', 'BAJFINANCE.NS', 'LICI.NS', 'LT.NS', 'AXISBANK.NS',
                'MARUTI.NS', 'SUNPHARMA.NS', 'TITAN.NS', 'ULTRACEMCO.NS', 'NESTLEIND.NS',
                'ASIANPAINT.NS', 'M&M.NS', 'POWERGRID.NS', 'NTPC.NS', 'TECHM.NS',
                'WIPRO.NS', 'ONGC.NS', 'COALINDIA.NS', 'JSWSTEEL.NS', 'TATAMOTORS.NS',
                'BAJAJFINSV.NS', 'GRASIM.NS', 'BRITANNIA.NS', 'TATASTEEL.NS', 'HCLTECH.NS',
                'INDUSINDBK.NS', 'DRREDDY.NS', 'EICHERMOT.NS', 'CIPLA.NS', 'APOLLOHOSP.NS',
                'ADANIGREEN.NS', 'ADANIPORTS.NS', 'ADANIENT.NS', 'ADANITRANS.NS', 'ADANIPOWER.NS',
                'BAJAJHLDNG.NS', 'BPCL.NS', 'HEROMOTOCO.NS', 'DIVISLAB.NS', 'SBILIFE.NS'
            ]
            
            return nifty_50_symbols
            
        except Exception as e:
            logger.error(f"Failed to get base universe symbols: {e}")
            return []
    
    def _get_candidate_symbols(self) -> List[str]:
        """Get candidate symbols for expansion."""
        try:
            # In production, this would fetch from NSE API or database
            # For now, return a mock list of NSE symbols
            
            candidate_symbols = [
                # NIFTY 100 additional symbols
                'ADANIGREEN.NS', 'ADANIPORTS.NS', 'ADANIENT.NS', 'ADANITRANS.NS', 'ADANIPOWER.NS',
                'BAJAJHLDNG.NS', 'BPCL.NS', 'HEROMOTOCO.NS', 'DIVISLAB.NS', 'SBILIFE.NS',
                'GODREJCP.NS', 'HINDALCO.NS', 'VEDL.NS', 'JINDALSTEL.NS', 'TATACONSUM.NS',
                'PIDILITIND.NS', 'DABUR.NS', 'MARICO.NS', 'COLPAL.NS', 'PGHH.NS',
                'MCDOWELL-N.NS', 'UBL.NS', 'RADICO.NS', 'GODREJPROP.NS', 'DLF.NS',
                'SUNTV.NS', 'ZEE.NS', 'NETWORK18.NS', 'TV18BRDCST.NS', 'BALRAMCHIN.NS',
                'CHAMBLFERT.NS', 'COROMANDEL.NS', 'RALLIS.NS', 'UPL.NS', 'DEEPAKFERT.NS',
                'PIIND.NS', 'ASTRAL.NS', 'KANSAINER.NS', 'BERGEPAINT.NS', 'AKZOINDIA.NS',
                'SHREECEM.NS', 'RAMCOCEM.NS', 'HEIDELBERG.NS', 'ORIENTCEM.NS', 'PRISM.NS',
                'AMBUJACEM.NS', 'JKCEMENT.NS', 'STARCEMENT.NS', 'BIRLACORPN.NS', 'CENTURYPLY.NS',
                'GREENPLY.NS', 'GREENLAM.NS', 'SURYODAY.NS', 'HOMEFIRST.NS', 'AFFLE.NS',
                'NAZARA.NS', 'ZOMATO.NS', 'PAYTM.NS', 'POLICYBZR.NS', 'CARTRADE.NS',
                'DELTACORP.NS', 'SUNTV.NS', 'ZEE.NS', 'NETWORK18.NS', 'TV18BRDCST.NS',
                'BALRAMCHIN.NS', 'CHAMBLFERT.NS', 'COROMANDEL.NS', 'RALLIS.NS', 'UPL.NS',
                'DEEPAKFERT.NS', 'PIIND.NS', 'ASTRAL.NS', 'KANSAINER.NS', 'BERGEPAINT.NS',
                'AKZOINDIA.NS', 'SHREECEM.NS', 'RAMCOCEM.NS', 'HEIDELBERG.NS', 'ORIENTCEM.NS',
                'PRISM.NS', 'AMBUJACEM.NS', 'JKCEMENT.NS', 'STARCEMENT.NS', 'BIRLACORPN.NS',
                'CENTURYPLY.NS', 'GREENPLY.NS', 'GREENLAM.NS', 'SURYODAY.NS', 'HOMEFIRST.NS',
                'AFFLE.NS', 'NAZARA.NS', 'ZOMATO.NS', 'PAYTM.NS', 'POLICYBZR.NS', 'CARTRADE.NS'
            ]
            
            return candidate_symbols
            
        except Exception as e:
            logger.error(f"Failed to get candidate symbols: {e}")
            return []
    
    def _apply_liquidity_gates(self, 
                               symbols: List[str],
                               min_adv_crores: float = 10.0,
                               min_price: float = 50.0,
                               min_days_since_ipo: int = 365,
                               max_atr_pct: float = 0.15) -> List[str]:
        """Apply liquidity gates to filter symbols."""
        logger.info(f"Applying liquidity gates to {len(symbols)} symbols")
        
        filtered_symbols = []
        
        for symbol in symbols:
            try:
                # Get liquidity metrics
                liquidity_metrics = self._get_liquidity_metrics(symbol)
                
                if not liquidity_metrics:
                    continue
                
                # Apply gates
                if (liquidity_metrics['adv_crores'] >= min_adv_crores and
                    liquidity_metrics['price'] >= min_price and
                    liquidity_metrics['days_since_ipo'] >= min_days_since_ipo and
                    liquidity_metrics['atr_pct'] <= max_atr_pct):
                    
                    filtered_symbols.append(symbol)
                    self.liquidity_metrics[symbol] = liquidity_metrics
                
            except Exception as e:
                logger.warning(f"Failed to process {symbol}: {e}")
                continue
        
        logger.info(f"Liquidity gates: {len(filtered_symbols)}/{len(symbols)} symbols passed")
        
        return filtered_symbols
    
    def _get_liquidity_metrics(self, symbol: str) -> Optional[Dict]:
        """Get liquidity metrics for a symbol."""
        try:
            # In production, this would fetch real data
            # For now, generate mock metrics
            
            # Mock ADV calculation (in crores)
            adv_crores = np.random.uniform(5, 100)
            
            # Mock price
            price = np.random.uniform(20, 2000)
            
            # Mock days since IPO
            days_since_ipo = np.random.randint(365, 5000)
            
            # Mock ATR percentage
            atr_pct = np.random.uniform(0.02, 0.20)
            
            # Mock volume
            volume = np.random.uniform(100000, 10000000)
            
            return {
                'adv_crores': adv_crores,
                'price': price,
                'days_since_ipo': days_since_ipo,
                'atr_pct': atr_pct,
                'volume': volume,
                'liquidity_score': self._calculate_liquidity_score(adv_crores, price, atr_pct)
            }
            
        except Exception as e:
            logger.warning(f"Failed to get liquidity metrics for {symbol}: {e}")
            return None
    
    def _calculate_liquidity_score(self, adv_crores: float, price: float, atr_pct: float) -> float:
        """Calculate composite liquidity score."""
        try:
            # Higher ADV = better liquidity
            adv_score = min(1.0, adv_crores / 50.0)
            
            # Higher price = better liquidity (generally)
            price_score = min(1.0, price / 500.0)
            
            # Lower ATR = better liquidity (less volatile)
            atr_score = max(0.0, 1.0 - atr_pct / 0.15)
            
            # Composite score
            liquidity_score = 0.5 * adv_score + 0.3 * price_score + 0.2 * atr_score
            
            return liquidity_score
            
        except Exception as e:
            logger.error(f"Liquidity score calculation failed: {e}")
            return 0.0
    
    def _rank_by_liquidity(self, symbols: List[str]) -> List[str]:
        """Rank symbols by liquidity score."""
        try:
            # Get liquidity scores
            symbol_scores = []
            for symbol in symbols:
                if symbol in self.liquidity_metrics:
                    score = self.liquidity_metrics[symbol]['liquidity_score']
                    symbol_scores.append((symbol, score))
            
            # Sort by score (descending)
            symbol_scores.sort(key=lambda x: x[1], reverse=True)
            
            return [symbol for symbol, _ in symbol_scores]
            
        except Exception as e:
            logger.error(f"Liquidity ranking failed: {e}")
            return symbols
    
    def track_capacity(self, 
                      portfolio_weights: Dict[str, float],
                      target_adv_pct: float = 0.05) -> Dict[str, float]:
        """
        Track capacity usage and estimate slippage.
        
        Args:
            portfolio_weights: Portfolio weights by symbol
            target_adv_pct: Target percentage of ADV
            
        Returns:
            Dictionary with capacity metrics
        """
        logger.info("Tracking capacity usage...")
        
        capacity_metrics = {}
        
        for symbol, weight in portfolio_weights.items():
            if symbol not in self.liquidity_metrics:
                continue
                
            try:
                # Get liquidity metrics
                metrics = self.liquidity_metrics[symbol]
                adv_crores = metrics['adv_crores']
                
                # Calculate capacity usage
                portfolio_value_crores = weight * 1000  # Assume 1000 crores portfolio
                adv_usage_pct = portfolio_value_crores / adv_crores
                
                # Estimate slippage
                slippage_bps = self._estimate_slippage(adv_usage_pct, metrics['atr_pct'])
                
                capacity_metrics[symbol] = {
                    'weight': weight,
                    'adv_usage_pct': adv_usage_pct,
                    'estimated_slippage_bps': slippage_bps,
                    'capacity_constraint': adv_usage_pct > target_adv_pct
                }
                
            except Exception as e:
                logger.warning(f"Failed to track capacity for {symbol}: {e}")
                continue
        
        # Store capacity tracking
        self.capacity_tracking = capacity_metrics
        
        logger.info(f"Capacity tracking: {len(capacity_metrics)} symbols processed")
        
        return capacity_metrics
    
    def _estimate_slippage(self, adv_usage_pct: float, atr_pct: float) -> float:
        """Estimate slippage based on ADV usage and volatility."""
        try:
            # Base slippage from ADV usage (square root impact model)
            base_slippage = 0.5 * np.sqrt(adv_usage_pct)
            
            # Additional slippage from volatility
            vol_slippage = 0.1 * atr_pct
            
            # Total slippage in basis points
            total_slippage = (base_slippage + vol_slippage) * 100
            
            return min(total_slippage, 50.0)  # Cap at 50 bps
            
        except Exception as e:
            logger.error(f"Slippage estimation failed: {e}")
            return 10.0  # Default slippage
    
    def generate_capacity_report(self) -> Dict:
        """Generate comprehensive capacity report."""
        try:
            if not self.capacity_tracking:
                return {}
            
            # Overall capacity metrics
            total_symbols = len(self.capacity_tracking)
            constrained_symbols = sum(1 for metrics in self.capacity_tracking.values() 
                                   if metrics['capacity_constraint'])
            
            avg_slippage = np.mean([metrics['estimated_slippage_bps'] 
                                  for metrics in self.capacity_tracking.values()])
            
            max_slippage = max([metrics['estimated_slippage_bps'] 
                              for metrics in self.capacity_tracking.values()])
            
            # Capacity distribution
            capacity_distribution = {
                'low_capacity': sum(1 for metrics in self.capacity_tracking.values() 
                                  if metrics['adv_usage_pct'] < 0.01),
                'medium_capacity': sum(1 for metrics in self.capacity_tracking.values() 
                                    if 0.01 <= metrics['adv_usage_pct'] < 0.05),
                'high_capacity': sum(1 for metrics in self.capacity_tracking.values() 
                                   if metrics['adv_usage_pct'] >= 0.05)
            }
            
            # Top capacity constraints
            top_constraints = sorted(
                [(symbol, metrics['adv_usage_pct']) 
                 for symbol, metrics in self.capacity_tracking.items()],
                key=lambda x: x[1], reverse=True
            )[:10]
            
            report = {
                'total_symbols': total_symbols,
                'constrained_symbols': constrained_symbols,
                'constraint_rate': constrained_symbols / total_symbols if total_symbols > 0 else 0,
                'avg_slippage_bps': avg_slippage,
                'max_slippage_bps': max_slippage,
                'capacity_distribution': capacity_distribution,
                'top_constraints': top_constraints,
                'recommendations': self._generate_capacity_recommendations()
            }
            
            return report
            
        except Exception as e:
            logger.error(f"Capacity report generation failed: {e}")
            return {}
    
    def _generate_capacity_recommendations(self) -> List[str]:
        """Generate capacity-related recommendations."""
        recommendations = []
        
        try:
            if not self.capacity_tracking:
                return recommendations
            
            # Check constraint rate
            constraint_rate = sum(1 for metrics in self.capacity_tracking.values() 
                                if metrics['capacity_constraint']) / len(self.capacity_tracking)
            
            if constraint_rate > 0.2:
                recommendations.append("High constraint rate - consider universe expansion")
            
            # Check average slippage
            avg_slippage = np.mean([metrics['estimated_slippage_bps'] 
                                  for metrics in self.capacity_tracking.values()])
            
            if avg_slippage > 20:
                recommendations.append("High estimated slippage - review position sizing")
            
            # Check max slippage
            max_slippage = max([metrics['estimated_slippage_bps'] 
                              for metrics in self.capacity_tracking.values()])
            
            if max_slippage > 50:
                recommendations.append("Very high slippage on some positions - add ADV caps")
            
        except Exception as e:
            logger.error(f"Recommendation generation failed: {e}")
        
        return recommendations

def run_universe_expansion_experiment(base_universe: str = "nifty_50",
                                    target_size: int = 500,
                                    min_adv_crores: float = 10.0,
                                    min_price: float = 50.0) -> Dict:
    """
    Run universe expansion experiment.
    
    Args:
        base_universe: Base universe to expand from
        target_size: Target number of symbols
        min_adv_crores: Minimum ADV in crores
        min_price: Minimum stock price in INR
        
    Returns:
        Dictionary with expansion results
    """
    logger.info("Starting universe expansion experiment...")
    
    # Initialize expansion
    expansion = UniverseExpansion(base_universe)
    
    # Expand universe
    expanded_symbols = expansion.expand_universe(
        target_size=target_size,
        min_adv_crores=min_adv_crores,
        min_price=min_price
    )
    
    # Generate capacity report
    capacity_report = expansion.generate_capacity_report()
    
    logger.info("Universe expansion experiment completed")
    
    return {
        'expanded_symbols': expanded_symbols,
        'liquidity_metrics': expansion.liquidity_metrics,
        'capacity_report': capacity_report,
        'expansion': expansion
    }

if __name__ == "__main__":
    # Example usage
    results = run_universe_expansion_experiment()
    print("Universe expansion experiment completed!")

