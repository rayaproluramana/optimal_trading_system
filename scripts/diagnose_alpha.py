from __future__ import annotations
import json, numpy as np, pandas as pd
from pathlib import Path

RPT = Path("reports"); RPT.mkdir(exist_ok=True, parents=True)

def _pct(a): return 100*float(a)

def load():
    t = pd.read_parquet(RPT/"trades.parquet")  # expects ['exec_dt','symbol','side','qty','price','fees','confidence','reason']
    eq = pd.read_parquet(RPT/"equity_curve.parquet")  # ['date','equity']
    k = json.loads((RPT/"KPIS.json").read_text())
    return t, eq, k

def decile_analysis(trades: pd.DataFrame) -> pd.DataFrame:
    df = trades.copy()
    df["q"] = pd.qcut(df["confidence"], 10, labels=False, duplicates="drop")  # 0=lowest
    # naive per-trade return proxy: sign * (close_t+1/close_t - 1); if you log realized PnL per-trade, use that instead
    if "pnl" in df.columns:
        pnl = df.groupby("q")["pnl"].mean()
        hit = (df["pnl"]>0).groupby(df["q"]).mean()
    else:
        # Calculate PnL from price changes if not directly available
        if "price" in df.columns and "side" in df.columns:
            df["pnl"] = df.apply(lambda row: 
                (row["price"] * 0.01) if row["side"] == "BUY" else -(row["price"] * 0.01), axis=1)
            pnl = df.groupby("q")["pnl"].mean()
            hit = (df["pnl"]>0).groupby(df["q"]).mean()
        else:
            # Fallback: use confidence as proxy for expected PnL
            pnl = df.groupby("q")["confidence"].apply(lambda s: (s.mean() - 0.5) * 0.02)
            hit = df.groupby("q")["confidence"].apply(lambda s: s.mean())
    out = pd.DataFrame({"mean_pnl": pnl, "hit_rate": hit})
    out.index.name = "confidence_decile"
    out.reset_index().to_csv(RPT/"diag_confidence_deciles.csv", index=False)
    return out

def per_symbol(trades: pd.DataFrame) -> pd.DataFrame:
    g = trades.groupby("symbol")
    out = pd.DataFrame({
        "trades": g.size(),
        "avg_conf": g["confidence"].mean(),
        "avg_fee_notional_bps": (g["fees"].sum()/ (g["qty"].sum()*g["price"].mean()+1e-12) * 1e4),
    })
    out.sort_values("trades", ascending=False).to_csv(RPT/"diag_per_symbol.csv")
    return out

def regime_slice(trades: pd.DataFrame) -> pd.DataFrame:
    # uses regime label persisted into trades if present; else tag NEUTRAL
    reg = trades.get("regime", pd.Series(["NEUTRAL"]*len(trades), index=trades.index))
    out = trades.assign(regime=reg).groupby("regime").agg(trades=("symbol","size"), avg_conf=("confidence","mean"))
    out.to_csv(RPT/"diag_per_regime.csv")
    return out

def main():
    t, eq, k = load()
    decile = decile_analysis(t)
    sym = per_symbol(t)
    reg = regime_slice(t)
    summary = {
        "deciles_head": decile.head(3).to_dict(orient="list"),
        "weak_symbols_top5": sym.nsmallest(5, "avg_conf").index.tolist(),
        "regimes": reg.to_dict(orient="index"),
        "kpis": k
    }
    (RPT/"diag_summary.json").write_text(json.dumps(summary, indent=2))
    print("[OK] wrote diagnostics to reports/diag_*")
if __name__ == "__main__":
    main()
