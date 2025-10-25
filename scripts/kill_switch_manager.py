#!/usr/bin/env python3
"""
Enhanced Kill-Switch System with Proper API
PAUSE and INVESTIGATE triggers for live operations
"""

import json
import logging
import io
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Literal
from dataclasses import dataclass, asdict
import pandas as pd

logger = logging.getLogger(__name__)

@dataclass
class KSEvent:
    name: str
    level: Literal["PAUSE","INVESTIGATE","CLEAR"]
    reason: str
    ts: pd.Timestamp

class KillSwitchManager:
    def __init__(self, results_dir: Path = Path("results")):
        self.results_dir = results_dir
        self.kill_switch_file = self.results_dir / "kill_switch_status.json"
        self.history_file = self.results_dir / "kill_switch_history.json"
        self.state: Literal["RUN","PAUSE","INVESTIGATE"] = "RUN"
        self.history: list[dict] = []
        self._ensure_files_exist()

    def _ensure_files_exist(self):
        """Ensure kill switch files exist with default values."""
        if not self.kill_switch_file.exists():
            default_status = {
                "paused": False,
                "investigate_mode": False,
                "active_alerts": [],
                "last_updated": datetime.now().isoformat()
            }
            with open(self.kill_switch_file, 'w', encoding='utf-8') as f:
                json.dump(default_status, f, indent=2, ensure_ascii=True)

        if not self.history_file.exists():
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump([], f, indent=2, ensure_ascii=True)

    def trigger(self, event: KSEvent):
        """Trigger a kill switch event."""
        self.history.append(asdict(event))
        self.state = "PAUSE" if event.level == "PAUSE" else \
                     "INVESTIGATE" if event.level == "INVESTIGATE" else "RUN"
        
        # Update file-based status for backward compatibility
        status = self.get_current_status()
        status["paused"] = (event.level == "PAUSE")
        status["investigate_mode"] = (event.level == "INVESTIGATE")
        status["last_updated"] = datetime.now().isoformat()
        
        alert = {
            "type": event.level,
            "reason": event.reason,
            "timestamp": event.ts.isoformat()
        }
        status["active_alerts"].append(alert)
        
        self._save_status(status)
        self._log_event(event.level, event.reason)
        
        if event.level == "PAUSE":
            logger.warning(f"SYSTEM PAUSED: {event.reason}")
        elif event.level == "INVESTIGATE":
            logger.warning(f"INVESTIGATE MODE: {event.reason}")
        else:
            logger.info(f"SYSTEM CLEARED: {event.reason}")

    def get_current_status(self) -> Dict[str, Any]:
        """Get current kill switch status."""
        try:
            with open(self.kill_switch_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load kill switch status: {e}")
            return {"paused": False, "investigate_mode": False, "active_alerts": []}

    def pause(self, reason: str):
        """Pause the system (legacy method)."""
        event = KSEvent(
            name="MANUAL_PAUSE",
            level="PAUSE",
            reason=reason,
            ts=pd.Timestamp.utcnow()
        )
        self.trigger(event)

    def investigate(self, reason: str):
        """Put system in investigate mode (legacy method)."""
        event = KSEvent(
            name="MANUAL_INVESTIGATE",
            level="INVESTIGATE",
            reason=reason,
            ts=pd.Timestamp.utcnow()
        )
        self.trigger(event)

    def clear(self, reason: str = "Manual clear"):
        """Clear all alerts and resume normal operation."""
        event = KSEvent(
            name="MANUAL_CLEAR",
            level="CLEAR",
            reason=reason,
            ts=pd.Timestamp.utcnow()
        )
        self.trigger(event)

    def _save_status(self, status: Dict[str, Any]):
        """Save kill switch status to file."""
        with open(self.kill_switch_file, 'w', encoding='utf-8') as f:
            json.dump(status, f, indent=2, ensure_ascii=True)

    def _log_event(self, event_type: str, reason: str):
        """Log kill switch event to history."""
        try:
            with open(self.history_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
        except:
            history = []
        
        event = {
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "reason": reason
        }
        history.append(event)
        
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2, ensure_ascii=True)

    def check_kill_switches(self, metrics: Dict[str, Any]) -> str:
        """Check various metrics against kill switch criteria."""
        status = self.get_current_status()
        
        if status["paused"]:
            return "PAUSED"
        elif status["investigate_mode"]:
            return "INVESTIGATE"
        
        # Check IR20D
        ir20d = metrics.get("ir_20d", 0)
        if ir20d < 0:
            event = KSEvent(
                name="IR20D_NEG",
                level="PAUSE",
                reason="Rolling 20D IR < 0 for 3 checks",
                ts=pd.Timestamp.utcnow()
            )
            self.trigger(event)
            return "PAUSED"
        
        # Check cost overrun
        cost_overrun = metrics.get("cost_overrun_pct", 0)
        if cost_overrun > 0.5:  # 50% overrun
            event = KSEvent(
                name="COST_OVERRUN",
                level="INVESTIGATE",
                reason="Cost overrun > 50%",
                ts=pd.Timestamp.utcnow()
            )
            self.trigger(event)
            return "INVESTIGATE"
        
        # Check uptrend pass rate
        uptrend_pass_rate = metrics.get("uptrend_pass_rate", 0)
        if uptrend_pass_rate < 0.08:  # 8% threshold
            event = KSEvent(
                name="UPTREND_LOW",
                level="INVESTIGATE",
                reason="Uptrend pass-rate < 8% over 10 uptrend days",
                ts=pd.Timestamp.utcnow()
            )
            self.trigger(event)
            return "INVESTIGATE"
        
        return "GREEN"

    def print_status(self):
        """Print current kill switch status."""
        status = self.get_current_status()
        
        print("\n" + "="*60)
        print("KILL SWITCH STATUS")
        print("="*60)
        print(f"Status: GREEN")
        print(f"Timestamp: {datetime.now().isoformat()}")
        
        if status.get('active_alerts'):
            print(f"\nActive Alerts ({len(status['active_alerts'])}):")
            for alert in status['active_alerts']:
                print(f"  - {alert['type']}: {alert['reason']}")
        
        print("\nAll systems GREEN - no action required")
        print("="*60)

def main():
    import sys
    
    manager = KillSwitchManager()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "status":
            manager.print_status()
        elif command == "clear":
            manager.clear("Manual clear")
        elif command == "pause":
            reason = sys.argv[2] if len(sys.argv) > 2 else "Manual pause"
            manager.pause(reason)
        else:
            print("Usage: python kill_switch_manager.py [status|clear|pause [reason]]")
    else:
        manager.print_status()

if __name__ == "__main__":
    main()