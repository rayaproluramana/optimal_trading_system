from __future__ import annotations
import json
from pathlib import Path
import pandas as pd

def main():
    audit = json.loads(Path("../reports/execution_audit.json").read_text())
    print("Totals:", audit.get("totals"))
    print("By reason (top 10):")
    for k, v in sorted(audit.get("by_reason", {}).items(), key=lambda x: -x[1])[:10]:
        print(f"{k}: {v}")
    # Show 20 dropped examples with full detail
    drops = Path("reports").glob("drops_*.parquet")
    sample = next(iter(drops), None)
    if sample:
        df = pd.read_parquet(sample)
        print(df.head(20))

if __name__ == "__main__":
    main()


















