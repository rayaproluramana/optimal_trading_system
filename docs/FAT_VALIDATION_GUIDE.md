# Final Acceptance Tests (FAT) Documentation

## Overview

The Final Acceptance Tests (FAT) are comprehensive validation gates that must be passed before the system can be approved for controlled pilot deployment. These tests ensure the system meets production readiness standards.

## FAT Gates

### 1. Leak & CV Integrity (Must Stay Boring)

**Purpose**: Ensure no data leakage or banned CV methods exist in the codebase.

**Tests**:
- **Repo grep**: Search for banned patterns (`cross_val_score`, `KFold`, `TimeSeriesSplit`, `train_test_split`)
- **CV enforcement tests**: Run `pytest tests/test_cv_enforcement.py tests/test_cv_enforcement_strict.py`
- **Tripwire validation**: Verify placebo IR ≈ 0, extra-lag IR → 0, jackknife variance bounded

**Pass Criteria**:
- No banned CV patterns found in codebase
- CV enforcement tests pass
- All tripwires pass without violations

**Command**:
```bash
python scripts/fat_test_runner.py --test cv_enforcement
```

### 2. Offset Variability (Robustness)

**Purpose**: Ensure system performance is robust across different start dates.

**Test**: Re-run the same config across ≥20 rolling start offsets.

**Pass Criteria**:
- Sharpe IQR ≤ 0.25 × median Sharpe
- Win-rate IQR ≤ 5 percentage points

**Command**:
```bash
python scripts/fat_test_runner.py --test offset_variability
```

### 3. Cost/Impact Monotonicity (Realism)

**Purpose**: Verify that higher costs lead to lower performance (realistic behavior).

**Test**: Sweep spread × {0.5, 1, 2} × impact model {square-root, linear}.

**Pass Criteria**:
- PnL(cost×2) ≤ PnL(cost×1) ≤ PnL(cost×0.5)
- Violation ⇒ NO-GO

**Command**:
```bash
python scripts/fat_test_runner.py --test cost_monotonicity
```

### 4. Capacity Curve (Deployability)

**Purpose**: Determine the maximum capacity the system can handle.

**Test**: Participation sweep {1%, 2.5%, 5%, 10% ADV}.

**Pass Criteria**:
- Breakeven capacity ≥ 2.5% ADV for Tier-1 sleeve
- Or document carve-out with lowered risk

**Command**:
```bash
python scripts/fat_test_runner.py --test capacity_curve
```

### 5. Holdout Honesty (True OOS)

**Purpose**: Verify system performance on truly out-of-sample data.

**Test**: Lock a blind period (e.g., 2025-07-01 → 2025-10-01), train only on prior data via PurgedCV.

**Pass Criteria**:
- OOS Sharpe ≥ 60% of in-sample Sharpe
- Same sign for IR
- No metric inversion

**Command**:
```bash
python scripts/fat_test_runner.py --test holdout_honesty
```

### 6. PIT Join Audit

**Purpose**: Ensure all data joins are point-in-time safe.

**Tests**:
- Static assertions that all joins use `perform_pit_join(..., direction="backward", allow_exact_matches=False)`
- Randomized fuzz test on joins → no future-peek

**Pass Criteria**:
- No direct `merge_asof` usage found
- All joins use `perform_pit_join`
- Fuzz test passes

**Command**:
```bash
python scripts/fat_test_runner.py --test pit_join_audit
```

### 7. Determinism & Manifest

**Purpose**: Ensure reproducible results and proper manifest handling.

**Tests**:
- Two reruns with same seeds & manifest → bit-identical metrics/artifacts
- Manifest immutability guard passes

**Pass Criteria**:
- Metrics are bit-identical across runs
- Manifest validation passes

**Command**:
```bash
python scripts/fat_test_runner.py --test determinism
```

## Running FAT Validation

### Complete FAT Validation

```bash
# Using the main CLI
nse-trader fat --config config/fat_config.yaml

# Using the dedicated FAT runner
python scripts/fat_test_runner.py --config config/fat_config.yaml
```

### Individual Test Execution

