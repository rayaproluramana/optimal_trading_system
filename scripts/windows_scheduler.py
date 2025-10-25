#!/usr/bin/env python3
"""
Windows Task Scheduler Setup for Optimal Trading System
Creates scheduled tasks for daily operations and weekly reviews
"""

import subprocess
import sys
import os
from pathlib import Path
from datetime import datetime

def run_command(cmd: str, description: str) -> bool:
    """Run a command and return success status."""
    print(f"Setting up: {description}")
    print(f"Command: {cmd}")
    
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
        
        if result.returncode == 0:
            print(f"SUCCESS: {description}")
            if result.stdout:
                print(f"Output: {result.stdout}")
            return True
        else:
            print(f"FAILED: {description}")
            if result.stderr:
                print(f"Error: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT: {description}")
        return False
    except Exception as e:
        print(f"ERROR: {description} - {e}")
        return False

def setup_windows_scheduler():
    """Set up Windows scheduled tasks for OTS."""
    print("WINDOWS TASK SCHEDULER SETUP")
    print("="*60)
    
    # Get Python and project paths
    python_path = sys.executable
    project_root = Path.cwd()
    
    print(f"Python Path: {python_path}")
    print(f"Project Root: {project_root}")
    
    # Create logs directory
    logs_dir = project_root / "logs"
    logs_dir.mkdir(exist_ok=True)
    
    # Task 1: Daily Operations (EOD run) - Weekdays only
    daily_cmd = f'"{python_path}" "{project_root}/scripts/run_operations.py" daily'
    daily_task_cmd = f'''SCHTASKS /Create /TN "OTS-DailyOps" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 18:45 /TR "{daily_cmd}" /F'''
    
    success1 = run_command(daily_task_cmd, "Daily Operations Task (Mon-Fri 6:45 PM)")
    
    # Task 2: Weekly Review
    weekly_cmd = f'"{python_path}" "{project_root}/scripts/run_operations.py" weekly'
    weekly_task_cmd = f'''SCHTASKS /Create /TN "OTS-WeeklyReview" /SC WEEKLY /D SUN /ST 10:00 /TR "{weekly_cmd}" /F'''
    
    success2 = run_command(weekly_task_cmd, "Weekly Review Task (Sunday 10:00 AM)")
    
    # Task 3: Daily KPIs Check - Weekdays only
    kpis_cmd = f'"{python_path}" "{project_root}/scripts/daily_monitoring_kpis.py" kpis'
    kpis_task_cmd = f'''SCHTASKS /Create /TN "OTS-DailyKPIs" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 19:00 /TR "{kpis_cmd}" /F'''
    
    success3 = run_command(kpis_task_cmd, "Daily KPIs Check (Mon-Fri 7:00 PM)")
    
    # Create batch files for easier management
    create_batch_files(project_root, python_path)
    
    # Summary
    print("\n" + "="*60)
    print("SCHEDULER SETUP SUMMARY")
    print("="*60)
    
    tasks = [
        ("Daily Operations", success1),
        ("Weekly Review", success2),
        ("Daily KPIs", success3)
    ]
    
    successful = sum(1 for _, success in tasks if success)
    total = len(tasks)
    
    print(f"Tasks Created: {successful}/{total}")
    
    for task_name, success in tasks:
        status = "SUCCESS" if success else "FAILED"
        print(f"  {task_name}: {status}")
    
    if successful == total:
        print("\nAll scheduled tasks created successfully!")
        print("\nNext steps:")
        print("1. Check Task Scheduler (taskschd.msc) to verify tasks")
        print("2. Test tasks manually before relying on automation")
        print("3. Monitor logs/ directory for execution logs")
        print("4. Adjust timing if needed for your timezone")
    else:
        print(f"\n{total-successful} tasks failed. Check errors above.")
    
    print("="*60)

def create_batch_files(project_root: Path, python_path: str):
    """Create batch files for easier task management."""
    print("\nCreating batch files for task management...")
    
    # Daily operations batch file
    daily_batch = project_root / "run_daily_ops.bat"
    with open(daily_batch, 'w') as f:
        f.write(f'''@echo off
echo Starting Daily Operations - %DATE% %TIME%
cd /d "{project_root}"
"{python_path}" scripts/run_operations.py daily
echo Daily Operations completed - %DATE% %TIME%
pause
''')
    
    # Weekly review batch file
    weekly_batch = project_root / "run_weekly_review.bat"
    with open(weekly_batch, 'w') as f:
        f.write(f'''@echo off
echo Starting Weekly Review - %DATE% %TIME%
cd /d "{project_root}"
"{python_path}" scripts/run_operations.py weekly
echo Weekly Review completed - %DATE% %TIME%
pause
''')
    
    # KPIs check batch file
    kpis_batch = project_root / "check_daily_kpis.bat"
    with open(kpis_batch, 'w') as f:
        f.write(f'''@echo off
echo Checking Daily KPIs - %DATE% %TIME%
cd /d "{project_root}"
"{python_path}" scripts/daily_monitoring_kpis.py kpis
echo KPIs check completed - %DATE% %TIME%
pause
''')
    
    print("Batch files created:")
    print(f"  - {daily_batch}")
    print(f"  - {weekly_batch}")
    print(f"  - {kpis_batch}")

def list_tasks():
    """List existing OTS scheduled tasks."""
    print("EXISTING OTS SCHEDULED TASKS")
    print("="*60)
    
    cmd = 'SCHTASKS /Query /TN "OTS-DailyOps" /FO LIST /V'
    run_command(cmd, "Daily Operations Task Details")
    
    cmd = 'SCHTASKS /Query /TN "OTS-WeeklyReview" /FO LIST /V'
    run_command(cmd, "Weekly Review Task Details")
    
    cmd = 'SCHTASKS /Query /TN "OTS-DailyKPIs" /FO LIST /V'
    run_command(cmd, "Daily KPIs Task Details")

def delete_tasks():
    """Delete existing OTS scheduled tasks."""
    print("DELETING OTS SCHEDULED TASKS")
    print("="*60)
    
    tasks = ["OTS-DailyOps", "OTS-WeeklyReview", "OTS-DailyKPIs"]
    
    for task in tasks:
        cmd = f'SCHTASKS /Delete /TN "{task}" /F'
        run_command(cmd, f"Delete {task}")

def main():
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "setup":
            setup_windows_scheduler()
        elif command == "list":
            list_tasks()
        elif command == "delete":
            delete_tasks()
        else:
            print("Usage: python windows_scheduler.py [setup|list|delete]")
    else:
        setup_windows_scheduler()

if __name__ == "__main__":
    main()
