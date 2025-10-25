# Quarterly NW-Sharpe Report
- File: `results/daily_backtest_data_20251024_061520.csv`
- Stress exclusion: top 10.0% days removed

## Per-Quarter Summary
quarter  n_days  nw_sharpe  nw_sharpe_ci_lo  nw_sharpe_ci_hi  ann_vol  orders_median  orders_p90  orders_max  median_rt_cost_bps      start        end
 2023Q3      18        NaN              NaN              NaN   0.0000         3.0000     11.4000     19.0000             35.0000 2023-09-05 2023-09-29
 2023Q4      51     6.4415           3.7187          11.5920   0.0719         2.0000      7.0000     18.0000             35.0000 2023-10-03 2023-12-29

## 'Normal' Quarters (closest to median realized volatility)
1. 2023Q3
2. 2023Q4

## Notes
- NW-Sharpe lags=7; CI via block bootstrap (default 2000 samples, block=10).
- PSR computed vs SR* benchmark (default 1.5).
- 'Normal' uses market vol if available; otherwise strategy vol.
- Use --quarter to drill into a single quarter and --stress_exclusion_pct to drop stress days.