"""User settings: ~/.config/pc-monitor/settings.json, written by the installer.

Keys (all optional):
  phone_access  true/false   serve the dashboard to phones on the home Wi-Fi (default true)
  mango_dir     path         MangoHud's output_folder, if it isn't the default
  gpu           "auto"       which GPU to show (gpus.py): auto, nvidia, amd, card0, card1...
"""
import json
from pathlib import Path

FILE = Path.home() / ".config/pc-monitor/settings.json"


def load():
    """The settings as a dict. Missing or broken file: {} (every key at its default)."""
    try:
        d = json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}
