# Genome Component Kinds Guide

Content rules for the kinds of component and step most automations do not have, each section headed by its kind. The rules every genome follows: [genome-format-guide.md](genome-format-guide.md).

## Test Suites

**Test components are the one exception to "one component = one project".** Every test component of a process (a group of test cases over data rows for one business area) lives in a *single* test project, `<ProcessName>.Tests`, with one configuration for constants. Each group is a component with a row of its own: a `###` heading in the Workflow of a genome in one file, a component genome (Interface, rules, criteria) where projects have files of their own. Deployment counts one test project, and each group's Type cell names it. Never emit one test project per business area. A UiPath test project that is the whole source takes the same shape when it holds two or more groups: a process genome whose components are its groups, plus one shared component for the execution template and the helpers the cases share, which that project already holds. A single group is a component genome. The procedures the test cases of any other source share are a library component ([genome-format-guide.md § Two Levels](genome-format-guide.md) rule 6).

**The Type column of every test component** reads "Test-case group in project `<ProcessName>.Tests`", and the diagram nests the test components inside a subgraph for the test project.

**Test components** list one numbered step per test case — `N. **Test case: <title>**` — with the case's steps as lettered substeps and its assertions named in them; where the steps stay in the source, one line that says what the case proves. The Source Map's step table then has one row per case.

## Libraries

A **library** component lists one numbered step per public workflow, grouped by the screen (or stage) it acts on, in the order a user meets the screens. The steps are independent entry points the consumers invoke, not one execution, and a lead-in sentence says so.

## Coded Apps

A **coded app** lists one numbered step per screen, and per mode a screen switches between, with its sections, the fields each shows and leaves out, and the user's actions on it as substeps. The steps are screens a user opens, not one execution, and a lead-in sentence says so. What several screens or modes share is one step of its own, which each of them names. Such a step is how a field saves and how a submit is checked, a view of the data the screens read (with its joins, the row it keeps when several match and its order), a write, with what it changes and what is read again after it, or the look every screen is drawn with: each theme value (colours, fonts, radius, spacing) in each mode the app offers, the component kit its screens are built from, and the page frame around them.

## A Step Where a Person Decides

The step is always kept. **It carries the Decision Capture block its SDD or PDD holds, whole:** [genome-from-sdd-guide.md](../author/genome-from-sdd-guide.md) item 4. Where the source holds none, the step says what the person sees, which outcomes they choose from, by when, and what happens when nobody answers, and no block is made up. The block has this form, every field word for word, and names no task app:

```markdown
3. **{Human decision step}** (input: {data shown}; output: {the decision and its reasons}):
   a. {The person decides; the run waits for the outcome}
   **Decision Capture:**
   - Level {Reasoning capture / Light capture} · Surface {surface} · Reviewer {role} · Proposed by {agent, rule or score, or none} · Context {what the reviewer sees first}
   - Parts {Part: Proposal, Evidence shown beside it, Source; one per part}
   - Outcomes {Outcome: Recommended when {condition}, Reason required {always / on departure from the recommendation / never}; one per outcome} · Reasons {outcome: list ending in Other}
   - What would change it {questions} · Add a factor {allowed / not allowed} · Controls {controls that apply} · Stakes triggers {conditions or none} · Second review {who and when, or none}
   - Signals {signals} · Stored {fields} · Never stored {fields} · Usage statement {text}
```

## A Business-Rule Project

**A `uipath-rules` component writes its decisions as tables, not prose** — the SDD's block carried over: [business-rules-guide.md § 2c](../design/business-rules-guide.md#2c-carrying-a-decision-into-the-genome). A rule a table holds carries its ID at the start of its row's `Rule` cell, `BR-21: {the rule}`, repeated on each row that decides it, and a formula decision's at the start of its `Rule` line; a withdrawn one leaves its decision and stays under its step as `- Withdrawn: {why}. (BR-21)`.

```markdown
#### {DT1} — {decisionName}
**Hit policy:** {UNIQUE | FIRST | COLLECT}
**Inputs:** `{input}` ({string | number | boolean | date})
**Output:** `{output}` ({type and allowed values})
**Authority:** {policy, regulation or signing body, and what it governs — omit when the source states none}

| # | {input} | → {output} | Rule |
|---|---|---|---|
| 1 | {entry} | {output} | {BR_ID}: {the rule in the source's words} |

#### {F1} — {decisionName}
**Formula:** `{FEEL expression over the inputs}`
**Inputs:** `{input}` ({string | number | boolean | date})
**Output:** `{output}` ({type})
**Authority:** {policy, regulation or signing body, and what it governs — omit when the source states none}
**Rule:** {BR_ID}: {the rule in the source's words}
```

## Components Built from the SDD

A component whose build skill takes the designed SDD as its build input ([skill-mapping-guide.md § Build Skills](skill-mapping-guide.md#build-skills), "Built from the SDD"):
- its Interface names that SDD's path, relative to the genome, as the component's build input — the one path a genome body carries (Writing Rule 3);
- `uipath-genome` hands that SDD to the build skill unchanged, and the component is built from it, never redesigned.

## A Withdrawn Component

A component whose project is gone keeps its row, number and link, so what cites its steps still resolves: Skill `—`, its last cell `Withdrawn: {where its work went}`. In a file of its own, Components is that one line instead of the table. Every step, criterion and rule of it stays withdrawn in place, a step naming the step that now does its work (`7. Withdrawn: now component 14, step 31.`). It builds nothing.
