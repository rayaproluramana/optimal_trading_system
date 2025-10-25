@echo off
echo Starting Daily Operations - %DATE% %TIME%
cd /d "C:\Users\rvram\optimal_trading_system"
"C:\Users\rvram\AppData\Local\Programs\Python\Python311\python.exe" scripts/run_operations.py daily
echo Daily Operations completed - %DATE% %TIME%
pause
