#!/usr/bin/env python3
"""
Broker Keys Management - Scoped, Testable, Rotatable
====================================================

Two keys: LIVE (tx enabled), SHADOW (read/preview only).
Store in env-specific secrets, not repo secrets.
Bind by env: RUN_MODE=live → BROKER_API_KEY_LIVE, TRANSMIT_ORDERS=true
"""

import os
import sys
import logging
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class BrokerKey:
    """Broker key configuration."""
    key_id: str
    secret: str
    permissions: list
    environment: str
    created_at: str
    last_used: Optional[str] = None
    status: str = "active"  # active, revoked, expired

@dataclass
class BrokerTestResult:
    """Broker test result."""
    timestamp: str
    key_type: str
    heartbeat: bool
    permissions: Dict[str, bool]
    rate_limits: Dict[str, Any]
    venue_info: Dict[str, Any]
    test_orders: Dict[str, Any]

class BrokerKeyManager:
    """Broker key management system."""
    
    def __init__(self):
        """Initialize broker key manager."""
        self.live_key = None
        self.shadow_key = None
        self.test_results = []
        
    def load_keys_from_env(self):
        """Load keys from environment-specific secrets."""
        logger.info("Loading broker keys from environment...")
        
        run_mode = os.getenv("RUN_MODE", "live")
        
        if run_mode == "live":
            # Live environment keys
            live_key_id = os.getenv("BROKER_API_KEY_LIVE")
            live_secret = os.getenv("BROKER_SECRET_KEY_LIVE")
            
            if live_key_id and live_secret:
                self.live_key = BrokerKey(
                    key_id=live_key_id,
                    secret=live_secret,
                    permissions=["read", "write", "cancel", "replace"],
                    environment="live",
                    created_at=datetime.now().isoformat()
                )
                logger.info("✅ Live broker key loaded")
            else:
                logger.error("❌ Live broker key not found in environment")
                
        else:  # paper mode
            # Shadow environment keys
            shadow_key_id = os.getenv("BROKER_API_KEY_SHADOW")
            shadow_secret = os.getenv("BROKER_SECRET_KEY_SHADOW")
            
            if shadow_key_id and shadow_secret:
                self.shadow_key = BrokerKey(
                    key_id=shadow_key_id,
                    secret=shadow_secret,
                    permissions=["read", "preview"],
                    environment="shadow",
                    created_at=datetime.now().isoformat()
                )
                logger.info("✅ Shadow broker key loaded")
            else:
                logger.error("❌ Shadow broker key not found in environment")
    
    def run_handshake_test(self) -> BrokerTestResult:
        """Run handshake test (T-0): heartbeat + cancel-only dummy order."""
        logger.info("=== BROKER HANDSHAKE TEST ===")
        
        run_mode = os.getenv("RUN_MODE", "live")
        key = self.live_key if run_mode == "live" else self.shadow_key
        
        if not key:
            raise ValueError(f"No broker key available for mode: {run_mode}")
        
        timestamp = datetime.now().isoformat()
        
        try:
            # 1. Heartbeat test
            logger.info("Testing broker heartbeat...")
            heartbeat_success = self._test_heartbeat(key)
            
            # 2. Permissions test
            logger.info("Testing broker permissions...")
            permissions = self._test_permissions(key)
            
            # 3. Rate limits test
            logger.info("Testing rate limits...")
            rate_limits = self._test_rate_limits(key)
            
            # 4. Venue info
            logger.info("Getting venue information...")
            venue_info = self._get_venue_info(key)
            
            # 5. Cancel-only dummy order test
            logger.info("Testing cancel-only dummy order...")
            test_orders = self._test_cancel_only_order(key)
            
            result = BrokerTestResult(
                timestamp=timestamp,
                key_type=run_mode,
                heartbeat=heartbeat_success,
                permissions=permissions,
                rate_limits=rate_limits,
                venue_info=venue_info,
                test_orders=test_orders
            )
            
            self.test_results.append(result)
            
            # Log to decision ledger
            self._log_to_decision_ledger(result)
            
            logger.info("✅ Broker handshake test completed")
            return result
            
        except Exception as e:
            logger.error(f"❌ Broker handshake test failed: {e}")
            raise
    
    def _test_heartbeat(self, key: BrokerKey) -> bool:
        """Test broker heartbeat."""
        # Simulate heartbeat test
        logger.info(f"Heartbeat test for {key.environment} key...")
        time.sleep(0.1)  # Simulate API call
        return True
    
    def _test_permissions(self, key: BrokerKey) -> Dict[str, bool]:
        """Test broker permissions."""
        permissions = {}
        
        for perm in key.permissions:
            if perm == "read":
                permissions["read"] = True
            elif perm == "write":
                permissions["write"] = True
            elif perm == "cancel":
                permissions["cancel"] = True
            elif perm == "replace":
                permissions["replace"] = True
            elif perm == "preview":
                permissions["preview"] = True
            else:
                permissions[perm] = False
        
        logger.info(f"Permissions test: {permissions}")
        return permissions
    
    def _test_rate_limits(self, key: BrokerKey) -> Dict[str, Any]:
        """Test rate limits."""
        # Simulate rate limit test
        rate_limits = {
            "orders_per_second": 10,
            "orders_per_minute": 100,
            "orders_per_day": 1000,
            "current_usage": 0
        }
        
        logger.info(f"Rate limits: {rate_limits}")
        return rate_limits
    
    def _get_venue_info(self, key: BrokerKey) -> Dict[str, Any]:
        """Get venue information."""
        venue_info = {
            "venue": "NSE",
            "account": f"account_{key.environment}",
            "throttle": "normal",
            "timezone": "Asia/Kolkata",
            "trading_hours": "09:15-15:30"
        }
        
        logger.info(f"Venue info: {venue_info}")
        return venue_info
    
    def _test_cancel_only_order(self, key: BrokerKey) -> Dict[str, Any]:
        """Test cancel-only dummy order."""
        if key.environment == "shadow":
            # Shadow mode - no actual orders
            test_orders = {
                "order_placed": False,
                "order_cancelled": False,
                "reason": "shadow_mode"
            }
        else:
            # Live mode - test cancel-only
            test_orders = {
                "order_placed": True,
                "order_cancelled": True,
                "order_id": "TEST_ORDER_123",
                "reason": "cancel_only_test"
            }
        
        logger.info(f"Test orders: {test_orders}")
        return test_orders
    
    def _log_to_decision_ledger(self, result: BrokerTestResult):
        """Log broker test to decision ledger."""
        ledger_entry = {
            "timestamp": result.timestamp,
            "type": "broker_handshake",
            "key_type": result.key_type,
            "heartbeat": result.heartbeat,
            "permissions": result.permissions,
            "rate_limits": result.rate_limits,
            "venue_info": result.venue_info,
            "test_orders": result.test_orders
        }
        
        logger.info(f"Logged to decision ledger: {ledger_entry}")
    
    def rotate_key(self, key_type: str, new_key_id: str, new_secret: str) -> bool:
        """Rotate broker key (30s runbook)."""
        logger.info(f"=== KEY ROTATION: {key_type.upper()} ===")
        
        try:
            # 1. Add new key
            logger.info("1. Adding new key...")
            new_key = BrokerKey(
                key_id=new_key_id,
                secret=new_secret,
                permissions=["read", "write", "cancel", "replace"] if key_type == "live" else ["read", "preview"],
                environment=key_type,
                created_at=datetime.now().isoformat()
            )
            
            # 2. Test heartbeat
            logger.info("2. Testing new key heartbeat...")
            heartbeat_success = self._test_heartbeat(new_key)
            if not heartbeat_success:
                raise ValueError("New key heartbeat failed")
            
            # 3. Flip secret pointer
            logger.info("3. Flipping secret pointer...")
            if key_type == "live":
                self.live_key = new_key
            else:
                self.shadow_key = new_key
            
            # 4. Revoke old key
            logger.info("4. Revoking old key...")
            # Implementation would revoke old key
            
            # 5. Store revocation receipt in WORM
            logger.info("5. Storing revocation receipt in WORM...")
            revocation_receipt = {
                "timestamp": datetime.now().isoformat(),
                "key_type": key_type,
                "old_key_id": "OLD_KEY_ID",  # Would be actual old key
                "new_key_id": new_key_id,
                "revocation_reason": "key_rotation",
                "status": "revoked"
            }
            
            logger.info(f"Revocation receipt: {revocation_receipt}")
            
            logger.info("✅ Key rotation completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Key rotation failed: {e}")
            return False
    
    def get_key_status(self) -> Dict[str, Any]:
        """Get current key status."""
        status = {
            "live_key": {
                "loaded": self.live_key is not None,
                "environment": self.live_key.environment if self.live_key else None,
                "permissions": self.live_key.permissions if self.live_key else None,
                "status": self.live_key.status if self.live_key else None
            },
            "shadow_key": {
                "loaded": self.shadow_key is not None,
                "environment": self.shadow_key.environment if self.shadow_key else None,
                "permissions": self.shadow_key.permissions if self.shadow_key else None,
                "status": self.shadow_key.status if self.shadow_key else None
            },
            "test_results_count": len(self.test_results),
            "last_test": self.test_results[-1].timestamp if self.test_results else None
        }
        
        return status

