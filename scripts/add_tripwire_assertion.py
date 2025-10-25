#!/usr/bin/env python3
"""
Add Tripwire Assertion for Signal Generation
============================================

Add one-line tripwire to catch pandas boolean bugs in signal generation.
"""

import sys
sys.path.append('.')

import os
import re
from pathlib import Path

def add_tripwire_to_backtest():
    """Add tripwire assertion to the guarded backtest script."""
    print("ADDING TRIPWIRE ASSERTION TO BACKTEST")
    print("=" * 50)
    
    backtest_file = Path("scripts/run_guarded_backtest.py")
    
    if not backtest_file.exists():
        print(f"[FAIL] Backtest file not found: {backtest_file}")
        return False
    
    try:
        # Read the current content
        with open(backtest_file, 'r') as f:
            content = f.read()
        
        # Look for the portfolio build section
        # Find where signals are generated and before portfolio build
        portfolio_build_pattern = r'(def build_portfolio|# Build portfolio|portfolio =)'
        
        if re.search(portfolio_build_pattern, content):
            # Add tripwire before portfolio build
            tripwire = """
        # Tripwire: Check for pandas boolean bugs
        assert len(signals) > 0, "No signals produced; check boolean filters and date alignment."
        
"""
            
            # Insert tripwire before portfolio build
            content = re.sub(
                portfolio_build_pattern,
                tripwire + r'\1',
                content,
                count=1
            )
            
            # Write back the modified content
            with open(backtest_file, 'w') as f:
                f.write(content)
            
            print(f"[OK] Tripwire assertion added to {backtest_file}")
            return True
        else:
            print(f"[WARN] Could not find portfolio build section in {backtest_file}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error adding tripwire: {e}")
        return False

def add_tripwire_to_operations():
    """Add tripwire assertion to the operations script."""
    print("\nADDING TRIPWIRE ASSERTION TO OPERATIONS")
    print("=" * 50)
    
    ops_file = Path("scripts/run_operations.py")
    
    if not ops_file.exists():
        print(f"[FAIL] Operations file not found: {ops_file}")
        return False
    
    try:
        # Read the current content
        with open(ops_file, 'r') as f:
            content = f.read()
        
        # Look for signal generation section
        signal_gen_pattern = r'(def generate_signals|# Generate signals|signals =)'
        
        if re.search(signal_gen_pattern, content):
            # Add tripwire after signal generation
            tripwire = """
        # Tripwire: Check for pandas boolean bugs
        assert len(signals) > 0, "No signals produced; check boolean filters and date alignment."
        
"""
            
            # Insert tripwire after signal generation
            content = re.sub(
                signal_gen_pattern,
                r'\1' + tripwire,
                content,
                count=1
            )
            
            # Write back the modified content
            with open(ops_file, 'w') as f:
                f.write(content)
            
            print(f"[OK] Tripwire assertion added to {ops_file}")
            return True
        else:
            print(f"[WARN] Could not find signal generation section in {ops_file}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error adding tripwire: {e}")
        return False

def create_pandas_boolean_fix_guide():
    """Create a guide for fixing pandas boolean bugs."""
    print("\nCREATING PANDAS BOOLEAN FIX GUIDE")
    print("=" * 50)
    
    guide_content = """# Pandas Boolean Bug Fix Guide
=====================================

## Common Pandas Boolean Bugs

### Symptom
"The truth value of a Series is ambiguous" -> vector boolean used in an if or and/or.

### Typical Bad Patterns -> Safe Replacements

1. **Single Series in if statement**
   ```python
   # BAD
   if df['score'] > 0.4:
   
   # GOOD
   if (df['score'] > 0.4).any():
   ```

2. **Series with and/or operators**
   ```python
   # BAD
   if a & b:  # where a,b are Series
   
   # GOOD
   if (a & b).any():
   ```

3. **Mask in if statement**
   ```python
   # BAD
   if mask:
   
   # GOOD (for last bar)
   if bool(mask.iloc[-1]):
   
   # OR (for any/all)
   if mask.any():
   if mask.all():
   ```

4. **and/or inside DataFrame filters**
   ```python
   # BAD
   df[cond1 and cond2]
   
   # GOOD
   df[(cond1) & (cond2)]
   df[(cond1) | (cond2)]
   ```

## Tripwire Assertion

Add this before portfolio build:
```python
assert len(signals) > 0, "No signals produced; check boolean filters and date alignment."
```

## Debugging Steps

1. **Check signal generation**
   - Look for pandas boolean operations
   - Verify date alignment
   - Check for NaN values

2. **Check filters**
   - Ensure all conditions use & and | with parentheses
   - Verify no and/or operators with Series

3. **Check data alignment**
   - Ensure all DataFrames have same index
   - Check for timezone issues
   - Verify no missing data

## Files to Check

- `core/signal_generation.py`
- `core/technical_indicators.py`
- `scripts/run_guarded_backtest.py`
- `scripts/run_operations.py`
"""
    
    guide_file = Path("PANDAS_BOOLEAN_FIX_GUIDE.md")
    with open(guide_file, 'w') as f:
        f.write(guide_content)
    
    print(f"[OK] Pandas boolean fix guide created: {guide_file}")
    return True

def main():
    """Main tripwire addition."""
    print("TRIPWIRE ASSERTION ADDITION")
    print("=" * 60)
    
    # Step 1: Add tripwire to backtest
    backtest_success = add_tripwire_to_backtest()
    
    # Step 2: Add tripwire to operations
    ops_success = add_tripwire_to_operations()
    
    # Step 3: Create fix guide
    guide_success = create_pandas_boolean_fix_guide()
    
    if backtest_success or ops_success:
        print(f"\n" + "=" * 60)
        print("TRIPWIRE ASSERTION ADDITION COMPLETE")
        print("=" * 60)
        print("[OK] Tripwire assertions added")
        print("[OK] Pandas boolean fix guide created")
        print("\nNext: Fix pandas boolean bugs in signal generation")
    else:
        print("[FAIL] Failed to add tripwire assertions")

if __name__ == "__main__":
    main()
