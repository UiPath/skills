# Acquisition Guide

How the skill finds and verifies the Activity Migrator: Helm's, through `uip`, or the standalone `UiPath.Upgrade.exe` in a folder the user names. The script `scripts/ensure-migrator.mjs` implements this, run with `node`; read here when it fails or the user asks where the tool lives.

## What ships

| Item | Value |
|---|---|
| Helm | The migrator ships inside every Windows Helm and runs from Helm's folder with Helm's DLLs: `UiPath.Upgrade.exe analyze\|upgrade\|bulk\|version <args>`, next to `UiPath.Studio.Helm.exe`, is Helm's own apphost under another name, and `uip` runs it (a Helm without it runs the migrator as `UiPath.Studio.Helm.exe migrate <verb> <args>`). `uip` installs Helm with its RPA tool, from the npm packages `@uipath/studio-helm-win32-x64` and `@uipath/studio-helm-win32-arm64`, which are optional dependencies of `@uipath/rpa-tool`. The Studio MSI carries the same Helm |
| `uip` commands | `uip rpa project migrate analyze\|upgrade\|bulk\|version <args>` hands its arguments to Helm's migrator unchanged. stdout, stderr and the exit code are the migrator's; stdout is SARIF with `--output-format sarif`. The commands take no `uip` options of their own (no `--format`, `--output`, `--verbose`): everything goes to the migrator. There is no install step |
| Public download | `https://download.uipath.com/upgrade/UiPath.Upgrade.Cli.zip`, the standalone `UiPath.Upgrade.exe`, for a machine where `uip` cannot supply the migrator |
| Also available from | Automation Cloud → Help → Resources → Downloads → Activity Migrator Tool; Customer Portal (`https://customerportal.uipath.com/`) |
| Archive | Zip with `UiPath.Upgrade.exe` at the archive root and extensions under `Extensions/<Name>/` |
| Runtime | Through `uip`: Helm runs on the dotnet of the Robot or Studio install, else on the `dotnet` on `PATH` with `DOTNET_ROLL_FORWARD=LatestMajor`. `uip` resolves it; the script checks nothing. The archive: Windows and the .NET Desktop Runtime of the major version the build targets, recorded in `UiPath.Upgrade.runtimeconfig.json` next to the exe |
| Version | `uip rpa project migrate version` prints Helm's version as its last stdout line, e.g. `27.0.207-dev` or `26.10.x`; the SARIF `tool.driver.version` carries the same. `UiPath.Upgrade.exe version` prints the archive's own |

Both forms take the same arguments and write the same SARIF and reports: exit code 0 whatever the outcome, extension options bind only as `--name=value`, reports go to `<PROJECT_DIR>/.upgrade` ([tool-behavior-guide.md](tool-behavior-guide.md)).

Studio does not need to be installed. Opening the migrated project afterwards needs Studio 2024.10 or later.

## Helm through uip

The script runs `uip rpa project migrate version` without `UIPATH_STUDIO_PID` in its environment. A version on the last stdout line means the migrator is there: the script reports `source: uip` and the skill runs `uip rpa project migrate <verb>` from then on.

| Setup | What to do | Helm comes from |
|---|---|---|
| Online | Nothing | The Helm npm package installed with `uip` |
| Internal npm registry (Artifactory, Nexus, …) | `.npmrc` routes the `@uipath` scope to the registry, as for the CLI itself | The same registry, at `uip` install time |
| Air-gapped, CLI installed from its air-gapped archive (Windows) | Nothing: the archive carries Helm | The archive |
| Studio installed (MSI) | Set `HELM_LOCAL_DIR` to the Studio folder that holds `UiPath.Studio.Helm.exe` | The Studio install, run in place |

The first call after a CLI update copies Helm into its run slot under `%LOCALAPPDATA%\UiPath\Helm`, which can take a minute or two; later calls start at once.

`uip`'s own failures print one JSON object, on stdout or stderr, and exit 1:

```json
{"Result":"Failure","Message":"…","Instructions":"…","Code":"helm-missing"}
```

| `uip` result | Cause | Script |
|---|---|---|
| `Code: not-windows` | Not a Windows machine | Fails with `not-windows` |
| `Code: helm-missing` | `uip` was installed without its optional Helm dependency (`--omit=optional`, `--no-optional`), or `HELM_LOCAL_DIR` names a folder without Helm. The fix: reinstall `uip` with its optional dependencies, or correct `HELM_LOCAL_DIR` | Reports `missing` |
| An unknown-command error | A `uip` released before `project migrate`. The fix: update the CLI (`uip update`) | Reports `missing` |
| `version` exits non-zero with Helm's own error | A Helm released before the `migrate` verb, typically through `HELM_LOCAL_DIR`. The fix: a newer Helm | Reports `missing` |
| `uip` is not found | No CLI on `PATH` | Reports `missing` |
| Any other failure, or no answer in 5 minutes | `uip` itself failed, such as its daily update check | Fails with `uip-failed`, carrying `uip`'s text |

