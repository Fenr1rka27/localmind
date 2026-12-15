"""Settings: Ollama status and updates, app menu shortcut, and where files are stored."""
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QMessageBox, QProgressBar, QScrollArea,
                               QVBoxLayout, QWidget)

from .. import __version__, desktop_integration, paths
from ..ollama_manager import OllamaManager
from .state import AppState
from .widgets import Card, button, label
from .worker import Worker


class SettingsPage(QScrollArea):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.worker = None
        self.setWidgetResizable(True)
        inner = QWidget()
        self.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(40, 32, 40, 32)
        lay.setSpacing(14)
        lay.addWidget(label("Settings", "h1"))

        # Ollama
        c = Card()
        c.add(label("AI engine (Ollama)", "h2"))
        self.status = c.add(label(""))
        self.bar = c.add(QProgressBar())
        self.bar.hide()
        row = QHBoxLayout()
        self.check_btn = button("Check for updates", on_click=self.check_updates)
        self.update_btn = button("Update Ollama", "primary", self.update_ollama)
        self.update_btn.hide()
        self.restart_btn = button("Restart Ollama", on_click=self.restart)
        self.logs_btn = button("Open log file", on_click=lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(paths.LOG_FILE))))
        for b in (self.check_btn, self.update_btn, self.restart_btn, self.logs_btn):
            row.addWidget(b)
        row.addStretch()
        c.layout_.addLayout(row)
        self.keep = QCheckBox("Keep Ollama running after I close LocalMind")
        self.keep.setChecked(state.settings.get("keep_ollama_running", False))
        self.keep.toggled.connect(self.on_keep)
        c.add(self.keep)
        lay.addWidget(c)

        # Desktop
        d = Card()
        d.add(label("App menu", "h2"))
        d.add(label("LocalMind adds itself to your applications menu, so it shows up with its icon in the menu, "
                     "taskbar and dock. If you move the app file, just open it once and the shortcut updates."))
        row2 = QHBoxLayout()
        self.menu_btn = button("", "primary", self.toggle_menu)
        row2.addWidget(self.menu_btn)
        row2.addStretch()
        d.layout_.addLayout(row2)
        lay.addWidget(d)

        # Files
        f = Card()
        f.add(label("Your files", "h2"))
        f.add(label(f"Chats and agents: {paths.DATA_DIR}<br>Downloaded models: {self._models_dir()}", "muted"))
        row3 = QHBoxLayout()
        row3.addWidget(button("Open data folder", on_click=lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(paths.DATA_DIR)))))
        row3.addStretch()
        f.layout_.addLayout(row3)
        lay.addWidget(f)

        lay.addWidget(label(f"LocalMind {__version__} · open source · "
                            '<a href="https://github.com/Fenr1rka27/localmind">github.com/Fenr1rka27/localmind</a>',
                            "muted"))
        lay.addStretch()
        state.ollama_changed.connect(self.update_view)
        self.update_view()

    @staticmethod
    def _models_dir() -> str:
        import os
        return os.environ.get("OLLAMA_MODELS", "~/.ollama/models")

    def update_view(self) -> None:
        s = self.state
        if s.running:
            where = "LocalMind's own copy" if s.manager.uses_private_copy() else "your system's Ollama"
            self.status.setText(f"✅ Running · version {s.client.version()} · using {where}")
        elif s.installed:
            self.status.setText("Installed, not running.")
        else:
            self.status.setText("Not installed. Use the Welcome page to install it.")
        self.restart_btn.setEnabled(s.installed)
        self.check_btn.setEnabled(s.manager.uses_private_copy() or not s.installed)
        self.menu_btn.setText("Remove from app menu" if desktop_integration.is_installed() else "Add to app menu")

    def on_keep(self, checked) -> None:
        self.state.settings["keep_ollama_running"] = checked
        self.state.save_settings()

    def toggle_menu(self) -> None:
        try:
            if desktop_integration.is_installed():
                desktop_integration.uninstall()
                self.state.settings["menu_entry"] = False
            else:
                desktop_integration.install()
                self.state.settings["menu_entry"] = True
            self.state.save_settings()
        except OSError as e:
            QMessageBox.warning(self, "Couldn't change the app menu", str(e))
        self.update_view()

    def check_updates(self) -> None:
        latest = OllamaManager.latest_version()
        current = self.state.client.version()
        if not latest:
            QMessageBox.information(self, "Couldn't check", "Couldn't reach ollama.com. Check your internet.")
        elif current and _ver(latest) <= _ver(current):
            QMessageBox.information(self, "Up to date", f"You have the newest Ollama ({current}).")
        else:
            self.update_btn.setText(f"Update to {latest}")
            self.update_btn.show()

    def update_ollama(self) -> None:
        s = self.state
        self.update_btn.setEnabled(False)
        self.bar.show()

        def job(progress, cancelled):
            s.manager.install(s.sysinfo, progress, cancelled)
            s.manager.start()
        self.worker = Worker(job, self)
        self.worker.progress.connect(self._progress)
        self.worker.succeeded.connect(lambda _: self._done("✅ Ollama updated."))
        self.worker.failed.connect(lambda m: self._done(f"❌ {m}"))
        self.worker.start()

    def _progress(self, msg, done, total) -> None:
        self.status.setText(msg)
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done / total * 1000))
        else:
            self.bar.setRange(0, 0)

    def _done(self, msg) -> None:
        self.worker = None
        self.bar.hide()
        self.update_btn.hide()
        self.update_btn.setEnabled(True)
        self.state.refresh()
        self.update_view()
        self.status.setText(msg + "  " + self.status.text())

    def restart(self) -> None:
        s = self.state
        try:
            s.manager.stop()
            s.manager.start()
        except Exception as e:
            QMessageBox.warning(self, "Couldn't restart", str(e))
        s.refresh()
        self.update_view()


def _ver(v: str) -> tuple:
    out = []
    for p in v.split("-")[0].split("."):
        try:
            out.append(int(p))
        except ValueError:
            out.append(0)
    return tuple(out)
