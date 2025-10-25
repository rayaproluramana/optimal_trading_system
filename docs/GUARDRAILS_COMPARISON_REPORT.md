# Multi-Market Backtest Report (Guardrails vs Simplified)

**Generated:** 2025-10-25 10:41:45 IST
**Purpose:** Compare NSE (with guardrails) vs US (simplified) backtesting
**Markets:** NSE (India with guardrails) + US Markets (simplified)
**Branch:** feature/us-market-compatibility

---

## US Market Results (Simplified Analysis)

- **Total Signals:** 30
- **Symbols:** 30
- **Average Score:** 0.5067

### Signal Distribution
- **HOLD:** 12
- **SELL:** 10
- **BUY:** 8

### Top US BUY Signals (Simplified)

| Symbol | Score | Price | SMA20 | SMA50 | Volume Ratio |
|--------|-------|-------|-------|-------|--------------|
| COIN | 1.0000 | $354.46 | $352.20 | $329.89 | 1.41 |
| AAPL | 0.8000 | $262.82 | $255.03 | $244.14 | 0.87 |
| AVGO | 0.8000 | $354.13 | $342.05 | $331.38 | 0.78 |
| AMD | 0.8000 | $252.92 | $212.88 | $182.39 | 0.89 |
| BAC | 0.8000 | $52.57 | $50.84 | $50.43 | 1.19 |
| BK | 0.8000 | $107.99 | $107.07 | $106.00 | 0.60 |
| C | 0.8000 | $98.78 | $97.96 | $97.90 | 0.83 |
| COF | 0.8000 | $225.01 | $213.96 | $219.18 | 0.76 |

## Next Steps

1. **Implement US Guardrails:** Develop guardrails for US markets
2. **Signal Validation:** Test both approaches with paper trading
3. **Risk Management:** Implement market-specific risk parameters
4. **Live Trading:** Deploy multi-market trading system
5. **Performance Monitoring:** Track cross-market performance
6. **Guardrails Enhancement:** Improve US market signal generation

---

## Technical Notes

- **NSE Method:** Full guardrails with advanced technical analysis
- **US Method:** Simplified SMA-based analysis
- **Data Source:** Yahoo Finance
- **Markets:** NSE (India with guardrails) + US Markets (simplified)

*Multi-market backtesting with guardrails comparison completed*