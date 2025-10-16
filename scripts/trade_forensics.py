from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd

RPT = Path("reports"); RPT.mkdir(exist_ok=True, parents=True)

def _load_prices() -> pd.DataFrame:
    # Expect a long table: ['date','symbol','adj_close'] (daily)
    # If your repo stores elsewhere, adjust the path/load
    candidates = [
        RPT/"prices.parquet",
        Path("data")/"prices.parquet",
        Path("data")/"prices"/"prices.parquet",
    ]
    for p in candidates:
        if p.exists():
            df = pd.read_parquet(p)
            break
    else:
        raise FileNotFoundError("prices parquet not found; put long prices table as reports/prices.parquet")
    df["date"] = pd.to_datetime(df["date"])
    return df[["date","symbol","adj_close"]].sort_values(["symbol","date"])

def _load_trades() -> pd.DataFrame:
    t = pd.read_parquet(RPT/"trades.parquet")
    # expected: exec_dt, symbol, side, qty, price, fees, confidence, reason, (optional) regime
    t["exec_dt"] = pd.to_datetime(t["exec_dt"])
    
    # Use qty_conf if available (from confidence allocator), otherwise fall back to qty
    qty_col = "qty_conf" if "qty_conf" in t.columns else "qty"
    t["qty"] = t[qty_col].astype(float)
    t["signed_qty"] = np.where(t["side"].str.upper()=="BUY", t["qty"], -t["qty"])
    return t.sort_values(["symbol","exec_dt"]).reset_index(drop=True)

def _holdings_matrix(trades: pd.DataFrame, prices: pd.DataFrame) -> tuple[pd.DataFrame,pd.DataFrame]:
    # Build daily net position per symbol by forward-filling cumulative signed_qty from trades on their exec_dt
    all_days = prices["date"].sort_values().unique()
    syms = sorted(set(trades["symbol"]) & set(prices["symbol"]))
    # per-symbol cumulative position series
    pos_frames = []
    cash_frames = []
    for s in syms:
        pr = prices[prices["symbol"]==s][["date","adj_close"]].drop_duplicates("date").set_index("date").sort_index()
        tr = trades[trades["symbol"]==s].copy()
        if tr.empty:
            pr["pos"]=0.0; pr["cash_flow"]=0.0
            pos_frames.append(pr[["pos"]])
            cash_frames.append(pr[["cash_flow"]])
            continue
        tr = tr.groupby("exec_dt")["signed_qty"].sum().to_frame("dq").sort_index()
        ser = pd.Series(0.0, index=pd.Index(all_days, name="date"))
        ser.loc[tr.index] = tr["dq"].values
        ser = ser.cumsum()
        ser = ser.reindex(pr.index).ffill().fillna(0.0)
        pr["pos"] = ser.values
        # cash flow (trade cash including fees; positive for sells, negative for buys)
        trc = trades[trades["symbol"]==s].copy()
        trc["cf"] = np.where(trc["side"].str.upper()=="BUY",
                             -(trc["qty"]*trc["price"] + trc["fees"]),
                             +(trc["qty"]*trc["price"] - trc["fees"]))
        cf = trc.groupby("exec_dt")["cf"].sum()
        pr["cash_flow"] = cf.reindex(pr.index).fillna(0.0).values
        pos_frames.append(pr[["pos"]])
        cash_frames.append(pr[["cash_flow"]])
    POS = pd.concat(pos_frames, axis=1)
    POS.columns = syms
    CF  = pd.concat(cash_frames, axis=1)
    CF.columns = syms
    POS.index.name = "date"; CF.index.name="date"
    return POS, CF

def _daily_pnl(pos: pd.DataFrame, prices: pd.DataFrame) -> tuple[pd.DataFrame,pd.Series,pd.DataFrame]:
    # Align
    px = prices.pivot(index="date", columns="symbol", values="adj_close").reindex(pos.index).ffill()
    # MTM PnL per day: pos_{t-1} * (px_t - px_{t-1})
    ret = px.pct_change().fillna(0.0)
    pnl_sel = (pos.shift(1).fillna(0.0) * px.diff()).fillna(0.0)  # selection/price effect in currency
    gross_equity = (pos * px).sum(axis=1)
    return pnl_sel, gross_equity, ret

def _costs_from_trades(trades: pd.DataFrame) -> pd.DataFrame:
    # cost in currency by day × symbol
    c = trades.groupby(["exec_dt","symbol"])["fees"].sum().unstack(fill_value=0.0)
    c.index.name="date"
    return c

def _attach_regime(trades: pd.DataFrame) -> pd.DataFrame:
    # If regime column present, keep; else tag NEUTRAL
    if "regime" in trades.columns:
        return trades
    trades = trades.copy()
    trades["regime"] = "NEUTRAL"
    return trades

def main():
    trades = _attach_regime(_load_trades())
    prices = _load_prices()

    pos, cf = _holdings_matrix(trades, prices)
    pnl_sel, gross_equity, _ = _daily_pnl(pos, prices)
    costs = _costs_from_trades(trades).reindex(pnl_sel.index).fillna(0.0)

    pnl_total_by_day = pnl_sel.sum(axis=1) - costs.sum(axis=1)
    by_symbol = pd.DataFrame({
        "selection_pnl": pnl_sel.sum(),
        "total_fees": costs.sum(),
    }).fillna(0.0)
    by_symbol["net_pnl"] = by_symbol["selection_pnl"] - by_symbol["total_fees"]
    by_symbol.sort_values("net_pnl").to_csv(RPT/"forensics_per_symbol.csv")

    # Per-regime net PnL using trade timestamps
    reg = trades.groupby(["regime"])["fees"].sum().to_frame("fees")
    reg["trades"] = trades.groupby("regime").size()
    reg.to_csv(RPT/"forensics_per_regime.csv")

    # Join daily PnL back to trades' confidence deciles (approximate attribution)
    td = trades.copy()
    td["conf_decile"] = pd.qcut(td["confidence"], 10, labels=False, duplicates="drop")
    dec = td.groupby("conf_decile").agg(trades=("symbol","size"), avg_conf=("confidence","mean"))
    dec.to_csv(RPT/"forensics_conf_deciles_counts.csv")

    # Write daily & equity series
    pnl_daily = pnl_total_by_day.rename("pnl")
    eq = gross_equity  # gross_equity is already a Series
    pnl_daily.to_frame().to_parquet(RPT/"pnl_daily.parquet")
    eq.to_frame(name="gross_positions_value").to_parquet(RPT/"gross_positions_value.parquet")

    summary = {
        "worst_symbols_top10": by_symbol.nsmallest(10,"net_pnl").index.tolist(),
        "best_symbols_top10":  by_symbol.nlargest(10,"net_pnl").index.tolist(),
        "fees_total": float(costs.sum().sum()),
        "selection_pnl_total": float(pnl_sel.sum().sum()),
        "net_pnl_total": float((pnl_sel.sum().sum()) - (costs.sum().sum()))
    }
    (RPT/"forensics_summary.json").write_text(json.dumps(summary, indent=2))
    print("[OK] wrote forensics_* to reports/")
if __name__ == "__main__":
    main()
