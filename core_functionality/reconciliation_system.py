# 🔄 Reconciliation System Implementation

## Overview
End-of-day reconciliation system to verify fills vs target weights, realized costs vs model, and corporate actions sanity.

## Reconciliation Components

### 1. Position Reconciliation
```python
def reconcile_positions(
    target_weights: pd.Series,
    actual_fills: pd.DataFrame,
    tolerance: float = 0.001
) -> Dict[str, Any]:
    """
    Reconcile target weights vs actual fills
    
    Args:
        target_weights: Target portfolio weights
        actual_fills: DataFrame with columns ['symbol', 'quantity', 'price', 'side']
        tolerance: Acceptable deviation tolerance
    
    Returns:
        Dict with reconciliation results
    """
    import numpy as np
    
    # Calculate actual weights from fills
    actual_weights = pd.Series(0.0, index=target_weights.index)
    
    for _, fill in actual_fills.iterrows():
        symbol = fill['symbol']
        quantity = fill['quantity']
        price = fill['price']
        side = fill['side']
        
        if symbol in actual_weights.index:
            # Convert quantity to weight (assuming total capital = 1.0)
            notional = quantity * price
            weight = notional if side == 'BUY' else -notional
            actual_weights[symbol] += weight
    
    # Normalize to sum to 1.0
    total_weight = actual_weights.abs().sum()
    if total_weight > 0:
        actual_weights = actual_weights / total_weight
    
    # Calculate deviations
    deviations = actual_weights - target_weights
    abs_deviations = deviations.abs()
    
    # Check for breaches
    breaches = abs_deviations > tolerance
    breach_count = breaches.sum()
    max_deviation = abs_deviations.max()
    mean_deviation = abs_deviations.mean()
    
    # Status determination
    if breach_count == 0:
        status = "GREEN"
    elif breach_count <= 2 and max_deviation <= tolerance * 2:
        status = "YELLOW"
    elif breach_count <= 5 and max_deviation <= tolerance * 3:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "target_weights": target_weights.to_dict(),
        "actual_weights": actual_weights.to_dict(),
        "deviations": deviations.to_dict(),
        "breach_count": breach_count,
        "max_deviation": max_deviation,
        "mean_deviation": mean_deviation,
        "tolerance": tolerance,
        "breaches": breaches.to_dict()
    }
```

### 2. Cost Reconciliation
```python
def reconcile_costs(
    actual_fills: pd.DataFrame,
    expected_costs: Dict[str, float],
    tolerance: float = 0.0001
) -> Dict[str, Any]:
    """
    Reconcile realized costs vs expected model costs
    
    Args:
        actual_fills: DataFrame with columns ['symbol', 'quantity', 'price', 'side', 'cost']
        expected_costs: Dict with expected cost per symbol
        tolerance: Acceptable cost deviation tolerance
    
    Returns:
        Dict with cost reconciliation results
    """
    import numpy as np
    
    # Calculate realized costs
    realized_costs = {}
    total_realized_cost = 0.0
    total_expected_cost = 0.0
    
    for _, fill in actual_fills.iterrows():
        symbol = fill['symbol']
        cost = fill['cost']
        
        if symbol not in realized_costs:
            realized_costs[symbol] = 0.0
        
        realized_costs[symbol] += cost
        total_realized_cost += cost
        
        # Add expected cost
        if symbol in expected_costs:
            total_expected_cost += expected_costs[symbol]
    
    # Calculate cost deviations
    cost_deviations = {}
    for symbol in realized_costs:
        realized = realized_costs[symbol]
        expected = expected_costs.get(symbol, 0.0)
        deviation = realized - expected
        cost_deviations[symbol] = deviation
    
    # Calculate overall cost metrics
    total_deviation = total_realized_cost - total_expected_cost
    abs_total_deviation = abs(total_deviation)
    
    # Check for breaches
    breaches = {symbol: abs(dev) > tolerance for symbol, dev in cost_deviations.items()}
    breach_count = sum(breaches.values())
    
    # Status determination
    if breach_count == 0 and abs_total_deviation <= tolerance:
        status = "GREEN"
    elif breach_count <= 2 and abs_total_deviation <= tolerance * 2:
        status = "YELLOW"
    elif breach_count <= 5 and abs_total_deviation <= tolerance * 3:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "realized_costs": realized_costs,
        "expected_costs": expected_costs,
        "cost_deviations": cost_deviations,
        "total_realized_cost": total_realized_cost,
        "total_expected_cost": total_expected_cost,
        "total_deviation": total_deviation,
        "breach_count": breach_count,
        "tolerance": tolerance,
        "breaches": breaches
    }
```

