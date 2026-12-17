# Context Grounding Patterns — When to Use What

Shared decision logic for picking the right context-grounding mode and surface.

## BatchTransform vs DeepRAG — Pick by File Type

| Input file | Mode |
|---|---|
| `.csv` | **BatchTransform** |
| `.pdf` / `.txt` | **DeepRAG** |

Hard rule: BatchTransform accepts CSV only; DeepRAG accepts PDF or TXT only. No subjective tiebreaker.

## The Three Modes

| Mode | Input | What it does | Best for |
|---|---|---|---|
| **BatchTransform (BT)** | CSV | Iterate every row of the CSV (CSV is the datasource — hosted in a context-grounding index purely so the runtime can iterate), apply the same prompt to each row, optionally augment with a per-row web search, write augmented rows (original columns + new LLM-filled columns) to an Orchestrator bucket attachment. | Bulk extraction, per-row classification, address-match validation, vendor enrichment, sales-order triage. One row in, one row out. |
| **DeepRAG** | PDF / TXT | Iterative research-and-synthesis pass over an ephemeral index built from runtime attachments. Returns a single grounded narrative with citations (optional bounding-box anchors). Handles large files and produces longer / denser output than `analyze-attachments`. | Summarize / research / synthesize across one or more runtime documents — especially when the file is large or the answer needs citations. One question, one answer. Prefer over `analyze-attachments` (lower page limits, one-shot synthesis). |
| **Index search** (semantic / structured) | Pre-built index | Query a stable, pre-built context-grounding index. Returns ranked snippets. | Stable knowledge bases (policies, manuals, FAQs) — corpus does not change per run. |

## Decision Matrix

Route by file type first, signal second:

| File type | User signal | Mode | Where to go |
|---|---|---|---|
| `.csv` | "add columns" / "classify every row" / "enrich vendor addresses" / "MCC categorization" / "1000 rows of structured output" | **BatchTransform** | Coded: [coded/capabilities/batch-transform/planning.md](coded/capabilities/batch-transform/planning.md). Low-code: [lowcode/capabilities/built-in-tools/batch-transform/planning.md](lowcode/capabilities/built-in-tools/batch-transform/planning.md). |
| `.pdf` / `.txt` | "summarize" / "research across these docs" / "one narrative answer" | **DeepRAG** | Coded: [coded/capabilities/deeprag/planning.md](coded/capabilities/deeprag/planning.md). Low-code: [lowcode/capabilities/built-in-tools/deeprag/planning.md](lowcode/capabilities/built-in-tools/deeprag/planning.md). |
| pre-built index, no file upload | "search the policy KB" / "look up X in our docs" | **Index search** | Consume: `sdk.context_grounding.unified_search_async` or low-code Context tool — see [coded/capabilities/context-grounding.md](coded/capabilities/context-grounding.md). Create / ingest / inspect the index from the CLI: [uipath-platform/references/context-grounding/index-management.md](../../uipath-platform/references/context-grounding/index-management.md). |

## Surface Selection

Once the mode is picked, route by execution surface:

| Surface signal | BatchTransform | DeepRAG |
|---|---|---|
| Project has `pyproject.toml` + `langgraph.json`, or user wants Python | [coded/capabilities/batch-transform/planning.md](coded/capabilities/batch-transform/planning.md) | [coded/capabilities/deeprag/planning.md](coded/capabilities/deeprag/planning.md) |
| Project has `agent.json` with `"type": "lowCode"`, or user is building in Studio Web Agent Builder | [lowcode/capabilities/built-in-tools/batch-transform/planning.md](lowcode/capabilities/built-in-tools/batch-transform/planning.md) | [lowcode/capabilities/built-in-tools/deeprag/planning.md](lowcode/capabilities/built-in-tools/deeprag/planning.md) |

Both surfaces hit the same backend per mode. The difference is **how** the agent invokes the mode, not what the mode does.

## Cross-Surface Invariants

These hold regardless of mode or surface:

