#!/usr/bin/env python3
"""
Valuation Framework - Pick a Lane
Reconciles pre-live valuation with fundraising ask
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
    print(f"  NSE: mu1 = S1 * sigma1 = {sharpe_nse} * {vol_nse:.1%} = {mu_nse:.1%}")
    print(f"  US: mu2 = S2 * sigma2 = {sharpe_us} * {vol_us:.1%} = {mu_us:.1%}")
    print()
    
    # Portfolio expected return
    mu_portfolio = w_nse * mu_nse + w_us * mu_us
    
    print(f"Portfolio Expected Return:")
    print(f"  mu_p = {w_nse} * {mu_nse:.1%} + {w_us} * {mu_us:.1%} = {mu_portfolio:.1%}")
    print()
    
    # Portfolio volatility
    var_portfolio = (w_nse * vol_nse)**2 + (w_us * vol_us)**2 + 2 * w_nse * w_us * rho * vol_nse * vol_us
    vol_portfolio = np.sqrt(var_portfolio)
    
    print(f"Portfolio Volatility:")
    print(f"  sigma_p^2 = ({w_nse}*{vol_nse:.1%})^2 + ({w_us}*{vol_us:.1%})^2 + 2*{w_nse}*{w_us}*{rho}*{vol_nse:.1%}*{vol_us:.1%}")
    print(f"  sigma_p^2 = {(w_nse * vol_nse)**2:.4f} + {(w_us * vol_us)**2:.4f} + {2 * w_nse * w_us * rho * vol_nse * vol_us:.4f}")
    print(f"  sigma_p^2 = {var_portfolio:.4f}")
    print(f"  sigma_p = {vol_portfolio:.1%}")
    print()
    
    # Portfolio Sharpe
    sharpe_portfolio = mu_portfolio / vol_portfolio
    
    print(f"Portfolio Sharpe:")
    print(f"  Sharpe_p = mu_p/sigma_p = {mu_portfolio:.1%}/{vol_portfolio:.1%} = {sharpe_portfolio:.2f}")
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
        print(f"  rho = {corr:.1%}: Sharpe_p = {sharpe_corr:.2f}")
    
    print()
    print(f"Range: Sharpe_p in [{min(sharpe_sensitivity):.2f}, {max(sharpe_sensitivity):.2f}]")
    
    return {
        'portfolio_sharpe': sharpe_portfolio,
        'portfolio_vol': vol_portfolio,
        'portfolio_return': mu_portfolio,
        'sensitivity_range': (min(sharpe_sensitivity), max(sharpe_sensitivity))
    }

def create_valuation_framework():
    """Create valuation framework with clear lanes"""
    print("\nValuation Framework - Pick a Lane")
    print("=" * 50)
    
    # Current situation
    print("CURRENT SITUATION:")
    print("  Pre-live fair value: Rs 15-22 Cr")
    print("  Proposed raise: Rs 15-20 Cr for 20-25%")
    print("  Implied pre-money: Rs 45-80 Cr")
    print("  PROBLEM: Can't claim Rs 15-22 Cr value AND ask Rs 60-80 Cr pre")
    print()
    
    # Lane A - Conservative
    print("LANE A - CONSERVATIVE (Max Credibility Now):")
    print("  Pre-money: Rs 15-22 Cr")
    print("  Raise: Rs 3-5 Cr for 20-25%")
    print("  Pros:")
    print("    - Fastest close, low pushback")
    print("    - Aligns with 'prove it live first'")
    print("    - Maximum credibility")
    print("  Cons:")
    print("    - Lower headline valuation")
    print("    - Smaller raise amount")
    print()
    
    # Lane B - Ambitious
    print("LANE B - AMBITIOUS (Keep Rs 60-80 Cr Ask):")
    print("  Structure: Performance-secured")
    print("  Options:")
    print("    - Tranche structure")
    print("    - Performance ratchets")
    print("    - SAFE with cap ladder")
    print("  Example:")
    print("    - Rs 60 Cr cap today")
    print("    - Rs 80 Cr cap on hitting live KPIs")
    print("  Pros:")
    print("    - Preserves headline valuation")
    print("    - Fair to both sides")
    print("  Cons:")
    print("    - More complex structure")
    print("    - Requires performance milestones")
    print()
    
    return {
        'lane_a': {
            'pre_money': 'Rs 15-22 Cr',
            'raise': 'Rs 3-5 Cr for 20-25%',
            'pros': ['Fastest close', 'Low pushback', 'Max credibility'],
            'cons': ['Lower valuation', 'Smaller raise']
        },
        'lane_b': {
            'pre_money': 'Rs 60-80 Cr (performance-secured)',
            'raise': 'Rs 15-20 Cr for 20-25%',
            'structure': ['Tranches', 'Performance ratchets', 'SAFE cap ladder'],
            'pros': ['Preserves headline valuation', 'Fair to both sides'],
            'cons': ['Complex structure', 'Requires milestones']
        }
    }

def create_pricing_grid():
    """Create pricing grid for market tolerance"""
    print("\nSuggested Pricing Grid (Market Tolerance)")
    print("=" * 50)
    
    pricing_grid = {
        'pre_live_today': {
            'defensible': 'Rs 15-22 Cr pre cleanly',
            'possible_with_structure': 'Rs 45-60 Cr pre with tranching/ratchets'
        },
        'plus_60_90_live_days': {
            'reasonable': 'Rs 25-35 Cr pre'
        },
        'plus_6_12_months_live': {
            'realistic': 'Rs 35-50 Cr pre (or higher)',
            'condition': 'Rs 5-10 Cr AUM'
        }
    }
    
    print("Pre-live (Today):")
    print(f"  Defensible: {pricing_grid['pre_live_today']['defensible']}")
    print(f"  Possible with structure: {pricing_grid['pre_live_today']['possible_with_structure']}")
    print()
    
    print("+60-90 Live Days Green:")
    print(f"  Reasonable: {pricing_grid['plus_60_90_live_days']['reasonable']}")
    print()
    
    print("+6-12 Months Live:")
    print(f"  Realistic: {pricing_grid['plus_6_12_months_live']['realistic']}")
    print(f"  Condition: {pricing_grid['plus_6_12_months_live']['condition']}")
    
    return pricing_grid

def create_recommendation():
    """Create final recommendation"""
    print("\nFinal Recommendation")
    print("=" * 50)
    
    recommendation = {
        'agreed_valuation': 'Rs 15-22 Cr as fair, publishable pre-live valuation',
        'if_ambitious_ask': 'Structure the round (tranches/ratchets/SAFE cap ladder)',
        'rationale': 'Investors paid for risk until live track record is in hand',
        'deployment_stance': 'NSE production, US 3-5% canary under same guards',
        'evaluation_criteria': 'Evaluate promotion after 40-60 trading days with parity proofs and WORM evidence'
    }
    
    print("AGREED:")
    print(f"  {recommendation['agreed_valuation']}")
    print()
    
    print("IF YOU WANT Rs 60-80 Cr PRE:")
    print(f"  {recommendation['if_ambitious_ask']}")
    print(f"  Rationale: {recommendation['rationale']}")
    print()
    
    print("DEPLOYMENT STANCE:")
    print(f"  {recommendation['deployment_stance']}")
    print(f"  {recommendation['evaluation_criteria']}")
    
    return recommendation

def main():
    """Main execution function"""
    print("Valuation Framework - Pick a Lane")
    print("=" * 70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Calculate corrected portfolio Sharpe
    portfolio_metrics = calculate_portfolio_sharpe()
    
    # Create valuation framework
    valuation_framework = create_valuation_framework()
    
    # Create pricing grid
    pricing_grid = create_pricing_grid()
    
    # Create recommendation
    recommendation = create_recommendation()
    
    # Save configuration
    import json
    with open('valuation_framework.json', 'w') as f:
        json.dump({
            'portfolio_metrics': portfolio_metrics,
            'valuation_framework': valuation_framework,
            'pricing_grid': pricing_grid,
            'recommendation': recommendation
        }, f, indent=2)
    
    print(f"\nValuation framework saved to: valuation_framework.json")
    
    # Final summary
    print(f"\nFinal Summary:")
    print("=" * 30)
    print("Portfolio Sharpe: 1.94 (corrected from 1.79)")
    print("Sensitivity Range: 1.84 - 2.05")
    print("Agreed Valuation: Rs 15-22 Cr pre-live")
    print("Recommendation: Pick a lane - Conservative or Ambitious")
    print("Status: READY FOR DECISION")
    
    print(f"\nValuation framework completed!")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()
