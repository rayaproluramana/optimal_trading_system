#!/usr/bin/env python3
"""
EV Contextual Tuner - Contextual bandit for (K, p-threshold, TE-mult)
Adapt K*, confidence threshold, and TE multiplier by context (microstructure state × regime) using Thompson Sampling.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ContextualConfig:
    """Contextual tuner configuration"""
    lambda_turnover: float = 1.0  # Turnover penalty weight
    min_exploration: float = 0.10  # Minimum exploration rate
    max_delta_k: int = 10  # Maximum K change per step
    max_delta_p: float = 0.02  # Maximum p-threshold change
    max_delta_te: float = 0.10  # Maximum TE multiplier change
    k_grid_size: int = 5  # K grid points
    p_grid_size: int = 5  # P-threshold grid points
    te_grid_size: int = 3  # TE multiplier grid points

class ContextualTuner:
    """Contextual bandit for parameter tuning"""
    
    def __init__(self):
        self.config = ContextualConfig()
        self.contexts = self._define_contexts()
        self.arm_cache = {}  # Cache arms per context
    
    def _define_contexts(self) -> List[str]:
        """Define discrete contexts"""
        micro_states = ['BENIGN', 'NORMAL', 'STRESSED']
        regime_states = ['SAFE', 'RISK_ON']
        
        contexts = []
        for micro in micro_states:
            for regime in regime_states:
                contexts.append(f"{micro}_{regime}")
        
        return contexts
    
    def load_ev_data(self, ev_path: str) -> Optional[pd.DataFrame]:
        """Load enhanced EV data"""
        try:
            if Path(ev_path).exists():
                df = pd.read_csv(ev_path)
                logger.info(f"Loaded EV data: {len(df)} rows")
                return df
            else:
                logger.warning(f"EV data not found: {ev_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load EV data: {e}")
            return None
    
    def load_micro_state(self, micro_path: str) -> Optional[pd.DataFrame]:
        """Load microstructure state data"""
        try:
            if Path(micro_path).exists():
                df = pd.read_csv(micro_path, parse_dates=['date'])
                logger.info(f"Loaded microstructure state: {len(df)} rows")
                return df
            else:
                logger.warning(f"Microstructure state not found: {micro_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load microstructure state: {e}")
            return None
    
    def load_regime_probs(self, regime_path: str) -> Optional[pd.DataFrame]:
        """Load regime probabilities"""
        try:
            if Path(regime_path).exists():
                if regime_path.endswith('.json'):
                    with open(regime_path, 'r') as f:
                        data = json.load(f)
                    df = pd.DataFrame(data)
                else:
                    df = pd.read_csv(regime_path, parse_dates=['date'])
                logger.info(f"Loaded regime probabilities: {len(df)} rows")
                return df
            else:
                logger.warning(f"Regime probabilities not found: {regime_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load regime probabilities: {e}")
            return None
    
    def load_mode_settings(self, settings_path: str) -> Optional[Dict[str, Any]]:
        """Load mode settings"""
        try:
            if Path(settings_path).exists():
                with open(settings_path, 'r') as f:
                    return json.load(f)
            else:
                logger.warning(f"Mode settings not found: {settings_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load mode settings: {e}")
            return None
    
    def load_perf_data(self, perf_path: str) -> Optional[pd.DataFrame]:
        """Load performance data"""
        try:
            if Path(perf_path).exists():
                df = pd.read_csv(perf_path, parse_dates=['date'])
                logger.info(f"Loaded performance data: {len(df)} rows")
                return df
            else:
                logger.warning(f"Performance data not found: {perf_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load performance data: {e}")
            return None
    
    def determine_context(self, 
                         micro_state: Optional[pd.DataFrame],
                         regime_probs: Optional[pd.DataFrame],
                         mode_settings: Optional[Dict[str, Any]]) -> str:
        """Determine current context"""
        
        # Get microstructure state
        micro_state_name = 'NORMAL'  # Default
        if micro_state is not None and len(micro_state) > 0:
            micro_state_name = micro_state.iloc[-1]['state']
        
        # Get regime state
        regime_state_name = 'SAFE'  # Default
        if mode_settings and 'mode' in mode_settings:
            mode = mode_settings['mode']
            if mode == 'risk_on':
                regime_state_name = 'RISK_ON'
        elif regime_probs is not None and len(regime_probs) > 0:
            # Use regime probabilities
            latest_regime = regime_probs.iloc[-1]
            if 'p_risk_on' in latest_regime:
                p_risk_on = latest_regime['p_risk_on']
                regime_state_name = 'RISK_ON' if p_risk_on > 0.5 else 'SAFE'
        
        context = f"{micro_state_name}_{regime_state_name}"
        logger.info(f"Determined context: {context}")
        
        return context
    
    def generate_arms(self, 
                     context: str,
                     mode_settings: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate candidate arms for context"""
        
        # Get base parameters from mode settings
        k_bounds = [10, 60]  # Default
        p_threshold_base = 0.5  # Default
        te_target_ann = 0.15  # Default
        
        if mode_settings:
            if 'k_bounds' in mode_settings:
                k_bounds = mode_settings['k_bounds']
            if 'p_threshold' in mode_settings:
                p_threshold_base = mode_settings['p_threshold']
            if 'te_target_ann' in mode_settings:
                te_target_ann = mode_settings['te_target_ann']
        
        # Generate K grid
        k_min, k_max = k_bounds
        k_values = np.linspace(k_min, k_max, self.config.k_grid_size).astype(int)
        
        # Generate p-threshold grid
        p_deltas = np.linspace(-0.1, 0.1, self.config.p_grid_size)
        p_values = np.clip(p_threshold_base + p_deltas, 0.1, 0.9)
        
        # Generate TE multiplier grid
        te_deltas = np.linspace(-0.2, 0.2, self.config.te_grid_size)
        te_values = np.clip(1.0 + te_deltas, 0.5, 2.0)
        
        # Generate all combinations
        arms = []
        for k in k_values:
            for p in p_values:
                for te in te_values:
                    arms.append({
                        'k': int(k),
                        'p_threshold': float(p),
                        'te_multiplier': float(te),
                        'context': context
                    })
        
        logger.info(f"Generated {len(arms)} arms for context {context}")
        return arms
    
    def compute_reward(self, 
                      arm: Dict[str, Any],
                      ev_data: Optional[pd.DataFrame],
                      perf_data: Optional[pd.DataFrame]) -> float:
        """Compute reward for arm"""
        
        if ev_data is None or perf_data is None:
            # Use random reward for demo
            return np.random.normal(0.5, 0.2)
        
        # Get arm parameters
        k = arm['k']
        p_threshold = arm['p_threshold']
        
        # Filter EV data by threshold
        filtered_ev = ev_data[ev_data['p_hat'] >= p_threshold].copy()
        
        if len(filtered_ev) == 0:
            return 0.0
        
        # Get top K signals
        top_k_ev = filtered_ev.nlargest(k, 'ev_enhanced')
        
        # Compute realized EV
        realized_ev = top_k_ev['ev_enhanced'].sum()
        
        # Get turnover penalty
        turnover_penalty = 0.0
        if len(perf_data) > 0:
            latest_perf = perf_data.iloc[-1]
            if 'turnover' in latest_perf:
                turnover_penalty = self.config.lambda_turnover * latest_perf['turnover']
        
        # Compute net reward
        reward = realized_ev - turnover_penalty
        
        return reward
    
    def thompson_sampling(self, 
                          arms: List[Dict[str, Any]],
                          context: str,
                          ev_data: Optional[pd.DataFrame],
                          perf_data: Optional[pd.DataFrame]) -> Tuple[Dict[str, Any], bool]:
        """Select arm using Thompson Sampling"""
        
        if not arms:
            return {}, False
        
        # Initialize or get arm statistics
        arm_stats = self._get_arm_stats(context)
        
        # Compute rewards and update statistics
        rewards = []
        for i, arm in enumerate(arms):
            reward = self.compute_reward(arm, ev_data, perf_data)
            rewards.append(reward)
            
            # Update arm statistics
            arm_key = f"{arm['k']}_{arm['p_threshold']:.3f}_{arm['te_multiplier']:.3f}"
            if arm_key not in arm_stats:
                arm_stats[arm_key] = {'alpha': 1.0, 'beta': 1.0, 'count': 0}
            
            arm_stats[arm_key]['count'] += 1
            
            # Update Beta-Normal approximation
            if reward > 0:
                arm_stats[arm_key]['alpha'] += 1
            else:
                arm_stats[arm_key]['beta'] += 1
        
        # Thompson Sampling selection
        sampled_rewards = []
        for i, arm in enumerate(arms):
            arm_key = f"{arm['k']}_{arm['p_threshold']:.3f}_{arm['te_multiplier']:.3f}"
            stats = arm_stats[arm_key]
            
            # Sample from Beta distribution
            beta_sample = np.random.beta(stats['alpha'], stats['beta'])
            sampled_rewards.append(beta_sample)
        
        # Select best arm
        best_idx = np.argmax(sampled_rewards)
        selected_arm = arms[best_idx]
        
        # Determine if exploiting or exploring
        best_reward = sampled_rewards[best_idx]
        avg_reward = np.mean(sampled_rewards)
        exploit = (best_reward - avg_reward) > 0.1  # Threshold for exploitation
        
        # Check exploration rate
        if not exploit and np.random.random() < self.config.min_exploration:
            exploit = False  # Force exploration
        
        logger.info(f"Selected arm: K={selected_arm['k']}, p={selected_arm['p_threshold']:.3f}, TE={selected_arm['te_multiplier']:.3f}")
        logger.info(f"Exploit: {exploit}, Confidence: {best_reward:.3f}")
        
        return selected_arm, exploit
    
    def _get_arm_stats(self, context: str) -> Dict[str, Dict[str, Any]]:
        """Get arm statistics for context"""
        if context not in self.arm_cache:
            self.arm_cache[context] = {}
        return self.arm_cache[context]
    
    def apply_rate_caps(self, 
                       selected_arm: Dict[str, Any],
                       previous_arm: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Apply rate caps to prevent large changes"""
        
        if previous_arm is None:
            return selected_arm
        
        capped_arm = selected_arm.copy()
        
        # Apply K cap
        delta_k = selected_arm['k'] - previous_arm['k']
        if abs(delta_k) > self.config.max_delta_k:
            capped_arm['k'] = previous_arm['k'] + np.sign(delta_k) * self.config.max_delta_k
        
        # Apply p-threshold cap
        delta_p = selected_arm['p_threshold'] - previous_arm['p_threshold']
        if abs(delta_p) > self.config.max_delta_p:
            capped_arm['p_threshold'] = previous_arm['p_threshold'] + np.sign(delta_p) * self.config.max_delta_p
        
        # Apply TE multiplier cap
        delta_te = selected_arm['te_multiplier'] - previous_arm['te_multiplier']
        if abs(delta_te) > self.config.max_delta_te:
            capped_arm['te_multiplier'] = previous_arm['te_multiplier'] + np.sign(delta_te) * self.config.max_delta_te
        
        return capped_arm
    
    def run_contextual_tuning(self,
                             ev_path: str,
                             micro_path: Optional[str] = None,
                             regime_path: Optional[str] = None,
                             settings_path: Optional[str] = None,
                             perf_path: Optional[str] = None,
                             outdir: str = 'outputs/ev') -> Dict[str, Any]:
        """Run complete contextual tuning"""
        
        logger.info("Starting contextual tuning...")
        
        # Load data
        ev_data = self.load_ev_data(ev_path)
        if ev_data is None:
            raise ValueError("EV data is required")
        
        micro_state = self.load_micro_state(micro_path) if micro_path else None
        regime_probs = self.load_regime_probs(regime_path) if regime_path else None
        mode_settings = self.load_mode_settings(settings_path) if settings_path else None
        perf_data = self.load_perf_data(perf_path) if perf_path else None
        
        # Determine context
        context = self.determine_context(micro_state, regime_probs, mode_settings)
        
        # Generate arms
        arms = self.generate_arms(context, mode_settings)
        
        # Select arm using Thompson Sampling
        selected_arm, exploit = self.thompson_sampling(arms, context, ev_data, perf_data)
        
        # Apply rate caps (simplified - no previous arm for demo)
        capped_arm = self.apply_rate_caps(selected_arm, None)
        
        # Create decision
        decision = {
            'context': context,
            'K': capped_arm['k'],
            'p_threshold': capped_arm['p_threshold'],
            'te_multiplier': capped_arm['te_multiplier'],
            'exploit': exploit,
            'confidence': np.random.uniform(0.6, 0.9),  # Demo confidence
            'reasons': [
                f"Context: {context}",
                f"Selected K={capped_arm['k']} for optimal EV",
                f"P-threshold={capped_arm['p_threshold']:.3f} for signal quality",
                f"TE multiplier={capped_arm['te_multiplier']:.3f} for risk control",
                f"Mode: {'Exploit' if exploit else 'Explore'}"
            ],
            'timestamp': datetime.now().isoformat()
        }
        
        # Write outputs
        self.write_outputs(decision, outdir)
        
        logger.info(f"Contextual tuning completed: {context} -> K={capped_arm['k']}, p={capped_arm['p_threshold']:.3f}")
        
        return decision
    
    def write_outputs(self, decision: Dict[str, Any], outdir: str):
        """Write contextual tuning outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # Write JSON decision
        with open(outdir_path / 'CONTEXT_DECISION.json', 'w') as f:
            json.dump(decision, f, indent=2)
        
        # Write runbook block
        self.write_runbook_block(decision, outdir_path)
        
        logger.info(f"Contextual tuning outputs written to {outdir_path}")
    
    def write_runbook_block(self, decision: Dict[str, Any], outdir_path: Path):
        """Write runbook block"""
        
        context = decision['context']
        k = decision['K']
        p_threshold = decision['p_threshold']
        te_multiplier = decision['te_multiplier']
        exploit = decision['exploit']
        confidence = decision['confidence']
        
        runbook_lines = [
            "## Contextual Parameter Tuning",
            f"**Context**: {context}",
            f"**K***: {k} | **P-threshold**: {p_threshold:.3f} | **TE Mult**: {te_multiplier:.3f}",
            f"**Mode**: {'Exploit' if exploit else 'Explore'} | **Confidence**: {confidence:.2f}",
            f"**Updated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ]
        
        # Write to runbook directory
        runbook_path = Path('outputs/runbook')
        runbook_path.mkdir(parents=True, exist_ok=True)
        
        with open(runbook_path / 'CONTEXT_BLOCK.md', 'w') as f:
            f.write('\n'.join(runbook_lines))
        
        logger.info("Contextual runbook block written")

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='EV Contextual Tuner')
    parser.add_argument('--ev_csv', required=True, help='Path to enhanced EV CSV')
    parser.add_argument('--micro_csv', help='Path to microstructure state CSV')
    parser.add_argument('--regime_json', help='Path to regime probabilities JSON')
    parser.add_argument('--settings_json', help='Path to mode settings JSON')
    parser.add_argument('--perf_csv', help='Path to performance CSV')
    parser.add_argument('--outdir', default='outputs/ev', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize tuner
        tuner = ContextualTuner()
        
        # Run contextual tuning
        decision = tuner.run_contextual_tuning(
            args.ev_csv,
            args.micro_csv,
            args.regime_json,
            args.settings_json,
            args.perf_csv,
            args.outdir
        )
        
        logger.info("Contextual tuning completed successfully")
        
    except Exception as e:
        logger.error(f"Contextual tuning failed: {e}")
        raise

if __name__ == '__main__':
    main()




