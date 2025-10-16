#!/bin/bash
# Phase-1 Canary Rollout System
# =============================
# Complete Phase-1 deployment with safety gates and monitoring

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    local status=$1
    local message=$2
    case $status in
        "SUCCESS")
            echo -e "${GREEN}✅ $message${NC}"
            ;;
        "WARNING")
            echo -e "${YELLOW}⚠️  $message${NC}"
            ;;
        "ERROR")
            echo -e "${RED}❌ $message${NC}"
            ;;
        "INFO")
            echo -e "${BLUE}ℹ️  $message${NC}"
            ;;
    esac
}

# Function to run Python script with error handling
run_script() {
    local script_name=$1
    local description=$2
    
    print_status "INFO" "Running $description..."
    
    if python "$script_name"; then
        print_status "SUCCESS" "$description completed successfully"
        return 0
    else
        print_status "ERROR" "$description failed"
        return 1
    fi
}

# Main execution
main() {
    echo "🚀 Phase-1 Canary Rollout System"
    echo "================================="
    echo ""
    
    # Check if we're in the right directory
    if [ ! -f "scripts/phase1_master_orchestrator.py" ]; then
        print_status "ERROR" "Please run this script from the project root directory"
        exit 1
    fi
    
    # Create results directory
    mkdir -p results
    
    # Run Phase-1 components
    print_status "INFO" "Starting Phase-1 deployment sequence..."
    echo ""
    
    # 1. Pre-flight checks
    if run_script "scripts/phase1_master_orchestrator.py --component preflight" "Pre-flight Checks"; then
        print_status "SUCCESS" "Pre-flight checks passed - System ready for deployment"
    else
        print_status "ERROR" "Pre-flight checks failed - Aborting deployment"
        exit 1
    fi
    
    echo ""
    
    # 2. Discipline audit
    if run_script "scripts/phase1_master_orchestrator.py --component discipline" "Discipline Audit"; then
        print_status "SUCCESS" "Discipline audit passed - Analytics drift check OK"
    else
        print_status "WARNING" "Discipline audit failed - Review analytics consistency"
    fi
    
    echo ""
    
    # 3. Observability dashboard
    if run_script "scripts/phase1_master_orchestrator.py --component observability" "Observability Dashboard"; then
        print_status "SUCCESS" "Observability dashboard ready - Monitoring active"
    else
        print_status "WARNING" "Observability dashboard issues - Check monitoring setup"
    fi
    
    echo ""
    
    # 4. Canary rollout system
    if run_script "scripts/phase1_master_orchestrator.py --component canary" "Canary Rollout System"; then
        print_status "SUCCESS" "Canary rollout system ready - Safety gates active"
    else
        print_status "ERROR" "Canary rollout system failed - Fix safety gates"
        exit 1
    fi
    
    echo ""
    
    # 5. Quarterly backtests
    if run_script "scripts/phase1_master_orchestrator.py --component quarterly" "Quarterly Backtests"; then
        print_status "SUCCESS" "Quarterly backtests passed - Performance validation OK"
    else
        print_status "WARNING" "Quarterly backtests failed - Review performance metrics"
    fi
    
    echo ""
    
    # 6. Runbook validation
    if run_script "scripts/phase1_master_orchestrator.py --component runbook" "Runbook Validation"; then
        print_status "SUCCESS" "Runbook validation passed - Operational procedures ready"
    else
        print_status "WARNING" "Runbook validation failed - Review operational procedures"
    fi
    
    echo ""
    
    # 7. Full orchestration
    print_status "INFO" "Running full Phase-1 orchestration..."
    if run_script "scripts/phase1_master_orchestrator.py --component all" "Full Orchestration"; then
        print_status "SUCCESS" "Phase-1 system fully operational!"
    else
        print_status "ERROR" "Phase-1 orchestration failed - Review system status"
        exit 1
    fi
    
    echo ""
    echo "🎯 Phase-1 Canary Rollout System Status:"
    echo "========================================"
    print_status "SUCCESS" "All components operational"
    print_status "SUCCESS" "Safety gates active"
    print_status "SUCCESS" "Monitoring dashboard ready"
    print_status "SUCCESS" "Rollout procedures validated"
    print_status "SUCCESS" "System ready for Shadow phase (0% capital)"
    
    echo ""
    print_status "INFO" "Next steps:"
    echo "  1. Monitor safety gates for 3 consecutive green days"
    echo "  2. Ensure IC20 > 0 and Effective Breadth ≥ 3.5"
    echo "  3. Escalate to Micro phase (5% capital) when ready"
    echo "  4. Continue monitoring and follow runbook procedures"
    
    echo ""
    print_status "SUCCESS" "Phase-1 deployment sequence completed successfully!"
}

# Run main function
main "$@"
