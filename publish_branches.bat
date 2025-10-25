@echo off
echo Publishing Optimal Trading System to GitHub
echo ==========================================

if "%1"=="" (
    echo Usage: publish_branches.bat ^<github_repository_url^>
    echo.
    echo Example:
    echo   publish_branches.bat https://github.com/yourusername/optimal_trading_system.git
    echo.
    echo Steps to get GitHub URL:
    echo 1. Go to https://github.com
    echo 2. Create a new repository named 'optimal_trading_system'
    echo 3. Copy the repository URL
    echo 4. Run this script with the URL
    pause
    exit /b 1
)

set GITHUB_URL=%1

echo Adding remote origin...
git remote add origin %GITHUB_URL%
if errorlevel 1 (
    echo Failed to add remote origin
    pause
    exit /b 1
)

echo.
echo Pushing master branch...
git checkout master
git push -u origin master
if errorlevel 1 (
    echo Failed to push master branch
    pause
    exit /b 1
)

echo.
echo Pushing feature/us-market-compatibility branch...
git checkout feature/us-market-compatibility
git push -u origin feature/us-market-compatibility
if errorlevel 1 (
    echo Failed to push feature/us-market-compatibility branch
    pause
    exit /b 1
)

echo.
echo Pushing feature/production-ready-live-eod branch...
git checkout feature/production-ready-live-eod
git push -u origin feature/production-ready-live-eod
if errorlevel 1 (
    echo Failed to push feature/production-ready-live-eod branch
    pause
    exit /b 1
)

echo.
echo Pushing refactor/purged-cv-everywhere branch...
git checkout refactor/purged-cv-everywhere
git push -u origin refactor/purged-cv-everywhere
if errorlevel 1 (
    echo Failed to push refactor/purged-cv-everywhere branch
    pause
    exit /b 1
)

echo.
echo Switching back to main working branch...
git checkout feature/us-market-compatibility

echo.
echo ==========================================
echo All branches published successfully!
echo.
echo Published Branches:
echo   - master
echo   - feature/us-market-compatibility (main working branch)
echo   - feature/production-ready-live-eod
echo   - refactor/purged-cv-everywhere
echo.
echo Repository URL: %GITHUB_URL%
echo Ready for collaboration and deployment!
echo ==========================================
pause
