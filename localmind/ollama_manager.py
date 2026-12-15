"""Installs, starts and stops Ollama without the terminal and without root.

Ollama is downloaded from its official release page into the user's home
folder and run as a normal user process while the app is open.
"""
import os
import shutil
import signal
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Callable, Optional

import requests

from . import paths
from .api import OllamaClient
from .system_info import SystemInfo

DOWNLOAD_BASE = "https://ollama.com/download"

Progress = Callable[[str, int, int], None]   # (message, done, total)


class Cancelled(Exception):
    pass


class OllamaManager:
    def __init__(self, client: OllamaClient):
        self.client = client
        self._proc: Optional[subprocess.Popen] = None

    # ---------- discovery ----------
    def is_running(self) -> bool:
        return self.client.version() is not None

    def find_binary(self) -> Optional[Path]:
        """Prefer our own copy, then any Ollama already installed on the system."""
        if paths.OLLAMA_BIN.exists():
            return paths.OLLAMA_BIN
        found = shutil.which("ollama")
        return Path(found) if found else None

    def is_installed(self) -> bool:
        return self.find_binary() is not None

    def uses_private_copy(self) -> bool:
        return paths.OLLAMA_BIN.exists()

    # ---------- install ----------
    @staticmethod
    def packages_for(info: SystemInfo) -> list[str]:
        if info.arch == "arm64":
            return ["ollama-linux-arm64.tar.zst"]
        pkgs = ["ollama-linux-amd64.tar.zst"]
        if info.gpu == "amd":
            pkgs.append("ollama-linux-amd64-rocm.tar.zst")
        return pkgs

    def install(self, info: SystemInfo, progress: Progress, cancelled: Callable[[], bool]) -> None:
        if not info.supported:
            raise RuntimeError(f"Sorry, your processor type ({info.arch}) isn't supported by Ollama.")
        was_running_ours = self._proc is not None
        self.stop()
        staging = Path(tempfile.mkdtemp(prefix="ollama-install-", dir=paths.CACHE_DIR))
        try:
            target = staging / "ollama"
            target.mkdir()
            pkgs = self.packages_for(info)
            for i, name in enumerate(pkgs, 1):
                label = f"({i}/{len(pkgs)}) "
                archive = staging / name
                self._download(f"{DOWNLOAD_BASE}/{name}", archive, label, progress, cancelled)
                self._extract(archive, target, label, progress, cancelled)
                archive.unlink()
            binary = target / "bin" / "ollama"
            if not binary.exists():
                raise RuntimeError("The download didn't contain Ollama. Please try again later.")
            binary.chmod(0o755)
            # Swap in the new copy only once everything succeeded.
            if paths.OLLAMA_DIR.exists():
                shutil.rmtree(paths.OLLAMA_DIR)
            paths.OLLAMA_DIR.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(paths.OLLAMA_DIR))
            progress("Ollama installed", 1, 1)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
            if was_running_ours:
                self.start()

    def uninstall(self) -> None:
        self.stop()
        shutil.rmtree(paths.OLLAMA_DIR, ignore_errors=True)

    @staticmethod
    def _download(url: str, dest: Path, label: str, progress: Progress, cancelled: Callable[[], bool]) -> None:
        with requests.get(url, stream=True, timeout=30) as r:
            r.raise_for_status()
            total = int(r.headers.get("Content-Length", 0))
            done = 0
            last = 0.0
            with open(dest, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 20):
                    if cancelled():
                        raise Cancelled()
                    f.write(chunk)
                    done += len(chunk)
                    now = time.monotonic()
                    if now - last > 0.2:
                        last = now
                        progress(f"{label}Downloading Ollama: {done/1e9:.2f} of {total/1e9:.2f} GB", done, total)

    @staticmethod
    def _extract(archive: Path, dest: Path, label: str, progress: Progress, cancelled: Callable[[], bool]) -> None:
        import zstandard

        total = archive.stat().st_size
        with open(archive, "rb") as raw:
            reader = zstandard.ZstdDecompressor().stream_reader(raw)
            with tarfile.open(fileobj=reader, mode="r|") as tar:
                for member in tar:
                    if cancelled():
                        raise Cancelled()
                    tar.extract(member, dest, filter="data")
                    progress(f"{label}Unpacking Ollama…", raw.tell(), total)

    # ---------- run ----------
    def start(self, timeout: float = 30.0) -> None:
        if self.is_running():
            return
        binary = self.find_binary()
        if binary is None:
            raise RuntimeError("Ollama isn't installed yet.")
        paths.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ)
        env.setdefault("OLLAMA_HOST", self.client.host_port)
        log = open(paths.LOG_FILE, "ab")
        self._proc = subprocess.Popen(
            [str(binary), "serve"], env=env, stdout=log, stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL, start_new_session=True,
        )
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                self._proc = None
                raise RuntimeError(f"Ollama stopped right after starting. Details are in {paths.LOG_FILE}")
            if self.is_running():
                return
            time.sleep(0.3)
        raise RuntimeError("Ollama took too long to start.")

    def stop(self) -> None:
        """Stop Ollama, but only if this app started it."""
        if self._proc and self._proc.poll() is None:
            try:
                os.killpg(self._proc.pid, signal.SIGTERM)
                self._proc.wait(timeout=10)
            except Exception:
                try:
                    os.killpg(self._proc.pid, signal.SIGKILL)
                except Exception:
                    pass
        self._proc = None

    @property
    def started_by_us(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    @staticmethod
    def latest_version() -> Optional[str]:
        """Version tag of the newest Ollama release, read from the download redirect."""
        try:
            r = requests.head(f"{DOWNLOAD_BASE}/ollama-linux-amd64.tar.zst", allow_redirects=False, timeout=10)
            loc = r.headers.get("Location", "")
            r2 = requests.head(loc, allow_redirects=False, timeout=10) if "latest" in loc else None
            loc = r2.headers.get("Location", loc) if r2 is not None else loc
            for part in loc.split("/"):
                if part.startswith("v") and part[1:2].isdigit():
                    return part[1:]
        except Exception:
            pass
        return None
