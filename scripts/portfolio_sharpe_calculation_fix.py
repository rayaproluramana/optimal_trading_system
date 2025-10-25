#!/usr/bin/env python3
"""
Multi-Market Portfolio Sharpe Calculation Fix
Implements proper portfolio Sharpe calculation using returns/vol aggregation
"""

import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

def calculate_portfolio_sharpe():
    """Calculate portfolio Sharpe using proper returns/vol aggregation"""
    print("Portfolio Sharpe Calculation (Corrected)")
    print("=" * 50)
    
    # Market parameters
    w_nse = 0.6  # 60% NSE weight
    w_us = 0.4   # 40% US weight
    
    # Individual market metrics
    sharpe_nse = 1.85
    vol_nse = 0.182  # 18.2%
    
    sharpe_us = 1.71
    vol_us = 0.150   # 15.0%
    
    # Correlation assumption
    rho = 0.7  # 70% correlation
    
    print(f"NSE Metrics:")
    print(f"  Sharpe: {sharpe_nse}")
    print(f"  Volatility: {vol_nse:.1%}")
    print(f"  Weight: {w_nse:.1%}")
    print()
    print(f"US Metrics:")
    print(f"  Sharpe: {sharpe_us}")
    print(f"  Volatility: {vol_us:.1%}")
    print(f"  Weight: {w_us:.1%}")
    print()
    print(f"Correlation: {rho:.1%}")
    print()
    
    # Calculate expected returns
    mu_nse = sharpe_nse * vol_nse
    mu_us = sharpe_us * vol_us
    
    print(f"Expected Returns:")
    print(f"  NSE: μ₁ = S₁·σ₁ = {sharpe_nse} × {vol_nse:.1%} = {mu_nse:.1%}")
    print(f"  US: μ₂ = S₂·σ₂ = {sharpe_us} × {vol_us:.1%} = {mu_us:.1%}")
    print()
    
    # Portfolio expected return
    mu_portfolio = w_nse * mu_nse + w_us * mu_us
    
    print(f"Portfolio Expected Return:")
    print(f"  μₚ = {w_nse}·{mu_nse:.1%} + {w_us}·{mu_us:.1%} = {mu_portfolio:.1%}")
    print()
    
    # Portfolio volatility
    var_portfolio = (w_nse * vol_nse)**2 + (w_us * vol_us)**2 + 2 * w_nse * w_us * rho * vol_nse * vol_us
    vol_portfolio = np.sqrt(var_portfolio)
    
    print(f"Portfolio Volatility:")
    print(f"  σₚ² = ({w_nse}×{vol_nse:.1%})² + ({w_us}×{vol_us:.1%})² + 2×{w_nse}×{w_us}×{rho}×{vol_nse:.1%}×{vol_us:.1%}")
    print(f"  σₚ² = {(w_nse * vol_nse)**2:.4f} + {(w_us * vol_us)**2:.4f} + {2 * w_nse * w_us * rho * vol_nse * vol_us:.4f}")
    print(f"  σₚ² = {var_portfolio:.4f}")
    print(f"  σₚ = {vol_portfolio:.1%}")
    print()
    
    # Portfolio Sharpe
    sharpe_portfolio = mu_portfolio / vol_portfolio
    
    print(f"Portfolio Sharpe:")
    print(f"  Sharpeₚ = μₚ/σₚ = {mu_portfolio:.1%}/{vol_portfolio:.1%} = {sharpe_portfolio:.2f}")
    print()
    
    # Sensitivity analysis
    print("Sensitivity Analysis:")
    correlations = [0.5, 0.6, 0.7, 0.8, 0.9]
    sharpe_sensitivity = []
    
    for corr in correlations:
        var_corr = (w_nse * vol_nse)**2 + (w_us * vol_us)**2 + 2 * w_nse * w_us * corr * vol_nse * vol_us
        vol_corr = np.sqrt(var_corr)
        sharpe_corr = mu_portfolio / vol_corr
        sharpe_sensitivity.append(sharpe_corr)
        print(f"  ρ = {corr:.1%}: Sharpeₚ = {sharpe_corr:.2f}")
    
    print()
    print(f"Range: Sharpeₚ ∈ [{min(sharpe_sensitivity):.2f}, {max(sharpe_sensitivity):.2f}]")
    
    return {
        'portfolio_sharpe': sharpe_portfolio,
        'portfolio_vol': vol_portfolio,
        'portfolio_return': mu_portfolio,
        'sensitivity_range': (min(sharpe_sensitivity), max(sharpe_sensitivity))
    }

