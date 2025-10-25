# Pandas Boolean Bug Fix Guide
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
