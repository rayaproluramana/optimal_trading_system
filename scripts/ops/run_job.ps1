Param(
  [Parameter(Position=0,Mandatory=$true)][ValidateSet('train_guarded_publish','score_daily','nightly_wf_accumulate','strict_if_ready')] [string]$job
)

$ErrorActionPreference = 'Stop'

# --- config ---
$RepoDir = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $RepoDir

$PY = "python"
$CSV_DIR = "outputs/analytics"
$REL_DIR = "models/releases"
$CUR_LINK = "models/current"
$BEST_CFG = "overrides/best_nse.yaml"
$LATEST = "outputs/latest/report.json"

function Ensure-ReleaseDirs {
  New-Item -ItemType Directory -Force -Path $CSV_DIR | Out-Null
  New-Item -ItemType Directory -Force -Path $REL_DIR | Out-Null
  New-Item -ItemType Directory -Force -Path (Split-Path $CUR_LINK) | Out-Null
  New-Item -ItemType Directory -Force -Path "outputs/logs" | Out-Null
}

switch ($job) {
  'train_guarded_publish' {
    Ensure-ReleaseDirs
    & $PY -m cli.run_wf backtest wf `
      --config $BEST_CFG `
      --set gates.costs.min_days=60 `
      --set gates.performance.precision_min_days=60 `
      --set backtest.limits.turnover_limit=0.80 `
      --results-csv "$CSV_DIR/weekly_strict.csv"

    & $PY scripts/diagnostics/kpi_batch_from_csv.py "$CSV_DIR/weekly_strict.csv" --latest 1 --gates --require-pass

    $runDir = & $PY -c "import json,glob,os; paths=sorted(glob.glob('outputs/**/report.json', recursive=True)); print(os.path.dirname(paths[-1]) if paths else '')"
    if (-not $runDir) { throw 'No report found to publish' }
    $ts = Get-Date -Format 'yyyyMMdd-HHmmss'
    $rel = Join-Path $REL_DIR "release-$ts"
    New-Item -ItemType Directory -Force -Path $rel | Out-Null
    Copy-Item -Recurse -Force (Join-Path $runDir '*') $rel

    # Try to switch 'current' to point at the new release (symlink if possible; else copy)
    try {
      if (Test-Path $CUR_LINK) { Remove-Item $CUR_LINK -Force -Recurse }
      New-Item -ItemType SymbolicLink -Path $CUR_LINK -Target (Resolve-Path $rel) | Out-Null
    } catch {
      # Fallback: copy
      if (Test-Path $CUR_LINK) { Remove-Item $CUR_LINK -Force -Recurse }
      Copy-Item -Recurse -Force $rel $CUR_LINK
    }
    Write-Output ("Published: {0} -> {1}" -f $rel,$CUR_LINK)
  }

  'score_daily' {
    Ensure-ReleaseDirs
    if (-not (Test-Path $CUR_LINK)) {
      Write-Output 'No published model release yet; falling back to BEST config.'
      & $PY -m cli.run_wf best --mode score --results-csv "$CSV_DIR/papertrade_orders.csv"
      break
    }
    $ov = Get-ChildItem -Path $CUR_LINK -Filter 'override*.yaml' -ErrorAction SilentlyContinue | Select-Object -First 1
    $cfg = if ($ov) { $ov.FullName } else { $BEST_CFG }
    & $PY -m cli.run_wf best --mode score --config $cfg --results-csv "$CSV_DIR/papertrade_orders.csv"
  }

  'nightly_wf_accumulate' {
    Ensure-ReleaseDirs
    & $PY -m cli.run_wf backtest wf `
      --config $BEST_CFG `
      --set metrics.precision.top=0.08 `
      --set metrics.precision.smooth_span=3 `
      --set backtest.limits.turnover_limit=0.90 `
      --set gates.costs.min_days=40 `
      --results-csv "$CSV_DIR/daily_best.csv"
  }

  'strict_if_ready' {
    $ready = 0
    try {
      $j = Get-Content -Raw -Path $LATEST | ConvertFrom-Json
      $p = [int]($j.precision.n_days)
      $s = [int]($j.slippage.n_days)
      if (($p -ge 60) -and ($s -ge 60)) { $ready = 1 }
    } catch { $ready = 0 }

    if ($ready -eq 1) {
      & $PSCommandPath train_guarded_publish
    } else {
      Write-Output 'strict_if_ready: not enough sample yet; skipping.'
    }
  }
}


