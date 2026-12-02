# UI Automation Package Guide

Extension `UiAutomationActivities`, applicable when `project.json` lists `UiPath.UIAutomation.Activities`. Classic activities use `ui:` (`xmlns:ui="http://schemas.uipath.com/workflow/activities"`, shared with classic System and Excel); modern activities use `UiPath.UIAutomationNext.Activities` and `uix:` (`NClick`, `NTypeInto`, `NApplicationCard`, `NCheckState`). Do not pre-scan XAML: grep is not exhaustive and `ui:` over-matches. `analyze` detects every classic UI activity per file and reports a rule ID.

Migration is performed by the service in the **target** UIAutomation package, not the CLI; behavior depends on `--uia-package-version` and newer patches migrate more.

## Hook 1 — Before analyze

### Flags

Availability and defaults come from `<MIGRATOR> analyze --help` on the installed build (Step 0). Other `--uia-*` flags may exist in a newer build; SKILL.md Step 0 says when an unlisted flag may be used.

| Flag | Use |
|---|---|
| `--uia-package-version=<VER>` | Pass resolved `<UIA_VERSION>`; omit when Step 2 fell back to the tool default. If below the built-in minimum, the minimum is used and reported under `UIAUTOMATION-PACKAGE-UPGRADE` at warning level as `Cannot use version … Minimum required version is … Using minimum version.`; the summarizer's `Packages:` line shows `requested …, raised to the tool minimum …`, and Step 3 relays it. |
| `--uia-fix-selector-strategy=true` | Use only on rerun after an ambiguous `SelectorStrategy` build failure (`CS0104` / `BC30561`); it fully qualifies the enum in pre-existing expressions. |
| `--uia-enable-partial-migration=true` | Use only when requested and listed by `--help`. It emits the closest modern activity despite lost fidelity and requires manual review; packages without support ignore it (see version gates). |

