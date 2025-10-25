# 🎯 Target Prices and Sell Signals Guide

## Overview

This document explains how target prices and sell signals work in the Champion v2.1 trading system for paper trading.

## 🎯 Target Price Calculation

### ATR-Based Target Pricing

The system calculates target prices using **Average True Range (ATR)** multiples from the configuration:

```yaml
position_management:
  stop_atr_multiple: 1.0      # Stop loss: 1.0 × ATR
  target_atr_multiple: 1.8    # Take profit: 1.8 × ATR  
  trail_atr_multiple: 1.0     # Trail stop: 1.0 × ATR
```

### Target Price Formulas

For each BUY signal, the system calculates:

1. **Entry Price**: Current close price
2. **Stop Loss**: `Entry Price - (1.0 × ATR)`
3. **Take Profit**: `Entry Price + (1.8 × ATR)`
4. **Trail Stop**: `Entry Price + (1.0 × ATR)`

### Example Calculation

**DCB Bank (DCBBANK.NS) on 2025-10-21:**
- Entry Price: ₹158.06
- ATR: ₹5.10
- Stop Loss: ₹158.06 - (1.0 × ₹5.10) = **₹152.96** (-3.2%)
- Take Profit: ₹158.06 + (1.8 × ₹5.10) = **₹167.24** (+5.8%)
- Trail Stop: ₹158.06 + (1.0 × ₹5.10) = **₹163.16** (+3.2%)

## 🔴 Sell Signals

### How Sell Signals Are Generated

The system generates SELL signals based on:

1. **Signal Strength**: Negative scores indicate sell signals
2. **Regime Changes**: When market regime shifts from risk-on to risk-off
3. **Breakout Reversals**: When upward breakouts fail and reverse
4. **Volume Divergence**: When volume doesn't confirm price moves
5. **Technical Deterioration**: When technical indicators turn bearish

### Current Signal Status

**Why No SELL Signals Currently:**
- The current signals dataset (2025-10-24) contains only BUY signals
- This indicates the system is in a **risk-on regime** with bullish market conditions
- SELL signals are generated when:
  - Market regime strength drops below threshold
  - Breakout patterns fail
  - Volume confirmation is absent
  - Technical indicators turn bearish

### SELL Signal Generation Logic

```python
# Simplified SELL signal logic
if regime_strength < regime_threshold:
    signal_type = "SELL"
elif breakout_strength < breakout_threshold:
    signal_type = "SELL"  
elif volume_multiple < volume_threshold:
    signal_type = "SELL"
else:
    signal_type = "BUY"  # Default to BUY in risk-on regime
```

## 📊 Position Management

### Entry Rules
- **First-Cross Only**: Only enter on first signal cross above threshold
- **Cooldown Period**: 4 days between entries for same symbol
- **Max New Entries**: 0 per day (conservative mode)

### Exit Rules
- **Stop Loss**: Exit when price hits stop loss level
- **Take Profit**: Exit when price hits take profit target
- **Trail Stop**: Exit when price reverses from trail stop level
- **Time Stop**: Exit after maximum 10 days holding period
- **Signal Flip**: Exit when BUY signal changes to SELL

### Risk Management
- **Risk-Reward Ratio**: 1:1.8 (favorable)
- **Position Sizing**: Based on volatility targeting
- **Max Positions**: 9 symbols maximum
- **Name Cap**: 10% maximum per symbol
- **Gross Cap**: 60% maximum gross exposure

## 🎯 Enhanced Recommendations Format

The enhanced recommendation script now provides:

### BUY Signals Table
| Symbol | Score | Entry Price | Stop Loss | Take Profit | Trail Stop | ATR | Stop% | Target% |
|--------|-------|-------------|-----------|-------------|------------|-----|-------|---------|
| DCBBANK.NS | 0.8000 | ₹158.06 | ₹152.96 | ₹167.24 | ₹163.16 | 5.10 | -3.2% | 5.8% |

### SELL Signals Table (when available)
| Symbol | Score | Rec Type | Breakout Score | Volume Multiple | Regime Strength | ATR | Close Price |
|--------|-------|----------|----------------|-----------------|-----------------|-----|-------------|
| EXAMPLE.NS | -0.5000 | SELL | -0.2000 | 0.8000 | -0.3000 | 4.50 | ₹100.00 |

## 🔧 Configuration Parameters

### Target Price Multipliers
```yaml
position_management:
  stop_atr_multiple: 1.0      # Conservative stop loss
  target_atr_multiple: 1.8    # Favorable risk-reward
  trail_atr_multiple: 1.0     # Trail after initial move
```

### Position Limits
```yaml
position_management:
  min_hold_days: 5            # Minimum holding period
  max_hold_days: 10          # Maximum holding period
  cooldown_days: 4           # Days between entries
  max_new_entries_per_day: 0 # Conservative entry limit
```

### Risk Controls
```yaml
risk_management:
  vol_target_annual: 0.18    # 18% annual volatility target
  vol_damping: 0.05          # Volatility scaling damping
  max_scale_up: 0.50         # Maximum scale-up factor
```

## 📈 Paper Trading Implementation

### Order Execution
1. **Entry Orders**: Market orders at open for BUY signals
2. **Stop Orders**: Stop-loss orders placed immediately after entry
3. **Target Orders**: Take-profit orders placed after trail activation
4. **Trail Orders**: Trailing stop orders activated after initial move

### Monitoring
- **Daily P&L**: Track unrealized P&L against targets
- **Risk Metrics**: Monitor position sizes and exposure
- **Signal Updates**: Check for new BUY/SELL signals daily
- **Exit Triggers**: Monitor stop-loss and take-profit levels

## ⚠️ Important Notes

### Risk Management
- **Stop Losses**: Always use stop-loss orders to limit downside
- **Position Sizing**: Never risk more than 2-4% per position
- **Diversification**: Maintain diversified portfolio across sectors
- **Market Conditions**: Adjust targets based on market volatility

### Paper Trading Benefits
- **Risk-Free Learning**: Practice without real money
- **Strategy Validation**: Test target price methodology
- **Execution Practice**: Learn order management
- **Performance Tracking**: Monitor strategy effectiveness

## 🚀 Next Steps

1. **Monitor Signals**: Check daily for new BUY/SELL signals
2. **Track Targets**: Monitor progress toward take-profit levels
3. **Manage Risk**: Ensure stop-losses are always in place
4. **Review Performance**: Analyze win rate and risk-reward ratios
5. **Adjust Strategy**: Refine targets based on market conditions

---

*This guide is part of the Champion v2.1 trading system documentation.*
*For technical support, refer to the system configuration files.*

