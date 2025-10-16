#!/usr/bin/env python3
"""
Model registry for managing trained ML models and artifacts.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
import joblib

logger = logging.getLogger(__name__)


@dataclass
class ModelArtifact:
    """Model artifact metadata."""
    name: str
    version: str
    feature_view_hash: str
    model_type: str
    training_window: Dict[str, str]
    label_spec: Dict[str, Any]
    metrics: Dict[str, float]
    metadata: Dict[str, Any]
    created_at: str
    model_path: Path
    preprocessor_path: Path
    metadata_path: Path
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    def is_valid(self) -> bool:
        """Check if artifact files exist and are valid."""
        return all([
            self.model_path.exists(),
            self.preprocessor_path.exists(),
            self.metadata_path.exists()
        ])
    
    def load_model(self):
        """Load the model."""
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model file not found: {self.model_path}")
        return joblib.load(self.model_path)
    
    def load_preprocessor(self):
        """Load the preprocessor."""
        if not self.preprocessor_path.exists():
            raise FileNotFoundError(f"Preprocessor file not found: {self.preprocessor_path}")
        return joblib.load(self.preprocessor_path)


class ModelRegistry:
    """Registry for managing trained ML models."""
    
    def __init__(self, registry_path: Path = Path("models/registry")):
        self.registry_path = registry_path
        self.registry_path.mkdir(parents=True, exist_ok=True)
        self.artifacts: Dict[str, ModelArtifact] = {}
        self.index_file = self.registry_path / "index.json"
        self._load_index()
    
    def _load_index(self) -> None:
        """Load registry index from disk."""
        if self.index_file.exists():
            try:
                with open(self.index_file, 'r') as f:
                    index_data = json.load(f)
                
                for name, artifact_data in index_data.items():
                    # Convert paths back to Path objects
                    artifact_data['model_path'] = Path(artifact_data['model_path'])
                    artifact_data['preprocessor_path'] = Path(artifact_data['preprocessor_path'])
                    artifact_data['metadata_path'] = Path(artifact_data['metadata_path'])
                    
                    self.artifacts[name] = ModelArtifact(**artifact_data)
                
                logger.info(f"[MODEL_REGISTRY] Loaded {len(self.artifacts)} artifacts from index")
            except Exception as e:
                logger.error(f"[MODEL_REGISTRY] Error loading index: {e}")
                self.artifacts = {}
    
    def _save_index(self) -> None:
        """Save registry index to disk."""
        index_data = {}
        for name, artifact in self.artifacts.items():
            artifact_dict = artifact.to_dict()
            # Convert Path objects to strings for JSON serialization
            artifact_dict['model_path'] = str(artifact.model_path)
            artifact_dict['preprocessor_path'] = str(artifact.preprocessor_path)
            artifact_dict['metadata_path'] = str(artifact.metadata_path)
            index_data[name] = artifact_dict
        
        with open(self.index_file, 'w') as f:
            json.dump(index_data, f, indent=2)
        
        logger.info(f"[MODEL_REGISTRY] Saved index with {len(self.artifacts)} artifacts")
    
    def register_artifact(self, name: str, artifact_dir: Path, 
                         feature_view_hash: str, metrics: Dict[str, float],
                         metadata: Dict[str, Any]) -> ModelArtifact:
        """Register a new model artifact."""
        # Create artifact paths
        model_path = artifact_dir / "model.joblib"
        preprocessor_path = artifact_dir / "preprocessor.pkl"
        metadata_path = artifact_dir / "metadata.json"
        
        # Validate files exist
        if not all([model_path.exists(), preprocessor_path.exists(), metadata_path.exists()]):
            raise FileNotFoundError(f"Missing artifact files in {artifact_dir}")
        
        # Create artifact
        artifact = ModelArtifact(
            name=name,
            version=metadata.get("version", "1.0.0"),
            feature_view_hash=feature_view_hash,
            model_type=metadata.get("model_type", "unknown"),
            training_window=metadata.get("training_window", {}),
            label_spec=metadata.get("label_spec", {}),
            metrics=metrics,
            metadata=metadata,
            created_at=datetime.now().isoformat(),
            model_path=model_path,
            preprocessor_path=preprocessor_path,
            metadata_path=metadata_path
        )
        
        # Add to registry
        self.artifacts[name] = artifact
        self._save_index()
        
        logger.info(f"[MODEL_REGISTRY] Registered artifact '{name}' with hash {feature_view_hash[:16]}...")
        return artifact
    
    def get_artifact(self, name: str) -> Optional[ModelArtifact]:
        """Get artifact by name."""
        return self.artifacts.get(name)
    
    def list_artifacts(self) -> List[str]:
        """List all artifact names."""
        return list(self.artifacts.keys())
    
    def get_latest_artifact(self, feature_view_hash: Optional[str] = None) -> Optional[ModelArtifact]:
        """Get the latest artifact, optionally filtered by feature view hash."""
        if not self.artifacts:
            return None
        
        # Filter by feature view hash if specified
        candidates = self.artifacts.values()
        if feature_view_hash:
            candidates = [a for a in candidates if a.feature_view_hash == feature_view_hash]
        
        if not candidates:
            return None
        
        # Sort by creation time (latest first)
        latest = max(candidates, key=lambda a: a.created_at)
        return latest
    
    def get_artifacts_by_hash(self, feature_view_hash: str) -> List[ModelArtifact]:
        """Get all artifacts with matching feature view hash."""
        return [a for a in self.artifacts.values() if a.feature_view_hash == feature_view_hash]
    
    def validate_artifact(self, name: str) -> bool:
        """Validate that an artifact exists and is valid."""
        artifact = self.get_artifact(name)
        if not artifact:
            logger.error(f"[MODEL_REGISTRY] Artifact '{name}' not found")
            return False
        
        if not artifact.is_valid():
            logger.error(f"[MODEL_REGISTRY] Artifact '{name}' files are missing or invalid")
            return False
        
        logger.info(f"[MODEL_REGISTRY] Artifact '{name}' validation passed")
        return True
    
    def remove_artifact(self, name: str) -> bool:
        """Remove an artifact from the registry."""
        if name in self.artifacts:
            del self.artifacts[name]
            self._save_index()
            logger.info(f"[MODEL_REGISTRY] Removed artifact '{name}'")
            return True
        return False
    
    def get_artifact_info(self, name: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about an artifact."""
        artifact = self.get_artifact(name)
        if not artifact:
            return None
        
        info = artifact.to_dict()
        info['is_valid'] = artifact.is_valid()
        info['file_sizes'] = {
            'model': artifact.model_path.stat().st_size if artifact.model_path.exists() else 0,
            'preprocessor': artifact.preprocessor_path.stat().st_size if artifact.preprocessor_path.exists() else 0,
            'metadata': artifact.metadata_path.stat().st_size if artifact.metadata_path.exists() else 0
        }
        
        return info
    
    def list_artifacts_by_metrics(self, min_ir_nw: float = 0.0) -> List[Tuple[str, float]]:
        """List artifacts sorted by IR_NW metric."""
        candidates = []
        for name, artifact in self.artifacts.items():
            ir_nw = artifact.metrics.get('ir_nw', 0.0)
            if ir_nw >= min_ir_nw:
                candidates.append((name, ir_nw))
        
        # Sort by IR_NW (descending)
        candidates.sort(key=lambda x: x[1], reverse=True)
        return candidates
    
    def cleanup_invalid_artifacts(self) -> int:
        """Remove artifacts with missing files."""
        invalid_names = []
        for name, artifact in self.artifacts.items():
            if not artifact.is_valid():
                invalid_names.append(name)
        
        for name in invalid_names:
            self.remove_artifact(name)
        
        if invalid_names:
            logger.info(f"[MODEL_REGISTRY] Cleaned up {len(invalid_names)} invalid artifacts")
        
        return len(invalid_names)


