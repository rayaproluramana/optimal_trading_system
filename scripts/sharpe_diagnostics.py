from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd

RPT = Path("reports"); RPT.mkdir(parents=True, exist_ok=True)

# ----------------- Helpers -----------------
def _read_prices() -> pd.DataFrame:
    """
    Expect a long daily table: ['date','symbol','adj_close'].
    Fallbacks try common locations.
    """
    cands = [
        RPT/"prices.parquet",
        Path("data")/"prices.parquet",
        Path("data")/"prices"/"prices.parquet",
    ]
    for p in cands:
        if p.exists():
            df = pd.read_parquet(p)
            break
    else:
        raise FileNotFoundError("prices.parquet not found (looked in reports/, data/, data/prices/)")
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df[["date","symbol","adj_close"]].dropna().sort_values(["symbol","date"])
    return df

def _read_trades() -> pd.DataFrame:
    """
    Expect: exec_dt, symbol, side, qty or qty_conf (confidence-sized), price, fees, confidence, reason, (optional) regime, pnl
    """
    t = pd.read_parquet(RPT/"trades.parquet")
    t = t.copy()
    t["exec_dt"] = pd.to_datetime(t["exec_dt"])
    t["date"]    = pd.to_datetime(t.get("date", t["exec_dt"]))
    # Use confidence-allocated qty if present, else qty
    if "qty_conf" in t.columns:
        t["qty_eff"] = t["qty_conf"].astype(float)
    else:
        t["qty_eff"] = t["qty"].astype(float)
    t["signed_qty"] = np.where(t["side"].str.upper()=="BUY", t["qty_eff"], -t["qty_eff"])
    # Regime default
    if "regime" not in t.columns:
        t["regime"] = "NEUTRAL"
    # Confidence deciles
    try:
        t["conf_decile"] = pd.qcut(t["confidence"], 10, labels=False, duplicates="drop")
    except Exception:
        t["conf_decile"] = -1
    return t.sort_values(["symbol","exec_dt"]).reset_index(drop=True)

def _positions_and_costs(trades: pd.DataFrame, prices: pd.DataFrame):
    # Pivot prices to wide
    px_w = prices.pivot(index="date", columns="symbol", values="adj_close").sort_index()
    # Build per-symbol daily position by accumulating signed_qty on exec_dt, forward-filled
    syms = sorted(set(trades["symbol"]) & set(px_w.columns))
    pos_w = pd.DataFrame(index=px_w.index, columns=syms, data=0.0)
    cost_w = pd.DataFrame(index=px_w.index, columns=syms, data=0.0)
    for s in syms:
        tr = trades[trades["symbol"]==s]
        if tr.empty: 
            continue
        dq = tr.groupby("exec_dt")["signed_qty"].sum()
        pos_w.loc[dq.index, s] = dq.values
        pos_w[s] = pos_w[s].cumsum().ffill().fillna(0.0)
        fees = tr.groupby("exec_dt")["fees"].sum()
        cost_w.loc[fees.index, s] = fees.values
    cost_w = cost_w.fillna(0.0)
    return px_w, pos_w, cost_w

def _daily_pnl(px_w: pd.DataFrame, pos_w: pd.DataFrame, cost_w: pd.DataFrame):
    # MTM in currency (use yesterday's position × price change)
    dpx = px_w.diff().fillna(0.0)
    mtm = (pos_w.shift(1).fillna(0.0) * dpx).fillna(0.0)
    # Costs (sum per day)
    costs_daily = cost_w.sum(axis=1)
    pnl_daily = mtm.sum(axis=1) - costs_daily
    # Portfolio daily return using an implicit 1mm capital unless equity available
    # If you have equity_curve.parquet with 'equity' column, prefer that to compute realized returns.
    equity_p = RPT / "equity_curve.parquet"
    if equity_p.exists():
        eq = pd.read_parquet(equity_p)
        # Expect either ['date','equity'] or index as date
        if "date" in eq.columns:
            eq = eq.set_index(pd.to_datetime(eq["date"]))["equity"].sort_index()
        else:
            eq = eq.squeeze()
            eq.index = pd.to_datetime(eq.index)
        eq = eq.reindex(pnl_daily.index).ffill()
        rets = eq.pct_change().fillna(0.0)
    else:
        capital = 1_000_000.0
        rets = (pnl_daily / capital).fillna(0.0)
    return pnl_daily, rets, costs_daily, mtm

def sharpe_annualized(daily_ret: pd.Series, trading_days: int = 252) -> float:
    mu = daily_ret.mean()
    sd = daily_ret.std(ddof=0)
    if sd == 0.0:
        return 0.0
    return (mu / sd) * np.sqrt(trading_days)

def max_drawdown_from_returns(daily_ret: pd.Series) -> float:
    # returns in decimal; result in [-1,0]
    eq = (1.0 + daily_ret).cumprod()
    peak = eq.cummax()
    dd = (eq / peak) - 1.0
    return float(dd.min())

