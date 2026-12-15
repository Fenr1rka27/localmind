"""Adds LocalMind to the system's app menu, so beginners can find it like any other app."""
import os
import shutil
import sys
from pathlib import Path

from . import APP_ID, APP_NAME

APPS_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "applications"
ICONS_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "icons/hicolor/scalable/apps"
DESKTOP_FILE = APPS_DIR / f"{APP_ID}.desktop"


def launch_command() -> str:
    appimage = os.environ.get("APPIMAGE")   # set when running from an AppImage
    if appimage:
        return f'"{appimage}"'
    if getattr(sys, "frozen", False):        # PyInstaller binary
        return f'"{sys.executable}"'
    return f'"{sys.executable}" -m localmind'


def icon_source() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    for p in (base / "localmind" / "assets" / "localmind.svg", Path(__file__).parent / "assets" / "localmind.svg"):
        if p.exists():
            return p
    return Path()


def is_installed() -> bool:
    return DESKTOP_FILE.exists()


def install() -> None:
    APPS_DIR.mkdir(parents=True, exist_ok=True)
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    icon = icon_source()
    if icon.exists():
        shutil.copy(icon, ICONS_DIR / f"{APP_ID}.svg")
    DESKTOP_FILE.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Chat with AI models privately on your own computer\n"
        f"Exec={launch_command()}\n"
        f"Icon={APP_ID}\n"
        "Terminal=false\n"
        "Categories=Utility;Development;\n"
        "Keywords=AI;LLM;Ollama;Chat;\n"
    )
    DESKTOP_FILE.chmod(0o755)


def uninstall() -> None:
    DESKTOP_FILE.unlink(missing_ok=True)
    (ICONS_DIR / f"{APP_ID}.svg").unlink(missing_ok=True)
