<!--skill-flavor:bindings-refresh:start-->
  `bindings_v2.json`. Studio Web has no `uip solution resources refresh`: add
  each connection the solution does not list with `uip solution resources add`
  (the [Validation loop](../SKILL.md#validation-loop)).
<!--skill-flavor:bindings-refresh:end-->

<!--skill-flavor:orphan-cleanup:start-->
- Compiling does not remove solution resources. After removing or repointing a
  resource-bound task, list local solution resources with `uip solution
  resources list --source local --output json`. Studio Web has no `uip solution
  resources remove`: name each orphaned process or app the list still shows,
  with its listed key, and ask the user to remove it from the solution in
  Studio Web. Never name the Case project's own process/package pair, or a
  package entry.
<!--skill-flavor:orphan-cleanup:end-->

<!--skill-flavor:docextraction-refresh:start-->
<!--skill-flavor:docextraction-refresh:end-->

<!--skill-flavor:sdk-upgrade:start-->
  Needs `@uipath/maestro-builder-sdk` 6.50.1 or later, which resolves the decompiled
  labels (for example `bOC1`) against that plan's own `bindings` array. Studio Web
  ships its own SDK: when the compiled plan has a decompiled label as a binding key,
  copy `.flow-sdk/original/<Plan>` back over the target and tell the user that this
  Studio Web build cannot keep a Designer-saved plan's binding map yet.
<!--skill-flavor:sdk-upgrade:end-->

<!--skill-flavor:check-baseline-original:start-->
Studio Web already keeps it as the undo copy `.flow-sdk/original/<Plan>`:

```bash
uip maestro case check .flow-sdk/<Project>.case.ts --source --baseline .flow-sdk/original/<Plan>
```
<!--skill-flavor:check-baseline-original:end-->

<!--skill-flavor:check-baseline-sdk-upgrade:start-->
Needs `@uipath/maestro-builder-sdk` 6.97.0 or later and the `uip` release that
carries UiPath/cli#6081, both in Studio Web. If `check` answers `unknown option
'--baseline'` (`uip` too old) or `--baseline on case check needs a
@uipath/maestro-builder-sdk release that supports it` (SDK too old), this
Studio Web build is older than that. Studio Web owns both copies, so tell the
user. Until it is
upgraded, run `check --source` without `--baseline`, and in this fallback only,
fix only the errors on stages and tasks you changed, even though the exit code
stays non-zero. If a compile then stops on a task you did not change, stop: name the
task and its code to the user.
<!--skill-flavor:check-baseline-sdk-upgrade:end-->

<!--skill-flavor:task-exit-upgrade:start-->
  Studio Web owns both copies. When either is behind, this Studio Web build
  does not support task exit rules yet: tell the user. Do not author the rule
  there, and never write a different rule in its place. Keep a `task-exited`
  rule that the plan already has.
<!--skill-flavor:task-exit-upgrade:end-->

<!--skill-flavor:milestones-upgrade:start-->
  Studio Web owns both copies. When either is behind, this Studio Web build
  does not support milestones yet: tell the user. Do not author a milestone or
  the rule there, and never write a different rule in its place. Keep a
  milestone or `milestones-recorded` rule that the plan already has.
<!--skill-flavor:milestones-upgrade:end-->

<!--skill-flavor:df-entity-sdk:start-->
  - **Version:** needs `@uipath/maestro-builder-sdk` 6.127.0 or later. Studio
    Web owns the SDK copy. Write the resource form and compile: when the picker
    field reads `=bindings.<id>` and the root bindings hold its `entity` name
    and folder pair, this build writes the picker. When the field holds the
    object itself, the build predates 6.127.0: tell the user that it cannot
    write a folder entity's picker and to pick the entity in the designer, and
    never switch a folder entity to a tenant one. Tenant fields need no
    upgrade.
<!--skill-flavor:df-entity-sdk:end-->
