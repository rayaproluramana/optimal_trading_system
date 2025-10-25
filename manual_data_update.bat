@echo off
REM Manual Data Update Trigger
REM This script allows users to manually trigger data updates

echo ========================================
echo Manual Data Update Trigger
echo ========================================
echo.
echo Choose an option:
echo 1. Full historical download (2019-today)
echo 2. Incremental update (last 7 days)
echo 3. Generate today's data only
echo 4. Run complete daily operations
echo 5. Show data summary
echo 6. Exit
echo.

set /p choice="Enter your choice (1-6): "

cd /d "C:\Users\rvram\optimal_trading_system"
set PYTHONPATH=%CD%

if "%choice%"=="1" goto :full_download
if "%choice%"=="2" goto :incremental_update
if "%choice%"=="3" goto :generate_today
if "%choice%"=="4" goto :daily_operations
if "%choice%"=="5" goto :data_summary
if "%choice%"=="6" goto :exit
goto :invalid_choice

:full_download
echo.
echo Starting full historical download...
echo This may take several minutes...
python scripts/download_historical_data.py --start-date 2019-01-01 --force-full
goto :end

:incremental_update
echo.
echo Starting incremental update...
python scripts/incremental_data_update.py --days-back 7
goto :end

:generate_today
echo.
echo Generating today's data...
python scripts/generate_daily_data.py
python scripts/live_feed_smoke.py --config config/production_config.yaml
python scripts/ingest_eod_live.py
goto :end

:daily_operations
echo.
echo Running complete daily operations...
call daily_data_update_morning.bat
goto :end

:data_summary
echo.
echo Data Summary:
python scripts/download_historical_data.py --summary
goto :end

:invalid_choice
echo.
echo Invalid choice. Please run the script again.
goto :exit

:end
echo.
echo Operation completed. Press any key to exit.
pause >nul

:exit
exit /b 0

