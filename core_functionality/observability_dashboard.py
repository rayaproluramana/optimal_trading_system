# 📊 Observability Dashboard Implementation

## Overview
Real-time monitoring dashboards for production trading system with key performance metrics.

## Core Dashboard Metrics

### 1. Direction Dashboard
```python
def create_direction_dashboard(
    weights_df: pd.DataFrame,
    returns_df: pd.DataFrame,
    lookback_days: int = 20
) -> Dict[str, Any]:
    """
    Create direction correlation dashboard
    
    Returns:
        Dict with correlation metrics and visualization data
    """
    import numpy as np
    
    # Calculate daily correlations
    correlations = []
    dates = []
    
    for i in range(1, min(len(weights_df.columns), lookback_days + 1)):
        date = weights_df.columns[-i]
        if date in returns_df.columns:
            w = weights_df[date].fillna(0.0)
            r = returns_df[date].reindex(w.index).fillna(0.0)
            
            if (w.abs().sum() > 0) and (r.notna().sum() >= 10):
                corr = np.corrcoef(w, r)[0, 1]
                if not np.isnan(corr):
                    correlations.append(corr)
                    dates.append(date)
    
    # Calculate statistics
    mean_corr = np.mean(correlations) if correlations else 0.0
    std_corr = np.std(correlations) if correlations else 0.0
    min_corr = np.min(correlations) if correlations else 0.0
    max_corr = np.max(correlations) if correlations else 0.0
    
    # Status determination
    if mean_corr >= 0.005:
        status = "GREEN"
    elif mean_corr >= 0.003:
        status = "YELLOW"
    elif mean_corr >= 0.001:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "mean_correlation": mean_corr,
        "std_correlation": std_corr,
        "min_correlation": min_corr,
        "max_correlation": max_corr,
        "correlations": correlations,
        "dates": dates,
        "threshold": 0.005,
        "lookback_days": len(correlations)
    }
```

### 2. Signal Quality Dashboard
```python
def create_signal_quality_dashboard(
    ic_history: pd.Series,
    lookback_days: int = 20
) -> Dict[str, Any]:
    """
    Create IC20 signal quality dashboard
    
    Returns:
        Dict with IC metrics and visualization data
    """
    import numpy as np
    
    # Get recent IC values
    recent_ic = ic_history.tail(lookback_days)
    
    # Calculate statistics
    mean_ic = recent_ic.mean()
    std_ic = recent_ic.std()
    min_ic = recent_ic.min()
    max_ic = recent_ic.max()
    
    # Calculate rolling statistics
    rolling_mean_ic = recent_ic.rolling(window=5).mean()
    rolling_std_ic = recent_ic.rolling(window=5).std()
    
    # Status determination
    if mean_ic >= 0.01:
        status = "GREEN"
    elif mean_ic >= 0.005:
        status = "YELLOW"
    elif mean_ic >= 0.0:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "mean_ic": mean_ic,
        "std_ic": std_ic,
        "min_ic": min_ic,
        "max_ic": max_ic,
        "current_ic": recent_ic.iloc[-1] if len(recent_ic) > 0 else 0.0,
        "rolling_mean_ic": rolling_mean_ic.tolist(),
        "rolling_std_ic": rolling_std_ic.tolist(),
        "ic_values": recent_ic.tolist(),
        "dates": recent_ic.index.tolist(),
        "threshold": 0.01,
        "lookback_days": len(recent_ic)
    }
```

