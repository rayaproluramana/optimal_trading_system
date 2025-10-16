param(
  [switch]$Daily,
  [switch]$Smoke,
  [switch]$Demo
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

try {
  if ($Daily) { 
    python -m src.daily_workflow
    return 
  }
  if ($Smoke) { 
    $env:ALLOW_SANDBOX = "1"
    python -m src.smoke_e2e
    return 
  }
  if ($Demo)  { 
    python -m src.demo_day
    return 
  }

  Write-Host "Usage: .\scripts\tasks.ps1 -Daily | -Smoke | -Demo"
} catch {
  Write-Error $_
  exit 1
}