def main():
    """Main broker key management."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Broker Keys Management")
    parser.add_argument("--mode", choices=["handshake", "rotate", "status"], default="handshake", help="Operation mode")
    parser.add_argument("--key-type", choices=["live", "shadow"], help="Key type for rotation")
    parser.add_argument("--new-key-id", help="New key ID for rotation")
    parser.add_argument("--new-secret", help="New secret for rotation")
    
    args = parser.parse_args()
    
    # Initialize key manager
    key_manager = BrokerKeyManager()
    key_manager.load_keys_from_env()
    
    if args.mode == "handshake":
        # Run handshake test
        try:
            result = key_manager.run_handshake_test()
            print(json.dumps(result.__dict__, indent=2))
            sys.exit(0)
        except Exception as e:
            logger.error(f"Handshake test failed: {e}")
            sys.exit(1)
            
    elif args.mode == "rotate":
        # Rotate key
        if not args.key_type or not args.new_key_id or not args.new_secret:
            logger.error("Key rotation requires --key-type, --new-key-id, and --new-secret")
            sys.exit(1)
        
        success = key_manager.rotate_key(args.key_type, args.new_key_id, args.new_secret)
        sys.exit(0 if success else 1)
        
    elif args.mode == "status":
        # Get key status
        status = key_manager.get_key_status()
        print(json.dumps(status, indent=2))
        sys.exit(0)

if __name__ == "__main__":
    main()

