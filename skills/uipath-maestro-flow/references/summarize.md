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

### As an agent's tool

Agent Builder has no built-in tool for Summarize 2.0; its Deep RAG tool runs the older engine. To give an agent 2.0, put the node in a Flow and add that Flow to the agent as a tool. Both can live in one solution.

```ts
import { flow, types, summarize, input, out, js } from '@uipath/maestro-builder-sdk';

export default flow('SummarizeDocument') // keep the scaffold's id
  .input({ document: types.file })
  .output({ summary: types.string, citations: types.string, error: types.string })
  .step('summarizeDocument', summarize({
    fileRef: input('document'),
    prompt: 'Summarize this document for an accounts payable clerk. Cover the issuer, document number and date, line items, and total due.',
  }), { version: '2.0', label: 'Summarize document' })
  .onError((h) => h.return({ summary: '', citations: '', error: js`${h.err('message')} + ': ' + ${h.err('detail')}` }))
  .return({
    summary: out('summarizeDocument', 'result.output'),
    citations: js`JSON.stringify(${out('summarizeDocument', 'result.attribution')})`,
    error: '',
  }).build();
```

1. **Keep the `.onError()`.** Without it, one unreadable PDF leaves the agent waiting with no error ([error-handling.md](error-handling.md#a-flow-an-agent-calls-as-a-tool)).
2. **Write the whole prompt in the node.** It is saved with the processor, so an input or expression in it is not filled in at run time. When the agent needs different kinds of summary, build one Flow per kind, or one prompt that covers them all. When the agent answers questions, the question cannot reach the node either: write a prompt that covers every detail users may ask about, and have the agent say when the summary does not contain the answer.
3. **Return the citations.** The agent sees only the Flow's outputs. `citations` is a JSON object keyed by the `n` in each `[n]` marker of `summary`: `{ "1": { "sources": [{ "pageNumber": 1, "references": [{ "box": [32.5, 49.8, 49.6, 10.4] }] }] } }`. It has no quoted text.
4. **Accept one warning.** `validate` reports `EXPRESSION_TYPE_MISMATCH` on `summary` (`string | Record<string, any>`), because the node can also return JSON. With any format but `'Json'` it is a string.
5. **Add the Flow to the agent.** This step belongs to the `uipath-agents` skill. If you cannot move to it yourself, give the user the Flow's name, inputs, and outputs, and ask them to switch. The agent needs a `type: "flow"` tool, and a file input on the agent to pass as `document`. In the agent's system prompt, say when to call the tool, to keep the citation markers, and to report `error` when it is not empty.
6. **Test through the agent, deployed,** with a good PDF and a broken one (a text file renamed to `.pdf`). Both agent jobs must finish, and the second must give the reason. Expect one to two minutes for a one-page document.

Agent Builder shows Flows in its tool picker only on tenants where the Flow tool is enabled.

To replace a Deep RAG tool, first check what the agent would lose. Do this only when the user asks: the Deep RAG tool still works.

- **Text files:** Deep RAG reads PDF and TXT; Summarize 2.0 reads PDF only.
- **A new question on each call:** a Deep RAG tool whose `query.variant` is not `static` gets its prompt from the agent at run time. The node's prompt is fixed, so there is none to move: write one, as in step 2.

If either applies, tell the user and keep Deep RAG unless they accept the change. Several documents are not a difference: both tools read one document per call. Then move or write the prompt, point the agent's prompt at the new tool, test it, and remove the old one.

## General

- Error **460005** can be transient; retry it once before classifying the failure
