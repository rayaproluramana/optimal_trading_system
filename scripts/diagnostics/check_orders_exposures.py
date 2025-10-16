#!/usr/bin/env python3
import argparse
import csv
import glob
import json
import os
from collections import defaultdict


def load_orders(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_symbol_sector_map(path: str) -> dict[str, str]:
    if not path:
        return {}
    out: dict[str, str] = {}
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        for row in r:
            sym = row.get("symbol") or row.get("Symbol")
            sec = row.get("sector") or row.get("Sector") or "unknown"
            if sym:
                out[str(sym).strip()] = str(sec).strip()
    return out


def find_latest_orders(dir_path: str) -> str | None:
    patt = os.path.join(dir_path, "*recommendations*.csv")
    files = glob.glob(patt)
    if not files:
        return None
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return files[0]


def summarize(orders: list[dict], sym2sect: dict[str, str]) -> dict:
    longs = [float(o.get("weight", 0.0)) for o in orders if (o.get("side") == "BUY")]
    shorts = [float(o.get("weight", 0.0)) for o in orders if (o.get("side") == "SELL")]
    long_gross = float(sum(longs))
    short_gross = float(sum(shorts))
    net = long_gross - short_gross
    n_long = len(longs)
    n_short = len(shorts)

    # Per-sector gross (optional if mapping provided)
    per_sector_long: dict[str, float] = defaultdict(float)
    per_sector_short: dict[str, float] = defaultdict(float)
    if sym2sect:
        for o in orders:
            sym = o.get("symbol", "").strip()
            sec = sym2sect.get(sym, "unknown")
            w = float(o.get("weight", 0.0))
            if o.get("side") == "BUY":
                per_sector_long[sec] += w
            elif o.get("side") == "SELL":
                per_sector_short[sec] += w

    return {
        "long_gross": long_gross,
        "short_gross": short_gross,
        "net": net,
        "n_long": n_long,
        "n_short": n_short,
        "per_sector_long": dict(per_sector_long) if per_sector_long else None,
        "per_sector_short": dict(per_sector_short) if per_sector_short else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--orders", help="orders CSV path; if omitted, pick latest under outputs/orders"
    )
    ap.add_argument(
        "--symbols", help="optional CSV with columns symbol,sector to compute sector exposures"
    )
    args = ap.parse_args()

    orders_path = args.orders or find_latest_orders(os.path.join("outputs", "orders"))
    if not orders_path or not os.path.exists(orders_path):
        print("MISSING: orders CSV not found")
        return 1

    orders = load_orders(orders_path)
    sym2sect = load_symbol_sector_map(args.symbols) if args.symbols else {}
    summ = summarize(orders, sym2sect)

    out = {
        "orders_path": orders_path,
        "summary": summ,
    }
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
