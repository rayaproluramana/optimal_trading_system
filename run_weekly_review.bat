@echo off
echo Starting Weekly Review - %DATE% %TIME%
cd /d "C:\Users\rvram\optimal_trading_system"
"C:\Users\rvram\AppData\Local\Programs\Python\Python311\python.exe" scripts/run_operations.py weekly
echo Weekly Review completed - %DATE% %TIME%
pause
