# SDK setup

**Short version:** first check `command -v solution-sdk`. A path means it is installed: use it, and skip the install below. Only when it prints nothing: `@uipath/maestro-solution-sdk` is **not published yet**, so preview users build it from the UiPath/builder-sdk repository and install the tarball globally. That gives the `solution-sdk` command. It also needs Node 22.18 (or 23.6) or newer and a `uip` CLI whose solution tool runs.

## Check what is installed

```bash
command -v solution-sdk    # its path when installed, nothing when not (its own command, not a subcommand of the CLI)
solution-sdk --help        # the verbs
node --version             # 22.18+ or 23.6+ (older 22.x: NODE_OPTIONS=--experimental-strip-types)
uip --version              # apply was verified on @uipath/cli 1.207.0
uip login status --output json
```

When `command -v solution-sdk` prints nothing and the task is to create a solution or change its members or resources, a step a project skill hands off included, stop and tell the user how to install it (below). Do not do the step with `uip solution init` / `projects add` / `resources add` instead: on the SDK route the solution file is the only way in ([SDK route § Tool Check](sdk-route.md#tool-check)). Packing, publishing, deploying and uploading need only `uip`.

## Install for preview users

The package lives at `typescript/solution-sdk/` in UiPath/builder-sdk (internal). Until it is merged and published, build it from the branch the preview names (ask the person who shared the preview), then install the tarball:

```bash
git clone https://github.com/UiPath/builder-sdk.git
cd builder-sdk && git checkout <preview-branch>
cd typescript/solution-sdk
npm install
npm pack                                   # prepack builds dist/; writes uipath-maestro-solution-sdk-0.0.0-local.tgz
npm install -g ./uipath-maestro-solution-sdk-0.0.0-local.tgz
solution-sdk --help
```

- The version is `0.0.0-local` on purpose: the package is `private` until its release.
- Nothing else goes beside your solution. A solution file imports `@uipath/maestro-solution-sdk`, and the installed `solution-sdk` resolves that import to itself, wherever the file sits.
- To update, rebuild the tarball from the newer branch and install it again.

## What each verb needs

| Verb | Needs a login | Needs `uip` |
|---|---|---|
| `check`, `compile`, `decompile` | No | For the member fan-out only (`uip maestro flow\|case\|bpmn check/compile/decompile`). `--no-members` needs none |
| `apply --no-refresh` | No, unless the file has a `remote.*` row | Yes: it runs `uip solution …` |
| `apply`, `build` | Yes (refresh) | Yes |
| `validate` | No | Yes (member validators, `uip solution pack --dry-run`) |
| `prepare` | Yes | Yes (`uip maestro registry prepare`) |
| `deploy-config` | Yes, unless `--from <file>` | Yes (`uip solution deploy config get`) |

- **Member commands need the builder SDK installed globally.** `uip maestro flow|case|bpmn check`, `compile` and `decompile` run `@uipath/maestro-builder-sdk`, which the maestro tool does not bundle. Without it every member answers `ConfigError` and the member is `failed`.
- **A `uip` off its version line fails.** When the installed solution tool does not match the CLI, `apply` prints the CLI's own error and adds the version it was verified on (`@uipath/cli` 1.207.0). It does not retry. Update `uip`, or install a matching CLI, and run it again.
- Every verb takes `--json` (one line of JSON on stdout). Exit codes: `0` worked, `1` failed, `2` usage error.
