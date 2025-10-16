#!/usr/bin/env python3
"""
Persist weights artifact to MySQL database.
Usage: python scripts/persist_weights_artifact.py artifacts/ensemble_weights_30d_20250930_144024.json
"""

import json
import sys
import mysql.connector
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from models.unified_ensemble_system import _to_py_scalar, _json_dumps_safe


def get_conn():
    """Get MySQL connection."""
    return mysql.connector.connect(
        host="localhost",
        port=3306,
        user="quant",
        password="quant",
        database="quant",
        autocommit=False,
        use_pure=True,
    )


def persist_weights_artifact(artifact_path: str):
    """Persist weights from artifact file to MySQL."""
    with open(artifact_path, "r") as f:
        artifact = json.load(f)

    weights_data = artifact["weights"]
    horizon = weights_data["horizon"]
    objective = weights_data["objective"]

    # Extract models and weights
    if "global_weights" in weights_data:
        # Regime-aware weights
        global_weights = weights_data["global_weights"]
        models = list(global_weights.keys())
        weights = list(global_weights.values())

        # Build metadata
        metadata = {
            "label": "prec_k20",
            "method": weights_data.get("method", "optimizer"),
            "regime_aware": True,
            "k": weights_data.get("k", 20),
            "timestamp": weights_data.get("timestamp"),
        }

        conn = get_conn()

        # Store global weights
        models_json = _json_dumps_safe(models)
        weights_json = _json_dumps_safe([_to_py_scalar(w) for w in weights])
        metadata_json = _json_dumps_safe(metadata)

        sql = """
        INSERT INTO ensemble_weights
          (effective_from, horizon, regime_id, objective, models_json, weights_json, cv_window, notes)
        VALUES (UTC_TIMESTAMP(), %s, NULL, %s, %s, %s, %s, %s)
        """

        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    horizon,
                    objective,
                    models_json,
                    weights_json,
                    f"{datetime.now() - timedelta(days=180)}..{datetime.now()}",
                    metadata_json,
                ),
            )

        # Store regime-specific weights
        if "regime_weights" in weights_data:
            for regime_id, regime_weights in weights_data["regime_weights"].items():
                models = list(regime_weights.keys())
                weights = list(regime_weights.values())

                models_json = _json_dumps_safe(models)
                weights_json = _json_dumps_safe([_to_py_scalar(w) for w in weights])
                regime_metadata = {**metadata, "regime_id": int(regime_id)}
                metadata_json = _json_dumps_safe(regime_metadata)

                sql = """
                INSERT INTO ensemble_weights
                  (effective_from, horizon, regime_id, objective, models_json, weights_json, cv_window, notes)
                VALUES (UTC_TIMESTAMP(), %s, %s, %s, %s, %s, %s, %s)
                """

                with conn.cursor() as cur:
                    cur.execute(
                        sql,
                        (
                            horizon,
                            int(regime_id),
                            objective,
                            models_json,
                            weights_json,
                            f"{datetime.now() - timedelta(days=180)}..{datetime.now()}",
                            metadata_json,
                        ),
                    )

        conn.commit()
        conn.close()

        print(f"✅ Persisted weights from {artifact_path}")
        print(f"   Horizon: {horizon}")
        print(f"   Objective: {objective}")
        print(f"   Models: {models}")
        print(f"   Global weights: {weights}")

    else:
        print("❌ No global_weights found in artifact")
        return False

    return True


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python scripts/persist_weights_artifact.py <artifact_file>")
        sys.exit(1)

    artifact_path = sys.argv[1]
    if not Path(artifact_path).exists():
        print(f"❌ Artifact file not found: {artifact_path}")
        sys.exit(1)

    try:
        persist_weights_artifact(artifact_path)
    except Exception as e:
        print(f"❌ Error persisting artifact: {e}")
        sys.exit(1)
