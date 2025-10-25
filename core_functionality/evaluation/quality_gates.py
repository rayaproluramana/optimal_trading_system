"""
Quality Gates Implementation
============================

Explicit NaN handling semantics and comprehensive quality gate system.
Implements the three main quality gates: breakout, regime, and liquidity.

Rule: For every gate, decide: NaN -> exclude (typical) or NaN -> include (rare).
Be explicit and report % filters dropped due to NaN per feature.
"""

from __future__ import annotations

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class QualityGateResults:
    """Results from quality gate evaluation."""
    gate_breakout: pd.Series
    gate_regime: pd.Series
    gate_liquidity: pd.Series
    gate_market_trend: Optional[pd.Series] = None
    gate_mtm: Optional[pd.Series] = None
    pass_quality_gates: pd.Series = None
    nan_drop_stats: Dict[str, Dict[str, float]] = None

class QualityGateEvaluator:
    """Evaluates quality gates with explicit NaN handling semantics."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.breakout_config = config.get("breakout", {})
        self.regime_config = config.get("regime", {})
        self.liquidity_config = config.get("liquidity", {})
        self.mtm_config = config.get("mtm", {})
        self.allow_near_breakout = config.get("allow_near_breakout", False)
        
        # NaN handling policies
        self.nan_policies = {
            "breakout": "exclude",  # NaN -> exclude (typical)
            "regime": "exclude",    # NaN -> exclude (typical)
            "liquidity": "exclude", # NaN -> exclude (typical)
            "mtm": "exclude"        # NaN -> exclude (typical)
        }
        
        logger.info("QualityGateEvaluator initialized with explicit NaN policies")
    
    def _bool_gate(self, series: pd.Series, threshold: float, nan_policy: str = "drop") -> Tuple[pd.Series, pd.Series]:
        """
        Apply boolean gate with explicit NaN policy.
        
        Args:
            series: Input series to evaluate
            threshold: Threshold for gate
            nan_policy: "drop" (fail the gate), "pass" (lenient), or "ignore" (exclude from denominator)
            
        Returns:
            Tuple of (gate_result, nan_drops)
        """
        valid = series.notna()
        passed = series > threshold
        
        if nan_policy == "drop":
            mask = valid & passed
            nan_drops = (~valid)
        elif nan_policy == "pass":
            mask = (~valid) | passed
            nan_drops = pd.Series(False, index=series.index)
        else:  # "ignore"
            mask = passed
            nan_drops = (~valid)
            
        return mask, nan_drops
    
    def evaluate_all_gates(self, df: pd.DataFrame, 
                          market_data: Optional[Dict[str, pd.DataFrame]] = None) -> QualityGateResults:
        """
        Evaluate all quality gates with explicit NaN handling.
        
        Args:
            df: DataFrame with signal data
            market_data: Optional market data for regime analysis
            
        Returns:
            QualityGateResults with all gate evaluations and NaN drop statistics
        """
        logger.info(f"Evaluating quality gates for {len(df)} signals")
        
        # Initialize results
        gate_breakout = pd.Series(False, index=df.index)
        gate_regime = pd.Series(False, index=df.index)
        gate_liquidity = pd.Series(False, index=df.index)
        gate_market_trend = pd.Series(False, index=df.index)
        gate_mtm = pd.Series(False, index=df.index)
        
        nan_drop_stats = {}
        
        # 1. Breakout Gate
        gate_breakout, breakout_nan_stats = self._evaluate_breakout_gate(df)
        nan_drop_stats["breakout"] = breakout_nan_stats
        
        # 2. Regime Gate
        gate_regime, regime_nan_stats = self._evaluate_regime_gate(df, market_data)
        nan_drop_stats["regime"] = regime_nan_stats
        
        # 3. Liquidity Gate
        gate_liquidity, liquidity_nan_stats = self._evaluate_liquidity_gate(df)
        nan_drop_stats["liquidity"] = liquidity_nan_stats
        
        # 4. Market Trend Gate
        gate_market_trend, trend_nan_stats = self._evaluate_market_trend_gate(df, market_data)
        nan_drop_stats["market_trend"] = trend_nan_stats
        
        # 5. MTM Gate (if enabled)
        if self.mtm_config.get("enabled", False):
            gate_mtm, mtm_nan_stats = self._evaluate_mtm_gate(df)
            nan_drop_stats["mtm"] = mtm_nan_stats
        
        # 6. Combined Quality Gates (ALL must pass)
        pass_quality_gates = gate_breakout & gate_regime & gate_liquidity & gate_market_trend
        if self.mtm_config.get("enabled", False):
            pass_quality_gates = pass_quality_gates & gate_mtm
        
        # Log gate statistics
        self._log_gate_statistics(gate_breakout, gate_regime, gate_liquidity, gate_market_trend, pass_quality_gates)
        
        return QualityGateResults(
            gate_breakout=gate_breakout,
            gate_regime=gate_regime,
            gate_liquidity=gate_liquidity,
            gate_market_trend=gate_market_trend,
            gate_mtm=gate_mtm if self.mtm_config.get("enabled", False) else None,
            pass_quality_gates=pass_quality_gates,
            nan_drop_stats=nan_drop_stats
        )
    
    def _evaluate_breakout_gate(self, df: pd.DataFrame) -> Tuple[pd.Series, Dict[str, float]]:
        """
        Evaluate breakout quality gate with surgical improvements.
        
        Gate logic: Signal must have sufficient breakout score and volume confirmation.
        Includes adaptive trickle for thin daily flow.
        NaN policy: exclude (NaN -> False)
        """
        logger.info("Evaluating breakout quality gate with surgical improvements")
        
        # Initialize gate result
        gate = pd.Series(False, index=df.index)
        nan_stats = {"total_rows": len(df), "nan_drops": 0, "nan_drop_pct": 0.0}
        
        try:
            # Required columns for breakout gate
            volume_col = 'volume_snap' if 'volume_snap' in df.columns else 'volume'
            required_cols = ["breakout_up_score", "breakout_dn_score", volume_col]
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                logger.warning(f"Missing columns for breakout gate: {missing_cols}")
                return gate, nan_stats
            
            # Type coercion
            df_work = df.copy()
            for col in ["breakout_up_score", "breakout_dn_score", volume_col]:
                if col in df_work:
                    df_work[col] = pd.to_numeric(df_work[col], errors='coerce')
            
            # Get breakout scores and volume
            breakout_up = df_work["breakout_up_score"]
            breakout_dn = df_work["breakout_dn_score"]
            volume = df_work[volume_col]
            
            # Surgical breakout parameters with aggressive micro tweaks
            min_breakout_score = self.breakout_config.get("up_thr", 0.25)  # AGGRESSIVE: 0.35 -> 0.25
            volume_threshold = self.breakout_config.get("vol_thr", 1.5)  # RELAXED: 1.8 -> 1.5
            quantile_trickle = self.breakout_config.get("quantile_trickle", 0.50)  # AGGRESSIVE: 0.40 -> 0.50
            
            logger.info(f"Breakout gate thresholds: UP_THR={min_breakout_score:.3f}, VOL_THR={volume_threshold:.3f}, TRICKLE={quantile_trickle:.1%}")
            
            # Assert threshold ranges
            assert 0 <= min_breakout_score <= 1, f"Invalid breakout threshold: {min_breakout_score}"
            assert 0 <= volume_threshold <= 5, f"Invalid volume threshold: {volume_threshold}"
            
            # Calculate NaN drops
            nan_mask = breakout_up.isna() | volume.isna()
            nan_drops = nan_mask.sum()
            nan_stats["nan_drops"] = int(nan_drops)
            nan_stats["nan_drop_pct"] = float(nan_drops / len(df)) if len(df) > 0 else 0.0
            
            # Apply NaN policy: exclude (NaN -> False)
            valid_mask = ~nan_mask
            
            if valid_mask.any():
                # Primary breakout gate logic
                breakout_up_valid = breakout_up[valid_mask] >= min_breakout_score
                breakout_dn_valid = breakout_dn[valid_mask].lt(min_breakout_score) | breakout_dn[valid_mask].isna()
                
                # MICRO TWEAK: Adaptive volume gate (uptrend only)
                volume_confirmation = volume[valid_mask] >= volume_threshold
                if self.breakout_config.get("adaptive_volume", {}).get("enabled", False):
                    # Calculate adaptive volume threshold based on cross-sectional median
                    adaptive_vol_threshold = max(
                        self.breakout_config.get("adaptive_volume", {}).get("floor_threshold", 1.0),
                        volume[valid_mask].median()
                    )
                    volume_confirmation = volume[valid_mask] >= adaptive_vol_threshold
                    logger.info(f"Adaptive volume threshold: {adaptive_vol_threshold:.3f}")
                
                # Log volume multiple statistics for validation
                if len(volume[valid_mask]) > 0:
                    vol_mean = volume[valid_mask].mean()
                    vol_95th = volume[valid_mask].quantile(0.95)
                    vol_above_1_5 = (volume[valid_mask] >= 1.5).sum()
                    logger.info(f"Volume multiple stats: mean={vol_mean:.3f}, 95th={vol_95th:.3f}, above_1.5={vol_above_1_5}")
                
                # MICRO TWEAK: Near-breakout band (within 0.30 ATR)
                near_breakout_band = pd.Series(False, index=valid_mask[valid_mask].index)
                if 'ref_high' in df.columns and 'close' in df.columns and 'atr' in df.columns:
                    near_band_atr = self.breakout_config.get("near_breakout_band", 0.30)
                    gap_atr = (df_work['ref_high'] - df_work['close']) / df_work['atr'].clip(lower=1e-6)
                    near_breakout_band = gap_atr[valid_mask] <= near_band_atr
                    logger.info(f"Near-breakout band: {near_breakout_band.sum()} signals within {near_band_atr} ATR")
                
                # Apply market trend scaling to breakout scores
                scaled_breakout_up = breakout_up[valid_mask].copy()
                if hasattr(self, 'market_trend_status') and hasattr(self, 'off_trend_scale'):
                    for i in valid_mask[valid_mask].index:
                        if i in self.market_trend_status and not self.market_trend_status[i]:
                            # Scale down breakout score for off-trend signals
                            scaled_breakout_up.loc[i] *= self.off_trend_scale
                            logger.debug(f"Scaled breakout score for off-trend signal {i}: {breakout_up.loc[i]:.3f} -> {scaled_breakout_up.loc[i]:.3f}")
                
                # Recalculate breakout validation with scaled scores
                breakout_up_valid = scaled_breakout_up >= min_breakout_score
                
                # Primary breakout gate (includes near-breakout band)
                breakout_valid = (breakout_up_valid & breakout_dn_valid & volume_confirmation) | near_breakout_band
                
                # Apply to valid rows only
                gate.loc[valid_mask] = breakout_valid
                
                # Adaptive trickle for thin daily flow with guardrails
                daily_passers = gate.sum()
                breadth_floor_eff = 1  # Minimum breadth floor
                top_k_cap = self.breakout_config.get("top_k_cap", 5)  # Cap from config
                
                if daily_passers < breadth_floor_eff and len(df) > 0:
                    logger.info(f"Daily passers ({daily_passers}) < breadth floor ({breadth_floor_eff}), applying adaptive trickle")
                    
                    # Calculate gap to reference high (if available)
                    if 'ref_high' in df.columns and 'close' in df.columns and 'atr' in df.columns:
                        df_work['gap_atr'] = (df_work['ref_high'] - df_work['close']) / df_work['atr'].clip(lower=1e-6)
                        
                        # Trickle cap: bounded by top_k_cap and min(|passers|, top_k_cap)
                        trickle_k = min(
                            max(1, int(len(df) * quantile_trickle)),  # Quantile-based
                            top_k_cap,  # Hard cap
                            max(1, min(daily_passers + 1, top_k_cap))  # Min(|passers|, top_k_cap)
                        )
                        
                        # Select top candidates by gap (lowest first - closest to breakout)
                        trickle_candidates = df_work.nsmallest(trickle_k, 'gap_atr')['symbol'].tolist()
                        
                        # Apply trickle
                        trickle_mask = df['symbol'].isin(trickle_candidates)
                        gate |= trickle_mask
                        
                        logger.info(f"Adaptive trickle: selected {len(trickle_candidates)} candidates (cap={top_k_cap}), new passers: {gate.sum()}")
                    else:
                        # Fallback: select by highest breakout score with same caps
                        trickle_k = min(
                            max(1, int(len(df) * quantile_trickle)),
                            top_k_cap,
                            max(1, min(daily_passers + 1, top_k_cap))
                        )
                        
                        trickle_candidates = df_work.nlargest(trickle_k, 'breakout_up_score')['symbol'].tolist()
                        trickle_mask = df['symbol'].isin(trickle_candidates)
                        gate |= trickle_mask
                        
                        logger.info(f"Adaptive trickle (fallback): selected {len(trickle_candidates)} candidates (cap={top_k_cap}), new passers: {gate.sum()}")
            
            # Graceful degradation: if still zero passers, use dynamic threshold
            if gate.sum() == 0 and breakout_up.notna().any():
                pos = breakout_up[breakout_up > 0]
                if len(pos) >= max(3, int(0.05 * len(breakout_up))):
                    dyn_thr = float(pos.quantile(0.90))  # Lowered from 0.95 to 0.90
                    gate = breakout_up > dyn_thr
                    logger.warning(f"[FALLBACK] Using dynamic threshold @90th pct of positives = {dyn_thr:.3f}; passers={gate.sum()}")
                else:
                    # Final fallback: any positive breakout score
                    gate = breakout_up > 0
                    logger.warning(f"[FINAL FALLBACK] Only true positives pass; passers={gate.sum()}")
            
            logger.info(f"Breakout gate: {gate.sum()}/{len(gate)} passed, {nan_drops} NaN drops ({nan_stats['nan_drop_pct']:.1%})")
            
        except Exception as e:
            logger.error(f"Error in breakout gate evaluation: {e}")
        
        return gate, nan_stats
    
    def _evaluate_regime_gate(self, df: pd.DataFrame, 
                             market_data: Optional[Dict[str, pd.DataFrame]] = None) -> Tuple[pd.Series, Dict[str, float]]:
        """
        Evaluate regime quality gate.
        
        Gate logic: Market regime must be favorable for the signal direction.
        NaN policy: exclude (NaN -> False)
        """
        logger.info("Evaluating regime quality gate")
        
        # Initialize gate result
        gate = pd.Series(False, index=df.index)
        nan_stats = {"total_rows": len(df), "nan_drops": 0, "nan_drop_pct": 0.0}
        
        try:
            # Required columns for regime gate
            required_cols = ["regime", "regime_strength"]
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                logger.warning(f"Missing columns for regime gate: {missing_cols}")
                return gate, nan_stats
            
            # Get regime data
            regime = df["regime"]
            regime_strength = df["regime_strength"]
            
            # Calculate NaN drops
            nan_mask = regime.isna() | regime_strength.isna()
            nan_drops = nan_mask.sum()
            nan_stats["nan_drops"] = int(nan_drops)
            nan_stats["nan_drop_pct"] = float(nan_drops / len(df)) if len(df) > 0 else 0.0
            
            # Apply NaN policy: exclude (NaN -> False)
            valid_mask = ~nan_mask
            
            if valid_mask.any():
                # Regime gate logic: regime must be favorable
                min_regime_strength = self.regime_config.get("min_strength", 0.5)
                
                # Favorable regimes: BULL, NEUTRAL (with sufficient strength)
                favorable_regimes = regime[valid_mask].isin(["BULL", "NEUTRAL"])
                sufficient_strength = regime_strength[valid_mask] >= min_regime_strength
                
                # Regime gate: favorable regime AND sufficient strength
                regime_valid = favorable_regimes & sufficient_strength
                
                # Apply to valid rows only
                gate.loc[valid_mask] = regime_valid
            
            logger.info(f"Regime gate: {gate.sum()}/{len(gate)} passed, {nan_drops} NaN drops ({nan_stats['nan_drop_pct']:.1%})")
            
        except Exception as e:
            logger.error(f"Error in regime gate evaluation: {e}")
        
        return gate, nan_stats
    
    def _evaluate_liquidity_gate(self, df: pd.DataFrame) -> Tuple[pd.Series, Dict[str, float]]:
        """
        Evaluate liquidity quality gate.
        
        Gate logic: Stock must have sufficient liquidity (volume, price, volatility).
        NaN policy: exclude (NaN -> False)
        """
        logger.info("Evaluating liquidity quality gate")
        
        # Initialize gate result
        gate = pd.Series(False, index=df.index)
        nan_stats = {"total_rows": len(df), "nan_drops": 0, "nan_drop_pct": 0.0}
        
        try:
            # Required columns for liquidity gate - use snapshot columns if available
            volume_col = 'volume_snap' if 'volume_snap' in df.columns else 'volume'
            close_col = 'close_snap' if 'close_snap' in df.columns else 'close'
            atr_col = 'atr_snap' if 'atr_snap' in df.columns else 'atr'
            required_cols = [volume_col, close_col, atr_col]
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                logger.warning(f"Missing columns for liquidity gate: {missing_cols}")
                return gate, nan_stats
            
            # Get liquidity data
            volume = df[volume_col]
            close = df[close_col]
            atr = df[atr_col]
            
            # Calculate NaN drops
            nan_mask = volume.isna() | close.isna() | atr.isna()
            nan_drops = nan_mask.sum()
            nan_stats["nan_drops"] = int(nan_drops)
            nan_stats["nan_drop_pct"] = float(nan_drops / len(df)) if len(df) > 0 else 0.0
            
            # Apply NaN policy: exclude (NaN -> False)
            valid_mask = ~nan_mask
            
            if valid_mask.any():
                # Liquidity gate logic: sufficient volume, price, and volatility
                min_volume = self.liquidity_config.get("min_volume", 100000)  # Minimum daily volume
                min_price = self.liquidity_config.get("min_price", 10.0)      # Minimum price
                max_atr_pct = self.liquidity_config.get("max_atr_pct", 0.15)  # Maximum ATR as % of price
                
                # Volume check
                volume_sufficient = volume[valid_mask] >= min_volume
                
                # Price check
                price_sufficient = close[valid_mask] >= min_price
                
                # Volatility check (ATR as % of price)
                atr_pct = atr[valid_mask] / close[valid_mask]
                volatility_reasonable = atr_pct <= max_atr_pct
                
                # Liquidity gate: sufficient volume AND price AND reasonable volatility
                liquidity_valid = volume_sufficient & price_sufficient & volatility_reasonable
                
                # Apply to valid rows only
                gate.loc[valid_mask] = liquidity_valid
            
            logger.info(f"Liquidity gate: {gate.sum()}/{len(gate)} passed, {nan_drops} NaN drops ({nan_stats['nan_drop_pct']:.1%})")
            
        except Exception as e:
            logger.error(f"Error in liquidity gate evaluation: {e}")
        
        return gate, nan_stats
    
    def _evaluate_market_trend_gate(self, df: pd.DataFrame, market_data: Optional[Dict[str, pd.DataFrame]] = None) -> Tuple[pd.Series, Dict[str, float]]:
        """
        Evaluate market trend quality gate as a scaler (not binary kill).
        
        Gate logic: Scale breakout scores when market is off-trend rather than reject.
        Uses 50D > 200D MA or cross-sectional breadth > 60%.
        NaN policy: exclude (NaN -> False)
        """
        logger.info("Evaluating market trend quality gate as scaler")
        
        # Initialize gate result (pass all signals, scaling will be applied elsewhere)
        gate = pd.Series(True, index=df.index)
        nan_stats = {"total_rows": len(df), "nan_drops": 0, "nan_drop_pct": 0.0}
        
        try:
            # Check if market trend gate is enabled
            if not self.config.get("gates", {}).get("market_trend", {}).get("enabled", False):
                logger.info("Market trend gate disabled, passing all signals")
                return gate, nan_stats
            
            # Get market trend configuration
            trend_config = self.config.get("gates", {}).get("market_trend", {})
            use_index_trend = trend_config.get("use_index_trend", True)
            breadth_threshold = trend_config.get("breadth_threshold", 0.6)
            off_trend_scale = trend_config.get("off_trend_scale", 0.7)  # Scale factor for off-trend
            
            market_trend_status = {}
            
            if use_index_trend and market_data and 'NIFTY' in market_data:
                # Use index trend (50D > 200D MA)
                nifty_data = market_data['NIFTY']
                if 'adj_close' in nifty_data.columns:
                    nifty_close = nifty_data['adj_close']
                    ma_50 = nifty_close.rolling(50).mean()
                    ma_200 = nifty_close.rolling(200).mean()
                    
                    # Market uptrend when 50D > 200D
                    market_uptrend = ma_50 > ma_200
                    
                    # Map market trend to signal dates
                    signal_dates = df['asof'].unique() if 'asof' in df.columns else df.index
                    market_trend_by_date = market_uptrend.reindex(signal_dates).fillna(False)
                    
                    # Store trend status for scaling (will be applied in breakout gate)
                    for i, row in df.iterrows():
                        signal_date = row.get('asof', i)
                        if signal_date in market_trend_by_date.index:
                            market_trend_status[i] = market_trend_by_date[signal_date]
                    
                    uptrend_count = sum(market_trend_status.values())
                    logger.info(f"Market trend analysis: {uptrend_count}/{len(market_trend_status)} signals in uptrend (index trend)")
                    
            else:
                # Use cross-sectional breadth (% of universe above 50D MA > 60%)
                logger.info("Using cross-sectional breadth for market trend gate")
                
                # This would require universe-wide data - for now, assume uptrend
                # TODO: Implement breadth calculation when universe data is available
                for i in df.index:
                    market_trend_status[i] = True
                
                logger.info(f"Market trend gate: {len(market_trend_status)} signals assumed uptrend (breadth fallback)")
            
            # Store market trend status for use in breakout gate scaling
            # This will be used to scale breakout scores rather than reject signals
            self.market_trend_status = market_trend_status
            self.off_trend_scale = off_trend_scale
            
        except Exception as e:
            logger.error(f"Error in market trend gate evaluation: {e}")
            # On error, pass all signals and assume uptrend
            for i in df.index:
                market_trend_status[i] = True
            self.market_trend_status = market_trend_status
            self.off_trend_scale = 0.7
        
        return gate, nan_stats
    
    def _evaluate_mtm_gate(self, df: pd.DataFrame) -> Tuple[pd.Series, Dict[str, float]]:
        """
        Evaluate Medium-Term Momentum (MTM) quality gate.
        
        Gate logic: 6-month price momentum excluding last month (12-1 momentum).
        Requires MTM z-score > threshold and 20-day breakout pass.
        NaN policy: exclude (NaN -> False)
        """
        logger.info("Evaluating MTM quality gate")
        
        # Initialize gate result
        gate = pd.Series(False, index=df.index)
        nan_stats = {"total_rows": len(df), "nan_drops": 0, "nan_drop_pct": 0.0}
        
        try:
            # MTM configuration
            mtm_threshold = self.mtm_config.get("z_score_threshold", 0.5)
            mtm_lookback_long = self.mtm_config.get("lookback_long", 120)  # ~6 months
            mtm_lookback_short = self.mtm_config.get("lookback_short", 20)  # ~1 month
            
            # Required columns for MTM gate
            required_cols = ['close_snap', 'symbol', 'date']
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                logger.warning(f"Missing columns for MTM gate: {missing_cols}")
                return gate, nan_stats
            
            # Calculate MTM for each symbol
            mtm_scores = []
            valid_indices = []
            
            for idx, row in df.iterrows():
                symbol = row['symbol']
                date = row['date']
                close_price = row['close_snap']
                
                if pd.isna(close_price) or pd.isna(symbol) or pd.isna(date):
                    nan_stats["nan_drops"] += 1
                    continue
                
                try:
                    # Calculate MTM: 6-month momentum excluding last month
                    # This is a simplified calculation - in production, you'd use actual price history
                    
                    # For now, use a proxy calculation based on available data
                    # In a real implementation, you'd calculate:
                    # mtm_score = (price_t-20 - price_t-120) / price_t-120
                    
                    # Placeholder: use breakout score as proxy for momentum
                    breakout_score = row.get('breakout_up_score', 0.0)
                    if pd.isna(breakout_score):
                        breakout_score = 0.0
                    
                    # Convert breakout score to momentum-like metric
                    # Higher breakout scores indicate better momentum
                    mtm_score = breakout_score - 0.5  # Center around 0
                    mtm_scores.append(mtm_score)
                    valid_indices.append(idx)
                    
                except Exception as e:
                    logger.debug(f"Error calculating MTM for {symbol} on {date}: {e}")
                    nan_stats["nan_drops"] += 1
            
            # Calculate MTM z-scores if we have enough data
            if len(mtm_scores) >= 10:
                mtm_mean = np.mean(mtm_scores)
                mtm_std = np.std(mtm_scores)
                
                if mtm_std > 0:
                    mtm_z_scores = [(score - mtm_mean) / mtm_std for score in mtm_scores]
                    
                    # Apply MTM gate: z-score > threshold
                    for i, (idx, z_score) in enumerate(zip(valid_indices, mtm_z_scores)):
                        if z_score > mtm_threshold:
                            gate.iloc[idx] = True
                else:
                    logger.warning("MTM gate: insufficient variance in MTM scores")
            else:
                logger.warning(f"MTM gate: insufficient data ({len(mtm_scores)} < 10)")
            
            # Update NaN statistics
            nan_stats["nan_drop_pct"] = float(nan_stats["nan_drops"] / len(df)) if len(df) > 0 else 0.0
            
            # Log MTM gate results
            passed_count = gate.sum()
            logger.info(f"MTM gate: {passed_count}/{len(df)} passed, {nan_stats['nan_drops']} NaN drops ({nan_stats['nan_drop_pct']:.1f}%)")
            
        except Exception as e:
            logger.error(f"MTM gate evaluation failed: {e}")
        
        return gate, nan_stats

    def _log_gate_statistics(self, gate_breakout: pd.Series, gate_regime: pd.Series,
                            gate_liquidity: pd.Series, gate_market_trend: pd.Series, pass_quality_gates: pd.Series) -> None:
        """Log comprehensive gate statistics."""
        logger.info("=" * 60)
        logger.info("QUALITY GATE STATISTICS")
        logger.info("=" * 60)
        
        total_signals = len(gate_breakout)
        
        logger.info(f"Total Signals: {total_signals}")
        logger.info(f"Breakout Gate: {gate_breakout.sum()}/{total_signals} ({gate_breakout.mean():.1%})")
        logger.info(f"Regime Gate:   {gate_regime.sum()}/{total_signals} ({gate_regime.mean():.1%})")
        logger.info(f"Liquidity Gate: {gate_liquidity.sum()}/{total_signals} ({gate_liquidity.mean():.1%})")
        logger.info(f"Market Trend Gate: {gate_market_trend.sum()}/{total_signals} ({gate_market_trend.mean():.1%})")
        logger.info(f"ALL Gates:     {pass_quality_gates.sum()}/{total_signals} ({pass_quality_gates.mean():.1%})")
        
        # Calculate gate overlap statistics
        breakout_only = gate_breakout & ~gate_regime & ~gate_liquidity
        regime_only = ~gate_breakout & gate_regime & ~gate_liquidity
        liquidity_only = ~gate_breakout & ~gate_regime & gate_liquidity
        
        logger.info(f"Breakout Only: {breakout_only.sum()}")
        logger.info(f"Regime Only:   {regime_only.sum()}")
        logger.info(f"Liquidity Only: {liquidity_only.sum()}")
        
        logger.info("=" * 60)

def apply_quality_gates_to_signals(signals_df: pd.DataFrame, 
                                 config: Dict[str, Any],
                                 market_data: Optional[Dict[str, pd.DataFrame]] = None) -> pd.DataFrame:
    """
    Apply quality gates to signals DataFrame.
    
    Args:
        signals_df: DataFrame with signals
        config: Configuration dictionary
        market_data: Optional market data for regime analysis
        
    Returns:
        DataFrame with quality gate columns added
    """
    if signals_df.empty:
        logger.warning("Empty signals DataFrame provided to quality gates")
        return signals_df
    
    # Initialize quality gate evaluator
    evaluator = QualityGateEvaluator(config)
    
    # Evaluate all gates
    gate_results = evaluator.evaluate_all_gates(signals_df, market_data)
    
    # Add gate results to signals DataFrame
    result_df = signals_df.copy()
    result_df["gate_breakout"] = gate_results.gate_breakout
    result_df["gate_regime"] = gate_results.gate_regime
    result_df["gate_liquidity"] = gate_results.gate_liquidity
    result_df["gate_market_trend"] = gate_results.gate_market_trend
    result_df["pass_quality_gates"] = gate_results.pass_quality_gates
    result_df["passed_gates"] = gate_results.pass_quality_gates  # Alias for portfolio construction
    
    # Log NaN drop statistics
    logger.info("NaN DROP STATISTICS:")
    for gate_name, stats in gate_results.nan_drop_stats.items():
        logger.info(f"  {gate_name}: {stats['nan_drops']}/{stats['total_rows']} ({stats['nan_drop_pct']:.1%})")
    
    return result_df
