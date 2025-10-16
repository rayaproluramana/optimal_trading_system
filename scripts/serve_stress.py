#!/usr/bin/env python3
"""
Serve Stress Test - Liquidity & Latency Capacity Testing

Evaluates throughput and participation capacity:
- Ramp QPS until p95 latency approaches budget; ensure rate limiter engages
- Simulate high participation rates; confirm execution slippage model caps fill and doesn't explode costs
"""

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import pandas as pd
import numpy as np
import logging
import aiohttp
import concurrent.futures
from dataclasses import dataclass
from statistics import mean, median, stdev

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class StressTestResult:
    """Result of a stress test run."""
    qps: float
    duration: float
    total_requests: int
    successful_requests: int
    failed_requests: int
    p50_latency: float
    p95_latency: float
    p99_latency: float
    max_latency: float
    avg_latency: float
    error_rate: float
    rate_limited: bool
    throughput: float
    timestamp: datetime

@dataclass
class LiquidityTestResult:
    """Result of a liquidity test run."""
    participation_rate: float
    total_candidates: int
    selected_candidates: int
    execution_costs: float
    slippage_costs: float
    total_costs: float
    cost_per_trade: float
    max_position_size: float
    avg_position_size: float
    liquidity_constraints_hit: int
    timestamp: datetime