A `missing` result carries `uipMessage`, the reason above.

## A folder the user names

`UIPATH_ACTIVITY_MIGRATOR_DIR` names a folder that holds `UiPath.Upgrade.exe`, with its `Extensions/` folder next to it. The script then leaves `uip` out, checks that the tool starts and reports `source: env`. A folder without the exe is `missing`, with the folder in `dir`. Use it for a tool share, or where `uip` cannot supply the migrator ([Manual placement](#manual-placement)).

`HELM_LOCAL_DIR` is read by `uip`, not by the script: a Helm folder to use instead of the npm package, such as the Studio install's.

## Activity packages offline

Whatever the source of the migrator, `upgrade` restores the project's packages and the newer activity packages it migrates to, from the project's `nuget.config` when there is one, else from the machine's NuGet configuration. Offline, the user or their administrator adds a `nuget.config` next to `project.json` whose only source is a local folder (`<clear />`, then `<add key="offline" value="D:\nuget-offline" />`), holding `.nupkg` files or merged NuGet global packages folders with two sets:

- every package at the exact version `project.json` lists (the Legacy versions, e.g. `UiPath.System.Activities 20.10.4`). The migrator looks each one up before moving it to a Windows-compatible version; an online migration only reads their metadata and never downloads them, so take them from the package cache of a machine where the project builds in Studio, or from the feed;
- the versions the migration moves to: migrate the same projects once online with `NUGET_PACKAGES` set to an empty folder, which then holds them all.

A missing package is `RESTORE-MISSING-PACKAGE` in the SARIF, naming the package and version.

## Script output contract

The last stdout line is one JSON object.

```json
{"status":"ok","source":"uip","command":"uip rpa project migrate","version":"27.0.207-dev"}
{"status":"ok","source":"env","command":"D:\\tools\\ActivityMigrator\\UiPath.Upgrade.exe","version":"26.10.0"}
{"status":"missing","uipMessage":"uip rpa project migrate version: helm-missing: …"}
{"status":"missing","dir":"D:\\tools\\ActivityMigrator"}
```

| Field | Values |
|---|---|
| `status` | `ok`, `missing`, `error` |
| `source` (`ok`) | `uip` (Helm, through `uip`), `env` (the folder in `UIPATH_ACTIVITY_MIGRATOR_DIR`) |
| `command` (`ok`) | What runs the migrator: `uip rpa project migrate` for `uip`, the exe path for `env`. The skill's `<MIGRATOR>` is built from it |
| `uipMessage` (`missing`) | Why `uip` could not supply the migrator: `helm-missing`, an unknown command, Helm's error, or `uip` not found |
| `dir` (`missing`) | The folder `UIPATH_ACTIVITY_MIGRATOR_DIR` names, which holds no `UiPath.Upgrade.exe` |
| `code` (errors) | `not-windows` (from `uip` or the script), `uip-failed`; for `env`: `verify-failed`, `runtime-missing` |
| `message` | Human-readable detail, with the fix when there is one |

Exit codes: `0` ok, `1` error, `3` missing.

## Manual placement

When `uip` cannot supply the migrator and its cause cannot be fixed ([Helm through uip](#helm-through-uip)), the user provides the standalone tool:

1. Download `UiPath.Upgrade.Cli.zip` (URL above, the Automation Cloud download page, or the Customer Portal).
2. Extract it so that `UiPath.Upgrade.exe` and the `Extensions/` folder sit directly inside one folder. It needs no installer and no elevation.
3. Set `UIPATH_ACTIVITY_MIGRATOR_DIR` to that folder in the user environment, or name the folder to the agent.
4. Rerun the acquisition script. Expected: `status: ok`, `source: env`.

When the user names the folder, set the variable on the command, in the syntax of the shell that runs it: bash `UIPATH_ACTIVITY_MIGRATOR_DIR="<FOLDER>" node ...`, PowerShell `$env:UIPATH_ACTIVITY_MIGRATOR_DIR = '<FOLDER>'; node ...`. It lasts for that command only: tell the user to set it in their user environment so later sessions find the tool.

Runtime missing (`runtime-missing`): the tool did not start because the .NET Desktop Runtime its build targets is not installed where .NET's launcher looks. The message names the version and the fix; apply it, then verify by rerunning the script:

```bash
node "<SKILL_DIR>/scripts/ensure-migrator.mjs"
```

## Updating

Through `uip`: update the CLI (`uip update`). It brings the matching Helm, and with it the migrator. A folder the user named: replace its contents with a newer archive.

## Verifying by hand

```bash
<MIGRATOR> version
<MIGRATOR> analyze --help
```

With `source: uip`, `<MIGRATOR>` carries Rule 8's `UIPATH_STUDIO_PID` prefix. The help output lists the active extensions through their flags: `--uia-*` for UI Automation, `--mail-*` / `--config` for Mail, `--gsuite-*` only in preview builds. An extension whose flags are absent is not active in this build.
