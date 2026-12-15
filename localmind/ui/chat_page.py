"""The Chat page: a list of saved chats on the left, the conversation on the right."""
import html

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QPlainTextEdit, QSplitter, QTextBrowser, QVBoxLayout, QWidget)

from .. import storage
from ..storage import Agent, Chat
from .state import AppState
from .widgets import button, label
from .worker import Worker


class InputBox(QPlainTextEdit):
    """Enter sends, Shift+Enter adds a new line."""
    def __init__(self, on_send):
        super().__init__()
        self.on_send = on_send
        self.setPlaceholderText("Type a message… (Enter to send, Shift+Enter for a new line)")
        self.setFixedHeight(90)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not (e.modifiers() & Qt.ShiftModifier):
            self.on_send()
            return
        super().keyPressEvent(e)


class ChatPage(QWidget):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.chats = storage.load_chats()
        self.chat: Chat | None = None
        self.worker: Worker | None = None
        self.partial = ""
        self.thinking = False

        split = QSplitter()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(split)

        # left: chat list
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 16, 6, 12)
        ll.addWidget(button("＋  New chat", "primary", self.new_chat))
        self.list = QListWidget()
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.currentItemChanged.connect(self.on_select)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self.on_list_menu)
        ll.addWidget(self.list)
        split.addWidget(left)

        # right: conversation
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 16, 16, 12)
        top = QHBoxLayout()
        top.addWidget(label("Talk to:", wrap=False))
        self.who = QComboBox()
        self.who.setMinimumWidth(280)
        self.who.activated.connect(self.on_who_changed)
        top.addWidget(self.who)
        top.addStretch()
        rl.addLayout(top)
        self.banner = label("", "banner")
        self.banner.hide()
        self.banner_btn = button("Download it", "primary", self.download_missing)
        self.banner_btn.hide()
        brow = QHBoxLayout()
        brow.addWidget(self.banner, 1)
        brow.addWidget(self.banner_btn)
        rl.addLayout(brow)

        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        rl.addWidget(self.view, 1)

        bottom = QHBoxLayout()
        self.input = InputBox(self.send)
        bottom.addWidget(self.input, 1)
        col = QVBoxLayout()
        self.send_btn = button("Send", "primary", self.send)
        self.stop_btn = button("Stop", on_click=self.stop)
        self.stop_btn.hide()
        col.addWidget(self.send_btn)
        col.addWidget(self.stop_btn)
        col.addStretch()
        bottom.addLayout(col)
        rl.addLayout(bottom)
        split.addWidget(right)
        split.setSizes([240, 760])

        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.new_chat)

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self.render)

        state.models_changed.connect(self.fill_who)
        state.agents_changed.connect(self.fill_who)
        state.ollama_changed.connect(self.update_banner)
        state.download_finished.connect(lambda *_: self.update_banner())
        state.start_chat.connect(self.start_with)

        self.fill_who()
        self.fill_list()
        if self.chats:
            self.list.setCurrentRow(0)
        else:
            self.new_chat()

    # ---------- talking-to selector ----------
    def fill_who(self) -> None:
        current = self.who.currentData()
        self.who.clear()
        for a in self.state.agents:
            self.who.addItem(f"{a.emoji}  {a.name}", f"agent:{a.id}")
        if self.state.models:
            self.who.insertSeparator(self.who.count())
            for m in self.state.model_names():
                self.who.addItem(f"🧠  {m}", f"model:{m}")
        if current:
            idx = self.who.findData(current)
            if idx >= 0:
                self.who.setCurrentIndex(idx)
        elif self.chat:
            self.select_who_for(self.chat)
        self.update_banner()

    def select_who_for(self, chat: Chat) -> None:
        data = f"agent:{chat.agent_id}" if chat.agent_id else f"model:{chat.model}"
        idx = self.who.findData(data)
        if idx < 0 and chat.model:
            self.who.addItem(f"🧠  {chat.model}", f"model:{chat.model}")
            idx = self.who.count() - 1
        if idx >= 0:
            self.who.setCurrentIndex(idx)

    def current_target(self) -> tuple[Agent | None, str]:
        data = self.who.currentData()
        if not data:
            return None, ""
        kind, value = data.split(":", 1)
        if kind == "agent":
            agent = self.state.agent_by_id(value)
            return agent, agent.model if agent else ""
        return None, value

    def on_who_changed(self, *_):
        if not self.chat:
            return
        agent, model = self.current_target()
        self.chat.agent_id = agent.id if agent else None
        self.chat.model = model
        if not self.chat.messages:
            self.render()
        else:
            self.chat.save()
        self.update_banner()

    def update_banner(self) -> None:
        agent, model = self.current_target()
        self.banner_btn.hide()
        if not self.state.running:
            self.banner.setText("Ollama isn't running. Open the Welcome page to start it.")
            self.banner.show()
        elif not self.state.models:
            self.banner.setText("You don't have any models yet. Get one on the Models page.")
            self.banner.show()
        elif model and not self.state.has_model(model):
            if model in self.state.active_downloads:
                self.banner.setText(f"Downloading {model}… you can chat once it's done.")
            else:
                self.banner.setText(f"This needs the model {model}, which isn't downloaded yet.")
                self.banner_btn.show()
            self.banner.show()
        else:
            self.banner.hide()
        self.send_btn.setEnabled(self.worker is None)

    def download_missing(self) -> None:
        _, model = self.current_target()
        if model:
            self.state.start_pull(model)
            self.update_banner()

    def start_with(self, target) -> None:
        """Open a fresh chat with an agent or a model (called from other pages)."""
        self.state.navigate.emit("chat")
        self.new_chat()
        data = f"agent:{target.id}" if isinstance(target, Agent) else f"model:{target}"
        idx = self.who.findData(data)
        if idx >= 0:
            self.who.setCurrentIndex(idx)
            self.on_who_changed()
        self.input.setFocus()

    # ---------- chat list ----------
    def fill_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for c in self.chats:
            item = QListWidgetItem(c.title)
            item.setData(Qt.UserRole, c.id)
            self.list.addItem(item)
            if self.chat and c.id == self.chat.id:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)

    def new_chat(self) -> None:
        if self.worker:
            return
        if self.chat and not self.chat.messages:
            self.list.setCurrentRow(self.chats.index(self.chat))
            return
        agent, model = self.current_target()
        if not model and self.state.models:
            model = self.state.model_names()[0]
        self.chat = Chat(model=model, agent_id=agent.id if agent else None)
        self.chats.insert(0, self.chat)
        self.fill_list()
        self.render()
        self.input.setFocus()

    def on_select(self, item, _prev=None) -> None:
        if not item:
            return
        if self.worker:
            self.stop()
        cid = item.data(Qt.UserRole)
        self.chat = next((c for c in self.chats if c.id == cid), None)
        if self.chat:
            self.select_who_for(self.chat)
        self.update_banner()
        self.render()

    def on_list_menu(self, pos) -> None:
        item = self.list.itemAt(pos)
        if not item:
            return
        menu = QMenu(self)
        delete = menu.addAction("Delete chat")
        if menu.exec(self.list.mapToGlobal(pos)) == delete:
            cid = item.data(Qt.UserRole)
            chat = next(c for c in self.chats if c.id == cid)
            if chat.messages and QMessageBox.question(self, "Delete chat?", f"Delete “{chat.title}”?") != QMessageBox.Yes:
                return
            if self.worker and chat is self.chat:
                self.stop()
            chat.delete()
            self.chats.remove(chat)
            if chat is self.chat:
                self.chat = None
            self.fill_list()
            if self.chats:
                self.list.setCurrentRow(0)
            else:
                self.new_chat()

    # ---------- sending ----------
    def send(self) -> None:
        text = self.input.toPlainText().strip()
        if not text or self.worker or not self.chat:
            return
        agent, model = self.current_target()
        if not model:
            QMessageBox.information(self, "Pick a model", "Choose who to talk to at the top first.")
            return
        if not self.state.running or not self.state.has_model(model):
            self.update_banner()
            return
        self.input.clear()
        self.chat.model = model
        self.chat.agent_id = agent.id if agent else None
        if not self.chat.messages and agent and agent.greeting:
            self.chat.messages.append({"role": "assistant", "content": agent.greeting})
        self.chat.messages.append({"role": "user", "content": text})
        if self.chat.title == "New chat":
            self.chat.title = text[:40] + ("…" if len(text) > 40 else "")
        self.chat.save()
        self.chats.remove(self.chat)
        self.chats.insert(0, self.chat)
        self.fill_list()

        messages = list(self.chat.messages)
        if agent and agent.system_prompt:
            messages.insert(0, {"role": "system", "content": agent.system_prompt})
        options = agent.options() if agent else None
        client = self.state.client
        self.partial = ""
        self.thinking = False

        def job(progress, cancelled):
            for part in client.chat(model, messages, options):
                if cancelled():
                    break
                msg = part.get("message", {})
                if msg.get("thinking"):
                    progress("think", "", 0)
                if msg.get("content"):
                    progress("text", msg["content"], 0)
            return None

        self.worker = Worker(job, self)
        self.worker.progress.connect(self.on_chunk)
        self.worker.succeeded.connect(lambda _: self.on_reply_done(None))
        self.worker.failed.connect(self.on_reply_done)
        self.send_btn.hide()
        self.stop_btn.show()
        self.render()
        self.worker.start()

    def on_chunk(self, kind, text, _):
        if kind == "think":
            self.thinking = True
        else:
            self.thinking = False
            self.partial += text
        if not self._render_timer.isActive():
            self._render_timer.start(60)

    def on_reply_done(self, error) -> None:
        chat = self.chat
        if self.partial and chat:
            chat.messages.append({"role": "assistant", "content": self.partial})
        if error and error != "Cancelled" and chat:
            chat.messages.append({"role": "error", "content": error})
        if chat:
            chat.save()
        self.partial = ""
        self.worker = None
        self.stop_btn.hide()
        self.send_btn.show()
        self.update_banner()
        self.render()

    def stop(self) -> None:
        if self.worker:
            self.worker.cancel()

    # ---------- rendering ----------
    def render(self) -> None:
        chat = self.chat
        if not chat:
            self.view.clear()
            return
        agent = self.state.agent_by_id(chat.agent_id) if chat.agent_id else None
        name = f"{agent.emoji} {agent.name}" if agent else (chat.model or "Assistant")
        parts = []
        msgs = list(chat.messages)
        if not msgs:
            intro = (agent.greeting or agent.description) if agent else ""
            parts.append(f"### Say hello to {name}\n\n{intro}\n\nEverything stays on your computer.")
        for m in msgs:
            if m["role"] == "user":
                parts.append(f"**🙂 You**\n\n{m['content']}")
            elif m["role"] == "assistant":
                parts.append(f"**{name}**\n\n{m['content']}")
            elif m["role"] == "error":
                parts.append(f"**⚠️ Something went wrong:** {html.escape(m['content'])}")
        if self.worker:
            body = self.partial or ("_Thinking…_" if self.thinking else "_…_")
            parts.append(f"**{name}**\n\n{body}")
        bar = self.view.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 30
        self.view.setMarkdown("\n\n---\n\n".join(parts))
        if at_bottom or not self.worker:
            bar.setValue(bar.maximum())
