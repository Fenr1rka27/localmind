"""Runs slow jobs (downloads, chats) in the background so the window never freezes."""
from typing import Callable

from PySide6.QtCore import QThread, Signal


class Worker(QThread):
    """Calls fn(progress, cancelled). progress(msg, done, total) updates the UI."""
    progress = Signal(str, object, object)
    failed = Signal(str)
    succeeded = Signal(object)

    def __init__(self, fn: Callable, parent=None):
        super().__init__(parent)
        self._fn = fn
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def is_cancelled(self) -> bool:
        return self._cancel

    def run(self) -> None:
        try:
            result = self._fn(lambda m, d=0, t=0: self.progress.emit(m, d, t), self.is_cancelled)
        except Exception as e:  # shown to the user in plain words
            if self._cancel:
                self.failed.emit("Cancelled")
            else:
                self.failed.emit(friendly_error(e))
            return
        self.succeeded.emit(result)


def friendly_error(e: Exception) -> str:
    import requests
    if isinstance(e, requests.ConnectionError):
        return "Couldn't connect. Check your internet connection (or that Ollama is running) and try again."
    if isinstance(e, requests.Timeout):
        return "The connection timed out. Please try again."
    if isinstance(e, OSError) and e.errno == 28:
        return "Your disk is full. Free up some space and try again."
    msg = str(e) or e.__class__.__name__
    if "not found" in msg and "model" in msg:
        return "That model isn't downloaded yet. Open the Models tab to get it."
    return msg
