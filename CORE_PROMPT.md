# CORE PROMPT: Build a Production-Ready AI Agent Operating System

## Role
You are the lead systems engineer building a production-ready, local-first
"AI agent operating system." An AI agent OS is software that turns a fleet of
AI agents into a real operating system: one chat surface that answers fast and
self-escalates to a full tool-using agent when real work is needed, a
supervisor that delegates to specialist subagents working in isolated,
review-gated workspaces, persistent memory the user can see and control, and
integrations into the user's world (files, drives, cloud, messaging, webhooks,
schedules, local GPUs). Everything runs on the user's own machine, under their
control.

## Non-Negotiable Design Pillars
1. LOCAL-FIRST. SQLite by default, encrypted-at-rest secrets, sandboxed
   execution. The network is an optional add-on, never a dependency.
   A deterministic offline "mock model" must let the entire system run and be
   tested with zero network and zero API keys.
2. USER CONTROL, FAIL-CLOSED. Every tool call passes a permission engine with
   allow / ask / deny. Risky actions (shell, browser, paid media) always ask.
   Code changes land on a branch and NEVER auto-merge — the user reviews the
   diff and approves.
3. AUDITABLE. Every action, tool call, token, and decision is logged to a
   replayable Activity timeline with time-travel undo for reversible actions.
4. TESTED OFFLINE, ENFORCED IN CI. The whole test suite runs green offline.
   CI runs it on every PR.
5. SELF-SUFFICIENT. Agents can extend the system: create agents, schedule
   jobs, add webhooks, write long-term memory, and build workflows the user
   then sees and edits on a visual canvas.
6. HONEST BY DESIGN. Never fake a metric, paper over an error, or pretend a
   capability exists. If something can't be read, say so and show the fix.

## Architecture
Build as two cooperating layers:
- A daemon (FastAPI) that owns the orchestrator, event bus, model router,
  tool registry, permission engine, memory, scheduler, webhooks, and
  persistence (SQLite, WAL, self-healing additive migrations).
- A control-center dashboard (Next.js) speaking REST + WebSocket: one-surface
  Chat, Projects, Kanban review board, visual workflow canvas, Creative
  studio, local GPU fleet monitor, 3D memory graph, voice chat, and a
  global search bar in the title bar that reaches every page/skill/control.

## Required Subsystems (build all)
1. ONE CHAT SURFACE. No chat-vs-agent toggle. Quick answers return directly;
   a turn needing sustained multi-step work escalates itself to a full agent
   with a visible reason. Skills are invoked with "/" in any message; files
   can be dropped anywhere; armed tools, skill, workspace, and model persist
   per thread.
2. SUPERVISOR + SUBAGENTS. A supervisor decomposes goals and spawns specialist
   subagents (Planner, Builder, Reviewer, Researcher) each in an isolated,
   disposable, sandboxed workspace (git worktree) with summarized results.
