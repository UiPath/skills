# Brownfield editing

Edit an existing case plan: decompile, edit the source, recompile, and check only what changed. Runtime semantics: [case-runtime.md](case-runtime.md).

<!-- RULE:case.brownfield.pipeline -->
- Start with `uip maestro case decompile <plan> -o <Name>.case.ts --no-pipeline`.
  Edit the generated `.case.ts` and retain `preserveCaseJson(...)`: it keeps
  the foreign metadata the typed surface does not own. Compile back into the
  same plan: `uip maestro case compile <Name>.case.ts -o <plan>`.
<!--skill-flavor:sdk-upgrade:start-->
  Needs `@uipath/maestro-builder-sdk` 6.50.1 or later, which resolves the decompiled
  labels (for example `bOC1`) against that plan's own `bindings` array; an
  older SDK writes the label in as the key, so upgrade first.
<!--skill-flavor:sdk-upgrade:end-->
  Do not pass
  `--bindings <plan>`: it replaces `bindings.json`, so a connector the edit
  adds loses its mapping. Do not run `<Name>.pipeline.mjs`: it writes a plan
  pack and debug never read. Strict decompile fails closed on unresolved
  references. For an explicitly broken input, rerun
  with `--best-effort`, inspect every reported diagnostic, and replace every
  `__UNRESOLVED_*` marker before checking or compiling the repair. Removing or
  repointing a bound task also requires the orphan cleanup under
  [Connections and external work](case-runtime.md#connections-and-external-work); compilation
  and resource refresh do not remove solution declarations.

<!-- RULE:case.brownfield.recompile -->
- Repair by recompiling from source, not by editing the emitted JSON. The
  compiler owns everything synthetic in the plan — a formal argument's slot `id`
  is minted from its name rather than copied from it, task and condition ids are
  derived, and companions are wired to match. A hand-edit fixes the field you
  looked at and leaves the derived ones carrying whatever the broken input had,
  which plain `uip maestro case validate` does not report. `--strict` rejects a
  slot id copied from its name (`STRICT_FORMAL_ARG_ID`), but neither profile
  checks that task and condition ids match their derived form, so `Valid` from
  either does not prove a hand-edit is complete. Round-tripping the whole plan
  re-derives all of them at once.

## Check only what you changed: `check --baseline`

`check` judges the whole case. In an existing plan it also reports defects the
plan already had on stages and tasks you never touched, for example
`TASK_NO_ENTRY` on a task the Designer saved with no entry rule. Those would
fail every edit. Pass the original plan as `--baseline` and each finding says
whether your edit caused it.

The baseline must be the plan as it was before your first compile: compile
writes back into the same plan, so after it the file on disk is your edit.
Never pass that plan itself as `--baseline`: the edit compared with itself
reports every finding as pre-existing, so `check` passes with errors in it.
<!--skill-flavor:check-baseline-original:start-->
At the start of each editing session, before its first compile, copy it aside
and check against the copy. Overwrite any copy an earlier session left: an old
copy would count that session's changes as yours.

```bash
mkdir -p .flow-sdk/original && cp <project>/<plan> .flow-sdk/original/
uip maestro case check <Name>.case.ts --source --baseline .flow-sdk/original/<plan>
```
<!--skill-flavor:check-baseline-original:end-->

```text
✗ [TASK_NO_ENTRY] Task "Escalate" in stage "Intake" has no entry rule — ... (edited)
⚠ [TASK_NO_ENTRY] Task "Archive" in stage "Intake" has no entry rule — ... (pre-existing, not counted)
check: 1 error(s) in edited parts of the case, 0 pre-existing SDK defect(s), 1 pre-existing warning(s).
```

- **`(edited)`** (JSON `origin: "edited"`): fix it. The finding is on a stage,
  task or trigger you added or changed (a renamed task counts as changed), or
  it is new on one you did not touch, so your edit caused it. The exit code is
  1 only while one is left.
- **`(pre-existing, not counted)`**: the original reports the same code on the
  same unchanged stage, task or trigger. Leave it unless the user asked you to
  fix it. A finding that names no stage or task (a case-level rule) is
  pre-existing only when the original reports the same code and message.
- **`(pre-existing)` worded as a probable SDK defect** (JSON
  `class: "lowering"`): `compile` refuses that task even though you did not
  change it, so the compile stops on it. Do not edit the task to get around
  it. Stop, name the task and the code, and tell the user it is a probable SDK
  defect to report at <https://github.com/UiPath/builder-sdk/issues>.
- **`CHECK_INCOMPLETE`**: check stopped before it judged the whole case. Fix
  the error it names, even if the original has it too, then check again.
- **`--baseline ... is not the plan this source was decompiled from`** (exit
  2): the file you passed is not the original, most often the plan after a
  compile wrote your edit into it. Pass the copy you made before the first
  compile. If you no longer have it, decompile the current plan again and use
  that plan as the baseline from now on.

<!--skill-flavor:check-baseline-sdk-upgrade:start-->
Needs two releases: `@uipath/maestro-builder-sdk` 6.97.0 or later, and the
`uip` release that carries UiPath/cli#6081 (`uip` 1.205.0 does not).
- `unknown option '--baseline'` means `uip` is too old, whatever the SDK
  version. Upgrade `uip`. Upgrading the SDK alone gives the same error again.
- `--baseline on case check needs a @uipath/maestro-builder-sdk release that
  supports it` means `uip` is new enough and the SDK is not. Upgrade the SDK copy `uip` uses (workspace copy, else global).

Until both are upgraded, run `check --source` without `--baseline`. In this
fallback only, fix only the errors on stages and tasks you changed, even
though the exit code stays non-zero.
<!--skill-flavor:check-baseline-sdk-upgrade:end-->