All three are extension options; use the `=` form only ([tool-behavior-guide.md § Option binding](../tool-behavior-guide.md#option-binding)).

### Version gates

Known thresholds at the time of writing; the tool's own minimum is the one it reports when it raises a lower request.

| Package version | Unlocks |
|---|---|
| `25.10.21` | Minimum accepted by build `25.10.0`; use as `--min` for the line resolver |
| `25.10.29` | WaitActive / WaitNotActive property migration |
| `25.10.38` | `--uia-enable-partial-migration` honored |

### Resolve the target line

Goal: latest stable patch in the release line used by the client's robots. The steps, command, one question, and feed-unreachable fallback are SKILL.md Step 2; this section defines their basis.

- The resolver drops prereleases, groups by `major.minor`, keeps LTS minor `10` lines, selects the highest stable patch per line, drops lines below the minimum, and returns the two newest lines. When the public feed is blocked, set `UIPATH_ACTIVITY_MIGRATOR_FEED_URL` to a mirror's NuGet v3 flat-container base.
- Compatibility is one-way: a package works on Studio and robots at or above the minimum in its release notes, and an older package works on a newer host. That is why the newest line is the recommendation and the older line the safe pick when the fleet is behind.
- `studioVersion` in `project.json` is not a signal: it records the Studio that last saved the Legacy project, not the one that will open the result or the robots that will run it.
- Question options: newest, "Longest support ahead; requires Studio and robots at or above the minimum this package version lists in its release notes."; older, "Safe pick when the fleet is behind that minimum."

### Stop conditions specific to this package

None before analyze. Project-setting conflicts and unsupported languages appear in analyze results (Hook 2).

## What the extension does

1. **Package bump.** Replaces the `UiPath.UIAutomation.Activities` dependency in place with `[<UIA_VERSION>]` before restore (`UIAUTOMATION-PACKAGE-UPGRADE`, note). Adds and removes nothing else. The package still ships the classic activities, so anything left unmigrated keeps compiling.
2. **Activity migration**, per workflow, depth-first. Which classic type becomes which modern type is decided by the migration service inside the pinned package, so it varies with `<UIA_VERSION>`. Do not describe the mapping from memory. The SARIF names each affected activity by display name and classic type (`sourceActivity`, `activityType`); its `destinationActivity` is only the display name again, which the migrator keeps unchanged. The modern type is visible in the output XAML: find the activity by display name and read the element tag (Hook 3).
3. **Selectors.** Each classic selector is split into a window part (the target's scope selector) and an element part (its full selector). When the window differs from the enclosing scope, the migrator wraps the activity in a generated Use Application/Browser card (open and close mode Never, attach mode single window) or a loose element scope, then merges adjacent generated cards inside a sequence.
4. **Selectors held in variables** cannot be split statically. They are wrapped in a marker expression (`.ToStringWithDelimiter()`) that the runtime splits. Some resulting shapes fail at runtime; Hook 3 delegates their repair.
5. **Object Repository** descriptors are carried over by content hash and reference. No repository files are authored.
6. **Properties.** Timeouts and delays convert from milliseconds to seconds; click type, mouse button, key modifiers, wait-for-ready, and input mode (Send Window Messages / Simulate → interaction mode) map to the modern enums; classic project-setting defaults are written only when they differ from the modern defaults.
7. **Project settings.** The classic runtime browser setting is copied to the modern one when unset. If the modern one is already set to a different browser, the whole UIA migration is aborted for that project (`UIAUTOMATION-PROJECT-SETTINGS-CONFIGURATION-NOT-SUPPORTED`).
8. **Screenshots** for image targets and informative screenshots are written to `<OUTPUT_DIR>/.screenshots/*.png` after the project copy.
9. **Left classic.** Activities the pinned package cannot migrate stay in place unchanged and keep compiling, since the package still ships the classic activities. Each is reported with reason `MigrationNotImplemented`; the analyze results are the only authoritative list for a given project and package version.

## Hook 2 — Triage

Classify by rule ID, never level: a left-classic activity is `UIAUTOMATION-ACTIVITY-MIGRATION-ERROR-<Reason>` at note or warning level, so level-only success is invalid.

Rule IDs use `UIAUTOMATION-` + scope (`PACKAGE`, `WORKFLOW`, `ACTIVITY`, `ACTIVITY-PROPERTY`, or a project-level condition such as `INVALID-UIA-PACKAGE`, `LANGUAGE-NOT-SUPPORTED`, `PROJECT-SETTINGS-CONFIGURATION-NOT-SUPPORTED`) + outcome (`SUCCESS`, `WARNING`, `ERROR`, `PARTIAL`) + optional `-<Reason>`. The summarizer buckets these tokens. Project-level errors block and stop the run. New scopes, outcomes, and reasons may appear with package versions but follow this grammar.

For each rule or reason, use `fullDescription` in `tool.driver.rules` and the result's migrator-written `message.text`; quote that message in the report and derive the manual step from it. Do not maintain rule or reason lists here.

## Hook 3 — After upgrade

After the Step 5 build passes, act in this order:

1. **Annotations.** Migrated activities have design-time annotations, one line per message: `[PostMigration Action Required]: <TYPE>: <message>`, followed by `[Existing annotation]: <user text>` when the classic activity had one. List them per file from XAML as report needs-attention items. Run the listing even when summarizer output and build warnings appear to cover them.

   Bash:

   ```bash
   grep -rn "PostMigration Action Required" --include=*.xaml "<OUTPUT_DIR>"
   ```

   PowerShell:

   ```powershell
   Get-ChildItem -LiteralPath "<OUTPUT_DIR>" -Recurse -Filter *.xaml | Select-String -SimpleMatch 'PostMigration Action Required' | ForEach-Object { '{0}:{1}:{2}' -f $_.Path, $_.LineNumber, $_.Line.Trim() }
   ```

   Nothing substitutes for this listing.

2. **Expression-selector defects.** If output contains `.ToStringWithDelimiter()`, run the full [uia-post-migration-fix-guide.md](../uia-post-migration-fix-guide.md) procedure with `<OUTPUT_DIR>` as `<MIGRATED_DIR>`: scan, classify each variable's value, present the findings table, confirm once, apply Fix 1 and Fix 2 with targeted edits, validate each edited file, then rebuild. Never rework or improve a marked selector; the defects are structural, and a selector rewrite destroys the variable binding.

Report inputs:

- **Left classic.** Unsupported activities compile and run as classic. They are the `<L>` status-line count, and the summarizer's "UIA not migrated" section inventories them (SKILL.md Step 6). Never name a modern equivalent: several, including Wait Attribute, Anchor Base, and Start Process, lack one-to-one counterparts. Never use `<ui:` counts as a cross-check because the prefix includes classic System and Excel activities and property elements such as `<ui:Highlight.Target>`.

A build error requesting a flag is handled in Step 5 by [build-verification-guide.md](../build-verification-guide.md), using Hook 1 flags; never edit package versions in output (Rule 7).

On request only, never in the report, identify a specific result by the SARIF-reported display name; the nearest opening tag above it is its modern type. The second command counts produced modern activity elements by opening tags only, excluding property elements such as `<uix:NClick.Target>`; generated Use Application/Browser cards are included and may exceed migrated-activity counts:

```bash
grep -rn -B6 "DisplayName=\"<SOURCE_ACTIVITY_DISPLAY_NAME>\"" --include=*.xaml "<OUTPUT_DIR>" | grep -oE "<[a-z]+:[A-Za-z]+" | tail -1
grep -rhoE "<uix:N[A-Za-z]+([[:space:]]|/?>)" --include=*.xaml "<OUTPUT_DIR>" | sed -E 's/[[:space:]\/>]+$//' | sort | uniq -c | sort -rn
```
