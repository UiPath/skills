# SDD Finalize Guide — SME Items and the Template Check

Two parts of Phase 3 of `design`, read from [sdd-writing-guide.md](sdd-writing-guide.md): its Step 3 and its Step 4 item 8. "Step N" and "item N" here are that guide's steps and its Step 4 items. Read this guide whole before Step 3.

## Resolve SME Review Items

Step 3 of the writing guide. Its numbered rules are the "Step 3 rule N" other guides cite.

Before finalizing the SDD (the skeleton is already on disk from Step 1), collect all `[SME REVIEW]` items. One item is one decision: the same gap marked in several sections is asked once. When the Phase 1 Step 10 interview ran, ask only the items whose answerer is one of the user's roles ([interview-guide.md](../interview/interview-guide.md) § Asking rule 1), and none the interview put to the user: an item not asked keeps its default, or is `blocking` when it has none (rule 5). Otherwise every item is asked. In autonomous mode, ask only the items with no defensible default (the candidates for `blocking`, rule 5), in one structured question; every other item stays in the Action Required table with its default applied. If there are any to ask:

> **Batching rule.** One item per question, with the item's own options (the default applied first) or its default named, within the caps of [SKILL.md § Prompt Budget](../../SKILL.md#prompt-budget). Items beyond one structured question take further ones, grouped by SDD section, waiting for answers between them. Never drop an item to fit a prompt.

1. Batch them into one or more structured questions. Example for 1-4 items:

> Before I finalize the SDD, these items need your input:
>
> 1. **<ITEM_NAME>** (<SDD_SECTION>) — <QUESTION>. Default: `<DEFAULT_VALUE>`
> 2. **<ITEM_NAME>** (<SDD_SECTION>) — <QUESTION>. Default: `<DEFAULT_VALUE>`
>
> You can answer each, accept all defaults by replying "use defaults", or skip specific items.

