"""
Backtest Configuration
=====================
Configuration parameters for backtesting and portfolio management.
"""

# Rebalancing
REBALANCE = "daily"
EQUAL_WEIGHT = True
MAX_DAILY_TURNOVER = 0.8

# Transaction costs
EST_COST_BPS = 5  # 5 basis points

# Cross-sectional standardization
CS_STD_EPS = 1e-12  # Minimum cross-sectional standard deviation

# Position sizing
POSITION_CONFIG = {
    'max_position_pct': 0.1,  # 10% max per position
    'max_gross_exposure': 1.0,  # 100% max gross exposure
    'min_trade_size': 1000,  # Minimum trade size in currency
    'rebalance_threshold': 0.05  # 5% threshold for rebalancing
}

# Risk management
RISK_CONFIG = {
    'max_drawdown': 0.15,  # 15% max drawdown
    'vol_target': 0.12,  # 12% target volatility
    'correlation_limit': 0.7  # Max correlation between positions
}

# Performance monitoring
PERFORMANCE_CONFIG = {
    'benchmark': 'NIFTY50',
    'risk_free_rate': 0.06,  # 6% risk-free rate
    'lookback_periods': [30, 90, 252]  # 1M, 3M, 1Y
}

# Database persistence
DB_CONFIG = {
    'enabled': True,
    'persist_decisions': True,
    'persist_trades': True,
    'persist_daily_pnl': True
}

# Logging and diagnostics
LOGGING_CONFIG = {
    'level': 'INFO',
    'log_predictions': True,
    'log_trades': True,
    'log_performance': True
}







