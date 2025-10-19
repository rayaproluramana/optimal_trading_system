import argparse, json
from pathlib import Path
from datetime import datetime, timedelta, timezone
import pandas as pd
import yaml

# Add project root to path
import sys
sys.path.append(str(Path(__file__).parent.parent))

from core_functionality.live_feed_adapter import LiveFeedAdapter
from core_functionality.sector_mapping import NSESectorMapping

def ensure_dir(p: Path): p.mkdir(parents=True, exist_ok=True)

def today_local(date_str=None, tz="Asia/Kolkata"):
    if date_str: return date_str
    # use current local date for naming
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config/production_config.yaml")
    ap.add_argument("--date", help="YYYY-MM-DD (trading date). Defaults to today (local).")
    ap.add_argument("--out-root", help="Override data_root from config.")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config, "r"))
    data_root = Path(args.out_root or cfg["data_root"])
    ensure_dir(data_root)

    adapter = LiveFeedAdapter.from_config(cfg)
    trade_date = today_local(args.date, tz=adapter.cfg.tz)

    # 1) Pull today
    df_today = adapter.fetch_eod_for_date(trade_date)

    # 2) Backfill window if store is empty/new symbols need history
    backfill_days = int(cfg["ingest"]["backfill_days"])
    start_backfill = (pd.Timestamp(trade_date) - pd.tseries.offsets.BDay(backfill_days)).date().isoformat()

    # Your pipeline likely already has historical store; if not, you can append logic here
    # For csv_drop, assume you've backfilled; we only write today's parquet slice.

    # 3) Sanity checks
    required = cfg["schema"]["columns"]
    assert set(required).issubset(df_today.columns), "Schema mismatch"
    assert df_today["adj_close"].notna().any(), "adj_close empty"
    assert (df_today[["open","high","low","close","adj_close","volume"]] >= 0).all().all(), "Negative prices/volume"
    # Sector coverage validation
    sm = NSESectorMapping()
    coverage = sm.coverage(df_today["symbol"].unique())
    print(f"Sector coverage: {coverage:.1%}")
    if coverage < 0.95:
        print(f"WARNING: Low sector coverage ({coverage:.1%}) - some symbols may not be mapped")

    # 4) Persist: partitioned by date
    out_dir = data_root / "bars_eod" / trade_date
    ensure_dir(out_dir)
    out_path = out_dir / f"bars_{trade_date}.parquet"
    df_today.to_parquet(out_path, index=False)

    # 5) Fingerprint
    fp = {
        "config_hash": cfg.get("fingerprint", {}).get("config_tag",""),
        "datasource_id": cfg["datasource"]["id"],
        "prices_basis": cfg.get("prices_basis","adjusted"),
        "trade_date": trade_date,
        "rows": int(len(df_today)),
        "symbols": int(df_today["symbol"].nunique()),
        "schema_ok": True,
        "adj_close_present": True,
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "signal_version": cfg["fingerprint"]["signal_version"],
    }
    (out_dir / "data_fingerprint.json").write_text(json.dumps(fp, indent=2))
    print(f"[OK] Ingested {len(df_today)} rows for {trade_date} -> {out_path}")

if __name__ == "__main__":
    main()
