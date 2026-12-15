"""Fast checks that don't need Ollama or the internet."""
import json

import pytest

from localmind import storage
from localmind.catalog import CATALOG
from localmind.ollama_manager import OllamaManager
from localmind.system_info import SystemInfo


def test_agent_share_roundtrip(tmp_path):
    a = storage.Agent(name="Tutor", model="qwen3:4b", system_prompt="Be kind", temperature=0.3)
    f = tmp_path / "tutor.agent.json"
    storage.export_agent(a, f)
    data = json.loads(f.read_text())
    assert data["format"] == "localmind-agent" and "id" not in data["agent"]
    b = storage.import_agent(f)
    assert (b.name, b.model, b.system_prompt, b.temperature) == ("Tutor", "qwen3:4b", "Be kind", 0.3)
    assert b.id != a.id


def test_agent_file_needs_name_and_model(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text(json.dumps({"name": "No model"}))
    with pytest.raises(ValueError):
        storage.import_agent(f)


def test_example_agents_load():
    from pathlib import Path
    for f in (Path(__file__).parent.parent / "examples" / "agents").glob("*.json"):
        assert storage.import_agent(f).model


def test_packages_for_hardware():
    base = dict(ram_gb=16, gpu_name="", nvidia_driver_ok=True)
    assert OllamaManager.packages_for(SystemInfo(arch="amd64", gpu="none", **base)) == ["ollama-linux-amd64.tar.zst"]
    assert "ollama-linux-amd64-rocm.tar.zst" in OllamaManager.packages_for(SystemInfo(arch="amd64", gpu="amd", **base))
    assert OllamaManager.packages_for(SystemInfo(arch="arm64", gpu="none", **base)) == ["ollama-linux-arm64.tar.zst"]


def test_catalog_sorted_and_named():
    assert all(":" in m.name or m.name == "phi4-mini" for m in CATALOG)
    sizes = [m.size_gb for m in CATALOG]
    assert sizes == sorted(sizes)


def test_main_window_builds_without_ollama(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("OLLAMA_HOST", "127.0.0.1:1")   # nothing listening
    import importlib
    from localmind import paths
    importlib.reload(paths)
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    assert QApplication.instance() or QApplication([])
    from localmind.app import MainWindow
    from localmind.ui.state import AppState
    monkeypatch.setattr(paths, "OLLAMA_BIN", tmp_path / "none")
    st = AppState()
    st.manager.find_binary = lambda: None
    st.refresh()
    win = MainWindow(st)
    assert win.stack.count() == 5
    assert not st.running


def test_desktop_entry_points_at_appimage(tmp_path, monkeypatch):
    monkeypatch.setenv("APPIMAGE", "/home/someone/Apps/LocalMind.AppImage")
    from localmind import desktop_integration as di
    entry = di.desktop_entry()
    assert 'Exec="/home/someone/Apps/LocalMind.AppImage"' in entry
    assert "StartupWMClass=LocalMind" in entry and "localmind.png" in entry
    assert di.icon_source("localmind.png").exists()
