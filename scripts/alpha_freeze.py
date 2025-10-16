"""
Alpha Freeze - stops parameter changes once ≥15% YoY target reached.

If yoy_runrate_gate PASS and all timing gates PASS for 10/14 days, stop auto-sweeps.
Only allow patches tagged 'execution_cost' or 'universe_breadth'.
"""
import json
import pathlib
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import pandas as pd

logger = logging.getLogger(__name__)

class AlphaFreezeManager:
    """
    Manages alpha freeze state to prevent over-optimization once target is reached.
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize alpha freeze manager."""
        self.config = config or self._get_default_config()
        self.artifacts_dir = pathlib.Path("artifacts")
        self.freeze_state_file = self.artifacts_dir / "alpha_freeze_state.json"
        self.freeze_log_file = self.artifacts_dir / "alpha_freeze_log.jsonl"
        
        logger.info("AlphaFreezeManager initialized")
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Get default configuration."""
        return {
            'alpha_freeze': {
                'target_yoy_runrate': 0.15,  # 15% YoY target
                'min_pass_days': 10,         # Minimum days with PASS
                'evaluation_window': 14,     # Days to evaluate
                'allowed_patch_types': ['execution_cost', 'universe_breadth'],
                'freeze_cooldown_days': 7,   # Days before allowing unfreeze
                'save_state': True
            }
        }
    
    def _load_freeze_state(self) -> Dict[str, Any]:
        """Load current freeze state."""
        if not self.freeze_state_file.exists():
            return self._get_default_state()
        
        try:
            with open(self.freeze_state_file, 'r') as f:
                state = json.load(f)
            logger.info("Loaded alpha freeze state")
            return state
        except Exception as e:
            logger.error(f"Failed to load freeze state: {e}")
            return self._get_default_state()
    
    def _get_default_state(self) -> Dict[str, Any]:
        """Get default freeze state."""
        return {
            'is_frozen': False,
            'freeze_date': None,
            'unfreeze_date': None,
            'consecutive_pass_days': 0,
            'last_evaluation_date': None,
            'freeze_reason': None,
            'unfreeze_reason': None
        }
    
    def _save_freeze_state(self, state: Dict[str, Any]):
        """Save freeze state to file."""
        if self.config['alpha_freeze']['save_state']:
            try:
                self.artifacts_dir.mkdir(parents=True, exist_ok=True)
                with open(self.freeze_state_file, 'w') as f:
                    json.dump(state, f, indent=2)
                logger.info("Saved alpha freeze state")
            except Exception as e:
                logger.error(f"Failed to save freeze state: {e}")
    
    def _load_freeze_log(self, lookback_days: int) -> pd.DataFrame:
        """
        Load freeze evaluation log.
        
        Args:
            lookback_days: Number of days to look back
            
        Returns:
            DataFrame with freeze log entries
        """
        if not self.freeze_log_file.exists():
            return pd.DataFrame()
        
        try:
            # Read JSONL file
            entries = []
            with open(self.freeze_log_file, 'r') as f:
                for line in f:
                    if line.strip():
                        entries.append(json.loads(line))
            
            if not entries:
                return pd.DataFrame()
            
            df = pd.DataFrame(entries)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            
            # Filter to lookback period
            cutoff_date = datetime.now() - timedelta(days=lookback_days)
            df = df[df['timestamp'] >= cutoff_date]
            
            logger.info(f"Loaded {len(df)} freeze log entries")
            return df
            
        except Exception as e:
            logger.error(f"Failed to load freeze log: {e}")
            return pd.DataFrame()
    
    def _log_freeze_evaluation(self, evaluation_date: str, 
                              yoy_runrate_pass: bool, 
                              timing_gates_pass: bool,
                              overall_pass: bool):
        """Log freeze evaluation result."""
        try:
            log_entry = {
                'timestamp': evaluation_date,
                'yoy_runrate_pass': yoy_runrate_pass,
                'timing_gates_pass': timing_gates_pass,
                'overall_pass': overall_pass,
                'evaluation_date': evaluation_date
            }
            
            self.artifacts_dir.mkdir(parents=True, exist_ok=True)
            with open(self.freeze_log_file, 'a') as f:
                f.write(json.dumps(log_entry) + '\n')
            
            logger.debug(f"Logged freeze evaluation: {log_entry}")
            
        except Exception as e:
            logger.error(f"Failed to log freeze evaluation: {e}")
    
    def evaluate_freeze_conditions(self) -> Dict[str, Any]:
        """
        Evaluate whether freeze conditions are met.
        
        Returns:
            Dictionary with evaluation results
        """
        logger.info("Evaluating alpha freeze conditions")
        
        # Load freeze log
        log_df = self._load_freeze_log(self.config['alpha_freeze']['evaluation_window'])
        
        if log_df.empty:
            logger.warning("No freeze log data available")
            return {
                'can_freeze': False,
                'reason': 'No evaluation data available',
                'consecutive_pass_days': 0,
                'total_evaluations': 0
            }
        
        # Check consecutive pass days
        consecutive_pass_days = 0
        for _, row in log_df.sort_values('timestamp', ascending=False).iterrows():
            if row['overall_pass']:
                consecutive_pass_days += 1
            else:
                break
        
        # Determine if freeze conditions are met
        min_pass_days = self.config['alpha_freeze']['min_pass_days']
        can_freeze = consecutive_pass_days >= min_pass_days
        
        reason = (f"Consecutive pass days: {consecutive_pass_days}/{min_pass_days}" 
                 if not can_freeze else "Freeze conditions met")
        
        evaluation_result = {
            'can_freeze': can_freeze,
            'reason': reason,
            'consecutive_pass_days': consecutive_pass_days,
            'total_evaluations': len(log_df),
            'evaluation_window_days': self.config['alpha_freeze']['evaluation_window'],
            'target_yoy_runrate': self.config['alpha_freeze']['target_yoy_runrate']
        }
        
        logger.info(f"Freeze evaluation: {reason}")
        return evaluation_result
    
    def check_patch_allowed(self, patch_type: Optional[str] = None) -> Dict[str, Any]:
        """
        Check if a patch is allowed given current freeze state.
        
        Args:
            patch_type: Type of patch being applied
            
        Returns:
            Dictionary with permission result
        """
        state = self._load_freeze_state()
        
        if not state['is_frozen']:
            return {
                'allowed': True,
                'reason': 'System not frozen'
            }
        
        # Check if patch type is allowed
        allowed_types = self.config['alpha_freeze']['allowed_patch_types']
        
        if patch_type and patch_type in allowed_types:
            return {
                'allowed': True,
                'reason': f'Patch type "{patch_type}" is allowed during freeze'
            }
        elif patch_type:
            return {
                'allowed': False,
                'reason': f'Patch type "{patch_type}" not allowed during freeze. Allowed: {allowed_types}'
            }
        else:
            return {
                'allowed': False,
                'reason': 'No patch type specified and system is frozen'
            }
    
    def freeze_system(self, reason: str = "Target YoY runrate achieved"):
        """Freeze the system to prevent further parameter changes."""
        state = self._load_freeze_state()
        
        if state['is_frozen']:
            logger.info("System already frozen")
            return
        
        state['is_frozen'] = True
        state['freeze_date'] = datetime.now().isoformat()
        state['freeze_reason'] = reason
        
        self._save_freeze_state(state)
        
        logger.info(f"🔒 System frozen: {reason}")
    
    def unfreeze_system(self, reason: str = "Manual unfreeze"):
        """Unfreeze the system to allow parameter changes."""
        state = self._load_freeze_state()
        
        if not state['is_frozen']:
            logger.info("System not frozen")
            return
        
        # Check cooldown period
        if state['freeze_date']:
            freeze_date = datetime.fromisoformat(state['freeze_date'])
            cooldown_days = self.config['alpha_freeze']['freeze_cooldown_days']
            
            if datetime.now() - freeze_date < timedelta(days=cooldown_days):
                logger.warning(f"Unfreeze blocked: {cooldown_days} day cooldown period")
                return
        
        state['is_frozen'] = False
        state['unfreeze_date'] = datetime.now().isoformat()
        state['unfreeze_reason'] = reason
        state['consecutive_pass_days'] = 0
        
        self._save_freeze_state(state)
        
        logger.info(f"🔓 System unfrozen: {reason}")
    
    def get_freeze_status(self) -> Dict[str, Any]:
        """Get current freeze status."""
        state = self._load_freeze_state()
        evaluation = self.evaluate_freeze_conditions()
        
        return {
            'is_frozen': state['is_frozen'],
            'freeze_date': state['freeze_date'],
            'freeze_reason': state['freeze_reason'],
            'unfreeze_date': state['unfreeze_date'],
            'unfreeze_reason': state['unfreeze_reason'],
            'consecutive_pass_days': state['consecutive_pass_days'],
            'evaluation': evaluation,
            'allowed_patch_types': self.config['alpha_freeze']['allowed_patch_types']
        }
    
    def auto_evaluate_and_freeze(self, yoy_runrate_pass: bool, timing_gates_pass: bool):
        """
        Automatically evaluate and freeze/unfreeze based on current performance.
        
        Args:
            yoy_runrate_pass: Whether YoY runrate gate passed
            timing_gates_pass: Whether timing gates passed
        """
        overall_pass = yoy_runrate_pass and timing_gates_pass
        evaluation_date = datetime.now().isoformat()
        
        # Log evaluation
        self._log_freeze_evaluation(evaluation_date, yoy_runrate_pass, timing_gates_pass, overall_pass)
        
        # Evaluate freeze conditions
        evaluation = self.evaluate_freeze_conditions()
        
        state = self._load_freeze_state()
        
        if evaluation['can_freeze'] and not state['is_frozen']:
            self.freeze_system(f"Auto-freeze: {evaluation['consecutive_pass_days']} consecutive pass days")
        elif not evaluation['can_freeze'] and state['is_frozen']:
            # Consider unfreezing if performance degrades
            if state['consecutive_pass_days'] == 0:
                self.unfreeze_system("Auto-unfreeze: Performance degraded")
        
        # Update consecutive pass days
        if overall_pass:
            state['consecutive_pass_days'] += 1
        else:
            state['consecutive_pass_days'] = 0
        
        state['last_evaluation_date'] = evaluation_date
        self._save_freeze_state(state)

def demo_alpha_freeze():
    """Demo the alpha freeze functionality."""
    logging.basicConfig(level=logging.INFO)
    
    print("🔒 Alpha Freeze Manager Demo")
    print("=" * 35)
    
    freeze_manager = AlphaFreezeManager()
    
    # Simulate evaluation over time
    print("\nSimulating freeze evaluation over 14 days...")
    
    for day in range(14):
        # Simulate performance (getting better over time)
        yoy_pass = day >= 8  # Start passing YoY gate after day 8
        timing_pass = day >= 6  # Start passing timing gates after day 6
        
        freeze_manager.auto_evaluate_and_freeze(yoy_pass, timing_pass)
        
        status = freeze_manager.get_freeze_status()
        print(f"Day {day+1:2d}: YoY={yoy_pass}, Timing={timing_pass}, "
              f"Frozen={status['is_frozen']}, Consecutive={status['consecutive_pass_days']}")
    
    # Show final status
    final_status = freeze_manager.get_freeze_status()
    print(f"\nFinal Status:")
    print(f"  Frozen: {final_status['is_frozen']}")
    print(f"  Freeze Date: {final_status['freeze_date']}")
    print(f"  Freeze Reason: {final_status['freeze_reason']}")
    print(f"  Consecutive Pass Days: {final_status['consecutive_pass_days']}")
    
    # Test patch permission
    print(f"\nPatch Permission Tests:")
    for patch_type in ['timing_threshold', 'execution_cost', 'universe_breadth', None]:
        permission = freeze_manager.check_patch_allowed(patch_type)
        print(f"  {patch_type or 'No type'}: {'✅' if permission['allowed'] else '❌'} - {permission['reason']}")
    
    print("\n✅ Alpha Freeze Demo Complete!")

if __name__ == "__main__":
    demo_alpha_freeze()














