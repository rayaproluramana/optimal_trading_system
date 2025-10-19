# Live EOD Feed Integration Runbook

## Overview
This runbook provides step-by-step instructions for integrating the ops stack with a live EOD feed while maintaining all invariants and safety checks.

## Architecture

### Components
1. **Live Feed Adapter** (`core_functionality/live_feed_adapter.py`)
   - Normalizes data from multiple sources (CSV drop, vendor API, broker API)
   - Ensures consistent schema across all data sources
   - Handles NSE ticker canonicalization

2. **EOD Ingestor** (`scripts/ingest_eod_live.py`)
   - Fetches and validates EOD data
   - Writes to Parquet store with date partitioning
   - Generates data fingerprints for traceability

3. **Smoke Test** (`scripts/live_feed_smoke.py`)
   - Pre-flight validation before operations
   - Checks data quality, schema, and coverage

4. **Daily Operations** (`scripts/live_daily_operations.py`)
   - Orchestrates complete daily pipeline
   - Integrates with existing ops stack
   - Generates candidates and monitors health

5. **EOD Checklist** (`scripts/live_eod_checklist.py`)
   - Comprehensive end-of-day validation
   - Monitors all critical metrics and invariants

## Configuration

### Production Config (`config/production_config.yaml`)
```yaml
env: production
universe: nifty_50
data_root: data/live_eod
prices_basis: adjusted

datasource:
  type: "csv_drop"  # or "vendor_api" or "broker_api"
  id: "csv_eod_v1"
  csv_drop:
    watch_dir: "incoming/eod"
    file_pattern: "{date}.csv"
    tz: "Asia/Kolkata"

schema:
  columns: ["symbol","date","open","high","low","close","adj_close","volume"]
  date_col: "date"
  symbol_col: "symbol"

ingest:
  backfill_days: 260
  market_close_hhmm: "15:30"
  grace_minutes: 5
  calendar: "NSE"

fingerprint:
  signal_version: "breakout_v1.0"
  config_tag: "prod-candidate"
```

## Daily Workflow

### Pre-Market (Setup)
1. **Ensure Data Directory Structure**
   ```bash
   mkdir -p incoming/eod
   mkdir -p data/live_eod/bars_eod
   ```

2. **Verify Configuration**
   ```bash
   python scripts/live_feed_smoke.py --config config/production_config.yaml --date $(date +%Y-%m-%d)
   ```

### Post-Market (Daily Operations)

#### Step 1: Pre-flight Smoke Test
```bash
python scripts/live_feed_smoke.py --config config/production_config.yaml
```
**Expected Output:**
```
[OK] Fetched X rows for YYYY-MM-DD with required schema
[OK] adj_close present; volume sane
[OK] Sector coverage: 100.0%
[OK] Smoke test passed
```

#### Step 2: Ingest EOD Data
```bash
python scripts/ingest_eod_live.py --config config/production_config.yaml
```
**Expected Output:**
```
Sector coverage: 100.0%
[OK] Ingested X rows for YYYY-MM-DD -> data/live_eod/bars_eod/YYYY-MM-DD/bars_YYYY-MM-DD.parquet
```

#### Step 3: Run Daily Operations
```bash
python scripts/live_daily_operations.py --config config/production_config.yaml
```
**Expected Output:**
```
============================================================
DAILY OPERATIONS SUMMARY
============================================================
Date: YYYY-MM-DD
Status: SUCCESS
Candidates: 3-6
Invariants: PASS
Kill Switches: GREEN
Daily operations completed successfully!
```

#### Step 4: EOD Checklist
```bash
python scripts/live_eod_checklist.py --config config/production_config.yaml
```
**Expected Output:**
```
============================================================
DAILY EOD CHECKLIST SUMMARY
============================================================
Date: YYYY-MM-DD
Overall Status: PASS
Checks Passed: 8/8
Pass Rate: 100.0%
EOD checklist completed successfully!
```

## Data Sources

### CSV Drop (Recommended for Testing)
- **Format**: One file per day with all symbols
- **Location**: `incoming/eod/YYYY-MM-DD.csv`
- **Columns**: `symbol,date,open,high,low,close,adj_close,volume`
- **Example**:
  ```csv
  symbol,date,open,high,low,close,adj_close,volume
  RELIANCE.NS,2023-12-01,2500.0,2520.0,2490.0,2510.0,2510.0,1500000
  TCS.NS,2023-12-01,3500.0,3520.0,3480.0,3510.0,3510.0,800000
  ```

### Vendor API
- **Implementation**: Extend `_from_vendor_api()` in `LiveFeedAdapter`
- **Authentication**: Environment variables for API keys
- **Schema**: Must return normalized DataFrame with required columns

### Broker API
- **Implementation**: Extend `_from_broker_api()` in `LiveFeedAdapter`
- **Authentication**: Environment variables for broker credentials
- **Schema**: Must return normalized DataFrame with required columns

## Monitoring & Alerts

### Health Thresholds (First 10 Trading Days)
- **Flow**: Pass-rate 5-15%; uptrend ≥10%
- **Edge**: Hit-rate ≥45%; IR20D ≥ 0
- **Risk/Cost**: Realized vol ~ target ±2pp; bps within ±25%
- **Exposure**: Name ≤10%, sector ≤30%, ADV cap ≤10%

### Kill Switches
- **PAUSE**: Rolling 20D IR < 0 for 3 checks, cost overrun > +50%, invariant fail
- **INVESTIGATE**: Uptrend pass-rate < 8% over 10 uptrend days

