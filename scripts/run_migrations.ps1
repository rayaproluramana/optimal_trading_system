# Database migration runner (PowerShell)
# File: scripts/run_migrations.ps1

param(
  [string]$DB = $env:DB,
  [string]$USER = $env:USER,
  [string]$PASS = $env:PASS
)
if (-not $DB)   { $DB   = "trading" }
if (-not $USER) { $USER = "root" }
if (-not $PASS) { $PASS = "root" }

Write-Host "Running database migrations..." -ForegroundColor Cyan

try {
    & mysql -u $USER -p$PASS -D $DB < migrations/001_add_horizon_ts_cols.sql
    & mysql -u $USER -p$PASS -D $DB < migrations/002_repair_backfill.sql
    & mysql -u $USER -p$PASS -D $DB < migrations/003_view_kpi_rolling_30d.sql

    & mysql -u $USER -p$PASS -D $DB -e "DESCRIBE decisions;"
    & mysql -u $USER -p$PASS -D $DB -e "DESCRIBE trades;"
    & mysql -u $USER -p$PASS -D $DB -e "DESCRIBE daily_pnl;"
    & mysql -u $USER -p$PASS -D $DB -e "DESCRIBE eval_results;"
    & mysql -u $USER -p$PASS -D $DB -e "SHOW FULL TABLES LIKE 'vw_kpi_rolling_30d';"
    Write-Host "[migrations] OK" -ForegroundColor Green

} catch {
    Write-Host "Migration failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
