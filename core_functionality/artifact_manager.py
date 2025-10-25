"""
ARTIFACT STAMPING AND AUDIT TRAILS
Comprehensive artifact management with git SHA, config hash, and run metadata.
"""

import pandas as pd
import numpy as np
import logging
import hashlib
import json
import yaml
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
import subprocess
import sys
import os

logger = logging.getLogger(__name__)


class ArtifactManager:
    """Manager for artifact stamping and audit trails."""
    
    def __init__(self, base_path: str = "artifacts"):
        self.base_path = Path(base_path)
        self.base_path.mkdir(exist_ok=True)
        self.run_id = self._generate_run_id()
        self.metadata = self._collect_metadata()
    
    def _generate_run_id(self) -> str:
        """Generate unique run ID."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"run_{timestamp}"
    
    def _collect_metadata(self) -> Dict[str, Any]:
        """Collect comprehensive metadata."""
        metadata = {
            "run_id": self.run_id,
            "timestamp": datetime.now().isoformat(),
            "git_sha": self._get_git_sha(),
            "config_hash": self._get_config_hash(),
            "prices_hash": self._get_prices_hash(),
            "python_version": sys.version,
            "platform": sys.platform,
            "working_directory": str(Path.cwd()),
        }
        
        # Add environment info
        metadata["environment"] = {
            "USER": os.environ.get("USER", "unknown"),
            "HOSTNAME": os.environ.get("HOSTNAME", "unknown"),
            "PATH": os.environ.get("PATH", "")[:100] + "..." if len(os.environ.get("PATH", "")) > 100 else os.environ.get("PATH", ""),
        }
        
        return metadata
    
    def _get_git_sha(self) -> str:
        """Get current git SHA."""
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True
            )
            return result.stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            return "unknown"
    
    def _get_config_hash(self) -> str:
        """Get hash of current configuration."""
        try:
            # Try to find config files
            config_files = [
                "configs/production.yaml",
                "configs/quarterly_prod.yaml",
                "configs/minimal_prod.yaml",
                "config.yaml",
                "config/app.yaml"
            ]
            
            config_content = ""
            for config_file in config_files:
                if Path(config_file).exists():
                    with open(config_file, "r", encoding="utf-8") as f:
                        config_content += f.read()
            
            if config_content:
                return hashlib.sha256(config_content.encode()).hexdigest()[:16]
            else:
                return "no_config"
        except Exception:
            return "error"
    
    def _get_prices_hash(self) -> str:
        """Get hash of prices data."""
        try:
            prices_file = Path("data/prices.parquet")
            if prices_file.exists():
                # Get file size and modification time as proxy for content
                stat = prices_file.stat()
                content = f"{stat.st_size}_{stat.st_mtime}"
                return hashlib.sha256(content.encode()).hexdigest()[:16]
            else:
                return "no_prices"
        except Exception:
            return "error"
    
    def stamp_artifact(self, data: Any, artifact_name: str, 
                      artifact_type: str = "data") -> str:
        """Stamp artifact with metadata and save."""
        artifact_path = self.base_path / f"{self.run_id}_{artifact_name}"
        
        # Create artifact metadata
        artifact_metadata = {
            **self.metadata,
            "artifact_name": artifact_name,
            "artifact_type": artifact_type,
            "artifact_path": str(artifact_path),
            "created_at": datetime.now().isoformat(),
        }
        
        # Save artifact based on type
        if artifact_type == "dataframe" and isinstance(data, pd.DataFrame):
            # Save DataFrame as parquet
            data_path = artifact_path.with_suffix(".parquet")
            data.to_parquet(data_path, index=True)
            
            # Add DataFrame metadata
            artifact_metadata.update({
                "dataframe_shape": data.shape,
                "dataframe_columns": list(data.columns),
                "dataframe_dtypes": {col: str(dtype) for col, dtype in data.dtypes.items()},
                "dataframe_memory_usage": data.memory_usage(deep=True).sum(),
            })
            
        elif artifact_type == "json" and isinstance(data, dict):
            # Save as JSON
            data_path = artifact_path.with_suffix(".json")
            with open(data_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
                
        elif artifact_type == "yaml" and isinstance(data, dict):
            # Save as YAML
            data_path = artifact_path.with_suffix(".yaml")
            with open(data_path, "w", encoding="utf-8") as f:
                yaml.dump(data, f, default_flow_style=False)
                
        else:
            # Save as pickle for other types
            data_path = artifact_path.with_suffix(".pkl")
            import pickle
            with open(data_path, "wb") as f:
                pickle.dump(data, f)
        
        # Save metadata
        metadata_path = artifact_path.with_suffix(".metadata.json")
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(artifact_metadata, f, indent=2, default=str)
        
        logger.info(f"Artifact stamped: {artifact_name} -> {data_path}")
        return str(data_path)
    
    def persist_indicator_schema(self, df: pd.DataFrame, context: str = "indicators") -> str:
        """Persist indicator schema and dtype map."""
        schema = {
            "context": context,
            "shape": df.shape,
            "columns": list(df.columns),
            "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
            "memory_usage": df.memory_usage(deep=True).sum(),
            "null_counts": df.isnull().sum().to_dict(),
            "numeric_columns": list(df.select_dtypes(include=[np.number]).columns),
            "object_columns": list(df.select_dtypes(include=["object"]).columns),
            "datetime_columns": list(df.select_dtypes(include=["datetime"]).columns),
        }
        
        return self.stamp_artifact(schema, f"{context}_schema", "json")
    
    def persist_exposure_summary(self, portfolio_df: pd.DataFrame, 
                               config: Dict[str, Any]) -> str:
        """Persist exposure summary with detailed metrics."""
        if portfolio_df.empty:
            summary = {"status": "empty_portfolio"}
        else:
            # Calculate exposure metrics
            daily_exposure = portfolio_df.groupby("date")["weight"].agg({
                "gross": lambda x: x.abs().sum(),
                "net": "sum",
                "long": lambda x: x[x > 0].sum(),
                "short": lambda x: x[x < 0].sum(),
                "count": "count"
            })
            
            summary = {
                "portfolio_shape": portfolio_df.shape,
                "total_days": len(daily_exposure),
                "avg_gross_exposure": float(daily_exposure["gross"].mean()),
                "avg_net_exposure": float(daily_exposure["net"].mean()),
                "avg_long_exposure": float(daily_exposure["long"].mean()),
                "avg_short_exposure": float(daily_exposure["short"].mean()),
                "zero_gross_days": int((daily_exposure["gross"] == 0).sum()),
                "max_gross_exposure": float(daily_exposure["gross"].max()),
                "min_gross_exposure": float(daily_exposure["gross"].min()),
                "exposure_std": float(daily_exposure["gross"].std()),
                "config": config,
            }
        
        return self.stamp_artifact(summary, "exposure_summary", "json")
    
    def persist_alpha_returns(self, alpha_df: pd.DataFrame, 
                           returns_df: Optional[pd.DataFrame] = None) -> str:
        """Persist alpha and returns data."""
        if returns_df is not None:
            # Merge alpha with returns
            merged = alpha_df.merge(returns_df, on=["symbol", "date"], how="left")
            return self.stamp_artifact(merged, "alpha_with_returns", "dataframe")
        else:
            return self.stamp_artifact(alpha_df, "alpha_only", "dataframe")
    
    def persist_signals(self, signals_df: pd.DataFrame, 
                       context: str = "ta_signals") -> str:
        """Persist signals data."""
        return self.stamp_artifact(signals_df, f"{context}_filtered", "dataframe")
    
    def persist_run_manifest(self, run_results: Dict[str, Any]) -> str:
        """Persist complete run manifest."""
        manifest = {
            **self.metadata,
            "run_results": run_results,
            "artifacts": self._list_artifacts(),
            "created_at": datetime.now().isoformat(),
        }
        
        return self.stamp_artifact(manifest, "run_manifest", "json")
    
    def _list_artifacts(self) -> List[Dict[str, Any]]:
        """List all artifacts for this run."""
        artifacts = []
        for file_path in self.base_path.glob(f"{self.run_id}_*"):
            if file_path.suffix == ".metadata.json":
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        metadata = json.load(f)
                        artifacts.append({
                            "name": metadata.get("artifact_name"),
                            "type": metadata.get("artifact_type"),
                            "path": metadata.get("artifact_path"),
                            "created_at": metadata.get("created_at"),
                        })
                except Exception as e:
                    logger.warning(f"Failed to read metadata for {file_path}: {e}")
        
        return artifacts
    
    def create_audit_trail(self, stage: str, data: Any, 
                          context: Dict[str, Any] = None) -> str:
        """Create audit trail entry for a processing stage."""
        audit_entry = {
            "stage": stage,
            "timestamp": datetime.now().isoformat(),
            "context": context or {},
            "data_summary": self._summarize_data(data),
        }
        
        return self.stamp_artifact(audit_entry, f"audit_{stage}", "json")
    
    def _summarize_data(self, data: Any) -> Dict[str, Any]:
        """Summarize data for audit trail."""
        if isinstance(data, pd.DataFrame):
            return {
                "type": "dataframe",
                "shape": data.shape,
                "columns": list(data.columns),
                "memory_usage": data.memory_usage(deep=True).sum(),
                "null_counts": data.isnull().sum().to_dict(),
            }
        elif isinstance(data, dict):
            return {
                "type": "dict",
                "keys": list(data.keys()),
                "size": len(data),
            }
        elif isinstance(data, (list, tuple)):
            return {
                "type": type(data).__name__,
                "length": len(data),
            }
        else:
            return {
                "type": type(data).__name__,
                "value": str(data)[:100] + "..." if len(str(data)) > 100 else str(data),
            }
    
    def get_artifact_info(self, artifact_name: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific artifact."""
        metadata_path = self.base_path / f"{self.run_id}_{artifact_name}.metadata.json"
        
        if metadata_path.exists():
            try:
                with open(metadata_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read artifact info for {artifact_name}: {e}")
        
        return None
    
    def cleanup_old_artifacts(self, keep_days: int = 7) -> int:
        """Clean up old artifacts, keeping only recent ones."""
        cutoff_date = datetime.now() - timedelta(days=keep_days)
        cleaned_count = 0
        
        for file_path in self.base_path.glob("*"):
            try:
                if file_path.stat().st_mtime < cutoff_date.timestamp():
                    file_path.unlink()
                    cleaned_count += 1
            except Exception as e:
                logger.warning(f"Failed to clean up {file_path}: {e}")
        
        logger.info(f"Cleaned up {cleaned_count} old artifacts")
        return cleaned_count


# Global artifact manager instance
artifact_manager = ArtifactManager()


# Convenience functions
def stamp_artifact(data: Any, artifact_name: str, artifact_type: str = "data") -> str:
    """Convenience function for stamping artifacts."""
    return artifact_manager.stamp_artifact(data, artifact_name, artifact_type)


def persist_indicator_schema(df: pd.DataFrame, context: str = "indicators") -> str:
    """Convenience function for persisting indicator schema."""
    return artifact_manager.persist_indicator_schema(df, context)


def persist_exposure_summary(portfolio_df: pd.DataFrame, config: Dict[str, Any]) -> str:
    """Convenience function for persisting exposure summary."""
    return artifact_manager.persist_exposure_summary(portfolio_df, config)


def persist_alpha_returns(alpha_df: pd.DataFrame, returns_df: Optional[pd.DataFrame] = None) -> str:
    """Convenience function for persisting alpha and returns."""
    return artifact_manager.persist_alpha_returns(alpha_df, returns_df)


def persist_signals(signals_df: pd.DataFrame, context: str = "ta_signals") -> str:
    """Convenience function for persisting signals."""
    return artifact_manager.persist_signals(signals_df, context)


def persist_run_manifest(run_results: Dict[str, Any]) -> str:
    """Convenience function for persisting run manifest."""
    return artifact_manager.persist_run_manifest(run_results)


def create_audit_trail(stage: str, data: Any, context: Dict[str, Any] = None) -> str:
    """Convenience function for creating audit trail."""
    return artifact_manager.create_audit_trail(stage, data, context)



