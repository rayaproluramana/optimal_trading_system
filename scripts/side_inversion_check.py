from __future__ import annotations
import json, subprocess, pathlib as p

BASE_CFG = "configs/prod_backtest.yaml"
OUT = p.Path("reports/side_inversion"); OUT.mkdir(exist_ok=True, parents=True)

def run(overrides: dict, tag: str):
    # Create merged config file instead of using --overrides
    import yaml
    
    # Load base config
    with open(BASE_CFG, 'r') as f:
        base_config = yaml.safe_load(f)
    
    # Merge overrides into base config
    def merge_dict(base, override):
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                merge_dict(base[key], value)
            else:
                base[key] = value
        return base
    
    merged_config = merge_dict(base_config, overrides)
    
    # Write merged config
    tmp_config = OUT/f"config_{tag}.yaml"
    with open(tmp_config, 'w') as f:
        yaml.dump(merged_config, f, default_flow_style=False)
    
    subprocess.run(["python","src/batch_backtest_fixed.py","--config",str(tmp_config),"--model","models","--report",f"reports/side_inversion_{tag}.md"], check=True)
    return json.loads((p.Path("reports")/"KPIS.json").read_text())

def main():
    # control: no flip
    base = run({"execution":{}}, "control")
    # treatment: invert signals (assumes pipeline reads execution.flip_signals if present)
    treat= run({"execution":{"flip_signals": True}}, "flip")
    print("CONTROL:", {"Alpha_AR": base.get("alpha",{}).get("Alpha_AR"), "Sharpe": base.get("portfolio",{}).get("Sharpe")})
    print("FLIPPED:", {"Alpha_AR": treat.get("alpha",{}).get("Alpha_AR"), "Sharpe": treat.get("portfolio",{}).get("Sharpe")})
    (OUT/"compare.json").write_text(json.dumps({"control": base, "flipped": treat}, indent=2))
if __name__=="__main__":
    main()
