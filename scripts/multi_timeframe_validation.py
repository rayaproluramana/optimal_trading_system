#!/usr/bin/env python3
"""
Multi-Timeframe Golden Gates Validation
Test the trading system across different time periods to ensure stability
"""
import subprocess
import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
import yaml

class MultiTimeframeValidator:
    def __init__(self):
        self.results = {}
        self.base_config = "configs/prod_backtest_prod.yaml"
        
    def load_base_config(self):
        """Load the production configuration"""
        with open(self.base_config, 'r') as f:
            return yaml.safe_load(f)
    
    def create_timeframe_config(self, start_date, end_date, timeframe_name):
        """Create a config for a specific timeframe"""
        config = self.load_base_config()
        config['backtest']['start'] = start_date
        config['backtest']['end'] = end_date
        
        # Save temporary config
        temp_config = f"configs/temp_{timeframe_name}.yaml"
        with open(temp_config, 'w') as f:
            yaml.dump(config, f, default_flow_style=False)
        
        return temp_config
    
    def run_backtest(self, config_path, timeframe_name):
        """Run backtest for a specific timeframe"""
        print(f"\n🔄 Running backtest for {timeframe_name}...")
        print(f"   Config: {config_path}")
        
        try:
            # Run the backtest
            result = subprocess.run([
                "python", "src/batch_backtest_fixed.py",
                "--config", config_path,
                "--model", "models",
                "--report", f"reports/{timeframe_name}_test.md"
            ], capture_output=True, text=True, timeout=300)  # 5 minute timeout
            
            if result.returncode == 0:
                print(f"   ✅ Backtest completed successfully")
                return True, result.stdout
            else:
                print(f"   ❌ Backtest failed with return code {result.returncode}")
                print(f"   Error: {result.stderr}")
                return False, result.stderr
                
        except subprocess.TimeoutExpired:
            print(f"   ⏰ Backtest timed out after 5 minutes")
            return False, "Timeout"
        except Exception as e:
            print(f"   ❌ Backtest error: {e}")
            return False, str(e)
    
    def check_golden_gates(self, timeframe_name):
        """Check if Golden Gates pass for this timeframe"""
        kpis_file = Path("reports/KPIS.json")
        
        if not kpis_file.exists():
            print(f"   ❌ KPIS.json not found for {timeframe_name}")
            return False, {}
        
        try:
            with open(kpis_file, 'r') as f:
                kpis = json.load(f)
            
            # Extract KPIs
            portfolio = kpis.get('portfolio', {})
            alpha = kpis.get('alpha', {})
            trade_count = kpis.get('TradeCount', 0)
            
            alpha_ar = alpha.get('Alpha_AR', 0)
            sharpe = portfolio.get('Sharpe', 0)
            maxdd = portfolio.get('MaxDD', 0)
            
            # Check Golden Gates
            gates_passed = {
                'Alpha_AR': alpha_ar >= 0.05,
                'Sharpe': sharpe >= 0.8,
                'MaxDD': maxdd >= -0.25,
                'TradeCount': trade_count >= 200
            }
            
            all_passed = all(gates_passed.values())
            
            print(f"   📊 Golden Gates for {timeframe_name}:")
            print(f"      Alpha_AR: {alpha_ar:.3f} {'✅' if gates_passed['Alpha_AR'] else '❌'} (>= 0.05)")
            print(f"      Sharpe: {sharpe:.3f} {'✅' if gates_passed['Sharpe'] else '❌'} (>= 0.8)")
            print(f"      MaxDD: {maxdd:.3f} {'✅' if gates_passed['MaxDD'] else '❌'} (>= -0.25)")
            print(f"      Trades: {trade_count} {'✅' if gates_passed['TradeCount'] else '❌'} (>= 200)")
            
            return all_passed, {
                'alpha_ar': alpha_ar,
                'sharpe': sharpe,
                'maxdd': maxdd,
                'trade_count': trade_count,
                'gates_passed': gates_passed
            }
            
        except Exception as e:
            print(f"   ❌ Error reading KPIs for {timeframe_name}: {e}")
            return False, {}
    
    def cleanup_temp_config(self, config_path):
        """Clean up temporary config file"""
        try:
            Path(config_path).unlink()
        except:
            pass
    
    def run_timeframe_tests(self):
        """Run tests across multiple timeframes"""
        
        # Define test timeframes
        timeframes = [
            {
                'name': 'Q1_2024',
                'start': '2024-01-01',
                'end': '2024-03-31',
                'description': 'Q1 2024 (3 months)'
            },
            {
                'name': 'Q2_2024', 
                'start': '2024-04-01',
                'end': '2024-06-30',
                'description': 'Q2 2024 (3 months)'
            },
            {
                'name': 'Q3_2024',
                'start': '2024-07-01', 
                'end': '2024-09-30',
                'description': 'Q3 2024 (3 months)'
            },
            {
                'name': 'Q4_2024',
                'start': '2024-10-01',
                'end': '2024-12-31', 
                'description': 'Q4 2024 (3 months)'
            },
            {
                'name': 'H1_2024',
                'start': '2024-01-01',
                'end': '2024-06-30',
                'description': 'H1 2024 (6 months)'
            },
            {
                'name': 'H2_2024',
                'start': '2024-07-01',
                'end': '2024-12-31',
                'description': 'H2 2024 (6 months)'
            },
            {
                'name': 'Full_2024',
                'start': '2024-01-01',
                'end': '2024-12-31',
                'description': 'Full Year 2024 (12 months)'
            }
        ]
        
        print("🚀 Starting Multi-Timeframe Golden Gates Validation")
        print("=" * 70)
        
        passed_count = 0
        total_count = len(timeframes)
        
        for tf in timeframes:
            print(f"\n📅 Testing {tf['description']}")
            print(f"   Period: {tf['start']} to {tf['end']}")
            
            # Create config for this timeframe
            config_path = self.create_timeframe_config(
                tf['start'], tf['end'], tf['name']
            )
            
            try:
                # Run backtest
                success, output = self.run_backtest(config_path, tf['name'])
                
                if success:
                    # Check Golden Gates
                    gates_passed, kpis = self.check_golden_gates(tf['name'])
                    
                    if gates_passed:
                        print(f"   🏆 Golden Gates PASSED for {tf['name']}")
                        passed_count += 1
                    else:
                        print(f"   ❌ Golden Gates FAILED for {tf['name']}")
                    
                    # Store results
                    self.results[tf['name']] = {
                        'timeframe': tf,
                        'success': success,
                        'gates_passed': gates_passed,
                        'kpis': kpis
                    }
                else:
                    print(f"   ❌ Backtest FAILED for {tf['name']}")
                    self.results[tf['name']] = {
                        'timeframe': tf,
                        'success': False,
                        'gates_passed': False,
                        'kpis': {}
                    }
                
            finally:
                # Cleanup
                self.cleanup_temp_config(config_path)
        
        # Generate summary report
        self.generate_summary_report(passed_count, total_count)
    
    def generate_summary_report(self, passed_count, total_count):
        """Generate a comprehensive summary report"""
        
        print("\n" + "=" * 70)
        print("📊 MULTI-TIMEFRAME VALIDATION SUMMARY")
        print("=" * 70)
        
        print(f"\n🎯 Overall Results:")
        print(f"   Passed: {passed_count}/{total_count} timeframes")
        print(f"   Success Rate: {(passed_count/total_count)*100:.1f}%")
        
        if passed_count == total_count:
            print(f"   🏆 ALL TIMEFRAMES PASSED - SYSTEM IS STABLE!")
        elif passed_count >= total_count * 0.8:
            print(f"   ⚠️  MOSTLY STABLE - {total_count - passed_count} timeframe(s) failed")
        else:
            print(f"   ❌ SIGNIFICANT ISSUES - {total_count - passed_count} timeframe(s) failed")
        
        print(f"\n📈 Detailed Results:")
        for name, result in self.results.items():
            tf = result['timeframe']
            status = "✅ PASS" if result['gates_passed'] else "❌ FAIL"
            print(f"   {tf['description']:20} | {status}")
            
            if result['kpis']:
                kpis = result['kpis']
                print(f"      Alpha_AR: {kpis['alpha_ar']:.3f}, Sharpe: {kpis['sharpe']:.3f}, MaxDD: {kpis['maxdd']:.3f}, Trades: {kpis['trade_count']}")
        
        # Save detailed results
        self.save_results_to_file()
        
        # Recommendations
        self.generate_recommendations()
    
    def save_results_to_file(self):
        """Save detailed results to JSON file"""
        results_file = Path("reports/multi_timeframe_validation.json")
        
        # Add metadata
        validation_data = {
            'timestamp': datetime.now().isoformat(),
            'base_config': self.base_config,
            'total_timeframes': len(self.results),
            'passed_timeframes': sum(1 for r in self.results.values() if r['gates_passed']),
            'results': self.results
        }
        
        with open(results_file, 'w') as f:
            json.dump(validation_data, f, indent=2)
        
        print(f"\n💾 Detailed results saved to: {results_file}")
    
    def generate_recommendations(self):
        """Generate recommendations based on results"""
        
        print(f"\n💡 RECOMMENDATIONS:")
        
        failed_timeframes = [name for name, result in self.results.items() 
                           if not result['gates_passed']]
        
        if not failed_timeframes:
            print("   ✅ All timeframes passed - system is robust across different periods")
            print("   ✅ Confidence allocation is working consistently")
            print("   ✅ Ready for production deployment")
        else:
            print(f"   ⚠️  {len(failed_timeframes)} timeframe(s) failed:")
            for tf_name in failed_timeframes:
                print(f"      - {tf_name}: Investigate market conditions and strategy performance")
            
            print("   🔧 Suggested actions:")
            print("      - Review failed timeframes for common patterns")
            print("      - Check if failures are due to specific market regimes")
            print("      - Consider regime-aware parameter adjustments")
            print("      - Validate confidence allocation thresholds")

def main():
    validator = MultiTimeframeValidator()
    validator.run_timeframe_tests()

if __name__ == "__main__":
    main()


















