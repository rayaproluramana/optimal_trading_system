#!/usr/bin/env python3
import argparse
import json
import os
import csv


def load_report(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default=os.path.join("models", "current", "report.json"))
    ap.add_argument("--date", required=True, help="YYYY-MM-DD")
    ap.add_argument("--top", type=int, default=50, help="fixed-K per side (abs score)")
    ap.add_argument("--out", default=os.path.join("outputs", "orders"))
    args = ap.parse_args()

    rep = load_report(args.report)
    sbd = (rep.get("trace", {}) or {}).get("scores_by_day", {}) or {}
    day_map = sbd.get(args.date) or {}
    if not day_map:
        raise SystemExit(f"No scores found in report for date={args.date}")

    # day_map is expected to be {symbol: score}
    items = [(sym, float(val)) for sym, val in day_map.items()]
    if not items:
        raise SystemExit("scores_by_day map is empty")

    # Rank by absolute score; select K per side
    items_sorted = sorted(items, key=lambda t: abs(t[1]), reverse=True)
    longs = [(s, v) for s, v in items_sorted if v > 0][: args.top]
    shorts = [(s, v) for s, v in items_sorted if v < 0][: args.top]

    # Build weights normalized by absolute value within each side (simple, PIT-safe)
    def to_side_rows(rows, side):
        denom = sum(abs(v) for _, v in rows) or 1.0
        out = []
        for rank, (sym, val) in enumerate(rows, 1):
            weight = abs(val) / denom
            out.append(
                {
                    "symbol": sym,
                    "score": f"{val:.6f}",
                    "rank": rank,
                    "side": side,
                    "weight": f"{weight:.6f}",
                    "date": args.date,
                    "reason": "score_recommendation",
                }
            )
        return out

    recs = to_side_rows(longs, "BUY") + to_side_rows(shorts, "SELL")
    os.makedirs(args.out, exist_ok=True)
    out_path = os.path.join(args.out, f"{args.date}_recommendations.csv")
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=["symbol", "score", "rank", "side", "weight", "date", "reason"]
        )
        w.writeheader()
        for row in recs:
            w.writerow(row)
    print(out_path)


if __name__ == "__main__":
    main()
