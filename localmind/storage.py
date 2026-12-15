"""Saves chats, agents and settings as simple JSON files in the user's home folder."""
import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Optional

from . import paths


def _read(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    tmp.replace(path)


# ---------------- settings ----------------
def load_settings() -> dict:
    return _read(paths.SETTINGS_FILE, {})


def save_settings(settings: dict) -> None:
    _write(paths.SETTINGS_FILE, settings)


# ---------------- agents ----------------
AGENT_FILE_FORMAT = "localmind-agent"


@dataclass
class Agent:
    """A named helper: a model plus instructions and settings. Shareable as a .json file."""
    name: str
    model: str
    system_prompt: str = ""
    temperature: float = 0.7
    context_length: int = 4096
    emoji: str = "🤖"
    description: str = ""
    greeting: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def options(self) -> dict:
        return {"temperature": self.temperature, "num_ctx": self.context_length}

    def to_share_dict(self) -> dict:
        d = asdict(self)
        d.pop("id")
        return {"format": AGENT_FILE_FORMAT, "version": 1, "agent": d}

    @classmethod
    def from_dict(cls, d: dict) -> "Agent":
        if d.get("format") == AGENT_FILE_FORMAT:
            d = d["agent"]
        if not d.get("name") or not d.get("model"):
            raise ValueError("This file is missing the agent's name or model.")
        allowed = {f for f in cls.__dataclass_fields__}
        clean = {k: v for k, v in d.items() if k in allowed and k != "id"}
        clean["temperature"] = float(clean.get("temperature", 0.7))
        clean["context_length"] = int(clean.get("context_length", 4096))
        return cls(**clean)


DEFAULT_AGENTS = [
    Agent(name="Helpful Assistant", model="llama3.2:3b", emoji="💬",
          description="A friendly general helper.",
          system_prompt="You are a friendly, helpful assistant. Answer clearly and simply."),
    Agent(name="Code Buddy", model="qwen2.5-coder:7b", emoji="🧑‍💻", temperature=0.2,
          description="Explains and writes code.",
          system_prompt="You are an expert programmer. Explain code simply and give working examples."),
    Agent(name="Writing Coach", model="llama3.2:3b", emoji="✍️",
          description="Improves your writing.",
          system_prompt="You help people improve their writing. Suggest clear, kind edits and explain why."),
]


def load_agents() -> list[Agent]:
    raw = _read(paths.AGENTS_FILE, None)
    if raw is None:
        save_agents(DEFAULT_AGENTS)
        return list(DEFAULT_AGENTS)
    agents = []
    for d in raw:
        try:
            a = Agent.from_dict(d)
            a.id = d.get("id") or a.id
            agents.append(a)
        except (ValueError, TypeError):
            continue
    return agents


def save_agents(agents: list[Agent]) -> None:
    _write(paths.AGENTS_FILE, [asdict(a) for a in agents])


def export_agent(agent: Agent, path: Path) -> None:
    _write(path, agent.to_share_dict())


def import_agent(path: Path) -> Agent:
    return Agent.from_dict(json.loads(Path(path).read_text()))


# ---------------- chats ----------------
@dataclass
class Chat:
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    title: str = "New chat"
    model: str = ""
    agent_id: Optional[str] = None
    messages: list = field(default_factory=list)   # [{"role":..., "content":...}]
    updated: float = field(default_factory=time.time)

    @property
    def path(self) -> Path:
        return paths.CHATS_DIR / f"{self.id}.json"

    def save(self) -> None:
        self.updated = time.time()
        _write(self.path, asdict(self))

    def delete(self) -> None:
        self.path.unlink(missing_ok=True)


def load_chats() -> list[Chat]:
    chats = []
    for p in paths.CHATS_DIR.glob("*.json"):
        d = _read(p, None)
        if isinstance(d, dict):
            try:
                chats.append(Chat(**d))
            except TypeError:
                pass
    return sorted(chats, key=lambda c: c.updated, reverse=True)
