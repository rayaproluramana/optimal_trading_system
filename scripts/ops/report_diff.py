# scripts/ops/report_diff.py
import json
import sys
from pathlib import Path
from typing import Any, Dict, Union


def get_nested_value(data: Dict[str, Any], path: str, default: Any = None) -> Any:
    """
    Get nested value from dictionary using dot notation.

    Args:
        data: Dictionary to search
        path: Dot-separated path (e.g., "sections.technical.metrics.pass_rate")
        default: Default value if path not found

    Returns:
        Value at path or default
    """
    try:
        keys = path.split(".")
        current = data
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return default
        return current
    except Exception:
        return default


def format_value(value: Any) -> str:
    """Format value for display."""
    if value is None:
        return "None"
    elif isinstance(value, float):
        if abs(value) < 0.001:
            return f"{value:.6f}"
        elif abs(value) < 1:
            return f"{value:.4f}"
        else:
            return f"{value:.3f}"
    elif isinstance(value, bool):
        return str(value)
    else:
        return str(value)


def calculate_change(old_val: Any, new_val: Any) -> str:
    """Calculate and format the change between two values."""
    if old_val is None or new_val is None:
        return "N/A"

    try:
        old_num = float(old_val)
        new_num = float(new_val)

        if old_num == 0:
            if new_num == 0:
                return "0%"
            else:
                return "∞"

        change_pct = ((new_num - old_num) / abs(old_num)) * 100

        if abs(change_pct) < 0.1:
            return "~0%"
        elif change_pct > 0:
            return f"+{change_pct:.1f}%"
        else:
            return f"{change_pct:.1f}%"
    except (ValueError, TypeError):
        return "N/A"


def compare_reports(report_a_path: str, report_b_path: str) -> None:
    """
    Compare two reports and show key differences.

    Args:
        report_a_path: Path to first report
        report_b_path: Path to second report
    """
    try:
        with open(report_a_path, "r") as f:
            report_a = json.load(f)
    except Exception as e:
        print(f"Error loading report A ({report_a_path}): {e}")
        return

    try:
        with open(report_b_path, "r") as f:
            report_b = json.load(f)
    except Exception as e:
        print(f"Error loading report B ({report_b_path}): {e}")
        return

    # Key metrics to compare
    metrics_to_compare = [
        # PnL metrics
        ("pnl.net_ir", "Net IR"),
        ("pnl.gross_ir", "Gross IR"),
        ("pnl.net_cagr", "Net CAGR"),
        ("pnl.gross_cagr", "Gross CAGR"),
        ("pnl.max_drawdown", "Max Drawdown"),
        # Technical analysis metrics
        ("sections.technical.metrics.pass_rate", "TA Pass Rate"),
        ("sections.technical.ablation.delta_precision_mean", "TA Precision Delta"),
        ("sections.technical.ablation.avg_coverage_ta", "TA Coverage"),
        ("sections.technical.ablation.delta_precision_ci95", "TA Precision CI"),
        # Rolling metrics
        ("sections.technical.rolling_20d.delta_precision_mean", "Rolling 20d Delta"),
        ("sections.technical.rolling_20d.delta_precision_ci95", "Rolling 20d CI"),
        # Slippage metrics
        ("sections.slippage.metrics_recent.mean_abs_bps", "Recent Slippage Mean"),
        ("sections.slippage.metrics_recent.p99_abs_bps", "Recent Slippage P99"),
        ("sections.slippage.metrics_recent.outlier_share", "Slippage Outlier Share"),
        # Gates
        ("gates.technical.pass_rate_ok", "TA Pass Rate Gate"),
        ("gates.technical.uplift_recent_ok", "TA Uplift Gate"),
        ("gates.technical.coverage_ok", "TA Coverage Gate"),
        ("gates.technical.ablation_significant", "TA Ablation Gate"),
        ("gates.costs.slippage_data_sufficient", "Slippage Data Gate"),
        # Feature engagement
        ("meta.feature_summary.enabled_features", "Enabled Features"),
        ("meta.feature_summary.enabled_ratio", "Feature Ratio"),
    ]

    print("REPORT COMPARISON")
    print("=" * 80)
    print(f"Report A: {Path(report_a_path).name}")
    print(f"Report B: {Path(report_b_path).name}")
    print("=" * 80)

    print(f"{'Metric':<45} {'Report A':<15} {'Report B':<15} {'Change':<10}")
    print("-" * 80)

    for path, label in metrics_to_compare:
        val_a = get_nested_value(report_a, path)
        val_b = get_nested_value(report_b, path)

        if val_a is None and val_b is None:
            continue  # Skip if both are None

        formatted_a = format_value(val_a)
        formatted_b = format_value(val_b)
        change = calculate_change(val_a, val_b)

        print(f"{label:<45} {formatted_a:<15} {formatted_b:<15} {change:<10}")

    print("-" * 80)

    # Summary insights
    print("\nKEY INSIGHTS:")
    print("-" * 40)

    # TA Performance
    ta_delta_a = get_nested_value(report_a, "sections.technical.ablation.delta_precision_mean")
    ta_delta_b = get_nested_value(report_b, "sections.technical.ablation.delta_precision_mean")

    if ta_delta_a is not None and ta_delta_b is not None:
        if ta_delta_b > ta_delta_a:
            print("✅ TA precision delta improved")
        elif ta_delta_b < ta_delta_a:
            print("⚠️  TA precision delta declined")
        else:
            print("➖ TA precision delta unchanged")

    # Rolling uplift
    rolling_a = get_nested_value(report_a, "sections.technical.rolling_20d.delta_precision_mean")
    rolling_b = get_nested_value(report_b, "sections.technical.rolling_20d.delta_precision_mean")

    if rolling_a is not None and rolling_b is not None:
        if rolling_b > 0 and rolling_a <= 0:
            print("✅ Rolling uplift turned positive")
        elif rolling_b <= 0 and rolling_a > 0:
            print("⚠️  Rolling uplift turned negative")

    # Slippage
    slip_a = get_nested_value(report_a, "sections.slippage.metrics_recent.mean_abs_bps")
    slip_b = get_nested_value(report_b, "sections.slippage.metrics_recent.mean_abs_bps")

    if slip_a is not None and slip_b is not None:
        if slip_b < slip_a:
            print("✅ Slippage reduced")
        elif slip_b > slip_a:
            print("⚠️  Slippage increased")

    # Gates status
    gates_a = get_nested_value(report_a, "gates.technical", {})
    gates_b = get_nested_value(report_b, "gates.technical", {})

    if gates_a and gates_b:
        passed_a = sum(1 for v in gates_a.values() if v is True)
        passed_b = sum(1 for v in gates_b.values() if v is True)

        if passed_b > passed_a:
            print(f"✅ More TA gates passed ({passed_a} → {passed_b})")
        elif passed_b < passed_a:
            print(f"⚠️  Fewer TA gates passed ({passed_a} → {passed_b})")


def main():
    """Main function for command line usage."""
    if len(sys.argv) != 3:
        print("Usage: python report_diff.py <report_a.json> <report_b.json>")
        print(
            "Example: python report_diff.py outputs/latest/report.json outputs/backtest_20241201_120000/report.json"
        )
        sys.exit(1)

    report_a_path = sys.argv[1]
    report_b_path = sys.argv[2]

    if not Path(report_a_path).exists():
        print(f"Error: Report A not found: {report_a_path}")
        sys.exit(1)

    if not Path(report_b_path).exists():
        print(f"Error: Report B not found: {report_b_path}")
        sys.exit(1)

    compare_reports(report_a_path, report_b_path)


if __name__ == "__main__":
    main()

