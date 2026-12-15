"""The Agents page: ready-made helpers. Load an agent file from someone and it just works."""
from pathlib import Path

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
                               QFormLayout, QHBoxLayout, QLineEdit, QMessageBox, QPlainTextEdit,
                               QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from .. import storage
from ..catalog import CATALOG
from ..storage import Agent
from .models_page import _clear
from .state import AppState
from .widgets import Card, button, label


class AgentDialog(QDialog):
    def __init__(self, state: AppState, agent: Agent, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit agent")
        self.setMinimumWidth(520)
        self.agent = agent
        form = QFormLayout(self)
        self.emoji = QLineEdit(agent.emoji)
        self.emoji.setMaxLength(4)
        self.name = QLineEdit(agent.name)
        self.desc = QLineEdit(agent.description)
        self.model = QComboBox()
        self.model.setEditable(True)
        names = state.model_names() + [c.name for c in CATALOG if c.name not in state.model_names()]
        self.model.addItems(names)
        self.model.setCurrentText(agent.model)
        self.prompt = QPlainTextEdit(agent.system_prompt)
        self.prompt.setPlaceholderText("How should this agent behave? e.g. 'You are a patient maths tutor for kids.'")
        self.greeting = QLineEdit(agent.greeting)
        self.temp = QDoubleSpinBox()
        self.temp.setRange(0, 2)
        self.temp.setSingleStep(0.1)
        self.temp.setValue(agent.temperature)
        self.ctx = QSpinBox()
        self.ctx.setRange(512, 262144)
        self.ctx.setSingleStep(1024)
        self.ctx.setValue(agent.context_length)

        form.addRow("Icon", self.emoji)
        form.addRow("Name", self.name)
        form.addRow("Short description", self.desc)
        form.addRow("Model", self.model)
        form.addRow("Instructions", self.prompt)
        form.addRow("First message (optional)", self.greeting)
        form.addRow("Creativity (0 = precise, 1+ = creative)", self.temp)
        form.addRow("Memory length (tokens)", self.ctx)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def accept(self):
        if not self.name.text().strip() or not self.model.currentText().strip():
            QMessageBox.warning(self, "Missing info", "Please give the agent a name and a model.")
            return
        a = self.agent
        a.emoji = self.emoji.text().strip() or "🤖"
        a.name = self.name.text().strip()
        a.description = self.desc.text().strip()
        a.model = self.model.currentText().strip()
        a.system_prompt = self.prompt.toPlainText().strip()
        a.greeting = self.greeting.text().strip()
        a.temperature = self.temp.value()
        a.context_length = self.ctx.value()
        super().accept()


class AgentsPage(QScrollArea):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.setWidgetResizable(True)
        inner = QWidget()
        self.setWidget(inner)
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(40, 32, 40, 32)
        lay.setSpacing(14)
        lay.addWidget(label("Agents", "h1"))
        lay.addWidget(label("An agent is a model with its own name, instructions and settings. "
                            "Load an agent file someone shared with you, and LocalMind downloads anything it needs.",
                            "muted"))
        row = QHBoxLayout()
        row.addWidget(button("📂  Load agent file…", "primary", self.load_file))
        row.addWidget(button("＋  Create new agent", on_click=self.create))
        row.addStretch()
        lay.addLayout(row)
        self.box = QVBoxLayout()
        lay.addLayout(self.box)
        lay.addStretch()
        state.agents_changed.connect(self.rebuild)
        state.models_changed.connect(self.rebuild)
        state.download_finished.connect(lambda *_: self.rebuild())
        self.rebuild()

    def rebuild(self) -> None:
        _clear(self.box)
        for a in self.state.agents:
            card = Card()
            row = QHBoxLayout()
            if self.state.has_model(a.model):
                status = f"<span style='color:#2a9d55'>✓ {a.model}</span>"
            elif a.model in self.state.active_downloads:
                status = f"<span style='color:gray'>Downloading {a.model}…</span>"
            else:
                status = f"<span style='color:#c80'>needs {a.model} (not downloaded)</span>"
            row.addWidget(label(f"<span style='font-size:22px'>{a.emoji}</span> <b>{a.name}</b> · {status}"
                                f"<br>{a.description}"), 1)
            row.addWidget(button("Chat", "primary", lambda _=False, x=a: self.chat(x)))
            row.addWidget(button("Edit", on_click=lambda _=False, x=a: self.edit(x)))
            row.addWidget(button("Share…", on_click=lambda _=False, x=a: self.export(x)))
            row.addWidget(button("Delete", "danger", lambda _=False, x=a: self.delete(x)))
            card.layout_.addLayout(row)
            self.box.addWidget(card)

    def ensure_model(self, agent: Agent) -> None:
        """Make the agent 'just work': fetch its model if it isn't here yet."""
        if self.state.running and not self.state.has_model(agent.model):
            self.state.start_pull(agent.model)

    def chat(self, agent: Agent) -> None:
        self.ensure_model(agent)
        self.state.start_chat.emit(agent)

    def create(self) -> None:
        model = self.state.model_names()[0] if self.state.models else "llama3.2:3b"
        agent = Agent(name="", model=model)
        if AgentDialog(self.state, agent, self).exec():
            self.state.agents.append(agent)
            self.state.save_agents()
            self.ensure_model(agent)

    def edit(self, agent: Agent) -> None:
        if AgentDialog(self.state, agent, self).exec():
            self.state.save_agents()
            self.ensure_model(agent)

    def delete(self, agent: Agent) -> None:
        if QMessageBox.question(self, "Delete agent?", f"Delete the agent “{agent.name}”? "
                                "Its model stays installed.") == QMessageBox.Yes:
            self.state.agents.remove(agent)
            self.state.save_agents()

    def export(self, agent: Agent) -> None:
        default = str(Path.home() / f"{agent.name.replace(' ', '-').lower()}.agent.json")
        path, _ = QFileDialog.getSaveFileName(self, "Save agent file", default, "Agent files (*.json)")
        if path:
            storage.export_agent(agent, Path(path))
            QMessageBox.information(self, "Saved", "Send this file to a friend. They can load it in LocalMind "
                                                   "with “Load agent file”.")

    def load_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Load an agent", str(Path.home()), "Agent files (*.json)")
        if not path:
            return
        try:
            agent = storage.import_agent(Path(path))
        except Exception as e:
            QMessageBox.warning(self, "Couldn't load that file", f"This doesn't look like an agent file.\n\n{e}")
            return
        self.state.agents.append(agent)
        self.state.save_agents()
        if not self.state.running:
            QMessageBox.information(self, "Almost there", f"Loaded {agent.name}. Start Ollama on the Welcome page "
                                                          f"and it will download {agent.model} for you.")
            return
        self.ensure_model(agent)
        self.state.start_chat.emit(agent)
