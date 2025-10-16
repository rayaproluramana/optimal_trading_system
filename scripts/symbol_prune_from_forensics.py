from __future__ import annotations
import pandas as pd, yaml, pathlib as p

R = p.Path("reports")
cfg = p.Path("configs/blocked_symbols.yaml")
forensics_path = R/"forensics_per_symbol.csv"

def main():
    if not forensics_path.exists():
        raise SystemExit("forensics_per_symbol.csv not found; run trade_forensics first")
    df = pd.read_csv(forensics_path)
    worst = df.sort_values("net_pnl").head(5)["symbol"].astype(str).str.upper().tolist()
    # include canonical without suffix
    def canon(s):
        for suff in (".NS",".EQ",".BO",".NSE",".BSE"):
            if s.endswith(suff):
                return s[:-len(suff)]
        return s
    extend = sorted(set(worst + [canon(s) for s in worst]))
    data = {"blocked": extend}
    cfg.write_text(yaml.safe_dump(data, sort_keys=False))
    print("[OK] updated blocked_symbols.yaml with:", extend)
if __name__=="__main__":
    main()


















