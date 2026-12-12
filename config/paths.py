
from pathlib import Path
import yaml


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Central path configuration
PATH_CONFIG_FILE = PROJECT_ROOT / "config" / "paths.yaml"


def load_path_config():
    """Load directory and file paths from paths.yaml."""

    if not PATH_CONFIG_FILE.exists():
        raise FileNotFoundError(
            f"Path configuration not found: {PATH_CONFIG_FILE}"
        )

    with PATH_CONFIG_FILE.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


CONFIG = load_path_config()

PROJECT_PATHS = CONFIG["paths"]
PROJECT_FILES = CONFIG["files"]


def resolve_path(key: str) -> Path:
    """Resolve a configured file path."""

    if key not in PROJECT_FILES:
        raise KeyError(f"Unknown file path key: {key}")

    return PROJECT_ROOT / PROJECT_FILES[key]


def resolve_directory(key: str) -> Path:
    """Resolve a configured directory path."""

    if key not in PROJECT_PATHS:
        raise KeyError(f"Unknown directory path key: {key}")

    return PROJECT_ROOT / PROJECT_PATHS[key]
