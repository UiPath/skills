# Orchestrator assets

*Exact signatures: `asset` (`BpmnBuilder` method) and `assetRef` (function) in
the SDK's `dist/api-index.md`.*

An Orchestrator asset (text, integer, boolean, secret, or credential) is
declared once with `.asset(alias, { kind, name?, folderPath? })` and read in an
activity's inputs with `` `=${assetRef(alias)}` ``. The asset's value never
enters the `.bpmn`.

```ts
import { bpmn, assetRef } from '@uipath/maestro-builder-sdk/bpmn';

bpmn('<id>')
  .asset('apiKey', { kind: 'secret', name: 'Billing API Key', folderPath: 'Shared' })
  .asset('svc', { kind: 'credential', name: 'Service Account' })
  .binding('syncName', { name: 'name', value: 'Sync', resource: 'process',
    propertyAttribute: 'name', resourceKey: 'Shared.Sync', resourceSubType: 'Process' })
  .binding('syncFolder', { name: 'folderPath', value: 'Shared', resource: 'process',
    propertyAttribute: 'folderPath', resourceKey: 'Shared.Sync', resourceSubType: 'Process' })
  .startEvent('start')
  .startProcess('sync', {
    process: '=bindings.syncName', folder: '=bindings.syncFolder',
    input: {
      token: `=${assetRef('apiKey')}`,
      user: `=${assetRef('svc', 'username')}`,
      password: `=${assetRef('svc', 'password')}`,
    },
  })
```

- `kind` is `'string' | 'integer' | 'boolean' | 'secret' | 'credential'`.
  Ask when the request does not say which one.
- `name` is the asset's Orchestrator name. When omitted, it defaults to the
  alias. The alias must be an identifier (`ASSET_ALIAS_INVALID`), and each
  alias is declared once (`DUP_ASSET`). Each Orchestrator asset gets one alias:
  a second alias on the same `name` is refused (`DUP_ASSET_NAME`), so reuse the
  alias the message names.
- `folderPath` pins the Orchestrator folder. When omitted, the solution fills it
  per environment at deploy.
- A credential is read only through a property: `assetRef(alias, 'username')`
  or `assetRef(alias, 'password')`.
- `assetRef()` returns the expression without the leading `=`. Write the whole
  input as `` `=${assetRef(alias)}` ``; don't add code around it. `check`
  reports an incomplete read, or one followed by more code, as
  `EXPR_BARE_PREFIX`.
- `.asset()` writes the `asset_<alias>` and `asset_<alias>_folderPath` binding
  rows and a `reference` variable `<alias>`, which the canvas shows as
  `vars.<alias>`. Never write those by hand.

## Where `assetRef` works

Only in an activity's inputs (`input`, connector fields, HTTP inputs). Never
in a `choose` condition, a script task, a `set` / `updates` assignment, or an
output mapping: `uip maestro bpmn validate` refuses those with
`ORCHESTRATOR_REFERENCE_UNSUPPORTED_EXPRESSION`. `check` does not.

## Secret and credential values stay with the user

You work with an asset's name, kind and folder, never its value. For a
`secret` or `credential` asset, never ask for the value, accept it, or write
it anywhere: not in chat, not as a CLI argument (`uip or assets create`, or a
value set with `uip solution deploy config set`), not in a file. If the user
pastes one, don't use it or repeat it; ask them to create the asset themselves.

## Before you compile, check the asset exists

1. Run `uip or assets list --folder-path '<folder>'` (the job's folder when
   `folderPath` is omitted). It lists names and types, never values.
2. Found: carry on.
3. Missing `secret` or `credential`: stop and ask the user to create it in
   Orchestrator (**Assets → Add asset**) in `<folder>`, with the exact name and
   type. Check again once they say it is done. Headless: list it under Open
   questions as **[REQUIRED]**.
4. Missing `string`, `integer` or `boolean`: confirm the value with the user,
   then `uip or assets create '<name>' '<value>' --type Text|Integer|Bool
   --folder-path '<folder>'`.

## Deploy

A deploy creates the solution's own copy of each asset. A secret or credential
copy has no value, because Orchestrator never returns one, so `deploy run`
fails validation with `Value is mandatory for asset type Secret`. Link each one
to the existing asset instead:

```bash
uip solution deploy config get <package> -d config.json
uip solution deploy config link config.json '<name>' --name '<name>' --folder-path '<folder>'
```

Link every `secret` and `credential` asset. Never fill `secretValue` instead.

## Editing a process that already reads an asset

`bpmn decompile` gives back `.asset(...)` and `assetRef(...)` when the binding
pair and the reference variable are exactly what `.asset()` writes, including
reads nested inside an input. Anything else stays as decompiled: the
`reference` variable, the binding rows and the raw `runtime.assets[…]`
expression. Leave those as they are; don't rewrite them into `.asset()` by
hand. A new asset in a brownfield edit is a normal `.asset()` declaration.

## Older SDKs

If `assetRef` is not listed in `dist/api-index.md`, the builder cannot declare
an asset. Upgrade the SDK copy `uip` uses (workspace copy, else global). If you can't, ask the user to add the asset in
Studio Web's data manager, then decompile again. Headless: list it
under Open questions as **[REQUIRED]**.

## Never

- Read an asset through the Orchestrator connector or
  `uip or assets get-asset-value`. The value lands in plain text in the
  activity output and the run trace.
- Put a secret in the process source, a `.var()` default, or an input default.
