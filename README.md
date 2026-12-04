# UiPath Agent Skills

[![skills.sh](https://www.skills.sh/b/uipath/skills)](https://www.skills.sh/uipath/skills)

> [!NOTE]
> **Work in Progress** — This repository is under active development. Skills are being added and refined. Contributions, feedback, and ideas are welcome! See [Contributing](#contributing) below.

UiPath Agent Skills give AI coding agents the domain knowledge to build, run, test, and deploy UiPath automations and agents — directly from your development environment. Each skill is a self-contained package of instructions and resources that teaches your coding agent how to perform a specific UiPath task.

## Quick Start

Use the official onboarding installer. It installs Node.js >= 20, `@uipath/cli`, UiPath skills for installed AI coding agents, .NET SDK 8.0, and Python 3.11-3.14.

**macOS/Linux**
```bash
curl -fsSL https://download.uipath.com/uipath-cli/install.sh | bash
```

**Windows**
```powershell
irm https://download.uipath.com/uipath-cli/install.ps1 | iex
```

The installer runs `uip skills install --no-interactive` to wire the skills into detected AI coding agents. To re-run manually or install for one agent, use `uip skills install` or pass `--agent <name>` (e.g. `--agent claude`).

For CI or a CLI-only machine, skip agent skills and runtime installs with `--skip-skills --skip-runtimes` on macOS/Linux or `-SkipSkills -SkipRuntimes` on Windows.

### Try a skill without installing anything

To evaluate a single skill before adopting the whole set, use the [`skills` CLI](https://www.skills.sh) — no UiPath CLI and no project changes required:

```bash
npx skills add UiPath/skills --list              # browse the catalog
npx skills use UiPath/skills@uipath-rpa | claude # run one skill; nothing is written to your project
npx skills add UiPath/skills --skill uipath-rpa  # install just that one skill
```

> **For ongoing use, prefer `uip skills install` above.** It detects every coding agent on your machine and keeps skills updated as they change; `npx skills add` installs a point-in-time copy that you must update yourself with `npx skills update`. Only `uip skills install` and `uip skills update` (both without `--repo`) and `uip update` follow a `versions.skills` pin (`uip config freeze`), so run them from inside the repo that holds the pin. Skills from `npx skills add` come from `main`, and `uip update` does not put them on the pin: remove them with `npx skills remove <SKILL>`, then run `uip skills install`. `npx skills use` writes nothing, so there is nothing to remove, but it runs `main`'s copy of the skill, not the pinned one.

## Skill Catalog

The repository ships skills covering authoring, platform operations, and diagnostics for UiPath automations.

### Authoring

| Skill | Description |
|-------|-------------|
| **uipath-rpa** | RPA workflows (`.xaml` and `.cs` coded) — create, edit, build, run, debug, test; UI automation, Object Repository, Integration Service activities. |
| **uipath-maestro-flow** | Maestro Flow (`.flow`) — author, connect nodes, validate, run, publish; triggers, schedules, evals, incidents. |
| **uipath-agents** | UiPath agents end-to-end — coded (Python: LangGraph, LlamaIndex, OpenAI Agents) and low-code (`agent.json`); scaffold, run, evaluate, deploy. |
| **uipath-maestro-bpmn** | Maestro BPMN process orchestration (`<Name>.bpmn.ts` → `.bpmn`) — author with the TypeScript builder SDK, compile, validate, package, operate, diagnose; edit existing processes by decompiling them. |
| **uipath-maestro-case** | Case Management (`<Name>.case.ts` → `caseplan.case`) — author with the TypeScript builder SDK, compile, validate; edit existing plans by decompiling them. |
| **uipath-coded-apps** | Coded Web Apps and Coded Action Apps — scaffold, build, debug, pack, publish, deploy via `uip codedapp`. |
| **uipath-api-workflow** | API Workflow JSON DSL — author, run, package, publish; HTTP and Integration Service connector activities. |
| **uipath-human-in-the-loop** | Human task authoring and operations — design approval gates, escalations, and validation forms in Flow, Maestro, or coded agents; list, assign, complete, and reassign the resulting Action Center tasks. |
| **uipath-ixp** | Document Understanding (IXP) — project setup, labeling, prediction review, prompt improvement, model publishing. |

### Solution & Planning

| Skill | Description |
|-------|-------------|
| **uipath-planner** | Solution planner, designer and genome writer, driven by verbs — `design` an SDD from a Process Definition Document, `decompose` a multi-project request into a multi-skill task list, `author`, `extract`, `edit` or `check` an automation genome (`*-genome.md`) — the spec `uipath-genome` builds — and, on request, the SDD written from it, which opens on what to settle before the build; `interview` asks what is open, and the genome is kept current when its SDD changes. Guide for people: [working with UiPath genomes](docs/guides/genome/working-with-uipath-genome.md). |
| **uipath-genome** | Builds an automation from its genome (`*-genome.md`) through the owning skills — including refactors of a UiPath project and migrations from another framework — and, with `prepare`, writes the architecture decisions and every question the build would ask into the genome's readiness file ahead of the build. Supervising a live build: [live healing pass](docs/guides/genome/live-healing-pass.md). |
| **uipath-solution** | Solution lifecycle (`.uipx`) — `uip solution init/pack/publish/deploy/activate`. |
| **uipath-review** | Read-only auditor — structural, quality, and best-practice review across RPA, agents, flows, BPMN, coded apps, and solutions. |

### Platform & Operations

| Skill | Description |
|-------|-------------|
| **uipath-platform** | Platform ops via `uip` CLI — auth, Orchestrator (folders, assets, queues, buckets, jobs, triggers), Integration Service, Data Fabric (entities and records), LLM Gateway, traces, licensing. |
| **uipath-admin** | UiPath Admin — Identity Server, Authorization (custom roles, role assignments, PDP), OMS (org, tenants, services, regions), IP restriction, audit; governance policies (AOps product policies and Access ToolUsePolicy). |
| **uipath-test** | Test Manager — manage projects, cases, sets, executions; generate persona-tailored test reports. |
| **uipath-documents** | Document capabilities (`uip documents`) — upload a file to a folder, digitize it to markdown, choose OCR and layout engines, read the whole document or single pages. |

### Diagnostics & Feedback

| Skill | Description |
|-------|-------------|
| **uipath-troubleshoot** | Root-cause investigation across any UiPath product — errors, failures, regressions, stuck jobs, traces, incidents. |
| **uipath-feedback** | Submit bug reports and improvement suggestions via `uip feedback send`. |

### Lifecycle Status

Every skill's maturity is tracked in [`assets/skill-status.json`](assets/skill-status.json) — the source of truth. The table below is generated; refresh it with `python3 scripts/check-skill-status.py --write-readme`.

<!-- BEGIN GENERATED SKILL STATUS -->
| Skill | Status |
|-------|--------|
| `uipath-a2a-agents` | In-development |
| `uipath-activity-migrator` | In-development |
| `uipath-admin` | Stable |
| `uipath-agents` | Stable |
| `uipath-aops` | Preview |
| `uipath-api-workflow` | Stable |
| `uipath-automationhub` | Stable |
| `uipath-bundles` | Preview |
| `uipath-coded-apps` | Stable |
| `uipath-connector-builder` | In-development |
| `uipath-documents` | Preview |
| `uipath-extension` | Preview |
| `uipath-feedback` | Stable |
| `uipath-functions` | Preview |
| `uipath-genome` | Preview |
| `uipath-governance` | Preview |
| `uipath-human-in-the-loop` | Stable |
| `uipath-insights` | Preview |
| `uipath-ixp` | Stable |
| `uipath-maestro-bpmn` | Stable |
| `uipath-maestro-case` | Stable |
| `uipath-maestro-flow` | Stable |
| `uipath-mcp-servers` | Preview |
| `uipath-ontology` | Preview |
| `uipath-planner` | Stable |
| `uipath-platform` | Stable |
| `uipath-process-mining` | Preview |
| `uipath-review` | Preview |
| `uipath-rpa` | Stable |
| `uipath-rules` | In-development |
| `uipath-solution` | Stable |
| `uipath-tasks` | Stable |
| `uipath-test` | Preview |
| `uipath-troubleshoot` | Stable |
| `uipath-vertical-solutions` | Preview |

**Status legend:**
- **Stable** — Stable, production-ready surface; safe for production.
- **Preview** — Not yet stable; may be broadly available or gated/allowlisted, and surface and behavior may change.
- **In-development** — Skill itself is incomplete or unstable; coverage is partial.
<!-- END GENERATED SKILL STATUS -->

## Agents

| Agent | Description |
|-------|-------------|
| **Project Discovery** (`uipath-project-discovery-agent`) | Auto-discovers UiPath project structure, dependencies, and conventions, then writes the context files itself for Claude Code (`.claude/rules/project-context.md`) and UiPath Autopilot (`AGENTS.md`). Triggered automatically when a UiPath project with authored workflows is detected without existing context, or on explicit user request. Skips empty and freshly-scaffolded projects. |

## Multi-Tool Support

`uip skills install` supports these coding agents. It detects the installed ones automatically; pass `--agent <name>` to target one.

| Agent | `--agent` |
|-------|-----------|
| Claude Code | `claude` |
| Cursor | `cursor` |
| GitHub Copilot | `copilot` |
| Codex | `codex` |
| OpenCode | `opencode` |
| UiPath Autopilot | `autopilot` |
| Kiro | `kiro` |
| Windsurf | `windsurf` |
| Antigravity CLI | `antigravity` |
| Devin | `devin` |
| Cline | `cline` |

`--agent copilot` covers GitHub Copilot in VS Code, the Copilot CLI and Visual Studio, which all read `.github/skills` in a project and `~/.copilot/skills` for the user.

### Agents that read `.agents/skills`

The skills follow the open [Agent Skills](https://agentskills.io) standard. These agents read its standard directories, `.agents/skills` in a project and `~/.agents/skills` for the user, so they all install to the same place:

| Agent | `--agent` |
|-------|-----------|
| JetBrains Junie | `junie` |
| Zed | `zed` |
| Warp | `warp` |
| Amp | `amp` |
| Goose | `goose` |
| Kilo Code | `kilo` |
| Qwen Code | `qwen` |
| Augment | `augment` |
| Factory Droid | `droid` |
| Crush | `crush` |
| Mistral Vibe | `vibe` |
| Pi | `pi` |
| OpenHands | `openhands` |
| Any other agent that reads `.agents/skills`, such as Gemini CLI | `standard` |

Zed, Warp, OpenHands and `standard` are not detected automatically; pass `--agent <name>`. Because these agents share one folder, uninstalling for one of them removes the skills for all of them.

### Claude Code

This repository works as a **Claude Code plugin**. Install skills via `uip skills install` (the recommended method above) — this keeps skills updated automatically.

> **Avoid manual plugin installation** (e.g., `claude plugin marketplace add` / `claude plugin install`). Manually installed plugins must be updated manually, and you may miss skill updates and fixes. A plugin added from GitHub follows `main`, not your `versions.skills` pin.

If you've already installed manually, uninstall and re-install via `uip skills install` to switch to automatic updates.

#### Reduce permission prompts

By default, Claude Code prompts for approval on every `uip` command, and a realistic Flow or RPA build runs 25+ distinct subcommands. Claude Code plugins cannot ship permission allowlists declaratively, so run this once to install a curated allowlist of safe read-only commands (registry lookups, validation, local scaffolding) while keeping prompts for side-effectful operations (login, debug, publish):

```text
/uipath:install-permissions
```

The command prints the recommended JSON and offers to merge it into your settings (`~/.claude/settings.json` for global, or project-local `.claude/settings.local.json`). You will also see a one-line nudge at session start until an allowlist is installed.

### OpenAI Codex CLI

`uip skills install --agent codex` is the recommended install, and the only one that follows a `versions.skills` pin. Alternatively, this repository is configured as a Codex CLI skill provider. The `AGENTS.md` file (symlinked to `CLAUDE.md`) provides project instructions, and skills are discovered via `.agents/skills/` (symlinked to `skills/`).

This repository also includes Codex plugin metadata under `.codex-plugin/`. The Codex plugin manifest exposes the same `skills/` directory and shared session hooks.

Install with Codex CLI:

```bash
codex plugin marketplace add UiPath/skills --ref main
codex plugin add uipath@uipath-marketplace
```

> **Codex prerequisite:** Use Codex CLI 0.142.0 or later. This repository uses the repository root as the plugin root, supported since [openai/codex#17066](https://github.com/openai/codex/issues/17066) was resolved.

> **Windows users:** This repo uses git symlinks. Clone with symlinks enabled:
> ```bash
> git clone -c core.symlinks=true https://github.com/UiPath/skills
> ```
>
> If you've already cloned without symlink support, re-enable and re-checkout:
> ```bash
> git config core.symlinks true
> git checkout -- .
> ```
>
> If you encounter a `Filename too long` or `MAX_PATH` error during
> checkout, enable Git long-path support:
> ```bash
> git config --global core.longpaths true
> ```
> Then retry the clone or checkout.

### Cursor IDE

Project rules are provided in `.cursor/rules/` and are automatically loaded by Cursor.

## Contributing

Contributions are welcome! Whether it's a new skill, a bug fix, or a documentation improvement — we'd love your help.

See **[CONTRIBUTING.md](CONTRIBUTING.md)** for the full guide, including:
- Repository structure and architecture
- How to add a new skill (folder layout, SKILL.md format, frontmatter)
- Naming conventions and quality checklist
- Pull request process and branch naming

**Quick version:**

1. Fork this repository
2. Create a feature branch (`feat/add-<skill-name>`)
3. Add your skill under `skills/uipath-<name>/` with a `SKILL.md`
4. Submit a pull request

For questions, ideas, or feedback, please [open an issue](https://github.com/UiPath/uipath-claude-plugins/issues).

### Running coder-eval on demand

[**Run Coder Eval**](https://github.com/UiPath/skills/actions/workflows/run-coder-eval.yml) — GH-hosted workflow that runs `coder-eval` against the skills task tree (`tests/tasks/...`). Use for ad-hoc single-task verification or a folder-scoped sweep on the same infra as the nightly cron. Trigger from the Actions tab → "Run workflow" → fill in `task_globs`. Definition: [`.github/workflows/run-coder-eval.yml`](.github/workflows/run-coder-eval.yml).

### Optimizing a skill's token use

[**Optimize skill**](https://github.com/UiPath/skills/actions/workflows/optimize-skill.yml) — queues the [skill-trimming optimizer](https://github.com/UiPath/skill-trimming-optimizer), which shortens a skill's description, body and references, gates every cut on the skill's eval tasks, and opens a **draft PR** with the report (no PR if a cut regresses a task or the budget runs out). Trigger from the Actions tab → "Run workflow" **on `main`** → enter the skill folder name. You must be listed as a user in the skill's CODEOWNERS rule; team-only owners ask a listed user or an optimizer maintainer. Runs take several hours (up to a day for skills with `windows`-tagged tasks). Definition: [`.github/workflows/optimize-skill.yml`](.github/workflows/optimize-skill.yml).

## Resources

- [UiPath Documentation](https://docs.uipath.com/)
- [UiPath Community](https://community.uipath.com/)

## License

[Apache License 2.0](LICENSE)
