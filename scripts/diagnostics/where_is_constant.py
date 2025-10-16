#!/usr/bin/env python3
"""
Quick triage script to identify where constant predictions originate.
Usage: python scripts/diagnostics/where_is_constant.py <report.json>
"""

import json
import sys
import numpy as np
import pandas as pd


def uniq(x):
    return int(pd.Series(x).nunique())


def stats(series_like, label):
    s = pd.Series(series_like, dtype=float)
    print(
        f"[{label}] n={s.size} uniq={s.nunique()} std={s.std():.3e} null%={(~s.notna()).mean():.1%}"
    )


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/diagnostics/where_is_constant.py <report.json>")
        sys.exit(1)

    rep = json.loads(open(sys.argv[1]).read())

    trace = rep.get("trace", {})
    layers = {
        "y": trace.get("y_te", {}),
        "base_oof_preds": trace.get("base_oof_preds", {}),  # dict[name]->{date->value}
        "meta_oof": trace.get("meta_oof", {}),  # {date->value}
        "meta_final": trace.get("meta_final", {}),  # same index as returns
        "calibrated": trace.get("calibrated_scores", {}),  # after isotonic
        "weights": trace.get("weights", {}),  # daily weight per symbol? or day-level?
    }

    print("=== TRIAGE: Where are constant predictions? ===")
    print(f"Report keys: {list(rep.keys())}")
    print(f"Trace keys: {list(trace.keys())}")
    print()

    stats(trace.get("y_tr", {}), "y_tr")
    stats(trace.get("y_te", {}), "y_te")

    for k, v in (layers["base_oof_preds"] or {}).items():
        stats(v, f"base_oof:{k}")

    for k in ["meta_oof", "meta_final", "calibrated", "weights"]:
        if layers.get(k):
            stats(layers[k], k)

    print("\n=== DIAGNOSIS ===")
    print("First layer showing uniq=1 / std~0 is your culprit.")
    print("Common causes:")
    print("- y_tr constant: misaligned horizon; wrong column names")
    print("- base_oof constant: CV fold empty/too small; features constant after impute")
    print("- meta_oof constant: all base OOF columns constant")
    print("- calibrated constant: isotonic trained on ties / few points")


if __name__ == "__main__":
    main()
