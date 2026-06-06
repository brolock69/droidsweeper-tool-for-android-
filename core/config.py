"""
DroidSweeper - Configuration & Settings Manager
Persists user preferences to a local JSON file.
"""

import json
import os
from typing import Any

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".droidsweeper_config.json")

DEFAULTS = {
    "adb_path": "adb",
    "theme": "dark",
    "accent": "cyan",
    "confirm_uninstall": True,
    "auto_refresh": True,
    "report_directory": os.path.expanduser("~"),
    "show_system_packages": True,
    "show_third_party": True,
    "last_device": "",
    "window_geometry": "1200x760",
}


class Config:
    """Loads, saves, and provides access to user settings."""

    def __init__(self):
        self._data = dict(DEFAULTS)
        self.load()

    def load(self):
        if os.path.isfile(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                    self._data.update(saved)
            except (json.JSONDecodeError, OSError):
                pass

    def save(self):
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2)
        except OSError:
            pass

    def get(self, key: str, fallback: Any = None) -> Any:
        return self._data.get(key, fallback if fallback is not None else DEFAULTS.get(key))

    def set(self, key: str, value: Any):
        self._data[key] = value
        self.save()

    def reset(self):
        self._data = dict(DEFAULTS)
        self.save()
