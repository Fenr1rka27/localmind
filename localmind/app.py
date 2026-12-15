"""Main window: a simple sidebar with Welcome, Chat, Agents, Models and Settings."""
import signal
import sys

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QListWidget, QListWidgetItem, QMainWindow,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import APP_ID, APP_NAME, desktop_integration, paths
from .ui.agents_page import AgentsPage
from .ui.chat_page import ChatPage
from .ui.models_page import ModelsPage
from .ui.settings_page import SettingsPage
from .ui.setup_page import SetupPage
from .ui.state import AppState
from .ui.style import STYLESHEET
from .ui.widgets import label
from .ui.worker import Worker

PAGES = [("welcome", "👋  Welcome"), ("chat", "💬  Chat"), ("agents", "🤖  Agents"),
         ("models", "🧠  Models"), ("settings", "⚙️  Settings")]


class MainWindow(QMainWindow):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 760)

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(200)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(0, 20, 0, 12)
        title = label(f"  {APP_NAME}", "h2")
        sv.addWidget(title)
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        for key, text in PAGES:
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, key)
            item.setSizeHint(QSize(180, 42))
            self.nav.addItem(item)
        sv.addWidget(self.nav, 1)
        self.engine = label("", "muted")
        self.engine.setContentsMargins(14, 0, 8, 0)
        sv.addWidget(self.engine)
        h.addWidget(side)

        self.stack = QStackedWidget()
        self.pages = {
            "welcome": SetupPage(state), "chat": ChatPage(state), "agents": AgentsPage(state),
            "models": ModelsPage(state), "settings": SettingsPage(state),
        }
        for key, _ in PAGES:
            self.stack.addWidget(self.pages[key])
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        state.navigate.connect(self.go)
        state.ollama_changed.connect(self.update_engine)
        self.update_engine()
        self.go("chat" if state.running and state.models else "welcome")

    def go(self, key: str) -> None:
        keys = [k for k, _ in PAGES]
        if key in keys:
            self.nav.setCurrentRow(keys.index(key))

    def update_engine(self) -> None:
        self.engine.setText("● Engine running" if self.state.running else "○ Engine stopped")

    def closeEvent(self, e):
        downloads = list(self.state.active_downloads.values())
        for w in downloads:
            w.cancel()
        chat = self.pages["chat"]
        if chat.worker:
            chat.worker.cancel()
            chat.worker.wait(3000)
        if not self.state.settings.get("keep_ollama_running", False):
            self.state.manager.stop()
        super().closeEvent(e)


def main() -> None:
    paths.ensure_dirs()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName(APP_ID)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    icon = desktop_integration.icon_source()
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))

    state = AppState()
    desktop_integration.auto_register(state.settings)   # gives the taskbar/dock its icon
    state.refresh()
    win = MainWindow(state)
    win.show()

    # Quit cleanly (and stop the Ollama we started) on Ctrl+C or logout too.
    def shutdown():
        if not state.settings.get("keep_ollama_running", False):
            state.manager.stop()
    app.aboutToQuit.connect(shutdown)
    signal.signal(signal.SIGTERM, lambda *_: app.quit())
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    ticker = QTimer(win)          # lets Python handle signals while Qt is running
    ticker.timeout.connect(lambda: None)
    ticker.start(500)

    # Start Ollama in the background if it's installed but not running yet.
    if state.installed and not state.running:
        starter = Worker(lambda progress, cancelled: state.manager.start(), win)
        starter.finished.connect(state.refresh)
        starter.start()
        win._starter = starter

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
