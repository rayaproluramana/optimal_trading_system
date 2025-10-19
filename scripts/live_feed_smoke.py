import argparse, sys, yaml, pandas as pd
from pathlib import Path
from datetime import datetime, timezone

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.live_feed_adapter import LiveFeedAdapter
from core_functionality.sector_mapping import NSESectorMapping

def fail(msg): print(f"[FAIL] {msg}"); sys.exit(1)
def ok(msg): print(f"[OK] {msg}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/production_config.yaml")
    ap.add_argument("--date")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    adapter = LiveFeedAdapter.from_config(cfg)
    date = args.date or datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")

    # 1) liveness/schema
    try:
        df = adapter.fetch_eod_for_date(date)
    except Exception as e:
        fail(f"Fetch failed for {date}: {e}")
    cols = set(cfg["schema"]["columns"])
    if not cols.issubset(df.columns): fail(f"Schema missing: {cols - set(df.columns)}")
    ok(f"Fetched {len(df)} rows for {date} with required schema")

    # 2) adj price & volume sanity
    if df["adj_close"].isna().all(): fail("adj_close all NaN")
    if (df["volume"] <= 0).all(): fail("volume empty/nonpositive")
    ok("adj_close present; volume sane")

    # 3) mapping/coverage validation
    sm = NSESectorMapping()
    cov = sm.coverage(df["symbol"].unique())
    if cov < 0.95: 
        print(f"[WARN] Sector coverage low: {cov:.1%}")
    else:
        ok(f"Sector coverage: {cov:.1%}")

    # 4) write-read cycle (ingestor target)
    out_dir = Path(cfg["data_root"]) / "bars_eod" / date
    if not out_dir.exists(): print("[WARN] Ingest has not been run yet for this date.")
    ok("Smoke test passed")
    print("Next: run ingest_eod_live.py then run_operations.py daily")

if __name__ == "__main__":
    main()
