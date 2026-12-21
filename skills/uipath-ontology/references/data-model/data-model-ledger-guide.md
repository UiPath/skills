# Data Model Ledger Guide — the decisions, exceptions and resolutions of a run

The ledger of [data-model-pipeline-guide.md](data-model-pipeline-guide.md): its row kinds and the seven rules every phase writes it by. Read it whole with the pipeline guide, before anything else: every phase, the bootstrap included, writes to it.

## The ledger

`<MODEL_NAME>-ledger.json`, beside the `.ofn` it belongs to. One append-only file, written by every phase: a flat `rows` array in write order. Three row kinds:

| `kind` | Written when | Carries |
|---|---|---|
| `decision` | the pipeline settled something on its own — a class bound to an object, a property bound to a field, a partition cut, a name derived | what it chose **and what it chose between** |
| `exception` | it cannot settle something — a declared type the source contradicts, a value list the source does not honour, a class with no counterpart object, a table with no unique column, sources forming a chain, a property whose field is ambiguous, a class it cannot realize in either lane | what it blocks, and what a person must resolve |
| `resolution` | a person settled an exception, or a rerun's join check no longer raises it ([data-model-rerun-guide.md § The procedure](data-model-rerun-guide.md#the-procedure) step 4) | the `E<n>` it closes and what was decided |

Decisions accumulate. **An exception blocks what it feeds** until a resolution closes it: the run writes the exception and stops short of that artifact, and continues on the classes the exception does not touch. A rerun appends; it never rewrites. Phase 7's reconciliation is a view over this file, not a second document.

**What a row is.** Shape: [data-model-output-shapes-guide.md § Shape — a ledger row](data-model-output-shapes-guide.md).

Seven rules on it:

1. **Ids are never reused or renumbered**, across runs included. `D<n>` for a decision, `E<n>` for an exception, `R<n>` for a resolution.
2. **Append-only, with no exception. No row is ever edited or deleted, and no field of a written row ever changes.** An exception is closed by appending a `resolution` row whose `closes` names it. **There is no state field, and none may be added**: an exception is open while no resolution closes it and closed by the `R<n>` that does, computed from the file. A mutable cell in a machine-read log gives one cell two writers, and it erases the log's own history — which is what the pack is walked for.
3. **Every decision names what it chose between.** A decision with an empty `over` is not a decision, it is the only option — do not log it. The value of the ledger is the alternatives, because that is what a person needs to overrule it. **One exception, and it is rule 6's:** a touch point carries `over: []`, because there was no alternative for the pipeline to weigh. Its value is the fallback in `why`, not the alternatives. No other row may carry an empty `over`.
4. **An exception names what it blocks, not just the problem.** `blocks` is what does not get written, which is what makes the stop checkable.
5. **Every exception carries a recommendation.** Every stop in this pipeline computes before it asks (pipeline guide § Anti-patterns 5), so `recommends` is what the pipeline would take if the person said nothing — and never what it did take. Where the model names no system or key to recommend, `none: <REASON>` is the recommendation: the pipeline takes nothing and waits. A recommendation written into the manifest cites its `E<n>` in `decisions`, and phase 5's `plan` refuses it until a resolution closes the exception. Where the run proceeded on the recommendation rather than waiting, the `D<n>` that did so names the `E<n>` in `why`, and the cost of a different answer — an update of a created entity, a `po:` entry re-authored in both YARRRML files — belongs in `needs`.
6. **A touch point is a decision, not an exception, and it is rule 3's one exception.** Runtime behaviour this pipeline does not own — the `LeftJoin`, whether the service reads a `condition:`-less join as same-row — is recorded as a decision whose `why` carries the fallback and whose `over` is empty, and blocks nothing.
7. **A deferral is a resolution that holds work back, not one that settles it.** When a person answers an exception by holding its records back until an external fix lands (a CLI or platform bug, with its issue), the `R<n>` carries `deferredOn`: the issue's key or URL. It closes the exception for this run, so the run goes on without the held records, but the exception is **deferred, not resolved**:
   - The held records leave the entities manifest and go, unchanged and still citing the `E<n>`, to `<MODEL_NAME>-entities.held.json` beside it. That file is never compiled in this run: a `plan` on it proves nothing, because the bug it waits on is past `plan`: a keyless source, for one, passes `plan` and is refused at `create`.
   - Phase 7 reports every class the held records carry as `dropped`, `reason` `deferred on <issue>`, `exception` the `E<n>`; the report's `deferred` lists each one. A class a held record carries only with role `view` is not counted while its access-path entity stays in the manifest: that entity carries it ([data-model-usage-profile-guide.md § What the usage profile overrides](data-model-usage-profile-guide.md#what-the-usage-profile-overrides)).
   - A rerun retries each deferred exception first ([data-model-rerun-guide.md § The procedure](data-model-rerun-guide.md#the-procedure) step 0).
   A resolution without `deferredOn` that answers "hold it back" is the defect this rule exists for: it reads as settled while the bug persists.
