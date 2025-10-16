from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd

RPT = Path("reports"); RPT.mkdir(exist_ok=True, parents=True)

def _maybe_import_shap():
    try:
        import shap  # type: ignore
        return shap
    except Exception:
        return None

def _load_features() -> pd.DataFrame:
    # Expect leakage-safe feature snapshot table at decision time:
    # ['date','symbol', <feature columns...>, 'prediction','confidence']
    # Adjust path to your actual feature store artifact:
    cand = [RPT/"features_at_signal.parquet", Path("data")/"features_at_signal.parquet"]
    for p in cand:
        if p.exists():
            return pd.read_parquet(p)
    raise FileNotFoundError("features_at_signal.parquet not found; export features at signal time.")

def _load_trades() -> pd.DataFrame:
    t = pd.read_parquet(RPT/"trades.parquet")
    t["exec_dt"] = pd.to_datetime(t["exec_dt"])
    t["date"]    = pd.to_datetime(t.get("date", t["exec_dt"]))
    return t

def _load_models(symbol: str):
    # Try CatBoost, then XGB, then LGB
    mdir = Path("models")
    paths = [
        mdir/f"{symbol}.cbm",    # CatBoost
        mdir/f"{symbol}.json",   # XGB
        mdir/f"{symbol}.txt",    # LGB
        mdir/"prod_model.cbm"
    ]
    for p in paths:
        if p.exists():
            return str(p)
    return None

def _explainer_for(model_path: str):
    import os
    ext = Path(model_path).suffix.lower()
    if ext == ".cbm":
        from catboost import CatBoostRegressor
        cb = CatBoostRegressor(); cb.load_model(model_path)
        shap = _maybe_import_shap()
        if shap is None:
            return ("perm", cb)  # fallback: permutation importance
        return ("shap_tree", (shap, cb))
    if ext == ".json":
        import xgboost as xgb
        xgbm = xgb.Booster(); xgbm.load_model(model_path)
        shap = _maybe_import_shap()
        if shap is None:
            return ("xgb_raw", xgbm)
        return ("shap_tree_xgb", (shap, xgbm))
    if ext == ".txt":
        import lightgbm as lgb
        lgbm = lgb.Booster(model_file=model_path)
        shap = _maybe_import_shap()
        if shap is None:
            return ("lgb_raw", lgbm)
        return ("shap_tree_lgb", (shap, lgbm))
    raise ValueError(f"Unsupported model: {model_path}")

def _compute_shap(kind, mdl, X: np.ndarray):
    if kind == "shap_tree":
        shap, cb = mdl
        expl = shap.TreeExplainer(cb)
        vals = expl.shap_values(X)
        base = getattr(expl, "expected_value", 0.0)
        return vals, base
    if kind == "shap_tree_xgb":
        shap, xgbm = mdl
        expl = shap.TreeExplainer(xgbm)
        vals = expl.shap_values(X)
        base = getattr(expl, "expected_value", 0.0)
        return vals, base
    if kind == "shap_tree_lgb":
        shap, lgbm = mdl
        expl = shap.TreeExplainer(lgbm)
        vals = expl.shap_values(X)
        base = getattr(expl, "expected_value", 0.0)
        return vals, base
    if kind in ("perm","xgb_raw","lgb_raw"):
        # Fallback: zero attributions; we'll still compute permutation importances later if needed
        return None, 0.0
    raise ValueError(kind)

def main():
    trades = _load_trades()
    feats  = _load_features()

    # Join features at decision time
    df = trades.merge(feats, on=["date","symbol"], how="left", suffixes=("","_f"))
    
    # Check if merge was successful
    if df.empty:
        raise RuntimeError("No data after merging trades and features. Check date/symbol alignment.")
    
    # Identify feature columns with proper type checking
    drop_cols = {"date","symbol","exec_dt","side","qty","price","fees","confidence","reason",
                 "prediction","prediction_f","confidence_f","regime"}
    
    # Filter for numeric columns only
    feat_cols = []
    for c in df.columns:
        if c not in drop_cols:
            try:
                # Check if column is numeric
                if pd.api.types.is_numeric_dtype(df[c]):
                    feat_cols.append(c)
                elif df[c].dtype in ['int64', 'float64', 'int32', 'float32']:
                    feat_cols.append(c)
            except Exception as e:
                print(f"Warning: Could not check dtype for column {c}: {e}")
                continue
    
    if not feat_cols:
        raise RuntimeError("No numeric feature columns found after join. Ensure features_at_signal.parquet contains your engineered features.")
    
    print(f"Found {len(feat_cols)} numeric feature columns: {feat_cols[:5]}...")

    out_rows = []
    shap_dir = RPT/"shap"; shap_dir.mkdir(exist_ok=True)
    for sym, d in df.groupby("symbol"):
        model_path = _load_models(sym)
        if not model_path: 
            continue
        kind, mdl = _explainer_for(model_path)
        X = d[feat_cols].fillna(0.0).values
        vals, base = _compute_shap(kind, mdl, X)
        # Aggregate by feature: winners vs losers if pnl is present, else by confidence top/bottom quartile
        agg = {}
        if "pnl" in d.columns:
            win_mask = d["pnl"] > 0
            lose_mask= ~win_mask
            if vals is not None:
                agg["shap_mean_win"]  = dict(zip(feat_cols, np.abs(vals[win_mask]).mean(axis=0) if win_mask.any() else np.zeros(len(feat_cols))))
                agg["shap_mean_lose"] = dict(zip(feat_cols, np.abs(vals[lose_mask]).mean(axis=0) if lose_mask.any() else np.zeros(len(feat_cols))))
        else:
            hi = d["confidence"] >= d["confidence"].quantile(0.75)
            lo = d["confidence"] <= d["confidence"].quantile(0.25)
            if vals is not None:
                agg["shap_mean_hi_conf"] = dict(zip(feat_cols, np.abs(vals[hi]).mean(axis=0) if hi.any() else np.zeros(len(feat_cols))))
                agg["shap_mean_lo_conf"] = dict(zip(feat_cols, np.abs(vals[lo]).mean(axis=0) if lo.any() else np.zeros(len(feat_cols))))
        out_rows.append({"symbol": sym, "model": model_path, "kind": kind, **agg})

    pd.DataFrame(out_rows).to_json(shap_dir/"summary.json", orient="records", indent=2)
    print("[OK] wrote SHAP summaries to reports/shap/summary.json")
if __name__ == "__main__":
    main()







