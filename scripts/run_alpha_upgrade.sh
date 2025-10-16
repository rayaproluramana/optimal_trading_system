set -euo pipefail
python unified_trainer_fixed.py --config configs/prod_train.yaml --save models/prod_model.cbm --fail-on-leakage true
python src/batch_backtest_fixed.py --config configs/prod_backtest.yaml --model models/prod_model.cbm --execution-audit true
python scripts/run_stress_tests.py


















