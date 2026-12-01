# Orchestrator assets

An Orchestrator asset (text, integer, boolean, secret, or credential) is read as
`$assets.<alias>` inside a `js`/`tmpl` expression. No step reads an asset into a
variable or an output, and that is what keeps a secret out of the run trace.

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
- A credential asset is read only through a property:
  `$assets.<alias>.username` / `$assets.<alias>.password`.

```ts
.step('callApi', http({ method: 'GET', url: apiUrl, managed: true,
  headers: { Authorization: js`'Bearer ' + $assets.apiToken` } }))
```

Write the reference with ``js`…` ``. A plain `"=js:… $assets.x"` string gets
`LITERAL_LOOKS_LIKE_EXPR`.

## Declaring an asset (Studio Web only, for now)

`$assets.<alias>` resolves through two binding rows in the `.flow`:
`asset_<alias>` (the asset name) and `asset_<alias>_folderPath` (its folder).
The builder cannot emit these rows yet, and `uip maestro flow bindings create`
does not accept `asset`. `check`, `compile` and `validate` all pass for an
undeclared alias; the run faults.

Before you reference `$assets.<alias>`:

1. Run `uip maestro flow bindings list <Name>.flow --output json` and look for
   `"Id": "asset_<alias>"`.
2. If it is there, edit through [the brownfield loop](brownfield.md). `merge`
   prints `the round trip drops the binding row for asset/<type> "<asset>" …;
   merge keeps the original's row` once per row. This is expected: the rows
   are kept.
3. If it is missing, do not reference it. Ask the user to open the flow in
   Studio Web and choose **Variables panel → Assets → Add asset**. The alias
   shown there is the name after `$assets.`. Then decompile again and continue.
   Headless: list it under Open questions as **[REQUIRED]**.

Never write the binding rows into the `.flow` by hand.

## Never

- Read an asset through the Orchestrator connector (List Records or Get on
  Assets), or through `uip or assets get-asset-value`. The value lands in plain
  text in the step output and the run trace.
- Put a secret in the flow source, a `.var()` default, or an input default.

A value a script or condition needs is config, not a secret: make it a flow
input or a `.var()` default. A secret that a call needs belongs in an asset read
by that call's inputs, or in the call's
[connection](http.md#managed-authentication).
