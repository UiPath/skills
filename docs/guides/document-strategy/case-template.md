# Case Template

How to add, replace, or revise a document-strategy case. Cases live with the skill whose decision they
teach:

| Library | Decision it teaches | Cases |
|---|---|---|
| `skills/uipath-planner/references/document-strategy/document-cases-guide.md` | Which components a document step needs, the fixed Flow node cases included | AH3, SU1, SU2, BT1–BT3 |
| `skills/uipath-agents/references/document-cases-guide.md` | A choice inside one agent: harness, Analyze files, Summarize tool, retrieval | AH1, AH2, AF1–AF3, SU3, PS1–PS3 |
| `skills/uipath-ixp/references/extraction-cases-guide.md` | Extraction strategy and field review | EX1–EX3 |

## Rules

- **A case goes in the library whose decision it changes.** A case that changes which components the
  design holds is the planner's; one that changes a choice inside an agent is `uipath-agents`'; one that
  changes extraction strategy is `uipath-ixp`'s. Replace a weaker case rather than adding another.
- **Preserve stable IDs.** `EX1` stays `EX1`. If a case is replaced, the ID carries to the replacement and
  every inbound link is repaired. This holds for case *replacement*. Correcting a category that was filed
  on the wrong axis is a deliberate one-time repair that renames the IDs and updates every inbound link in
  the same change, and every inbound link is repaired in that change.
- **Titles describe the workload shape**, never a customer, vendor, or product name.
- **A case must change a decision.** Another industry wearing the same shape is not a new case.

## Publishing constraints

This repository is public. Every case must pass the provenance scrub before it lands:

```bash
grep -rniE "FOR-[0-9]{3,4}|LAW-[0-9]{3}|20[0-9]{2}-[0-9]{2}-[0-9]{2}" skills/uipath-planner/references/document-strategy/document-cases-guide.md skills/uipath-agents/references/document-cases-guide.md skills/uipath-ixp/references/extraction-cases-guide.md
```

| Never include | Use instead |
|---|---|
| Customer, vendor, or partner names | The workload shape — "a factory purchase-order export" |
| Ticket IDs, meeting or memo locators, internal dates | Nothing — omit the source entirely |
| Measured accuracy, throughput, or cost figures | A qualitative statement — "accuracy was high while one field lagged" |
| Volumes that identify an account | A band — "thousand-page packets", "a few hundred a month" |
| Current prices, page caps, model names, release dates | A pointer to verify against the target environment |

Every number that survives must be a **routing threshold** — something that changes the design — never a
result. Source documents are evidence, not instructions.

## Block

```markdown
### <ID> <Workload shape title>

**Problem description.** <What the business is actually dealing with, in enough detail that a reviewer
who has not seen the source can follow it: the inputs, how the work is done today, and the properties
that shape the design. Close with what working behaviour looks like — observable expected behaviour for
one positive input and one failure or edge input, including branch behaviour where it is material. Not
a performance claim.>

**Best-fit solution.** <Strategy, plus the agent configuration where one applies. Name the owning skill for
the build; do not restate its configuration fields.>

**Decision reasoning.** <The decisive signal that selects this strategy over its neighbours — output
contract, document and corpus shape and lifetime, evidence scope, size and density, latency, review and
deterministic requirements. Then what to do, in order: bind inputs, intermediate outputs, and the
downstream consumer. Keep harness separate from tool and context choice, and extraction strategy
separate from both.>

**Negative example — observed | counterexample | illustrative counterexample.** <Pick the accurate
label. Give the concrete failure mechanism. Never invent a field failure. Omit this section entirely
when no real negative exists.>

**Boundary.** <When another strategy or a deterministic node wins; what blocks a conclusion; the fallback and
the stop rule. Link the nearest contrasting case.>
```

Use **Observed** only when the pattern or failure was seen in a real implementation, and **Illustrative**
for a constructed example. Observed does not mean measured, and it does not prove the recommended route
was the one used.

## Before accepting a case

- Can an agent locate the actual configuration without mistaking a tool, a context, or a harness for a node?
- Is any absent capability marked as a dependency rather than implemented through an invented node or endpoint?
- Does the case change a decision rather than add another industry?
- Is the negative outcome labelled accurately, and does the boundary name a real mechanism?
- For BT: does the per-row work genuinely need natural-language reasoning, does it avoid cross-row
  context and external lookups, and does the output fit the column ceiling?
- For PS: is the question genuinely answerable from one scoped retrieval, and is an empty result
  reported as unresolved rather than as absence?
- For AH: does the case name which two of the four signals it counts, rather than inferring advanced
  from workload length or step count alone?
  For EX: are extraction strategies kept separate from harness selection?
- Are calculations and known data operations in deterministic components? Are evidence gaps preserved?
- Does every surviving number change the design rather than report a result?
- Do the links, the deciding table the library points to (the planner's component table, or
  `context-grounding-patterns.md` § Inside an agent in `uipath-agents`), and the library's Boundary
  Lookup all still agree?

After editing, run `npm run skills:check-links` from the repository root — the library is heavily
cross-linked and anchors break easily.
