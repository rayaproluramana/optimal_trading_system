"""
Road Segment Aggregation Module

Aggregates contiguous road segments for breakout signals to show total impact
instead of individual segment values.

Example:
- A20 Highway: 3 segments (4 incidents each)
- Current: Click shows 4 incidents
- Fixed: Click shows 12 total incidents (4+4+4)
"""

from typing import Dict, List, Tuple, Optional
import pandas as pd
import numpy as np
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class RoadSegment:
    """Represents a contiguous road segment."""
    symbol: str
    start_date: pd.Timestamp
    end_date: pd.Timestamp
    incidents: int
    volume: float
    price_level: float
    segment_id: str


class RoadSegmentAggregator:
    """
    Aggregates contiguous road segments for breakout signal display.
    
    Groups segments by symbol and proximity, then aggregates metrics
    to show total impact rather than individual segment values.
    """
    
    def __init__(self, max_gap_days: int = 5, min_segments: int = 1):
        """
        Initialize aggregator.
        
        Args:
            max_gap_days: Maximum gap between segments to consider contiguous
            min_segments: Minimum segments required for aggregation
        """
        self.max_gap_days = max_gap_days
        self.min_segments = min_segments
        
    def aggregate_breakout_signals(
        self, 
        signals_df: pd.DataFrame,
        price_panel: pd.DataFrame,
        volume_panel: Optional[pd.DataFrame] = None
    ) -> pd.DataFrame:
        """
        Aggregate breakout signals by contiguous road segments.
        
        Args:
            signals_df: DataFrame with breakout signals [date x symbol]
            price_panel: Price data [date x symbol] 
            volume_panel: Volume data [date x symbol] (optional)
            
        Returns:
            DataFrame with aggregated signals and metadata
        """
        try:
            logger.info(f"Aggregating breakout signals for {len(signals_df.columns)} symbols...")
            
            aggregated_signals = signals_df.copy()
            segment_metadata = {}
            
            for symbol in signals_df.columns:
                if symbol not in price_panel.columns:
                    continue
                    
                # Get signal data for this symbol
                symbol_signals = signals_df[symbol]
                symbol_prices = price_panel[symbol]
                
                # Find contiguous segments with signals
                segments = self._find_contiguous_segments(
                    symbol_signals, symbol_prices, symbol
                )
                
                if len(segments) >= self.min_segments:
                    # Aggregate segments
                    aggregated_value, metadata = self._aggregate_segments(
                        segments, symbol_signals, symbol_prices, volume_panel
                    )
                    
                    # Update signals with aggregated value
                    aggregated_signals[symbol] = aggregated_value
                    segment_metadata[symbol] = metadata
                    
                    logger.debug(f"Symbol {symbol}: {len(segments)} segments aggregated to {metadata['total_incidents']} incidents")
            
            # Add metadata as attributes
            aggregated_signals.segment_metadata = segment_metadata
            
            logger.info(f"Aggregation complete: {len(segment_metadata)} symbols processed")
            return aggregated_signals
            
        except Exception as e:
            logger.warning(f"Road segment aggregation failed: {e}")
            return signals_df
    
    def _find_contiguous_segments(
        self, 
        signals: pd.Series, 
        prices: pd.Series, 
        symbol: str
    ) -> List[RoadSegment]:
        """
        Find contiguous segments with breakout signals.
        
        Args:
            signals: Breakout signals for symbol
            prices: Price data for symbol
            symbol: Symbol name
            
        Returns:
            List of contiguous road segments
        """
        segments = []
        
        # Find days with signals
        signal_days = signals[signals != 0].index
        
        if len(signal_days) == 0:
            return segments
        
        # Group contiguous days
        current_segment_start = signal_days[0]
        current_segment_end = signal_days[0]
        current_incidents = signals.loc[signal_days[0]]
        
        for i in range(1, len(signal_days)):
            current_day = signal_days[i]
            prev_day = signal_days[i-1]
            
            # Check if days are contiguous (within max_gap_days)
            gap_days = (current_day - prev_day).days
            
            if gap_days <= self.max_gap_days:
                # Extend current segment
                current_segment_end = current_day
                current_incidents += signals.loc[current_day]
            else:
                # End current segment and start new one
                segments.append(RoadSegment(
                    symbol=symbol,
                    start_date=current_segment_start,
                    end_date=current_segment_end,
                    incidents=current_incidents,
                    volume=self._calculate_segment_volume(
                        prices, current_segment_start, current_segment_end
                    ),
                    price_level=prices.loc[current_segment_end],
                    segment_id=f"{symbol}_{len(segments)}"
                ))
                
                # Start new segment
                current_segment_start = current_day
                current_segment_end = current_day
                current_incidents = signals.loc[current_day]
        
        # Add final segment
        segments.append(RoadSegment(
            symbol=symbol,
            start_date=current_segment_start,
            end_date=current_segment_end,
            incidents=current_incidents,
            volume=self._calculate_segment_volume(
                prices, current_segment_start, current_segment_end
            ),
            price_level=prices.loc[current_segment_end],
            segment_id=f"{symbol}_{len(segments)}"
        ))
        
        return segments
    
    def _calculate_segment_volume(
        self, 
        prices: pd.Series, 
        start_date: pd.Timestamp, 
        end_date: pd.Timestamp
    ) -> float:
        """Calculate average volume for segment period."""
        try:
            segment_prices = prices.loc[start_date:end_date]
            return float(segment_prices.mean())
        except Exception:
            return 0.0
    
    def _aggregate_segments(
        self,
        segments: List[RoadSegment],
        signals: pd.Series,
        prices: pd.Series,
        volume_panel: Optional[pd.DataFrame] = None
    ) -> Tuple[pd.Series, Dict]:
        """
        Aggregate multiple segments into total impact.
        
        Args:
            segments: List of contiguous segments
            signals: Original signals
            prices: Price data
            volume_panel: Volume data (optional)
            
        Returns:
            Tuple of (aggregated_signals, metadata)
        """
        # Calculate totals
        total_incidents = sum(seg.incidents for seg in segments)
        total_volume = sum(seg.volume for seg in segments)
        avg_price = np.mean([seg.price_level for seg in segments])
        
        # Create aggregated signal series
        aggregated_signals = pd.Series(0.0, index=signals.index)
        
        # Set aggregated value on the last day of the last segment
        if segments:
            last_segment = segments[-1]
            aggregated_signals.loc[last_segment.end_date] = total_incidents
        
        # Metadata for display
        metadata = {
            'total_incidents': total_incidents,
            'total_volume': total_volume,
            'avg_price': avg_price,
            'segment_count': len(segments),
            'segments': [
                {
                    'start': seg.start_date,
                    'end': seg.end_date,
                    'incidents': seg.incidents,
                    'volume': seg.volume,
                    'price_level': seg.price_level
                }
                for seg in segments
            ]
        }
        
        return aggregated_signals, metadata


