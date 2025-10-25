# core_functionality/config_validate.py
def validate_cfg(cfg: dict):
    """Validate trading system configuration with bounds checking."""
    def g(k, d=None):
        """Get nested config value using dot notation."""
        cur = cfg
        for p in k.split("."):
            if not isinstance(cur, dict) or p not in cur: 
                return d
            cur = cur[p]
        return cur

    # Selection mode validation
    sel = g("selection.mode", "dual_sided_topk")
    assert sel in {"dual_sided_topk","top_k","threshold"}, f"bad selection.mode={sel}"

    # Top-K validation
    topk = int(g("top_k_per_side", 5))
    assert topk >= 1, "top_k_per_side must be ≥1"

    # Min names per day validation
    mnpd = int(g("min_names_per_day", 3))
    assert mnpd >= 0, "min_names_per_day must be ≥0"

    # Filter floor validation
    floor = g("filter.floor","none")
    assert floor in {"none","q05","q10","q20","q30"}, f"bad filter.floor={floor}"

    # Alpha source validation
    src = g("alpha.source","ta_composite")
    assert src in {"ta_composite","final_signal","phase1_1_signal"}, f"bad alpha.source={src}"

    # Forward returns horizon validation
    h = int(g("returns.forward_h",1))
    assert h in {1,5,20}, f"forward_h must be 1/5/20, got {h}"
    
    # Returns source validation
    ret_src = g("returns.source", "from_prices")
    assert ret_src in {"from_prices", "from_parquet"}, f"bad returns.source={ret_src}"

    # Weight cap validation
    mw = float(g("max_weight_per_name",0.01))
    assert 0 < mw <= 0.1, "max_weight_per_name out of range"

    # Sector cap validation
    sc = float(g("sector_cap",0.20))
    assert 0 < sc <= 0.5, "sector_cap out of range"

    # Zero exposure validation
    allow_zero = g("allow_zero_exposure", False)
    assert isinstance(allow_zero, bool), "allow_zero_exposure must be boolean"
