#!/usr/bin/env python3
"""
Portfolio-Level Kelly Sizing System
===================================

Implements fractional, blended Kelly with floors for safe production use.
Uses portfolio-level Kelly scalar instead of per-symbol Kelly to avoid
zeroing exposure due to noisy per-symbol estimates.

Key Features:
- Portfolio-level Kelly scalar (not per-symbol)
- Fractional Kelly with floors/caps
- James-Stein shrinkage for mean estimation
- Newey-West for variance estimation
- Weekly updates with EWMA smoothing
- Exposure floor guardrails
- Kelly freeze during poor performance
- Comprehensive audit logging

Formula:
f_port* = clip(μ̂_port / σ̂_port², -f_max, f_max)
f_eff = (1-λ) * f_min * sign(μ̂_port) + λ * f_port*

Defaults: f_max=0.20, f_min=0.02, λ=0.4
"""

import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import warnings
from dataclasses import dataclass

warnings.filterwarnings("ignore")

logger = logging.getLogger(__name__)


@dataclass
class KellyState:
    """Container for Kelly state variables."""
    effective_fraction: float = 0.0
    portfolio_mean: float = 0.0
    portfolio_variance: float = 0.0
    kelly_fraction: float = 0.0
    last_update: Optional[datetime] = None
    is_frozen: bool = False
    freeze_reason: str = ""


