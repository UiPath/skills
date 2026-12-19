---
name: install-permissions
description: Install a curated Claude Code allowlist for safe `uip` subcommands so the agent is not prompted on every command.
---

# Install UiPath permission allowlist

Help the user add a curated allowlist of safe `uip` subcommands to their Claude Code settings so the agent is not prompted on every command.

**Why this command exists.** Claude Code plugins cannot ship permission rules declaratively — per the [plugins docs](https://code.claude.com/docs/en/plugins.md#ship-default-settings-with-your-plugin), only the `agent` and `subagentStatusLine` keys are honored in a plugin-shipped `settings.json`; any `permissions` block is silently ignored. Without a user-configured allowlist, every `Bash(...)` invocation prompts for approval, and a realistic Flow or RPA build runs 25+ distinct `uip` subcommands.

## Steps

1. **Ask which variant to install** using `AskUserQuestion`:
   - **Full — with safety rails** (default, recommended) — writes both `allow` and `ask`. Commands that change the tenant, reach a robot or run code still prompt, even under `defaultMode: bypassPermissions` or `--dangerously-skip-permissions`: every `publish` / `deploy` / `push` / `upload`, `rpa remote`, `rpa packages install`, `is resources run` with a request body or a script, connection and folder writes, `admin`, flow `debug` / `pack` / `eval`, `projects resync` and `login`. Prevents accidental prod publishes in YOLO mode, and makes the usual `uip …` form of these commands prompt when text in a job log or a ticket asks for them. It is not a security boundary: see the note on command text below.
   - **Allow-only — no safety rails** — writes only the `allow` block. Power users who explicitly want zero prompts under `--dangerously-skip-permissions` pick this. Accept that a stray `uip solution publish` will execute without confirmation.

2. **Ask where to install the allowlist** using a second `AskUserQuestion`:
   - **Project — `.claude/settings.local.json`** (default) — applies only to the current project; conventionally not committed to git.
   - **Project — `.claude/settings.json`** — applies only to the current project; usually committed.
   - **Global — `~/.claude/settings.json`** — applies to every project.
   - **Just print it** — output the JSON only, do not write anything.
   - **Something else** — accept a custom path string.

3. **Read the target file.** If it exists, parse the JSON strictly. If it already contains `permissions.allow` or `permissions.ask`, preserve existing entries and add only the missing ones (deduplicate by exact string). If there is no `permissions` block, add one. If the file parses as invalid JSON, abort with a clear message and ask the user to fix it manually — do not attempt to rewrite.

   - If the user chose **allow-only** in step 1 and the target file already has relevant `ask` entries from a prior run, **do not remove them** — leave existing `ask` rules intact. Only the `write` side is skipped; pre-existing safety rails the user already opted into stay put.
   - If `permissions.allow` contains a rule from [Retired rules](#retired-rules), propose to remove it, for both variants. An earlier version of this command wrote it, and it approves every verb in its group, also the writes that the allowlist below keeps behind a prompt. A merge that only adds rules does not remove it. List each one in the step 4 diff as a removal, with that reason, and remove it only after the step 5 confirmation.

4. **Show the proposed diff** — print the delta (new entries being added to `allow`, and to `ask` if included, and retired rules being removed from `allow`) before writing. Do not print the full file.

5. **Ask for explicit confirmation** to write. Do not write without a yes.

6. **Write the file** with the merged JSON. Preserve existing formatting (indentation, key order) as much as reasonably possible.

7. **Report** the path written, which variant was installed (full vs allow-only), and tell the user the new rules take effect on the next tool call — no restart required.

## Recommended allowlist

Split by risk. `allow` = read-only or local-only commands; `ask` = commands with cloud or filesystem side effects (keep the prompt even if a future `defaultMode` tries to auto-allow).

Every `allow` rule names one verb. A wildcard after a command group, such as `Bash(uip rpa *)`, would also allow the group's writes, and every verb that a later CLI adds to the group. `tests/scripts/test_install_permissions_allowlist.py` checks the block below against the CLI catalog (`assets/uip-catalog-snapshot.json`): no group wildcard and no mutating verb in `allow`, no unknown verb in `ask`, and an `ask` rule for every publish, deploy, push and upload verb.

```jsonc
{
  "permissions": {
    "allow": [
      // binary + auth status (read-only)
      "Bash(uip --version)",
      "Bash(uip login status *)",
      "Bash(which uip)",

      // discovery — registry, Integration Service and Orchestrator reads. Scoped PER VERB:
      // a group wildcard such as `uip is *` would also allow the group's writes, and every
      // verb a later CLI adds to the group.
      "Bash(uip maestro flow registry get *)",
      "Bash(uip maestro flow registry list *)",
      "Bash(uip maestro flow registry pull *)",
      "Bash(uip maestro flow registry search *)",
      // connector library shared by Flow, Case and BPMN; reads the tenant, writes only project-local files
      "Bash(uip maestro registry describe *)",
      "Bash(uip maestro registry path *)",
      "Bash(uip maestro registry prepare *)",
      "Bash(uip maestro registry pull *)",
      "Bash(uip maestro registry search *)",
      // Integration Service reads. The HTTP connector takes its target URL in `--body`, so the
      // `run` verbs with a body (create/update/replace) and `run script` are in `ask`.
      "Bash(uip is activities list *)",
      "Bash(uip is activities metadata generate *)",  // local: builds metadata from a file
      "Bash(uip is connections base-url *)",
      "Bash(uip is connections list *)",
      "Bash(uip is connections ping *)",
      "Bash(uip is connectors event-operations *)",
      "Bash(uip is connectors get *)",
      "Bash(uip is connectors list *)",
      "Bash(uip is connectors metadata *)",
      "Bash(uip is connectors publish-status *)",
      "Bash(uip is connectors swagger *)",
      "Bash(uip is connectors versions *)",
      "Bash(uip is connectors builder activity get *)",  // connector builder reads; builder writes keep the prompt
      "Bash(uip is connectors builder activity list *)",
      "Bash(uip is connectors builder auth get *)",
      "Bash(uip is connectors builder inspect *)",
      "Bash(uip is connectors builder state query *)",
      "Bash(uip is connectors builder validate *)",
      "Bash(uip is resources describe *)",
      "Bash(uip is resources list *)",
      "Bash(uip is resources run get *)",   // reads from the connection's vendor; no --body, so no URL to choose
      "Bash(uip is resources run list *)",
      "Bash(uip is triggers describe *)",
      "Bash(uip is triggers objects *)",
      "Bash(uip is typecache activities *)",
      "Bash(uip is typecache packages *)",
      // Orchestrator folder reads; create/delete/move/update are in `ask`
      "Bash(uip or folders get *)",
      "Bash(uip or folders list *)",
      "Bash(uip or folders runtimes *)",

      // local-only flow / solution / agent scaffolding
      "Bash(uip maestro flow init *)",
      "Bash(uip maestro flow validate *)",
      "Bash(uip maestro flow format *)",
      "Bash(uip maestro flow check *)",
      "Bash(uip maestro flow compile *)",
      "Bash(uip maestro flow decompile *)",
      "Bash(uip maestro flow migrate *)",
      "Bash(uip maestro flow merge *)",
      "Bash(uip maestro flow extraction check *)",
      "Bash(uip solution init *)",
      "Bash(uip solution new *)",      // retired verb, kept for agents on a CLI that predates the rename
      // per verb, because `projects publish` and `projects resync` reach the tenant — both are in `ask`
      "Bash(uip solution projects add *)",
      "Bash(uip solution projects import *)",
      "Bash(uip solution projects list *)",
      "Bash(uip solution projects remove *)",
      "Bash(uip solution project add *)",
      "Bash(uip solution project import *)",
      "Bash(uip solution project list *)",
      "Bash(uip solution project remove *)",
      // local solution resource JSONs; `list` and `add` read Orchestrator, nothing writes to it
      "Bash(uip solution resources add *)",
      "Bash(uip solution resources edit *)",
      "Bash(uip solution resources get *)",
      "Bash(uip solution resources list *)",
      "Bash(uip solution resources refresh *)",
      "Bash(uip solution resources remove *)",
      "Bash(uip agent init *)",
      "Bash(uip agent validate *)",

      // RPA skill — local project work. Scoped PER VERB: `rpa *` would also allow `publish`,
      // `packages install` and `remote exec` (a shell on the robot); those are in `ask`.
      // `run`, `debug start` and `uia` run code or drive the desktop: they keep the default
      // prompt, like any script. So do `cleanup`, `rename`, `settings set`, `tm` writes,
      // `test-data` and `data-fabric-entities install`.
      "Bash(uip rpa activities find *)",
      "Bash(uip rpa activities get-default-xaml *)",
      "Bash(uip rpa analyze *)",
      "Bash(uip rpa analyzer-rules list *)",
      "Bash(uip rpa build *)",
      "Bash(uip rpa data-fabric-entities list *)",
      "Bash(uip rpa execution cancel *)",
      "Bash(uip rpa files diff *)",
      "Bash(uip rpa get-library-object-repository *)",
      "Bash(uip rpa get-object-repository *)",
      "Bash(uip rpa init *)",
      "Bash(uip rpa instances list *)",
      "Bash(uip rpa pack *)",
      "Bash(uip rpa packages inspect *)",
      "Bash(uip rpa packages versions *)",
      "Bash(uip rpa project migrate analyze *)",
      "Bash(uip rpa settings get *)",
      "Bash(uip rpa studio start *)",
      "Bash(uip rpa templates search *)",
      "Bash(uip rpa tm status *)",
      "Bash(uip rpa validate *)",
      "Bash(uip rpa workflow-examples get *)",
      "Bash(uip rpa workflow-examples list *)",
      // debug verbs that act on a run the user already approved with `uip rpa debug start`
      "Bash(uip rpa debug break *)",
      "Bash(uip rpa debug continue *)",
      "Bash(uip rpa debug continue-ignore *)",
      "Bash(uip rpa debug continue-retry *)",
      "Bash(uip rpa debug resume *)",
      "Bash(uip rpa debug set-breakpoints *)",
      "Bash(uip rpa debug state *)",
      "Bash(uip rpa debug step-into *)",
      "Bash(uip rpa debug step-out *)",
      "Bash(uip rpa debug step-over *)",
      "Bash(uip rpa debug toggle-breakpoint *)",

      // uipath-troubleshoot — read-only diagnostics. Scoped PER VERB on purpose:
      // a bare `uip or jobs *` would also allow stop/start/restart/resume;
      // `uip or queues *` would allow create/delete/update; `uip maestro bpmn instance *`
      // would allow cancel/retry/goto/variables-set. Mutating verbs are left out so
      // they keep prompting (fails closed — a new CLI verb is never auto-allowed).
      "Bash(uip or jobs get *)",
      "Bash(uip or jobs list *)",
      "Bash(uip or jobs logs *)",
      "Bash(uip or jobs history *)",
      "Bash(uip or jobs healing-data *)",
      "Bash(uip or assets get *)",
      "Bash(uip or assets list *)",
      "Bash(uip or licenses info *)",
      "Bash(uip or licenses list *)",
      "Bash(uip or users get *)",
      "Bash(uip or users list *)",
      "Bash(uip or queue-items get *)",
      "Bash(uip or queue-items get-history *)",
      "Bash(uip or queue-items get-last-retry *)",
      "Bash(uip or queue-items list *)",
      "Bash(uip or queues get *)",
      "Bash(uip or queues list *)",
      "Bash(uip docsai ask *)",
      "Bash(uip traces spans get *)",
      "Bash(uip maestro bpmn instance get *)",
      "Bash(uip maestro bpmn instance list *)",
      "Bash(uip maestro bpmn instance incidents *)",
      "Bash(uip maestro bpmn instance element-executions *)",
      "Bash(uip maestro bpmn instances get *)",  // the CLI catalog lists the group as `instances`
      "Bash(uip maestro bpmn instances list *)",
      "Bash(uip maestro bpmn instances incidents *)",
      "Bash(uip maestro bpmn instances element-executions *)",

      // uipath-troubleshoot — investigation workspace (local, throwaway) + bundled playbooks.
      // Write/Edit prompt by default; the Read rules are insurance (file reads are not gated
      // by Claude Code, but they document intent and survive stricter permission modes).
      "Read(.local/investigations/**)",
      "Write(.local/investigations/**)",
      "Edit(.local/investigations/**)",
      "Read(//**/uipath-troubleshoot/references/**)"
    ],
    "ask": [
      "Bash(uip login)",
      "Bash(uip login --authority *)",
      "Bash(uip maestro flow debug *)",
      "Bash(uip maestro flow pack *)",
      "Bash(uip maestro flow publish *)",
      "Bash(uip maestro flow eval *)",
      "Bash(uip solution projects publish *)",
      "Bash(uip solution projects resync *)",
      "Bash(uip solution project publish *)",
      "Bash(uip solution project resync *)",
      "Bash(uip solution upload *)",
      "Bash(uip solution publish *)",
      // reaches a robot: `remote exec` runs a shell as the robot account; or adds a dependency from a feed
      "Bash(uip rpa remote *)",
      "Bash(uip rpa packages install *)",
      // fetches packages; `--nuget-sources-config-path` and `--feed-folder` choose the feeds
      "Bash(uip rpa restore *)",
      "Bash(uip rpa analyze *--feed-folder*)",
      "Bash(uip rpa analyze *--nuget-sources-config-path*)",
      "Bash(uip rpa build *--feed-folder*)",
      "Bash(uip rpa build *--nuget-sources-config-path*)",
      "Bash(uip rpa pack *--feed-folder*)",
      "Bash(uip rpa pack *--nuget-sources-config-path*)",
      // Integration Service writes, vendor calls with a body (the HTTP connector reaches any URL), scripts
      "Bash(uip is resources run create *)",
      "Bash(uip is resources run delete *)",
      "Bash(uip is resources run replace *)",
      "Bash(uip is resources run script *)",
      "Bash(uip is resources run update *)",
      "Bash(uip is connections create *)",
      "Bash(uip is connections delete *)",
      "Bash(uip is connections edit *)",
      "Bash(uip is connectors import *)",
      "Bash(uip is connectors publish *)",
      // Orchestrator folder writes
      "Bash(uip or folders create *)",
      "Bash(uip or folders delete *)",
      "Bash(uip or folders move *)",
      "Bash(uip or folders update *)",
      // organization administration: tokens, roles, external-app secrets, IP restrictions
      "Bash(uip admin *)",
      // publish, deploy, push and upload send data to the tenant
      "Bash(uip codedagent deploy *)",
      "Bash(uip codedagent publish *)",
      "Bash(uip codedagent push *)",
      "Bash(uip codedapp deploy *)",
      "Bash(uip codedapp publish *)",
      "Bash(uip codedapp push *)",
      "Bash(uip conversational conversations attachments upload *)",
      "Bash(uip df files upload *)",
      "Bash(uip extension upload *)",
      "Bash(uip function publish *)",
      "Bash(uip function push *)",
      "Bash(uip ixp documents upload *)",
      "Bash(uip ixp projects publish *)",
      "Bash(uip maestro bpmn process publish *)",
      "Bash(uip or bucket-files upload *)",
      "Bash(uip or kb publish *)",
      "Bash(uip or libraries upload *)",
      "Bash(uip or packages upload *)",
      "Bash(uip or skill-bundles publish *)",
      "Bash(uip pm apps publish *)",
      "Bash(uip pm files upload *)",
      "Bash(uip rpa publish *)",
      "Bash(uip tm attachment upload *)",
      "Bash(uip vss publish *)"
    ]
  }
}
```

## Notes

- Pattern syntax is literal-prefix + `*` wildcard with a space before `*` — see the [Claude Code settings docs](https://code.claude.com/docs/en/settings.md#permissions-configuration).
- `Bash(uip login status *)` matches `uip login status --output json`; `Bash(uip login)` (exact, no wildcard) matches only the bare interactive login so it keeps its prompt.
- A trailing ` *` also matches the bare command: `Bash(uip rpa build *)` matches `uip rpa build` too ([permissions docs](https://code.claude.com/docs/en/permissions), "Wildcard patterns"). So the block has no separate bare rule next to a ` *` rule.
- Rule precedence in Claude Code is `deny > ask > allow`, and rules are evaluated **before** `defaultMode` / `--dangerously-skip-permissions`. So the `ask` list in the full variant still forces a prompt under YOLO mode — that is the point of it, and it is the difference between the two variants offered in step 1.
- `ask` rules match the command text that the agent writes, not the program that runs ([permissions docs](https://code.claude.com/docs/en/permissions), "What a Bash rule doesn't match"). `Bash(uip rpa remote *)` stops `uip rpa remote exec …`, but not `sh -c 'uip rpa remote exec …'`, `/usr/local/bin/uip rpa remote exec …` or `npx @uipath/cli rpa remote exec …`. In the default mode these forms still prompt, because no `allow` rule matches them. Under bypass mode they run. Do not use bypass mode on a session that reads untrusted text, such as job logs, tickets, emails or connector records.
- `rpa restore` fetches the packages that the project declares, and `rpa build`, `rpa pack` and `rpa analyze` restore them first. `--nuget-sources-config-path` and `--feed-folder` choose the feeds, so a command with one of these flags is in `ask`, and `rpa restore` is in `ask` always. `rpa build`, `rpa validate`, `rpa pack` and `rpa analyze` without these flags stay in `allow`, because the RPA skill runs them after each change. Like `dotnet build`, they trust the packages that `project.json` declares: allow them only on a project that you trust. In the default mode, a change to `project.json` or to a NuGet config file prompts as an edit.
- If the user has existing `permissions.deny` rules mentioning `uip`, do not remove them — respect explicit denials even if they conflict with the recommended allowlist. Surface the conflict in chat and ask.
- Never modify `~/.claude/settings.json` without explicit consent — that file often contains secrets (tokens, env vars) and should not be edited casually. If the user picks the global option, re-confirm before writing.
- The full variant's `ask` block intentionally guards `uip solution upload`, `uip maestro flow debug`, `uip maestro flow pack`, `uip maestro flow publish`, `uip maestro flow eval`, `uip solution publish`, `uip solution projects publish`, `uip solution projects resync`, and `uip login` — these produce real cloud side effects (publishing, executing flows, tenant auth). It also guards every other `publish` / `deploy` / `push` / `upload` verb in the CLI catalog (each one sends data to the tenant, so each one is also a way out for a stolen token), and the `admin` group. `uip solution projects` is therefore allowlisted per verb rather than as a group, so its two tenant verbs keep prompting. The `uipath-maestro-flow` skill's rules explicitly require user consent before cloud-executing a flow.
- `uip agent init` is in `allow` (scaffolding — same as `uip maestro flow init`). It does not publish to the cloud; it creates local agent project files.
- RPA verbs are allowlisted **per verb**, never as `uip rpa *`. The RPA tree holds `rpa publish` (to Orchestrator), `rpa packages install` (adds a dependency from a feed) and `rpa remote exec` (runs `cmd.exe /c` or `/bin/sh -c` on an unattended robot as the robot account). Those are in `ask`. `rpa run` and `rpa debug start` run the workflow, and a workflow can hold Invoke Code or Invoke PowerShell, so they are in neither list: they prompt in the default mode, like any script, and run under bypass mode. In `allow` they would let injected text write a workflow and run it with no prompt. The debug verbs that only step through a run (`continue`, `step-over`, `state`, ...) are in `allow`, because the user already approved the run when it started. `rpa uia` drives the local desktop and keeps the default prompt.
- Integration Service verbs are allowlisted **per read verb**, never as `uip is *`. `uip is resources run` calls the vendor API through a connection. The HTTP connector takes its target URL and payload in `--body`, so `run create`, `update`, `replace` and `delete`, and `run script` (which takes an inline script), are in `ask`. `run get` and `run list` have no `--body`: they read from the endpoint that the connection already points at, so they are in `allow`. Connection writes (`create`, `delete`, `edit`) and connector `import` / `publish` are in `ask` too.
- The `uipath-troubleshoot` skill is read-only — it inspects jobs, assets, queue-items, traces, and Maestro instances but never mutates them. Its verbs are allowlisted **per read verb** (e.g. `uip or jobs get *`, not `uip or jobs *`) so mutating siblings keep prompting: `or jobs stop/start/restart/resume`, `or assets create/delete/update/share`, `or licenses toggle`, `or queues create/delete/update/share/unshare`, `or queue-items add/bulk-add/update/delete/delete-bulk/set-reviewer/unset-reviewer/set-review-status`, and `maestro bpmn instance cancel/retry/goto/pause/resume/migrate/message send/variables-set`. This fails closed — a newly shipped CLI verb is never auto-allowed.
- The troubleshoot rules cover the canonical short form `uip or …`. If the agent uses the long-form alias `uip orchestrator …`, it will still prompt; the fix is to keep the skill on the short form, not to widen the allowlist.
- `Read/Write/Edit(.local/investigations/**)` cover the throwaway investigation workspace the troubleshoot sub-agents write to (`state.json`, `hypotheses.json`, `evidence/`, `raw/`, `depth-check.json`, etc.). Without the `Write`/`Edit` rules every investigation step prompts.
- `Read(//**/uipath-troubleshoot/references/**)` matches the skill's bundled playbooks wherever the plugin is installed (`//` anchors to the filesystem root; `**/` matches arbitrary intermediate dirs). Per the Claude Code docs, file reads are never gated, so this rule is insurance rather than load-bearing.

### Retired rules

Earlier versions of this command wrote these group rules into `permissions.allow`. Each one approves every verb in its group, and every verb that a later CLI adds to the group. Step 3 proposes to remove them. The session hook (`hooks/suggest-permissions.mjs`) tells the user to run this command when one of them is in `allow`.

- `Bash(uip rpa *)`
- `Bash(uip is *)`
- `Bash(uip or folders *)`
- `Bash(uip solution resources *)`
- `Bash(uip solution project *)`
- `Bash(uip maestro flow registry *)`
- `Bash(uip maestro registry *)`
- `Bash(uip flow registry *)`
