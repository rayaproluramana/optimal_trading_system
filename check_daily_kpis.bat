@echo off
echo Checking Daily KPIs - %DATE% %TIME%
cd /d "C:\Users\rvram\optimal_trading_system"
"C:\Users\rvram\AppData\Local\Programs\Python\Python311\python.exe" scripts/daily_monitoring_kpis.py kpis
echo KPIs check completed - %DATE% %TIME%
pause
