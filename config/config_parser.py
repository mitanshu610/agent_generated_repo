from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load YAML configuration.

    File I/O is wrapped in try/except to avoid crashing on missing/invalid files.

    Precedence:
      1) Explicit config_path
      2) ENV CONFIG_PATH
      3) config/default.yaml (relative to project root)

    Returns:
        dict of configuration values (may be empty).
    """

    base_dir = Path(__file__).resolve().parent
    project_root = base_dir.parent
    default_path = project_root / "config" / "default.yaml"

    chosen = config_path or os.getenv("CONFIG_PATH") or str(default_path)

    try:
        with open(chosen, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            if not isinstance(data, dict):
                return {}
            return data
    except FileNotFoundError:
        return {}
    except PermissionError:
        return {}
    except yaml.YAMLError:
        return {}
    except OSError:
        return {}
