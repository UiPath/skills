# Orchestrator assets

Not built in this preview: the builder has no `.asset(...)` method and no `assetRef(...)`.
`check` refuses `.asset` ("is not a method of the BPMN builder"), and `import { assetRef } from '@uipath/maestro-builder-sdk/bpmn'` fails ("does not provide an export named 'assetRef'").
Do not write either, and do not hand-write the binding rows, the reference variable, or a `runtime.assets[…]` expression to imitate them.

## What to do instead

- A process that needs an Orchestrator asset (text, integer, boolean, secret, credential) cannot declare it from source here.
  Build the rest of the process, leave the step that would read the asset with a placeholder the user can see (a `.task()` named for the value it needs, such as `'Read API key (asset Billing API Key, not declared)'`), and tell the user to add the asset read in Studio Web's data manager and then decompile the project again so the source carries what the canvas wrote.
  Headless: list it under Open questions as **[REQUIRED]**.
- A process that already reads an asset keeps working through the loop: `decompile` returns the binding pair, the reference variable and the raw `runtime.assets[…]` expression as it found them, and `merge` writes them back unchanged.
  Leave those as they are.

## Secret and credential values stay with the user

You work with an asset's name, kind and folder, never its value.
For a `secret` or `credential` asset, never ask for the value, accept it, or write it anywhere: not in chat, not as a CLI argument (`uip or assets create`, or a value set with `uip solution deploy config set`), not in a file.
If the user pastes one, don't use it or repeat it; ask them to create the asset themselves.

## Before a process reads an asset, check it exists

1. Run `uip or assets list --folder-path "<folder>"`.
   It lists names and types, never values.
2. Found: carry on.
3. Missing `secret` or `credential`: stop and ask the user to create it in Orchestrator (**Assets → Add asset**) in `<folder>`, with the exact name and type.
   Check again once they say it is done.
   Headless: list it under Open questions as **[REQUIRED]**.
4. Missing `string`, `integer` or `boolean`: confirm the value with the user, then `uip or assets create "<name>" "<value>" --type Text|Integer|Bool --folder-path "<folder>"`.

## Deploy

A deploy creates the solution's own copy of each asset.
A secret or credential copy has no value, because Orchestrator never returns one, so `deploy run` fails validation with `Value is mandatory for asset type Secret`.
Link each one to the existing asset instead:

```bash
uip solution deploy config get <package> -d config.json
uip solution deploy config link config.json "<name>" --name "<name>" --folder-path "<folder>"
```

Link every `secret` and `credential` asset.
Never fill `secretValue` instead.

## Never

- Read an asset through the Orchestrator connector or `uip or assets get-asset-value`.
  The value lands in plain text in the activity output and the run trace.
- Put a secret in the process source, a `.var()` default, or an input default.
