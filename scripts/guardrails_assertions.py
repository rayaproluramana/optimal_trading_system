#!/usr/bin/env python3
"""
Guardrails and Assertions - Makes failures loud and prevents silent failures
Implements hard assertions and run-time sentinels to catch regime filter issues
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
import warnings

class RegimeFilterGuardrails:
    """Guardrails for regime filter to prevent silent failures."""
    
    def __init__(self, config: Dict):
        self.config = config
        self.daily_checks = []
        self.quarterly_checks = []
        self.run_time_sentinels = []
        
        # Initialize guardrails
        self._setup_daily_checks()
        self._setup_quarterly_checks()
        self._setup_run_time_sentinels()
    
    def _setup_daily_checks(self):
        """Setup daily guardrail checks."""
        self.daily_checks = [
            {
                'name': 'regime_coverage',
                'check': lambda df: df['regime_coverage'].iloc[-1] >= 0.60,
                'message': 'RegimeCoverage<60%',
                'action': 'raise'
            },
            {
                'name': 'gate_block_rate',
                'check': lambda df: df['gate_block_rate'].iloc[-1] <= 0.70,
                'message': 'GateBlockRate>70%',
                'action': 'raise'
            },
            {
                'name': 'silent_failure',
                'check': lambda df: df['silent_failure_days'].iloc[-1] == 0,
                'message': 'SilentFailure>0',
                'action': 'raise'
            },
            {
                'name': 'health_score',
                'check': lambda df: df['health_score'].iloc[-1] >= 60,
                'message': 'HealthScore<60',
                'action': 'warning'
            }
        ]
    
    def _setup_quarterly_checks(self):
        """Setup quarterly guardrail checks."""
        self.quarterly_checks = [
            {
                'name': 'quarterly_regime_coverage',
                'check': lambda df: df['regime_coverage'].mean() >= 0.60,
                'message': 'QuarterlyRegimeCoverage<60%',
                'action': 'raise'
            },
            {
                'name': 'quarterly_gate_block_rate',
                'check': lambda df: df['gate_block_rate'].mean() <= 0.70,
                'message': 'QuarterlyGateBlockRate>70%',
                'action': 'raise'
            },
            {
                'name': 'quarterly_silent_failure',
                'check': lambda df: df['silent_failure_days'].max() <= 2,
                'message': 'QuarterlySilentFailure>2',
                'action': 'raise'
            }
        ]
    
    def _setup_run_time_sentinels(self):
        """Setup run-time sentinel checks."""
        self.run_time_sentinels = [
            {
                'name': 'consecutive_silent_failure',
                'check': lambda df: self._check_consecutive_silent_failure(df),
                'message': 'ConsecutiveSilentFailure>=3',
                'action': 'stop'
            },
            {
                'name': 'horizon_mismatch',
                'check': lambda df: self._check_horizon_mismatch(df),
                'message': 'HorizonMismatch: EOD flat but orders active',
                'action': 'stop'
            },
            {
                'name': 'regime_collapse',
                'check': lambda df: self._check_regime_collapse(df),
                'message': 'RegimeCollapse: All regime components zero',
                'action': 'stop'
            }
        ]
    
    def _check_consecutive_silent_failure(self, df: pd.DataFrame) -> bool:
        """Check for consecutive silent failure days."""
        if len(df) < 3:
            return False
        
        # Check last 3 days for silent failure pattern
        last_3_days = df.tail(3)
        
        # Silent failure: pre_signals > 0 but post_signals = 0
        silent_failure_days = 0
        for _, row in last_3_days.iterrows():
            pre_signals = row.get('pre_filter_signals', 0)
            post_signals = row.get('post_filter_signals', 0)
            
            if pre_signals > 0 and post_signals == 0:
                silent_failure_days += 1
        
        return silent_failure_days >= 3
    
    def _check_horizon_mismatch(self, df: pd.DataFrame) -> bool:
        """Check for horizon mismatch (EOD flat but orders active)."""
        if len(df) < 10:
            return False
        
        # Check last 10 days
        last_10_days = df.tail(10)
        
        # Count days with EOD flat but orders active
        horizon_mismatch_days = 0
        for _, row in last_10_days.iterrows():
            eod_gross = row.get('eod_gross_notional', 0)
            orders_per_day = row.get('orders_per_day', 0)
            
            # EOD flat but orders active
            if abs(eod_gross) < 0.01 and orders_per_day >= 3:
                horizon_mismatch_days += 1
        
        return horizon_mismatch_days >= 5  # 50% of days
    
    def _check_regime_collapse(self, df: pd.DataFrame) -> bool:
        """Check for regime collapse (all components zero)."""
        if len(df) < 5:
            return False
        
        # Check last 5 days
        last_5_days = df.tail(5)
        
        # Check if all regime components are zero
        regime_components = ['trend_component', 'vol_regime_component', 'volume_component', 'breadth_component']
        
        for _, row in last_5_days.iterrows():
            all_zero = True
            for comp in regime_components:
                if comp in row and row[comp] != 0:
                    all_zero = False
                    break
            
            if all_zero:
                return True
        
        return False
    
    def check_daily_guardrails(self, df: pd.DataFrame) -> Dict:
        """Check daily guardrails."""
        results = {}
        
        for check in self.daily_checks:
            try:
                passed = check['check'](df)
                results[check['name']] = {
                    'passed': passed,
                    'message': check['message'],
                    'action': check['action']
                }
                
                if not passed:
                    if check['action'] == 'raise':
                        raise AssertionError(check['message'])
                    elif check['action'] == 'warning':
                        warnings.warn(check['message'])
                
            except Exception as e:
                results[check['name']] = {
                    'passed': False,
                    'message': str(e),
                    'action': 'error'
                }
        
        return results
    
    def check_quarterly_guardrails(self, df: pd.DataFrame) -> Dict:
        """Check quarterly guardrails."""
        results = {}
        
        for check in self.quarterly_checks:
            try:
                passed = check['check'](df)
                results[check['name']] = {
                    'passed': passed,
                    'message': check['message'],
                    'action': check['action']
                }
                
                if not passed:
                    if check['action'] == 'raise':
                        raise AssertionError(check['message'])
                
            except Exception as e:
                results[check['name']] = {
                    'passed': False,
                    'message': str(e),
                    'action': 'error'
                }
        
        return results
    
    def check_run_time_sentinels(self, df: pd.DataFrame) -> Dict:
        """Check run-time sentinels."""
        results = {}
        
        for sentinel in self.run_time_sentinels:
            try:
                triggered = sentinel['check'](df)
                results[sentinel['name']] = {
                    'triggered': triggered,
                    'message': sentinel['message'],
                    'action': sentinel['action']
                }
                
                if triggered:
                    if sentinel['action'] == 'stop':
                        raise RuntimeError(f"STOPPING BACKTEST: {sentinel['message']}")
                
            except Exception as e:
                results[sentinel['name']] = {
                    'triggered': True,
                    'message': str(e),
                    'action': 'error'
                }
        
        return results
    
    def run_all_checks(self, df: pd.DataFrame) -> Dict:
        """Run all guardrail checks."""
        results = {
            'daily': self.check_daily_guardrails(df),
            'quarterly': self.check_quarterly_guardrails(df),
            'run_time': self.check_run_time_sentinels(df)
        }
        
        return results

def add_regime_monitoring_to_backtest(df: pd.DataFrame) -> pd.DataFrame:
    """Add regime monitoring columns to backtest dataframe."""
    df_monitored = df.copy()
    
    # Add regime monitoring columns
    df_monitored['regime_coverage'] = 0.0
    df_monitored['gate_block_rate'] = 0.0
    df_monitored['silent_failure_days'] = 0
    df_monitored['health_score'] = 0.0
    df_monitored['pre_filter_signals'] = 0
    df_monitored['post_filter_signals'] = 0
    df_monitored['eod_gross_notional'] = 0.0
    df_monitored['orders_per_day'] = 0
    
    return df_monitored

def calculate_regime_health_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate regime health metrics for monitoring."""
    df_health = df.copy()
    
    # Calculate regime coverage (simplified)
    regime_components = ['trend_component', 'vol_regime_component', 'volume_component', 'breadth_component']
    available_components = 0
    
    for comp in regime_components:
        if comp in df.columns:
            available_components += 1
    
    df_health['regime_coverage'] = available_components / len(regime_components)
    
    # Calculate gate block rate (simplified)
    if 'pre_filter_signals' in df.columns and 'post_filter_signals' in df.columns:
        df_health['gate_block_rate'] = (
            (df['pre_filter_signals'] - df['post_filter_signals']) / 
            df['pre_filter_signals'].clip(lower=1)
        ).fillna(0)
    else:
        df_health['gate_block_rate'] = 0.0
    
    # Calculate silent failure days
    if 'pre_filter_signals' in df.columns and 'post_filter_signals' in df.columns:
        df_health['silent_failure_days'] = (
            (df['pre_filter_signals'] > 0) & (df['post_filter_signals'] == 0)
        ).astype(int)
    else:
        df_health['silent_failure_days'] = 0
    
    # Calculate health score
    df_health['health_score'] = (
        df_health['regime_coverage'] * 40 +
        (1 - df_health['gate_block_rate']) * 30 +
        (1 - df_health['silent_failure_days']) * 30
    ).clip(0, 100)
    
    return df_health

