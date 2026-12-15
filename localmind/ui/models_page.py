"""The Models page: see what's installed, download more, or import a .gguf file."""
from pathlib import Path

from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QInputDialog, QLineEdit, QMessageBox,
                               QProgressBar, QScrollArea, QVBoxLayout, QWidget)

from ..catalog import CATALOG
from .state import AppState
from .widgets import Card, button, human_size, label
from .worker import Worker


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _clear(item.layout())


class ModelsPage(QScrollArea):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.bars: dict[str, tuple] = {}
        self.import_worker = None
        self.setWidgetResizable(True)
        inner = QWidget()
        self.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(40, 32, 40, 32)
        lay.setSpacing(14)

        lay.addWidget(label("Models", "h1"))
        self.offline = label("", "banner")
        lay.addWidget(self.offline)

        lay.addWidget(label("On this computer", "h2"))
        self.installed_box = QVBoxLayout()
        lay.addLayout(self.installed_box)

        lay.addWidget(label("Get more models", "h2"))
        budget = state.sysinfo.recommended_max_model_gb()
        lay.addWidget(label(f"Models marked ⚠️ are probably too big for your computer "
                            f"(about {budget:.0f} GB is comfortable). They may run very slowly.", "muted"))
        self.catalog_box = QVBoxLayout()
        lay.addLayout(self.catalog_box)

        other = Card()
        other.add(label("Something else?", "h2"))
        other.add(label('Type any name from <a href="https://ollama.com/library">ollama.com/library</a>, '
                        "for example <i>llama3.1:8b</i>. Or load a model file (.gguf) you downloaded elsewhere."))
        row = QHBoxLayout()
        self.other_name = QLineEdit()
        self.other_name.setPlaceholderText("model name, e.g. mistral-nemo")
        self.other_name.returnPressed.connect(self.download_other)
        row.addWidget(self.other_name, 1)
        self.other_btn = button("Download", "primary", self.download_other)
        row.addWidget(self.other_btn)
        self.import_btn = button("Load a .gguf file…", on_click=self.import_gguf)
        row.addWidget(self.import_btn)
        other.layout_.addLayout(row)
        self.other_status = other.add(label(""))
        self.other_bar = other.add(QProgressBar())
        self.other_bar.hide()
        lay.addWidget(other)
        lay.addStretch()

        state.models_changed.connect(self.rebuild)
        state.ollama_changed.connect(self.rebuild)
        state.download_progress.connect(self.on_progress)
        state.download_finished.connect(self.on_finished)
        self.rebuild()

    # ----- building lists -----
    def rebuild(self) -> None:
        s = self.state
        self.offline.setVisible(not s.running)
        self.offline.setText("Ollama isn't running. Go to the Welcome page to install or start it.")
        for w in (self.other_btn, self.import_btn):
            w.setEnabled(s.running)

        _clear(self.installed_box)
        self.bars.clear()
        if not s.models:
            self.installed_box.addWidget(label("No models yet. Pick one below to get started.", "muted"))
        for m in s.models:
            card = Card()
            row = QHBoxLayout()
            details = m.get("details", {})
            info = " · ".join(x for x in (human_size(m.get("size", 0)), details.get("parameter_size", ""),
                                          details.get("family", "")) if x)
            row.addWidget(label(f"<b>{m['name']}</b><br><span style='color:gray'>{info}</span>"), 1)
            row.addWidget(button("Chat", on_click=lambda _=False, n=m["name"]: s.start_chat.emit(n)))
            row.addWidget(button("Delete", "danger", lambda _=False, n=m["name"]: self.delete(n)))
            card.layout_.addLayout(row)
            self.installed_box.addWidget(card)

        _clear(self.catalog_box)
        budget = s.sysinfo.recommended_max_model_gb()
        for c in CATALOG:
            card = Card()
            row = QHBoxLayout()
            warn = " ⚠️" if c.size_gb > budget else ""
            tags = "".join(f" <span style='color:#6d5dfc'>#{t}</span>" for t in c.tags)
            row.addWidget(label(f"<b>{c.title}</b>{warn} <span style='color:gray'>{c.size_gb:.1f} GB · {c.name}</span>"
                                f"{tags}<br>{c.blurb}"), 1)
            if s.has_model(c.name):
                btn = button("Installed ✓")
                btn.setEnabled(False)
            elif c.name in s.active_downloads:
                btn = button("Cancel", on_click=lambda _=False, n=c.name: s.cancel_pull(n))
            else:
                btn = button("Download", "primary", lambda _=False, n=c.name: self.download(n))
                btn.setEnabled(s.running)
            row.addWidget(btn)
            card.layout_.addLayout(row)
            st = label("", "muted")
            bar = QProgressBar()
            st.hide()
            bar.hide()
            card.add(st)
            card.add(bar)
            self.bars[c.name] = (st, bar)
            self.catalog_box.addWidget(card)

    # ----- actions -----
    def download(self, name: str) -> None:
        self.state.start_pull(name)
        self.rebuild()

    def download_other(self) -> None:
        name = self.other_name.text().strip()
        if name:
            self.bars[name] = (self.other_status, self.other_bar)
            self.state.start_pull(name)

    def delete(self, name: str) -> None:
        if QMessageBox.question(self, "Delete model?",
                                f"Delete {name}? You can download it again later.") != QMessageBox.Yes:
            return
        try:
            self.state.client.delete_model(name)
        except Exception as e:
            QMessageBox.warning(self, "Couldn't delete", str(e))
        self.state.refresh_models()

    def on_progress(self, name, msg, frac) -> None:
        st, bar = self.bars.get(name, (self.other_status, self.other_bar))
        st.show()
        bar.show()
        st.setText(msg)
        if frac < 0:
            bar.setRange(0, 0)
        else:
            bar.setRange(0, 1000)
            bar.setValue(int(frac * 1000))

    def on_finished(self, name, ok, msg) -> None:
        if not ok:
            st, bar = self.bars.get(name, (self.other_status, self.other_bar))
            st.setText(f"❌ {msg}")
            bar.hide()
            if msg != "Cancelled":
                QMessageBox.warning(self, "Download failed", f"{name}: {msg}")
        self.rebuild()

    def import_gguf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose a model file", str(Path.home()), "Model files (*.gguf)")
        if not path:
            return
        default = Path(path).stem.lower().replace(" ", "-").replace("_", "-")
        name, ok = QInputDialog.getText(self, "Name this model", "What should this model be called?", text=default)
        name = name.strip().lower().replace(" ", "-")
        if not ok or not name:
            return
        self.import_btn.setEnabled(False)
        self.other_bar.show()
        self.import_worker = Worker(lambda progress, cancelled:
                                    self.state.client.import_gguf(Path(path), name, progress, cancelled), self)
        self.import_worker.progress.connect(lambda m, d, t: self.on_progress("__import__", m, d / t if t else -1))
        self.import_worker.succeeded.connect(lambda _: self._import_done(f"✅ {name} is ready to use"))
        self.import_worker.failed.connect(lambda m: self._import_done(f"❌ {m}"))
        self.import_worker.start()

    def _import_done(self, msg) -> None:
        self.import_worker = None
        self.import_btn.setEnabled(True)
        self.other_bar.hide()
        self.other_status.setText(msg)
        self.state.refresh_models()
