# tasks.ps1
# PowerShell automation for sandbox_copilot daily workflow
# Usage: .\scripts\tasks.ps1 -Daily | -Smoke | -Demo

param(
    [switch]$Daily,
    [switch]$Smoke,
    [switch]$Demo,
    [string]$Date = (Get-Date -Format yyyy-MM-dd),
    [int]$Horizon = 5,
    [string]$Symbols = "SBIN,TCS,INFY"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

try {
    if ($Daily) {
        Write-Host "🚀 Running Daily Workflow" -ForegroundColor Green
        python src\daily_workflow.py --date $Date --horizon $Horizon --symbols $Symbols
        return
    }
    
    if ($Smoke) {
        Write-Host "💨 Running Smoke Test" -ForegroundColor Green
        $env:ALLOW_SANDBOX = "1"
        python src\smoke_e2e.py
        return
    }
    
    if ($Demo) {
        Write-Host "🎭 Running Demo" -ForegroundColor Green
        python src\demo_day.py
        return
    }

    Write-Host "Usage: .\scripts\tasks.ps1 -Daily | -Smoke | -Demo"
    Write-Host ""
    Write-Host "Examples:"
    Write-Host "  .\scripts\tasks.ps1 -Daily                    # Run full daily workflow"
    Write-Host "  .\scripts\tasks.ps1 -Smoke                    # Run smoke tests"
    Write-Host "  .\scripts\tasks.ps1 -Demo                     # Run demo showcase"
    Write-Host "  .\scripts\tasks.ps1 -Daily -Symbols 'SBIN,TCS,INFY,RELIANCE'"
}
catch {
    Write-Error $_
    exit 1
}
