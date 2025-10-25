# Comprehensive Data Management System Setup Guide

## Overview
This system provides automated data management for NIFTY 50 historical data from January 1, 2019 to today, with incremental updates and automated scheduling.

## System Components

### 1. Core Scripts
- **`scripts/download_historical_data.py`**: Downloads historical data from 2019 to today
- **`scripts/incremental_data_update.py`**: Downloads only new data since last update
- **`scripts/data_manager.py`**: Comprehensive data management orchestrator

### 2. Automation Scripts
- **`daily_data_update_morning.bat`**: Morning run (6:30 AM) - Full daily operations
- **`daily_data_update_evening.bat`**: Evening run (7:00 PM) - Validation and catch-up
- **`manual_data_update.bat`**: Manual trigger for users
- **`setup_task_scheduler.bat`**: Sets up Windows Task Scheduler

## Initial Setup

### Step 1: Download Historical Data (2019-2025)
```bash
# Full historical download (run once)
python scripts/download_historical_data.py --start-date 2019-01-01 --force-full

# Or use the data manager
python scripts/data_manager.py --mode setup --start-date 2019-01-01
```

### Step 2: Set Up Automated Scheduling
```bash
# Run as Administrator
setup_task_scheduler.bat
```

This creates two Windows tasks:
- **Nifty50DataUpdateMorning** (6:30 AM daily)
- **Nifty50DataUpdateEvening** (7:00 PM daily)

## Daily Operations

### Automated (via Task Scheduler)
- **Morning (6:30 AM)**: Incremental update + daily operations
- **Evening (7:00 PM)**: Validation + catch-up + reporting

### Manual Operations
```bash
# Run manual trigger
manual_data_update.bat

# Or use individual commands:
python scripts/incremental_data_update.py --days-back 3
python scripts/generate_daily_data.py
python scripts/live_feed_smoke.py --config config/production_config.yaml
python scripts/ingest_eod_live.py
python scripts/live_daily_operations.py --config config/production_config.yaml
```

## Data Management Commands

### Check Data Status
```bash
python scripts/download_historical_data.py --summary
python scripts/data_manager.py --mode status
```

### Incremental Updates
```bash
# Update last 7 days
python scripts/incremental_data_update.py --days-back 7

# Update last 1 day
python scripts/incremental_data_update.py --days-back 1
```

### Full Operations
```bash
# Complete daily workflow
python scripts/data_manager.py --mode daily

# Evening validation
python scripts/data_manager.py --mode evening
```

## Data Storage Structure

```
data/
├── historical/                    # Historical data (2019-2025)
│   ├── TCS.NS_historical.parquet
│   ├── RELIANCE.NS_historical.parquet
│   ├── ...
│   ├── nifty_50_combined.parquet   # Combined dataset
│   └── download_metadata.json     # Download tracking
├── live_eod/                      # Live EOD data
│   └── bars_eod/
│       └── 2025-10-20/
│           ├── bars_2025-10-20.parquet
│           └── data_fingerprint.json
└── cache/                        # Temporary cache
```

## Monitoring and Maintenance

### Log Files
- **`logs/data_summary_YYYYMMDD.log`**: Daily data summary reports
- **`logs/`**: System operation logs

### Data Validation
- **Smoke Tests**: `python scripts/live_feed_smoke.py --config config/production_config.yaml`
- **Backtest Validation**: `python scripts/run_clean_backtest.py --start-date 2025-10-20 --end-date 2025-10-20 --universe nifty_50 --top-k 3`

### Troubleshooting

#### Missing Data
```bash
# Check what's missing
python scripts/download_historical_data.py --summary

# Force re-download specific symbols
python scripts/download_historical_data.py --start-date 2025-10-20 --end-date 2025-10-20 --force-full
```

#### Task Scheduler Issues
```bash
# Check task status
schtasks /query /tn "Nifty50DataUpdateMorning"
schtasks /query /tn "Nifty50DataUpdateEvening"

# Run task manually
schtasks /run /tn "Nifty50DataUpdateMorning"

# Delete and recreate
schtasks /delete /tn "Nifty50DataUpdateMorning" /f
setup_task_scheduler.bat
```

## Performance Metrics

### Current Status (as of 2025-10-20)
- **Total Symbols**: 48 (NIFTY 50)
- **Downloaded Symbols**: 48 (100%)
- **Total Records**: 33,076
- **Date Range**: 2019-01-01 to 2025-10-20
- **Last Update**: 2025-10-20T07:11:05

### Expected Performance
- **Initial Download**: ~15-30 minutes (depending on internet speed)
- **Daily Incremental**: ~2-5 minutes
- **Storage**: ~50-100 MB for complete historical dataset
- **Update Frequency**: Twice daily (6:30 AM, 7:00 PM)

## Integration with Trading System

The downloaded data integrates seamlessly with:
- **Paper Trading System**: Uses local EOD data instead of yfinance
- **Backtest System**: Modified to prefer local data
- **Signal Generation**: Full historical context for technical indicators
- **Live Operations**: Automated daily workflow

## Security and Reliability

### Data Integrity
- **Metadata Tracking**: Download status and timestamps
- **Incremental Updates**: Only downloads missing data
- **Validation**: Smoke tests and backtest validation
- **Backup**: Historical data preserved in parquet format

### Error Handling
- **Graceful Failures**: System continues if individual symbols fail
- **Retry Logic**: Built-in retry mechanisms for network issues
- **Logging**: Comprehensive logging for troubleshooting
- **Fallback**: Falls back to yfinance if local data unavailable

## Next Steps

1. **Run Initial Setup**: Download historical data from 2019-2025
2. **Configure Scheduling**: Set up Windows Task Scheduler
3. **Test Operations**: Verify morning and evening workflows
4. **Monitor Performance**: Check logs and data quality
5. **Scale Up**: Add more symbols or data sources as needed

The system is now ready for production use with automated daily data management!

