#!/usr/bin/env python3
"""
Snapshot Diff Button for Dashboard

Compares today's v_kpis_overview snapshot vs last Friday.
"""

import json
import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime, timedelta


class SnapshotDiff:
    """Generates snapshot diffs for dashboard."""
    
    def __init__(self, db_path: str = "analytics/db/analytics.duckdb"):
        self.db_path = db_path
        self.outputs_dir = Path("outputs")
        self.snapshots_dir = self.outputs_dir / "snapshots"
        
    def get_last_friday(self) -> datetime:
        """Get the date of last Friday."""
        today = datetime.now()
        days_since_friday = (today.weekday() + 3) % 7  # Friday is 4, so +3
        if days_since_friday == 0:  # Today is Friday
            days_since_friday = 7
        last_friday = today - timedelta(days=days_since_friday)
        return last_friday
    
    def get_snapshot(self, date: datetime) -> pd.DataFrame:
        """Get snapshot for a specific date."""
        try:
            con = duckdb.connect(self.db_path)
            
            # Get snapshot data
            query = """
                SELECT *
                FROM v_kpis_overview
                WHERE date = ?
                ORDER BY date DESC
            """
            
            df = con.execute(query, [date.date()]).df()
            return df
            
        except Exception as e:
            print(f"Error getting snapshot for {date}: {e}")
            return pd.DataFrame()
    
    def compare_snapshots(self, today_df: pd.DataFrame, friday_df: pd.DataFrame) -> dict:
        """Compare two snapshots and generate diff."""
        if today_df.empty or friday_df.empty:
            return {"error": "One or both snapshots are empty"}
        
        # Get numeric columns for comparison
        numeric_cols = today_df.select_dtypes(include=['number']).columns
        
        diff_data = {
            "timestamp": datetime.now().isoformat(),
            "today_date": today_df['date'].iloc[0] if 'date' in today_df.columns else None,
            "friday_date": friday_df['date'].iloc[0] if 'date' in friday_df.columns else None,
            "changes": {}
        }
        
        # Compare numeric columns
        for col in numeric_cols:
            if col in friday_df.columns:
                today_val = today_df[col].iloc[0] if not today_df.empty else 0
                friday_val = friday_df[col].iloc[0] if not friday_df.empty else 0
                
                if pd.notna(today_val) and pd.notna(friday_val):
                    change = today_val - friday_val
                    change_pct = (change / friday_val * 100) if friday_val != 0 else 0
                    
                    diff_data["changes"][col] = {
                        "today": today_val,
                        "friday": friday_val,
                        "change": change,
                        "change_pct": change_pct
                    }
        
        return diff_data
    
    def generate_diff_report(self) -> dict:
        """Generate snapshot diff report."""
        print("Generating snapshot diff report...")
        
        # Get today's snapshot
        today = datetime.now()
        today_df = self.get_snapshot(today)
        
        # Get last Friday's snapshot
        last_friday = self.get_last_friday()
        friday_df = self.get_snapshot(last_friday)
        
        # Compare snapshots
        diff_data = self.compare_snapshots(today_df, friday_df)
        
        # Add summary
        if "changes" in diff_data:
            total_changes = len(diff_data["changes"])
            significant_changes = sum(1 for change in diff_data["changes"].values() 
                                    if abs(change["change_pct"]) > 5)
            
            diff_data["summary"] = {
                "total_changes": total_changes,
                "significant_changes": significant_changes,
                "last_friday": last_friday.strftime("%Y-%m-%d"),
                "today": today.strftime("%Y-%m-%d")
            }
        
        # Save to file
        output_file = self.outputs_dir / "snapshot_diff.json"
        self.outputs_dir.mkdir(exist_ok=True)
        
        with open(output_file, 'w') as f:
            json.dump(diff_data, f, indent=2, default=str)
        
        print(f"[OK] Snapshot diff report generated: {output_file}")
        return diff_data


def main():
    """Main function."""
    diff = SnapshotDiff()
    diff.generate_diff_report()


if __name__ == "__main__":
    main()
