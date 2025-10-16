# Optimal Trading System

A streamlined, production-ready trading system containing only the essential components for algorithmic trading.

## 📁 Directory Structure

```
optimal_trading_system/
├── core_functionality/     # Core trading logic and algorithms
├── scripts/               # Execution scripts and automation
├── data/                  # Historical market data files
├── config/                # Configuration files
├── models/                # Trained ML models and calibration
├── logs/                  # System logs (auto-created)
├── artifacts/             # Generated outputs and cache
├── cache/                 # Data caching directory
├── requirements.txt       # Python dependencies
├── pyproject.toml         # Project configuration
└── README.md             # This file
```

## 🚀 Quick Start

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set Environment Variables:**
   ```bash
   export REQUIRE_REAL=1
   export PRODUCTION_ENV=1
   export DISABLE_MOCK_DATA=1
   ```

3. **Run Basic Trading System:**
   ```bash
   python core_functionality/unified_trading_system.py
   ```

## 📊 Key Features

- **Real Data Only**: No mock/synthetic data allowed
- **Production Ready**: Comprehensive error handling and monitoring
- **ML Ensemble**: Multiple trained models with calibration
- **Technical Analysis**: Advanced TA indicators and pattern detection
- **Risk Management**: Built-in position sizing and risk controls
- **Backtesting**: Comprehensive backtesting framework

## 🔧 Core Components

### Core Functionality
- `unified_trading_system.py` - Main trading system
- `real_data_adapter.py` - Real market data integration
- `unified_technical_screener.py` - Technical analysis engine
- `portfolio_construction_fix.py` - Portfolio management

### Scripts
- `run_configurable_backtest.py` - Backtesting execution
- `generate_live_signals.py` - Live signal generation
- `daily_controllers.py` - Daily trading operations

### Data
- `prices.parquet` - Historical price data
- `comprehensive_returns.parquet` - Return calculations
- `matching_returns.parquet` - Matched return data

### Models
- Individual stock models (`.joblib` files)
- Calibration models (`.pkl` files)
- Ensemble models in `registry/` directory

## ⚙️ Configuration

Key configuration files:
- `config/app.yaml` - Main application settings
- `config/real_data_config.yaml` - Real data enforcement
- `config/trading_config.yaml` - Trading parameters

## 📈 External Dependencies

- **Data Sources**: Yahoo Finance (primary), Alpha Vantage (backup)
- **ML Libraries**: LightGBM, XGBoost, CatBoost, Scikit-learn
- **Database**: MySQL (optional)
- **Python**: 3.10+ required

## 🔒 Production Safety

- Real data enforcement with no fallbacks
- Comprehensive error handling
- Production monitoring and alerting
- Risk management controls
- Audit trails and logging

## 📝 Usage Examples

### Run Backtest
```bash
python scripts/run_configurable_backtest.py --config config/trading_config.yaml
```

### Generate Live Signals
```bash
python scripts/generate_live_signals.py --mode live
```

### Daily Operations
```bash
python scripts/daily_controllers.py --mode production
```

## 🚨 Important Notes

- This system requires **real market data** - it will fail if mock data is detected
- Ensure internet connectivity for real-time data access
- Set up proper environment variables for production use
- Monitor logs in the `logs/` directory for system health

## 📞 Support

For issues or questions, refer to the original progressive_trading_system documentation or contact the development team.