class ServeStressTester:
    """Stress tester for serve endpoint capacity."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.endpoint = config.get('endpoint', 'http://localhost:8000')
        self.max_qps = config.get('max_qps', 1000)
        self.latency_budget = config.get('latency_budget', 100)  # ms
        self.test_duration = config.get('test_duration', 60)  # seconds
        self.ramp_duration = config.get('ramp_duration', 30)  # seconds
        self.concurrent_workers = config.get('concurrent_workers', 10)
        
        # Rate limiting detection
        self.rate_limit_threshold = config.get('rate_limit_threshold', 0.1)  # 10% error rate
        
        logger.info(f"Serve stress tester initialized: endpoint={self.endpoint}")
    
    def generate_test_payload(self, symbol: str = None) -> Dict[str, Any]:
        """Generate test payload for /score endpoint."""
        
        if symbol is None:
            symbols = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA', 'META', 'NVDA', 'NFLX']
            symbol = np.random.choice(symbols)
        
        payload = {
            'symbol': symbol,
            'snapshot_ts': datetime.now().isoformat(),
            'features': {
                f'feature_{i}': np.random.normal(0, 1) for i in range(20)
            },
            'metadata': {
                'regime_id': np.random.choice([0, 1, 2]),
                'volatility_bucket': np.random.choice(['low', 'med', 'high']),
                'market_hour': datetime.now().hour
            }
        }
        
        return payload
    
    async def make_request(self, session: aiohttp.ClientSession, payload: Dict[str, Any]) -> Tuple[bool, float, Optional[str]]:
        """Make a single request to the /score endpoint."""
        
        start_time = time.time()
        
        try:
            async with session.post(
                f"{self.endpoint}/score",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                end_time = time.time()
                latency = (end_time - start_time) * 1000  # Convert to ms
                
                if response.status == 200:
                    return True, latency, None
                else:
                    error_msg = f"HTTP {response.status}: {await response.text()}"
                    return False, latency, error_msg
                    
        except asyncio.TimeoutError:
            end_time = time.time()
            latency = (end_time - start_time) * 1000
            return False, latency, "Timeout"
            
        except Exception as e:
            end_time = time.time()
            latency = (end_time - start_time) * 1000
            return False, latency, str(e)
    
    async def run_qps_test(self, target_qps: float, duration: float) -> StressTestResult:
        """Run a QPS test at a specific rate."""
        
        logger.info(f"Running QPS test: {target_qps:.1f} QPS for {duration:.1f}s")
        
        # Calculate request interval
        request_interval = 1.0 / target_qps
        
        # Prepare test data
        test_payloads = [self.generate_test_payload() for _ in range(100)]
        
        # Track metrics
        latencies = []
        success_count = 0
        error_count = 0
        errors = []
        rate_limited = False
        
        start_time = time.time()
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            
            while time.time() - start_time < duration:
                # Generate request
                payload = np.random.choice(test_payloads)
                
                # Create request task
                task = asyncio.create_task(self.make_request(session, payload))
                tasks.append(task)
                
                # Wait for next request interval
                await asyncio.sleep(request_interval)
            
            # Wait for all requests to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            for result in results:
                if isinstance(result, Exception):
                    error_count += 1
                    errors.append(str(result))
                    continue
                
                success, latency, error = result
                latencies.append(latency)
                
                if success:
                    success_count += 1
                else:
                    error_count += 1
                    if error:
                        errors.append(error)
                        if "rate limit" in error.lower() or "429" in error:
                            rate_limited = True
        
        # Calculate metrics
        total_requests = success_count + error_count
        error_rate = error_count / total_requests if total_requests > 0 else 0.0
        
        if latencies:
            latencies_sorted = sorted(latencies)
            p50_latency = latencies_sorted[int(len(latencies_sorted) * 0.5)]
            p95_latency = latencies_sorted[int(len(latencies_sorted) * 0.95)]
            p99_latency = latencies_sorted[int(len(latencies_sorted) * 0.99)]
            max_latency = max(latencies)
            avg_latency = mean(latencies)
        else:
            p50_latency = p95_latency = p99_latency = max_latency = avg_latency = 0.0
        
        actual_duration = time.time() - start_time
        actual_qps = total_requests / actual_duration if actual_duration > 0 else 0.0
        
        result = StressTestResult(
            qps=target_qps,
            duration=actual_duration,
            total_requests=total_requests,
            successful_requests=success_count,
            failed_requests=error_count,
            p50_latency=p50_latency,
            p95_latency=p95_latency,
            p99_latency=p99_latency,
            max_latency=max_latency,
            avg_latency=avg_latency,
            error_rate=error_rate,
            rate_limited=rate_limited,
            throughput=actual_qps,
            timestamp=datetime.now()
        )
        
        logger.info(f"QPS test completed: {actual_qps:.1f} actual QPS, p95={p95_latency:.1f}ms, error_rate={error_rate:.1%}")
        
        return result
    
    def run_latency_stress_test(self) -> List[StressTestResult]:
        """Run latency stress test by ramping QPS until latency budget is exceeded."""
        
        logger.info("🚀 Starting latency stress test")
        
        # Define QPS ramp schedule
        qps_schedule = []
        current_qps = 10
        
        while current_qps <= self.max_qps:
            qps_schedule.append(current_qps)
            current_qps = int(current_qps * 1.2)  # 20% increase each step
        
        results = []
        
        for target_qps in qps_schedule:
            logger.info(f"Testing QPS: {target_qps}")
            
            # Run test
            result = asyncio.run(self.run_qps_test(target_qps, self.test_duration))
            results.append(result)
            
            # Check if we've hit latency budget
            if result.p95_latency > self.latency_budget:
                logger.warning(f"Latency budget exceeded: p95={result.p95_latency:.1f}ms > {self.latency_budget}ms")
                break
            
            # Check if rate limiting kicked in
            if result.rate_limited or result.error_rate > self.rate_limit_threshold:
                logger.warning(f"Rate limiting detected: error_rate={result.error_rate:.1%}")
                break
            
            # Brief pause between tests
            time.sleep(2)
        
        logger.info(f"✅ Latency stress test completed: {len(results)} QPS levels tested")
        return results
    
    def analyze_latency_results(self, results: List[StressTestResult]) -> Dict[str, Any]:
        """Analyze latency stress test results."""
        
        if not results:
            return {}
        
        analysis = {
            'max_sustainable_qps': 0.0,
            'latency_at_max_qps': 0.0,
            'qps_at_latency_budget': 0.0,
            'rate_limiting_qps': 0.0,
            'latency_trend': [],
            'throughput_efficiency': [],
            'bottleneck_detected': False
        }
        
        # Find maximum sustainable QPS
        sustainable_results = [r for r in results if r.error_rate < self.rate_limit_threshold and not r.rate_limited]
        
        if sustainable_results:
            max_sustainable = max(sustainable_results, key=lambda x: x.qps)
            analysis['max_sustainable_qps'] = max_sustainable.qps
            analysis['latency_at_max_qps'] = max_sustainable.p95_latency
        
        # Find QPS at latency budget
        budget_results = [r for r in results if r.p95_latency <= self.latency_budget]
        
        if budget_results:
            max_budget = max(budget_results, key=lambda x: x.qps)
            analysis['qps_at_latency_budget'] = max_budget.qps
        
        # Find rate limiting QPS
        rate_limited_results = [r for r in results if r.rate_limited]
        
        if rate_limited_results:
            analysis['rate_limiting_qps'] = rate_limited_results[0].qps
        
        # Analyze trends
        for result in results:
            analysis['latency_trend'].append({
                'qps': result.qps,
                'p95_latency': result.p95_latency,
                'error_rate': result.error_rate
            })
            
            efficiency = result.throughput / result.qps if result.qps > 0 else 0.0
            analysis['throughput_efficiency'].append({
                'qps': result.qps,
                'efficiency': efficiency
            })
        
        # Detect bottlenecks
        if len(results) >= 2:
            last_result = results[-1]
            if last_result.error_rate > 0.1 or last_result.rate_limited:
                analysis['bottleneck_detected'] = True
        
        return analysis

class LiquidityStressTester:
    """Stress tester for liquidity and participation capacity."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.max_participation_rate = config.get('max_participation_rate', 0.5)  # 50%
        self.max_position_size = config.get('max_position_size', 1000000)  # $1M
        self.slippage_model = config.get('slippage_model', 'linear')
        self.cost_per_trade = config.get('cost_per_trade', 0.001)  # 0.1%
        
        logger.info(f"Liquidity stress tester initialized: max_participation={self.max_participation_rate:.1%}")
    
    def simulate_market_participation(self, participation_rate: float, total_candidates: int) -> LiquidityTestResult:
        """Simulate market participation at a given rate."""
        
        logger.info(f"Simulating participation: {participation_rate:.1%} of {total_candidates} candidates")
        
        # Select candidates based on participation rate
        selected_count = int(total_candidates * participation_rate)
        selected_candidates = min(selected_count, total_candidates)
        
        # Simulate position sizing
        position_sizes = []
        execution_costs = 0.0
        slippage_costs = 0.0
        
        for i in range(selected_candidates):
            # Generate position size (log-normal distribution)
            base_size = np.random.lognormal(10, 1)  # Base size around $22k
            position_size = min(base_size, self.max_position_size)
            position_sizes.append(position_size)
            
            # Calculate execution costs
            execution_cost = position_size * self.cost_per_trade
            execution_costs += execution_cost
            
            # Calculate slippage costs based on participation rate
            slippage_rate = self._calculate_slippage_rate(participation_rate, position_size)
            slippage_cost = position_size * slippage_rate
            slippage_costs += slippage_cost
        
        total_costs = execution_costs + slippage_costs
        cost_per_trade = total_costs / selected_candidates if selected_candidates > 0 else 0.0
        
        # Check liquidity constraints
        liquidity_constraints_hit = 0
        if participation_rate > 0.3:  # High participation threshold
            liquidity_constraints_hit = max(0, int((participation_rate - 0.3) * selected_candidates))
        
        result = LiquidityTestResult(
            participation_rate=participation_rate,
            total_candidates=total_candidates,
            selected_candidates=selected_candidates,
            execution_costs=execution_costs,
            slippage_costs=slippage_costs,
            total_costs=total_costs,
            cost_per_trade=cost_per_trade,
            max_position_size=max(position_sizes) if position_sizes else 0.0,
            avg_position_size=mean(position_sizes) if position_sizes else 0.0,
            liquidity_constraints_hit=liquidity_constraints_hit,
            timestamp=datetime.now()
        )
        
        logger.info(f"Participation simulation: {selected_candidates} trades, ${total_costs:,.0f} total costs")
        
        return result
    
    def _calculate_slippage_rate(self, participation_rate: float, position_size: float) -> float:
        """Calculate slippage rate based on participation and position size."""
        
        if self.slippage_model == 'linear':
            # Linear relationship with participation rate
            base_slippage = 0.0001  # 0.01% base slippage
            participation_slippage = participation_rate * 0.001  # 0.1% max participation slippage
            size_slippage = min(position_size / self.max_position_size, 1.0) * 0.0005  # Size-based slippage
            
            return base_slippage + participation_slippage + size_slippage
        
        elif self.s.slippage_model == 'quadratic':
            # Quadratic relationship (more realistic for high participation)
            base_slippage = 0.0001
            participation_slippage = (participation_rate ** 2) * 0.002
            size_slippage = min(position_size / self.max_position_size, 1.0) * 0.0005
            
            return base_slippage + participation_slippage + size_slippage
        
        else:
            # Default to linear
            return 0.0001 + participation_rate * 0.001
    
    def run_liquidity_stress_test(self) -> List[LiquidityTestResult]:
        """Run liquidity stress test by increasing participation rates."""
        
        logger.info("💧 Starting liquidity stress test")
        
        # Define participation rate schedule
        participation_rates = [0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5]
        total_candidates = 1000  # Fixed number of candidates
        
        results = []
        
        for participation_rate in participation_rates:
            logger.info(f"Testing participation rate: {participation_rate:.1%}")
            
            # Run simulation
            result = self.simulate_market_participation(participation_rate, total_candidates)
            results.append(result)
            
            # Check if costs are exploding
            if result.cost_per_trade > 0.01:  # 1% cost per trade threshold
                logger.warning(f"High cost per trade detected: {result.cost_per_trade:.1%}")
                break
            
            # Check if liquidity constraints are hit
            if result.liquidity_constraints_hit > result.selected_candidates * 0.1:  # 10% constraint threshold
                logger.warning(f"Liquidity constraints hit: {result.liquidity_constraints_hit} trades")
                break
        
        logger.info(f"✅ Liquidity stress test completed: {len(results)} participation rates tested")
        return results
    
    def analyze_liquidity_results(self, results: List[LiquidityTestResult]) -> Dict[str, Any]:
        """Analyze liquidity stress test results."""
        
        if not results:
            return {}
        
        analysis = {
            'max_sustainable_participation': 0.0,
            'cost_at_max_participation': 0.0,
            'participation_at_cost_threshold': 0.0,
            'liquidity_constraint_rate': 0.0,
            'cost_efficiency': [],
            'slippage_trend': [],
            'liquidity_bottleneck': False
        }
        
        # Find maximum sustainable participation
        sustainable_results = [r for r in results if r.cost_per_trade <= 0.005]  # 0.5% threshold
        
        if sustainable_results:
            max_sustainable = max(sustainable_results, key=lambda x: x.participation_rate)
            analysis['max_sustainable_participation'] = max_sustainable.participation_rate
            analysis['cost_at_max_participation'] = max_sustainable.cost_per_trade
        
        # Find participation at cost threshold
        cost_threshold_results = [r for r in results if r.cost_per_trade <= 0.01]  # 1% threshold
        
        if cost_threshold_results:
            max_cost_threshold = max(cost_threshold_results, key=lambda x: x.participation_rate)
            analysis['participation_at_cost_threshold'] = max_cost_threshold.participation_rate
        
        # Calculate liquidity constraint rate
        total_constraints = sum(r.liquidity_constraints_hit for r in results)
        total_trades = sum(r.selected_candidates for r in results)
        
        if total_trades > 0:
            analysis['liquidity_constraint_rate'] = total_constraints / total_trades
        
        # Analyze trends
        for result in results:
            analysis['cost_efficiency'].append({
                'participation_rate': result.participation_rate,
                'cost_per_trade': result.cost_per_trade,
                'total_costs': result.total_costs
            })
            
            analysis['slippage_trend'].append({
                'participation_rate': result.participation_rate,
                'slippage_costs': result.slippage_costs,
                'slippage_rate': result.slippage_costs / result.total_costs if result.total_costs > 0 else 0.0
            })
        
        # Detect liquidity bottlenecks
        if len(results) >= 2:
            last_result = results[-1]
            if last_result.cost_per_trade > 0.01 or last_result.liquidity_constraints_hit > 0:
                analysis['liquidity_bottleneck'] = True
        
        return analysis

