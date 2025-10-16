#!/usr/bin/env python3
"""
Comprehensive pre-COVID vs post-COVID analysis with detailed insights.
"""

import pandas as pd
import numpy as np
from pathlib import Path
import json


def analyze_eras():
    """Analyze performance across different market eras."""
    print("=" * 80)
    print("PRE-COVID vs POST-COVID COMPREHENSIVE ANALYSIS")
    print("=" * 80)

    # Load the extended analysis results
    csv_path = Path("outputs/analytics/extended_analysis.csv")
    if not csv_path.exists():
        print("Extended analysis CSV not found. Please run the extended analysis first.")
        return

    df = pd.read_csv(csv_path)
    print(f"Loaded {len(df)} quarters of data")

    # Define eras
    eras = {
        "Pre-COVID": ["Q4_2019"],
        "COVID-Crash": ["Q1_2020"],  # March 2020 crash
        "COVID-Recovery": ["Q2_2020", "Q3_2020", "Q4_2020", "Q1_2021"],
        "Post-COVID-Bull": [
            "Q2_2021",
            "Q3_2021",
            "Q4_2021",
            "Q1_2022",
            "Q2_2022",
            "Q3_2022",
            "Q4_2022",
        ],
        "Post-COVID-Bear": ["Q1_2023", "Q2_2023", "Q3_2023", "Q4_2023"],
        "Recent": ["Q1_2024", "Q2_2024", "Q3_2024", "Q4_2024", "Q1_2025", "Q2_2025", "Q3_2025"],
    }

    print(f"\nERA DEFINITIONS:")
    for era, quarters in eras.items():
        print(f"  {era}: {', '.join(quarters)}")

    # Calculate era statistics
    era_stats = {}
    for era, quarters in eras.items():
        era_data = df[df["label"].isin(quarters)]
        if len(era_data) > 0:
            era_stats[era] = {
                "quarters": len(era_data),
                "avg_ic": era_data["ic"].mean(),
                "avg_ir": era_data["ir"].mean(),
                "avg_net": era_data["net"].mean(),
                "avg_dd": era_data["max_drawdown"].mean(),
                "max_ic": era_data["ic"].max(),
                "max_ir": era_data["ir"].max(),
                "min_ic": era_data["ic"].min(),
                "min_ir": era_data["ir"].min(),
                "pass_rate": (era_data["ic"] > 0.02).mean(),
                "positive_ir_rate": (era_data["ir"] > 0).mean(),
                "best_quarter": era_data.loc[era_data["ir"].idxmax(), "label"]
                if len(era_data) > 0
                else None,
                "worst_quarter": era_data.loc[era_data["ir"].idxmin(), "label"]
                if len(era_data) > 0
                else None,
            }

    # Print detailed era analysis
    print(f"\n" + "=" * 80)
    print("ERA PERFORMANCE ANALYSIS")
    print("=" * 80)

    for era, stats in era_stats.items():
        print(f"\n{era.upper()} ({stats['quarters']} quarters):")
        print(
            f"  Average IC: {stats['avg_ic']:.4f} (range: {stats['min_ic']:.4f} to {stats['max_ic']:.4f})"
        )
        print(
            f"  Average IR: {stats['avg_ir']:.3f} (range: {stats['min_ir']:.3f} to {stats['max_ir']:.3f})"
        )
        print(f"  Average Net PnL: {stats['avg_net']:.3f}")
        print(f"  Average Max DD: {stats['avg_dd']:.3f}")
        print(f"  Pass Rate (IC>0.02): {stats['pass_rate']:.1%}")
        print(f"  Positive IR Rate: {stats['positive_ir_rate']:.1%}")
        print(f"  Best Quarter: {stats['best_quarter']} (IR={stats['max_ir']:.3f})")
        print(f"  Worst Quarter: {stats['worst_quarter']} (IR={stats['min_ir']:.3f})")

    # Key insights
    print(f"\n" + "=" * 80)
    print("KEY INSIGHTS")
    print("=" * 80)

    # Find best and worst eras
    best_era = max(era_stats.keys(), key=lambda x: era_stats[x]["avg_ir"])
    worst_era = min(era_stats.keys(), key=lambda x: era_stats[x]["avg_ir"])

    print(f"BEST ERA: {best_era}")
    print(f"   IR: {era_stats[best_era]['avg_ir']:.3f}, IC: {era_stats[best_era]['avg_ic']:.4f}")
    print(f"   Pass Rate: {era_stats[best_era]['pass_rate']:.1%}")

    print(f"\nWORST ERA: {worst_era}")
    print(f"   IR: {era_stats[worst_era]['avg_ir']:.3f}, IC: {era_stats[worst_era]['avg_ic']:.4f}")
    print(f"   Pass Rate: {era_stats[worst_era]['pass_rate']:.1%}")

    # Pre-COVID vs Post-COVID comparison
    pre_covid_stats = era_stats.get("Pre-COVID", {})
    post_covid_stats = {}
    for era in ["COVID-Recovery", "Post-COVID-Bull", "Post-COVID-Bear", "Recent"]:
        if era in era_stats:
            post_covid_stats[era] = era_stats[era]

    if pre_covid_stats and post_covid_stats:
        print(f"\nPRE-COVID vs POST-COVID COMPARISON:")
        print(f"   Pre-COVID IR: {pre_covid_stats['avg_ir']:.3f}")

        # Calculate weighted average for post-COVID
        total_quarters = sum(stats["quarters"] for stats in post_covid_stats.values())
        weighted_ir = (
            sum(stats["avg_ir"] * stats["quarters"] for stats in post_covid_stats.values())
            / total_quarters
        )
        weighted_ic = (
            sum(stats["avg_ic"] * stats["quarters"] for stats in post_covid_stats.values())
            / total_quarters
        )

        print(f"   Post-COVID IR: {weighted_ir:.3f} (weighted average)")
        print(
            f"   Performance Change: {((weighted_ir - pre_covid_stats['avg_ir']) / abs(pre_covid_stats['avg_ir']) * 100):+.1f}%"
        )

    # Market regime analysis
    print(f"\nMARKET REGIME ANALYSIS:")
    bull_periods = ["Pre-COVID", "COVID-Recovery", "Post-COVID-Bull"]
    bear_periods = ["COVID-Crash", "Post-COVID-Bear", "Recent"]

    bull_stats = [era_stats[era] for era in bull_periods if era in era_stats]
    bear_stats = [era_stats[era] for era in bear_periods if era in era_stats]

    if bull_stats and bear_stats:
        bull_avg_ir = np.mean([s["avg_ir"] for s in bull_stats])
        bear_avg_ir = np.mean([s["avg_ir"] for s in bear_stats])

        print(f"   Bull Market Average IR: {bull_avg_ir:.3f}")
        print(f"   Bear Market Average IR: {bear_avg_ir:.3f}")
        print(
            f"   Bull vs Bear Performance: {((bull_avg_ir - bear_avg_ir) / abs(bear_avg_ir) * 100):+.1f}%"
        )

    # Performance degradation analysis
    print(f"\nPERFORMANCE DEGRADATION ANALYSIS:")
    early_periods = ["Pre-COVID", "COVID-Recovery", "Post-COVID-Bull"]
    late_periods = ["Post-COVID-Bear", "Recent"]

    early_stats = [era_stats[era] for era in early_periods if era in era_stats]
    late_stats = [era_stats[era] for era in late_periods if era in era_stats]

    if early_stats and late_stats:
        early_avg_ir = np.mean([s["avg_ir"] for s in early_stats])
        late_avg_ir = np.mean([s["avg_ir"] for s in late_stats])

        print(f"   Early Period Average IR: {early_avg_ir:.3f}")
        print(f"   Late Period Average IR: {late_avg_ir:.3f}")
        print(
            f"   Performance Degradation: {((late_avg_ir - early_avg_ir) / abs(early_avg_ir) * 100):+.1f}%"
        )

    # Top performing quarters
    print(f"\nTOP 5 PERFORMING QUARTERS:")
    top_quarters = df.nlargest(5, "ir")[["label", "ir", "ic", "net", "max_drawdown"]]
    for _, row in top_quarters.iterrows():
        print(
            f"   {row['label']}: IR={row['ir']:.3f}, IC={row['ic']:.4f}, Net={row['net']:.3f}, DD={row['max_drawdown']:.3f}"
        )

    # Bottom performing quarters
    print(f"\nBOTTOM 5 PERFORMING QUARTERS:")
    bottom_quarters = df.nsmallest(5, "ir")[["label", "ir", "ic", "net", "max_drawdown"]]
    for _, row in bottom_quarters.iterrows():
        print(
            f"   {row['label']}: IR={row['ir']:.3f}, IC={row['ic']:.4f}, Net={row['net']:.3f}, DD={row['max_drawdown']:.3f}"
        )

    # Save detailed analysis
    analysis_output = {
        "era_statistics": era_stats,
        "insights": {
            "best_era": best_era,
            "worst_era": worst_era,
            "pre_covid_ir": pre_covid_stats.get("avg_ir", 0),
            "post_covid_weighted_ir": weighted_ir if "weighted_ir" in locals() else 0,
            "bull_market_ir": bull_avg_ir if "bull_avg_ir" in locals() else 0,
            "bear_market_ir": bear_avg_ir if "bear_avg_ir" in locals() else 0,
            "early_period_ir": early_avg_ir if "early_avg_ir" in locals() else 0,
            "late_period_ir": late_avg_ir if "late_avg_ir" in locals() else 0,
        },
        "top_quarters": top_quarters.to_dict("records"),
        "bottom_quarters": bottom_quarters.to_dict("records"),
    }

    output_path = Path("outputs/analytics/era_analysis.json")
    with open(output_path, "w") as f:
        json.dump(analysis_output, f, indent=2, default=str)

    print(f"\nDetailed analysis saved to: {output_path}")

    return analysis_output


if __name__ == "__main__":
    analyze_eras()