```bash
# Run specific test
python scripts/fat_test_runner.py --test cv_enforcement
python scripts/fat_test_runner.py --test offset_variability
python scripts/fat_test_runner.py --test cost_monotonicity
python scripts/fat_test_runner.py --test capacity_curve
python scripts/fat_test_runner.py --test holdout_honesty
python scripts/fat_test_runner.py --test pit_join_audit
python scripts/fat_test_runner.py --test determinism
```

## Artifacts

FAT validation generates the following artifacts:

- `manifest.json`: Run metadata and configuration hashes
- `metrics.json`: Numeric metrics from all tests
- `tripwire.json`: Tripwire validation results
- `logs.ndjson`: Structured log entries
- `capacity_curve.csv`: Capacity analysis results
- `cost_sweep.csv`: Cost monotonicity test results

## Go/No-Go Decision

**GO → Controlled Pilot** when:
- All FAT gates pass on two disjoint windows (e.g., 2021–2022 and 2023–2024)
- No tripwire fires
- Cost monotonicity holds
- Offset variability within bands
- Capacity meets target
- OOS performance acceptable

**NO-GO** if any of:
- Tripwire fires
- Cost monotonicity fails
- Offset variability breaches bands
- Capacity < target
- OOS fails

## Pilot Rollout (2–4 weeks)

**Mode**: Paper trading only

**SLOs**:
- Daily signal freshness
- Zero integrity alerts
- Log completeness
- Run success rate ≥ 99%

**Kill-switch**: Environment variable or CLI flag that halts order emission on tripwire/guard failure

**Observability**: Emit JSON logs with run_id/split_id/seed/dataset_hash; Grafana or simple CLI dashboard

## Governance & Hardening (Post-Pilot)

**Branch Protection**: Required checks = lints, unit tests, both CV guards, leak tripwires, FAT-lite

**CODEOWNERS**: model/feature/backtest directories require review from Quant + Eng

**Vulnerability & License Scan**: gitleaks/trufflehog + license inventory on CI

**Auto-retraining Policy**: Trigger on PSI/KS drift, degradation of Sharpe/precision@K ≥ threshold; all retrains go through PurgedCV with artifacted manifests

## Configuration

FAT validation uses `config/fat_config.yaml` for configuration:

```yaml
# FAT-specific configuration
fat:
  offset_variability:
    n_offsets: 20
    sharpe_iqr_threshold: 0.25
    win_rate_iqr_threshold: 0.05
  
  holdout:
    start_date: "2025-07-01"
    end_date: "2025-10-01"
    sharpe_retention_threshold: 0.6
  
  capacity:
    target_capacity: 0.025
    participation_rates: [0.01, 0.025, 0.05, 0.10]
  
  cost_monotonicity:
    multipliers: [0.5, 1.0, 2.0]
    impact_models: ["square_root", "linear"]
```

## Troubleshooting

### Common Issues

1. **CV Enforcement Tests Fail**: Check for banned CV patterns in codebase
2. **Tripwire Violations**: Review feature engineering for lookahead bias
3. **Cost Monotonicity Fails**: Verify cost model implementation
4. **Capacity Issues**: Check portfolio construction and risk limits
5. **OOS Performance**: Ensure proper train/test separation

### Debug Commands

```bash
# Check for banned patterns
rg -n "cross_val_score|KFold|TimeSeriesSplit|train_test_split" core_functionality/ models/

# Run individual CV tests
pytest tests/test_cv_enforcement.py -v
pytest tests/test_cv_enforcement_strict.py -v

# Check PIT join usage
rg -n "perform_pit_join" core_functionality/ models/
rg -n "pd\\.merge_asof|merge_asof" core_functionality/ models/
```

## Success Criteria

The system is ready for controlled pilot when:

✅ All FAT gates pass  
✅ No tripwire violations  
✅ Cost monotonicity holds  
✅ Offset variability within bands  
✅ Capacity meets target  
✅ OOS performance acceptable  
✅ Deterministic results  
✅ Proper manifest handling  

**Status**: 🟢 **GREEN for controlled pilot** (contingent on passing all FAT gates)