### Candidate Alerts
- **Low Candidates**: < 3 candidates (WARNING)
- **High Candidates**: > 10 candidates (WARNING)
- **Zero Candidates**: 0 candidates (CRITICAL)

## Troubleshooting

### Common Issues

#### 1. Smoke Test Fails
**Symptoms**: `[FAIL] Fetch failed for YYYY-MM-DD: Live CSV not found`
**Solution**: 
- Check if CSV file exists in `incoming/eod/`
- Verify file naming pattern matches `{date}.csv`
- Ensure CSV has required columns

#### 2. Low Sector Coverage
**Symptoms**: `[WARN] Sector coverage low: 85.0%`
**Solution**:
- Update `core_functionality/sector_mapping.py` with missing symbols
- Check symbol naming convention (should end with `.NS`)

#### 3. Ingest Fails
**Symptoms**: `Schema mismatch` or `adj_close empty`
**Solution**:
- Verify CSV format and column names
- Check for missing or invalid data
- Ensure all price columns are positive

#### 4. No Candidates Generated
**Symptoms**: `Candidates: 0`
**Solution**:
- Check signal generation logic
- Verify volume_multiple and regime_strength calculations
- Review breakout gate thresholds

### Debug Commands
```bash
# Check data files
ls -la incoming/eod/
ls -la data/live_eod/bars_eod/

# Verify Parquet files
python -c "import pandas as pd; print(pd.read_parquet('data/live_eod/bars_eod/YYYY-MM-DD/bars_YYYY-MM-DD.parquet').head())"

# Check fingerprints
cat data/live_eod/bars_eod/YYYY-MM-DD/data_fingerprint.json

# Review operations logs
tail -f results/daily_snapshot_*.json
```

## Safety Features

### Invariants (Must Always Pass)
1. **No NaNs**: No critical missing values
2. **Weights Lead Returns**: Portfolio weights determined before returns
3. **Gross Exposure ≤ 1**: Total portfolio exposure ≤ 100%
4. **OFFSIDE = False**: Next-bar fills only
5. **Calendar Aligned**: Data matches exchange calendar
6. **Price Consistency**: Adjusted prices used consistently

### Data Fingerprinting
- **Config Hash**: Ensures configuration consistency
- **Datasource ID**: Tracks data source
- **Signal Version**: Tracks signal generation version
- **Trade Date**: Ensures date alignment
- **Row Count**: Validates data completeness

### Kill Switch Integration
- **Automatic Pause**: On critical failures
- **Investigate Mode**: On warning conditions
- **Alert History**: Persistent alert tracking
- **Manual Override**: Emergency controls

## Performance Expectations

### Daily Metrics
- **Candidates**: 3-6 per day
- **Pass Rate**: 5-15% overall; ≥10% in uptrends
- **Processing Time**: < 5 minutes for full pipeline
- **Data Size**: ~50 symbols × 8 columns × 1 day

### Weekly Metrics
- **Sharpe Ratio**: ≥ 0.5 (target)
- **Max Drawdown**: < 20%
- **Cost Efficiency**: Within ±25% of baseline
- **Attribution**: Not over-concentrated

## Integration with Existing Ops Stack

### No Changes Required
The live EOD feed integration is designed to be a drop-in replacement for mock data:

1. **Data Loading**: Existing loaders automatically pick up Parquet files
2. **Signal Generation**: Uses same logic with live data
3. **Portfolio Construction**: Unchanged
4. **Risk Management**: Same limits and checks
5. **Monitoring**: Enhanced with live-specific checks

### Configuration Migration
To switch from mock to live data:

1. Update `config/production_config.yaml`:
   ```yaml
   data_source:
     mode: "live"
     adapter: "live_feed_adapter"
   ```

2. Set data root to live feed:
   ```yaml
   data_root: data/live_eod
   ```

3. Run daily operations as usual:
   ```bash
   python scripts/live_daily_operations.py
   ```

## Next Steps

### Immediate (Week 1)
1. **Test with Sample Data**: Use provided CSV samples
2. **Validate Pipeline**: Run full daily workflow
3. **Monitor Metrics**: Track all health thresholds
4. **Document Issues**: Log any problems or edge cases

### Short-term (Week 2-4)
1. **Connect Real Data Source**: Implement actual vendor/broker API
2. **Optimize Performance**: Profile and optimize slow components
3. **Enhance Monitoring**: Add more detailed metrics and alerts
4. **Scale Testing**: Test with larger datasets and more symbols

### Long-term (Month 2+)
1. **Production Deployment**: Move to live trading environment
2. **Automated Scheduling**: Set up cron jobs for daily operations
3. **Advanced Analytics**: Add more sophisticated monitoring
4. **Multi-Market Support**: Extend to other exchanges

## Support

### Logs and Debugging
- **Operations Logs**: `results/daily_snapshot_*.json`
- **Checklist Results**: `results/eod_checklist_*.json`
- **Alert History**: `results/candidate_alerts.json`
- **Kill Switch Status**: `results/kill_switch_status.json`

### Key Files
- **Configuration**: `config/production_config.yaml`
- **Data Store**: `data/live_eod/bars_eod/YYYY-MM-DD/`
- **Candidates**: `results/next_day_candidates.csv`
- **Fingerprints**: `data/live_eod/bars_eod/YYYY-MM-DD/data_fingerprint.json`

This runbook provides a complete guide for integrating the live EOD feed while maintaining all safety invariants and operational excellence.
