#!/usr/bin/env python3
"""
Guardrail Engine
================

Drop-in guardrail layer that provides "I've got your back" logic
for autonomous operation without requiring on-call intervention.
"""

from dataclasses import dataclass
from pathlib import Path
import json
import datetime as dt
import yaml
import logging
import hashlib
import csv

logger = logging.getLogger(__name__)


@dataclass
class GuardResult:
    """Result from guardrail engine check."""
    decision: str           # "CONTINUE" | "MONITOR" | "PAUSE"
    reasons: list           # list[str]
    remedies: list          # list[str]
    policy_version: str


class GuardrailEngine:
    """
    Guardrail engine that provides pre-trade fences, in-day sentries,
    and post-close audit functionality.
    """
    
    def __init__(self, policy_path="config/guards_policy.yaml", allow_drift=False, override_reason=None):
        """Initialize guardrail engine with policy."""
        self.policy_path = policy_path
        self.override_reason = override_reason
        try:
            self.policy = yaml.safe_load(Path(policy_path).read_text())
            self.allow_drift = allow_drift
            self._validate_policy_hash()
            self.reasons = []
            self.remedies = []
        except Exception as e:
            logger.error(f"Error loading guardrail policy: {e}")
            # Fallback to safe defaults
            self.policy = {
                "version": 1,
                "flow": {"min_candidates": 3, "min_pass_rate_pct": 5},
                "edge": {"ir20d_min": 0.0, "ir20d_consecutive": 3},
                "risk": {"realized_vol_target": [0.10, 0.15], "max_gross": 1.0, "offside_ok": False},
                "costs": {"bps_baseline": 30, "bps_tolerance_pct": 0.25},
                "breadth": {"risk_on": 0.55, "risk_off": 0.30, "hysteresis_days": 2},
                "trade_rules": {"max_gap_atr": 0.6, "allow_new_in_risk_off": False},
                "limits": {"name_cap": 0.10, "sector_cap": 0.35, "adv_cap": 0.10},
                "safety": {"require_fresh_data_days": 3, "require_coverage_pct": 95, "require_no_nans_on_passers": True}
            }
            self.allow_drift = True  # Allow drift in fallback mode
            self.reasons = []
            self.remedies = []

    def _validate_policy_hash(self):
        """Validate policy hash to prevent drift."""
        if not self.allow_drift and "frozen_hash" in self.policy:
            expected_hash = self.policy["frozen_hash"]
            # Calculate current hash
            policy_text = Path(self.policy_path).read_text()
            current_hash = hashlib.sha256(policy_text.encode()).hexdigest()[:32]
            
            if current_hash != expected_hash:
                raise ValueError(f"Policy hash mismatch: expected {expected_hash}, got {current_hash}. Use --allow-drift to override.")

    def _fail(self, msg, remedy=None):
        """Add a failure reason and optional remedy."""
        self.reasons.append(f"FAIL: {msg}")
        if remedy:
            self.remedies.append(remedy)

    def _warn(self, msg, remedy=None):
        """Add a warning reason and optional remedy."""
        self.reasons.append(f"WARN: {msg}")
        if remedy:
            self.remedies.append(remedy)

    def run(self, snapshot, kpis, candidates, breadth_state, trace_meta):
        """
        Run guardrail checks and return decision.
        
        Args:
            snapshot: Daily snapshot data
            kpis: Key performance indicators
            candidates: Candidate information
            breadth_state: Market breadth state
            trace_meta: Trace metadata
            
        Returns:
            GuardResult with decision and reasons
        """
        p = self.policy
        
        # Reset for this run
        self.reasons = []
        self.remedies = []
        
        # Safety checks
        fresh_days = trace_meta.get("fresh_days", 0)
        coverage_pct = trace_meta.get("coverage_pct", 0)
        
        if (fresh_days > p["safety"]["require_fresh_data_days"] or 
            coverage_pct < p["safety"]["require_coverage_pct"]):
            self._fail("stale/insufficient data", "rerun EOD+10m; verify feed & calendar")

        if (p["safety"]["require_no_nans_on_passers"] and 
            snapshot.get("nan_passers", 0) > 0):
            self._fail("NaNs on passers", "recompute indicators; block orders")

        # Flow checks
        candidate_count = candidates.get("count", 0)
        if candidate_count < p["flow"]["min_candidates"]:
            self._warn("low candidates", "enable adaptive volume gate; allow candidate fallback")

        pass_rate_pct = kpis.get("pass_rate_pct", 0)
        if pass_rate_pct < p["flow"]["min_pass_rate_pct"]:
            self._warn("low pass-rate", "loosen vol_thr adaptively (60th pct)")

        # Edge checks
        ir20d_neg_consec = kpis.get("ir20d_neg_consec", 0)
        if ir20d_neg_consec >= p["edge"]["ir20d_consecutive"]:
            self._fail("IR20D < 0 for N checks", "kill-switch -> run diagnostics bundle")

        # Risk & costs checks
        realized_vol = kpis.get("realized_vol", 0)
        vol_target = p["risk"]["realized_vol_target"]
        
        # Ensure realized_vol is in decimal format (0.131 for 13.1%)
        if realized_vol > 1.0:  # Likely in percentage format
            realized_vol = realized_vol / 100.0
        
        if not (vol_target[0] <= realized_vol <= vol_target[1]):
            self._warn("vol out of band", "tighten max_scale_step or add damping")

        gross = kpis.get("gross", 0)
        offside_ok = kpis.get("offside_ok", True)
        if (gross > p["risk"]["max_gross"] or 
            (not p["risk"]["offside_ok"] and not offside_ok)):
            self._fail("gross/offside violation", "block orders; fix pipeline alignment")

        cost_bps = kpis.get("cost_bps", 0)
        bps_baseline = p["costs"]["bps_baseline"]
        bps_tolerance = p["costs"]["bps_tolerance_pct"]
        if abs(cost_bps - bps_baseline) > bps_baseline * bps_tolerance:
            self._warn("costs drift", "raise rebalance_epsilon; check ADV participation")

        # Breadth checks
        if (breadth_state == "risk_off" and 
            not p["trade_rules"]["allow_new_in_risk_off"]):
            self._warn("risk-off: new entries blocked", "exits only; keep GTD stops off")

        # Improved decision logic
        # CONTINUE = no REDs and <=1 YELLOW
        # MONITOR = no REDs and >1 YELLOW  
        # PAUSE = any REDs (with debounce for IR20D)
        
        fail_count = sum(1 for r in self.reasons if r.startswith("FAIL"))
        warn_count = sum(1 for r in self.reasons if r.startswith("WARN"))
        
        # PAUSE debounce: IR20D failure needs additional red flag
        ir20d_fail = any("IR20D" in r for r in self.reasons if r.startswith("FAIL"))
        other_fails = fail_count - (1 if ir20d_fail else 0)
        
        if fail_count > 0 and (not ir20d_fail or other_fails > 0):
            decision = "PAUSE"
        elif fail_count > 0 and ir20d_fail and other_fails == 0:
            decision = "MONITOR"  # IR20D only failure -> MONITOR (debounced)
        elif warn_count <= 1:
            decision = "CONTINUE"
        else:
            decision = "MONITOR"

        # Handle manual override
        if self.override_reason:
            decision = "CONTINUE"  # Override always allows continuation
            self.reasons.append(f"OVERRIDE: {self.override_reason}")
            logger.warning(f"Manual override applied: {self.override_reason}")
        
        # Calculate SLO snapshots
        slo_ok = self._calculate_slo_snapshots(kpis, candidates, breadth_state)
        
        # Create result
        out = GuardResult(
            decision=decision,
            reasons=self.reasons,
            remedies=list(dict.fromkeys(self.remedies)),  # Remove duplicates
            policy_version=str(self.policy.get("version", "1"))
        )
        
        # Write audit log
        try:
            stamp = dt.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            Path("results").mkdir(exist_ok=True)
            audit_file = Path(f"results/guardrail_decision_{stamp}.json")
            
            audit_data = {
                "timestamp": dt.datetime.utcnow().isoformat(),
                "decision": out.decision,
                "reasons": out.reasons,
                "remedies": out.remedies,
                "policy_version": out.policy_version,
                "policy_hash": self.policy.get("frozen_hash", "unknown"),
                "override_reason": self.override_reason,
                "slo_ok": slo_ok,
                "snapshot": snapshot,
                "kpis": kpis,
                "candidates": candidates,
                "breadth_state": breadth_state,
                "trace_meta": trace_meta
            }
            
            audit_file.write_text(json.dumps(audit_data, indent=2, ensure_ascii=True))
            logger.info(f"Guardrail decision logged: {audit_file}")
            
            # Write reason counters CSV
            self._write_reason_counters_csv(out.decision, out.reasons, stamp)
            
        except Exception as e:
            logger.error(f"Error writing guardrail audit: {e}")
        
        return out

    def _calculate_slo_snapshots(self, kpis, candidates, breadth_state):
        """Calculate SLO status booleans for quick eyeballing."""
        p = self.policy
        
        # Edge SLO: IR20D >= 0
        edge_ok = kpis.get("ir20d", 0) >= p["edge"]["ir20d_min"]
        
        # Risk SLO: realized vol in band, gross <= max
        realized_vol = kpis.get("realized_vol", 0)
        if realized_vol > 1.0:  # Convert percentage to decimal
            realized_vol = realized_vol / 100.0
        vol_target = p["risk"]["realized_vol_target"]
        risk_ok = (vol_target[0] <= realized_vol <= vol_target[1] and 
                  kpis.get("gross", 0) <= p["risk"]["max_gross"])
        
        # Cost SLO: within tolerance
        cost_bps = kpis.get("cost_bps", 0)
        bps_baseline = p["costs"]["bps_baseline"]
        bps_tolerance = p["costs"]["bps_tolerance_pct"]
        cost_ok = abs(cost_bps - bps_baseline) <= bps_baseline * bps_tolerance
        
        # Flow SLO: candidates and pass-rate
        flow_ok = (candidates.get("count", 0) >= p["flow"]["min_candidates"] and
                  kpis.get("pass_rate_pct", 0) >= p["flow"]["min_pass_rate_pct"])
        
        # Health SLO: no invariant breaches
        health_ok = (not any(r.startswith("FAIL") for r in self.reasons))
        
        return {
            "edge": bool(edge_ok),
            "risk": bool(risk_ok),
            "cost": bool(cost_ok),
            "flow": bool(flow_ok),
            "health": bool(health_ok)
        }

    def _write_reason_counters_csv(self, decision, reasons, timestamp):
        """Write daily reason counters to CSV for trend analysis."""
        try:
            csv_file = Path("results/guardrail_reasons.csv")
            date_str = dt.datetime.utcnow().strftime("%Y-%m-%d")
            
            warnings_list = [r for r in reasons if r.startswith("WARN")]
            reds_list = [r for r in reasons if r.startswith("FAIL")]
            
            # Check if file exists to determine if we need headers
            file_exists = csv_file.exists()
            
            with open(csv_file, 'a', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                if not file_exists:
                    writer.writerow(['date', 'decision', 'warnings_list', 'reds_list'])
                
                writer.writerow([
                    date_str,
                    decision,
                    '; '.join(warnings_list),
                    '; '.join(reds_list)
                ])
                
        except Exception as e:
            logger.error(f"Error writing reason counters CSV: {e}")


def apply_flow_nudge(candidates, policy):
    """
    Apply flow nudge if candidates < min_candidates.
    
    Args:
        candidates: Candidate information
        policy: Guardrail policy
        
    Returns:
        Updated candidate information
    """
    min_candidates = policy["flow"]["min_candidates"]
    fallback_min = policy["flow"]["fallback_min_candidates"]
    
    if candidates.get("count", 0) < min_candidates:
        logger.warning(f"Flow nudge applied: {candidates['count']} < {min_candidates}")
        
        # Auto-enable adaptive volume gate and candidate fallback
        candidates["adaptive_volume_gate"] = True
        candidates["candidate_fallback"] = True
        candidates["fallback_min_candidates"] = fallback_min
        
        logger.info("Flow nudge: enabled adaptive volume gate and candidate fallback")
    
    return candidates


def apply_gap_nuke(orders, policy):
    """
    Apply gap nuke: drop any name where gap_open_to_entry > 0.5*ATR.
    
    Args:
        orders: List of orders
        policy: Guardrail policy
        
    Returns:
        Filtered orders
    """
    max_gap_atr = policy["trade_rules"]["max_gap_atr"]
    
    filtered_orders = []
    nuked_count = 0
    
    for order in orders:
        gap_atr = order.get("gap_open_to_entry_atr", 0)
        
        if gap_atr > max_gap_atr:
            logger.warning(f"Gap nuke: {order.get('symbol', 'unknown')} gap={gap_atr:.3f} > {max_gap_atr}")
            nuked_count += 1
        else:
            filtered_orders.append(order)
    
    if nuked_count > 0:
        logger.info(f"Gap nuke applied: {nuked_count} orders dropped due to excessive gap")
    
    return filtered_orders


def main():
    """Test the guardrail engine."""
    # Create test data
    snapshot = {
        "nan_passers": 0,
        "latest_trading_day": "2025-10-21"
    }
    
    kpis = {
        "pass_rate_pct": 8.0,
        "ir20d_neg_consec": 0,
        "realized_vol": 0.12,
        "gross": 0.8,
        "offside_ok": True,
        "cost_bps": 35
    }
    
    candidates = {
        "count": 3,
        "tier_a_count": 1
    }
    
    breadth_state = "chop"
    
    trace_meta = {
        "fresh_days": 1,
        "coverage_pct": 100
    }
    
    # Run guardrail engine
    engine = GuardrailEngine()
    result = engine.run(snapshot, kpis, candidates, breadth_state, trace_meta)
    
    print("Guardrail Engine Test")
    print("=" * 50)
    print(f"Decision: {result.decision}")
    print(f"Policy Version: {result.policy_version}")
    print()
    print("Reasons:")
    for reason in result.reasons:
        print(f"  - {reason}")
    print()
    print("Remedies:")
    for remedy in result.remedies:
        print(f"  - {remedy}")


if __name__ == "__main__":
    main()