class KellySizing:
    """
    Portfolio-Level Kelly Sizing System.
    
    Implements safe Kelly sizing at portfolio level with floors, caps,
    and comprehensive guardrails to prevent zeroing exposure.
    """
    
    def __init__(self, 
                 f_max: float = 0.20,
                 f_min: float = 0.02,
                 lambda_blend: float = 0.4,
                 risk_free_rate: float = 0.02,
                 estimation_window: int = 60,
                 smoothing_half_life: int = 10,
                 weekly_update: bool = True,
                 exposure_floor: float = 0.6,
                 ic_freeze_threshold: float = 0.0,
                 drawdown_freeze_threshold: float = -0.05):
        """
        Initialize portfolio-level Kelly sizing system.
        
        Args:
            f_max: Maximum Kelly fraction (default 20%)
            f_min: Minimum Kelly fraction floor (default 2%)
            lambda_blend: Kelly blend parameter (default 40%)
            risk_free_rate: Annual risk-free rate (default 2%)
            estimation_window: Window for mean/variance estimation (default 60 days)
            smoothing_half_life: EWMA smoothing half-life (default 10 days)
            weekly_update: Update Kelly weekly on Mondays (default True)
            exposure_floor: Minimum gross exposure threshold (default 60%)
            ic_freeze_threshold: IC threshold to freeze Kelly (default 0.0)
            drawdown_freeze_threshold: Drawdown threshold to freeze Kelly (default -5%)
        """
        self.f_max = f_max
        self.f_min = f_min
        self.lambda_blend = lambda_blend
        self.risk_free_rate = risk_free_rate
        self.estimation_window = estimation_window
        self.smoothing_half_life = smoothing_half_life
        self.weekly_update = weekly_update
        self.exposure_floor = exposure_floor
        self.ic_freeze_threshold = ic_freeze_threshold
        self.drawdown_freeze_threshold = drawdown_freeze_threshold
        
        # Initialize state
        self.kelly_state = KellyState()
        self.portfolio_returns_history = []
        self.kelly_history = []
        self.audit_log = []
        
        logger.info(f"Portfolio-Level KellySizing initialized: f_max={f_max}, "
                   f"f_min={f_min}, lambda={lambda_blend}, exposure_floor={exposure_floor}")
    
    def update_portfolio_returns(self, portfolio_returns: float, current_date: datetime):
        """
        Update portfolio returns history for Kelly estimation.
        
        Args:
            portfolio_returns: Daily portfolio return
            current_date: Current date
        """
        self.portfolio_returns_history.append({
            'date': current_date,
            'return': portfolio_returns
        })
        
        # Keep only recent history
        if len(self.portfolio_returns_history) > self.estimation_window * 2:
            self.portfolio_returns_history = self.portfolio_returns_history[-self.estimation_window:]
    
    def _james_stein_shrinkage(self, returns: np.ndarray) -> float:
        """
        Apply James-Stein shrinkage to portfolio mean estimation.
        
        Args:
            returns: Array of portfolio returns
            
        Returns:
            Shrunk mean estimate
        """
        if len(returns) < 3:
            return np.mean(returns)
        
        sample_mean = np.mean(returns)
        sample_var = np.var(returns, ddof=1)
        
        # James-Stein shrinkage toward zero
        shrinkage_factor = max(0, 1 - (len(returns) - 2) * sample_var / (len(returns) * sample_mean**2))
        
        return shrinkage_factor * sample_mean
    
    def _newey_west_variance(self, returns: np.ndarray, lags: int = 5) -> float:
        """
        Calculate Newey-West corrected variance.
        
        Args:
            returns: Array of portfolio returns
            lags: Number of lags for autocorrelation correction
            
        Returns:
            Newey-West corrected variance
        """
        if len(returns) < lags + 1:
            return np.var(returns, ddof=1)
        
        n = len(returns)
        mean_return = np.mean(returns)
        centered_returns = returns - mean_return
        
        # Calculate autocovariances
        gamma_0 = np.sum(centered_returns**2) / n
        
        newey_west_var = gamma_0
        
        for lag in range(1, min(lags + 1, n)):
            gamma_lag = np.sum(centered_returns[:-lag] * centered_returns[lag:]) / n
            weight = 1 - lag / (lags + 1)  # Bartlett kernel
            newey_west_var += 2 * weight * gamma_lag
        
        return newey_west_var
    
    def calculate_portfolio_kelly(self, current_date: datetime) -> float:
        """
        Calculate portfolio-level Kelly fraction.
        
        Args:
            current_date: Current date
            
        Returns:
            Portfolio-level Kelly fraction
        """
        if len(self.portfolio_returns_history) < 20:  # Minimum observations
            logger.warning("Insufficient data for Kelly calculation, using minimum fraction")
            return self.f_min
        
        # Extract returns
        returns_array = np.array([r['return'] for r in self.portfolio_returns_history])
        
        # Calculate shrunk mean
        portfolio_mean = self._james_stein_shrinkage(returns_array)
        
        # Calculate Newey-West variance
        portfolio_variance = self._newey_west_variance(returns_array)
        
        if portfolio_variance <= 0:
            logger.warning("Zero variance detected, using minimum fraction")
            return self.f_min
        
        # Calculate Kelly fraction: f = μ / σ²
        kelly_fraction = portfolio_mean / portfolio_variance
        
        # Apply caps
        kelly_fraction = np.clip(kelly_fraction, -self.f_max, self.f_max)
        
        # Apply fractional Kelly with floor - never zero the book
        sign_mean = np.sign(portfolio_mean)
        effective_fraction = ((1 - self.lambda_blend) * self.f_min * sign_mean + 
                             self.lambda_blend * kelly_fraction)
        
        # Enforce floor: never zero the book
        effective_fraction = max(abs(effective_fraction), self.f_min) * (1 if effective_fraction >= 0 else -1)
        
        # Update state
        self.kelly_state.portfolio_mean = portfolio_mean
        self.kelly_state.portfolio_variance = portfolio_variance
        self.kelly_state.kelly_fraction = kelly_fraction
        self.kelly_state.effective_fraction = effective_fraction
        self.kelly_state.last_update = current_date
        
        logger.debug(f"Portfolio Kelly: μ={portfolio_mean:.6f}, σ²={portfolio_variance:.6f}, "
                    f"f*={kelly_fraction:.4f}, f_eff={effective_fraction:.4f}")
        
        return effective_fraction
    
    def should_update_kelly(self, current_date: datetime) -> bool:
        """
        Check if Kelly should be updated based on schedule.
        
        Args:
            current_date: Current date
            
        Returns:
            True if Kelly should be updated
        """
        if not self.weekly_update:
            return True
        
        if self.kelly_state.last_update is None:
            return True
        
        # Update on Mondays or if more than 7 days have passed
        days_since_update = (current_date - self.kelly_state.last_update).days
        is_monday = current_date.weekday() == 0
        
        return is_monday or days_since_update >= 7
    
    def check_kelly_freeze_conditions(self, ic20: float, current_drawdown: float, gross_exposure: float = 0.0) -> Tuple[bool, str]:
        """
        Check if Kelly should be frozen due to poor performance.
        
        Dual-gate freeze logic: requires BOTH bad drawdown AND bad IC.
        Never zero the book - always fall back to floor.
        
        Args:
            ic20: 20-day Information Coefficient
            current_drawdown: Current drawdown
            gross_exposure: Current gross exposure
            
        Returns:
            Tuple of (should_freeze, reason)
        """
        # Guard: Don't freeze if gross exposure is too low (avoids circular dependency)
        if gross_exposure < 0.1:
            return False, f"Gross exposure too low ({gross_exposure:.3f}), skipping freeze check"
        
        # Dual-gate: require BOTH conditions to freeze
        bad_drawdown = current_drawdown <= self.drawdown_freeze_threshold
        bad_ic = ic20 <= self.ic_freeze_threshold
        
        if bad_drawdown and bad_ic:
            return True, f"Both conditions met: DD={current_drawdown:.4f} <= {self.drawdown_freeze_threshold}, IC20={ic20:.4f} <= {self.ic_freeze_threshold}"
        
        return False, ""
    
    def apply_kelly_sizing(self, 
                          portfolio: pd.DataFrame,
                          current_date: datetime,
                          ic20: float = 0.0,
                          current_drawdown: float = 0.0) -> pd.DataFrame:
        """
        Apply portfolio-level Kelly sizing to portfolio weights.
        
        Args:
            portfolio: Portfolio DataFrame with weights
            current_date: Current date
            ic20: 20-day Information Coefficient
            current_drawdown: Current drawdown
            
        Returns:
            Portfolio with Kelly-adjusted weights
        """
        logger.info("Applying portfolio-level Kelly sizing")
        
        # Calculate current gross exposure for freeze check
        current_gross_exposure = portfolio['weight'].abs().sum()
        
        # Check freeze conditions
        should_freeze, freeze_reason = self.check_kelly_freeze_conditions(ic20, current_drawdown, current_gross_exposure)
        
        if should_freeze and not self.kelly_state.is_frozen:
            self.kelly_state.is_frozen = True
            self.kelly_state.freeze_reason = freeze_reason
            logger.warning(f"Kelly frozen: {freeze_reason}")
        
        # Unfreeze if conditions improve
        if self.kelly_state.is_frozen and not should_freeze:
            self.kelly_state.is_frozen = False
            self.kelly_state.freeze_reason = ""
            logger.info("Kelly unfrozen: conditions improved")
        
        # Calculate Kelly fraction if not frozen and should update
        if not self.kelly_state.is_frozen and self.should_update_kelly(current_date):
            kelly_fraction = self.calculate_portfolio_kelly(current_date)
            
            # Apply EWMA smoothing
            if len(self.kelly_history) > 0:
                alpha = 1 - np.exp(-np.log(2) / self.smoothing_half_life)
                kelly_fraction = alpha * kelly_fraction + (1 - alpha) * self.kelly_history[-1]['fraction']
            
            self.kelly_history.append({
                'date': current_date,
                'fraction': kelly_fraction,
                'portfolio_mean': self.kelly_state.portfolio_mean,
                'portfolio_variance': self.kelly_state.portfolio_variance
            })
        elif self.kelly_state.is_frozen:
            # When frozen, use floor instead of zero
            kelly_fraction = self.f_min * (1 if self.kelly_state.portfolio_mean >= 0 else -1)
            logger.warning(f"Kelly frozen, using floor: {kelly_fraction:.4f}")
        else:
            # Use existing Kelly fraction or floor
            kelly_fraction = self.kelly_state.effective_fraction if self.kelly_state.effective_fraction != 0 else self.f_min
        
        # Emergency guard: If gross exposure is effectively zero, force minimum Kelly
        if current_gross_exposure < 0.01:
            kelly_fraction = self.f_min
            logger.warning(f"Emergency Kelly guard: gross exposure {current_gross_exposure:.4f} < 0.01, forcing Kelly={self.f_min}")
        
        # Apply Kelly sizing as scalar to all weights
        portfolio_kelly = portfolio.copy()
        portfolio_kelly['kelly_fraction'] = kelly_fraction
        portfolio_kelly['weight_kelly'] = portfolio_kelly['weight'] * kelly_fraction
        
        # Check exposure floor
        gross_exposure = portfolio_kelly['weight_kelly'].abs().sum()
        
        if gross_exposure < self.exposure_floor:
            # Rescale to hit exposure floor
            if gross_exposure > 0:
                scale_factor = self.exposure_floor / gross_exposure
                portfolio_kelly['weight_kelly'] *= scale_factor
                logger.warning(f"EXPOSURE_FLOOR_TRIGGERED: scaled weights by {scale_factor:.3f}")
            else:
                # Fallback to original weights
                portfolio_kelly['weight_kelly'] = portfolio_kelly['weight']
                logger.warning("EXPOSURE_FLOOR_TRIGGERED: using original weights")
        
        # Apply Kelly sizing without normalization - preserve the Kelly fraction
        portfolio_kelly['weight'] = portfolio_kelly['weight_kelly']
        
        # Audit logging
        self._log_kelly_audit(portfolio_kelly, kelly_fraction, gross_exposure, current_date)
        
        logger.info(f"Kelly sizing applied: fraction={kelly_fraction:.4f}, "
                   f"gross_exposure={gross_exposure:.3f}, frozen={self.kelly_state.is_frozen}")
        
        return portfolio_kelly
    
    def _log_kelly_audit(self, portfolio: pd.DataFrame, kelly_fraction: float, 
                        gross_exposure: float, current_date: datetime):
        """
        Log Kelly audit information.
        
        Args:
            portfolio: Portfolio DataFrame
            kelly_fraction: Applied Kelly fraction
            gross_exposure: Gross exposure
            current_date: Current date
        """
        # Calculate audit metrics
        n_active = (portfolio['weight'].abs() > 1e-9).sum()
        total_positions = len(portfolio)
        active_pct = n_active / total_positions if total_positions > 0 else 0
        
        # Count capped/floored positions
        capped_count = (portfolio['kelly_fraction'] >= self.f_max).sum()
        floored_count = (portfolio['kelly_fraction'] <= self.f_min).sum()
        zero_count = (portfolio['kelly_fraction'] == 0).sum()
        
        audit_entry = {
            'date': current_date,
            'kelly_fraction': kelly_fraction,
            'gross_exposure': gross_exposure,
            'n_active': n_active,
            'active_pct': active_pct,
            'capped_count': capped_count,
            'floored_count': floored_count,
            'zero_count': zero_count,
            'is_frozen': self.kelly_state.is_frozen,
            'freeze_reason': self.kelly_state.freeze_reason
        }
        
        self.audit_log.append(audit_entry)
        
        # Keep only recent audit log
        if len(self.audit_log) > 252:  # Keep 1 year
            self.audit_log = self.audit_log[-252:]
        
        logger.debug(f"Kelly audit: active={n_active}/{total_positions} ({active_pct:.1%}), "
                    f"capped={capped_count}, floored={floored_count}, zero={zero_count}")
    
    def generate_kelly_report(self) -> str:
        """
        Generate comprehensive Kelly report.
        
        Returns:
            Formatted Kelly report
        """
        report = []
        report.append("=" * 80)
        report.append("PORTFOLIO-LEVEL KELLY SIZING REPORT")
        report.append("=" * 80)
        
        # Current state
        report.append("\nCURRENT STATE:")
        report.append(f"  Effective Fraction: {self.kelly_state.effective_fraction:.4f}")
        report.append(f"  Portfolio Mean: {self.kelly_state.portfolio_mean:.6f}")
        report.append(f"  Portfolio Variance: {self.kelly_state.portfolio_variance:.6f}")
        report.append(f"  Kelly Fraction: {self.kelly_state.kelly_fraction:.4f}")
        report.append(f"  Is Frozen: {self.kelly_state.is_frozen}")
        if self.kelly_state.freeze_reason:
            report.append(f"  Freeze Reason: {self.kelly_state.freeze_reason}")
        report.append(f"  Last Update: {self.kelly_state.last_update}")
        
        # Configuration
        report.append("\nCONFIGURATION:")
        report.append(f"  f_max: {self.f_max}")
        report.append(f"  f_min: {self.f_min}")
        report.append(f"  lambda_blend: {self.lambda_blend}")
        report.append(f"  estimation_window: {self.estimation_window}")
        report.append(f"  smoothing_half_life: {self.smoothing_half_life}")
        report.append(f"  exposure_floor: {self.exposure_floor}")
        report.append(f"  ic_freeze_threshold: {self.ic_freeze_threshold}")
        report.append(f"  drawdown_freeze_threshold: {self.drawdown_freeze_threshold}")
        
        # Recent history
        if self.kelly_history:
            report.append("\nRECENT KELLY HISTORY:")
            for entry in self.kelly_history[-5:]:  # Last 5 entries
                report.append(f"  {entry['date'].strftime('%Y-%m-%d')}: fraction={entry['fraction']:.4f}, "
                            f"μ={entry['portfolio_mean']:.6f}, σ²={entry['portfolio_variance']:.6f}")
        
        # Audit summary
        if self.audit_log:
            report.append("\nAUDIT SUMMARY (Last 30 days):")
            recent_audit = self.audit_log[-30:] if len(self.audit_log) >= 30 else self.audit_log
            
            avg_fraction = np.mean([a['kelly_fraction'] for a in recent_audit])
            avg_exposure = np.mean([a['gross_exposure'] for a in recent_audit])
            avg_active = np.mean([a['active_pct'] for a in recent_audit])
            freeze_days = sum([a['is_frozen'] for a in recent_audit])
            
            report.append(f"  Average Kelly Fraction: {avg_fraction:.4f}")
            report.append(f"  Average Gross Exposure: {avg_exposure:.3f}")
            report.append(f"  Average Active Positions: {avg_active:.1%}")
            report.append(f"  Frozen Days: {freeze_days}/{len(recent_audit)}")
        
        report.append("\n" + "=" * 80)
        
        return "\n".join(report)
    
