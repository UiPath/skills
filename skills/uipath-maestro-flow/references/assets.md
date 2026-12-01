# Orchestrator assets

*Exact signatures: `asset` (function) and `asset` (`FlowBuilder` method) in the
SDK's `dist/api-index.md`.*

An Orchestrator asset (text, integer, boolean, secret, or credential) is
declared once with `.asset(alias, { kind, name?, folderPath? })` and read with
`asset(alias)`, which is `$assets.<alias>`. No step reads an asset into a
variable or an output, and that is what keeps a secret out of the run trace.

```ts
import { asset, flow, http, js } from '@uipath/maestro-builder-sdk';

flow('<id>')
  .asset('apiToken', { kind: 'secret', name: 'GitHub API token', folderPath: 'Shared' })
  .asset('svc', { kind: 'credential', name: 'Service Account' })
  .step('callApi', http({ method: 'GET', url: apiUrl, managed: true,
    headers: { Authorization: js`'Bearer ' + ${asset('apiToken')}` } }))
  .step('callLegacy', http({ method: 'GET', url: legacyUrl, managed: true,
    headers: { Authorization: js`'Basic ' + btoa(${asset('svc', 'username')} + ':' + ${asset('svc', 'password')})` } }))
```

- `kind` is `'string' | 'integer' | 'boolean' | 'secret' | 'credential'`.
  Ask when the request does not say which one.
- `name` is the asset's Orchestrator name, which may contain any character.
  When omitted, it defaults to the alias. The alias must be an identifier
  (`ASSET_ALIAS_INVALID`), and each alias is declared once (`DUP_ASSET`).
  Each Orchestrator asset gets one alias: a second alias on the same `name`
  is refused (`DUP_ASSET_NAME`), so reuse the alias the message names.
- `folderPath` pins the Orchestrator folder. When omitted, the solution fills it
  per environment at deploy, and a debug run uses the job's own folder.
- A credential is read only through a property: `asset(alias, 'username')` or
  `asset(alias, 'password')`.
- `.asset()` writes the `asset_<alias>` and `asset_<alias>_folderPath` binding
  rows and the `bindings_v2.json` entry. Never write those by hand.
- A `$assets.<alias>` with no `.asset()` gets `EXPR_UNDECLARED_ASSET` from
  `check`. Fix it: `validate` passes anyway and the run faults.

## Where `$assets` works

- Only in the inputs of a step that calls a service: `http()` url, headers,
  query and body; `connector(...)` fields; inline agent inputs.
- An inline agent takes only text, integer and boolean assets, because a secret
  would reach the model. An agent tool takes an asset only as a field's whole
  value, never inside a longer text.
- Never in `script()` code, `.branch`/`.switch` conditions, output mappings or
  `updates`, because the engine resolves assets only in activity inputs. Studio
  Web flags these ("Use assets and credentials only in inputs that call a
  service"). `check` does not.

## Secret and credential values stay with the user

You work with an asset's name, kind and folder, never its value. For a
`secret` or `credential` asset, never ask for the value, accept it, or write
it anywhere: not in chat, not as a CLI argument (`uip or assets create`, or a
value set with `uip solution deploy config set`), not in a file. If the user
pastes one, don't use it or repeat it; ask them to create the asset themselves.

## Before you compile, check the asset exists

1. Run `uip or assets list --folder-path "<folder>"` (the job's folder when
   `folderPath` is omitted). It lists names and types, never values.
2. Found: carry on.
3. Missing `secret` or `credential`: stop and ask the user to create it in
   Orchestrator (**Assets → Add asset**) in `<folder>`, with the exact name and
   type. Check again once they say it is done. Headless: list it under Open
   questions as **[REQUIRED]**.
4. Missing `string`, `integer` or `boolean`: confirm the value with the user,
   then `uip or assets create "<name>" "<value>" --type Text|Integer|Bool
   --folder-path "<folder>"`.

## Debug

A debug run reads each asset from its `folderPath`, or from the job's folder
when it is omitted. If the run faults with `Asset '…' not found in the
workflow's folder` although `folderPath` is set, the installed `uip` packs
without the folder lookup: ask the user to update `uip`. Don't copy the asset
into the job's folder to get past it.

## Deploy

A deploy creates the solution's own copy of each asset. Text, integer and
boolean copies carry their values. A secret or credential copy has none,
because Orchestrator never returns those values, so `deploy run` fails
validation with `Value is mandatory for asset type Secret`. Link each one to
the existing asset instead:

```bash
uip solution deploy config get <package> -d config.json
uip solution deploy config link config.json "<name>" --name "<name>" --folder-path "<folder>"
uip solution deploy run -n <deployment> --package-name <package> --package-version <version> \
  --folder-name <folder-name> --config-file config.json
```

Link every `secret` and `credential` asset. Never fill `secretValue` instead.

## Editing a flow that already reads an asset

Decompile does not lift asset rows back into `.asset()`. An asset the canvas
declared comes back as a bare `$assets.<alias>`, which `check` reports as
`EXPR_UNDECLARED_ASSET` (pre-existing), and `merge` warns once per row:
`the round trip drops the binding row for asset/<type> "<asset>" …; merge keeps
the original's row`. The rows are kept, so the run still works.

When an edit touches a step that reads such an asset, declare it in the source;
`merge` refuses an edited step with an undeclared alias
(`✗ [EXPR_UNDECLARED_ASSET] … Nothing written`). Take the declaration from its
rows in `uip maestro flow bindings list <Name>.flow --output json`: the alias is
the `asset_<alias>` id, `name` is the row's `ResourceKey`, and `folderPath` is
the `_folderPath` row's default. `merge` keeps a single pair. In every step you
edit, rewrite each bare `$assets.<alias>` as `${asset('<alias>')}` inside the
`js` template, so the flow reads every asset one way. Leave steps you don't edit
as they are. A new asset in a brownfield edit is a normal `.asset()`
declaration, and `merge` adds its rows.

## Older SDKs

If `asset` is not listed in `dist/api-index.md`, the builder cannot declare an
asset, and `uip maestro flow bindings create` does not accept `asset`. Upgrade
the SDK (see [the CLI loop](CLI-LOOP.md#installing-the-package)). If you can't
upgrade, reference only assets whose `asset_<alias>` row `bindings list`
already shows. For any other asset, ask the user to add it in Studio Web
(**Variables panel → Assets → Add asset**), then decompile again. Headless:
list it under Open questions as **[REQUIRED]**.

## Never

- Read an asset through the Orchestrator connector (List Records or Get on
  Assets), or through `uip or assets get-asset-value`. The value lands in plain
  text in the step output and the run trace.
- Put a secret in the flow source, a `.var()` default, or an input default.

A value a script or condition needs is config, not a secret: make it a flow
input or a `.var()` default. A secret that a call needs belongs in an asset read
by that call's inputs, or in the call's
[connection](http.md#managed-authentication).
