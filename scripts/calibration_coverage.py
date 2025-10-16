from __future__ import annotations
import pandas as pd, json
from pathlib import Path
R = Path("reports")
t = pd.read_parquet(R/"trades.parquet") if (R/"trades.parquet").exists() else None
try:
    feats = pd.read_parquet(R/"features_at_signal.parquet")
except Exception:
    feats = None
caps = json.loads((R/"calibration_caps.json").read_text()) if (R/"calibration_caps.json").exists() else []
print("[calib] caps:", caps[:5], "… total:", len(caps))
if feats is not None:
    has = feats.dropna(subset=["er"]).shape[0]
    print(f"[calib] features rows: {len(feats):,} with ER: {has:,} ({has/ max(1,len(feats)):.1%})")
if t is not None:
    print(f"[exec] trades: {len(t):,}, columns: {list(t.columns)}")
    if "er" in t.columns:
        print(t["er"].describe())


















