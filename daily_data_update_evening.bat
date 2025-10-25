@echo off
REM Daily Data Update - Evening Run (7:00 PM)
REM This script runs the evening data update and validation

echo ========================================
echo Daily Data Update - Evening Run
echo Started at: %date% %time%
echo ========================================

cd /d "C:\Users\rvram\optimal_trading_system"

REM Set Python path
set PYTHONPATH=%CD%

REM Run incremental data update (evening catch-up)
echo Running evening incremental data update...
python scripts/incremental_data_update.py --days-back 1

if %ERRORLEVEL% neq 0 (
    echo ERROR: Evening incremental data update failed
    goto :error
)

REM Generate tomorrow's data (for testing)
echo Generating tomorrow's test data...
python scripts/generate_daily_data.py --date %date:~-4,4%-%date:~-10,2%-%date:~-7,2%

if %ERRORLEVEL% neq 0 (
    echo WARNING: Tomorrow's test data generation failed (non-critical)
)

REM Run comprehensive validation
echo Running comprehensive validation...
python scripts/run_clean_backtest.py --start-date %date:~-4,4%-%date:~-10,2%-%date:~-7,2% --end-date %date:~-4,4%-%date:~-10,2%-%date:~-7,2% --universe nifty_50 --top-k 5

if %ERRORLEVEL% neq 0 (
    echo WARNING: Comprehensive validation failed (non-critical)
)

REM Create data summary report
echo Creating data summary report...
python scripts/download_historical_data.py --summary > logs\data_summary_%date:~-4,4%%date:~-10,2%%date:~-7,2%.log

REM Archive old logs (keep last 30 days)
echo Archiving old logs...
forfiles /p logs /m *.log /d -30 /c "cmd /c del @path" 2>nul

echo ========================================
echo Daily Data Update - Evening Run COMPLETED
echo Finished at: %date% %time%
echo ========================================
goto :end

:error
echo ========================================
echo Daily Data Update - Evening Run FAILED
echo Failed at: %date% %time%
echo ========================================
exit /b 1

:end
exit /b 0

