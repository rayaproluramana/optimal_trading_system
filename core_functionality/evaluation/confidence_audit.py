"""
30-Minute Backtest Confidence Audit
===================================

Tight, no-excuses checklist to (re)earn confidence fast and catch hidden gotchas.
Each test has a clear "pass/fail" outcome with specific thresholds.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional, Any
from datetime import datetime, timedelta
import warnings
from scipy import stats

logger = logging.getLogger(__name__)

class BacktestConfidenceAudit:
    """Comprehensive backtest confidence audit framework."""
    
    def __init__(self, base_backtest_func, signals_df: pd.DataFrame, 
                 price_panel: pd.DataFrame, config: Dict[str, Any]):
        """
        Initialize confidence audit.
        
        Args:
            base_backtest_func: Function that runs backtest with parameters
            signals_df: Base signals DataFrame
            price_panel: Price panel DataFrame  
            config: Base configuration
        """
        self.base_backtest_func = base_backtest_func
        self.signals_df = signals_df.copy()
        self.price_panel = price_panel.copy()
        self.config = config.copy()
        self.results = {}
        
    def run_full_audit(self) -> Dict[str, Any]:
        """Run complete confidence audit suite."""
        logger.info("🔍 Starting 30-minute backtest confidence audit...")
        
        audit_results = {}
        
        # 1. Execution alignment (look-ahead tripwire)
        logger.info("\n1️⃣ EXECUTION ALIGNMENT (Look-ahead tripwire)")
        audit_results['execution_alignment'] = self._test_execution_alignment()
        
        # 2. Feature shift test
        logger.info("\n2️⃣ FEATURE SHIFT TEST")
        audit_results['feature_shifts'] = self._test_feature_shifts()
        
        # 3. Label permutation test
        logger.info("\n3️⃣ LABEL PERMUTATION TEST")
        audit_results['label_permutation'] = self._test_label_permutation()
        
        # 4. Costs & slippage realism
        logger.info("\n4️⃣ COSTS & SLIPPAGE REALISM")
        audit_results['costs_realism'] = self._test_costs_realism()
        
        # 5. Universe hygiene
        logger.info("\n5️⃣ UNIVERSE HYGIENE")
        audit_results['universe_hygiene'] = self._test_universe_hygiene()
        
        # 6. Vol-targeting sanity
        logger.info("\n6️⃣ VOL-TARGETING SANITY")
        audit_results['vol_targeting'] = self._test_vol_targeting()
        
        # 7. Walk-forward freeze
        logger.info("\n7️⃣ WALK-FORWARD FREEZE")
        audit_results['walk_forward'] = self._test_walk_forward()
        
        # 8. Statistical validity
        logger.info("\n8️⃣ STATISTICAL VALIDITY")
        audit_results['statistical_validity'] = self._test_statistical_validity()
        
        # 9. Attribution reconciliation
        logger.info("\n9️⃣ ATTRIBUTION RECONCILIATION")
        audit_results['attribution_reconciliation'] = self._test_attribution_reconciliation()
        
        # 10. Fragility probes
        logger.info("\n🔟 FRAGILITY PROBES")
        audit_results['fragility_probes'] = self._test_fragility_probes()
        
        # Generate summary
        audit_results['summary'] = self._generate_summary(audit_results)
        
        return audit_results
    
    def _test_execution_alignment(self) -> Dict[str, Any]:
        """Test execution alignment - look-ahead tripwire."""
        try:
            # Base case: proper execution (next bar's open/VWAP)
            base_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            # Lead case: same bar execution (should look suspiciously good)
            lead_result = self._run_backtest_with_params(
                fills="close_samebar",
                shift_features=0,
                shuffle_labels=False,
                add_costs=False
            )
            
            # Check for look-ahead bias
            base_sr = base_result.get('sharpe_ratio_nw', 0)
            lead_sr = lead_result.get('sharpe_ratio_nw', 0)
            
            sr_drop = base_sr - lead_sr
            
            # Pass criteria: Sharpe drops but stays positive
            if base_sr > 0 and sr_drop > 0 and sr_drop < base_sr * 0.5:
                status = "PASS"
                message = "Sharpe drops appropriately, no look-ahead detected"
            elif lead_sr > base_sr * 1.5:
                status = "FAIL"
                message = "Look-ahead bias detected - same-bar execution too good"
            else:
                status = "FAIL"
                message = "Unexpected Sharpe behavior"
            
            return {
                'status': status,
                'message': message,
                'base_sr': base_sr,
                'lead_sr': lead_sr,
                'sr_drop': sr_drop,
                'base_result': base_result,
                'lead_result': lead_result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_feature_shifts(self) -> Dict[str, Any]:
        """Test feature shifts - forward and backward."""
        try:
            # Forward shift: model "knows the future" (+1 day)
            shift_forward = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=+1,
                shuffle_labels=False,
                add_costs=True
            )
            
            # Backward shift: model "forgets" (-1 day)
            shift_backward = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=-1,
                shuffle_labels=False,
                add_costs=True
            )
            
            # Base case for comparison
            base_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            forward_sr = shift_forward.get('sharpe_ratio_nw', 0)
            backward_sr = shift_backward.get('sharpe_ratio_nw', 0)
            base_sr = base_result.get('sharpe_ratio_nw', 0)
            
            # Pass criteria: +1d gives absurdly high SR, -1d ≈ random/negative
            if (forward_sr > base_sr * 2.0 and  # Forward shift should be much better
                backward_sr < base_sr * 0.5):   # Backward shift should be much worse
                status = "PASS"
                message = "Feature shifts show expected behavior"
            else:
                status = "FAIL"
                message = "Little change in SR suggests leakage in labels/prices alignment"
            
            return {
                'status': status,
                'message': message,
                'forward_sr': forward_sr,
                'backward_sr': backward_sr,
                'base_sr': base_sr,
                'forward_result': shift_forward,
                'backward_result': shift_backward
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_label_permutation(self) -> Dict[str, Any]:
        """Test label permutation - should give random results."""
        try:
            # Permuted labels
            perm_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=True,
                add_costs=True
            )
            
            # Base case
            base_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            perm_sr = perm_result.get('sharpe_ratio_nw', 0)
            base_sr = base_result.get('sharpe_ratio_nw', 0)
            perm_wl = perm_result.get('win_loss_ratio', 1.0)
            
            # Pass criteria: SR ≈ 0, win/loss ≈ 1
            if abs(perm_sr) < 0.5 and abs(perm_wl - 1.0) < 0.5:
                status = "PASS"
                message = "Permuted results near random as expected"
            else:
                status = "FAIL"
                message = "Still strong results suggest path dependence or leakage"
            
            return {
                'status': status,
                'message': message,
                'perm_sr': perm_sr,
                'base_sr': base_sr,
                'perm_wl': perm_wl,
                'perm_result': perm_result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_costs_realism(self) -> Dict[str, Any]:
        """Test costs and slippage realism for Indian markets."""
        try:
            # Base case with realistic costs
            base_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            # No costs case
            no_costs_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=False
            )
            
            # Different fill types
            open_fill_result = self._run_backtest_with_params(
                fills="open_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            close_fill_result = self._run_backtest_with_params(
                fills="close_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            base_sr = base_result.get('sharpe_ratio_nw', 0)
            no_costs_sr = no_costs_result.get('sharpe_ratio_nw', 0)
            open_sr = open_fill_result.get('sharpe_ratio_nw', 0)
            close_sr = close_fill_result.get('sharpe_ratio_nw', 0)
            
            # Calculate Indian market frictions
            indian_frictions = {
                'brokerage': 0.0003,  # 0.03%
                'stt': 0.0001,        # 0.01%
                'stamp_duty': 0.00015, # 0.015%
                'gst': 0.00018,       # 18% GST on brokerage
                'exchange_fees': 0.00005, # 0.005%
                'total': 0.00078      # ~0.078%
            }
            
            # Pass criteria: Performance degrades modestly, remains >0
            cost_impact = no_costs_sr - base_sr
            if base_sr > 0 and 0.1 < cost_impact < 1.0:  # Modest degradation
                status = "PASS"
                message = "Performance degrades modestly with realistic costs"
            elif base_sr <= 0:
                status = "FAIL"
                message = "Strategy fails with realistic costs"
            else:
                status = "FAIL"
                message = "Strategy relies on unrealistic fills"
            
            return {
                'status': status,
                'message': message,
                'base_sr': base_sr,
                'no_costs_sr': no_costs_sr,
                'open_sr': open_sr,
                'close_sr': close_sr,
                'cost_impact': cost_impact,
                'indian_frictions': indian_frictions,
                'base_result': base_result,
                'no_costs_result': no_costs_result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_universe_hygiene(self) -> Dict[str, Any]:
        """Test universe hygiene - survivorship and liquidity."""
        try:
            # Base case
            base_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            # With liquidity gates
            liquidity_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                liquidity_gates=True
            )
            
            # With survivorship bias
            survivorship_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                survivorship_bias=True
            )
            
            base_sr = base_result.get('sharpe_ratio_nw', 0)
            liquidity_sr = liquidity_result.get('sharpe_ratio_nw', 0)
            survivorship_sr = survivorship_result.get('sharpe_ratio_nw', 0)
            
            # Pass criteria: Metrics similar with and without filters
            sr_diff_liquidity = abs(base_sr - liquidity_sr)
            sr_diff_survivorship = abs(base_sr - survivorship_sr)
            
            if sr_diff_liquidity < 0.2 and sr_diff_survivorship < 0.2:
                status = "PASS"
                message = "Metrics similar across universe filters"
            else:
                status = "FAIL"
                message = "Big divergence suggests survivorship/capacity issues"
            
            return {
                'status': status,
                'message': message,
                'base_sr': base_sr,
                'liquidity_sr': liquidity_sr,
                'survivorship_sr': survivorship_sr,
                'sr_diff_liquidity': sr_diff_liquidity,
                'sr_diff_survivorship': sr_diff_survivorship,
                'base_result': base_result,
                'liquidity_result': liquidity_result,
                'survivorship_result': survivorship_result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_vol_targeting(self) -> Dict[str, Any]:
        """Test volatility targeting sanity."""
        try:
            # Current vol targeting
            current_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            # EWMA vol targeting
            ewma_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                vol_method="ewma"
            )
            
            # HAR-RV vol targeting
            har_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                vol_method="har_rv"
            )
            
            current_sr = current_result.get('sharpe_ratio_nw', 0)
            ewma_sr = ewma_result.get('sharpe_ratio_nw', 0)
            har_sr = har_result.get('sharpe_ratio_nw', 0)
            
            # Check R4 drag (vol targeting contribution)
            current_r4 = current_result.get('attribution', {}).get('R4_Vol_Targeting', 0)
            ewma_r4 = ewma_result.get('attribution', {}).get('R4_Vol_Targeting', 0)
            har_r4 = har_result.get('attribution', {}).get('R4_Vol_Targeting', 0)
            
            # Pass criteria: R4 drag shrinks toward ~0
            if abs(ewma_r4) < abs(current_r4) and abs(har_r4) < abs(current_r4):
                status = "PASS"
                message = "R4 drag reduced with better vol estimators"
            elif current_r4 < -0.05:  # Significant negative drag
                status = "FAIL"
                message = "Pro-cyclical sizing issues detected"
            else:
                status = "PASS"
                message = "Vol targeting appears reasonable"
            
            return {
                'status': status,
                'message': message,
                'current_sr': current_sr,
                'ewma_sr': ewma_sr,
                'har_sr': har_sr,
                'current_r4': current_r4,
                'ewma_r4': ewma_r4,
                'har_r4': har_r4,
                'current_result': current_result,
                'ewma_result': ewma_result,
                'har_result': har_result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_walk_forward(self) -> Dict[str, Any]:
        """Test walk-forward freeze - no retraining after T0."""
        try:
            # In-sample (before T0)
            insample_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                period="insample"
            )
            
            # Out-of-sample (after T0, frozen params)
            oos_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                period="oos"
            )
            
            insample_sr = insample_result.get('sharpe_ratio_nw', 0)
            oos_sr = oos_result.get('sharpe_ratio_nw', 0)
            insample_dd = insample_result.get('max_drawdown', 0)
            oos_dd = oos_result.get('max_drawdown', 0)
            
            # Pass criteria: OOS SR stays >0 with similar DD profile
            if (oos_sr > 0 and 
                abs(oos_sr - insample_sr) < 0.5 and
                abs(oos_dd - insample_dd) < 0.1):
                status = "PASS"
                message = "OOS performance stable with frozen params"
            else:
                status = "FAIL"
                message = "Overfit to in-sample detected"
            
            return {
                'status': status,
                'message': message,
                'insample_sr': insample_sr,
                'oos_sr': oos_sr,
                'insample_dd': insample_dd,
                'oos_dd': oos_dd,
                'insample_result': insample_result,
                'oos_result': oos_result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_statistical_validity(self) -> Dict[str, Any]:
        """Test statistical validity - PSR, DSR, etc."""
        try:
            result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            sharpe_nw = result.get('sharpe_ratio_nw', 0)
            psr = result.get('psr', 0)
            dsr = result.get('dsr', 0)
            obs_days = result.get('obs_days', 0)
            
            # Calculate DSR if not provided
            if dsr == 0 and psr > 0:
                # DSR = PSR * sqrt(n_obs / n_params)
                # Assume minimal parameter tuning
                n_params = 10  # Conservative estimate
                dsr = psr * np.sqrt(obs_days / n_params)
            
            # Pass criteria: PSR > 0.9 and DSR > 0.5
            if psr > 0.9 and dsr > 0.5:
                status = "PASS"
                message = "Statistical validity confirmed"
            elif psr < 0.8:
                status = "FAIL"
                message = "Low PSR suggests tuning bias"
            elif dsr < 0.3:
                status = "FAIL"
                message = "Low DSR suggests overfitting"
            else:
                status = "WARN"
                message = "Marginal statistical validity"
            
            return {
                'status': status,
                'message': message,
                'sharpe_nw': sharpe_nw,
                'psr': psr,
                'dsr': dsr,
                'obs_days': obs_days,
                'result': result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_attribution_reconciliation(self) -> Dict[str, Any]:
        """Test attribution reconciliation."""
        try:
            result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            attribution = result.get('attribution', {})
            total_return = result.get('total_return', 0)
            
            # Check geometric vs linear annualization
            r0 = attribution.get('R0_Selection', 0)
            r2 = attribution.get('R2_Risk_Shaping', 0)
            r4 = attribution.get('R4_Vol_Targeting', 0)
            costs = attribution.get('Costs', 0)
            
            # Sum components
            components_sum = r0 + r2 + r4 + costs
            
            # Check reconciliation
            reconciliation_error = abs(components_sum - total_return)
            
            # Pass criteria: Recon table ties to within a few bps
            if reconciliation_error < 0.01:  # 1%
                status = "PASS"
                message = "Attribution reconciles within 1%"
            else:
                status = "FAIL"
                message = "Basis mismatch or double counting detected"
            
            return {
                'status': status,
                'message': message,
                'total_return': total_return,
                'components_sum': components_sum,
                'reconciliation_error': reconciliation_error,
                'attribution': attribution,
                'result': result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _test_fragility_probes(self) -> Dict[str, Any]:
        """Test fragility probes - parameter sensitivity."""
        try:
            # Base case
            base_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True
            )
            
            # Entry delay +1 day
            delay_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                entry_delay=1
            )
            
            # Exit earlier by 1 day
            early_exit_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                exit_early=1
            )
            
            # Top-K variations
            k_plus_2_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                top_k_adjust=2
            )
            
            k_minus_2_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                top_k_adjust=-2
            )
            
            # Cap per-name
            cap_result = self._run_backtest_with_params(
                fills="vwap_next",
                shift_features=0,
                shuffle_labels=False,
                add_costs=True,
                per_name_cap=True
            )
            
            base_sr = base_result.get('sharpe_ratio_nw', 0)
            delay_sr = delay_result.get('sharpe_ratio_nw', 0)
            early_sr = early_exit_result.get('sharpe_ratio_nw', 0)
            k_plus_sr = k_plus_2_result.get('sharpe_ratio_nw', 0)
            k_minus_sr = k_minus_2_result.get('sharpe_ratio_nw', 0)
            cap_sr = cap_result.get('sharpe_ratio_nw', 0)
            
            # Check for smooth degradation vs cliff edges
            degradations = [
                abs(base_sr - delay_sr),
                abs(base_sr - early_sr),
                abs(base_sr - k_plus_sr),
                abs(base_sr - k_minus_sr),
                abs(base_sr - cap_sr)
            ]
            
            max_degradation = max(degradations)
            avg_degradation = np.mean(degradations)
            
            # Pass criteria: Smooth degradation, not collapse
            if max_degradation < 0.5 and avg_degradation < 0.2:
                status = "PASS"
                message = "Smooth degradation across parameter variations"
            elif max_degradation > 1.0:
                status = "FAIL"
                message = "Cliff edges detected - overfit thresholds"
            else:
                status = "WARN"
                message = "Moderate sensitivity to parameter changes"
            
            return {
                'status': status,
                'message': message,
                'base_sr': base_sr,
                'delay_sr': delay_sr,
                'early_sr': early_sr,
                'k_plus_sr': k_plus_sr,
                'k_minus_sr': k_minus_sr,
                'cap_sr': cap_sr,
                'max_degradation': max_degradation,
                'avg_degradation': avg_degradation,
                'base_result': base_result,
                'delay_result': delay_result,
                'early_exit_result': early_exit_result,
                'k_plus_2_result': k_plus_2_result,
                'k_minus_2_result': k_minus_2_result,
                'cap_result': cap_result
            }
            
        except Exception as e:
            return {'status': 'ERROR', 'message': str(e)}
    
    def _run_backtest_with_params(self, fills: str = "vwap_next", 
                                 shift_features: int = 0,
                                 shuffle_labels: bool = False,
                                 add_costs: bool = True,
                                 **kwargs) -> Dict[str, Any]:
        """Run backtest with specific parameters."""
        try:
            # Create modified config
            config = self.config.copy()
            config.update({
                'fills': fills,
                'shift_features': shift_features,
                'shuffle_labels': shuffle_labels,
                'add_costs': add_costs,
                **kwargs
            })
            
            # Run backtest
            result = self.base_backtest_func(self.signals_df, self.price_panel, config)
            
            return result
            
        except Exception as e:
            logger.error(f"Backtest failed with params {config}: {e}")
            return {'error': str(e)}
    
    def _generate_summary(self, audit_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate audit summary."""
        passed_tests = sum(1 for result in audit_results.values() 
                          if isinstance(result, dict) and result.get('status') == 'PASS')
        total_tests = len([k for k in audit_results.keys() if k != 'summary'])
        
        overall_pass = passed_tests >= total_tests * 0.8  # 80% pass rate
        
        recommendations = []
        for test_name, result in audit_results.items():
            if test_name == 'summary':
                continue
            if isinstance(result, dict) and result.get('status') == 'FAIL':
                recommendations.append(f"{test_name}: {result.get('message', 'Failed')}")
        
        return {
            'overall_pass': overall_pass,
            'passed_tests': passed_tests,
            'total_tests': total_tests,
            'pass_rate': passed_tests / total_tests if total_tests > 0 else 0,
            'recommendations': recommendations
        }

