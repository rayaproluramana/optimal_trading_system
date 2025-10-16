from pathlib import Path
import json
p = Path("reports/sharpe_fixlist.json")
if not p.exists():
    raise SystemExit("Run sharpe_diagnostics first.")
data = json.loads(p.read_text())
print("=== Kill / Downweight (worst sharpe) ===")
for s in data["kill_or_downweight"]: print(" -", s)
print("\n=== Fee Hotspots ===")
for s in data["fee_hotspots"]: print(" -", s)
print("\n=== Double-Down Candidates ===")
for s in data["double_down_candidates"]: print(" -", s)


















