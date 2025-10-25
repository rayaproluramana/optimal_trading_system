# PRODUCTION RUNBOOK CUES
# Key metrics to watch in logs for system health

## Critical Success Metrics

### Grid Alignment
- **overlap_count > 0** for signals↔returns
- **Date range alignment**: signals and returns should have overlapping date ranges
- **Symbol coverage**: sufficient symbols in both datasets

### Selection Invariants  
- **Per-day selected_longs/shorts >= K** (where K = top_k_per_side)
- **Daily selection counts**: should be consistent across days
- **Zero exposure days**: should be 0 when allow_zero_exposure=false

### Exposure Metrics
- **avg_gross > 0**: average gross exposure should be positive
- **zero_gross_days == 0**: no days with zero gross exposure (in non-debug mode)
- **Max weight per name**: should respect max_weight_per_name limit
- **Sector cap**: should respect sector_cap limit

### Sector Analysis
- **Sector IC/rotation not skipped**: should see sector analysis running
- **Sector overlap**: sufficient overlap between signals and sector data
- **IC calculations**: should complete without errors

### Data Quality
- **Return quantiles look sane**: no all-NaN returns
- **Price data integrity**: no missing OHLCV data
- **Date normalization**: consistent timezone handling

## Warning Signs

### Low Coverage
- **Coverage < 90%**: features with low non-null coverage
- **Dropped features**: features removed due to coverage gates
- **Empty selections**: days with no selected symbols

### Scale Issues
- **Composite std > 2.0**: composite signal too wide (auto-rescaled)
- **Composite std < 0.2**: composite signal too narrow
- **Outlier returns**: returns outside normal ranges

### Configuration Issues
- **Config validation failures**: invalid parameter values
- **Missing data files**: returns.parquet missing when expected
- **Encoding errors**: YAML/JSON loading issues

## Debug Mode vs Production

### Debug Mode (allow_zero_exposure=true)
- Zero exposure days are allowed
- Lower selection thresholds
- More permissive validation

### Production Mode (allow_zero_exposure=false)
- Zero exposure days are errors
- Strict selection invariants
- Full validation suite

## Quick Health Check Commands

```bash
# Check recent logs for key metrics
grep "overlap_count" logs/
grep "avg_gross" logs/
grep "zero_gross_days" logs/
grep "Composite rescale" logs/

# Check for errors
grep "ERROR" logs/
grep "validation failed" logs/
grep "overlap_count = 0" logs/
```

## Emergency Procedures

### If overlap_count = 0
1. Check date normalization in both signals and returns
2. Verify timezone consistency
3. Check symbol name matching
4. Review data loading pipeline

### If zero_gross_days > 0 in production
1. Check selection logic
2. Verify filter settings
3. Review alpha source
4. Check risk parameters

### If composite std > 2.0
1. Check feature normalization
2. Review winsorization settings
3. Verify coverage gates
4. Check for outlier features



