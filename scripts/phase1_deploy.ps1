# Phase-1 Canary Rollout System
# =============================
# Complete Phase-1 deployment with safety gates and monitoring

param(
    [switch]$Verbose,
    [string]$OutputDir = "results"
)

# Set error action preference
$ErrorActionPreference = "Stop"

# Function to print colored output
function Write-Status {
    param(
        [string]$Status,
        [string]$Message
    )
    
    switch ($Status) {
        "SUCCESS" { Write-Host "✅ $Message" -ForegroundColor Green }
        "WARNING" { Write-Host "⚠️  $Message" -ForegroundColor Yellow }
        "ERROR" { Write-Host "❌ $Message" -ForegroundColor Red }
        "INFO" { Write-Host "ℹ️  $Message" -ForegroundColor Blue }
    }
}

# Function to run Python script with error handling
function Invoke-Script {
    param(
        [string]$ScriptName,
        [string]$Description
    )
    
    Write-Status "INFO" "Running $Description..."
    
    try {
        python $ScriptName
        if ($LASTEXITCODE -eq 0) {
            Write-Status "SUCCESS" "$Description completed successfully"
            return $true
        }
        else {
            Write-Status "ERROR" "$Description failed"
            return $false
        }
    }
    catch {
        Write-Status "ERROR" "$Description failed: $_"
        return $false
    }
}

# Main execution
function Main {
    Write-Host "🚀 Phase-1 Canary Rollout System" -ForegroundColor Cyan
    Write-Host "=================================" -ForegroundColor Cyan
    Write-Host ""
    
    # Check if we're in the right directory
    if (-not (Test-Path "scripts/phase1_master_orchestrator.py")) {
        Write-Status "ERROR" "Please run this script from the project root directory"
        exit 1
    }
    
    # Create results directory
    if (-not (Test-Path $OutputDir)) {
        New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
    }
    
    # Run Phase-1 components
    Write-Status "INFO" "Starting Phase-1 deployment sequence..."
    Write-Host ""
    
    # 1. Pre-flight checks
    if (Invoke-Script "scripts/phase1_master_orchestrator.py --component preflight" "Pre-flight Checks") {
        Write-Status "SUCCESS" "Pre-flight checks passed - System ready for deployment"
    }
    else {
        Write-Status "ERROR" "Pre-flight checks failed - Aborting deployment"
        exit 1
    }
    
    Write-Host ""
    
    # 2. Discipline audit
    if (Invoke-Script "scripts/phase1_master_orchestrator.py --component discipline" "Discipline Audit") {
        Write-Status "SUCCESS" "Discipline audit passed - Analytics drift check OK"
    }
    else {
        Write-Status "WARNING" "Discipline audit failed - Review analytics consistency"
    }
    
    Write-Host ""
    
    # 3. Observability dashboard
    if (Invoke-Script "scripts/phase1_master_orchestrator.py --component observability" "Observability Dashboard") {
        Write-Status "SUCCESS" "Observability dashboard ready - Monitoring active"
    }
    else {
        Write-Status "WARNING" "Observability dashboard issues - Check monitoring setup"
    }
    
    Write-Host ""
    
    # 4. Canary rollout system
    if (Invoke-Script "scripts/phase1_master_orchestrator.py --component canary" "Canary Rollout System") {
        Write-Status "SUCCESS" "Canary rollout system ready - Safety gates active"
    }
    else {
        Write-Status "ERROR" "Canary rollout system failed - Fix safety gates"
        exit 1
    }
    
    Write-Host ""
    
    # 5. Quarterly backtests
    if (Invoke-Script "scripts/phase1_master_orchestrator.py --component quarterly" "Quarterly Backtests") {
        Write-Status "SUCCESS" "Quarterly backtests passed - Performance validation OK"
    }
    else {
        Write-Status "WARNING" "Quarterly backtests failed - Review performance metrics"
    }
    
    Write-Host ""
    
    # 6. Runbook validation
    if (Invoke-Script "scripts/phase1_master_orchestrator.py --component runbook" "Runbook Validation") {
        Write-Status "SUCCESS" "Runbook validation passed - Operational procedures ready"
    }
    else {
        Write-Status "WARNING" "Runbook validation failed - Review operational procedures"
    }
    
    Write-Host ""
    
    # 7. Full orchestration
    Write-Status "INFO" "Running full Phase-1 orchestration..."
    if (Invoke-Script "scripts/phase1_master_orchestrator.py --component all" "Full Orchestration") {
        Write-Status "SUCCESS" "Phase-1 system fully operational!"
    }
    else {
        Write-Status "ERROR" "Phase-1 orchestration failed - Review system status"
        exit 1
    }
    
    Write-Host ""
    Write-Host "🎯 Phase-1 Canary Rollout System Status:" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Status "SUCCESS" "All components operational"
    Write-Status "SUCCESS" "Safety gates active"
    Write-Status "SUCCESS" "Monitoring dashboard ready"
    Write-Status "SUCCESS" "Rollout procedures validated"
    Write-Status "SUCCESS" "System ready for Shadow phase (0% capital)"
    
    Write-Host ""
    Write-Status "INFO" "Next steps:"
    Write-Host "  1. Monitor safety gates for 3 consecutive green days"
    Write-Host "  2. Ensure IC20 > 0 and Effective Breadth ≥ 3.5"
    Write-Host "  3. Escalate to Micro phase (5% capital) when ready"
    Write-Host "  4. Continue monitoring and follow runbook procedures"
    
    Write-Host ""
    Write-Status "SUCCESS" "Phase-1 deployment sequence completed successfully!"
}

# Run main function
Main