# Global registry instance
model_registry = ModelRegistry()


def get_model_registry() -> ModelRegistry:
    """Get the global model registry."""
    return model_registry


def register_model(name: str, artifact_dir: Path, feature_view_hash: str,
                  metrics: Dict[str, float], metadata: Dict[str, Any]) -> ModelArtifact:
    """Register a model in the global registry."""
    return model_registry.register_artifact(name, artifact_dir, feature_view_hash, metrics, metadata)


def get_latest_model(feature_view_hash: Optional[str] = None) -> Optional[ModelArtifact]:
    """Get the latest model from the global registry."""
    return model_registry.get_latest_artifact(feature_view_hash)


def load_model_and_preprocessor(name: str) -> Tuple[Any, Any]:
    """Load model and preprocessor by name."""
    artifact = model_registry.get_artifact(name)
    if not artifact:
        raise ValueError(f"Model '{name}' not found in registry")
    
    if not artifact.is_valid():
        raise ValueError(f"Model '{name}' files are missing or invalid")
    
    model = artifact.load_model()
    preprocessor = artifact.load_preprocessor()
    
    logger.info(f"[MODEL_REGISTRY] Loaded model '{name}' and preprocessor")
    return model, preprocessor


def validate_model_registry() -> bool:
    """Validate the entire model registry."""
    logger.info("[MODEL_REGISTRY] Validating registry...")
    
    valid_count = 0
    invalid_count = 0
    
    for name in model_registry.list_artifacts():
        if model_registry.validate_artifact(name):
            valid_count += 1
        else:
            invalid_count += 1
    
    logger.info(f"[MODEL_REGISTRY] Validation complete: {valid_count} valid, {invalid_count} invalid")
    return invalid_count == 0