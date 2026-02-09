"""Configuration management for the Eliciteer CLI.

Config resolution order (highest priority first):
1. CLI flags (--api-key, --base-url)
2. Environment variables (ELICITEER_API_KEY, ELICITEER_BASE_URL)
3. Config file (~/.config/eliciteer/config.json)
4. Defaults
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_BASE_URL = "https://api.eliciteer.ai"
CONFIG_DIR = Path.home() / ".config" / "eliciteer"
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass
class Config:
    """Resolved configuration for the Eliciteer client."""

    api_key: str | None
    base_url: str

    @staticmethod
    def load(
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> Config:
        """Load configuration by merging CLI flags, env vars, config file, and defaults."""
        file_config = _load_config_file()

        resolved_api_key = (
            api_key
            or os.environ.get("ELICITEER_API_KEY")
            or file_config.get("api_key")
        )
        resolved_base_url = (
            base_url
            or os.environ.get("ELICITEER_BASE_URL")
            or file_config.get("base_url")
            or DEFAULT_BASE_URL
        )

        return Config(api_key=resolved_api_key, base_url=resolved_base_url)


def save_config(api_key: str | None = None, base_url: str | None = None) -> Path:
    """Save configuration to the config file. Returns the path written."""
    existing = _load_config_file()

    if api_key is not None:
        existing["api_key"] = api_key
    if base_url is not None:
        existing["base_url"] = base_url

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(existing, indent=2) + "\n")
    return CONFIG_FILE


def _load_config_file() -> dict[str, str]:
    """Load the config file, returning an empty dict if it doesn't exist."""
    if not CONFIG_FILE.exists():
        return {}
    try:
        return json.loads(CONFIG_FILE.read_text())
    except (json.JSONDecodeError, OSError):
        return {}
