from __future__ import annotations
from pathlib import Path
import numpy as np, pandas as pd

RPT = Path("reports"); RPT.mkdir(exist_ok=True, parents=True)

def load_prices():
    px = pd.read_parquet(RPT/"prices.parquet")
    px["date"] = pd.to_datetime(px["date"])
    return px

def load_trades():
    t = pd.read_parquet(RPT/"trades.parquet").copy()
    t["exec_dt"] = pd.to_datetime(t["exec_dt"])
    t["date"] = pd.to_datetime(t.get("date", t["exec_dt"]))
    
    # Use qty_conf if available (from confidence allocator), otherwise fall back to qty
    qty_col = "qty_conf" if "qty_conf" in t.columns else "qty"
    t["signed_qty"] = np.where(t["side"].str.upper()=="BUY", t[qty_col], -t[qty_col]).astype(float)
    return t

def positions_from_trades(trades, px):
    all_days = px["date"].sort_values().unique()
    syms = sorted(set(trades["symbol"]) & set(px["symbol"]))
    pos_wide = []
    for s in syms:
        pr = px[px["symbol"]==s][["date","adj_close"]].drop_duplicates("date").set_index("date").sort_index()
        tr = trades[trades["symbol"]==s].groupby("exec_dt")["signed_qty"].sum().to_frame("dq").sort_index()
        ser = pd.Series(0.0, index=pd.Index(all_days, name="date"))
        ser.loc[tr.index] = tr["dq"].values
        pr["pos"] = ser.cumsum().reindex(pr.index).ffill().fillna(0.0)
        pos_wide.append(pr[["pos"]].rename(columns={"pos": s}))
    pos = pd.concat(pos_wide, axis=1).fillna(0.0)
    pos.index.name="date"
    return pos

def equity_from_positions(pos, px):
    prices = px.pivot(index="date", columns="symbol", values="adj_close").reindex(pos.index).ffill()
    eq = (pos * prices).sum(axis=1)
    return eq

def main():
    px = load_prices()
    trades = load_trades()
    trades["conf_decile"] = pd.qcut(trades["confidence"], 10, labels=False, duplicates="drop")

    curves = {}
    for d, td in trades.groupby("conf_decile"):
        pos = positions_from_trades(td, px)
        eq  = equity_from_positions(pos, px)
        # Normalize to 1.0 start for comparability
        eq_norm = (eq / eq.iloc[0]) if eq.iloc[0] != 0 else eq
        curves[int(d)] = eq_norm.rename(f"decile_{int(d)}")

    out = pd.concat(curves.values(), axis=1)
    out.to_parquet(RPT/"decile_equity_curves.parquet")
    stats = out.apply(lambda s: (s.iloc[-1]-1.0), axis=0).sort_values(ascending=False)
    stats.to_csv(RPT/"decile_equity_totret.csv")
    print("[OK] wrote decile curves + total returns. Check monotonicity: top deciles should outperform.")

if __name__ == "__main__":
    main()