### 3. Decile Performance Dashboard
```python
def create_decile_dashboard(
    returns_df: pd.DataFrame,
    signals_df: pd.DataFrame,
    lookback_days: int = 20
) -> Dict[str, Any]:
    """
    Create decile L-S spread dashboard
    
    Returns:
        Dict with decile performance metrics
    """
    import numpy as np
    
    # Calculate daily decile spreads
    decile_spreads = []
    dates = []
    
    for i in range(1, min(len(signals_df.columns), lookback_days + 1)):
        date = signals_df.columns[-i]
        if date in returns_df.columns:
            signals = signals_df[date].dropna()
            returns = returns_df[date].reindex(signals.index).dropna()
            
            if len(signals) >= 20 and len(returns) >= 20:
                # Create deciles
                deciles = pd.qcut(signals, q=10, labels=False, duplicates='drop')
                
                # Calculate decile returns
                decile_returns = []
                for decile in range(10):
                    decile_mask = deciles == decile
                    if decile_mask.sum() > 0:
                        decile_ret = returns[decile_mask].mean()
                        decile_returns.append(decile_ret)
                
                if len(decile_returns) >= 2:
                    # Calculate L-S spread (top - bottom decile)
                    ls_spread = decile_returns[-1] - decile_returns[0]
                    decile_spreads.append(ls_spread)
                    dates.append(date)
    
    # Calculate statistics
    mean_spread = np.mean(decile_spreads) if decile_spreads else 0.0
    std_spread = np.std(decile_spreads) if decile_spreads else 0.0
    
    # Status determination
    if mean_spread >= 0.01:
        status = "GREEN"
    elif mean_spread >= 0.005:
        status = "YELLOW"
    elif mean_spread >= 0.0:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "mean_spread": mean_spread,
        "std_spread": std_spread,
        "current_spread": decile_spreads[-1] if decile_spreads else 0.0,
        "decile_spreads": decile_spreads,
        "dates": dates,
        "threshold": 0.01,
        "lookback_days": len(decile_spreads)
    }
```

### 4. Exposure Dashboard
```python
def create_exposure_dashboard(
    weights_df: pd.DataFrame,
    beta_df: pd.DataFrame = None,
    lookback_days: int = 20
) -> Dict[str, Any]:
    """
    Create gross/net/beta exposure dashboard
    
    Returns:
        Dict with exposure metrics
    """
    import numpy as np
    
    # Get recent weights
    recent_weights = weights_df.tail(lookback_days)
    
    # Calculate daily exposures
    gross_exposures = []
    net_exposures = []
    beta_exposures = []
    dates = []
    
    for date in recent_weights.columns:
        weights = recent_weights[date].fillna(0.0)
        
        # Gross exposure
        gross_exp = weights.abs().sum()
        gross_exposures.append(gross_exp)
        
        # Net exposure
        net_exp = weights.sum()
        net_exposures.append(net_exp)
        
        # Beta exposure (if available)
        if beta_df is not None and date in beta_df.columns:
            beta = beta_df[date].reindex(weights.index).fillna(0.0)
            beta_exp = (weights * beta).sum()
            beta_exposures.append(beta_exp)
        else:
            beta_exposures.append(0.0)
        
        dates.append(date)
    
    # Calculate statistics
    mean_gross = np.mean(gross_exposures)
    mean_net = np.mean(net_exposures)
    mean_beta = np.mean(beta_exposures)
    
    # Status determination
    net_ok = abs(mean_net) <= 0.02
    beta_ok = abs(mean_beta) <= 0.02
    
    if net_ok and beta_ok:
        status = "GREEN"
    elif abs(mean_net) <= 0.025 and abs(mean_beta) <= 0.025:
        status = "YELLOW"
    elif abs(mean_net) <= 0.03 and abs(mean_beta) <= 0.03:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "mean_gross_exposure": mean_gross,
        "mean_net_exposure": mean_net,
        "mean_beta_exposure": mean_beta,
        "current_gross": gross_exposures[-1] if gross_exposures else 0.0,
        "current_net": net_exposures[-1] if net_exposures else 0.0,
        "current_beta": beta_exposures[-1] if beta_exposures else 0.0,
        "gross_exposures": gross_exposures,
        "net_exposures": net_exposures,
        "beta_exposures": beta_exposures,
        "dates": dates,
        "net_threshold": 0.02,
        "beta_threshold": 0.02,
        "lookback_days": len(dates)
    }
```

