# Test Writing Rules

Tests live in `tests/tasks/<skill-name>/` as coder_eval task YAMLs. Authoritative reference: [tests/README.md](../../tests/README.md) — read it before authoring or editing a task.

## Workflow

1. **`/test-coverage <skill-name>`** — identify coverage gaps before writing anything. Report lands in `tests/reports/<skill-name>.md` with priority-ranked gaps.
2. **`/generate-task <description>`** — scaffold a task YAML for the chosen gap. Do not pass a skill name; the command infers it. Output is an unverified scaffold.
3. **`/lint-task <path>`** — lint the generated YAML before committing.
4. **`/audit-verbs` (conditional)** — run only when `/lint-task` surfaces **CLI verb reachability** findings. Produces `tests/reports/cli-verb-audit.md` and `tests/reports/skill-verb-audit.md` so you can tell whether a stale verb shows up elsewhere. Skip when `/lint-task` is clean.
5. Run the task with `coder-eval` and add a passing-run claim to the PR (lint flags missing claims as High).

## Must-Do

1. **Required tags on every task:** `skill` (`uipath-<name>`) + `tier` (`smoke`|`integration`|`e2e`) + `mode:*` (`build`|`operate`|`diagnose`).
2. **One task YAML per leaf directory.** Tier is a tag, not a folder.
3. **Inherit `agent:` from the experiment.** Override only fields that differ (e.g. `max_turns`).
4. **New skill PRs:** ≥1 smoke + ≥1 e2e task.
5. **Use only the closed tag vocabularies** in tests/README.md §Tag Taxonomy. Propose new values in the PR — never invent inline.
6. **Base new tasks on `tests/templates/test-task-template.yaml`.**

## Sandbox Configuration

### Never install `@uipath/cli` via `env_packages`

The GH smoke runner (`smoke-skills.yml`) installs `@uipath/cli@latest` globally before any task runs. Do **not** list it under `sandbox.node.env_packages`.

**Forbidden:**
```yaml
sandbox:
  node:
    env_packages:
      - "@uipath/cli"          # redundant
      - "@uipath/cli@0.1.21"   # pinned — version skew
      - "@uipath/cli@latest"   # redundant
```

**Correct:**
```yaml
sandbox:
  node: {}
```

Or omit `node:` entirely if no other Node packages are needed.

**Why:** Re-installing the CLI installs a second copy into `node_modules`, potentially shadowing the global binary. A pinned version freezes the CLI at a specific release and silently diverges from the runner's `@latest` install, causing version skew between local runs and CI.

The template at `tests/templates/test-task-template.yaml` does not include `env_packages` — do not add it unless installing a package other than `@uipath/cli`.

### Preinstall `@uipath/uipath-typescript` in offline coded-apps tasks

Coded-apps references defer SDK signatures/scopes to files inside the npm package. If a task bans `npm` AND grades code that calls SDK services, preinstall the package — otherwise agents fetch `.d.ts` files from unpkg and exhaust the turn budget:

```yaml
sandbox:
  node:
    env_packages:
      - "@uipath/uipath-typescript"   # unpinned (same rationale as @uipath/cli above)
```

Do NOT add when:

- Task grades install/build/deploy (e2e) — preinstall pre-solves graded steps
- Graded facts are inlined in the skill (UI patterns, wiring, widget must-knows)
- Refusal test — setup's install creates a root `package.json` declaring the SDK, auto-failing "nothing was built" criteria

Setup runs `npm install` at the sandbox root before the agent starts (creates `package.json`, `package-lock.json`, `node_modules/`). Never pair with criteria asserting a pristine sandbox or `package.json` contents. Keep per-task — experiment defaults hit every suite; the image's global npm space is `uip` tool-discovery territory.

## Success Criteria — Grade Behavior, Not Self-Reports

Use side effects (`command_executed`, `file_exists`, `file_contains`, `json_check`, `run_command`, `skill_triggered`, `command_not_executed`). Never grade on agent monologue.

Weight: `1.0` supporting · `1.5` core command/artifact · `2.0` artifact content · `3.0` primary validation · `5.0–6.0` e2e execution. `pass_threshold: 1.0` unless the criterion has multiple sub-assertions.

When criteria parse CLI output, steer the prompt toward `--output json`, but grade the **outcome** (the parsed value, via `run_command` / `file_check`), NOT the literal flag. Never add a gating `command_executed` check on `(uip|\$UIP)\s+.*--output\s+json`: the flag is outcome-invisible (often the CLI default), so gating on it docks agents that reach the same result without typing it. To record convention adherence, use an advisory check (`pass_threshold: 0`).

### Decision tasks

A rule about a step that is too slow or costly to make in a test (running a robot on forty items, mailing a customer) is tested by the decision it governs. Two forms, in `tests/tasks/<skill>/decisions/`:

- **The edit:** a small project to change, with no Studio on the machine. A script reads the edited files. Prefer it wherever the rule shows in a file.
- **The plan:** a file the user would want to see before the step, in a fixed JSON form (the runs to make, the checks per criterion). A script reads the decision in it, never its wording.

Rules:

1. **One decision per task,** resting on one rule of the skill. The prompt loads the skill, gives real material (a project, a genome, saved run output) and never names the rule.
2. **Show once that the task can fail:** run it on a copy of the skill whose rule says the opposite. A task that passes there tests the model, not the skill.
3. **Nothing starts.** A stand-in `uip` comes first in `PATH` (`mock_path_dirs`), so the task needs no tenant, Studio or robot.
4. **It shows what an agent decides in a short session.** A rule read long before it is needed can pass here and be forgotten in a build: an e2e task still covers it.
5. **Answers vary:** compare pass rates of several repeats with `main`, never one run. A new task is tagged `integration`; it becomes `smoke` once it passes on `main` every time.

## Prompts

Minimal. State the goal and the success bar ("not complete until `uip ... validate` passes"). Do not enumerate CLI flags — the skill teaches those.

## Anti-patterns

- Pinning `@uipath/cli` in `sandbox.node.env_packages` (see Sandbox Configuration above)
- Copying the full `agent:` block instead of inheriting
- Tagging `connector:slack` / `resource:rpa` — `connector` and `resource` are flat boolean markers; the specific value is in the path/`task_id`/body
- Inventing `feature:` leaf names that duplicate the file path
- Hand-holding prompts that list every CLI flag
