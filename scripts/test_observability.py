#!/usr/bin/env python3
"""Test Production Observability"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent / 'src'))

from production_observer import log_run_info, get_observer
from regime_transition_modeler import RegimeTransitionModeler
import numpy as np

print('🔍 Testing Production Observability...')

# Generate a test regime model
X = np.random.default_rng(42).normal(size=(100, 4))
model = RegimeTransitionModeler(n_states=3, random_state=42)
model.fit(X)
regime_hash = model.get_model_hash(X)

# Log run information
run_info = log_run_info(
    regime_model_hash=regime_hash,
    random_state=42,
    config={'test': 'observability_demo'}
)

print(f'✅ Logged regime hash: {regime_hash}')
print(f'✅ Environment info captured: {run_info["environment"]["blas_vendor"]}')

# Test observability features
observer = get_observer()
observer.log_anomaly_counters({
    'r_anomaly_gt_100pct': 5,
    'rejects_by_reason': {'short_history': 2, 'invalid_symbol': 3}
})

print('✅ Production observability working!')