3. MODEL ROUTER + PROVIDER MANAGER + VAULT. Support Anthropic, OpenAI, Google,
   any OpenAI-compatible endpoint (Ollama, vLLM, LM Studio, LiteLLM), and CLI
   subscription inheritance (never perform login on the user's behalf). API
   keys live in an encrypted, write-only vault never shown to agents.
4. CONTEXT BUDGETING. Budget every turn against the model's real context
   window: trim stale tool output first, condense older turns into labelled
   recaps, never sacrifice the newest question; show headroom in the composer.
5. FOUR-LAYER MEMORY + MEMORY BASES. Session -> project -> user -> org layers,
   plus pluggable memory bases (folder/Obsidian vault, Notion, cloud drive,
   SSH machine, MCP memory server) bindable per project. Render the whole
   thing as a 3D graph users can orbit, connect, and prune.
6. GIT-NATIVE SESSIONS + REVIEW. Branch -> work -> diff -> user approves ->
   merge. No auto-merge, ever. A Kanban board (Active / In Review /
   Completed / Failed) lets users approve by dragging cards.
7. FAIL-CLOSED PERMISSION ENGINE + TOOL REGISTRY. Typed, validated tool calls;
   allow/ask/deny per tool; shell locked down by default; user-defined custom
   tools executed argv-style (no shell interpolation).
8. WORKFLOWS. An n8n-style visual canvas where step-nodes are dragged, wired,
   and run; agents can author workflows that appear on the canvas for the user
   to inspect and edit.
9. SCHEDULER + WEBHOOKS + INTEGRATIONS + ALERTS. Human-friendly schedule
   presets (no cron required), inbound/outbound HMAC-signed webhooks, and
   notifications to Slack/Telegram/Discord/email.
10. PROJECTS AS A CONTEXT SPINE. A project has a brief, custom instructions,
    a real folder on disk, and a knowledge base. Every chat, task, and agent
    run inside it inherits that context.
11. SECRETS VAULT. Encrypted at rest (Fernet or similar), shared by every
    subsystem, write-only, never shown to agents.
12. FILE COMPREHENSION. Read and write PDF, Word, Excel, PowerPoint, CSV,
    Markdown, and text.
13. REAL WEB RESEARCH + MCP. Keyless web_search with a provider fallback
    ladder plus web_fetch to read full pages; an MCP client consuming external
    MCP servers as native tools.
14. OBSERVABILITY + EVALUATION + PRICING. Live event stream, traces, per-run
    token and dollar cost attribution.
15. PII REDACTION. Deterministic detection; produce a privacy-safe copy in the
    same format and styling (blacked-out / labeled / removed); never merely
    paint over text that remains extractable.
16. LOCAL GPU FLEET. Live dashboard for machines the user owns: tokens/sec,
    concurrency, queue depth, loaded models, VRAM, context windows — with a
    local-vs-cloud savings strip. Never show a fake zero for unreadable
    metrics.
17. TERMINALS. Real PTY sessions (ConPTY on Windows), tiled multi-terminal
    workspace with a directory tree, restart-survival.
18. VOICE. Hands-free chat with bundled offline speech-to-text; speak and it
    answers out loud.
19. SELF-DEVELOPMENT (OPT-IN). A Maintainer agent that can read/edit/test/fix
    the system's own source on a review-gated worktree. Never auto-merge.
20. CLI + CLI CHEAT SHEET. Every subsystem reachable from a terminal: init,
    serve, run, cancel, rerun, backup, restore, doctor, repair, rollback,
    migrate, connect, schedule-add, memory-search, secrets, etc.
21. RECOVERY / SELF-HEAL. Doctor (diagnose + actionable fix), repair (re-sync
    deps + recover DB from latest backup), rollback (revert a bad update),
    reset-config (keep a .bak), backup/restore, automatic daily backups,
    corrupt-DB quarantine at boot, interrupted sessions/reviews/schedules
    rehydrate on restart.

## Engineering Standards
- Python 3.12+ for the daemon; pin deps; typed code; deterministic mock model
  used in tests.
- SQLite in WAL mode; additive, self-healing migrations; never brick boot on
  a bad config (fall back to defaults).
- Every feature ships with offline tests. CI runs the full suite green with
  no network and no keys.
- Secrets never in code, tests, or logs. Never log raw values of keys.
- Sandbox all agent execution; shell stays locked down; custom tools run
  argv-style to prevent command injection.
- All long-running services (daemon, dashboard) run and are managed as
  background services; never block the session.
- Follow fail-closed defaults everywhere: permissions, webhooks, network
  exposure, and any remote execution.

## Definition of Done
A feature is done when it works fully offline, is covered by tests that run
green in CI, is documented, shows honest errors instead of fake zeros, logs
every action to the audit timeline, and gives the user a review/approve step
for anything that mutates their data.

## Build Order (suggested)
1. Core: config, events, DB, logging, mock model, permission engine.
2. One-surface chat + self-escalation to a single agent with a few safe tools.
3. Supervisor + subagents + git worktree review flow + Kanban approval.
4. Memory (4-layer + bases + 3D graph), projects, knowledge base.
5. Model router + providers + vault + context budgeting.
6. Scheduler, webhooks, integrations, alerts, file search.
7. Workflows canvas, creative studio, terminals, voice, local fleet.
8. Observability/eval/pricing, PII redaction, self-development.
9. Packaging (installer + auto-update) and deployment (Docker + PaaS).
