#!/usr/bin/env python3
"""
Microstructure State - Spread/vol/liquidity states for cost and timing optimization
Derives per-day microstructure states to improve EV and execution.
"""

import argparse
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class MicrostructureState:
    """Microstructure state configuration"""
    BENIGN: str = "BENIGN"
    NORMAL: str = "NORMAL"
    STRESSED: str = "STRESSED"

class MicrostructureStateDetector:
    """Microstructure state detection and cost modeling"""
    
    def __init__(self):
        self.states = MicrostructureState()
        self.thresholds = {
            'spread_pctl_benign': 0.33,  # Bottom 33% = BENIGN
            'spread_pctl_stressed': 0.67,  # Top 33% = STRESSED
            'vol_pctl_benign': 0.33,
            'vol_pctl_stressed': 0.67,
            'adv_pctl_benign': 0.67,  # High ADV = BENIGN
            'adv_pctl_stressed': 0.33   # Low ADV = STRESSED
        }
        
        # State-dependent cost parameters
        self.cost_params = {
            self.states.BENIGN: {'cost_bps': 4.0, 'impact_k': 0.05},
            self.states.NORMAL: {'cost_bps': 6.0, 'impact_k': 0.10},
            self.states.STRESSED: {'cost_bps': 8.0, 'impact_k': 0.15}
        }
    
    def load_tca_data(self, tca_path: str) -> Optional[pd.DataFrame]:
        """Load TCA data"""
        try:
            if Path(tca_path).exists():
                df = pd.read_csv(tca_path, parse_dates=['date'])
                logger.info(f"Loaded TCA data: {len(df)} rows")
                return df
            else:
                logger.warning(f"TCA data not found: {tca_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load TCA data: {e}")
            return None
    
    def load_spread_data(self, spread_path: str) -> Optional[pd.DataFrame]:
        """Load spread data"""
        try:
            if Path(spread_path).exists():
                df = pd.read_csv(spread_path, parse_dates=['date'])
                logger.info(f"Loaded spread data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Spread data not found: {spread_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load spread data: {e}")
            return None
    
    def load_adv_data(self, adv_path: str) -> Optional[pd.DataFrame]:
        """Load ADV data"""
        try:
            if Path(adv_path).exists():
                df = pd.read_csv(adv_path)
                logger.info(f"Loaded ADV data: {len(df)} rows")
                return df
            else:
                logger.warning(f"ADV data not found: {adv_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load ADV data: {e}")
            return None
    
    def load_index_vol_data(self, vol_path: str) -> Optional[pd.DataFrame]:
        """Load index volatility data"""
        try:
            if Path(vol_path).exists():
                df = pd.read_csv(vol_path, parse_dates=['date'])
                
                # Compute realized volatility if not present
                if 'rv' not in df.columns and 'ret_index' in df.columns:
                    df['rv'] = df['ret_index'].rolling(20).std() * np.sqrt(252)
                    logger.info("Computed realized volatility from returns")
                
                logger.info(f"Loaded index vol data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Index vol data not found: {vol_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load index vol data: {e}")
            return None
    
    def compute_daily_metrics(self, 
                             tca_data: Optional[pd.DataFrame],
                             spread_data: Optional[pd.DataFrame],
                             adv_data: Optional[pd.DataFrame],
                             vol_data: Optional[pd.DataFrame]) -> pd.DataFrame:
        """Compute daily microstructure metrics"""
        
        # Start with date range
        dates = []
        
        # Collect dates from available data
        if tca_data is not None:
            dates.extend(tca_data['date'].dt.date.tolist())
        if spread_data is not None:
            dates.extend(spread_data['date'].dt.date.tolist())
        if vol_data is not None:
            dates.extend(vol_data['date'].dt.date.tolist())
        
        if not dates:
            logger.warning("No data available for microstructure state detection")
            return pd.DataFrame()
        
        # Create date range
        unique_dates = sorted(set(dates))
        daily_metrics = pd.DataFrame({'date': unique_dates})
        
        # Compute spread metrics
        if spread_data is not None:
            spread_daily = spread_data.groupby(spread_data['date'].dt.date)['spread_bps'].agg(['mean', 'median']).reset_index()
            spread_daily.columns = ['date', 'spread_mean', 'spread_median']
            daily_metrics = daily_metrics.merge(spread_daily, on='date', how='left')
        else:
            daily_metrics['spread_mean'] = np.nan
            daily_metrics['spread_median'] = np.nan
        
        # Compute volatility metrics
        if vol_data is not None:
            vol_daily = vol_data.groupby(vol_data['date'].dt.date)['rv'].agg(['mean', 'median']).reset_index()
            vol_daily.columns = ['date', 'vol_mean', 'vol_median']
            daily_metrics = daily_metrics.merge(vol_daily, on='date', how='left')
        else:
            daily_metrics['vol_mean'] = np.nan
            daily_metrics['vol_median'] = np.nan
        
        # Compute ADV scarcity metrics (inverse of ADV)
        if adv_data is not None and tca_data is not None:
            # Get symbols traded each day
            traded_symbols = tca_data.groupby(tca_data['date'].dt.date)['symbol'].unique().reset_index()
            traded_symbols.columns = ['date', 'symbols']
            
            adv_scarcity = []
            for _, row in traded_symbols.iterrows():
                date = row['date']
                symbols = row['symbols']
                
                # Get ADV for traded symbols
                symbol_adv = adv_data[adv_data['symbol'].isin(symbols)]['adv_value']
                if len(symbol_adv) > 0:
                    # ADV scarcity = 1 / (median ADV / 1e6) - higher values = more scarce
                    scarcity = 1.0 / (symbol_adv.median() / 1e6)
                else:
                    scarcity = np.nan
                
                adv_scarcity.append({'date': date, 'adv_scarcity': scarcity})
            
            adv_df = pd.DataFrame(adv_scarcity)
            daily_metrics = daily_metrics.merge(adv_df, on='date', how='left')
        else:
            daily_metrics['adv_scarcity'] = np.nan
        
        # Fill missing values with median
        for col in ['spread_mean', 'spread_median', 'vol_mean', 'vol_median', 'adv_scarcity']:
            if col in daily_metrics.columns:
                daily_metrics[col] = daily_metrics[col].fillna(daily_metrics[col].median())
        
        return daily_metrics
    
    def compute_percentiles(self, daily_metrics: pd.DataFrame) -> pd.DataFrame:
        """Compute percentiles for state classification"""
        
        if len(daily_metrics) == 0:
            return daily_metrics
        
        # Compute percentiles
        daily_metrics['spread_pctl'] = daily_metrics['spread_median'].rank(pct=True)
        daily_metrics['vol_pctl'] = daily_metrics['vol_median'].rank(pct=True)
        daily_metrics['adv_pctl'] = daily_metrics['adv_scarcity'].rank(pct=True)
        
        return daily_metrics
    
    def classify_state(self, daily_metrics: pd.DataFrame) -> pd.DataFrame:
        """Classify microstructure state based on percentiles"""
        
        if len(daily_metrics) == 0:
            return daily_metrics
        
        def get_state(row):
            spread_pctl = row['spread_pctl']
            vol_pctl = row['vol_pctl']
            adv_pctl = row['adv_pctl']
            
            # Count how many metrics suggest each state
            benign_score = 0
            stressed_score = 0
            
            # Spread: low = benign, high = stressed
            if spread_pctl <= self.thresholds['spread_pctl_benign']:
                benign_score += 1
            elif spread_pctl >= self.thresholds['spread_pctl_stressed']:
                stressed_score += 1
            
            # Vol: low = benign, high = stressed
            if vol_pctl <= self.thresholds['vol_pctl_benign']:
                benign_score += 1
            elif vol_pctl >= self.thresholds['vol_pctl_stressed']:
                stressed_score += 1
            
            # ADV: high = benign, low = stressed
            if adv_pctl >= self.thresholds['adv_pctl_benign']:
                benign_score += 1
            elif adv_pctl <= self.thresholds['adv_pctl_stressed']:
                stressed_score += 1
            
            # Classify based on majority
            if benign_score >= 2:
                return self.states.BENIGN
            elif stressed_score >= 2:
                return self.states.STRESSED
            else:
                return self.states.NORMAL
        
        daily_metrics['state'] = daily_metrics.apply(get_state, axis=1)
        
        return daily_metrics
    
    def state_cost_bps(self, state: str) -> float:
        """Get cost in basis points for given state"""
        return self.cost_params.get(state, self.cost_params[self.states.NORMAL])['cost_bps']
    
    def state_impact_k(self, state: str) -> float:
        """Get impact coefficient for given state"""
        return self.cost_params.get(state, self.cost_params[self.states.NORMAL])['impact_k']
    
    def run_microstructure_detection(self,
                                   tca_path: Optional[str] = None,
                                   spread_path: Optional[str] = None,
                                   adv_path: Optional[str] = None,
                                   vol_path: Optional[str] = None,
                                   outdir: str = 'outputs/micro') -> pd.DataFrame:
        """Run complete microstructure state detection"""
        
        logger.info("Starting microstructure state detection...")
        
        # Load data
        tca_data = self.load_tca_data(tca_path) if tca_path else None
        spread_data = self.load_spread_data(spread_path) if spread_path else None
        adv_data = self.load_adv_data(adv_path) if adv_path else None
        vol_data = self.load_index_vol_data(vol_path) if vol_path else None
        
        # Compute daily metrics
        daily_metrics = self.compute_daily_metrics(tca_data, spread_data, adv_data, vol_data)
        
        if len(daily_metrics) == 0:
            logger.warning("No daily metrics computed")
            return pd.DataFrame()
        
        # Compute percentiles
        daily_metrics = self.compute_percentiles(daily_metrics)
        
        # Classify states
        daily_metrics = self.classify_state(daily_metrics)
        
        # Write output
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Select output columns
        output_df = daily_metrics[['date', 'state', 'spread_pctl', 'vol_pctl', 'adv_pctl']].copy()
        output_df.to_csv(outdir_path / 'MICRO_STATE.csv', index=False)
        
        # Log summary
        state_counts = output_df['state'].value_counts()
        logger.info(f"Microstructure state detection completed:")
        logger.info(f"  BENIGN: {state_counts.get(self.states.BENIGN, 0)} days")
        logger.info(f"  NORMAL: {state_counts.get(self.states.NORMAL, 0)} days")
        logger.info(f"  STRESSED: {state_counts.get(self.states.STRESSED, 0)} days")
        
        return output_df

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Microstructure State Detection')
    parser.add_argument('--tca_csv', help='Path to TCA CSV')
    parser.add_argument('--spread_csv', help='Path to spread CSV')
    parser.add_argument('--adv_csv', help='Path to ADV CSV')
    parser.add_argument('--vol_csv', help='Path to index vol CSV')
    parser.add_argument('--outdir', default='outputs/micro', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize detector
        detector = MicrostructureStateDetector()
        
        # Run microstructure detection
        result = detector.run_microstructure_detection(
            args.tca_csv,
            args.spread_csv,
            args.adv_csv,
            args.vol_csv,
            args.outdir
        )
        
        logger.info("Microstructure state detection completed successfully")
        
    except Exception as e:
        logger.error(f"Microstructure state detection failed: {e}")
        raise

if __name__ == '__main__':
    main()




