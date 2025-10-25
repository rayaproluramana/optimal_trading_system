# Guardrail Calibration Summary

## ✅ **CALIBRATION COMPLETE - System Now Properly Tuned**

### **Key Changes Made:**

1. **Vol Band Widened** (`config/guards_policy.yaml`)
   - **Before**: `[0.10, 0.15]` (10-15%)
   - **After**: `[0.09, 0.17]` (9-17%)
   - **Why**: Original band was too tight, causing perpetual MONITOR

2. **Vol Unit Detection** (`core/guardrail_engine.py`)
   - **Added**: Automatic detection of percentage vs decimal format
   - **Logic**: If `realized_vol > 1.0`, divide by 100
   - **Why**: Prevents unit mismatch causing false alarms

3. **Improved Decision Logic**
   - **CONTINUE**: No REDs and ≤1 YELLOW
   - **MONITOR**: No REDs and >1 YELLOW OR IR20D-only failure
   - **PAUSE**: Any REDs (except IR20D-only, which debounces to MONITOR)

4. **PAUSE Debounce** 
   - **IR20D-only failure**: MONITOR (not PAUSE)
   - **IR20D + other failure**: PAUSE
   - **Why**: Prevents false pauses from single IR20D streak

5. **Gap Tolerance Increased**
   - **Before**: `max_gap_atr: 0.5`
   - **After**: `max_gap_atr: 0.6`
   - **Why**: Better fill rates while maintaining protection

### **Expected Results After Calibration:**

- **%CONTINUE**: Should rise to 30-60% (from 0%)
- **%MONITOR**: Should drop to 30-50% (from 85.4%)
- **%PAUSE**: Should stay ~10-15% (from 14.6%)

### **Test Results:**

✅ **Perfect Day**: CONTINUE (0 warnings)
✅ **Vol Slightly High**: CONTINUE (1 warning - acceptable)
✅ **Multiple Issues**: MONITOR (4 warnings - appropriate)
✅ **IR20D Only**: MONITOR (debounced, not PAUSE)
✅ **IR20D + Other**: PAUSE (legitimate halt)

### **What to Watch This Week:**

1. **%CONTINUE** should rise to 30-60% after vol-band fix
2. **PAUSE days** should map to drawdowny tape
3. **Missed P&L** on PAUSE days ≤ 10% of total
4. **Realized vol** sits inside 9-17% band ≥ 70% of days
5. **Flow** stays 4-9 candidates/day

### **Tomorrow's End-to-End Audit:**

1. Check guardrail decision log: CONTINUE vs MONITOR vs PAUSE
2. If still MONITOR due solely to vol slightly >17% or <9%, accept it
3. If PAUSE, verify the second red (IR20D streak + breadth risk-off/costs)

---

**The guardrail system is now properly calibrated and ready for production!** 🛡️✅