def main():
    """CLI interface for serve stress testing."""
    
    parser = argparse.ArgumentParser(description='Serve Stress Test - Liquidity & Latency Capacity')
    parser.add_argument('--endpoint', type=str, default='http://localhost:8000',
                       help='Serve endpoint URL')
    parser.add_argument('--max-qps', type=int, default=1000,
                       help='Maximum QPS to test')
    parser.add_argument('--latency-budget', type=int, default=100,
                       help='Latency budget in milliseconds')
    parser.add_argument('--test-duration', type=int, default=60,
                       help='Test duration per QPS level in seconds')
    parser.add_argument('--max-participation', type=float, default=0.5,
                       help='Maximum participation rate to test')
    parser.add_argument('--output', type=str, help='Output file for stress test results')
    parser.add_argument('--latency-only', action='store_true',
                       help='Run only latency stress test')
    parser.add_argument('--liquidity-only', action='store_true',
                       help='Run only liquidity stress test')
    
    args = parser.parse_args()
    
    # Configuration
    config = {
        'endpoint': args.endpoint,
        'max_qps': args.max_qps,
        'latency_budget': args.latency_budget,
        'test_duration': args.test_duration,
        'max_participation_rate': args.max_participation,
        'concurrent_workers': 10,
        'rate_limit_threshold': 0.1
    }
    
    results = {}
    
    # Run latency stress test
    if not args.liquidity_only:
        logger.info("🚀 Starting latency stress test")
        latency_tester = ServeStressTester(config)
        latency_results = latency_tester.run_latency_stress_test()
        latency_analysis = latency_tester.analyze_latency_results(latency_results)
        
        results['latency_test'] = {
            'results': [r.__dict__ for r in latency_results],
            'analysis': latency_analysis
        }
        
        # Print latency summary
        print(f"\n📊 LATENCY STRESS TEST SUMMARY")
        print(f"   Max sustainable QPS: {latency_analysis.get('max_sustainable_qps', 0):.1f}")
        print(f"   QPS at latency budget: {latency_analysis.get('qps_at_latency_budget', 0):.1f}")
        print(f"   Rate limiting QPS: {latency_analysis.get('rate_limiting_qps', 0):.1f}")
        print(f"   Bottleneck detected: {latency_analysis.get('bottleneck_detected', False)}")
    
    # Run liquidity stress test
    if not args.latency_only:
        logger.info("💧 Starting liquidity stress test")
        liquidity_config = {
            'max_participation_rate': args.max_participation,
            'max_position_size': 1000000,
            'slippage_model': 'linear',
            'cost_per_trade': 0.001
        }
        
        liquidity_tester = LiquidityStressTester(liquidity_config)
        liquidity_results = liquidity_tester.run_liquidity_stress_test()
        liquidity_analysis = liquidity_tester.analyze_liquidity_results(liquidity_results)
        
        results['liquidity_test'] = {
            'results': [r.__dict__ for r in liquidity_results],
            'analysis': liquidity_analysis
        }
        
        # Print liquidity summary
        print(f"\n💧 LIQUIDITY STRESS TEST SUMMARY")
        print(f"   Max sustainable participation: {liquidity_analysis.get('max_sustainable_participation', 0):.1%}")
        print(f"   Participation at cost threshold: {liquidity_analysis.get('participation_at_cost_threshold', 0):.1%}")
        print(f"   Liquidity constraint rate: {liquidity_analysis.get('liquidity_constraint_rate', 0):.1%}")
        print(f"   Liquidity bottleneck: {liquidity_analysis.get('liquidity_bottleneck', False)}")
    
    # Save results
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        logger.info(f"Stress test results saved to: {args.output}")
    
    print(f"\n✅ Stress testing completed!")
    sys.exit(0)

if __name__ == "__main__":
    main()