2. Update the SDD sections with the user's answers.
3. If the user partially answers or asks follow-ups, do one more round, within the round cap of [SKILL.md § Prompt Budget](../../SKILL.md#prompt-budget). After the last round, keep remaining unresolved items as `[SME REVIEW]`, apply each item's recorded default in its section, and proceed to Step 4.
4. Any items the user explicitly skips remain as `[SME REVIEW]` in the final file with their defaults applied.
5. **Classify every surviving item** `default-carried` (a recorded default is applied in its section — the normal case) or `blocking`. An item is `blocking` only when no defensible default exists AND one of these holds — the first four change the architecture, the fifth leaves the build nothing to build:
   - the source says the platform is self-hosted but not which one (Automation Suite or standalone), and a selected product's availability differs between them. An unknown delivery model with no such signal is `unspecified — assumed cloud`, default-carried ([product-selection-guide.md](../shared/product-selection-guide.md) § Constraint Gate);
   - an in-scope system has no access route the source or a default can supply (no API, no UI and no file interface known);
   - the source's scope statements contradict each other and Level 0/1 could not resolve them;
   - the user rejected the Level 1 recommendation without choosing an alternative;
   - the build cannot finish without it and cannot get it itself: only a person has the answer or the material (an outside system's interface contract, a data schema or a policy value nobody supplied, access nothing names), and the design has nothing to build in its place.

   `resolve at build` is a default only for what the build looks up or creates in the tenant by itself: an identifier or folder of a resource that exists, the schema of a deployed resource, a resource the SDD specifies fully enough to create. An item the build would have to take back to the business or the tenant's owner is `blocking`, however it is worded. Never give an item a default to keep the SDD `ready`.

   An access *detail* that is unknown (a mail protocol, an API version) takes its default and is default-carried. An item answered with "use defaults" stays `[SME REVIEW]`, default-carried: a default nobody with business knowledge confirmed is still a gap. Record the class in the Action Required section (Step 4 item 4). Blocking items keep the SDD at `Status: draft` (Step 4 item 9).
6. If there are zero `[SME REVIEW]` items, skip this step entirely.

This step runs in BOTH Autonomous and Interactive modes — it is a hard blocker to producing a complete SDD. A caller's design request asks nothing here: every item keeps its default and class, and `blocking` items go to the caller in the result ([caller-request-guide.md](caller-request-guide.md) § The Run).

## Template-Superset Check

Step 4 item 8 of the writing guide: mandatory before the item 9 ready flip.

After writing each SDD file, re-read it and extract every H2 (`## `) and H3 (`### `) heading. Compare against the template's Table of Contents and required subsections. The generated SDD's heading set MUST be a superset — extra subsections are fine, missing template sections are an SDD defect. A template heading is not required when the template itself makes it conditional:
- an alternative the design did not pick ("Generate EITHER Option A OR Option B — delete the other");
- a subsection whose own note sets a condition that does not hold ("Include only when…", "omit when…", "Master Project only").

A subsection the template repeats per sub-project ("repeat this section per sub-project") may sit one heading level deeper. Every other template H2 and H3 is required, and two H4s with them: an RPA SDD's §11 Project Structure always carries `#### Project Mode Decision` (its nine-column table, one row per project) and `#### Recommended Structure`, for a Single Project too;
`scope-check.mjs` fails one whose Project Mode Decision is missing or compressed.

**A Case Management SDD** is first run through `node "<SKILL_DIR>/scripts/case-sdd-check.mjs" "<NAME>.md"` (a `*.draft.md` takes `--draft`); each `FAIL:` line is a defect in the file: repair it in place and run it again until it prints `OK`.

**A template whose Validation footer holds a conformance checklist, or names the guide that holds one,** is checked against it in the same pass, after the headings:
1. **When:** against the written file, before the `Status: ready` flip, in every mode.
2. **Who:** a read-only subagent when the host has one — it returns the PASS/FAIL table and the parent edits; otherwise inline, in the transcript.
3. **How:** read the written file once. Answer every item PASS or FAIL with one verbatim quote from the file — the line that violates (FAIL) or the line that satisfies (PASS). Judge structure by the role and position of a block (which heading level, which table, which column), not by prose wording.
4. **Repair:** fix every FAIL with a targeted edit, then answer only the failed items again — at most 3 rounds, then stop and present what remains.

`Template validation: passed` needs every heading present, every checklist item PASS and `br-coverage.mjs` printing `OK` (below).

The SDD's own Table of Contents then lists exactly the H2 sections the SDD has: an omitted conditional section leaves no entry behind.

**Wording check, in the same pass.** Re-read every section below `<!-- planner-sdd-body:v1 -->` for a sentence that says how a UiPath product behaves, is configured, is laid out on disk or is commanded, beyond the template's own instructions. Reword each as what must hold, move it to Build Assumptions, or delete it ([sdd-writing-guide.md § Writing Rules](sdd-writing-guide.md#writing-rules)). Then check each property claimed of a run against the inventory once more (Writing Rules rule 4), and that every per-item rule sits inside its loop (rule 8).

**Consistency check, in the same pass.** Every step name, rule ID, exception ID and decision reference (`D3`) in the body names the one place that defines it, and means what that place and the source mean by it: an exception the PDD defines keeps the PDD's trigger and handling. Every route in the diagram matches the inventory, the human-step section and the tests. Every step, rule and exception of the source appears. Fix each mismatch where it is wrong, never by deleting the reference. `Template validation: passed` records that the sections are present, worded this way and consistent; it never certifies that a product can do what a Build Assumption names.

For any missing required H2:
1. Regenerate that section from the template + Phase 1 extraction data + Phase 2 architecture.
2. If the template's contents for that section depend on a Phase 1 / Phase 2 input that is genuinely absent (e.g. §4 Business Rules but the PDD has zero rule signals), emit the section with the [sdd-writing-guide.md § SDD Skeleton](sdd-writing-guide.md#sdd-skeleton) line for it (`None. The source states no business rule.`). With that line, add an `[SME REVIEW]` item asking the user to supply any.
3. Never silently drop a section.

**Business rules, in the same pass.** Run `node "<SKILL_DIR>/scripts/br-coverage.mjs" --source "<PDD_PATH>" "<SDD_PATH>" [<CHILD_SDD_PATH> ...]` on every SDD file of the design ([business-rules-guide.md](business-rules-guide.md) § 4); each `FAIL:` line is a rule lost, cited by its ID alone or renumbered: repair it in its home and run it again until it prints `OK`. `Template validation: passed` needs it, in every template. A source that is not a text file takes the guide's check by hand.

Every template: a source with no dedicated rules section still holds rules (remarks, step descriptions, screenshots — the PDD analysis guide's "Embedded business rules"), so zero extracted rules is a regeneration trigger, not a finished section.
