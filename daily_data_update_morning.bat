@echo off
REM Daily Data Update - Morning Run (6:30 AM)
REM This script runs the incremental data update and daily operations

echo ========================================
echo Daily Data Update - Morning Run
echo Started at: %date% %time%
echo ========================================

cd /d "C:\Users\rvram\optimal_trading_system"

REM Set Python path
set PYTHONPATH=%CD%

REM Run incremental data update
echo Running incremental data update...
python scripts/incremental_data_update.py --days-back 3

if %ERRORLEVEL% neq 0 (
    echo ERROR: Incremental data update failed
    goto :error
)

REM Generate today's data
echo Generating today's data...
python scripts/generate_daily_data.py

if %ERRORLEVEL% neq 0 (
    echo ERROR: Daily data generation failed
    goto :error
)

REM Run smoke test
echo Running smoke test...
python scripts/live_feed_smoke.py --config config/production_config.yaml

if %ERRORLEVEL% neq 0 (
    echo ERROR: Smoke test failed
    goto :error
)

REM Ingest EOD data
echo Ingesting EOD data...
python scripts/ingest_eod_live.py

if %ERRORLEVEL% neq 0 (
    echo ERROR: EOD ingestion failed
    goto :error
)

REM Run daily operations
echo Running daily operations...
python scripts/live_daily_operations.py --config config/production_config.yaml

if %ERRORLEVEL% neq 0 (
    echo ERROR: Daily operations failed
    goto :error
)

echo ========================================
echo Daily Data Update - Morning Run COMPLETED
echo Finished at: %date% %time%
echo ========================================
goto :end

:error
echo ========================================
echo Daily Data Update - Morning Run FAILED
echo Failed at: %date% %time%
echo ========================================
exit /b 1

:end
exit /b 0

