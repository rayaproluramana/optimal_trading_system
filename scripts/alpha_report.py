# alpha_report.py
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.api as sm

ANN = 252  # set 250 if you prefer India trading days

def newey_west_lags(T: int) -> int:
    # Common rule-of-thumb for daily data
    return max(1, int(1.5 * (T ** (1/3))))

def capm_alpha(df: pd.DataFrame, ann=ANN):
    """
    df columns (required): date, ret_port, ret_bench
    optional: rf (risk-free, daily fraction). If absent, rf=0.
    All returns must be POST-COST.
    """
    rf = df["rf"] if "rf" in df.columns else 0.0
    y = df["ret_port"] - rf
    x = df["ret_bench"] - rf
    X = sm.add_constant(x.values)
    model = sm.OLS(y.values, X, missing="drop")
    lags = newey_west_lags(len(df))
    res = model.fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    alpha_daily = float(res.params[0])
    beta = float(res.params[1])
    alpha_t = float(res.tvalues[0])
    alpha_p = float(res.pvalues[0])
    # annualize
    alpha_ann = (1 + alpha_daily) ** ann - 1
    # tracking error & IR vs benchmark
    active = (df["ret_port"] - rf) - (df["ret_bench"] - rf)
    te_ann = float(active.std(ddof=1) * np.sqrt(ann))
    ir = float((alpha_ann) / te_ann) if te_ann > 0 else np.nan
    return {
        "alpha_daily": alpha_daily,
        "alpha_ann": alpha_ann,
        "alpha_t_NW": alpha_t,
        "alpha_p_NW": alpha_p,
        "beta": beta,
        "tracking_error_ann": te_ann,
        "information_ratio": ir,
        "nw_lags": lags
    }

def multifactor_alpha(df: pd.DataFrame, factor_cols: list[str], ann=ANN):
    """
    df must include: date, ret_port, rf; and factor_cols are already excess factors
      e.g., mkt_excess, smb, hml, mom (Carhart) or your custom factors.
    If you only have raw factors, subtract rf appropriately before calling.
    """
    rf = df["rf"] if "rf" in df.columns else 0.0
    y = (df["ret_port"] - rf).values
    X = sm.add_constant(df[factor_cols].values)
    model = sm.OLS(y, X, missing="drop")
    lags = newey_west_lags(len(df))
    res = model.fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    alpha_daily = float(res.params[0])
    alpha_t = float(res.tvalues[0])
    alpha_p = float(res.pvalues[0])
    alpha_ann = (1 + alpha_daily) ** ann - 1
    coefs = dict(zip(["const"] + factor_cols, res.params.tolist()))
    return {
        "alpha_daily": alpha_daily,
        "alpha_ann": alpha_ann,
        "alpha_t_NW": alpha_t,
        "alpha_p_NW": alpha_p,
        "coefficients": coefs,
        "nw_lags": lags
    }

def rolling_alpha(df: pd.DataFrame, window=60, ann=ANN):
    rf = df["rf"] if "rf" in df.columns else 0.0
    y = df["ret_port"] - rf
    x = df["ret_bench"] - rf
    out = []
    for i in range(window, len(df)+1):
        yi = y.iloc[i-window:i].values
        xi = x.iloc[i-window:i].values
        X = sm.add_constant(xi)
        res = sm.OLS(yi, X).fit()
        a = res.params[0]
        out.append(((1+a)**ann - 1))
    roll = pd.Series(out, index=df.index[window-1:], name="alpha_ann_rolling")
    return roll

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--returns_csv", required=True,
                    help="CSV with columns: date, ret_port, ret_bench [, rf]. Daily fractions, post-cost.")
    ap.add_argument("--factors_csv", default=None,
                    help="Optional CSV with columns: date, <factor cols> (excess factors).")
    ap.add_argument("--factor_cols", default=None,
                    help="Comma-separated factor column names present in factors_csv.")
    ap.add_argument("--ann", type=int, default=ANN)
    ap.add_argument("--outdir", default="outputs/alpha")
    args = ap.parse_args()

    Path(args.outdir).mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.returns_csv, parse_dates=["date"]).sort_values("date").reset_index(drop=True)

    capm = capm_alpha(df, ann=args.ann)
    roll = rolling_alpha(df, window=60, ann=args.ann)

    report = {"capm": capm}

    if args.factors_csv and args.factor_cols:
        fdf = pd.read_csv(args.factors_csv, parse_dates=["date"]).sort_values("date")
        dfm = df.merge(fdf, on="date", how="inner")
        fcols = [c.strip() for c in args.factor_cols.split(",")]
        mfa = multifactor_alpha(dfm, fcols, ann=args.ann)
        report["multifactor"] = mfa

    # write artifacts
    with open(Path(args.outdir, "alpha_report.json"), "w") as f:
        json.dump(report, f, indent=2)
    roll.to_csv(Path(args.outdir, "alpha_rolling.csv"))
    with open(Path(args.outdir, "ALPHA_REPORT.md"), "w") as f:
        f.write("# Alpha Report (post-cost)\n\n")
        f.write("## CAPM alpha\n")
        f.write(f"- Alpha (annualized): {report['capm']['alpha_ann']:.4%}\n")
        f.write(f"- Beta: {report['capm']['beta']:.3f}\n")
        f.write(f"- t (Newey-West): {report['capm']['alpha_t_NW']:.2f}  |  p: {report['capm']['alpha_p_NW']:.3f}\n")
        f.write(f"- Tracking Error (ann): {report['capm']['tracking_error_ann']:.2%}\n")
        f.write(f"- Information Ratio: {report['capm']['information_ratio']:.2f}\n")
        if "multifactor" in report:
            f.write("\n## Multi-factor alpha\n")
            f.write(f"- Alpha (annualized): {report['multifactor']['alpha_ann']:.4%}\n")
            f.write(f"- t (NW): {report['multifactor']['alpha_t_NW']:.2f}  |  p: {report['multifactor']['alpha_p_NW']:.3f}\n")
            f.write(f"- Coefficients: {report['multifactor']['coefficients']}\n")
        f.write("\n## Rolling alpha (60d)\n- See alpha_rolling.csv\n")

if __name__ == "__main__":
    main()