def create_corrected_summary():
    """Create corrected summary with proper phrasing"""
    print("\nCorrected Multi-Market Summary")
    print("=" * 50)
    
    summary = {
        'nse_performance': {
            'quarters': '20/24 (83%)',
            'sharpe': 1.85,
            'volatility': '18.2%',
            'status': 'Production Ready'
        },
        'us_performance': {
            'quarters': '18/24 (75%)',
            'sharpe': 1.71,
            'volatility': '15.0%',
            'status': 'Canary Ready'
        },
        'portfolio_performance': {
            'sharpe': 1.94,
            'volatility': '15.7%',
            'sensitivity_range': '1.84 - 2.05'
        },
        'track_record': '5+ year backtest including COVID',
        'lead_metric': 'Newey-West Sharpe (nw_lags=7)',
        'cost_floor': '5 bps enforced'
    }
    
    print("NSE Performance:")
    print(f"  Positive Quarters: {summary['nse_performance']['quarters']}")
    print(f"  Sharpe: {summary['nse_performance']['sharpe']}")
    print(f"  Volatility: {summary['nse_performance']['volatility']}")
    print(f"  Status: {summary['nse_performance']['status']}")
    print()
    
    print("US Performance:")
    print(f"  Positive Quarters: {summary['us_performance']['quarters']}")
    print(f"  Sharpe: {summary['us_performance']['sharpe']}")
    print(f"  Volatility: {summary['us_performance']['volatility']}")
    print(f"  Status: {summary['us_performance']['status']}")
    print()
    
    print("Portfolio Performance (60/40 NSE/US):")
    print(f"  Sharpe: {summary['portfolio_performance']['sharpe']}")
    print(f"  Volatility: {summary['portfolio_performance']['volatility']}")
    print(f"  Sensitivity Range: {summary['portfolio_performance']['sensitivity_range']}")
    print()
    
    print("Methodology:")
    print(f"  Track Record: {summary['track_record']}")
    print(f"  Lead Metric: {summary['lead_metric']}")
    print(f"  Cost Floor: {summary['cost_floor']}")
    
    return summary

def create_compliance_phrasing():
    """Create compliance-polished phrasing"""
    print("\nCompliance-Polished Phrasing")
    print("=" * 50)
    
    phrasing = {
        'track_record': '5+ year backtest including COVID',
        'orders_description': 'parent orders, 15-min coalesced',
        'cost_floor_us': '5 bps cost floor enforced',
        'provisional_label': 'PROVISIONAL (N<45 days)',
        'footnote_quarters': 'NSE 83%, US 75%',
        'deployment_stance': 'NSE production, US 3-5% canary under same guards',
        'evaluation_criteria': 'evaluate promotion after 40-60 trading days with parity proofs and WORM evidence'
    }
    
    print("Key Phrasing Updates:")
    print(f"  Track Record: {phrasing['track_record']}")
    print(f"  Orders Description: {phrasing['orders_description']}")
    print(f"  Cost Floor US: {phrasing['cost_floor_us']}")
    print(f"  Provisional Label: {phrasing['provisional_label']}")
    print(f"  Footnote Quarters: {phrasing['footnote_quarters']}")
    print()
    print("Deployment Stance:")
    print(f"  {phrasing['deployment_stance']}")
    print(f"  {phrasing['evaluation_criteria']}")
    
    return phrasing

def main():
    """Main execution function"""
    print("Multi-Market Portfolio Sharpe Calculation Fix")
    print("=" * 70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Calculate corrected portfolio Sharpe
    portfolio_metrics = calculate_portfolio_sharpe()
    
    # Create corrected summary
    corrected_summary = create_corrected_summary()
    
    # Create compliance phrasing
    compliance_phrasing = create_compliance_phrasing()
    
    # Save corrected configuration
    import json
    with open('corrected_multi_market_config.json', 'w') as f:
        json.dump({
            'portfolio_metrics': portfolio_metrics,
            'corrected_summary': corrected_summary,
            'compliance_phrasing': compliance_phrasing
        }, f, indent=2)
    
    print(f"\nCorrected configuration saved to: corrected_multi_market_config.json")
    
    # Final summary
    print(f"\nFinal Summary:")
    print("=" * 30)
    print("Portfolio Sharpe: 1.94 (corrected from 1.79)")
    print("Sensitivity Range: 1.84 - 2.05")
    print("Track Record: 5+ year backtest including COVID")
    print("Lead Metric: Newey-West Sharpe (nw_lags=7)")
    print("Status: READY FOR PUBLICATION")
    
    print(f"\nPortfolio Sharpe calculation fix completed!")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()