# ----------------- Main diagnostics -----------------
def main():
    prices = _read_prices()
    trades = _read_trades()
    px_w, pos_w, cost_w = _positions_and_costs(trades, prices)
    pnl_daily, port_rets, costs_daily, mtm = _daily_pnl(px_w, pos_w, cost_w)

    # ---------- Portfolio headline ----------
    headline = {
        "Sharpe_portfolio": sharpe_annualized(port_rets),
        "MaxDD_portfolio": max_drawdown_from_returns(port_rets),
        "TotalFees": float(costs_daily.sum()),
        "Turnover_proxy": float(pos_w.diff().abs().sum(axis=1).sum()),
        "Days": int(port_rets.shape[0]),
    }
    (RPT/"sharpe_headline.json").write_text(json.dumps(headline, indent=2))

    # ---------- Per-symbol diagnostics ----------
    sym_stats = []
    for s in pos_w.columns:
        # Symbol daily return contribution (currency to return via capital proxy)
        dret_s = (mtm[s] / 1_000_000.0).fillna(0.0)
        fees_s = cost_w[s].fillna(0.0)
        stat = {
            "symbol": s,
            "sharpe": sharpe_annualized(dret_s),
            "maxdd": max_drawdown_from_returns(dret_s),
            "pnl": float(mtm[s].sum() - fees_s.sum()),
            "fees": float(fees_s.sum()),
            "selection_pnl": float(mtm[s].sum()),
            "trades": int((trades["symbol"]==s).sum()),
        }
        sym_stats.append(stat)
    df_sym = pd.DataFrame(sym_stats).sort_values("sharpe", ascending=False)
    df_sym.to_csv(RPT/"sharpe_per_symbol.csv", index=False)

    # ---------- Per-regime diagnostics (using trade timestamps) ----------
    if "regime" in trades.columns:
        reg_rows = []
        for reg, tsub in trades.groupby("regime"):
            days = pd.date_range(tsub["exec_dt"].min().normalize(),
                                 tsub["exec_dt"].max().normalize(), freq="D")
            # Approx: use portfolio returns filtered to this window (coarse but indicative)
            sub_ret = port_rets.reindex(days).dropna()
            reg_rows.append({
                "regime": reg,
                "trades": int(tsub.shape[0]),
                "sharpe": sharpe_annualized(sub_ret) if not sub_ret.empty else 0.0,
                "maxdd": max_drawdown_from_returns(sub_ret) if not sub_ret.empty else 0.0,
            })
        pd.DataFrame(reg_rows).to_csv(RPT/"sharpe_per_regime.csv", index=False)

    # ---------- Per-confidence-decile diagnostics ----------
    if "conf_decile" in trades.columns and trades["conf_decile"].nunique() > 1:
        dec_rows = []
        for dec, tsub in trades.groupby("conf_decile"):
            # Use date buckets around trade activity
            days = pd.date_range(tsub["exec_dt"].min().normalize(),
                                 tsub["exec_dt"].max().normalize(), freq="D")
            sub_ret = port_rets.reindex(days).dropna()
            dec_rows.append({
                "conf_decile": int(dec),
                "trades": int(tsub.shape[0]),
                "avg_conf": float(tsub["confidence"].mean()),
                "sharpe": sharpe_annualized(sub_ret) if not sub_ret.empty else 0.0,
                "maxdd": max_drawdown_from_returns(sub_ret) if not sub_ret.empty else 0.0,
            })
        pd.DataFrame(dec_rows).sort_values("conf_decile").to_csv(RPT/"sharpe_per_decile.csv", index=False)

    # ---------- Actionable "fix list" (top drags & fee hotspots) ----------
    worst_by_sharpe = df_sym.nsmallest(10, "sharpe")["symbol"].tolist()
    fee_heavy = df_sym.nlargest(10, "fees")["symbol"].tolist()
    best_by_pnl = df_sym.nlargest(10, "pnl")["symbol"].tolist()
    fix = {
        "kill_or_downweight": worst_by_sharpe,   # consider blocklist or higher threshold
        "fee_hotspots": fee_heavy,               # raise min_notional or tighten max_pct_adv
        "double_down_candidates": best_by_pnl,   # raise cap in RISK_ON, consider higher size
    }
    (RPT/"sharpe_fixlist.json").write_text(json.dumps(fix, indent=2))

    # ---------- Human-readable report ----------
    md = []
    md.append("# Sharpe Diagnostics\n")
    md.append("## Headline\n")
    md.append("```json\n"+json.dumps(headline, indent=2)+"\n```\n")
    md.append("## Per Symbol (top 15 by Sharpe)\n")
    md.append(df_sym.head(15).to_string(index=False))
    md.append("\n\n## Per Symbol (bottom 15 by Sharpe)\n")
    md.append(df_sym.tail(15).to_string(index=False))
    if (RPT/"sharpe_per_regime.csv").exists():
        md.append("\n\n## Per Regime\n")
        md.append(pd.read_csv(RPT/"sharpe_per_regime.csv").to_string(index=False))
    if (RPT/"sharpe_per_decile.csv").exists():
        md.append("\n\n## Per Confidence Decile\n")
        md.append(pd.read_csv(RPT/"sharpe_per_decile.csv").to_string(index=False))
    md.append("\n\n## Actionable Fix List\n")
    md.append("```json\n"+json.dumps(fix, indent=2)+"\n```\n")
    (RPT/"sharpe_report.md").write_text("\n".join(md))
    print("[OK] Wrote:")
    print(" - reports/sharpe_headline.json")
    print(" - reports/sharpe_per_symbol.csv")
    print(" - reports/sharpe_per_regime.csv (if regime present)")
    print(" - reports/sharpe_per_decile.csv (if deciles present)")
    print(" - reports/sharpe_fixlist.json")
    print(" - reports/sharpe_report.md")
if __name__ == "__main__":
    main()
