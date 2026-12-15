"""The Welcome page: gets a complete beginner from nothing to chatting in three clicks."""
from PySide6.QtWidgets import (QHBoxLayout, QProgressBar, QScrollArea, QVBoxLayout, QWidget)

from ..catalog import CATALOG
from .state import AppState
from .widgets import Card, button, label
from .worker import Worker


class SetupPage(QScrollArea):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.worker = None
        self.setWidgetResizable(True)
        inner = QWidget()
        self.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(40, 32, 40, 32)
        lay.setSpacing(16)

        lay.addWidget(label("Welcome to LocalMind 👋", "h1"))
        lay.addWidget(label("Run AI models privately on your own computer. Nothing you type leaves this machine. "
                            "Follow the three steps below. No terminal needed.", "muted"))
        lay.addWidget(label(f"Your computer: {state.sysinfo.describe()}", "muted"))

        # Step 1: engine
        c1 = Card()
        c1.add(label("Step 1 · Get the AI engine", "h2"))
        c1.add(label("LocalMind uses Ollama, a free open-source engine, to run models. "
                     "We'll download it into your home folder (about 1.7 GB). No password needed."))
        self.s1_status = c1.add(label(""))
        self.s1_bar = c1.add(QProgressBar())
        self.s1_bar.hide()
        row = QHBoxLayout()
        self.s1_btn = button("Install Ollama", "primary", self.on_step1)
        self.s1_cancel = button("Cancel", on_click=self.on_cancel)
        self.s1_cancel.hide()
        row.addWidget(self.s1_btn)
        row.addWidget(self.s1_cancel)
        row.addStretch()
        c1.layout_.addLayout(row)
        self.gpu_note = c1.add(label("", "banner"))
        self.gpu_note.hide()
        lay.addWidget(c1)

        # Step 2: first model
        self.pick = self._recommended_model()
        c2 = Card()
        c2.add(label("Step 2 · Download your first model", "h2"))
        c2.add(label(f"We suggest <b>{self.pick.title}</b> ({self.pick.size_gb:.1f} GB). {self.pick.blurb} "
                     "You can get more models any time from the Models page."))
        self.s2_status = c2.add(label(""))
        self.s2_bar = c2.add(QProgressBar())
        self.s2_bar.hide()
        row2 = QHBoxLayout()
        self.s2_btn = button(f"Download {self.pick.title}", "primary",
                             lambda: state.start_pull(self.pick.name))
        row2.addWidget(self.s2_btn)
        row2.addWidget(button("Choose a different model", on_click=lambda: state.navigate.emit("models")))
        row2.addStretch()
        c2.layout_.addLayout(row2)
        lay.addWidget(c2)

        # Step 3: chat
        c3 = Card()
        c3.add(label("Step 3 · Start chatting", "h2"))
        c3.add(label("Talk to a model directly, or pick one of the ready-made agents (helpers with their own instructions). "
                     "Got an agent file from a friend? Load it on the Agents page."))
        row3 = QHBoxLayout()
        self.s3_btn = button("Start chatting", "primary", lambda: state.navigate.emit("chat"))
        row3.addWidget(self.s3_btn)
        row3.addStretch()
        c3.layout_.addLayout(row3)
        lay.addWidget(c3)
        lay.addStretch()

        state.ollama_changed.connect(self.update_view)
        state.models_changed.connect(self.update_view)
        state.download_progress.connect(self.on_dl_progress)
        state.download_finished.connect(self.on_dl_finished)
        self.update_view()

    def _recommended_model(self):
        budget = self.state.sysinfo.recommended_max_model_gb()
        rec = [m for m in CATALOG if "recommended" in m.tags and m.size_gb <= budget]
        if rec:
            return rec[-1]
        fits = [m for m in CATALOG if m.size_gb <= budget]
        return fits[0] if fits else CATALOG[0]

    # ----- view -----
    def update_view(self) -> None:
        s = self.state
        busy = self.worker is not None
        if busy:
            pass
        elif s.running:
            v = s.client.version() or ""
            self.s1_status.setText(f"✅ Ollama {v} is installed and running.")
            self.s1_btn.hide()
        elif s.installed:
            self.s1_status.setText("Ollama is installed but not running.")
            self.s1_btn.setText("Start Ollama")
            self.s1_btn.show()
        else:
            self.s1_status.setText("Ollama isn't installed yet.")
            self.s1_btn.setText("Install Ollama")
            self.s1_btn.show()

        info = s.sysinfo
        if info.gpu == "nvidia" and not info.nvidia_driver_ok:
            self.gpu_note.setText("💡 You have an NVIDIA graphics card, but its driver isn't installed. "
                                  "Models will still work, just slower. For a big speed boost, install the "
                                  "NVIDIA driver from your system's 'Additional Drivers' or software app.")
            self.gpu_note.show()
        elif info.gpu == "amd":
            self.gpu_note.setText("💡 AMD graphics card found. We'll also download the AMD speed-up package.")
            self.gpu_note.show()

        has_any = bool(s.models)
        downloading = self.pick.name in s.active_downloads
        self.s2_btn.setEnabled(s.running and not downloading and not s.has_model(self.pick.name))
        if s.has_model(self.pick.name):
            self.s2_status.setText(f"✅ {self.pick.title} is ready.")
            self.s2_bar.hide()
        elif has_any and not downloading:
            self.s2_status.setText(f"✅ You have {len(s.models)} model(s) ready.")
        elif not s.running:
            self.s2_status.setText("Finish step 1 first.")
        elif not downloading:
            self.s2_status.setText("")
        self.s3_btn.setEnabled(has_any)

    # ----- step 1 -----
    def on_step1(self) -> None:
        s = self.state
        if s.installed:
            job = lambda progress, cancelled: s.manager.start()
            self.s1_status.setText("Starting Ollama…")
        else:
            def job(progress, cancelled):
                s.manager.install(s.sysinfo, progress, cancelled)
                progress("Starting Ollama…", 0, 0)
                s.manager.start()
            self.s1_status.setText("Getting ready…")
            self.s1_bar.show()
            self.s1_cancel.show()
        self.s1_btn.setEnabled(False)
        self.worker = Worker(job, self)
        self.worker.progress.connect(self.on_s1_progress)
        self.worker.succeeded.connect(lambda _: self.on_s1_done(None))
        self.worker.failed.connect(self.on_s1_done)
        self.worker.start()

    def on_s1_progress(self, msg, done, total) -> None:
        self.s1_status.setText(msg)
        if total:
            self.s1_bar.setRange(0, 1000)
            self.s1_bar.setValue(int(done / total * 1000))
        else:
            self.s1_bar.setRange(0, 0)

    def on_s1_done(self, error) -> None:
        self.worker = None
        self.s1_bar.hide()
        self.s1_cancel.hide()
        self.s1_btn.setEnabled(True)
        self.state.refresh()
        self.update_view()
        if error:
            self.s1_status.setText(f"❌ {error}")

    def on_cancel(self) -> None:
        if self.worker:
            self.worker.cancel()
            self.s1_status.setText("Cancelling…")

    # ----- step 2 -----
    def on_dl_progress(self, name, msg, frac) -> None:
        if name != self.pick.name:
            return
        self.s2_bar.show()
        self.s2_status.setText(msg)
        if frac < 0:
            self.s2_bar.setRange(0, 0)
        else:
            self.s2_bar.setRange(0, 1000)
            self.s2_bar.setValue(int(frac * 1000))
        self.s2_btn.setEnabled(False)

    def on_dl_finished(self, name, ok, msg) -> None:
        if name != self.pick.name:
            return
        self.s2_bar.hide()
        self.s2_status.setText(("✅ " if ok else "❌ ") + msg)
        self.update_view()
