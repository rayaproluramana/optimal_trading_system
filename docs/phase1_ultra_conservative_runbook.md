# Phase-1 Ultra-Conservative Canary Runbook
**Version:** v3 • **Date:** 2025-10-24

## Scope
Deploy Champion v2 at **5%** book with stricter stress-day handling and lower live expectations.

## Starting Config (frozen)
- See `ops_config.freeze.v3_ultra_conservative.yaml` (SHA-256: `176eddc6e74d6dd4f5d6de6e29fcd33a7b54e8d538cecf0f8b3077d256cfac15`)
- Key: ε=220 bps, ADV p95=5.5%, participation_max=10%, max_new_entries=0, holds 5–10D, cooldown 4D.
- **Stress-day overrides:** participation 8%, ADV cap 3%, ε +20 bps, exits only.

## Risk Gates (must hold to maintain canary)
- NW-Sharpe **CI-lo ≥ 1.2** (block lengths 5/10/20)
- PSR **≥ 0.95** vs **SR*=1.5**
- Orders/day: **median ≤ 3.0**, **P90 ≤ 6.0**, **max ≤ 10**
- **Stress-day Sharpe ≥ 0.5**, **stress-day orders/day ≤ 5**
- Capacity shock tolerance ≥ **−5%**
- Vol **8–15%**, costs **≤ 40 bps**

## Immediate Kill Switches
- Intraday DD < **−2%**
- 5D P&L < **−80 bps**
- CI-lo < **1.0**
- Delay±1 SR − Base SR > **0.1**
- Capacity shock loss > **5%**
- Sustained **negative** stress-day Sharpe

## Monitoring Cadence
- **Daily:** CI (3 block lengths), PSR, vol, costs, orders (median/P90/max), capacity shock sim (+15/+30 bps), stress-day flag & metrics.
- **Weekly:** Residual IR & beta, drawdown SPC/CUSUM, parameter drift, quarter-on-quarter check.

## No-Drama Knobs
- If median orders/day > 3 for **3 days** → ε **+10 bps**
- If median costs > **35 bps** → ADV cap **5.0%**
- If P90 orders/day > **6** → participation_max **8%**
- If stress-day orders/day > **5** → participation_max **6%**
- Keep **max_new_entries_per_day = 0** during Phase-1

## Definitions
- **Stress day**: top **5%** by |mkt_ret| (fallback |ret|). This threshold is configurable.
- **Orders**: parent orders; coalesce same-symbol/same-side amendments within **15 min**.

## Promotion to 20%
- Last **10 trading days**: all guards green
- CI-lo ≥ **1.2** (all blocks), PSR ≥ **0.95**
- Orders/day within thresholds (median ≤ 3.0; P90 ≤ 6.0; max ≤ 10)
- **Stress-day** gates satisfied (Sharpe ≥ 0.5; orders/day ≤ 5)
- Costs ≤ **40 bps**, vol **8–15%**

