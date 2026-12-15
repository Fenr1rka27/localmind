# LocalMind

**Chat with AI models privately on your own Linux computer. No terminal, no account, no cloud.**

LocalMind is a friendly desktop app built on [Ollama](https://ollama.com). It installs everything it
needs by itself, so you can go from "never heard of local AI" to chatting in three clicks.

- 🔒 **Private**: everything runs on your computer. Nothing you type is sent anywhere.
- 🧩 **Installs its own engine**: LocalMind downloads Ollama into your home folder. No password, no `sudo`.
- 🧠 **One-click models**: a short, plain-language list of good models, with warnings when one is too big for your computer.
- 🤖 **Agents you can share**: give a model a name, instructions and settings, then save it as a file.
  Anyone can load that file and LocalMind downloads whatever it needs.
- 📂 **Bring your own model**: load any `.gguf` file you downloaded elsewhere.

## Install (the easy way)

1. Go to the [Releases page](../../releases/latest) and download `LocalMind-…-x86_64.AppImage`.
2. Right-click the file → **Properties** → **Permissions** → tick **Allow executing file as program**.
3. Double-click it. The Welcome page walks you through the rest.

Tip: in **Settings → Add to app menu** LocalMind adds itself to your applications menu.

### Is my computer good enough?

| Your memory (RAM) | What runs well |
|---|---|
| 4 GB | Tiny models (Qwen 3 Tiny, Gemma 3 Small) |
| 8 GB | Small models (Llama 3.2, Qwen 3, Phi-4 Mini) |
| 16 GB+ | Medium models (Qwen 3 Medium, Mistral, DeepSeek R1) |
| NVIDIA/AMD graphics card | Much faster replies and bigger models |

LocalMind checks your computer and marks models that are probably too big.

## Sharing an agent

On the **Agents** page, click **Share…** to save an agent as a `.json` file. Someone else clicks
**Load agent file…**, picks it, and starts chatting. If the agent's model isn't on their computer yet,
LocalMind downloads it. See [`examples/agents`](examples/agents) for samples. The format is:

```json
{
  "format": "localmind-agent",
  "version": 1,
  "agent": {
    "name": "Maths Tutor",
    "model": "qwen3:4b",
    "emoji": "🧮",
    "description": "Explains maths step by step.",
    "system_prompt": "You are a patient maths tutor...",
    "greeting": "Hi! What are we working on today?",
    "temperature": 0.3,
    "context_length": 8192
  }
}
```

## Where things are stored

| What | Where |
|---|---|
| Ollama engine (when LocalMind installed it) | `~/.local/share/localmind/ollama` |
| Chats and agents | `~/.local/share/localmind` |
| Settings | `~/.config/localmind` |
| Downloaded models | `~/.ollama/models` (Ollama's default) |

If you already have Ollama installed or running, LocalMind uses it instead of downloading its own copy.

## For developers

```bash
git clone https://github.com/Fenr1rka27/localmind && cd localmind
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m localmind
```

Build the bundled app: `./packaging/build-binary.sh`. Build the AppImage: `./packaging/build-appimage.sh`.
Pushing a tag like `v0.1.0` makes GitHub Actions build the AppImage and attach it to a release.

Code map:

| File | What it does |
|---|---|
| `localmind/ollama_manager.py` | Downloads, installs, starts and stops Ollama without root |
| `localmind/api.py` | Talks to Ollama (models, downloads, chat, `.gguf` import) |
| `localmind/storage.py` | Saves chats, agents and settings as JSON |
| `localmind/system_info.py` | Detects memory and graphics card for advice |
| `localmind/ui/` | The pages: Welcome, Chat, Agents, Models, Settings |

Contributions are welcome. Please keep the app simple enough for someone who has never used a terminal.

## License

MIT. LocalMind isn't affiliated with Ollama. Models have their own licenses, shown on
[ollama.com/library](https://ollama.com/library).