def create_kelly_sizing(f_max: float = 0.20,
                       f_min: float = 0.02,
                       lambda_blend: float = 0.4,
                       risk_free_rate: float = 0.02,
                       exposure_floor: float = 0.6) -> KellySizing:
    """
    Create portfolio-level Kelly sizing system with specified parameters.
    
    Args:
        f_max: Maximum Kelly fraction
        f_min: Minimum Kelly fraction floor
        lambda_blend: Kelly blend parameter
        risk_free_rate: Risk-free rate
        exposure_floor: Minimum gross exposure threshold
        
    Returns:
        KellySizing instance
    """
    return KellySizing(
        f_max=f_max,
        f_min=f_min,
        lambda_blend=lambda_blend,
        risk_free_rate=risk_free_rate,
        exposure_floor=exposure_floor
    )


if __name__ == "__main__":
    # Test portfolio-level Kelly sizing system
    logging.basicConfig(level=logging.INFO)
    
    # Create sample portfolio returns
    np.random.seed(42)
    dates = pd.date_range('2020-01-01', '2023-12-31', freq='D')
    
    # Create Kelly sizing system
    kelly = KellySizing()
    
    # Simulate portfolio returns and update Kelly
    for i, date in enumerate(dates):
        # Generate sample portfolio return
        portfolio_return = np.random.normal(0.001, 0.02)
        kelly.update_portfolio_returns(portfolio_return, date)
        
        # Update Kelly every 5 days for testing
        if i % 5 == 0:
            kelly_fraction = kelly.calculate_portfolio_kelly(date)
            print(f"{date.strftime('%Y-%m-%d')}: Kelly fraction = {kelly_fraction:.4f}")
    
    # Generate report
    report = kelly.generate_kelly_report()
    print("\n" + report)
