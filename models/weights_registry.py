"""
Weights Registry Helper
Helper functions for fetching labeled ensemble weights from MySQL.
"""
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime

try:
    from db.mysql import get_engine_from_config
    from sqlalchemy import text
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False
    logging.warning("MySQL integration disabled: db.mysql or sqlalchemy not found.")

logger = logging.getLogger(__name__)

def fetch_latest_weights(horizon: str, label: str) -> Optional[Dict[str, Any]]:
    """
    Fetch the latest ensemble weights by horizon and label.
    
    Args:
        horizon: Prediction horizon (e.g., '30d')
        label: Weight set label (e.g., 'prec_k20', 'sharpe')
    
    Returns:
        Dict with models, weights, effective_from, objective, metadata
        None if not found
    """
    if not MYSQL_AVAILABLE:
        logger.warning("MySQL not available, cannot fetch weights")
        return None
    
    try:
        engine = get_engine_from_config()
        with engine.connect() as conn:
            query = text("""
                SELECT models_json, weights_json, effective_from, objective, 
                       IFNULL(metadata,'{}') AS metadata
                FROM ensemble_weights
                WHERE horizon = :horizon
                  AND JSON_EXTRACT(IFNULL(metadata,'{}'), '$.label') = :label
                ORDER BY effective_from DESC
                LIMIT 1
            """)
            
            result = conn.execute(query, {
                'horizon': horizon,
                'label': json.dumps(label)
            }).fetchone()
            
            if not result:
                logger.warning(f"No weights found for horizon={horizon}, label={label}")
                return None
            
            return {
                "models": json.loads(result.models_json),
                "weights": json.loads(result.weights_json),
                "effective_from": result.effective_from,
                "objective": result.objective,
                "metadata": json.loads(result.metadata)
            }
            
    except Exception as e:
        logger.error(f"Failed to fetch weights: {e}")
        return None

def fetch_weights_by_objective(horizon: str, objective: str) -> Optional[Dict[str, Any]]:
    """
    Fetch the latest ensemble weights by horizon and objective.
    
    Args:
        horizon: Prediction horizon (e.g., '30d')
        objective: Optimization objective (e.g., 'prec_at_k', 'sharpe')
    
    Returns:
        Dict with models, weights, effective_from, objective, metadata
        None if not found
    """
    if not MYSQL_AVAILABLE:
        logger.warning("MySQL not available, cannot fetch weights")
        return None
    
    try:
        engine = get_engine_from_config()
        with engine.connect() as conn:
            query = text("""
                SELECT models_json, weights_json, effective_from, objective, 
                       IFNULL(metadata,'{}') AS metadata
                FROM ensemble_weights
                WHERE horizon = :horizon
                  AND objective = :objective
                ORDER BY effective_from DESC
                LIMIT 1
            """)
            
            result = conn.execute(query, {
                'horizon': horizon,
                'objective': objective
            }).fetchone()
            
            if not result:
                logger.warning(f"No weights found for horizon={horizon}, objective={objective}")
                return None
            
            return {
                "models": json.loads(result.models_json),
                "weights": json.loads(result.weights_json),
                "effective_from": result.effective_from,
                "objective": result.objective,
                "metadata": json.loads(result.metadata)
            }
            
    except Exception as e:
        logger.error(f"Failed to fetch weights: {e}")
        return None

def list_available_labels(horizon: str) -> list:
    """
    List all available weight labels for a given horizon.
    
    Args:
        horizon: Prediction horizon (e.g., '30d')
    
    Returns:
        List of available labels
    """
    if not MYSQL_AVAILABLE:
        logger.warning("MySQL not available, cannot list labels")
        return []
    
    try:
        engine = get_engine_from_config()
        with engine.connect() as conn:
            query = text("""
                SELECT DISTINCT JSON_EXTRACT(IFNULL(metadata,'{}'), '$.label') AS label
                FROM ensemble_weights
                WHERE horizon = :horizon
                  AND JSON_EXTRACT(IFNULL(metadata,'{}'), '$.label') IS NOT NULL
                ORDER BY label
            """)
            
            result = conn.execute(query, {'horizon': horizon}).fetchall()
            labels = []
            for row in result:
                if row.label and row.label != 'null':
                    # Remove JSON quotes
                    label = row.label.strip('"')
                    labels.append(label)
            
            return labels
            
    except Exception as e:
        logger.error(f"Failed to list labels: {e}")
        return []

