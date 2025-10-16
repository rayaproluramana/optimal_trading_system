@echo off
REM Deployment Script for Paper Trading System
REM =========================================
REM Usage: deploy.bat [version]
REM Example: deploy.bat v1.0.0

setlocal enabledelayedexpansion

set REPO_ROOT=C:\Users\rvram\trading\progressive_trading_system
set RELEASES_DIR=%REPO_ROOT%\releases
set CURRENT_LINK=%REPO_ROOT%\current

if "%1"=="" (
    echo Usage: deploy.bat [version]
    echo Example: deploy.bat v1.0.0
    exit /b 1
)

set VERSION=%1
set VERSION_DIR=%RELEASES_DIR%\%VERSION%

echo Deploying version: %VERSION%
echo Target directory: %VERSION_DIR%

REM Create releases directory if it doesn't exist
if not exist "%RELEASES_DIR%" (
    echo Creating releases directory...
    mkdir "%RELEASES_DIR%"
)

REM Stop all tasks first
echo Stopping all trading tasks...
schtasks /End /TN "PTS\ScoreDaily" 2>nul
schtasks /End /TN "PTS\ScoreDailyRetry" 2>nul
schtasks /End /TN "PTS\NightlyWF" 2>nul

REM Copy current code to versioned directory
echo Copying current code to %VERSION%...
if exist "%VERSION_DIR%" (
    echo Removing existing %VERSION% directory...
    rmdir /s /q "%VERSION_DIR%"
)

mkdir "%VERSION_DIR%"

REM Copy essential files
echo Copying essential files...
xcopy "%REPO_ROOT%\enhanced_real_data_paper_trading.py" "%VERSION_DIR%\" /Y
xcopy "%REPO_ROOT%\scripts" "%VERSION_DIR%\scripts\" /E /Y
xcopy "%REPO_ROOT%\core_functionality" "%VERSION_DIR%\core_functionality\" /E /Y
xcopy "%REPO_ROOT%\data" "%VERSION_DIR%\data\" /E /Y
xcopy "%REPO_ROOT%\requirements-lock.txt" "%VERSION_DIR%\" /Y
xcopy "%REPO_ROOT%\env.template" "%VERSION_DIR%\" /Y

REM Create necessary directories
mkdir "%VERSION_DIR%\outputs" 2>nul
mkdir "%VERSION_DIR%\logs" 2>nul

REM Remove existing current link
if exist "%CURRENT_LINK%" (
    echo Removing existing current link...
    rmdir "%CURRENT_LINK%" 2>nul
)

REM Create new directory junction
echo Creating directory junction to %VERSION%...
mklink /J "%CURRENT_LINK%" "%VERSION_DIR%"

if %ERRORLEVEL% neq 0 (
    echo Error: Failed to create directory junction
    exit /b 1
)

REM Verify the deployment
if exist "%CURRENT_LINK%\enhanced_real_data_paper_trading.py" (
    echo ✅ Deployment successful!
    echo Deployed version: %VERSION%
    echo Path: %CURRENT_LINK%
) else (
    echo ❌ Deployment failed - target directory missing required files
    exit /b 1
)

REM Update Task Scheduler to use current path
echo Updating Task Scheduler paths...
schtasks /Change /TN "PTS\ScoreDaily" /TR "cmd /c cd %CURRENT_LINK% && scripts\ops\run_job.bat score_daily"
schtasks /Change /TN "PTS\ScoreDailyRetry" /TR "cmd /c cd %CURRENT_LINK% && scripts\ops\run_job.bat score_daily"
schtasks /Change /TN "PTS\NightlyWF" /TR "cmd /c cd %CURRENT_LINK% && scripts\ops\run_job.bat nightly_wf_accumulate"

REM Restart tasks
echo Restarting trading tasks...
schtasks /Run /TN "PTS\ScoreDaily"

echo Deployment completed successfully!
echo Next scheduled run will use version: %VERSION%
echo Rollback command: rollback.bat [previous_version]
