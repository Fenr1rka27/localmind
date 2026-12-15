"""Registers LocalMind with the desktop (app menu, taskbar and dock icon).

Taskbars match a running window to a .desktop file to find its icon: on Wayland
by the app id ("localmind"), on X11 by the window class ("LocalMind"). Without
that file a pinned AppImage shows a blank icon, so LocalMind writes it on every
launch (keeping the path current if the AppImage was moved), unless the user
turned that off in Settings.
"""
import os
import shutil
import sys
from pathlib import Path

from . import APP_ID, APP_NAME

_DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
APPS_DIR = _DATA / "applications"
ICON_DIRS = {
    "localmind.png": _DATA / "icons/hicolor/256x256/apps",
    "localmind.svg": _DATA / "icons/hicolor/scalable/apps",
}
DESKTOP_FILE = APPS_DIR / f"{APP_ID}.desktop"
WM_CLASS = APP_NAME


def launch_command() -> str:
    appimage = os.environ.get("APPIMAGE")   # set when running from an AppImage
    if appimage:
        return f'"{appimage}"'
    if getattr(sys, "frozen", False):        # PyInstaller binary
        return f'"{sys.executable}"'
    return f'"{sys.executable}" -m localmind'


def assets_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", ""))
    for p in (base / "localmind" / "assets", Path(__file__).parent / "assets"):
        if p.exists():
            return p
    return Path(__file__).parent / "assets"


def icon_source(name: str = "localmind.png") -> Path:
    return assets_dir() / name


def desktop_entry() -> str:
    icon = ICON_DIRS["localmind.png"] / "localmind.png"
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Chat with AI models privately on your own computer\n"
        f"Exec={launch_command()}\n"
        # A full path works even before the icon theme cache refreshes.
        f"Icon={icon}\n"
        "Terminal=false\n"
        f"StartupWMClass={WM_CLASS}\n"
        "Categories=Utility;Development;\n"
        "Keywords=AI;LLM;Ollama;Chat;\n"
    )


def is_installed() -> bool:
    return DESKTOP_FILE.exists()


def install() -> None:
    for name, folder in ICON_DIRS.items():
        src = icon_source(name)
        if src.exists():
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, folder / name)
    APPS_DIR.mkdir(parents=True, exist_ok=True)
    entry = desktop_entry()
    if not DESKTOP_FILE.exists() or DESKTOP_FILE.read_text() != entry:
        DESKTOP_FILE.write_text(entry)
        DESKTOP_FILE.chmod(0o755)


def uninstall() -> None:
    DESKTOP_FILE.unlink(missing_ok=True)
    for name, folder in ICON_DIRS.items():
        (folder / name).unlink(missing_ok=True)


def auto_register(settings: dict) -> None:
    """Called at startup. Quietly keeps the menu entry and icon up to date."""
    if settings.get("menu_entry", True):
        try:
            install()
        except OSError:
            pass
