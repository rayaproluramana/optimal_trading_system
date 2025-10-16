from __future__ import annotations
from pathlib import Path
import pandas as pd
import numpy as np

RPT = Path("reports")

# Adjust to where you write per-trade realized returns; we'll infer from prices if missing.
RET_H = 1  # horizon in days for realized return proxy

def load_features_at_signal():
    df = pd.read_parquet(RPT/"features_at_signal.parquet").copy()
    df["date"] = pd.to_datetime(df["date"])
    return df

def load_prices():
    px = pd.read_parquet(RPT/"prices.parquet").copy()
    px["date"] = pd.to_datetime(px["date"])
    return px

def realized_return(df, px):
    # compute fwd RET_H return per (date,symbol)
    wide = px.pivot(index="date", columns="symbol", values="adj_close").sort_index()
    fwd = wide.shift(-RET_H) / wide - 1.0
    fwd = fwd.stack(dropna=False).rename("fwd_ret").reset_index()
    out = df.merge(fwd, on=["date","symbol"], how="left")
    return out

def main():
    feats = load_features_at_signal()
    px = load_prices()
    df = realized_return(feats, px)

    # Identify learner columns automatically
    exclude = {"date","symbol","confidence","prediction","pred_meta","exec_dt","pnl"}
    learners = [c for c in df.columns if c.startswith("pred_") and c not in exclude]
    if "pred_meta" in df.columns:
        learners.append("pred_meta")

    # Rank correlation & directional accuracy per learner
    rows = []
    for c in learners:
        sub = df[[c,"fwd_ret"]].dropna()
        if len(sub) < 50: continue
        ic = sub[c].corr(sub["fwd_ret"])  # information coefficient
        da = (np.sign(sub[c]) == (sub["fwd_ret"] > 0).astype(int).replace({0:-1})).mean()
        rows.append({"learner": c, "N": len(sub), "IC": ic, "DirAcc": da})

    out = pd.DataFrame(rows).sort_values("IC")
    out.to_csv(RPT/"per_learner_ic.csv", index=False)
    print("[OK] wrote per_learner_ic.csv — prune or down-weight bottom contributors; re-opt meta weights on OOS IC.")

if __name__ == "__main__":
    main()


















