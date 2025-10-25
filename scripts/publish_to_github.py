#!/usr/bin/env python3
"""
GitHub Repository Publisher
Helps publish all branches to GitHub repository
"""

import subprocess
import sys
import os

def run_command(command, description):
    """Run a git command and handle errors"""
    print(f"\n{description}...")
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ {description} - SUCCESS")
            if result.stdout.strip():
                print(f"   Output: {result.stdout.strip()}")
        else:
            print(f"❌ {description} - FAILED")
            print(f"   Error: {result.stderr.strip()}")
            return False
        return True
    except Exception as e:
        print(f"❌ {description} - ERROR: {str(e)}")
        return False

def publish_branches(github_url):
    """Publish all branches to GitHub"""
    print("🚀 Publishing Optimal Trading System to GitHub")
    print("=" * 60)
    
    # Step 1: Add remote origin
    if not run_command(f"git remote add origin {github_url}", "Adding remote origin"):
        return False
    
    # Step 2: Push master branch first
    if not run_command("git checkout master", "Switching to master branch"):
        return False
    
    if not run_command("git push -u origin master", "Pushing master branch"):
        return False
    
    # Step 3: Push feature/us-market-compatibility branch
    if not run_command("git checkout feature/us-market-compatibility", "Switching to feature/us-market-compatibility"):
        return False
    
    if not run_command("git push -u origin feature/us-market-compatibility", "Pushing feature/us-market-compatibility branch"):
        return False
    
    # Step 4: Push feature/production-ready-live-eod branch
    if not run_command("git checkout feature/production-ready-live-eod", "Switching to feature/production-ready-live-eod"):
        return False
    
    if not run_command("git push -u origin feature/production-ready-live-eod", "Pushing feature/production-ready-live-eod branch"):
        return False
    
    # Step 5: Push refactor/purged-cv-everywhere branch
    if not run_command("git checkout refactor/purged-cv-everywhere", "Switching to refactor/purged-cv-everywhere"):
        return False
    
    if not run_command("git push -u origin refactor/purged-cv-everywhere", "Pushing refactor/purged-cv-everywhere branch"):
        return False
    
    # Step 6: Switch back to main working branch
    run_command("git checkout feature/us-market-compatibility", "Switching back to main working branch")
    
    print("\n🎉 All branches published successfully!")
    print("\n📋 Published Branches:")
    print("   - master")
    print("   - feature/us-market-compatibility (main working branch)")
    print("   - feature/production-ready-live-eod")
    print("   - refactor/purged-cv-everywhere")
    
    print(f"\n🔗 Repository URL: {github_url}")
    print("✅ Ready for collaboration and deployment!")

def main():
    """Main function"""
    if len(sys.argv) != 2:
        print("Usage: python publish_to_github.py <github_repository_url>")
        print("\nExample:")
        print("  python publish_to_github.py https://github.com/yourusername/optimal_trading_system.git")
        print("\nSteps to get GitHub URL:")
        print("1. Go to https://github.com")
        print("2. Create a new repository named 'optimal_trading_system'")
        print("3. Copy the repository URL")
        print("4. Run this script with the URL")
        return
    
    github_url = sys.argv[1]
    
    # Validate URL format
    if not github_url.startswith('https://github.com/') or not github_url.endswith('.git'):
        print("❌ Invalid GitHub URL format")
        print("Expected format: https://github.com/username/repository.git")
        return
    
    publish_branches(github_url)

if __name__ == "__main__":
    main()