def print_audit_report(audit_results: Dict[str, Any]) -> None:
    """Print comprehensive audit report."""
    print("\n" + "="*80)
    print("30-MINUTE BACKTEST CONFIDENCE AUDIT REPORT")
    print("="*80)
    
    summary = audit_results.get('summary', {})
    passed_tests = summary.get('passed_tests', 0)
    total_tests = summary.get('total_tests', 0)
    overall_pass = summary.get('overall_pass', False)
    
    print(f"Tests Passed: {passed_tests}/{total_tests} ({passed_tests/total_tests*100:.1f}%)")
    print(f"Overall Status: {'✅ PASS' if overall_pass else '❌ FAIL'}")
    print()
    
    # Individual test results
    test_names = {
        'execution_alignment': 'EXECUTION ALIGNMENT',
        'feature_shifts': 'FEATURE SHIFTS',
        'label_permutation': 'LABEL PERMUTATION',
        'costs_realism': 'COSTS REALISM',
        'universe_hygiene': 'UNIVERSE HYGIENE',
        'vol_targeting': 'VOL TARGETING',
        'walk_forward': 'WALK FORWARD',
        'statistical_validity': 'STATISTICAL VALIDITY',
        'attribution_reconciliation': 'ATTRIBUTION RECONCILIATION',
        'fragility_probes': 'FRAGILITY PROBES'
    }
    
    for test_key, test_display in test_names.items():
        if test_key in audit_results:
            result = audit_results[test_key]
            status = result.get('status', 'UNKNOWN')
            message = result.get('message', 'No message')
            
            status_symbol = "✅" if status == "PASS" else "❌" if status == "FAIL" else "⚠️"
            print(f"{test_display}: {status_symbol} {status}")
            print(f"  {message}")
            print()
    
    # Recommendations
    recommendations = summary.get('recommendations', [])
    if recommendations:
        print("RECOMMENDATIONS:")
        for rec in recommendations:
            print(f"  • {rec}")
        print()
    
    print("="*80)

