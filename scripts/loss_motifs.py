from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import numpy as np

RPT = Path("reports")

def main():
    trades = pd.read_parquet(RPT/"trades.parquet")
    trades["date"] = pd.to_datetime(trades.get("date", trades["exec_dt"]))
    losers = trades[trades.get("pnl", 0).astype(float) < 0].copy()
    if losers.empty:
        print("[INFO] no losers detected with pnl column; skipping")
        return
    losers["dow"] = losers["date"].dt.day_name()
    motifs = {
        "by_symbol": losers.groupby("symbol").size().sort_values(ascending=False).head(10).to_dict(),
        "by_dow": losers.groupby("dow").size().sort_values(ascending=False).to_dict(),
        "by_reason": losers.groupby("reason").size().sort_values(ascending=False).to_dict(),
        "by_conf_bucket": losers.assign(conf_bucket=pd.qcut(losers["confidence"], 5, labels=False, duplicates="drop")).groupby("conf_bucket").size().to_dict(),
    }
    (RPT/"loss_motifs.json").write_text(json.dumps(motifs, indent=2))
    print("[OK] wrote loss_motifs.json")
if __name__ == "__main__":
    main()


















