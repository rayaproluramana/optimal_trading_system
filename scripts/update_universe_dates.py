import sys, yaml
import json

meta_json = sys.stdin.read()
m = json.loads(meta_json)
start = m["min_date"]
end = m["max_date"]
calendar = m.get("calendar", "NSE")

cfg_path = "configs/universe.yaml"
with open(cfg_path) as f:
	cfg = yaml.safe_load(f)

cfg.setdefault("backtest", {})
cfg["backtest"]["start"] = start
cfg["backtest"]["end"] = end

cfg.setdefault("data", {})
cfg["data"]["calendar"] = calendar
cfg["data"]["dataset_id"] = "auto_materialized_parquet"

with open(cfg_path, "w") as f:
	yaml.dump(cfg, f, sort_keys=False)

print(f"Updated {cfg_path} to start={start}, end={end}, calendar={calendar}")