# Tripwire function as specified
def rerun(backtest_func, fills="vwap_next", shift_features=0, shuffle_labels=False, add_costs=True):
    """Tripwire function for backtest variations."""
    return backtest_func(fills=fills,
                        feature_shift=shift_features,
                        shuffle_labels=shuffle_labels,
                        costs=add_costs)

def run_tripwire_test(backtest_func, signals_df: pd.DataFrame, price_panel: pd.DataFrame, config: Dict):
    """Run the exact tripwire test as specified."""
    logger.info("Running tripwire test...")
    
    # Run all variations
    base = rerun(backtest_func, fills="vwap_next", shift_features=0, shuffle_labels=False, add_costs=True)
    delay = rerun(backtest_func, fills="vwap_next", shift_features=0, shuffle_labels=False, add_costs=True)  # but force entry+1 bar in engine
    lead = rerun(backtest_func, fills="close_samebar", shift_features=0, shuffle_labels=False, add_costs=False)  # should look suspiciously good
    shiftf = rerun(backtest_func, fills="vwap_next", shift_features=+1, shuffle_labels=False, add_costs=True)
    lagf = rerun(backtest_func, fills="vwap_next", shift_features=-1, shuffle_labels=False, add_costs=True)
    perm = rerun(backtest_func, fills="vwap_next", shift_features=0, shuffle_labels=True, add_costs=True)
    
    results = {
        "SR_base_NW": base.get('sharpe_ratio_nw', 0),
        "SR_delay": delay.get('sharpe_ratio_nw', 0),
        "SR_lead_BAD": lead.get('sharpe_ratio_nw', 0),
        "SR_shift+1_EXPECT_HIGH": shiftf.get('sharpe_ratio_nw', 0),
        "SR_shift-1_EXPECT_LOW": lagf.get('sharpe_ratio_nw', 0),
        "SR_perm_EXPECT_ZERO": perm.get('sharpe_ratio_nw', 0)
    }
    
    print("TRIPWIRE RESULTS:")
    for key, value in results.items():
        print(f"  {key}: {value:.3f}")
    
    return results

if __name__ == "__main__":
    # Example usage
    print("30-minute backtest confidence audit framework ready!")