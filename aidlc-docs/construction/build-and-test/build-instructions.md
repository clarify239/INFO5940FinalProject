# Build instructions

Research Tracker is a local Python web app. "Building" means installing the locked dependencies and the local models. There is no compile or package step.

## Prerequisites

- **Build tool**: uv (0.13 or later; the project lock was made with uv 0.13.16).
- **Python**: 3.12 (`requires-python = ">=3.12,<3.13"`). uv installs it.
- **Runtime dependencies** (locked in `uv.lock`): fastapi, uvicorn, jinja2, pydantic, pydantic-settings, openai, pypdf, chromadb 1.5.9, httpx, python-multipart.
- **Dev dependencies**: pytest, hypothesis.
- **Local models**: Ollama with `qwen3:8b`, `nomic-embed-text` and the custom `research-tracker-qwen3` built from `Modelfile` (`FROM qwen3:8b`, `num_ctx 8192`).
- **Environment variables**: none are required. Copy `.env.example` to `.env` to change settings. All keys use the `RESEARCH_TRACKER_` prefix (model names, Ollama URL, context length, timeout, thinking, data folder, chunking).
- **System**: Linux, macOS or Windows. The 8B model needs about 6.7 GB of memory when loaded. On a CPU-only machine one paper takes several minutes. Under WSL, the memory WSL may use is capped by `.wslconfig` (see Troubleshooting).

## Build steps

### 1. Install dependencies

```sh
uv python install 3.12
uv sync --locked
```

### 2. Configure the environment

```sh
cp .env.example .env    # optional; defaults match .env.example
```

### 3. Install the local models

```sh
ollama serve            # in its own terminal, if Ollama is not already running
ollama pull qwen3:8b
ollama pull nomic-embed-text
ollama create research-tracker-qwen3 -f Modelfile
ollama list             # all three must be listed
```

If `ollama` is not found but was installed before, look for a user-level install such as `~/.local/ollama/bin/ollama`. On the Build and Test machine (WSL), Ollama was there, with models in `~/.local/ollama/models`. Start it with `OLLAMA_MODELS=$HOME/.local/ollama/models ~/.local/ollama/bin/ollama serve`.

### 4. Verify the build

```sh
uv run python -c "from research_tracker.settings import load_settings; from research_tracker.model_client.ollama import OllamaClient; c = OllamaClient(load_settings()); c.check_ready(); print('ready')"
uv run uvicorn research_tracker.main:app --host 127.0.0.1 --port 8000
```

- **Expected output**: `ready`, then uvicorn prints `Application startup complete.` and `GET /` answers 200.
- **Build artifacts**: `.venv/` (git-ignored). At first start the app creates `data/` (git-ignored) with `tracker.sqlite3`, `chroma/`, `pdfs/` and later `tracker.md` and `timing.jsonl`.
- **Acceptable warnings**: pypdf prints "fontTools is required to fully parse the encoding of a CFF Type1 font" for some publisher PDFs. Text is still extracted. Installing fontTools is not part of the MVP.

## Troubleshooting

### `uv sync --locked` fails

- **Cause**: an old uv, or Python 3.12 is not installed.
- **Solution**: update uv, run `uv python install 3.12`, then retry. Do not run `uv lock` unless a dependency change was approved.

### Upload answers 503 "Cannot reach Ollama at …" or "The model … is not installed"

- **Cause**: Ollama is not running, or a model is missing.
- **Solution**: start `ollama serve` and run the commands in step 3. The message names the exact command to run.

### Start-up stops with "Data folder uses an older format; delete data/ to start over."

- **Cause**: `data/` was created by a different schema version.
- **Solution**: move or delete `data/` (it holds only local tracker data) and start again.

### WSL runs out of memory or the model is very slow

- **Cause**: by default WSL 2 gets half of Windows' RAM. The 6.7 GB model then barely fits.
- **Solution**: create `C:\Users\<you>\.wslconfig` with a `[wsl2]` section and a `memory=` line, for example `memory=12GB`. Leave a few GB for Windows. Run `wsl --shutdown` from Windows, which stops every running WSL process, then reopen WSL and check `free -g`.
