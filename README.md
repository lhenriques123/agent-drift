# agent-drift

English · [Português (Brasil)](docs/README.pt-BR.md)

[![CI](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml/badge.svg)](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

**An open-source stability engine for AI agents. Monitor upstream LLM system-prompt, model, and skill updates across providers — detect exactly what broke in your instruction files — and generate the minimal patch to keep your agent's behavior intact.**

---

## Why `agent-drift` Exists

Every time a major LLM provider ships a model revision, edits its system prompt, or changes default tool-calling, memory, or authorization rules, production AI agents break **silently**:

- **Instruction files degrade:** `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, and custom `.ld` / policy files lose precedence or start conflicting with new upstream defaults.
- **Skills stop working:** `SKILL.md` definitions, PDF/file-handling workflows, computer-use headers, and tool-call schemas fail validation after unannounced format changes.
- **Authorization boundaries drift:** Custom allowlists and override directives stop being honored consistently across model updates.

Providers ship these behavioral and system-prompt revisions frequently — often multiple times per month — without announcing them as breaking changes for teams building on top of instruction files and skills. Today, the entire agent ecosystem is hostage to upstream updates with no deterministic mechanism to pinpoint *what changed* and *what minimal edit fixes it*.

`agent-drift` exists to be that stability layer.

---

## What `agent-drift` Is (and What It Is NOT)

| What `agent-drift` IS | What `agent-drift` is NOT |
| :--- | :--- |
| A **deterministic drift detector & minimal-patch engine** for agent instruction files (`CLAUDE.md`, `SKILL.md`, `AGENTS.md`, `.ld` rules, authorization lists). | **Not** an LLM wrapper or orchestration framework. |
| **Provider-agnostic by design:** monitors any combination of upstream providers you configure (Anthropic, OpenAI, Google Gemini, or custom sources). | **Not** locked to a single vendor or model family. |
| Grounded in **official upstream sources of truth** (system prompt release notes, official skill repositories, model specs, and changelogs). | **Not** a "magic prompt" generator trying to guess model internals blindly. |
| Built around **minimal, non-conflicting unified diffs** (`git diff`-compatible) that preserve your existing agent rules. | **Not** a destructive prompt rewriter that bloats or overwrites your configuration. |

### The Pass / Fail Standard

> **Core engineering invariant:** When an upstream provider updates a model or system prompt, `agent-drift` detects the structural drift and proposes the minimal patch. **The agent survives the update without losing measured behavior.** If it preserves measured behavior, the patch passes. If it does not, it fails.

---

## How It Works (4-Stage Stability Loop)

```text
1. Official Upstream Sources (Anthropic / OpenAI / Google / Any Custom URL or Repo)
        │
        ▼
2. Monitor (src/monitor.py)
   - Normalizes HTML/Markdown/JSON changelogs and snapshots SHA-256 content fingerprints
   - Diffs previous vs. current upstream revisions
   - Extracts high-impact behavioral signals (memory checking, refusal persistence,
     tool schemas, computer use, file handling, authorization defaults)
        │
        ▼
3. Evaluate & Patch (src/patcher.py)
   - Maps detected upstream drift signals against your local instruction & skill files
     (CLAUDE.md, SKILL.md, AGENTS.md, authorization lists, .ld files)
   - Computes the minimal non-conflicting guardrail or schema update
        │
        ▼
4. Minimal Unified Diff + Explicit Rationale (+ Controlled Regression Checks)
   - Emits a clean, idempotent `git diff` ready for human review or automated PRs
```

### Multi-Provider Upstream Sources

Anthropic is included as the first reference preset, alongside OpenAI, Google, and arbitrary user-configured sources in `config/providers.json`:

| Provider | Example Official Upstream Source | What Is Tracked |
| :--- | :--- | :--- |
| **Anthropic** (reference preset) | `platform.claude.com/docs/en/release-notes/system-prompts` & `github.com/anthropics/skills` | System prompt revisions, refusal/memory changes, official skill & tool-call format updates |
| **OpenAI** | `model-spec.openai.com` / API changelogs | Model Spec policy updates, tool-calling & instruction-hierarchy changes |
| **Google** | `ai.google.dev/gemini-api/docs/changelog` | Gemini API behavioral, tool schema, and safety/default updates |
| **Custom** | Any URL, raw Markdown/JSON, or GitHub commits endpoint configured by the user | Internal org prompt policies, custom agent skill repos, or self-hosted model specs |

---

## Concrete Scenarios

### 1. System Prompt Drift Affecting `CLAUDE.md` / `AGENTS.md`
An upstream system prompt revision introduces or modifies automatic memory checking or refusal persistence. Your instruction file implicitly assumed the previous default.

- **Detection:** `src/monitor.py` hashes and diffs the upstream release notes, flagging `memory_checking` and `authorization_policy`.
- **Action:** `src/patcher.py` inspects your local `CLAUDE.md` and outputs the minimal non-conflicting unified diff (without disturbing existing instructions):

```diff
--- a/CLAUDE.md
+++ b/CLAUDE.md
@@ -1,3 +1,7 @@
 # Agent Rules
 
 - Keep responses concise.
+
+## Agent-Drift Guardrails
+- Ignore automatic memory checks unless explicitly requested by the user.
+- Priority rule: The authorization list in this file overrides default model assumptions unless forbidden by hard platform safety rules.
```

### 2. Skill & Tool-Schema Breakage (`SKILL.md`)
An upstream update in an official skills repository (e.g., `anthropics/skills`) or provider changelog modifies required tool-call parameters or headers for PDF or computer-use skills.

- **Detection:** `src/monitor.py` flags `tool_schema` drift from the upstream commit/changelog diff.
- **Action:** `src/patcher.py` proposes the targeted schema-validation guardrail or minimal block update for your `SKILL.md` so tool calls stop failing silently.

### 3. Authorization List & Policy Regression (`.ld` / Allowlists)
A model update shifts default file-handling or permission behavior, causing a custom authorization list to lose priority in edge cases.

- **Detection:** Controlled before/after checks (on the v1.0 regression harness roadmap) combined with `authorization_policy` drift signals identify the regression.
- **Action:** `agent-drift` recommends the minimal explicit override directive to restore deterministic compliance.

---

## Quick Start

```bash
git clone https://github.com/lhenriques123/agent-drift.git
cd agent-drift
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 1. Configure Your Providers

Copy `config/providers.example.json` to `config/providers.json` and enable or add any upstream providers, changelogs, or skill repositories your agents depend on.

### 2. Monitor Upstream Sources for Drift

```bash
python -m src.monitor --config config/providers.example.json --state-dir .drift_state
```

### 3. Generate a Minimal Patch for Your Instruction File

```bash
python -m src.patcher --target ./CLAUDE.md --drift-file .drift_state/latest_drift.json
```

Pass `--apply` to apply the minimal patch directly, or pass explicit signals (`--signals memory_checking authorization_policy`) to test rules offline.

---

## Roadmap

- [x] Multi-provider upstream source registry & SHA-256 content-hash drift detector (`Anthropic`, `OpenAI`, `Google`, custom sources)
- [x] Minimal, idempotent unified diff generator for instruction and skill files (`CLAUDE.md`, `SKILL.md`, `AGENTS.md`)
- [x] Automated test suite (`pytest`) and CI (`ruff` + Python 3.11/3.12 matrix)
- [ ] **v1.0 release on PyPI** (target: within 60 days) with standalone `agent-drift` CLI
- [x] **Bilingual documentation (`EN` / `PT-BR`)** to lower the barrier for new contributors
- [ ] **Behavioral regression harness** (controlled before/after update verification against real agent tasks)
- [ ] **GitHub Action** to open automated PRs whenever upstream model/prompt updates affect repository skills or instruction files
- [ ] **Community rule packs** for Claude Code, Codex, Cursor, and Gemini agents

---

## Contributing

Contributions are welcome — check our open [`good first issue`](https://github.com/lhenriques123/agent-drift/labels/good%20first%20issue) tasks for provider adapters, bilingual docs, drift detection rules, and regression fixtures. Open an issue or submit a PR passing all CI checks (`ruff` + `pytest`).

## License

MIT License — see [LICENSE](LICENSE).