def get_weight_summary(horizon: str) -> Dict[str, Any]:
    """
    Get summary of all available weight sets for a horizon.
    
    Args:
        horizon: Prediction horizon (e.g., '30d')
    
    Returns:
        Dict with summary information
    """
    if not MYSQL_AVAILABLE:
        logger.warning("MySQL not available, cannot get summary")
        return {}
    
    try:
        engine = get_engine_from_config()
        with engine.connect() as conn:
            query = text("""
                SELECT 
                    JSON_EXTRACT(IFNULL(metadata,'{}'), '$.label') AS label,
                    objective,
                    effective_from,
                    JSON_EXTRACT(IFNULL(metadata,'{}'), '$.validation_metrics.rankic') AS rankic,
                    JSON_EXTRACT(IFNULL(metadata,'{}'), '$.validation_metrics.prec_at_k') AS prec_at_k
                FROM ensemble_weights
                WHERE horizon = :horizon
                ORDER BY effective_from DESC
            """)
            
            result = conn.execute(query, {'horizon': horizon}).fetchall()
            
            summary = {
                'horizon': horizon,
                'weight_sets': [],
                'total_count': len(result)
            }
            
            for row in result:
                label = row.label.strip('"') if row.label and row.label != 'null' else None
                summary['weight_sets'].append({
                    'label': label,
                    'objective': row.objective,
                    'effective_from': row.effective_from.isoformat() if row.effective_from else None,
                    'rankic': float(row.rankic) if row.rankic else None,
                    'prec_at_k': float(row.prec_at_k) if row.prec_at_k else None
                })
            
            return summary
            
    except Exception as e:
        logger.error(f"Failed to get summary: {e}")
        return {}

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Weights Registry CLI")
    parser.add_argument("--horizon", type=str, required=True, help="Prediction horizon")
    parser.add_argument("--label", type=str, help="Weight label to fetch")
    parser.add_argument("--objective", type=str, help="Objective to fetch")
    parser.add_argument("--list", action="store_true", help="List available labels")
    parser.add_argument("--summary", action="store_true", help="Get summary")
    
    args = parser.parse_args()
    
    if args.list:
        labels = list_available_labels(args.horizon)
        print(f"Available labels for {args.horizon}: {labels}")
    elif args.summary:
        summary = get_weight_summary(args.horizon)
        print(f"Weight summary for {args.horizon}:")
        for ws in summary.get('weight_sets', []):
            print(f"  {ws['label']} ({ws['objective']}): {ws['effective_from']}")
    elif args.label:
        weights = fetch_latest_weights(args.horizon, args.label)
        if weights:
            print(f"Weights for {args.horizon}/{args.label}:")
            print(f"  Models: {weights['models']}")
            print(f"  Weights: {weights['weights']}")
            print(f"  Effective from: {weights['effective_from']}")
        else:
            print(f"No weights found for {args.horizon}/{args.label}")
    elif args.objective:
        weights = fetch_weights_by_objective(args.horizon, args.objective)
        if weights:
            print(f"Weights for {args.horizon}/{args.objective}:")
            print(f"  Models: {weights['models']}")
            print(f"  Weights: {weights['weights']}")
            print(f"  Effective from: {weights['effective_from']}")
        else:
            print(f"No weights found for {args.horizon}/{args.objective}")
    else:
        print("Please specify --list, --summary, --label, or --objective")














