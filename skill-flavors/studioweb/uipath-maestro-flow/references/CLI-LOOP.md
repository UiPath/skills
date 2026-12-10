<!--skill-flavor:loop-choice:start-->
Studio Web's loop is in [SKILL.md — Lifecycle](../SKILL.md#lifecycle): a new
flow compiles straight into its `.flow`, an edit merges into the target `.flow`, and
both validate that file. The emit-only mode and the packaged-SDK
local gates below are for a terminal; do not use them here.
<!--skill-flavor:loop-choice:end-->

<!--skill-flavor:install-package:start-->
Studio Web ships the SDK in the page, so install nothing. When `uip` reports
that the SDK is below its minimum version, tell the user: Studio Web owns that
copy.
<!--skill-flavor:install-package:end-->

<!--skill-flavor:local-gates:start-->
Studio Web does not use these gates. Its loop is
[SKILL.md — Lifecycle](../SKILL.md#lifecycle). An edit runs
`check --source --baseline` against the target `.flow`, each `prepare` it names,
`merge` of the stamped source into the target `.flow`, then `validate`. A new flow runs `check --source`, each
`prepare` it names, `compile` into its `.flow` (compile lays it out), then `validate`. There is no compiled-artifact `check`; `validate` is that rung. `validate` judges connector and other tenant nodes against the node cache `registry pull` wrote for your login (CLI 1.206 and earlier judge built-in nodes against that cache too); after a stale-handle error, run `uip maestro flow registry pull --force` once and validate again.

Warnings require deliberate review; whether one blocks a release comes from the
surrounding task or release policy.

Never run `uip maestro flow format` on a merged file: it lays out every node
again and discards the positions on the canvas of the user.
<!--skill-flavor:local-gates:end-->

<!--skill-flavor:unresolved-binding-persists:start-->
Still there after the merge: report the node and placeholder. Studio Web owns the SDK copy, so update nothing.
<!--skill-flavor:unresolved-binding-persists:end-->

<!--skill-flavor:product-cli-scaffold:start-->
In Studio Web the project and its `.flow` come from Studio Web itself, and the
SDK verbs run in the page — see
[SKILL.md — Project layout](../SKILL.md#project-layout) and
[Lifecycle](../SKILL.md#lifecycle).
<!--skill-flavor:product-cli-scaffold:end-->

<!--skill-flavor:debug-flags:start-->
In Studio Web the verb is `uip maestro flow debug "<Project>" --inputs '{}'`. `<Project>` is a
project name in the open solution, not a path; it defaults to the open project.
Each connection must be in the solution first. A `500` at `prepare-custom-debug` is
transient: retry once. These are the flags the host takes:

| Need | Exact form |
|---|---|
| JSON inputs | Always, unless `--attachment` is given: `-i '{"name":"value"}'`, or `-i '{}'` when the flow takes none; without either, the run waits on the Debug configuration dialog. Inline only; the host does not read `@file` |
| File input | `--attachment <inputName>=<absolute path>`; repeat per file. Under `/attachments` or `/tmp` only, at most 30 MiB each and 5 files ([operate.md](operate.md#debug--a-real-end-to-end-run)). With it, `-i` is optional |
| Start trigger | `--entry-point <path>`, exactly as `entry-points.json` lists it; omit to start at the default root. It cannot start another flow |
| Wait bound | `--timeout <seconds>`; the default is 120, the range is 10 to 130 |

The host ignores `--output` and `--output-filter`.
<!--skill-flavor:debug-flags:end-->

<!--skill-flavor:debug-readback:start-->
### Reading the reply

The reply is plain text, not a JSON envelope. It has no `Data` fields, so no
projection applies to it:

```text
Attachments: <input> = <id> (<file name>, <size> bytes)
Attachment inputs: <json>
Run timeout: <N> s, as the upload took <M> s. …
<status>
Trace ID: <id>
Output arguments:
<json>
Run logs:
<logs>
Execution trace:
<json>
```

- **The two `Attachment` lines** come only with `--attachment`, and stay when
  the run fails. `Attachment inputs` is the JSON a rerun passes to `--inputs`.
  A slow upload's time comes off the run's timeout, and a `Run timeout: <N> s`
  line then follows them. A rerun with that JSON gets the whole timeout.
- **The status line comes next:** `Successful` or `Succeeded` when the run
  worked, `Faulted`, `Failed` or `Stopped` when it did not, or `TimedOut after <N>s`.
  The command exits 1 when the run failed.
- **`Trace ID`** is there only when the run returned one.
- **`Output arguments`** is the flow's outputs as JSON, or `(not reported)`
  when the run reported none.
- **`Execution trace`** is JSON. Find the faulted element and its message
  there.
- **For more detail,** run `uip traces spans get <Trace ID>`.

The reply has no instance id, so the `debug-instance` commands have nothing to
take. Do not re-run the flow to read the reply again.

For example, a direct-input claim:

```bash
uip maestro flow debug "<Project>" --inputs '{"name":"value"}'
```

`Successful` or `Succeeded` on the status line is evidence for the
product-runtime path; a bare exit code is not.
<!--skill-flavor:debug-readback:end-->