### 5. Breadth Dashboard
```python
def create_breadth_dashboard(
    weights_df: pd.DataFrame,
    lookback_days: int = 20
) -> Dict[str, Any]:
    """
    Create breadth and concentration dashboard
    
    Returns:
        Dict with breadth metrics
    """
    import numpy as np
    
    # Get recent weights
    recent_weights = weights_df.tail(lookback_days)
    
    # Calculate daily breadth metrics
    effective_breadths = []
    active_positions = []
    max_weights = []
    dates = []
    
    for date in recent_weights.columns:
        weights = recent_weights[date].fillna(0.0)
        
        # Effective breadth
        w_abs = weights.abs()
        gross_exp = w_abs.sum()
        
        if gross_exp > 0:
            eff_breadth = (w_abs ** 2).sum() / (gross_exp ** 2)
        else:
            eff_breadth = 0.0
        
        effective_breadths.append(eff_breadth)
        
        # Active positions
        active_pos = (w_abs > 1e-6).sum()
        active_positions.append(active_pos)
        
        # Maximum weight
        max_weight = w_abs.max()
        max_weights.append(max_weight)
        
        dates.append(date)
    
    # Calculate statistics
    mean_eff_breadth = np.mean(effective_breadths)
    mean_active_positions = np.mean(active_positions)
    mean_max_weight = np.mean(max_weights)
    
    # Status determination
    breadth_ok = mean_eff_breadth >= 3.5 or mean_active_positions >= 10
    
    if breadth_ok:
        status = "GREEN"
    elif mean_eff_breadth >= 3.0 and mean_active_positions >= 8:
        status = "YELLOW"
    elif mean_eff_breadth >= 2.5 and mean_active_positions >= 6:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "mean_effective_breadth": mean_eff_breadth,
        "mean_active_positions": mean_active_positions,
        "mean_max_weight": mean_max_weight,
        "current_effective_breadth": effective_breadths[-1] if effective_breadths else 0.0,
        "current_active_positions": active_positions[-1] if active_positions else 0,
        "current_max_weight": max_weights[-1] if max_weights else 0.0,
        "effective_breadths": effective_breadths,
        "active_positions": active_positions,
        "max_weights": max_weights,
        "dates": dates,
        "threshold_eff_breadth": 3.5,
        "threshold_active_positions": 10,
        "lookback_days": len(dates)
    }
```

### 6. Cost Dashboard
```python
def create_cost_dashboard(
    weights_df: pd.DataFrame,
    costs_config: Dict,
    lookback_days: int = 20
) -> Dict[str, Any]:
    """
    Create turnover and cost bias dashboard
    
    Returns:
        Dict with cost metrics
    """
    import numpy as np
    
    # Calculate daily turnover
    turnovers = []
    cost_biases = []
    dates = []
    
    for i in range(1, min(len(weights_df.columns), lookback_days + 1)):
        if i < len(weights_df.columns):
            w_today = weights_df.iloc[:, -i].fillna(0.0)
            w_yesterday = weights_df.iloc[:, -i-1].fillna(0.0)
            
            # Align indices
            common_idx = w_today.index.intersection(w_yesterday.index)
            w_today_aligned = w_today.loc[common_idx]
            w_yesterday_aligned = w_yesterday.loc[common_idx]
            
            # Calculate turnover
            turnover = (w_today_aligned - w_yesterday_aligned).abs().sum()
            turnovers.append(turnover)
            
            # Calculate cost bias
            cost_per_turnover = costs_config.get("per_trade_bps", 5) / 10000
            cost_bias = turnover * cost_per_turnover * 10000  # Convert to bps
            cost_biases.append(cost_bias)
            
            dates.append(weights_df.columns[-i])
    
    # Calculate statistics
    mean_turnover = np.mean(turnovers) * 100  # Convert to percentage
    mean_cost_bias = np.mean(cost_biases)
    
    # Status determination
    turnover_ok = 5.0 <= mean_turnover <= 15.0
    cost_bias_ok = mean_cost_bias < 0.5
    
    if turnover_ok and cost_bias_ok:
        status = "GREEN"
    elif 3.0 <= mean_turnover <= 18.0 and mean_cost_bias < 0.7:
        status = "YELLOW"
    elif 1.0 <= mean_turnover <= 20.0 and mean_cost_bias < 1.0:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "mean_turnover_pct": mean_turnover,
        "mean_cost_bias_bps": mean_cost_bias,
        "current_turnover_pct": turnovers[0] * 100 if turnovers else 0.0,
        "current_cost_bias_bps": cost_biases[0] if cost_biases else 0.0,
        "turnovers": [t * 100 for t in turnovers],  # Convert to percentage
        "cost_biases": cost_biases,
        "dates": dates,
        "turnover_threshold_min": 5.0,
        "turnover_threshold_max": 15.0,
        "cost_bias_threshold": 0.5,
        "lookback_days": len(dates)
    }
```

