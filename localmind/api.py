"""A small client for the Ollama REST API (https://github.com/ollama/ollama/blob/main/docs/api.md)."""
import hashlib
import json
import os
from pathlib import Path
from typing import Callable, Iterator, Optional

import requests


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, host: str = None):
        host = host or os.environ.get("OLLAMA_HOST") or "127.0.0.1:11434"
        if not host.startswith("http"):
            host = "http://" + host
        self.base = host.rstrip("/")

    @property
    def host_port(self) -> str:
        return self.base.split("://", 1)[1]

    def _url(self, path: str) -> str:
        return f"{self.base}{path}"

    @staticmethod
    def _check(r: requests.Response) -> None:
        if r.status_code >= 400:
            try:
                msg = r.json().get("error", r.text)
            except ValueError:
                msg = r.text
            raise OllamaError(msg or f"HTTP {r.status_code}")

    def _stream(self, path: str, payload: dict, timeout=None) -> Iterator[dict]:
        with requests.post(self._url(path), json=payload, stream=True, timeout=timeout) as r:
            self._check(r)
            for line in r.iter_lines():
                if not line:
                    continue
                data = json.loads(line)
                if "error" in data:
                    raise OllamaError(data["error"])
                yield data

    # ----- basic -----
    def version(self) -> Optional[str]:
        try:
            r = requests.get(self._url("/api/version"), timeout=2)
            return r.json().get("version") if r.ok else None
        except (requests.RequestException, ValueError):
            return None

    def list_models(self) -> list[dict]:
        r = requests.get(self._url("/api/tags"), timeout=10)
        self._check(r)
        return sorted(r.json().get("models", []), key=lambda m: m["name"])

    def delete_model(self, name: str) -> None:
        r = requests.delete(self._url("/api/delete"), json={"model": name}, timeout=30)
        self._check(r)

    def pull(self, name: str) -> Iterator[dict]:
        """Yields progress dicts: {status, total?, completed?}."""
        return self._stream("/api/pull", {"model": name, "stream": True})

    def chat(self, model: str, messages: list[dict], options: dict = None,
             think: Optional[bool] = None) -> Iterator[dict]:
        payload = {"model": model, "messages": messages, "stream": True}
        if options:
            payload["options"] = options
        if think is not None:
            payload["think"] = think
        return self._stream("/api/chat", payload)

    # ----- importing a GGUF file -----
    def blob_exists(self, digest: str) -> bool:
        return requests.head(self._url(f"/api/blobs/{digest}"), timeout=10).status_code == 200

    def import_gguf(self, path: Path, name: str, progress: Callable[[str, int, int], None],
                    cancelled: Callable[[], bool]) -> None:
        size = path.stat().st_size
        sha = hashlib.sha256()
        done = 0
        with open(path, "rb") as f:
            while chunk := f.read(8 << 20):
                if cancelled():
                    raise OllamaError("Cancelled")
                sha.update(chunk)
                done += len(chunk)
                progress("Checking the file…", done, size)
        digest = f"sha256:{sha.hexdigest()}"

        if not self.blob_exists(digest):
            def body():
                sent = 0
                with open(path, "rb") as f:
                    while chunk := f.read(8 << 20):
                        if cancelled():
                            raise OllamaError("Cancelled")
                        sent += len(chunk)
                        progress("Copying the model into Ollama…", sent, size)
                        yield chunk
            r = requests.post(self._url(f"/api/blobs/{digest}"), data=body(),
                              headers={"Content-Length": str(size)}, timeout=None)
            self._check(r)

        for status in self._stream("/api/create", {"model": name, "files": {path.name: digest}}):
            progress(status.get("status", "Setting up…"), 0, 0)
