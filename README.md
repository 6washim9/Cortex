# Agent OS

A local-first AI agent operating system. Agents that plan, build, and review
work — running on your machine, under your control.

This repository is the **MVP skeleton** built from the plan in `CORE_PROMPT.md`:
a FastAPI daemon (mock model, fail-closed permission engine, safe file tools,
supervisor → subagent orchestration, one-surface chat with self-escalation,
REST + WebSocket, audit event timeline) plus a minimal Next.js dashboard.

The extension model is inspired by the elizaOS architecture: capabilities ship
as **plugins** that bundle **tools** (what agents can do), **context providers**
(what agents know), and **evaluators** (what agents learn).

## Design pillars

- **Local-first** — SQLite by default, zero network required. A deterministic
  mock model runs and tests the whole system offline.
- **User control, fail-closed** — every tool call passes allow / ask / deny.
  File writes default to `ask`; nothing is ever executed without permission.
- **Auditable** — every event is written to a replayable Activity timeline.
- **Offline-tested** — `pytest` runs green with no network and no API keys.
- **Honest by design** — a broken context provider or unreadable metric is
  reported as such, never faked.

## Quick start

```bash
# Install
uv sync --extra dev

# Verify the machine is ready
uv run aos doctor

# Run a task through the supervisor, fully offline
uv run aos run "Create a file called report.txt with a summary of the project"

# Start the daemon (REST :8787) + dashboard (:3000)
uv run aos serve
cd dashboard && pnpm install && pnpm dev
```

### Windows Desktop

Prerequisites (installed once): Python 3.12+ (`python.org/downloads`), uv
(`pip install uv`), Node.js 20+ (`nodejs.org`), pnpm (`npm install -g pnpm`).

Simplest path — double-click the launcher, it installs deps and starts both
services in two windows:

```bat
start.bat
```

Manual path (same commands as above, in two terminals):

```powershell
# Terminal 1 - daemon on http://127.0.0.1:8787
uv sync --extra dev
uv run aos serve

# Terminal 2 - dashboard on http://localhost:3000
cd dashboard
pnpm install
pnpm dev
```

Then open http://localhost:3000 in your browser. Data lives in `%USERPROFILE%\.aos`
(SQLite + config), and `fs_write` is set to `ask` by default (fail-closed).

## Architecture

```
Dashboard (Next.js) ──REST + WebSocket──► Daemon (FastAPI)
                                             │
   Supervisor → Planner → Builder → Reviewer  │   Model Router → MockProvider
                                             │
   Plugins: tools + context providers + evaluators
                                             │
   Tools (fs_list/read/write, sandboxed to session workspace)
   Context (time · workspace · memory) composed into every agent turn
   Evaluators (fact extraction → facts store → re-fed as context)
                                             │
   Permission Engine (fail-closed) · Event Bus · SQLite (WAL, self-healing)
```

```
src/aos/
  core/        config, db, events, ids, logging
  providers/   base + deterministic offline mock model
  tools/       registry, permissions, safe file builtins
  contexts/    context providers (time, workspace, memory) + composer
  agents/      agent runtime, supervisor, evaluators (fact extraction)
  plugins/     plugin bundles: tools + context providers + evaluators
  daemon/      FastAPI app (REST + WS) + Typer CLI
dashboard/     Next.js control center (minimal chat surface)
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | daemon status |
| GET | `/api/tools` | tool schemas + permission policies |
| GET | `/api/plugins` | installed plugins and their components |
| GET | `/api/facts` | facts the agents have learned |
| POST | `/api/chat` | one-surface chat; escalates to a session when needed |
| POST | `/api/sessions` | start a supervised task |
| GET | `/api/sessions` | list sessions |
| GET | `/api/sessions/{id}` | session + messages + approvals + facts |
| GET | `/api/sessions/{id}/events` | audit timeline for the session |
| POST | `/api/approvals/{id}` | `{action: "approve"\|"deny"}` a pending tool call |
| WS | `/ws/sessions/{id}` | live event stream |

## Extension model (elizaOS-inspired)

A **Plugin** bundles capabilities. The builtins plugin ships first; add more by
registering plugins in `build_context()`:

```python
Plugin(
    name="my-plugin",
    description="What this plugin adds",
    tools=[MyTool()],                      # what agents can do
    context_providers=[MyContext()],       # what agents know
    evaluators=[MyEvaluator()],            # what agents learn
)
```

- **Tools** run inside the session workspace with typed parameters; every call
  passes the fail-closed permission engine.
- **Context providers** compose a `--- context ---` block into the system
  prompt before every run (`time`, `workspace`, `memory`).
- **Evaluators** run after the builder finishes and extract structured facts
  (subject → predicate → object) that are stored and later re-fed through the
  memory provider — the offline stand-in for embedding-based recall.

## Configuration

Environment: `AOS_HOME` (default `~/.aos`). Optional `config.toml` in the home
dir; a bad config falls back to defaults and never bricks boot.

```toml
[daemon]
port = 8787
cors_origins = ["http://localhost:3000"]

model = "mock"
max_steps = 8

[permissions]
fs_list = "allow"
fs_read = "allow"
fs_write = "ask"
```

## Tests

```bash
uv run pytest
```

The suite runs entirely offline against the mock model. CI (`tests.yml`) runs
the suite and a gitleaks secret scan on every push/PR.

## Roadmap (from the elizaOS review)

- Model router: OpenAI-compatible endpoints (Ollama/vLLM/LiteLLM) + per-capability
  routing (text / embeddings / speech) like elizaOS local-inference tiers.
- Memory upgrade: typed memories with embeddings + similarity search (pgvector)
  replacing the keyword facts store; memory compression and cleanup jobs.
- Action planning state: explicit multi-step plans with per-step status and
  error recovery through the runtime loop.
- Session lifecycle: timeout, renewal, heartbeat, and cursor pagination.
- Background task workers for long-running and recurring operations.
- More plugins: web search/fetch, MCP client, document tools, connector plugins.