1. **The hosted file is a datasource for iteration (BT) or grounding (DR), not the other way around.** BatchTransform iterates rows from a CSV-backed context-grounding index; DeepRAG synthesizes across a PDF/TXT-backed index. Per-row external grounding for BT comes from `enable_web_search_grounding`, not the index.
2. **`prompt` is required.** Empty → `400 "The Prompt field is required."` BatchTransform additionally requires `output_columns` (each with `name` + `description`).
3. **Output destination differs by mode.** BatchTransform produces an augmented CSV server-side. Coded resume: the runtime downloads it to the local `destination_path` you supplied. Low-code: it is delivered as an Orchestrator bucket attachment for downstream consumers. DeepRAG returns content (`text` + optional `citations`) inline on the resume value.
4. **Folder context is required.** Explicit folder key/path or env var. Missing → `400 "A folder is required for this action."`
5. **Permissions live on the folder.** Coded: the invoking user's role must grant the index permission. Low-code: the agent's runtime identity must have it in the folder where the agent is published. `403 "User is missing required index permissions."` → switch folders (personal workspace is the safe default for self-serve).
6. **Async / event-driven.** Both modes are long-running. Coded agents use plain `interrupt()` with the matching `Create*` / `Wait*` resume-trigger models from `uipath.platform.common`; low-code agents get this for free via the runtime.

## Inside an agent: Analyze files, Summarize or the advanced harness

Once a document step is an agent (`uipath-planner` decides that), three capabilities of that one agent
read a closed-ish pile and answer a question. Pick one; the harness is `settings.mode`, the other two are
tools, so they combine — name which tools an AH agent is given.

| ID | Capability | Decisive positive signal | Reject or escalate when |
|---|---|---|---|
| **AF** | Analyze files tool | Bounded file reading inside the agent step; the input demonstrably fits the model budget. The answer is a plain read of what was handed over — no citation trail and no coverage guarantee asked for | A cited, defensible assessment of the whole set is wanted (SU), or production field extraction, exact arithmetic or calibrated field review is required |
| **SU** | Summarize (DeepRAG) tool | A **cited** assessment somebody will have to defend, every statement traceable to its source, over a defined, closed set of PDF or TXT files | No citation trail is asked for (AF), or the set is open-ended and the agent must discover what to read next (AH) |
| **AH** | Advanced harness | Two or more of the four signals in [agent-harness-guide.md](agent-harness-guide.md) § Selecting advanced; the agent decides what to read next and when it has enough | One signal only, or AF or SU already satisfies the contract. A defined, closed source set is SU, however much weighing it needs |

Two tests separate them:

1. *Who fixed the reading list?* A human did → AF or SU. The agent works it out as it goes → **AH**.
2. *What does the answer have to survive?* Someone will challenge it line by line → **SU**. Somebody just
   wants to know what the file says → **AF**.

Depth of reasoning does not move AF to SU — the citation obligation does. AH costs more LLM calls per run:
name the two signals you counted. Worked cases: [document-cases-guide.md](document-cases-guide.md).

## What one retrieval cannot reach

Three shapes need more than a single scoped lookup. Recognise each one and route it, rather than
answering from a partial read:

- **Dependent retrieval** — evidence returned by one lookup determines what to look up next. An
  identifier, code, or cross-reference found in the first result is the input to the second query.
  Widening the query does not help: the second query is not known until the first has returned. When the
  chain is open-ended — the agent decides how many hops it needs and when it has enough — **this is
  AH**. The advanced harness plans its own next step, and the per-run file workspace carries each hop's
  evidence into the next, which is the two-signal bar in
  [agent-harness-guide.md](agent-harness-guide.md) met by a long run plus persisted intermediate work.
  Bound it even so: a stated numeric ceiling on lookups and a stop rule naming what the agent reports
  when it hits that ceiling. A chain of fixed, known length — look up the code, then look up that
  code's record — is not AH; that is a deterministic sequence of two scoped lookups.
- **Enumerative deliverable** — "list all X", "which of the N documents reference Y". Top-k from a single
  query structurally cannot cover the answer set; that needs deterministic enumeration, and where the
  deliverable is a written review of a defined set, it is a planning decision (`uipath-planner`, SU1).
- **Heterogeneous corpus** — the right sub-corpus must be discovered before the real question can be
  asked. Resolve the domain first, as PS3 does, or the question is unanswerable as posed.

Where the needed metadata was never ingested, no amount of querying recovers it — repair the corpus.