## Master Dashboard Controller
```python
def create_master_dashboard(
    weights_df: pd.DataFrame,
    returns_df: pd.DataFrame,
    signals_df: pd.DataFrame,
    ic_history: pd.Series,
    beta_df: pd.DataFrame = None,
    costs_config: Dict = None,
    lookback_days: int = 20
) -> Dict[str, Any]:
    """
    Create master dashboard with all metrics
    
    Returns:
        Dict with all dashboard data
    """
    if costs_config is None:
        costs_config = {"per_trade_bps": 5}
    
    # Create all dashboards
    dashboards = {
        "direction": create_direction_dashboard(weights_df, returns_df, lookback_days),
        "signal_quality": create_signal_quality_dashboard(ic_history, lookback_days),
        "decile_performance": create_decile_dashboard(returns_df, signals_df, lookback_days),
        "exposure": create_exposure_dashboard(weights_df, beta_df, lookback_days),
        "breadth": create_breadth_dashboard(weights_df, lookback_days),
        "costs": create_cost_dashboard(weights_df, costs_config, lookback_days)
    }
    
    # Calculate overall status
    dashboard_statuses = [dashboard["status"] for dashboard in dashboards.values()]
    
    if all(status == "GREEN" for status in dashboard_statuses):
        overall_status = "GREEN"
    elif any(status == "RED" for status in dashboard_statuses):
        overall_status = "RED"
    elif any(status == "ORANGE" for status in dashboard_statuses):
        overall_status = "ORANGE"
    else:
        overall_status = "YELLOW"
    
    # Count alerts
    alert_counts = {
        "green": dashboard_statuses.count("GREEN"),
        "yellow": dashboard_statuses.count("YELLOW"),
        "orange": dashboard_statuses.count("ORANGE"),
        "red": dashboard_statuses.count("RED")
    }
    
    return {
        "overall_status": overall_status,
        "alert_counts": alert_counts,
        "dashboards": dashboards,
        "timestamp": datetime.now().isoformat(),
        "lookback_days": lookback_days
    }
```

## Usage Example
```python
# Example usage in production monitoring
def daily_dashboard_update():
    """Update daily dashboard metrics"""
    
    # Load current data
    weights_df = load_current_weights()
    returns_df = load_current_returns()
    signals_df = load_current_signals()
    ic_history = load_ic_history()
    beta_df = load_current_betas()
    costs_config = load_costs_config()
    
    # Create master dashboard
    dashboard = create_master_dashboard(
        weights_df, returns_df, signals_df, ic_history,
        beta_df, costs_config
    )
    
    # Log dashboard status
    logger.info(f"Dashboard Status: {dashboard['overall_status']}")
    logger.info(f"Alert Counts: {dashboard['alert_counts']}")
    
    # Send to monitoring system
    send_to_monitoring_system(dashboard)
    
    return dashboard
```