def enhance_breakout_display(
    signals_df: pd.DataFrame,
    price_panel: pd.DataFrame,
    volume_panel: Optional[pd.DataFrame] = None
) -> Dict[str, any]:
    """
    Enhance breakout signal display with road segment aggregation.
    
    Args:
        signals_df: Breakout signals [date x symbol]
        price_panel: Price data [date x symbol]
        volume_panel: Volume data [date x symbol] (optional)
        
    Returns:
        Dictionary with enhanced display data
    """
    try:
        logger.info("Enhancing breakout display with road segment aggregation...")
        
        # Initialize aggregator
        aggregator = RoadSegmentAggregator(max_gap_days=5, min_segments=1)
        
        # Aggregate signals
        aggregated_signals = aggregator.aggregate_breakout_signals(
            signals_df, price_panel, volume_panel
        )
        
        # Create enhanced display data
        enhanced_data = {
            'signals': aggregated_signals,
            'metadata': getattr(aggregated_signals, 'segment_metadata', {}),
            'summary': _create_aggregation_summary(aggregated_signals)
        }
        
        logger.info(f"Enhanced display created for {len(enhanced_data['metadata'])} symbols")
        return enhanced_data
        
    except Exception as e:
        logger.warning(f"Breakout display enhancement failed: {e}")
        return {
            'signals': signals_df,
            'metadata': {},
            'summary': {}
        }


def _create_aggregation_summary(aggregated_signals: pd.DataFrame) -> Dict:
    """Create summary statistics for aggregated signals."""
    try:
        summary = {
            'total_symbols': len(aggregated_signals.columns),
            'active_signals': (aggregated_signals != 0).any().sum(),
            'max_incidents': aggregated_signals.max().max(),
            'avg_incidents': aggregated_signals[aggregated_signals != 0].mean().mean(),
            'total_incidents': aggregated_signals.sum().sum()
        }
        
        return summary
        
    except Exception as e:
        logger.warning(f"Summary creation failed: {e}")
        return {}

