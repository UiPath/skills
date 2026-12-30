# BPMN registry extension types

## Registry extension types

<!-- RULE:bpmn.activity.escape-hatch -->
- Use `.activity(id, 'Type.Name', opts)` for registry extension types without typed methods; prefer typed methods when available.

<!-- RULE:bpmn.activity.discover-type -->
- Find types with `uip maestro bpmn registry search <term> --output json`, then inspect with `registry get <Type.Name> --output json`. Typed methods cover only the committed snapshot; ask the registry before concluding a type cannot be authored.

<!-- RULE:bpmn.activity.discovery-only -->
- **Discovery only:** when the request only asks to discover types or save registry evidence, or says not to author yet, run no `init`, write no `.bpmn.ts`, and read no other reference. Save raw JSON, one file per command, in the directory the request names (`<EVIDENCE_DIR>`), otherwise `registry-evidence/` outside `<Project>` (Studio Web: `/tmp/registry-evidence/`).
  ```bash
  E=<EVIDENCE_DIR>
  mkdir -p "$E"
  uip maestro bpmn registry pull --output json > "$E/pull.json"
  uip maestro bpmn registry list --limit -1 --output json > "$E/list.json"
  uip maestro bpmn registry search '<TERM>' --output json > "$E/search-1.json"
  uip maestro bpmn registry get '<TYPE_NAME>' --output json > "$E/get-1.json"
  ```
  Number the files, and keep search terms and type names out of file names. Run `get` for every needed type, then stop and report found names. Preserve a response with `"Result": "Failure"` exactly and report it; never fabricate JSON.

<!-- RULE:bpmn.activity.two-registries -->
- `uip maestro bpmn registry` serves `uipath:*` extension types; `uip maestro registry` serves Integration Service operations. A connector key passed to the first correctly yields `Extension type not found`; caches are separate. See [`connectors.md`](connectors.md).

<!-- RULE:bpmn.activity.registry-freshness -->
- Registry search/get use a non-self-refreshing cache. Run `uip maestro bpmn registry pull --force` before checking newer or apparently missing types.

<!-- RULE:bpmn.activity.inline-spec -->
- If `registry get` says `Extension type not found`, emit with `.activity(id, 'Type.Name', { spec, context, inputs })`, where `spec` is a `RegistryTypeSpec` containing the BPMN element, the tag (`uipath:activity` or `uipath:event`), typed/default context fields, `inputPattern`, and output row; it is used as is, in place of the table and the lock. `decompile` writes a spec for an imported unknown node holding only the element and payload tag, with every `contextRows`/`inputRows`/`outputRows` row beside it; leave it as written. Editing a row's value is fine; the row is written exactly as it reads. That spec does not say which fields the type needs, so a new node of that type needs the full spec.

<!-- RULE:bpmn.activity.offsnapshot-resolve -->
- You need not transcribe the shape by hand: a type the SDK's own table does not hold is read from the registry lock. When neither the table, the lock, nor a `spec` holds it, `check` and `compile` stop with `run registry prepare <Type.Name> to fetch it from the BPMN registry`; run exactly that (`uip maestro registry prepare <Type.Name>`, a live call that asks `uip maestro bpmn registry get`) from the directory that holds `.flow-sdk/`, then `check` again. The entry then lives in `.flow-sdk/registry/`, so the project keeps compiling offline.
