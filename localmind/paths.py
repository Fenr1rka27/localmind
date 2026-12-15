"""Where LocalMind keeps its files. Everything lives in the user's home folder, so no root is needed."""
import os
from pathlib import Path

from . import APP_ID


def _xdg(var: str, fallback: str) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else Path.home() / fallback


DATA_DIR = _xdg("XDG_DATA_HOME", ".local/share") / APP_ID
CONFIG_DIR = _xdg("XDG_CONFIG_HOME", ".config") / APP_ID
CACHE_DIR = _xdg("XDG_CACHE_HOME", ".cache") / APP_ID

OLLAMA_DIR = DATA_DIR / "ollama"          # our private copy of Ollama
OLLAMA_BIN = OLLAMA_DIR / "bin" / "ollama"
CHATS_DIR = DATA_DIR / "chats"
AGENTS_FILE = DATA_DIR / "agents.json"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
LOG_FILE = CACHE_DIR / "ollama-server.log"


def ensure_dirs() -> None:
    for d in (DATA_DIR, CONFIG_DIR, CACHE_DIR, CHATS_DIR):
        d.mkdir(parents=True, exist_ok=True)
