# core_functionality/config_loader.py
from __future__ import annotations
import json, os, pathlib, typing as t
from dataclasses import dataclass

try:
    import tomllib  # py3.11+
except Exception:
    tomllib = None

try:
    import yaml  # optional
except Exception:
    yaml = None

def _deep_update(base: dict, upd: dict) -> dict:
    """Deep merge two dictionaries."""
    for k, v in (upd or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k] = _deep_update(base[k], v)
        else:
            base[k] = v
    return base

def _load_file(path: str | pathlib.Path) -> dict:
    """Load config file (YAML, JSON, or TOML) with robust encoding handling."""
    p = pathlib.Path(path)
    if not p.exists():
        raise FileNotFoundError(p)
    
    # Try multiple encodings for robust file reading
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            text = p.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    
    if text is None:
        # Fallback with error replacement
        text = p.read_text(encoding="utf-8", errors="replace")
    
    if p.suffix.lower() in (".yaml", ".yml"):
        if not yaml:
            raise RuntimeError("PyYAML not installed; use JSON/TOML or install pyyaml")
        return yaml.safe_load(text) or {}
    if p.suffix.lower() == ".json":
        return json.loads(text)
    if p.suffix.lower() in (".toml",):
        if not tomllib:
            raise RuntimeError("tomllib unavailable; use JSON/YAML or Python 3.11+")
        return tomllib.loads(text)
    raise ValueError(f"Unsupported config type: {p.suffix}")

def cfg_get(d: dict, dotted_key: str, default=None):
    """Get nested config using dot-keys; supports both flat & nested forms."""
    if dotted_key in d:
        return d[dotted_key]
    cur = d
    for part in dotted_key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur

@dataclass
class Config:
    """Configuration container with dotted key access."""
    data: dict

    def get(self, key: str, default=None):
        """Get config value using dotted keys."""
        return cfg_get(self.data, key, default)

def load_config(defaults: dict | None = None,
                file: str | None = None,
                env_overrides: dict[str, str] | None = None,
                validate: bool = True) -> Config:
    """
    Load configuration with file and environment overrides.
    
    Args:
        defaults: Default configuration values
        file: Path to config file (YAML/JSON/TOML)
        env_overrides: Mapping of config keys to environment variable names
        validate: Whether to validate the configuration
        
    Returns:
        Config object with merged configuration
    """
    cfg: dict = dict(defaults or {})
    
    # Load from file if specified
    if file:
        _deep_update(cfg, _load_file(file))
    
    # Apply environment overrides if present
    for k, envvar in (env_overrides or {}).items():
        if envvar in os.environ:
            # Best-effort type parsing
            v = os.environ[envvar]
            if v.lower() in ("true", "false"):
                v = v.lower() == "true"
            else:
                try:
                    if "." in v:
                        v = float(v)
                    else:
                        v = int(v)
                except Exception:
                    pass  # Keep as string
            
            # Accept both dotted form and flat key
            if "." in k:
                # Build nested dict assignment
                parts = k.split(".")
                cur = cfg
                for part in parts[:-1]:
                    cur = cur.setdefault(part, {})
                cur[parts[-1]] = v
            else:
                cfg[k] = v
    
    # Validate configuration if requested
    if validate:
        try:
            from core_functionality.config_validate import validate_cfg
            validate_cfg(cfg)
        except ImportError:
            pass  # Validation module not available
        except Exception as e:
            raise ValueError(f"Configuration validation failed: {e}")
    
    return Config(cfg)
