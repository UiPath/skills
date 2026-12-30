# Business Rules Guide

Business rules in an SDD: deterministic decisions, the rules applied in the process, and rules that need reasoning. The SDD names each rule's shape and what feeds what; `uipath-rules` owns how the `.dmn` is authored.

## 1. Classify every rule

| Type | Test | Lands in |
|---|---|---|
| **Deterministic: validation** | Checks a value's form: regex, range, type, allowed values. | §4 Deterministic Decisions → Validation Rules ([Homes per template](#homes-per-template)) |
| **Deterministic: decision** | Explicit logic over structured data decides an outcome: thresholds, lists, lookups, dates, calculations. The same inputs always give the same output. | §4 Deterministic Decisions, as a decision of the shape [§ 2](#2-shape-the-decision) picks |
| **Deterministic: behaviour** | When a condition holds, the process does something set: a fallback when a system is down, a deadline or reminder, a route, what a screen shows, what is kept or sent. | The rules applied in the process, each naming the element that applies it |
| **Reasoning: agent** | It takes interpretation or unstructured input (free text, a document, a judgment call), and an agent can apply it from its inputs. | The reasoning list ([Rules that need reasoning](#3-rules-that-need-reasoning)), applied by an agent |
| **Reasoning: person** | It needs a person's authority or accountability, or knowledge the inputs don't carry. | The reasoning list, applied by a person (HITL) |

### Homes per template

Every rule has one home, in the SDD of the template that applies it. §4 Business Rules holds three subsections in this order — **Deterministic Decisions**, **Rules Applied in the \<X\>**, **Rules That Need Reasoning** — plus the optional **Rules Not Carried** audit block. Every deterministic rule with a fixed answer is in the first: validation rules as its Validation Rules table, decisions as the blocks below it.

| Template | Validation | Decision | Behaviour | Reasoning |
|---|---|---|---|---|
| RPA | §4 Deterministic Decisions → Validation Rules | §4 Deterministic Decisions | the §3 step or §8 exception row that applies it, opening `BR-12: <the rule>` | §4 Rules That Need Reasoning |
| BPMN | §4 Deterministic Decisions → Validation Rules | §4 Deterministic Decisions | the §3 step, the §11 gateway or the §8 error row that applies it, opening `BR-12: <the rule>` | §4 Rules That Need Reasoning |
| Case, Flow, API workflow, Coded app | §4 Deterministic Decisions → Validation Rules | §4 Deterministic Decisions | §4 Rules Applied in the <Case \| Flow \| Workflow \| App> | §4 Rules That Need Reasoning |
| Agent | §4 Business Rules | §4 Business Rules | §4 Business Rules | §4 Business Rules (Applied by: instructions) |

RPA and BPMN have no Rules Applied subsection: a behaviour rule is written on the step, gateway or error row that applies it, as the table says. Gateways themselves stay in §11 Build Specification — §4 holds the rules, §11 the wiring that routes on their answers.

In the Case, Flow, API workflow and Coded app templates, the element that applies a rule (a task, a condition, an SLA rule, a secondary stage, a node, a step, a page) names its ID where it does so — `BR-012` in a Recipient, an entry condition's Description, a step's detail — and the Business Rules row stays the rule's one definition. A rule the source states that this design does not apply goes in Rules Not Carried with the reason: another SDD of the solution applies it (name it), or the source's future state retires it. Any other reason is an `[SME REVIEW]` item, never a silent drop.

- **Take the type from the PDD.** A PDD may type each rule in its Business Rules table (`Deterministic`, `Reasoning: agent`, `Reasoning: person`, possibly in the document's language) and give its inputs and output as `inputs → output`. Keep that type. Never move a `Reasoning: person` rule to an agent on your own: that is an `[SME REVIEW]` item.
- **Classify untyped rules with the test above.** When agent or person is unclear, choose person and raise an `[SME REVIEW]` item.
- **Extraction is a separate step.** A rule on an amount read from an email is still deterministic once the amount is extracted. The extraction (IXP, agent) is a step of its own; the rule is a decision table over its output.
- **One rule, one outcome.** Split a PDD rule that decides two things before tabling it. Tiers ("under 1,000 … up to 10,000 … above") are rows of one decision table.

### A decision runs in Business Rules

By default a Business Rules decision evaluates every `Deterministic: decision` rule, wherever the host can call a deployed rule ([Component Placement Guide](../shared/component-placement-guide.md#per-task-component-placement-the-to-be-per-step) rule 2: Maestro BPMN, Flow and Case, and RPA). An RPA workflow, a script, an API workflow or a flow reads and writes systems; none of them holds the rule. A changed policy is then a changed table or setting, never a changed workflow.

- **The table decides, the process routes.** A gateway, a stage or task condition and a branch compare the table's output (`approvalRoute === "manager"`). None repeats the rule's threshold, day count or list, and no step computes the outcome a second time.
- **Every table is written out** as [§ 2a](#2a-decision-tables) lays it out: hit policy, typed inputs and output each on its own line, then every row. A table the SDD lists by name only is a missing section.
- **A value the business can change is a setting.** A threshold, a day count, a keyword list, a list of what is in scope: each is a named setting, listed once where the template keeps configuration, and an input of the table that uses it (`< autoApproveLimit`). Its value appears in no condition, workflow or script. The setting carries the value the source states; one with no value is only for a value the source leaves open, with its `[SME REVIEW]` item. A value that is part of the rule's definition (a status, a category) stays a cell literal.
- **A decision keeps its rules version.** Where the design records a decision (a case variable, a queue item's output, an audit entry), it records the version of the rule that made it.
- **The architecture review names it.** The Phase 2 Step 5 review lists the Business Rules component and the decisions it holds, never a workflow per decision.

A decision runs in its host only when the host cannot call a deployed rule, or the delivery model or the user rules Business Rules out. Then one place holds it, written from the table (a coded function, a Case `=js:` condition), its values still settings, and Decisions Made says why. A role chosen by a value keeps the cell its template gives it (a Case task's Recipient).

## 2. Shape the decision

A deterministic decision is not always a table. Pick the shape before writing anything, because the shape decides
what the rule project holds.

| The logic is | Shape | SDD id |
|---|---|---|
| A set of cases — thresholds, tiers, lists, lookups | Decision table | `DD1`, `DD2`, … |
| One formula over the inputs, with no cases to enumerate | Formula decision | `DD1`, `DD2`, … — the same sequence |
| More than one answer, or one answer that feeds the next | Several decisions in **one** rule, each of the shapes above | the ids above, linked |

- **One sequence of ids for the whole document.** `DD1`, `DD2`, `DD3`, … numbered once across every rule of the SDD, never restarting inside a rule project, and never split into a table series and a formula series — the shape is in the block, not in the id. An id is a cross-reference others cite (a §3 step, a §8 row, a §10 test case), so a repeated id points at two decisions. `D<n>` is the Action Required SME-item id and is never a decision's.
- **Prefer a decision table whenever the logic is a set of cases.** A table shows its cases to a reviewer; a nested
  `if` in one formula does not.
- **Never split one answer across two decisions to make each table shorter.** Every split is part of the rule's
  public shape, so make it only where the business asks two questions.
- **A calculation the business reuses is one sentence, not a specification.** "The same capacity formula applies to
  the applicant and the co-applicant" is the whole of it; `uipath-rules` decides whether that becomes a knowledge
  model, and with what parameters.
- **Shape only — never DMN.** The SDD names the shape, the inputs, the output and which decision reads which. Ids,
  requirement edges, authoring surface and per-element types belong to `uipath-rules`; writing them here duplicates
  that skill and dates the SDD.
- **Where a rule comes from is authority, not logic, and it is supported.** A policy, a regulation or a person who
  signs off is recorded, not expressed: it holds no logic and changes no answer. Carry the PDD's `Source` for a rule
  as an `**Authority:**` line on the decision that follows it — the document or body, and what it governs — and
  `uipath-rules` writes it as a knowledge source the decision cites. Several decisions may cite one authority.
  Never turn an authority into a decision or an input to make it fit a shape.

## 2a. Decision tables

One decision per output decided from the same inputs: one table, one row per rule or tier, numbered `DD1`, `DD2`, … in one sequence across the whole document ([§ 2](#2-shape-the-decision)). Example:

```markdown
#### DD1 — Approval route
- **Hit policy:** UNIQUE
- **Inputs:** `invoiceAmount` (number), `vendorStatus` (string: "new", "active", "blocked")
- **Output:** `approvalRoute` (string: "auto", "manager", "director", "reject")
- **Runs in:** <RUNS_IN>

<details><summary>Decision table — 5 rows</summary>

| # | invoiceAmount | vendorStatus | → approvalRoute | Rule |
|---|---|---|---|---|
| 1 | - | "blocked" | "reject" | BR-02: a blocked vendor's invoice is rejected |
| 2 | < 1000 | "active" | "auto" | BR-03: an active vendor's invoice under 1,000 is approved automatically |
| 3 | [1000..10000) | not("blocked") | "manager" | BR-04: an invoice from 1,000 up to 10,000 goes to the manager |
| 4 | >= 10000 | not("blocked") | "director" | BR-05: an invoice of 10,000 or more goes to the director |
| 5 | < 1000 | "new" | "manager" | BR-06: a new vendor's invoice under 1,000 goes to the manager |

</details>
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
| `< autoApproveLimit` | Comparison with another input of the table: a setting |

- **Each fact is its own bullet**, in this order: `**Hit policy:**`, `**Inputs:**`, `**Output:**`, `**Runs in:**`, then `**Authority:**` where there is one. They are a list, not consecutive lines: Markdown folds consecutive lines into one paragraph, so a plain line per fact renders as a run-on and the reader scanning for the hit policy has to read the inputs to find it.
- **The rows are collapsible.** They go inside `<details><summary>Decision table — <n> rows</summary>`, with a blank line after the summary and before `</details>` so the rows are still parsed as Markdown. The heading and the lines above stay outside it, so the section reads as a list of decisions and each table opens on demand. A formula decision has no `<details>`: its `**Formula:**` line is the whole of it. What the `.docx` does with this: [§ 2e](#2e-the-docx-conversion).
- **No entry point and no reader path here.** `/<file>.dmn#decision_<id>` and `=result.<decisionName>.<columnName>` are binding facts a caller needs, not design a reviewer reads; they live once, in the §7 rules-project block ([§ 2d](#2d-the-rules-project-table)), and nowhere else.
- **Types** are `string`, `number`, `boolean` or `date`. Name inputs and outputs in camelCase, as the solution's variables or arguments name them. A string input or output lists its allowed values.
- **Outputs** are literals or a setting (`lowBandRate`). A decision whose answer is a calculation rather than a set of cases is a formula decision ([§ 2](#2-shape-the-decision)), not an expression in an output cell; an arithmetic output cell is allowed only where the cases are the rule and the arithmetic is incidental to them.
- **Hit policy.** `UNIQUE` (default): exactly one row matches any input, so rows must not overlap. `FIRST`: rows are checked in order and the first match wins; use it only when the order is the rule. Put each exception the source handles first (an emergency, a restricted record, an item sent in error, an escalation after a wait) above the ordinary rows that also match its inputs. A row below one that already matches all of its inputs never fires. `COLLECT`: every matching row applies, for example a list of checks.
- **Complete.** Aim for every combination of inputs to match a row. Under `UNIQUE`, cover the remaining combinations with rows of their own (`not(...)`, open ranges), because an all-`-` row would overlap every other row. A last all-`-` default row is valid only under `FIRST`, where order makes it the fallback.
- **Design intent, not proof.** Hit policy and completeness describe what the table must do. Do not certify a table overlap-free or complete by reading it: the build proves it (see Proof).
- **Every output changes the path.** Every value a route, a stage or a person waits on is the output of some row; every output a row sets is read by the step it is for (a route, a task's input, another decision). A rule counts as carried only when it can change the path: an output nothing reads, or a value no row gives, is a rule lost.
- **Traceable.** Every row cites its BR in `Rule`; a row that only completes the table cites `[DEFAULT]` or `[SME REVIEW]` instead. Every decision BR appears in at least one row.
- **Independent test cases.** Write one test case per row in §10 Testing and Acceptance (BPMN: its Gateway / Branch Coverage). Take its inputs and expected output from a PDD example or an SME-confirmed value, never from the row itself: a case derived from the row passes even when the row is wrong. When neither source gives one, write the case with `[SME REVIEW]` in place of the expected output.
- **Proof.** The genome component that *is* the rule — the `uipath-rules` component, one per rule project — carries one acceptance criterion per row as its own, and the build proves the table, or the formula, with tools. The calling component carries only the criteria of the route the answer drives (which branch a value takes), never a copy of the rows. For a decision built as coded logic inside a process rather than as a rule project, that process is the component and carries them. For a `.dmn` business rule: `uip rules validate <PROJECT_DIR> --output json`, then `uip rules debug <PROJECT_DIR> --inputs '<INPUTS_JSON>' --output json` once per test case. For coded logic in an RPA process: one unit test per test case. A failing case is a defect in the row or in the test case's source; resolve it with the SME, never by editing the expected output to match.
- **Runs in.** The element that evaluates the decision — never the entry point it binds to ([§ 2d](#2d-the-rules-project-table)). The Business Rules project, and where the process calls it ([§ A decision runs in Business Rules](#a-decision-runs-in-business-rules)). BPMN: the Rule step's node key; gateways route on its output. RPA: the step that calls the rule, or the coded logic or lookup that evaluates it when Business Rules is ruled out. Case: the `business-rule` task that evaluates it, or the `=js:` condition that routes on it. Flow: the Rule node, its table a Business Rules Projects row. API workflow: the step. Coded app: the page or component. Placement: [Component Placement Guide → Per-task component placement](../shared/component-placement-guide.md#per-task-component-placement-the-to-be-per-step).
- **No decision rules:** write `None. No rule decides an outcome.`

## 2b. Decision requirements

One block per rule, above its decisions. It states what the rule answers and which decision reads which, so the
consumer's own section does not have to read every table to find out.

```markdown
#### Rule: LoanRules

| Id  | Decision | Reads                     | Output         |
|-----|----------|---------------------------|----------------|
| DD1 | risk     | `creditScore`, `income`   | `riskBand`     |
| DD2 | rate     | DD1 risk, `loanAmount`    | `interestRate` |
| DD3 | fee      | `loanAmount`              | `feeAmount`    |
```

- **Reads** names an input argument by its name, and an upstream decision by that decision's name — never by the
  column name inside it. A decision the rule computes but no consumer calls is still listed.
- **The `#### Rule: <name>` heading is the rule's anchor.** §7's rules-project row links its `Source` cell to it
  ([§ 2d](#2d-the-rules-project-table)), so the heading is the rule project's name and never changes once a row
  cites it.
- **One rule, one project:** [Component Placement Guide → Per-task component placement](../shared/component-placement-guide.md#per-task-component-placement-the-to-be-per-step) rule 2.
- **One decision, one block row and one table.** The block lists the decision; the table or formula below defines it.
- **Compiled, in a host that compiles this section.** Read the blocks from the saved rules projects; never type
  them ([§ 2f](#2f-a-host-that-compiles-the-rules-section)).
- **No decisions:** omit the block with the Decisions subsection.

## 2c. Carrying a decision into the genome

A `uipath-rules` component genome states its decisions as tables, not as prose. The genome's no-code-syntax rule is
for behaviour a build authors as activities; a decision the build authors as a `.dmn` is specified, and prose loses
what the `.dmn` needs. Under the step that evaluates it, carry the [§ 2a](#2a-decision-tables) block over — the same block, not re-worded:

```markdown
### Step 2: Resolve the making-charge percentage

#### DD1 — makingChargePolicy
- **Hit policy:** UNIQUE
- **Inputs:** `carat` (string: "22kt", "18kt", "14kt")
- **Output:** `makingChargePercent` (number)

<details><summary>Decision table — 1 row</summary>

| # | carat | → makingChargePercent | Rule |
|---|---|---|---|
| 1 | "22kt" | 18 | BR-001: the making charge is 18% for 22kt gold |

</details>
```

- **Hit policy, types and cells are part of the specification**, not code syntax: without them the build picks a
  hit policy and a type itself, and `UNIQUE` versus `FIRST` changes which row answers.
- **A formula decision carries its formula**, with the same inputs, output and `Rule` line — the formula is
  arithmetic, which the genome's Business Rules section already allows in prose.
- **An authority carries its `Authority:` line** on the decision that follows it ([§ 2](#2-shape-the-decision)):
  the policy, regulation or signing body, and what it governs. The build writes it as a knowledge source the
  decision cites.
- **A decision that reads an upstream one names that decision**, never the column inside it
  ([§ 2b](#2b-decision-requirements)).
- **Only a `uipath-rules` component writes tables here.** Every other component keeps the prose form: a rule it
  evaluates is a call, and the table lives in the rule's own component genome.
- **The caller's read path is decision-keyed and is read, never inferred.** A rule answers
  `result.<decisionName>.<columnName>`, and the column name is rarely the decision name
  (`priorAuthorizationStatus.status`, `planAndDrugCoverageStatus.coverage_status`,
  `completenessStatus.completeness_status`). Take it from the rule project's `entry-points.json`, where an output
  schema carrying `x-uipath-decision-keyed: true` nests `properties.<decisionName>.properties.<columnName>`. A caller
  that reads `=result.<decisionName>` gets the wrapper object, so a gateway comparing it to a string never
  matches — and no gate catches it: the SDK's `check`, `compile` and `validate` all pass, because none of them
  opens the rule project. `scripts/rule-binding-check.mjs` is what catches it. That path is recorded once, in the
  §7 rules-project block's binding comment ([§ 2d](#2d-the-rules-project-table)) — not in the decision block, which
  carries design only — and the genome's Handoffs row repeats it verbatim from there.

## 2d. The rules-project table

§7 Systems and Integrations carries one row per rule project the design evaluates — one project per rule, whatever
the number of decisions in it. Four columns, in this order:

```markdown
<!-- rule-reuse:start -->
| Project | Decisions | Called from | Source |
|---|---|---|---|
| `LoanRules` | DD1 risk, DD2 rate, DD3 fee | `rule_assess_loan` | [Rule: LoanRules](#rule-loanrules) |
<!-- rule-bindings: [{"project":"LoanRules","dmn":"rules/LoanRules/LoanRules.dmn","entry":"/LoanRules.dmn#decision_risk","reads":["=result.risk.band"],"check":"OK · 3 decisions"}] -->
<!-- rule-reuse:end -->
```

- **`Project`** is the rule project's folder name character for character: a caller binds by that exact string, and
  a case difference resolves to no resource.
- **`Decisions`** lists the ids and names of [§ 2b](#2b-decision-requirements), so the row and §4 cite one id each.
- **`Called from`** is the element that evaluates it — a BPMN Rule step's node key, a Flow Rule node, a Case
  `business-rule` task id, an RPA step number.
- **`Source` points into this document**, at the `#### Rule: <name>` heading of [§ 2b](#2b-decision-requirements):
  a reader following it lands on the decisions, not on a file they may not have. Never a filesystem path, never a
  link out.
- **The binding facts are a comment, not a column.** `dmn` (the project on disk, relative to the SDD — absent when
  the build creates the project), `entry` (`/<file>.dmn#decision_<id>`), `reads`
  (`=result.<decisionName>.<columnName>`, one per decision a caller reads) and `check` live in the
  `<!-- rule-bindings: … -->` JSON line inside the markers. They are what a build binds with and what fails
  silently at run time when wrong — not design a reviewer reads, so they stay out of the rendered table and out of
  §4.
- **GENERATED.** `scripts/rule-reuse-block.mjs` writes the rows and the comment from each project's
  `project.uiproj` and `entry-points.json`; never type them. `scripts/rule-binding-check.mjs` verifies all four
  binding facts against the projects and fills `check`; it gates the `ready` flip beside `br-coverage.mjs`.
- **No rule project:** omit the subsection entirely.

## 2e. The docx conversion

`scripts/sdd-to-docx.mjs` converts through pandoc. `<details>` is raw HTML: pandoc drops it, so the `.docx` keeps
every decision table, flattened. What carries over instead is Word's own collapse — each decision is a heading, so
Word shows a collapse triangle beside `DD1 — Approval route` and the reader folds the table away there. The script
turns each `<summary>` into a bold caption above the table so the row count is not lost. The initial state in Word
is expanded; only the reader's click collapses it.

## 2f. A host that compiles the rules section

Some hosts compile this section instead of letting it be written. Cartographer is one: an English SDD's rules
section is compiled from the map's saved rules projects and carries `<!-- compiled-sdd-rules:v1 -->`, and its
assembly refuses an SDD that is missing that marker. The heading is this template's; the body underneath is the
host's output.

- **Never hand-write the Deterministic Decisions body under a compiled marker.** The `#### Rule:` blocks, the
  `| Id | Decision | Reads | Output |` table and the `DD<n>` blocks are read from the saved models. Writing them by
  hand produces a section that looks right and names things that do not exist — a project named in prose rather
  than as its folder, an id nobody allocated — and nothing checks it, because a compiled section has no marker pair
  to verify the way [§ 2d](#2d-the-rules-project-table)'s rows do.
- **Judge the section by its marker, not its shape.** A `### Deterministic Decisions` heading with no
  `<!-- compiled-sdd-rules:v1 -->` above it in a host that compiles means the compile step did not run. Run it
  rather than filling the gap in; a hand-written block is the failure, not the repair.
- **A host that does not compile** — a plain `uipath-planner` run on a folder — authors this section from
  [§ 2](#2-shape-the-decision) to [§ 2c](#2c-carrying-a-decision-into-the-genome) as written.
- **Either way the shape is the same**, so a reader and §7's `Source` links cannot tell the two apart. That is
  deliberate: it is what lets a compiled SDD and an authored one carry the same cross-references.

## 3. Rules that need reasoning

List every `Reasoning` rule. Example:

```markdown
| ID | Rule | Applied by | Inputs → Output | Where it runs |
|---|---|---|---|---|
| BR-07 | A refund request citing a defect qualifies when the description matches a known defect. | Agent | Request text, defect catalogue → qualifies (yes/no), reason | Agent `RefundTriage`, step 4; undecided → Action Center review |
| BR-08 | A write-off above the controller's limit needs the controller's approval. | Person | Write-off request, ledger extract → approved / rejected | Action Center task, Controller role, step 6 |
```

- **Applied by an agent:** give its output as a typed value. In `Where it runs`, name the path to a person when the agent can't decide.
- **Applied by a person:** in `Where it runs`, name the task and the role. In BPMN the task is a Human step, also listed in §6 Human Tasks; in a Case it is an `action` task whose Persona is that role.
- **No reasoning rules:** write `None. Every rule is deterministic.` Don't leave the section out.

## 4. Coverage

**Keep the source's rule IDs.** A source that numbers its rules (`BR-001`, `BR-F01`, `FBR-001`) keeps each ID verbatim, in every SDD that applies the rule. Only a source that numbers none gets `BR-01`, `BR-02`, … in source order across every home. A rule the design adds (a validation the example values imply) takes the next free ID and its `[DEFAULT]` or `[SME REVIEW]` marker. A decision-table row or reasoning row is the rule's definition; no separate register repeats it — so the definition carries the rule itself: the row's `Rule` cell reads `BR-12: a blocked vendor's invoice is rejected`, in the source's words, never the ID alone. A home's IDs skip the ones defined in another home; that gap is expected.

<!--skill-flavor:br-coverage-run:start-->
Before the ready flip, run the coverage check on every SDD file of the design, with the source the rules came from:

```bash
node "<SKILL_DIR>/scripts/br-coverage.mjs" --source "<PDD_PATH>" "<SDD_PATH>" [<CHILD_SDD_PATH> ...]
```

It fails a source rule ID no SDD line carries, a rule cited by its ID alone, an ID only the SDD has with no `[DEFAULT]` or `[SME REVIEW]` marker, a time limit a source rule states that no SDD line carries ([sdd-writing-guide.md](sdd-writing-guide.md) Writing Rules rule 12), an interface standard the source names that no SDD line carries (rule 13), and an SDD set with no Business Rules section. Repair each `FAIL:` line in its home and run it again until it prints `OK`; the SDD is not `ready` before. A source that is not a text file (a `.docx`, a `.pdf`), or numbers no rules, takes the same check by hand:
<!--skill-flavor:br-coverage-run:end-->
1. List the BR IDs extracted from the source.
2. List the BR IDs cited in each home from the [§1 table](#homes-per-template). All decision-table rows together count as one home.
3. Every extracted ID appears in exactly one home list, and no home cites an ID the extraction lacks.
4. Every time limit a source rule states ("72 hours", "7 calendar days") is on an SDD line outside Action Required, with its value.
5. Every interface standard the source names (X12 278, HL7 FHIR, SFTP) is on an SDD line outside Action Required.
