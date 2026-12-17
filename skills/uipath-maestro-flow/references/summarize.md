# Summarize

*Exact signatures, fields, and defaults: `summarize()`.*

Reads an attachment and produces a summary given a prompt.

Signature: `summarize({ attachment, prompt, returnCitations? })`

```ts
.step('digest',
  summarize({
    attachment: out('previousNode', 'document'),
    prompt: 'Summarize decisions and owners.',
    returnCitations: true
  }))
```

## At a glance

Summarize reads a document; Batch transform ([batch-transform.md](batch-transform.md)) enriches a CSV into a new file.

```ts
.step('digest', summarize({ attachment: out('start', 'document'),
  prompt: 'Summarize the decisions and owners.',
  returnCitations: true }))
```

Request citations only when the scenario needs them.

## Summarize 2.0

Summarize 2.0 is the same node type at version 2.0. It runs on a Summarization processor instead of DeepRAG, cites the document lines behind each claim, and can answer in Markdown, HTML, plain text, or JSON. Use it when the user asks for Summarize 2.0, for a JSON summary with a schema, or for per-line citations, or when the flow already has a 2.0 node (decompile prints `{ version: "2.0" }` on it). Otherwise keep the unpinned `summarize()`, which writes 1.1: Studio Web offers 2.0 only behind a feature flag.

Pin the version in the step's options. 2.0 takes `fileRef`, not `attachment`, and has no `returnCitations`:

```ts
.step('contractSummary',
  summarize({
    fileRef: input('contract'),
    prompt: 'Summarize the parties, term, and termination rights for a lawyer.',
    outputFormat: 'Json',
    outputSchema: { type: 'object', properties: { parties: { type: 'string' }, term: { type: 'string' } } },
    maxCitationsPerClaim: 3,
  }),
  { version: '2.0', label: 'Contract summary' })
```

| Input | Default | Notes |
| --- | --- | --- |
| `fileRef` | (required) | The PDF: a `file` flow input or an upstream attachment. |
| `prompt` | (required) | What to cover, who reads it, and how long it should be. |
| `outputFormat` | `'Markdown'` | `'Markdown'`, `'Html'`, `'Text'`, or `'Json'`. |
| `outputSchema` | none | JSON Schema for the answer; only with `'Json'`, otherwise the processor never receives it. |
| `maxCitationsPerClaim` | `5` | Document lines cited per claim; `0` turns citations off. |
| `modelConfig` | `{ layout_engine: 'uipath' }` | Written as given: `{}` runs with no layout engine. |

- Read the summary at `out('<step>', 'result.output')` and the citations at `out('<step>', 'result.attribution')`. 1.x's `content.Text` and `content.Citations` do not exist on 2.0.
- 2.0 leaves on `success` and supports `.onError()`.
- Never hand-write `processorKey` or `processorName` on a new step: compile mints them. Keep any that decompile prints; removing one makes compile mint a new processor next to the old one.
- Compile and merge mint the key, the same on every recompile; inside a solution they also write the processor's file (`resources/solution_folder/idpProcessor/summarization/<Name>.json`) and its `bindings_v2.json` row. When compile runs outside a solution, `uip solution pack` writes them once the project is in one, and it regenerates them from the node on every pack.
- A 2.0 node that `validate` reports at `inputs.processorKey` is repaired by decompile, then merge, with no edit.
- Mixing 1.x and 2.0 inputs on one step stops compile with `SUMMARIZE_VERSION_INPUT`. To move a 1.x step to 2.0, rename `attachment` to `fileRef`, drop `returnCitations`, pin `{ version: '2.0' }`, and update every read of its output.
- `check` also reports `SUMMARIZE_NO_FILE`, `SUMMARIZE_OUTPUT_FORMAT`, `SUMMARIZE_CITATIONS`, and the warning `SUMMARIZE_SCHEMA_FORMAT`.
- To evaluate a 2.0 node on documents and checklists, read [evaluate.md](evaluate.md#a-summarize-20-nodes-eval-set).

## General

- Error **460005** can be transient; retry it once before classifying the failure
