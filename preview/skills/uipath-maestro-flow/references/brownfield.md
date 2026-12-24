# True-brownfield decompile, edit, and merge

Use this for an existing `.flow` unless the task supplied its `.flow.ts`; an earlier-turn `.flow.ts` is not supplied, because the canvas may have changed the `.flow` since.

Never hand-transcribe the graph.
Decompile to builder source, edit that source, and merge only its delta into the original.
`merge` keeps every untouched unit of the original byte for byte, so an unedited merge is the identity and a designer-saved flow loses nothing it does not state.

An edit that adds a [pattern](author.md#patterns) (review gate, triage, batch loop, chat or voice front door, or panel of agents) reads its guide first and inserts only what the flow lacks, per "Adapting it"; inserting a pattern is still a narrow edit through this loop.
A pattern the canvas inserted arrives unfinished; finishing it means: replace each `core.logic.mock` labelled "(replace with ...)" with the real node, rewrite every `PLACEHOLDER -` prompt for the request, and do the setup sticky note's tasks.
Put builder-impossible items (for example attaching a tool to a voice agent) under Open questions.
Preserve every other inserted step, port, and name.

## The safe project loop

Run it from the project folder `<Solution>/<Name>/`, the source in `.flow-sdk/`.
`decompile` stamps the source's first line with the artifact, its hash, and the SDK version.
`merge` reads the stamp, checks that the artifact is still the one the source came from, and writes the merged flow over it.
It writes no compiled working artifact, so the project keeps exactly one `.flow` file.

```bash
uip maestro flow decompile <Name>.flow -o .flow-sdk/<Name>.flow.ts
# Edit .flow-sdk/<Name>.flow.ts narrowly: keep every step name and the first line (the stamp).
# Check against the original until no (edited) error is left; the stamp names the original:
uip maestro flow check .flow-sdk/<Name>.flow.ts
uip maestro flow merge .flow-sdk/<Name>.flow.ts --original <Name>.flow
uip maestro flow validate <Name>.flow --output json
```

- Only `merge` writes the `.flow`.
  Never write, patch, or copy a change into it by hand, and never `compile -o` onto it ([below](#compile-never-overwrites-what-the-designer-changed)).
- A refused merge writes nothing, so there is nothing to restore.
- `merge --dry-run` reports what it would write and changes nothing; the result lists each unit as `added`, `changed`, or `removed`.
- After a merge the source is restamped for the merged `.flow`, so the same command merges the next edit.
  If `validate` fails, fix the source, `check`, and `merge` again.
- To drop an edit, revert it in the source and merge again.
  The result is equivalent to the original; for a byte-exact undo of a project under version control, `git checkout -- <Name>.flow`.
- `merge` may print `flow-merge: warning: ...` lines for a change you did not author or for what the added unit lacks.
  Read each: a node or edge added, dropped or rewired, a switch case or human outcome renamed, a binding row added.
  A warning that the added node "has no layout entry" is the [placement rule](#placing-an-added-step).
- The first `check` of a source stamped from the scaffold stub, before its first compile, can report a false `HANDLE_NOT_IN_CURRENT_MANIFEST` error on an action step's edge to its End: the stub does not hold the step's definition yet.
  Compile once, then check again (the check is then against your own output).
  For a `.flow` that already holds the step types you use, the first check is reliable.

### The stamp, and when merge refuses

The first line is `// @decompiled-from <artifact> sha256:<hash> sdk=<version> opts=...`.
`merge` compares the artifact with the hash.

- `MERGE_ORIGINAL_CHANGED`: the `.flow` changed after decompile (a canvas save, another merge); merging would revert that change, so nothing was written.
  Decompile again and redo the edit; never alter the first line.
- `SOURCE_HAS_EDITS`: `decompile` refuses to overwrite a source that holds edits since its last stamp.
  Merge them first, or move the source aside; `--force` overwrites it and loses them.
- `MERGE_SOURCE_NOT_STAMPED` and `MERGE_SOURCE_STAMP_UNREADABLE`: the source has no usable first line.
  For a supplied source, name the artifact with `--original` ([below](#a-supplied-source)); after an edited first line, decompile again.
- `MERGE_STAMP_HASH_UNCHECKED` (warning): the source carries the older package's stamp, whose hash this package cannot check.
  The merge goes on with the artifact it found, and restamps the source in the new form.
- `MERGE_ROUND_TRIP_DIFFERS`: an internal error (the unedited round trip of the original did not give the original); nothing is written; report it.
- `MERGE_CANNOT_DELETE` (warning): a file the edit orphaned could not be deleted; delete each path the result lists.

### Compile never overwrites what the designer changed

`compile -o` writes a new artifact.
It overwrites a file only when it is absent, a scaffold stub, or the SDK's own last output (`.flow-sdk/compiled.json` records what the last compile wrote).
Onto a file changed since, by the designer or by hand, it refuses:

- `OUTPUT_IS_ORIGINAL`: `-o` names the artifact the source was decompiled from.
  Run the `merge` it prints.
- `OUTPUT_EXISTS`: `-o` names another existing file.

Both name `--force`, which replaces the file with exactly what the source says and drops everything the source does not state (`OUTPUT_ORIGINAL_REPLACED` warns).
Never pass `--force` to get past a refusal on a file you did not write; merge instead.

## A supplied source

When the task supplied `.flow-sdk/<Name>.flow.ts`, do not decompile: it would overwrite that source.
A supplied source has no stamp; name the artifact:

```bash
# Edit .flow-sdk/<Name>.flow.ts narrowly; preserve existing step names.
uip maestro flow check .flow-sdk/<Name>.flow.ts --original <Name>.flow
uip maestro flow merge .flow-sdk/<Name>.flow.ts --original <Name>.flow
uip maestro flow validate <Name>.flow --output json
```

`merge` derives what it needs from the original and the source; there is no baseline file to compile.
`--baseline <file>` and `--strict` on `merge` have no effect; leave them out.
`check --baseline <original>` is the same as `--original <original>`.

## Check only what you changed

`compile` does not run `check`: it writes any flow it can serialize.
So run `check` after each edit, before the merge, and treat its errors as the gate.
With the stamp (or `--original`), each finding carries an origin, `edited` or `pre-existing`:

```text
error [UNKNOWN_REF] report: Reference to undeclared step "lookup" ... (edited)
warning [SCHEMA_VERSION_NOT_LATEST] The flow is at schema version 1.9, and the latest is 1.10. Migrate it. (pre-existing)
check: 1 error, 1 warning (1 pre-existing)
```

- **`(edited)`**: fix it, including an untouched node broken by the edit (a step that reads a step you deleted).
  Exit code is 1 only while an error is left.
- **`(pre-existing)`**: leave it unless requested.
  In `--json` the field is `origin`; each finding has a `fix` where the next command is known.
- `SCHEMA_VERSION_NOT_LATEST` is a warning; use `uip maestro flow migrate` only when the request asks to change versions.
- `check` judges a node's inputs against its definition (`NODE_INPUT_INVALID` at `inputs.<member>`).
  A node you did not touch and the SDK cannot rewrite is kept as saved by the merge.

### Trigger and wait filters

Before editing a connector trigger or wait you did not author, follow [event-trigger.md](event-trigger.md#editing-an-unauthored-trigger-or-wait).

## Placing an added step

`merge` does not place a step the edit adds.
It warns `the node "<step>" was added with no placement, so it has no layout entry`.
Give each added step an entry in the source's `.layout()`, on a free spot of the canvas grid ([operate.md](operate.md#lay-out-from-source-instead-layout-at-dim)), and merge again:

```ts
import { at, dim } from '@uipath/maestro-builder-sdk';
// ...
  .layout({ nodes: { pause: at(832, 144, dim(96, 96)) } })
```

- A `.layout()` entry for an existing node moves or resizes it in the merge (`changed layoutEntry:layout/nodes/<id>`); a node with no entry keeps the original's geometry.
- An entry that names no node is dropped with `LAYOUT_UNKNOWN_KEY`; remove the entry of a step the edit removes.
- Decompile prints no `.layout()`: the merge keeps the original's layout, and only the entries you write change it.
- Do not run `uip maestro flow format` on a merged file; it re-lays out every node and discards the canvas author's positions.

## Edit inline agents in the flow source

Edit the agent's prompt, model, or settings in `.flow.ts`, then `check` and `merge`.
An inline agent keeps its prompts, model, and settings on the node: no `agent.json` is written, and a flow whose agent keeps its prompts in a sidecar is declined at decompile.
The exception is a voice agent: `compile` and `merge` write `<source>/agent.json` and a `resource.json` for each attached context node, because the product requires them.
Never copy a compiled `<source>/` folder into the project by hand.

To add an instruction to a prompt, write it as a new line.
Keep every existing line exactly as it is: add no words to it, and do not re-wrap it.

## Swapping a connection

A swap edits only the step's `connection:` and `folder:`:

1. `uip is connections list <CONNECTOR_KEY> --all-folders --output json`: take the requested connection's `Name` and its folder's name ([registry-loop.md](registry-loop.md#finding-the-real-names)).
2. Decompile, set that step's `connection:` and `folder:` to the names, then `check`.
   It prints the `registry prepare <key> --connection <name> --folder <name>` for the new row; run it, then `check`, `merge`, and `validate`.
   A merge that names the connection adds no duplicate binding rows.
3. An input holding an id looked up through the old connection (a Slack channel, a Jira issue type) may not exist behind the new one.
   The decompiled source holds only the old id: replace it with `lookup(...).by(...)` of the display name, and run the `--resolve` command `check` prints ([connector-params.md](connector-params.md#resolving-connection-scoped-reference-values)).

No other step: do not read solution resource files or compile a scratch copy.

## What decompile reconstructs

Decompile reconstructs branches, switches, loops, parallels, error and ref paths, and subflows, keeping node ids.
Every node family the SDK can author uses its factory, including human tasks, agents and their resources, published resources, queue items, AI patterns, document, conversational and voice nodes, and connector trigger and wait steps; a designer-saved connector trigger or wait decompiles to a typed call.
A connector node saved by the designer keeps its ids; decompile does not print connection or folder names, because the file holds ids and no tenant names.
Leave the ids as printed, or replace them with names and run the `prepare` that `check` prints.

- A node the SDK cannot lift round-trips as `rawNode({ nodeType, version, manifest, inputs })`.
  Preserve it unless the request says otherwise, and edit `inputs`, not the hoisted manifest.
  `mock()` means the flow really contains `core.logic.mock`, except one case: a node whose definition is missing from the file lowers to `mock() /* TODO: unsupported node type ... */`; leave it untouched and merge restores the original.
- A designer member the source cannot state (a node's unique id, an empty sub-label, a description or icon that drifted from the definition) is kept by the merge and never printed.
- A step id is its name; duplicates and ids that collide are refused at `check`/`compile`: give the new step a name of its own.
  Route another path to an existing step with `.stepToRef('<name>')`.
- Retry and time limit on a step are the step options `retry: { maxCount, initialDelay, backoffType }` and `timeLimit: '<ISO 8601 duration>'` (with `.stepToList('timeout', ...)` for the timeout path), offered where the definition allows them.
  Not built: retry or a time limit on a loop; a node that holds the members `maxDuration` or `exponentialBase` is kept whole.
- `.schemaVersion("<version>")` preserves the file's version.
  Leave it; use `uip maestro flow migrate` to change versions.
- A split (`$ref`) artifact is decompiled from its main file; sidecars outside the project are refused (`ARTIFACT_REF_OUTSIDE_PROJECT`).
  `compile` always writes one file.
- Flows with draft nodes (a connector with no connection, an empty required input, a generic operation with no object): leave drafts unless the request says to finish them.
  `check` reports what a draft lacks as a finding with its `fix`.

## A path without an End stays open

Designer-built flows may end at a step without an End.
`decompile` emits `.openTails()` near the top of the root and every subflow chain; leave it, because it preserves open paths and removing it adds End nodes.
Adding after an open tail makes the new step the open tail.
To return outputs, end with `.return({ ... })`; an open path maps no outputs.
Human-task exits always receive an End.
Name added Ends uniquely: `.return({ ... }, { name: 'endSummary' })`.
`name: 'end'` collides with an unnamed existing End, which becomes `end2` without warning.

## Scripts come back as functions

`decompile` prints script steps as named TypeScript functions after the flow and passes them by name.
Edit the function body; its braces contain exactly the node script, so an untouched script recompiles byte for byte.
A script that reads `$metadata` gets `$metadata: FlowMetadata`.
Apply [script.md](script.md#writing-the-script-as-a-function): the function may read only what the script runtime has.
To print every script as a string, run `uip maestro flow decompile <file> -o <file>.flow.ts --scripts string`.

## Standalone source

`decompile --standalone` carries the definitions inline, so the source compiles with no original.
Use it only to hand a source to someone who has no `.flow`; for an edit, the stamped source and `merge` are the loop.
