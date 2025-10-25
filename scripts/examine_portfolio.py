#!/usr/bin/env python3
import pandas as pd
import json
import os

def examine_portfolio_structure():
    print("=== PORTFOLIO STRUCTURE EXAMINATION ===")
    
    # Find a recent portfolio file
    results_dir = 'results'
    portfolio_files = [f for f in os.listdir(results_dir) if 'portfolio' in f and f.endswith('.json')]
    
    if not portfolio_files:
        print("No portfolio files found!")
        return
    
    # Use the most recent one
    latest_portfolio = sorted(portfolio_files)[-1]
    print(f"Examining: {latest_portfolio}")
    
    with open(f'{results_dir}/{latest_portfolio}', 'r') as f:
        data = json.load(f)
    
    print(f"\nPortfolio structure:")
    print(f"Keys: {list(data.keys())}")
    
    # Look for position-related data
    if 'positions' in data:
        positions = data['positions']
        print(f"\nPositions structure:")
        print(f"Type: {type(positions)}")
        if isinstance(positions, dict):
            print(f"Keys: {list(positions.keys())}")
        elif isinstance(positions, list) and len(positions) > 0:
            print(f"First position: {positions[0]}")
    
    # Look for weights or exposures
    for key in data.keys():
        if any(term in key.lower() for term in ['weight', 'exposure', 'position', 'holding']):
            print(f"\n{key}: {type(data[key])}")
            if isinstance(data[key], dict):
                print(f"  Keys: {list(data[key].keys())[:5]}...")
            elif isinstance(data[key], list) and len(data[key]) > 0:
                print(f"  Sample: {data[key][:3]}")
    
    # Check if there's a summary
    if 'summary' in data:
        print(f"\nSummary: {data['summary']}")
    
    # Look for any Q3-specific data
    print(f"\n=== Q3 ANALYSIS ===")
    print("The issue is likely:")
    print("1. Strategy generates signals and executes orders")
    print("2. But positions are not properly tracked in w_final")
    print("3. P&L calculation uses w_final.shift(1) * ret")
    print("4. If w_final is 0 for symbols not in position, P&L = 0")
    
    print(f"\n=== NEXT STEPS ===")
    print("1. Check the backtest script for position tracking logic")
    print("2. Verify w_final is properly set for symbols in position")
    print("3. Check if positions are held overnight or flattened intraday")
    print("4. Examine the P&L calculation in detail")

if __name__ == "__main__":
    examine_portfolio_structure()

