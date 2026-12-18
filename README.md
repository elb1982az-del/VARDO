# VARDO

<div align="center">

**Fact-graph expedition console** — a polished, sandboxed, approval-gated front end for the Cairn engine.

`vardo` · `vardo demo` · `vardo go <origin> "<goal>"`

</div>

---

# ⚠️ WARNING — AUTHORIZED USE ONLY

> **VARDO is intended exclusively for authorized security testing on systems you own or have explicit written permission to test.**
> Unauthorized scanning, probing, exploitation, or access may be illegal and may cause damage. You are solely responsible for obtaining authorization and complying with applicable law. The authors accept no liability for misuse or damage. **Do not use VARDO against any system you do not own or have written permission to test.**

---

## What VARDO is

VARDO wraps the original **Cairn** fact-graph engine (server + dispatcher + worker + Claude Code/DeepSeek worker loop) in an original terminal console:

- **Expedition console UI** — angular double-line panels, ember / indigo / jade / lavender palette, progress rail:
  `◉ SCOPE ━━ ◉ OBJECTIVE ━━ ◉ APPROVAL ━━ ◉ RUN ━━ ◉ DISCOVERY`
- **Step-by-step approval** — target → objective → launch checklist → `Arm VARDO? [y/N]`. Nothing runs, no request is sent, and no engine starts before you approve. Denial sends nothing.
- **8 sample objectives** plus custom objective and preview:
  1. **Flag capture** — find a hosted flag and record the exact `FLAG{...}` value
  2. **Surface map** — map pages, forms and hidden endpoints with URL + HTTP status
  3. **Admin panel** — identify the admin URL path and required HTTP method
  4. **Weak login** — test login for weak/default credentials and record valid accounts
  5. **Exposed files** — find exposed config/backup files with URLs + status
  6. **Tech stack** — enumerate server/framework/client tech with header evidence
  7. **API inventory** — discover API endpoints, methods, auth requirements and response codes
  8. **Open redirect / SSRF** — test URL/path/redirect parameters and record reproducible proof
- **Live expedition view** — telemetry strip, animated spinner, **Route Map** (`origin ━━▶ fact ━━▶ goal`), active-intent indicator, **Fact Stream** of newest facts from the real engine API.
- **Result dashboard** — `GOAL REACHED` verdict, color-coded fact graph, highlighted `FLAG{...}`, saved to `/opt/Cairn/work/last-result.json` for **Last Discovery**.
- **System view** — engine, worker, sandbox, key/config status and saved result location.
- **Same engine functions** — server, dispatcher, fact/intent/hint graph, scheduler, workers, prompts and API are unchanged from upstream Cairn. The console only adds a UI and convenience commands around them.

---

## Requirements