### 3. Corporate Actions Reconciliation
```python
def reconcile_corporate_actions(
    positions_df: pd.DataFrame,
    corporate_actions: pd.DataFrame,
    tolerance: float = 0.001
) -> Dict[str, Any]:
    """
    Reconcile corporate actions (dividends, splits, mergers)
    
    Args:
        positions_df: DataFrame with current positions
        corporate_actions: DataFrame with corporate actions
        tolerance: Acceptable deviation tolerance
    
    Returns:
        Dict with corporate actions reconciliation results
    """
    import numpy as np
    
    # Check for expected corporate actions
    expected_actions = []
    unexpected_actions = []
    
    for _, action in corporate_actions.iterrows():
        symbol = action['symbol']
        action_type = action['action_type']
        expected_date = action['expected_date']
        actual_date = action['actual_date']
        
        # Check if position exists for this symbol
        if symbol in positions_df.index:
            expected_actions.append({
                'symbol': symbol,
                'action_type': action_type,
                'expected_date': expected_date,
                'actual_date': actual_date,
                'status': 'EXPECTED'
            })
        else:
            unexpected_actions.append({
                'symbol': symbol,
                'action_type': action_type,
                'expected_date': expected_date,
                'actual_date': actual_date,
                'status': 'UNEXPECTED'
            })
    
    # Check for missing corporate actions
    missing_actions = []
    for symbol in positions_df.index:
        # Check if there should be a corporate action for this symbol
        symbol_actions = corporate_actions[corporate_actions['symbol'] == symbol]
        if len(symbol_actions) == 0:
            # Check if this symbol typically has corporate actions
            # This would require historical data or external feed
            pass
    
    # Calculate reconciliation metrics
    total_expected = len(expected_actions)
    total_unexpected = len(unexpected_actions)
    total_missing = len(missing_actions)
    
    # Status determination
    if total_unexpected == 0 and total_missing == 0:
        status = "GREEN"
    elif total_unexpected <= 1 and total_missing <= 1:
        status = "YELLOW"
    elif total_unexpected <= 3 and total_missing <= 3:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "expected_actions": expected_actions,
        "unexpected_actions": unexpected_actions,
        "missing_actions": missing_actions,
        "total_expected": total_expected,
        "total_unexpected": total_unexpected,
        "total_missing": total_missing,
        "tolerance": tolerance
    }
```

### 4. Slippage Analysis
```python
def analyze_slippage(
    actual_fills: pd.DataFrame,
    expected_prices: pd.Series,
    tolerance: float = 0.001
) -> Dict[str, Any]:
    """
    Analyze slippage vs expected prices
    
    Args:
        actual_fills: DataFrame with columns ['symbol', 'quantity', 'price', 'side']
        expected_prices: Series with expected prices per symbol
        tolerance: Acceptable slippage tolerance
    
    Returns:
        Dict with slippage analysis results
    """
    import numpy as np
    
    # Calculate slippage for each fill
    slippages = []
    slippage_details = []
    
    for _, fill in actual_fills.iterrows():
        symbol = fill['symbol']
        actual_price = fill['price']
        side = fill['side']
        
        if symbol in expected_prices.index:
            expected_price = expected_prices[symbol]
            
            # Calculate slippage (positive = unfavorable)
            if side == 'BUY':
                slippage = (actual_price - expected_price) / expected_price
            else:  # SELL
                slippage = (expected_price - actual_price) / expected_price
            
            slippages.append(slippage)
            slippage_details.append({
                'symbol': symbol,
                'side': side,
                'expected_price': expected_price,
                'actual_price': actual_price,
                'slippage': slippage
            })
    
    # Calculate slippage statistics
    mean_slippage = np.mean(slippages) if slippages else 0.0
    std_slippage = np.std(slippages) if slippages else 0.0
    max_slippage = np.max(slippages) if slippages else 0.0
    min_slippage = np.min(slippages) if slippages else 0.0
    
    # Check for breaches
    breaches = [abs(slip) > tolerance for slip in slippages]
    breach_count = sum(breaches)
    
    # Status determination
    if breach_count == 0 and abs(mean_slippage) <= tolerance:
        status = "GREEN"
    elif breach_count <= 2 and abs(mean_slippage) <= tolerance * 2:
        status = "YELLOW"
    elif breach_count <= 5 and abs(mean_slippage) <= tolerance * 3:
        status = "ORANGE"
    else:
        status = "RED"
    
    return {
        "status": status,
        "mean_slippage": mean_slippage,
        "std_slippage": std_slippage,
        "max_slippage": max_slippage,
        "min_slippage": min_slippage,
        "slippage_details": slippage_details,
        "breach_count": breach_count,
        "tolerance": tolerance,
        "total_fills": len(slippages)
    }
```

