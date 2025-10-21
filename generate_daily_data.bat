@echo off
echo Generating daily EOD data for paper trading...
cd /d "C:\Users\rvram\optimal_trading_system"

REM Generate data for today
python scripts/generate_daily_data.py

REM Generate data for tomorrow (for testing)
python scripts/generate_daily_data.py --date %date:~-4,4%-%date:~-10,2%-%date:~-7,2%

echo Daily data generation completed!
echo Files created in incoming/eod/
pause
