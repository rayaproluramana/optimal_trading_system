# Release Script v1.5.3-rc2 - PowerShell Safe, ASCII Only
# Usage: ./scripts/release_v1_5.ps1

param(
    [string]$Version = "1.5.3-rc2",
    [switch]$DryRun = $false
)

Write-Host "=== RELEASE SCRIPT v1.5 - ASCII ONLY ===" -ForegroundColor Green
Write-Host "Target Version: $Version" -ForegroundColor Yellow
Write-Host "Dry Run: $DryRun" -ForegroundColor Yellow

# Set environment for sandbox mode
$env:ALLOW_SANDBOX = "1"

# Clean release artifacts directory
$releaseDir = "artifacts/release/$Version"
if (Test-Path $releaseDir) {
    Write-Host "[CLEAN] Removing existing release directory" -ForegroundColor Blue
    Remove-Item -Recurse -Force $releaseDir
}
New-Item -ItemType Directory -Force -Path $releaseDir | Out-Null

Write-Host "[TEST] Running smoke test suite..." -ForegroundColor Blue
try {
    python -m pytest -q tests/test_perf_smoke.py
    if ($LASTEXITCODE -ne 0) { throw "Performance tests failed" }
    Write-Host "[OK] Performance tests passed" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Smoke tests failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host "[TEST] Running acceptance suites..." -ForegroundColor Blue
try {
    python acceptance_test_v15_1.py
    if ($LASTEXITCODE -ne 0) { throw "Acceptance v15.1 failed" }
    
    python acceptance_test_explainability_v1_5_2.py
    if ($LASTEXITCODE -ne 0) { throw "Explainability acceptance failed" }
    
    Write-Host "[OK] Acceptance tests passed" -ForegroundColor Green
} catch {
    Write-Host "[ERROR] Acceptance tests failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

Write-Host "[BUILD] Generating sample reports..." -ForegroundColor Blue

# Generate sample JSON report
$jsonReport = python -c "
import json
from src.stock_360_analyzer import analyze_stock
r = analyze_stock('SBIN', horizon_days=3, data_mode='sandbox')
print(json.dumps(r, indent=2, default=str))
" 2>$null

if ($jsonReport) {
    $jsonReport | Out-File -FilePath "$releaseDir/sample_report.json" -Encoding UTF8
    Write-Host "[OK] Sample JSON report generated" -ForegroundColor Green
} else {
    Write-Host "[WARN] Could not generate JSON report" -ForegroundColor Yellow
}

# Generate sample MD report  
Write-Host "[BUILD] Generating sample MD report..." -ForegroundColor Blue
python -m src.stock_360_analyzer --symbol SBIN --horizon 3 --data sandbox --report md > "$releaseDir/sample_report.md" 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host "[OK] Sample MD report generated" -ForegroundColor Green
} else {
    Write-Host "[WARN] Could not generate MD report" -ForegroundColor Yellow
}

# Copy VRC and evidence pack if they exist
if (Test-Path "artifacts/vrc") {
    Write-Host "[COPY] VRC artifacts found" -ForegroundColor Blue
    Copy-Item -Recurse "artifacts/vrc" "$releaseDir/" -ErrorAction SilentlyContinue
}

if (Test-Path "artifacts/evidence") {
    Write-Host "[COPY] Evidence pack artifacts found" -ForegroundColor Blue  
    Copy-Item -Recurse "artifacts/evidence" "$releaseDir/" -ErrorAction SilentlyContinue
}

# Generate release summary
Write-Host "[BUILD] Creating release summary..." -ForegroundColor Blue
$summary = python -c "
from src.stock_360_analyzer import analyze_stock
r = analyze_stock('SBIN', horizon_days=3, data_mode='sandbox')
exp = r.get('explainability', {})
diag = r.get('diagnostics', {})
print('RELEASE_SUMMARY: action=' + r['recommendation']['action'] + 
      ' conf=' + str(round(r['ml_prediction']['adjusted_conf'], 3)) +
      ' ers=' + (str(round(exp.get('ers', -1), 3)) if isinstance(exp.get('ers', None), (int, float)) else 'NA') +
      ' dri=' + str(round(diag.get('data_reliability_index', -1), 3)) +
      ' drift=' + str(diag.get('feature_drift', {}).get('max_abs_z', 'NA')))
" 2>$null

if ($summary) {
    $summary | Out-File -FilePath "$releaseDir/RELEASE_SUMMARY.txt" -Encoding ASCII
    Write-Host "[OK] Release summary created" -ForegroundColor Green
    Write-Host "Summary: $summary" -ForegroundColor Cyan
} else {
    Write-Host "[ERROR] Could not generate release summary" -ForegroundColor Red
    exit 1
}

# Update version
if (-not $DryRun) {
    Write-Host "[VERSION] Updating version to $Version..." -ForegroundColor Blue
    $versionContent = @"
"""Version information for progressive trading system."""

__version__ = "$Version"
"@
    $versionContent | Out-File -FilePath "src/__version__.py" -Encoding UTF8
    Write-Host "[OK] Version updated in src/__version__.py" -ForegroundColor Green
} else {
    Write-Host "[DRYRUN] Would update version to $Version" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== RELEASE $Version COMPLETE ===" -ForegroundColor Green
Write-Host "Artifacts location: $releaseDir" -ForegroundColor Cyan
Write-Host "Release summary:" -ForegroundColor Cyan
if (Test-Path "$releaseDir/RELEASE_SUMMARY.txt") {
    Get-Content "$releaseDir/RELEASE_SUMMARY.txt"
}

Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Review artifacts in $releaseDir" -ForegroundColor White
Write-Host "2. Run final acceptance: python acceptance_test_v15_1.py" -ForegroundColor White
Write-Host "3. Commit version bump and tag release" -ForegroundColor White
