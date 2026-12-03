# Business Rules Guide

Business rules in an SDD: validation rules, deterministic decisions, and rules that need reasoning. The SDD names each rule's shape and what feeds what; `uipath-rules` owns how the `.dmn` is authored.

## 1. Classify every rule

| Type | Test | Lands in |
|---|---|---|
| **Deterministic: validation** | Checks a value's form: regex, range, type, allowed values. | The SDD's Business Rules section → Validation Rules ([§ 5](#5-where-each-home-is)) |
| **Deterministic: decision** | Explicit logic over structured data decides an outcome: thresholds, lists, lookups, dates, calculations. The same inputs always give the same output. | The Business Rules section → Decisions, in the shape [§ 2](#2-shape-the-decision) picks |
| **Reasoning: agent** | It takes interpretation or unstructured input (free text, a document, a judgment call), and an agent can apply it from its inputs. | The Business Rules section → Rules That Need Reasoning, applied by an agent |
| **Reasoning: person** | It needs a person's authority or accountability, or knowledge the inputs don't carry. | The Business Rules section → Rules That Need Reasoning, applied by a person (HITL) |

- **Take the type from the PDD.** A PDD may type each rule in its Business Rules table (`Deterministic`, `Reasoning: agent`, `Reasoning: person`, possibly in the document's language) and give its inputs and output as `inputs → output`. Keep that type. Never move a `Reasoning: person` rule to an agent on your own: that is an `[SME REVIEW]` item.
- **Classify untyped rules with the test above.** When agent or person is unclear, choose person and raise an `[SME REVIEW]` item.
- **Extraction is a separate step.** A rule on an amount read from an email is still deterministic once the amount is extracted. The extraction (IXP, agent) is a step of its own; the rule is a decision table over its output.
- **One rule, one outcome.** Split a PDD rule that decides two things before tabling it. Tiers ("under 1,000 … up to 10,000 … above") are rows of one decision table.

## 2. Shape the decision

A deterministic decision is not always a table. Pick the shape before writing anything, because the shape decides
what the rule project holds.

| The logic is | Shape | SDD id |
|---|---|---|
| A set of cases — thresholds, tiers, lists, lookups | Decision table | `DT1`, `DT2`, … |
| One formula over the inputs, with no cases to enumerate | Formula decision | `F1`, `F2`, … |
| The same calculation run over **different** arguments in two or more places | A shared calculation, named once and called by each | `C1`, `C2`, … |
| More than one answer, or one answer that feeds the next | Several decisions in **one** rule, each of the shapes above | the ids above, linked |

- **A calculation that runs once over the rule's own inputs is a decision**, however many later decisions read the
  answer: it is worked out once and every reader shares the one value. A shared calculation has no value until
  something calls it, so making one out of a value computed once buys nothing and costs an entry point.
- **Prefer a decision table whenever the logic is a set of cases.** A table shows its cases to a reviewer; a nested
  `if` in one formula does not.
- **Never split one answer across two decisions to make each table shorter.** Each decision is an entry point a
  consumer binds to, so every split is part of the rule's public shape.
- **The links must be acyclic.** Two decisions that each read the other cannot be evaluated, and neither can a
  longer loop.
- **Shape only — never DMN.** The SDD names the shape, the inputs, the output and which decision reads which. Ids,
  requirement edges, authoring surface and per-element types belong to `uipath-rules`; writing them here duplicates
  that skill and dates the SDD.
- **Four shapes of logic, and no fifth.** A decision service, a group, an import of another rule file, a knowledge
  model written in Java or PMML, and every other expression kind — context, invocation, relation, list, conditional —
  are outside what `uipath-rules` authors, so designing one produces a rule that cannot be built. Express the logic as
  decision tables and formulas instead, and raise an `[SME REVIEW]` item when that loses something the business needs.
- **Where a rule comes from is authority, not logic, and it is supported.** A policy, a regulation or a person who
  signs off is recorded, not expressed: it holds no logic, gets no entry point and changes no answer. Carry the PDD's
  `Source` for a rule as an `**Authority:**` line on the decision that follows it — the document or body, and what it
  governs — and `uipath-rules` writes it as a knowledge source the decision cites. Several decisions may cite one
  authority. Never turn an authority into a decision, an input or a shared calculation to make it fit a shape.

## 2a. Decision tables

One decision per output decided from the same inputs: one table, one row per rule or tier, numbered `DT1`, `DT2`, … (`D<n>` is an open item of Action Required). Example:

```markdown
#### DT1 — Approval route
**Hit policy:** UNIQUE
**Inputs:** `invoiceAmount` (number), `vendorStatus` (string: "new", "active", "blocked")
**Output:** `approvalRoute` (string: "auto", "manager", "director", "reject")
**Runs in:** <RUNS_IN>

| # | invoiceAmount | vendorStatus | → approvalRoute | Rule |
|---|---|---|---|---|
| 1 | - | "blocked" | "reject" | BR-02 |
| 2 | < 1000 | "active" | "auto" | BR-03 |
| 3 | [1000..10000) | not("blocked") | "manager" | BR-04 |
| 4 | >= 10000 | not("blocked") | "director" | BR-05 |
| 5 | < 1000 | "new" | "manager" | BR-06 |
```

Cells (FEEL unary-test subset):

| Cell | Meaning |
|---|---|
| `-` | Any value |
| `"active"`, `42`, `true` | Equals |
| `< 1000`, `>= 10000` | Comparison |
| `[1000..10000)` | Range; `[` `]` include the bound, `(` `)` exclude it |
| `"Gold", "Silver"` | Any of these |
| `not("blocked")` | Anything except these |
| `date("<CUTOFF_DATE>")`, `< date("<CUTOFF_DATE>")` | Dates, written ISO 8601 `YYYY-MM-DD` |

- **Types** are `string`, `number`, `boolean` or `date`. Name inputs and outputs in camelCase, as the solution's variables or arguments name them. A string input or output lists its allowed values.
- **Outputs** are literals. A decision whose answer is a calculation rather than a set of cases is a formula decision ([§ 2](#2-shape-the-decision)), not an expression in an output cell; an arithmetic output cell is allowed only where the cases are the rule and the arithmetic is incidental to them.
- **Hit policy.** `UNIQUE` (default): exactly one row matches any input, so rows must not overlap. `FIRST`: rows are checked in order and the first match wins; use it only when the order is the rule. `COLLECT`: every matching row applies, for example a list of checks.
- **Complete.** Aim for every combination of inputs to match a row. Under `UNIQUE`, cover the remaining combinations with rows of their own (`not(...)`, open ranges), because an all-`-` row would overlap every other row. A last all-`-` default row is valid only under `FIRST`, where order makes it the fallback.
- **Design intent, not proof.** Hit policy and completeness describe what the table must do. Do not certify a table overlap-free or complete by reading it: the build proves it (see Proof).
- **Traceable.** Every row cites its BR in `Rule`; a row that only completes the table cites `[DEFAULT]` or `[SME REVIEW]` instead. Every decision BR appears in at least one row.
- **Independent test cases.** Write one test case per row in the Testing Strategy (RPA §17; BPMN §13 Gateway / Branch Coverage). Take its inputs and expected output from a PDD example or an SME-confirmed value, never from the row itself: a case derived from the row passes even when the row is wrong. When neither source gives one, write the case with `[SME REVIEW]` in place of the expected output.
- **Proof.** The genome component that *is* the rule — the `uipath-rules` component, one per rule project — carries one acceptance criterion per row as its own, and the build proves the table, or the formula, with tools. The calling component carries only the criteria of the route the answer drives (which branch a value takes), never a copy of the rows. For a decision built as coded logic inside a process rather than as a rule project, that process is the component and carries them. For a `.dmn` business rule: `uip rules validate <PROJECT_DIR> --output json`, then `uip rules debug <PROJECT_DIR> --inputs '<INPUTS_JSON>' --output json` once per test case. For coded logic in an RPA process: one unit test per test case. A failing case is a defect in the row or in the test case's source; resolve it with the SME, never by editing the expected output to match.
- **Runs in.** What it names differs per template ([§ 5](#5-where-each-home-is)). A formula decision carries the same line.
- **No decision rules:** write `None. No rule decides an outcome.`

## 2b. Decision requirements

One block per rule, above its decisions. It states what the rule answers and what a consumer can call, so the
consumer's own section does not have to read every table to find out.

```markdown
#### Rule: LoanRules

| Id  | Decision | Reads                       | Output         |
|-----|----------|-----------------------------|----------------|
| DT1 | risk     | `creditScore`, `income`     | `riskBand`     |
| DT2 | rate     | DT1 `risk`, `loanAmount`    | `interestRate` |
| F1  | fee      | `loanAmount`                | `feeAmount`    |

**Shared calculation:** C1
**Entry points:** risk, rate, fee

##### C1 — capacity
**Parameters:** `base` (number), `debt` (number) — matched by position, in this order
**Returns:** number
**Formula:** `(base - debt) / 12`
**Called by:** DT1 with (`income`, `existingDebt`) · DT2 with (`coApplicantIncome`, `coApplicantDebt`)
```

- **Reads** names an input argument by its name, and an upstream decision by that decision's name — never by the
  column name inside it. A decision the rule computes but no consumer calls is still listed.
- **A shared calculation carries a definition, never a signature alone.** `C<n>` states its parameters with their
  types in call order, its return type, its formula, and what each caller passes — a model matches arguments by
  position, so a caller's argument list is part of the specification, not an implementation detail. Two callers
  passing different values is the whole reason it is a shared calculation and not a decision.
- **Entry points** are the decisions a consumer binds to. Every decision gets one; a shared calculation does not,
  which is the second reason not to make one out of a value computed once.
- **One rule, one project.** Every decision in the block lives in the same BusinessRules project. Split into
  separate projects only when consumers bind to them separately or their lifecycles differ
  ([Component Placement Guide → Per-task component placement](../shared/component-placement-guide.md#per-task-component-placement-the-to-be-per-step)).
- **One decision, one block row and one table.** The block lists the decision; the table or formula below defines it.
- **No decisions:** omit the block with the Decisions subsection.

## 3. Rules that need reasoning

List every `Reasoning` rule. Example:

```markdown
| ID | Rule | Applied by | Inputs → Output | Where it runs |
|---|---|---|---|---|
| BR-07 | A refund request citing a defect qualifies when the description matches a known defect. | Agent | Request text, defect catalogue → qualifies (yes/no), reason | Agent `RefundTriage`, step 4; undecided → Action Center review |
| BR-08 | A write-off above the controller's limit needs the controller's approval. | Person | Write-off request, ledger extract → approved / rejected | Action Center task, Controller role, step 6 |
```

- **Applied by an agent:** give its output as a typed value. In `Where it runs`, name the path to a person when the agent can't decide.
- **Applied by a person:** in `Where it runs`, name the task and the role. In BPMN the task is a `userTask`, also listed in §9 HITL Touchpoints.
- **No reasoning rules:** write `None. Every rule is deterministic.` Don't leave the section out.

## 4. Coverage

Number BRs `BR-01`, `BR-02`, … in source order across every home. A decision-table row or reasoning row is the rule's definition; no separate register repeats it — so the definition carries the rule itself: the row's `Rule` cell reads `BR-12: a blocked vendor's invoice is rejected`, in the source's words, never the ID alone. A home's IDs skip the ones defined in another home; that gap is expected.

Before closing the section, run this mechanical check:
1. List the BR IDs extracted from the PDD.
2. List the BR IDs cited in each home from the [§1 table](#1-classify-every-rule). All decisions together count as one home, whatever their shape.
3. Every extracted ID appears in exactly one home list, and no home cites an ID the extraction lacks.

## 5. Where each home is

Every SDD template carries one `Business Rules` section holding the three subsections — Validation Rules,
Decisions, Rules That Need Reasoning. Where that section sits, and what `Runs in` names, differ per template:

| Template | Section | `Runs in` names |
|---|---|---|
| RPA | §4 Business Rules | the step, and the coded logic or lookup that evaluates it |
| Maestro BPMN | §5 Business Rules & Gateways | the `businessRuleTask` node key; gateways route on its output |
| Maestro Case | Section 1 → Business Rules | the `business-rule` task id |
| Agent | §2 → Business Rules | the agent step that applies it |
| Flow, API workflow, Coded app | No rules section. A deterministic decision there is a BusinessRules project of its own, recorded in the template's Integrated Components (Flow §7, Coded app) or Connectors (API workflow §5) section, and the decision tables are written in the SDD of the BPMN or RPA component that calls it. A rule that only validates a value stays in that template's own validation surface. | — |
