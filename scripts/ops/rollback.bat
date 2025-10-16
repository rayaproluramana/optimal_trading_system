@echo off
REM Rollback Script for Paper Trading System
REM ======================================
REM Usage: rollback.bat [version]
REM Example: rollback.bat v1.0.0

setlocal enabledelayedexpansion

set REPO_ROOT=C:\Users\rvram\trading\progressive_trading_system
set RELEASES_DIR=%REPO_ROOT%\releases
set CURRENT_LINK=%REPO_ROOT%\current

if "%1"=="" (
    echo Usage: rollback.bat [version]
    echo Available versions:
    dir /b "%RELEASES_DIR%" 2>nul
    exit /b 1
)

set TARGET_VERSION=%1
set TARGET_DIR=%RELEASES_DIR%\%TARGET_VERSION%

if not exist "%TARGET_DIR%" (
    echo Error: Version %TARGET_VERSION% not found in %RELEASES_DIR%
    echo Available versions:
    dir /b "%RELEASES_DIR%" 2>nul
    exit /b 1
)

echo Rolling back to version: %TARGET_VERSION%
echo Target directory: %TARGET_DIR%

REM Stop all tasks first
echo Stopping all trading tasks...
schtasks /End /TN "PTS\ScoreDaily" 2>nul
schtasks /End /TN "PTS\ScoreDailyRetry" 2>nul
schtasks /End /TN "PTS\NightlyWF" 2>nul

REM Remove existing current link
if exist "%CURRENT_LINK%" (
    echo Removing existing current link...
    rmdir "%CURRENT_LINK%" 2>nul
)

REM Create new directory junction
echo Creating directory junction to %TARGET_VERSION%...
mklink /J "%CURRENT_LINK%" "%TARGET_DIR%"

if %ERRORLEVEL% neq 0 (
    echo Error: Failed to create directory junction
    exit /b 1
)

REM Verify the rollback
if exist "%CURRENT_LINK%\enhanced_real_data_paper_trading.py" (
    echo ✅ Rollback successful!
    echo Current version: %TARGET_VERSION%
    echo Path: %CURRENT_LINK%
) else (
    echo ❌ Rollback failed - target directory missing required files
    exit /b 1
)

REM Restart tasks
echo Restarting trading tasks...
schtasks /Run /TN "PTS\ScoreDaily"

echo Rollback completed successfully!
echo Next scheduled run will use version: %TARGET_VERSION%