- Linux / Kali chroot (Android NetHunter chroot supported; see Sandbox below)
- Python ≥ 3.12 and `uv` (https://docs.astral.sh/uv/)
- Node.js/npm + Claude Code CLI (`npm install -g @anthropic-ai/claude-code`), for the default `local-claude-deepseek` worker
- A DeepSeek API key (Anthropic-compatible endpoint)
- Optional: `bubblewrap` (`bwrap`) — preferred sandbox; automatically falls back to a safe chroot sandbox when the kernel rejects bwrap namespaces (common on Android kernels)

## Setup

```bash
git clone https://github.com/elb1982az-del/VARDO.git /opt/Cairn
cd /opt/Cairn

# Python environment for the Cairn engine
uv sync --project cairn

# Install the VARDO launcher (vardo + cairn backend commands)
./bin/install.sh

# Configure the worker API key (never commit dispatch.yaml)
cp dispatch.vardo.example.yaml dispatch.yaml
chmod 640 dispatch.yaml
# edit dispatch.yaml -> ANTHROPIC_AUTH_TOKEN: "<your DeepSeek key>"
# default endpoint: https://api.deepseek.com/anthropic · model: deepseek-chat
```

The API key lives only in local `dispatch.yaml` (gitignored). The repository contains a placeholder example in `dispatch.vardo.example.yaml`.

## Usage

```bash
vardo                         # open the VARDO expedition console
vardo demo                    # one command: local web demo + engine + dispatcher + result
vardo go <origin> "<goal>"    # one command: start engine, create project, wait for result
```

Backend / advanced commands (same engine):

```bash
vardo serve                   # Cairn API server on 127.0.0.1:8000 (sandboxed)
vardo dispatch                # dispatcher using /opt/Cairn/dispatch.yaml
vardo test                    # run the Cairn engine test suite (98 tests)
vardo shell [command...]      # shell/command inside the sandbox
vardo run --help              # cairn CLI directly inside sandbox
```

### One-command demo

```bash
vardo demo
```

Starts the built-in local web app at `http://127.0.0.1:8099/`, the Cairn server, creates a project with the flag-capture objective, runs the dispatcher, waits for completion, prints the resulting facts, and cleans up all processes and mounts.

### One-command target

```bash
vardo go http://127.0.0.1:3000/ "Find the admin panel and record the exact URL path as a Complete fact."
```

---

## Original UI details

- **Angular panels** use double-line borders (`╔═ ✦ TITLE ═╗`) with notched titles.
- **Palette**: indigo `#8787ff`, ember `#ffaf5f`, jade `#87d787`, sand `#ffd787`, crimson `#ff5f87`, lavender `#d7afff`, slate grey — a night-expedition look, distinct from other consoles.
- **Progress rail** tracks the five expedition phases.
- **Live screen** polls the real Cairn API (`/projects/<id>`) inside the sandbox while the run is active, so the route map and fact stream update from actual facts/intents, not mocked text.
- **Non-TTY fallback**: piped/non-interactive runs print a plain trace and the final result dashboard; colors are disabled automatically when `NO_COLOR` is set or stdout is not a TTY.
- Width: auto 78 columns; override with `VARDO_WIDTH` (56..96).

---

## Sandbox & safety

`bin/vardo` runs all engine work in an isolated local sandbox:

1. **bwrap preferred**: `--ro-bind / /`, writable project, private `/tmp`, `/proc`, `/dev`, separate pid/ipc/uts namespaces, `--die-with-parent`.
   Bubblewrap is self-tested first. This Android 4.14 chroot kernel rejects bwrap mount-propagation/pivot_root, so the launcher automatically uses step 2 instead.
2. **chroot fallback**: read-only bind mounts for `/usr`, `/etc`, `/var`, `/sys`, uv Python runtime, `/proc`, `/dev`, private tmpfs `/tmp`; `/opt/Cairn` writable; runs as unprivileged uid 1000 with Android socket groups (3003/3004); mounts are unmounted on exit/interrupt (no leftovers).

No background process is left running after `vardo demo` / `vardo go` finishes. Network namespace isolation is intentionally not applied — the engine needs its API endpoint and the authorized target.

---

## Tests

```bash
vardo test
# or inside the host env:
uv run --project cairn --group dev pytest
```

The engine test suite passes **98 tests** in the sandbox. A real end-to-end demo run completed with fact:
`FLAG{local_cairn_demo_2026}` retrieved via `/admin/flag.txt` from the local web app.

---

## Repository layout

| Path | Purpose |
|---|---|
| `panel.py` | VARDO expedition console UI (original, wraps the engine) |
| `one-shot.py` | Sandbox-side supervisor for `vardo demo` / `vardo go` (server + project + dispatcher + result JSON) |
| `bin/vardo` | Launcher / sandbox wrapper (also provides `serve`, `dispatch`, `test`, `shell`, `run`) |
| `bin/install.sh` | Installs `/usr/local/bin/vardo` and `/usr/local/bin/cairn` symlinks |
| `brand.conf` | `APP_NAME=VARDO` (single-line rename point) |
| `dispatch.vardo.example.yaml` | Local worker config template (DeepSeek Anthropic endpoint, placeholder key) |
| `cairn/` | Upstream Cairn engine source (unmodified) |
| `container/` | Upstream worker container files |
| `LICENSE` | GNU AGPL v3 (upstream Cairn license, preserved) |

## Credits & license

VARDO is built on **Cairn** — *More Than Just AI Penetration Testing — Towards General State-Space Search* by oritera / ChainReactors:
https://github.com/oritera/Cairn

The upstream engine is licensed under **GNU AGPLv3** for personal and educational use; see `LICENSE`. Commercial use of the upstream project requires contacting its authors. VARDO keeps the upstream license and attribution; the console and sandbox wrapper additions are provided under the same repository license.

**Use only on systems you own or have explicit written permission to test.**

---

# Upstream Cairn README

<div align="center">

<img src="./README/banner.png" alt="Cairn Banner"/>

# Cairn
### More Than Just AI Penetration Testing — Towards General State-Space Search

<p>
  <a href="https://zc.tencent.com/hackathon" target="_blank" rel="noopener noreferrer">
    <img src="./README/tencent.png" alt="Tencent" height="55" />
  </a>
  <a href="https://zc.tencent.com/hackathon" target="_blank" rel="noopener noreferrer">
    <img src="./README/tch.png" alt="TCH" height="55" />
  </a>
  <a href="https://wiki.chainreactors.red" target="_blank" rel="noopener noreferrer">
    <img src="./README/c.png" alt="ChainReactors" height="45" />
  </a>
</p>

Cairn is a general-purpose problem-solving engine. <br/>It defines no roles, no workflows. Given an origin and a goal, it searches for a path through an unknown state space. <br/>AI Penetration Testing is one such problem — and a proven one.

<p>
  <a href="https://discord.gg/nDSy4NZVP" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/badge/Discord-5865F2?style=flat-square&logo=discord&logoColor=white" alt="Discord" />
  </a>
  <a href="https://x.com/le1xia0" target="_blank" rel="noopener noreferrer">
    <img src="https://img.shields.io/badge/X-000000?style=flat-square&logo=x&logoColor=white" alt="X" />
  </a>
</p>

</div>

<p align="center">
  <a href="https://www.bilibili.com/video/BV1a8R5BhEVi/" target="_blank" rel="noopener noreferrer">
    <img src="./README/cairn.png" alt="Cairn runtime screenshot" width="900" />
  </a>
</p>

## What is Cairn?

Penetration testing is fundamentally a **directed search through a near-infinite state space**:

- **Origin**: known (target IP, target system)
- **Goal**: defined (get a shell, capture the flag)
- **Path**: unknown

This structure is not unique to penetration testing. Vulnerability research, mathematical proof, CTF challenges — any problem with a clear starting point, a clear success condition, and an unknown path in between shares the same shape.

Cairn is built for this class of problems. Penetration testing is the first domain it has been validated on.

The engine is built on a **Blackboard Architecture** with an explicit fact-intent graph. Three primitives are all it needs:

| Concept | Meaning |
|---------|---------|
| **Fact** | A confirmed, objective finding written to the board |
| **Intent** | A declared direction of exploration, not yet executed |
| **Hint** | Human judgment injected at any time; absorbed by agents on the next read |

The graph grows from `origin` toward `goal`. Every new Fact is a stepping stone; every Intent is a step into the unknown.

Agent Workers run an OODA loop — Observe the full graph, Orient to the current state, Decide on next intents, Act to explore — and write their findings back as new Facts. Workers have no fixed roles. Tasks are generated at runtime from the graph's current state, not from predefined job descriptions.

Agents coordinate exclusively through the shared board (Stigmergy). No direct communication. No information silos.

## Cairn in Action

https://github.com/user-attachments/assets/e557b1ac-dda4-41cb-87dd-9d56dbf05133


## How It Works

Three task types, all executed by the same Worker:

| Task | What it does | Output |
|------|-------------|--------|
| **Bootstrap** | At project start, attempts to solve the problem directly | Fact + possible Complete |
| **Reason** | Reads the full graph: is the goal met? What should be explored next? | Complete / new Intents / no-op |
| **Explore** | Claims one Intent, executes the exploration, reports findings | One Fact |

System architecture:

```
          ┌──────────────────────────────────┐
          │           Cairn Server           │
          │    Facts + Intents + Hints       │
          └─────────────────┬────────────────┘
                            │
                     Read / Write API
                            │
          ┌─────────────────┴────────────────┐
          │             Dispatcher           │
          │   Schedules tasks, manages       │
          │   containers, writes protocol    │
          └──────────┬───────────────┬───────┘
                     │               │
     ┌───────────────┴──┐     ┌──────┴──────────────┐
     │  Worker Container│     │  Worker Container   │
     │   (Project A)    │     │   (Project B)       │
     │  ┌────┐  ┌────┐  │     │  ┌────┐  ┌────┐     │
     │  │ W. │  │ W. │  │     │  │ W. │  │ W. │     │
     │  └────┘  └────┘  │     │  └────┘  └────┘     │
     └──────────────────┘     └─────────────────────┘
```

**Cairn Server** maintains graph consistency only.

**Cairn Dispatcher** reads the graph, schedules tasks, spins up and tears down worker containers, and is the sole writer to the protocol. Each project gets its own Worker Container; multiple Agent Workers run concurrently inside it. Agent Workers only receive a prompt and return structured output.

Workers can also run directly on the dispatcher host instead of in per-project containers — **local mode**, no Docker required. See [Local mode](#local-mode-no-docker) below.

Supported worker backends: **Claude Code**, **Codex**, and **Pi**.

## Results

**Tencent Cloud Hackathon · AI Penetration Testing Challenge · 2nd Edition**

610 teams · 1,345 participants · top universities and security firms across China

| Metric | Value |
|--------|-------|
| Problems solved | **54 / 54 — only team to AK** |
| Final ranking | 3rd |

> The system had never been tested before the competition. The full pipeline came online for the first time at 4 AM on race day. No training, no tuning, no domain-specific tooling. Zero MCP tools, zero RAG, zero predefined agent roles.

## Further Reading

- <a href="https://mp.weixin.qq.com/s/DlpEH7bVr0xi0VawPJs3XA" target="_blank" rel="noopener noreferrer">The Strongest AI Penetration Testing Agent: Postmortem of the Only Team to Achieve AK at the TCH Tencent Cloud Hackathon Intelligent Penetration Testing Challenge (2nd Edition)</a>
- <a href="https://mp.weixin.qq.com/s/2rEqFLvkxvYWM3gW170C2w" target="_blank" rel="noopener noreferrer">The Pathless Path: Cairn AI from Penetration Testing to General Problem Solving</a>

## Getting Started

**Prerequisites**
 
- macOS or Linux
- Python ≥ 3.12
- Docker (container execution only — not needed for local mode)


### Pull required images
 
Both setup methods require the worker container image:
 
```bash
docker pull --platform=linux/amd64 ghcr.io/oritera/cairn-worker-container:latest
```

Create your local dispatcher configuration and fill in your LLM endpoints and API keys:

```bash
cp dispatch.example.yaml dispatch.yaml
```
 
### Docker Compose (recommended)
 
Pull the base image used to build Cairn:
 
```bash
docker pull ghcr.io/astral-sh/uv:python3.13-trixie
```
 
```bash
docker compose up --build
```
 
This starts `cairn-server` on port `8000` and `cairn-dispatcher` once the server passes its health check. The dispatcher mounts `dispatch.yaml` from the project root and connects to Docker via the host socket. Data is persisted to `./datas/cairn/`.
 
### Manual
 
```bash
# Start the server
uv run --project cairn cairn serve
 
# Run the dispatcher
uv run --project cairn cairn dispatch --config dispatch.yaml
 
# Run startup health checks only
uv run --project cairn cairn dispatch --config dispatch.yaml --startup-healthcheck-only
```

### Local mode (no Docker)

Instead of one container per project, workers can run directly on the dispatcher host, reusing the machine's already-configured `claude` / `codex` / `pi` CLIs — no Docker, and no API keys in the config.

```bash
cp dispatch.local.example.yaml dispatch.yaml

# Start the server
uv run --project cairn cairn serve

# Run the dispatcher on the same host, where the CLIs are installed and logged in
uv run --project cairn cairn dispatch --config dispatch.yaml
```

Local mode is selected by `runtime.execution: local` (see `dispatch.local.example.yaml`). On startup the dispatcher checks each configured worker CLI is installed and runnable, and reminds you they must already be logged in. Each project gets an isolated working directory under `local.workspace_root` (default: the dispatcher's current directory). Run the dispatcher directly on the host — not inside Docker — since the agents run with your user's permissions and no sandbox.

### Tests

Run the fast regression suite without Docker or live model endpoints:

```bash
uv run --project cairn --group dev pytest
```

## Disclaimer

Cairn is a general-purpose problem-solving engine. Although it supports penetration testing, CTF solving, security assessment, and vulnerability research workflows, it is intended to be used only in environments where you have explicit authorization to operate.

You are solely responsible for how you use this project. Do not use Cairn against systems, networks, applications, or data without clear prior permission from the owner or operator. Unauthorized security testing, exploitation, or data access may be illegal and may cause harm.

The developers and contributors of this project do not endorse or accept responsibility for any misuse, abuse, damage, loss, or legal consequences arising from its use. By using this project, you agree to ensure that your activities comply with all applicable laws, regulations, contractual obligations, and professional or organizational policies in your jurisdiction.

## Star History

<a href="https://www.star-history.com/#oritera/Cairn&Date" target="_blank" rel="noopener noreferrer">
  <img src="https://api.star-history.com/svg?repos=oritera/Cairn&type=Date" alt="Star History Chart" />
</a>

## ⚖️ License
This project is licensed under **GNU AGPLv3** for personal and educational use.

**Commercial Use**: If you wish to use this project in a commercial or proprietary environment without the AGPL-3.0 open-source obligations, **please contact me to obtain a commercial license.**

**Contributions**: By submitting a Pull Request, you agree that your contributions may be used under both the AGPL-3.0 and the project's commercial license.