## Master Reconciliation Controller
```python
def run_daily_reconciliation(
    target_weights: pd.Series,
    actual_fills: pd.DataFrame,
    expected_costs: Dict[str, float],
    expected_prices: pd.Series,
    positions_df: pd.DataFrame = None,
    corporate_actions: pd.DataFrame = None
) -> Dict[str, Any]:
    """
    Run complete daily reconciliation
    
    Returns:
        Dict with all reconciliation results
    """
    # Run all reconciliation checks
    reconciliations = {
        "positions": reconcile_positions(target_weights, actual_fills),
        "costs": reconcile_costs(actual_fills, expected_costs),
        "slippage": analyze_slippage(actual_fills, expected_prices)
    }
    
    # Add corporate actions if available
    if positions_df is not None and corporate_actions is not None:
        reconciliations["corporate_actions"] = reconcile_corporate_actions(
            positions_df, corporate_actions
        )
    
    # Calculate overall status
    reconciliation_statuses = [rec["status"] for rec in reconciliations.values()]
    
    if all(status == "GREEN" for status in reconciliation_statuses):
        overall_status = "GREEN"
    elif any(status == "RED" for status in reconciliation_statuses):
        overall_status = "RED"
    elif any(status == "ORANGE" for status in reconciliation_statuses):
        overall_status = "ORANGE"
    else:
        overall_status = "YELLOW"
    
    # Count issues
    issue_counts = {
        "green": reconciliation_statuses.count("GREEN"),
        "yellow": reconciliation_statuses.count("YELLOW"),
        "orange": reconciliation_statuses.count("ORANGE"),
        "red": reconciliation_statuses.count("RED")
    }
    
    return {
        "overall_status": overall_status,
        "issue_counts": issue_counts,
        "reconciliations": reconciliations,
        "timestamp": datetime.now().isoformat(),
        "summary": {
            "total_checks": len(reconciliations),
            "passed_checks": issue_counts["green"],
            "failed_checks": issue_counts["red"] + issue_counts["orange"]
        }
    }
```

## Usage Example
```python
# Example usage in production
def daily_reconciliation_process():
    """Run daily reconciliation process"""
    
    # Load daily data
    target_weights = load_target_weights()
    actual_fills = load_actual_fills()
    expected_costs = load_expected_costs()
    expected_prices = load_expected_prices()
    positions_df = load_current_positions()
    corporate_actions = load_corporate_actions()
    
    # Run reconciliation
    reconciliation_results = run_daily_reconciliation(
        target_weights, actual_fills, expected_costs, expected_prices,
        positions_df, corporate_actions
    )
    
    # Log results
    logger.info(f"Reconciliation Status: {reconciliation_results['overall_status']}")
    logger.info(f"Issue Counts: {reconciliation_results['issue_counts']}")
    
    # Send alerts if needed
    if reconciliation_results['overall_status'] in ['ORANGE', 'RED']:
        send_reconciliation_alert(reconciliation_results)
    
    # Store results for historical analysis
    store_reconciliation_results(reconciliation_results)
    
    return reconciliation_results

def store_reconciliation_results(reconciliation_results: Dict[str, Any]):
    """Store reconciliation results for historical analysis"""
    # Enhanced implementation for storing reconciliation results
    try:
        import json
        import os
        from datetime import datetime
        
        # Create logs directory if it doesn't exist
        os.makedirs("logs/reconciliation", exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"logs/reconciliation/reconciliation_{timestamp}.json"
        
        # Store results
        with open(filename, "w") as f:
            json.dump(reconciliation_results, f, indent=2, default=str)
        
        logger.info(f"Reconciliation results stored to {filename}")
        
        # Also store in daily summary file
        daily_file = f"logs/reconciliation/daily_summary_{datetime.now().strftime('%Y%m%d')}.json"
        
        # Load existing daily summary or create new
        daily_summary = {}
        if os.path.exists(daily_file):
            try:
                with open(daily_file, "r") as f:
                    daily_summary = json.load(f)
            except (json.JSONDecodeError, FileNotFoundError, PermissionError) as e:
                logger.warning(f"Failed to load daily summary from {daily_file}: {e}")
                daily_summary = {}
        
        # Add current results to daily summary
        if "reconciliations" not in daily_summary:
            daily_summary["reconciliations"] = []
        
        daily_summary["reconciliations"].append({
            "timestamp": reconciliation_results["timestamp"],
            "overall_status": reconciliation_results["overall_status"],
            "issue_counts": reconciliation_results["issue_counts"]
        })
        
        # Update daily summary
        daily_summary["last_updated"] = datetime.now().isoformat()
        daily_summary["total_reconciliations"] = len(daily_summary["reconciliations"])
        
        # Store daily summary
        with open(daily_file, "w") as f:
            json.dump(daily_summary, f, indent=2, default=str)
        
        logger.info(f"Daily reconciliation summary updated: {daily_file}")
        
    except Exception as e:
        logger.error(f"Failed to store reconciliation results: {e}")
        # Fallback: write to simple log file
        try:
            with open("logs/reconciliation_fallback.log", "a") as f:
                f.write(f"{datetime.now().isoformat()}: {reconciliation_results['overall_status']}\n")
        except (FileNotFoundError, PermissionError, OSError) as e:
            logger.error(f"Failed to write fallback log: {e}")
            pass
```
