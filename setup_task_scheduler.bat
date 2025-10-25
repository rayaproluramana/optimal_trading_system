@echo off
REM Windows Task Scheduler Configuration
REM This script sets up automated daily data updates

echo ========================================
echo Setting up Windows Task Scheduler
echo ========================================

REM Get the current directory
set "SCRIPT_DIR=%~dp0"
set "BAT_FILE_MORNING=%SCRIPT_DIR%daily_data_update_morning.bat"
set "BAT_FILE_EVENING=%SCRIPT_DIR%daily_data_update_evening.bat"

echo Script directory: %SCRIPT_DIR%
echo Morning batch file: %BAT_FILE_MORNING%
echo Evening batch file: %BAT_FILE_EVENING%

REM Create morning task (6:30 AM)
echo.
echo Creating morning task (6:30 AM)...
schtasks /create /tn "Nifty50DataUpdateMorning" /tr "%BAT_FILE_MORNING%" /sc daily /st 06:30 /f

if %ERRORLEVEL% equ 0 (
    echo ✓ Morning task created successfully
) else (
    echo ✗ Failed to create morning task
)

REM Create evening task (7:00 PM)
echo.
echo Creating evening task (7:00 PM)...
schtasks /create /tn "Nifty50DataUpdateEvening" /tr "%BAT_FILE_EVENING%" /sc daily /st 19:00 /f

if %ERRORLEVEL% equ 0 (
    echo ✓ Evening task created successfully
) else (
    echo ✗ Failed to create evening task
)

REM Show created tasks
echo.
echo Created tasks:
schtasks /query /tn "Nifty50DataUpdateMorning" /fo list
schtasks /query /tn "Nifty50DataUpdateEvening" /fo list

echo.
echo ========================================
echo Task Scheduler Setup Complete
echo ========================================
echo.
echo Tasks created:
echo - Nifty50DataUpdateMorning (6:30 AM daily)
echo - Nifty50DataUpdateEvening (7:00 PM daily)
echo.
echo To manage tasks:
echo - View: schtasks /query /tn "Nifty50DataUpdateMorning"
echo - Run: schtasks /run /tn "Nifty50DataUpdateMorning"
echo - Delete: schtasks /delete /tn "Nifty50DataUpdateMorning" /f
echo.
echo Press any key to exit.
pause >nul

