from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from typing import Dict, List

@dataclass
class Perf:
    name: str
    sharpe: float
    alpha_ar: float

class RollingMetaEnsemble:
    def __init__(self, temp=2.0, min_w=0.0, max_w=0.35, correlation_penalty=0.1):
        self.temp, self.min_w, self.max_w = temp, min_w, max_w
        self.correlation_penalty = correlation_penalty

    def weights(self, perfs: List[Perf], predictions: Dict[str, np.ndarray] = None) -> Dict[str,float]:
        # score = max(0, sharpe) * max(0, alpha_ar)
        s = np.array([max(0.0,p.sharpe)*max(0.0,p.alpha_ar) for p in perfs], float)
        
        # Apply correlation penalty if predictions provided
        if predictions is not None and len(predictions) > 1:
            s = self._apply_correlation_penalty(s, predictions, perfs)
        
        if s.sum() == 0: w = np.ones_like(s)/len(s)
        else:
            z = np.exp(s/self.temp); w = z/z.sum()
        w = np.clip(w, self.min_w, self.max_w)
        w = w/w.sum()
        return {p.name: float(w[i]) for i,p in enumerate(perfs)}
    
    def _apply_correlation_penalty(self, scores: np.ndarray, predictions: Dict[str, np.ndarray], perfs: List[Perf]) -> np.ndarray:
        """Apply correlation penalty to encourage diversity"""
        n_models = len(perfs)
        if n_models <= 1:
            return scores
        
        # Calculate pairwise correlations
        correlations = np.zeros((n_models, n_models))
        for i, perf_i in enumerate(perfs):
            for j, perf_j in enumerate(perfs):
                if i != j and perf_i.name in predictions and perf_j.name in predictions:
                    pred_i = predictions[perf_i.name]
                    pred_j = predictions[perf_j.name]
                    if len(pred_i) > 0 and len(pred_j) > 0:
                        corr = np.corrcoef(pred_i, pred_j)[0, 1]
                        correlations[i, j] = corr if not np.isnan(corr) else 0
        
        # Apply penalty based on average correlation
        avg_correlations = np.mean(correlations, axis=1)
        penalty_factor = 1 - self.correlation_penalty * avg_correlations
        penalty_factor = np.clip(penalty_factor, 0.1, 1.0)  # Ensure positive weights
        
        return scores * penalty_factor
