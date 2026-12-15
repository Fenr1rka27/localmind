"""Shared state that every page can read and react to."""
from PySide6.QtCore import QObject, QTimer, Signal

from .. import storage, system_info
from ..api import OllamaClient
from ..ollama_manager import OllamaManager


class AppState(QObject):
    ollama_changed = Signal()     # installed / running status changed
    models_changed = Signal()
    agents_changed = Signal()
    navigate = Signal(str)        # ask the window to switch page
    start_chat = Signal(object)   # an Agent or a model name
    download_progress = Signal(str, str, float)   # model, message, fraction (-1 = unknown)
    download_finished = Signal(str, bool, str)    # model, ok, message

    def __init__(self):
        super().__init__()
        self.client = OllamaClient()
        self.manager = OllamaManager(self.client)
        self.sysinfo = system_info.detect()
        self.settings = storage.load_settings()
        self.agents = storage.load_agents()
        self.models: list[dict] = []
        self.running = False
        self.installed = self.manager.is_installed()
        self.active_downloads: dict[str, object] = {}   # model name -> Worker

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(5000)

    # ----- status -----
    def refresh(self) -> None:
        running = self.manager.is_running()
        installed = running or self.manager.is_installed()
        changed = (running, installed) != (self.running, self.installed)
        self.running, self.installed = running, installed
        if changed:
            self.ollama_changed.emit()
        self.refresh_models()

    def refresh_models(self) -> None:
        models = []
        if self.running:
            try:
                models = self.client.list_models()
            except Exception:
                models = self.models
        if [m["name"] for m in models] != [m["name"] for m in self.models]:
            self.models = models
            self.models_changed.emit()

    def model_names(self) -> list[str]:
        return [m["name"] for m in self.models]

    def has_model(self, name: str) -> bool:
        names = set(self.model_names())
        return name in names or (":" not in name and f"{name}:latest" in names)

    # ----- model downloads -----
    def start_pull(self, name: str) -> None:
        from .worker import Worker
        name = name.strip()
        if not name or name in self.active_downloads:
            return

        def job(progress, cancelled):
            layers: dict[str, tuple[int, int]] = {}
            for st in self.client.pull(name):
                if cancelled():
                    raise RuntimeError("Cancelled")
                status = st.get("status", "")
                if st.get("digest") and st.get("total"):
                    layers[st["digest"]] = (st.get("completed", 0), st["total"])
                    done = sum(c for c, _ in layers.values())
                    total = sum(t for _, t in layers.values())
                    progress(f"Downloading… {done/1e9:.2f} of {total/1e9:.2f} GB", done, total)
                else:
                    progress(status.capitalize() + "…", 0, 0)

        w = Worker(job, self)
        self.active_downloads[name] = w
        w.progress.connect(lambda m, d, t: self.download_progress.emit(name, m, (d / t) if t else -1.0))

        def finish(ok, msg):
            self.active_downloads.pop(name, None)
            self.refresh_models()
            self.download_finished.emit(name, ok, msg)
            w.deleteLater()
        w.succeeded.connect(lambda _: finish(True, f"{name} is ready to use"))
        w.failed.connect(lambda m: finish(False, m))
        w.start()
        self.download_progress.emit(name, "Starting download…", -1.0)

    def cancel_pull(self, name: str) -> None:
        w = self.active_downloads.get(name)
        if w:
            w.cancel()

    # ----- agents -----
    def save_agents(self) -> None:
        storage.save_agents(self.agents)
        self.agents_changed.emit()

    def agent_by_id(self, agent_id):
        return next((a for a in self.agents if a.id == agent_id), None)

    def save_settings(self) -> None:
        storage.save_settings(self.settings)
