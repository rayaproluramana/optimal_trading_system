@echo off
REM Log Rotation Script for Paper Trading System
REM Keeps logs for 30 days, removes older files

setlocal enabledelayedexpansion

set LOG_DIR=C:\Users\rvram\trading\progressive_trading_system\logs\papertrading
set RETENTION_DAYS=30

echo Starting log rotation for paper trading system...
echo Log directory: %LOG_DIR%
echo Retention period: %RETENTION_DAYS% days

REM Calculate cutoff date
for /f "tokens=2 delims==" %%a in ('wmic OS Get localdatetime /value') do set "dt=%%a"
set "YY=%dt:~2,2%" & set "YYYY=%dt:~0,4%" & set "MM=%dt:~4,2%" & set "DD=%dt:~6,2%"
set "HH=%dt:~8,2%" & set "Min=%dt:~10,2%" & set "Sec=%dt:~12,2%"

REM Calculate cutoff date (30 days ago)
set /a "DD=DD-RETENTION_DAYS"
if %DD% LSS 1 (
    set /a "MM=MM-1"
    if %MM% LSS 1 (
        set /a "MM=12"
        set /a "YYYY=YYYY-1"
    )
    if %MM%==1 set /a "DD=DD+31"
    if %MM%==2 (
        set /a "DD=DD+28"
        set /a "leap=YYYY%%4"
        if !leap!==0 set /a "DD=DD+1"
    )
    if %MM%==3 set /a "DD=DD+31"
    if %MM%==4 set /a "DD=DD+30"
    if %MM%==5 set /a "DD=DD+31"
    if %MM%==6 set /a "DD=DD+30"
    if %MM%==7 set /a "DD=DD+31"
    if %MM%==8 set /a "DD=DD+31"
    if %MM%==9 set /a "DD=DD+30"
    if %MM%==10 set /a "DD=DD+31"
    if %MM%==11 set /a "DD=DD+30"
    if %MM%==12 set /a "DD=DD+31"
)

REM Format cutoff date
set "CUTOFF_DATE=%YYYY%-%MM%-%DD%"

echo Cutoff date: %CUTOFF_DATE%
echo Removing log directories older than %CUTOFF_DATE%...

REM Remove old log directories
for /d %%i in ("%LOG_DIR%\*") do (
    set "dir_name=%%~ni"
    if "!dir_name!" LSS "%CUTOFF_DATE%" (
        echo Removing old log directory: !dir_name!
        rmdir /s /q "%%i"
    )
)

echo Log rotation completed.
echo Current log directories:
dir /b "%LOG_DIR%"

REM Create a log rotation log entry
echo %date% %time% - Log rotation completed. Cutoff: %CUTOFF_DATE% >> "%LOG_DIR%\log_rotation.log"

endlocal