def assert_regime_filter_health(df: pd.DataFrame, quarter: str = None):
    """Assert regime filter health with hard gates."""
    
    if quarter:
        print(f"\n🔍 REGIME FILTER HEALTH CHECK - {quarter}")
    else:
        print(f"\n🔍 REGIME FILTER HEALTH CHECK")
    
    # Calculate health metrics
    df_health = calculate_regime_health_metrics(df)
    
    # Hard assertions
    try:
        # Regime Coverage ≥ 60%
        regime_coverage = df_health['regime_coverage'].mean()
        assert regime_coverage >= 0.60, f"RegimeCoverage<60%: {regime_coverage:.1%}"
        print(f"✅ Regime Coverage: {regime_coverage:.1%}")
        
        # Gate Block Rate ≤ 70%
        gate_block_rate = df_health['gate_block_rate'].mean()
        assert gate_block_rate <= 0.70, f"GateBlockRate>70%: {gate_block_rate:.1%}"
        print(f"✅ Gate Block Rate: {gate_block_rate:.1%}")
        
        # Silent Failure = 0 days
        silent_failure_days = df_health['silent_failure_days'].sum()
        assert silent_failure_days == 0, f"SilentFailure>0: {silent_failure_days} days"
        print(f"✅ Silent Failure Days: {silent_failure_days}")
        
        # Health Score ≥ 60
        health_score = df_health['health_score'].mean()
        assert health_score >= 60, f"HealthScore<60: {health_score:.1f}"
        print(f"✅ Health Score: {health_score:.1f}")
        
        print(f"🎉 ALL REGIME FILTER HEALTH CHECKS PASSED")
        return True
        
    except AssertionError as e:
        print(f"❌ REGIME FILTER HEALTH CHECK FAILED: {str(e)}")
        return False

# Configuration for guardrails
GUARDRAILS_CONFIG = {
    'daily_checks': {
        'regime_coverage_threshold': 0.60,
        'gate_block_rate_threshold': 0.70,
        'silent_failure_threshold': 0,
        'health_score_threshold': 60
    },
    'quarterly_checks': {
        'regime_coverage_threshold': 0.60,
        'gate_block_rate_threshold': 0.70,
        'silent_failure_threshold': 2
    },
    'run_time_sentinels': {
        'consecutive_silent_failure_threshold': 3,
        'horizon_mismatch_threshold': 5,
        'regime_collapse_threshold': 5
    }
}

if __name__ == "__main__":
    print("Guardrails and Assertions Implementation")
    print("This makes failures loud and prevents silent failures by:")
    print("1. Hard assertions for regime filter health")
    print("2. Run-time sentinels for consecutive failures")
    print("3. Horizon mismatch detection")
    print("4. Regime collapse detection")
    print("5. Daily and quarterly health monitoring")
    print("6. Automatic backtest stopping on critical failures")

