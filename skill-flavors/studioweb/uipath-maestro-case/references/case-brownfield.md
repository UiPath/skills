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
