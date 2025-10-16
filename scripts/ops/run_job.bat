@echo off
REM Job runner script for paper trading system
REM Usage: run_job.bat <job_name>

setlocal enabledelayedexpansion

set JOB_NAME=%1
set REPO_ROOT=C:\Users\rvram\trading\progressive_trading_system
set LOG_DIR=%REPO_ROOT%\logs\papertrading\%date:~-4,4%-%date:~-10,2%-%date:~-7,2%
set PYTHON_SCRIPT=

REM Create log directory
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

REM Set Python script based on job name
if "%JOB_NAME%"=="score_daily" (
    set PYTHON_SCRIPT=enhanced_real_data_paper_trading.py
) else if "%JOB_NAME%"=="nightly_wf_accumulate" (
    set PYTHON_SCRIPT=scripts\run_daily_shadow.py
) else (
    echo Unknown job: %JOB_NAME%
    exit /b 1
)

REM Change to repo directory
cd /d "%REPO_ROOT%"

REM Set environment variables
set PYTHONUNBUFFERED=1
set PRICING_POLICY=close
set PRICING_FALLBACK_POLICY=skip

REM Run log rotation first (keep 30 days)
echo Running log rotation...
call "%~dp0log_rotation.bat"

REM Run the job
echo Starting job: %JOB_NAME% at %time%
python "%PYTHON_SCRIPT%" > "%LOG_DIR%\%JOB_NAME%.log" 2>&1
set EXIT_CODE=%ERRORLEVEL%

echo Job %JOB_NAME% completed with exit code %EXIT_CODE% at %time%

REM Exit with the same code as the Python script
exit /b %EXIT_CODE%
