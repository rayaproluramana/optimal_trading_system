#!/usr/bin/env python3
"""
Data Quality Sentry - Pre-trade data integrity monitoring
Blocks trading on bad data and emits CRIT/WARN alerts for data quality issues.
"""

import argparse
import json
import logging
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class DataQualityCheck:
    """Data quality check result"""
    symbol: str
    check_name: str
    status: str  # PASS, WARN, CRIT
    message: str
    details: Dict[str, Any]

@dataclass
class SentryReport:
    """Data quality sentry report"""
    total_symbols: int
    checks_performed: int
    crit_count: int
    warn_count: int
    pass_count: int
    check_results: List[DataQualityCheck]
    summary: Dict[str, Any]
    timestamp: str

class DataQualitySentry:
    """Data quality monitoring sentry"""
    
    def __init__(self):
        self.thresholds = {
            'return_outlier_sigma': 8.0,
            'return_outlier_pct': 25.0,
            'volume_zscore_max': 8.0,
            'stale_days': 3,
            'lookback_days': 252
        }
    
    def load_ohlcv_data(self, ohlcv_dir: str) -> Dict[str, pd.DataFrame]:
        """Load OHLCV data from directory"""
        ohlcv_data = {}
        
        ohlcv_path = Path(ohlcv_dir)
        if not ohlcv_path.exists():
            logger.warning(f"OHLCV directory not found: {ohlcv_dir}")
            return ohlcv_data
        
        # Look for parquet files first, then CSV
        file_patterns = ['*.parquet', '*.csv']
        
        for pattern in file_patterns:
            files = list(ohlcv_path.glob(pattern))
            if files:
                logger.info(f"Found {len(files)} {pattern} files")
                break
        
        for file_path in files:
            try:
                symbol = file_path.stem
                
                if file_path.suffix == '.parquet':
                    df = pd.read_parquet(file_path)
                else:
                    df = pd.read_csv(file_path, parse_dates=['date'])
                
                # Ensure date column exists
                if 'date' not in df.columns:
                    logger.warning(f"No date column in {file_path}")
                    continue
                
                df['date'] = pd.to_datetime(df['date'])
                df = df.sort_values('date')
                
                ohlcv_data[symbol] = df
                logger.info(f"Loaded {symbol}: {len(df)} rows")
                
            except Exception as e:
                logger.error(f"Failed to load {file_path}: {e}")
        
        logger.info(f"Loaded OHLCV data for {len(ohlcv_data)} symbols")
        return ohlcv_data
    
    def load_universe(self, universe_path: str) -> Optional[pd.DataFrame]:
        """Load universe membership data"""
        try:
            if Path(universe_path).exists():
                df = pd.read_csv(universe_path)
                logger.info(f"Loaded universe: {len(df)} symbols")
                return df
            else:
                logger.warning(f"Universe file not found: {universe_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load universe: {e}")
            return None
    
    def load_adv_data(self, adv_path: str) -> Optional[pd.DataFrame]:
        """Load ADV data"""
        try:
            if Path(adv_path).exists():
                df = pd.read_csv(adv_path)
                logger.info(f"Loaded ADV data: {len(df)} symbols")
                return df
            else:
                logger.warning(f"ADV file not found: {adv_path}")
                return None
        except Exception as e:
            logger.error(f"Failed to load ADV data: {e}")
            return None
    
    def check_date_continuity(self, df: pd.DataFrame, symbol: str) -> List[DataQualityCheck]:
        """Check date continuity and duplicates"""
        checks = []
        
        # Check for duplicates
        duplicate_dates = df['date'].duplicated()
        if duplicate_dates.any():
            checks.append(DataQualityCheck(
                symbol=symbol,
                check_name='date_duplicates',
                status='CRIT',
                message=f'Duplicate dates found: {duplicate_dates.sum()} duplicates',
                details={'duplicate_count': duplicate_dates.sum()}
            ))
        
        # Check for gaps (simplified - just check if dates are consecutive)
        df_clean = df.drop_duplicates('date').sort_values('date')
        if len(df_clean) > 1:
            date_diffs = df_clean['date'].diff().dt.days
            # Allow for weekends (gaps of 1-3 days)
            large_gaps = date_diffs > 3
            if large_gaps.any():
                gap_count = large_gaps.sum()
                checks.append(DataQualityCheck(
                    symbol=symbol,
                    check_name='date_gaps',
                    status='WARN',
                    message=f'Large date gaps found: {gap_count} gaps > 3 days',
                    details={'gap_count': gap_count}
                ))
        
        return checks
    
    def check_price_data(self, df: pd.DataFrame, symbol: str) -> List[DataQualityCheck]:
        """Check price data quality"""
        checks = []
        
        required_cols = ['open', 'high', 'low', 'close']
        missing_cols = [col for col in required_cols if col not in df.columns]
        
        if missing_cols:
            checks.append(DataQualityCheck(
                symbol=symbol,
                check_name='missing_price_columns',
                status='CRIT',
                message=f'Missing price columns: {missing_cols}',
                details={'missing_columns': missing_cols}
            ))
            return checks
        
        # Check for NaNs or zeros
        for col in required_cols:
            nan_count = df[col].isna().sum()
            zero_count = (df[col] == 0).sum()
            
            if nan_count > 0:
                checks.append(DataQualityCheck(
                    symbol=symbol,
                    check_name=f'{col}_nans',
                    status='CRIT',
                    message=f'{col} has {nan_count} NaN values',
                    details={'nan_count': nan_count, 'column': col}
                ))
            
            if zero_count > 0:
                checks.append(DataQualityCheck(
                    symbol=symbol,
                    check_name=f'{col}_zeros',
                    status='CRIT',
                    message=f'{col} has {zero_count} zero values',
                    details={'zero_count': zero_count, 'column': col}
                ))
        
        # Check OHLC consistency
        invalid_ohlc = (df['high'] < df['low']) | (df['high'] < df['open']) | (df['high'] < df['close']) | (df['low'] > df['open']) | (df['low'] > df['close'])
        if invalid_ohlc.any():
            checks.append(DataQualityCheck(
                symbol=symbol,
                check_name='ohlc_consistency',
                status='CRIT',
                message=f'Invalid OHLC relationships: {invalid_ohlc.sum()} rows',
                details={'invalid_count': invalid_ohlc.sum()}
            ))
        
        return checks
    
    def check_return_outliers(self, df: pd.DataFrame, symbol: str) -> List[DataQualityCheck]:
        """Check for return outliers"""
        checks = []
        
        if 'close' not in df.columns or len(df) < 2:
            return checks
        
        # Calculate returns
        returns = df['close'].pct_change().dropna()
        
        if len(returns) == 0:
            return checks
        
        # Check for extreme outliers (> 8 sigma or > 25%)
        returns_std = returns.std()
        returns_mean = returns.mean()
        
        extreme_outliers = (abs(returns - returns_mean) > self.thresholds['return_outlier_sigma'] * returns_std) | (abs(returns) > self.thresholds['return_outlier_pct'] / 100)
        
        if extreme_outliers.any():
            outlier_count = extreme_outliers.sum()
            max_return = returns.max()
            min_return = returns.min()
            
            checks.append(DataQualityCheck(
                symbol=symbol,
                check_name='return_outliers',
                status='CRIT',
                message=f'Extreme return outliers: {outlier_count} returns > {self.thresholds["return_outlier_sigma"]}σ or {self.thresholds["return_outlier_pct"]}%',
                details={
                    'outlier_count': outlier_count,
                    'max_return': max_return,
                    'min_return': min_return,
                    'threshold_sigma': self.thresholds['return_outlier_sigma'],
                    'threshold_pct': self.thresholds['return_outlier_pct']
                }
            ))
        
        return checks
    
    def check_volume_anomalies(self, df: pd.DataFrame, symbol: str, universe_df: Optional[pd.DataFrame] = None) -> List[DataQualityCheck]:
        """Check for volume anomalies"""
        checks = []
        
        if 'volume' not in df.columns:
            return checks
        
        # Check for zero volume
        zero_volume = (df['volume'] == 0).sum()
        if zero_volume > 0:
            # Check if symbol is in universe (tradable)
            is_tradable = False
            if universe_df is not None and symbol in universe_df['symbol'].values:
                is_tradable = True
            
            if is_tradable:
                checks.append(DataQualityCheck(
                    symbol=symbol,
                    check_name='zero_volume_tradable',
                    status='CRIT',
                    message=f'Zero volume on tradable symbol: {zero_volume} days',
                    details={'zero_volume_count': zero_volume, 'tradable': True}
                ))
            else:
                checks.append(DataQualityCheck(
                    symbol=symbol,
                    check_name='zero_volume',
                    status='WARN',
                    message=f'Zero volume: {zero_volume} days',
                    details={'zero_volume_count': zero_volume, 'tradable': False}
                ))
        
        # Check for volume outliers (z-score > 8)
        volume = df['volume'].dropna()
        if len(volume) > 10:  # Need enough data for z-score
            volume_zscore = abs((volume - volume.mean()) / volume.std())
            extreme_volume = volume_zscore > self.thresholds['volume_zscore_max']
            
            if extreme_volume.any():
                outlier_count = extreme_volume.sum()
                max_zscore = volume_zscore.max()
                
                checks.append(DataQualityCheck(
                    symbol=symbol,
                    check_name='volume_outliers',
                    status='WARN',
                    message=f'Volume outliers: {outlier_count} days with z-score > {self.thresholds["volume_zscore_max"]}',
                    details={
                        'outlier_count': outlier_count,
                        'max_zscore': max_zscore,
                        'threshold': self.thresholds['volume_zscore_max']
                    }
                ))
        
        return checks
    
    def check_stale_data(self, df: pd.DataFrame, symbol: str) -> List[DataQualityCheck]:
        """Check for stale data"""
        checks = []
        
        if len(df) == 0:
            return checks
        
        # Check if last bar is too old
        last_date = df['date'].max()
        days_old = (datetime.now() - last_date).days
        
        if days_old > self.thresholds['stale_days']:
            checks.append(DataQualityCheck(
                symbol=symbol,
                check_name='stale_data',
                status='CRIT',
                message=f'Stale data: last bar is {days_old} days old',
                details={
                    'last_date': last_date.isoformat(),
                    'days_old': days_old,
                    'threshold_days': self.thresholds['stale_days']
                }
            ))
        
        return checks
    
    def run_data_quality_checks(self, 
                                ohlcv_dir: str,
                                universe_path: Optional[str] = None,
                                adv_path: Optional[str] = None,
                                lookback_days: int = 252,
                                stale_days: int = 3) -> SentryReport:
        """Run complete data quality checks"""
        
        logger.info("Starting data quality sentry checks...")
        
        # Update thresholds
        self.thresholds['lookback_days'] = lookback_days
        self.thresholds['stale_days'] = stale_days
        
        # Load data
        ohlcv_data = self.load_ohlcv_data(ohlcv_dir)
        universe_df = self.load_universe(universe_path) if universe_path else None
        adv_df = self.load_adv_data(adv_path) if adv_path else None
        
        if not ohlcv_data:
            logger.error("No OHLCV data loaded")
            return SentryReport(
                total_symbols=0,
                checks_performed=0,
                crit_count=0,
                warn_count=0,
                pass_count=0,
                check_results=[],
                summary={},
                timestamp=datetime.now().isoformat()
            )
        
        # Run checks for each symbol
        all_checks = []
        
        for symbol, df in ohlcv_data.items():
            logger.info(f"Checking {symbol}...")
            
            # Limit to lookback period
            if len(df) > lookback_days:
                df = df.tail(lookback_days)
            
            # Run all checks
            symbol_checks = []
            symbol_checks.extend(self.check_date_continuity(df, symbol))
            symbol_checks.extend(self.check_price_data(df, symbol))
            symbol_checks.extend(self.check_return_outliers(df, symbol))
            symbol_checks.extend(self.check_volume_anomalies(df, symbol, universe_df))
            symbol_checks.extend(self.check_stale_data(df, symbol))
            
            all_checks.extend(symbol_checks)
            
            # Add PASS if no issues found
            if not symbol_checks:
                all_checks.append(DataQualityCheck(
                    symbol=symbol,
                    check_name='all_checks',
                    status='PASS',
                    message='All data quality checks passed',
                    details={}
                ))
        
        # Count results
        crit_count = len([c for c in all_checks if c.status == 'CRIT'])
        warn_count = len([c for c in all_checks if c.status == 'WARN'])
        pass_count = len([c for c in all_checks if c.status == 'PASS'])
        
        # Create summary
        summary = {
            'total_symbols': len(ohlcv_data),
            'checks_performed': len(all_checks),
            'crit_count': crit_count,
            'warn_count': warn_count,
            'pass_count': pass_count,
            'crit_rate': crit_count / len(all_checks) if all_checks else 0,
            'warn_rate': warn_count / len(all_checks) if all_checks else 0,
            'pass_rate': pass_count / len(all_checks) if all_checks else 0
        }
        
        # Create report
        report = SentryReport(
            total_symbols=len(ohlcv_data),
            checks_performed=len(all_checks),
            crit_count=crit_count,
            warn_count=warn_count,
            pass_count=pass_count,
            check_results=all_checks,
            summary=summary,
            timestamp=datetime.now().isoformat()
        )
        
        # Write outputs
        self.write_outputs(report, 'outputs/sentry')
        
        logger.info(f"Data quality checks completed: {crit_count} CRIT, {warn_count} WARN, {pass_count} PASS")
        
        return report
    
    def write_outputs(self, report: SentryReport, outdir: str):
        """Write sentry report outputs"""
        
        outdir_path = Path(outdir)
        outdir_path.mkdir(parents=True, exist_ok=True)
        
        # JSON output
        report_dict = {
            'total_symbols': report.total_symbols,
            'checks_performed': report.checks_performed,
            'crit_count': report.crit_count,
            'warn_count': report.warn_count,
            'pass_count': report.pass_count,
            'summary': report.summary,
            'check_results': [
                {
                    'symbol': check.symbol,
                    'check_name': check.check_name,
                    'status': check.status,
                    'message': check.message,
                    'details': check.details
                }
                for check in report.check_results
            ],
            'timestamp': report.timestamp
        }
        
        with open(outdir_path / 'SENTRY_REPORT.json', 'w') as f:
            json.dump(report_dict, f, indent=2)
        
        # Markdown summary
        markdown_content = self.generate_markdown_summary(report)
        
        with open(outdir_path / 'SENTRY_REPORT.md', 'w') as f:
            f.write(markdown_content)
        
        logger.info(f"Sentry report outputs written to {outdir_path}")
    
    def generate_markdown_summary(self, report: SentryReport) -> str:
        """Generate markdown summary of sentry report"""
        
        markdown = f"""# Data Quality Sentry Report

## Summary
- **Total Symbols**: {report.total_symbols}
- **Checks Performed**: {report.checks_performed}
- **Critical Issues**: {report.crit_count}
- **Warnings**: {report.warn_count}
- **Passed**: {report.pass_count}

## Status Rates
- **CRIT Rate**: {report.summary['crit_rate']:.1%}
- **WARN Rate**: {report.summary['warn_rate']:.1%}
- **PASS Rate**: {report.summary['pass_rate']:.1%}

## Critical Issues
"""
        
        crit_checks = [c for c in report.check_results if c.status == 'CRIT']
        if crit_checks:
            for check in crit_checks[:10]:  # Show first 10
                markdown += f"- **{check.symbol}**: {check.message}\n"
            if len(crit_checks) > 10:
                markdown += f"- ... and {len(crit_checks) - 10} more critical issues\n"
        else:
            markdown += "- No critical issues found\n"
        
        markdown += f"""
## Warnings
"""
        
        warn_checks = [c for c in report.check_results if c.status == 'WARN']
        if warn_checks:
            for check in warn_checks[:10]:  # Show first 10
                markdown += f"- **{check.symbol}**: {check.message}\n"
            if len(warn_checks) > 10:
                markdown += f"- ... and {len(warn_checks) - 10} more warnings\n"
        else:
            markdown += "- No warnings found\n"
        
        markdown += f"""
## Overall Status
**Result**: {'🚨 CRITICAL ISSUES DETECTED' if report.crit_count > 0 else '✅ DATA QUALITY OK'}
**Timestamp**: {report.timestamp}
"""
        
        return markdown

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(description='Data Quality Sentry')
    parser.add_argument('--ohlcv', required=True, help='OHLCV data directory')
    parser.add_argument('--universe', help='Universe membership CSV')
    parser.add_argument('--adv', help='ADV data CSV')
    parser.add_argument('--lookback', type=int, default=252, help='Lookback days')
    parser.add_argument('--stale-days', type=int, default=3, help='Stale data threshold (days)')
    parser.add_argument('--outdir', default='outputs/sentry', help='Output directory')
    
    args = parser.parse_args()
    
    try:
        # Initialize sentry
        sentry = DataQualitySentry()
        
        # Run data quality checks
        report = sentry.run_data_quality_checks(
            args.ohlcv,
            args.universe,
            args.adv,
            args.lookback,
            args.stale_days
        )
        
        logger.info("Data quality sentry completed successfully")
        
        # Exit with code 1 if critical issues found
        if report.crit_count > 0:
            logger.error(f"Critical data quality issues detected: {report.crit_count}")
            exit(1)
        else:
            logger.info("No critical data quality issues found")
            exit(0)
        
    except Exception as e:
        logger.error(f"Data quality sentry failed: {e}")
        exit(1)

if __name__ == '__main__':
    main()




