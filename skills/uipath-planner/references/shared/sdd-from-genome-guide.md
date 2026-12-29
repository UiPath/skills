# SDD From Genome Guide — the SDD written from a genome

An SDD is written from a genome once the genome passes its strict check: by `extract` or `edit` when the user or a caller asks for it ("Write the SDD"), and by `edit` again after every edit of a genome that has one. It holds every open question ([open-questions-guide.md](open-questions-guide.md)) and the design, in the template people know, the questions where the template places them. Whoever answers the questions reads it, without the genome. A genome with no SDD keeps its open questions in its Open Decisions, which the interview asks ([interview-guide.md](../interview/interview-guide.md)).

**Its readers review and run the solution:** the solution architect, IT, security, operations and the delivery lead, who sign off how it is built and run. They are not its builders: the builder reads the genome. The SDD is a design at the grain they review (§ Grain). The process itself, in business words, is the PDD's, when one is written ([pdd-from-genome-guide.md](pdd-from-genome-guide.md)).

**The genome is the source.** An answer, a change or a correction goes into the genome first, and the SDD is written again from it.

A genome designed from an SDD (one with a `Designed in:` line) keeps that SDD as its source. There this guide writes only the SDD's Action Required section (item 6).

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| the genome passed its strict check | — | this guide whole; [open-questions-guide.md](open-questions-guide.md) whole; [gap-markers-guide.md](gap-markers-guide.md); [pdd-from-genome-guide.md](pdd-from-genome-guide.md) § Steps and § Rules Are Copied Whole |
| the genome passed its strict check | the genome and every component genome it links are over about 300 KB together | [pdd-from-genome-guide.md](pdd-from-genome-guide.md) § A Genome Too Large for One Reader; [extraction-parts-guide.md](extraction-parts-guide.md) § Running in Parts |
| the genome passed its strict check | an SDD is written whole, or one of its body sections again | the template of each SDD item 1 names, in `assets/templates/`; [sdd-writing-guide.md](../design/sdd-writing-guide.md) Step 4 items 2, 5 and 8 |
| the genome passed its strict check | the genome's Data model objects table has an `Ontology:` line | [sdd-data-model-guide.md](../design/sdd-data-model-guide.md) rules 7 and 8 |
| the genome passed its strict check | a process genome | [scope-recommendation-guide.md](../design/scope-recommendation-guide.md) § Solution scope (Level 1 = Solution or user picked Solution (customize)) and § Solution overview SDD structure |

## Grain

1. **The SDD holds what its readers review, configure or see.** That covers:
   - the components and projects, and what each receives and returns;
   - how each application is reached, and with which account;
   - the queues, the records the work keeps, and their status values;
   - the assets, credentials, schedules and triggers;
   - each failure kind, with its attempts, its wait and its end;
   - the environments, security and tests.

   A name an operator configures or searches for is written: a queue, an asset, a status value, a file share, a package.
2. **The genome keeps what only its builder needs:**
   - UI substeps: screens, fields, buttons, waits for an element;
   - variable and argument names, and expressions;
   - log texts and line numbers;
   - field-by-field mappings, unless an operator maintains the mapping;
   - each attempt's mechanics beyond its count, wait and end;
   - the decided entries that change only how the build works (one Decisions Made row counts them, § Write the SDD item 2).
3. **Steps are business activities**, as [pdd-from-genome-guide.md § Steps](pdd-from-genome-guide.md) items 1–3 define and group them. When a PDD is written, its steps are these steps, under its numbers.
   - § 3's Step Summary has one row per activity. Its `Genome steps` column names the Workflow steps the activity covers, so the builder finds them. Its `Rules` column names the PDD's rules (`R<n>`) when a PDD is written, otherwise the SDD's own § 4 ids.
   - Step Details is written only for a design a reviewer must judge: a wait for people or another system, state kept between runs, a rule on concurrent runs. Each gets a paragraph or a short table, never its substeps; one heading may cover the activities a design spans (`Steps 2 and 4 — …`).
   - Action Required keeps the genome's step numbers ([open-questions-guide.md](open-questions-guide.md) Writing Rule 2): its items are answered into the genome.
4. **What the PDD states, the SDD names.** When both are asked for, the PDD is written first. When a PDD is written beside it:
   - § 1's objective and scope name the PDD's sections;
   - § 4 lists each PDD rule (`R<n>`) with the step and component that enforce it, and its validation where one applies;
   - § 8 Exception Handling refers to the PDD's exceptions and adds their design;
   - a message is named, never quoted: its text is in the PDD's Appendix A.

   Without a PDD, the SDD states each rule whole, in business words, as [pdd-from-genome-guide.md § Rules Are Copied Whole](pdd-from-genome-guide.md) writes it, and each message the automation sends by its subject and recipients.
5. **One fact in one place.** A list the genome repeats per step or per message (recipients, status texts, file names) is written once, as a table, and named elsewhere.

## Write the SDD

1. **One SDD per buildable project, laid out as `design` lays them out.**
   - **A component genome:** one SDD, `<slug>-sdd.md` beside the genome, from the template of its Build With skill:

     | Build With skill | Template |
     |---|---|
     | `uipath-rpa` | `rpa-sdd-template.md` |
     | `uipath-maestro-flow` | `flow-sdd-template.md` |
     | `uipath-maestro-bpmn` | `bpmn-sdd-template.md` |
     | `uipath-maestro-case` | `case-sdd-template.md` |
     | `uipath-agents` | `agent-sdd-template.md` |
     | `uipath-api-workflow` | `api-workflow-sdd-template.md` |
     | `uipath-coded-apps` | `coded-app-sdd-template.md` |

     A component built from its SDD already has one, named by its Interface; nothing is written for it ([genome-from-sdd-guide.md](../author/genome-from-sdd-guide.md) item 8).
   - **A process genome:**
     - a solution overview, `<slug>-solution-sdd.md`, beside the process genome;
     - one SDD per project, `<component-slug>-sdd.md` beside its component genome in `<slug>-genome/`, linked from the overview's Per-Project SDD Index; the RPA components of one flow share one RPA SDD, named after the first of them.

     The open questions of every component are in the overview's Action Required ([open-questions-guide.md](open-questions-guide.md) § Items).

     A component built by a skill with no template (a function, an IXP model, a connector) gets no SDD of its own. Its contract goes in the table its consumer's template holds for it.
   - **A large extraction** writes its SDDs once the whole genome passes its strict check. The lead agent writes the solution overview, and may give each per-project SDD to a subagent that reads this guide, its template and that component genome, run as the parts are ([extraction-parts-guide.md § Running in Parts](extraction-parts-guide.md) item 7).
   - **A genome over about 300 KB** with every component genome it links: the body is written from a PDD already beside it, the genome read by section, or else in parts as [pdd-from-genome-guide.md § A Genome Too Large for One Reader](pdd-from-genome-guide.md) writes the PDD's.
2. **Front matter, §2's decision blocks and the closing Action Required, where [sdd-writing-guide.md § SDD Skeleton](../design/sdd-writing-guide.md#sdd-skeleton) places them:**
   - **Document History:** one row per write, naming the verb.
   - **Planner Handoff:**
     - `Status: ready`: the genome exists, and its open entries are Action Required items, not a gate;
     - `Execution autonomy`: `interactive` when someone answers the run's questions, otherwise `autonomous`;
     - `Delivery model`: `unspecified` unless the request, or the run's own delivery-model answer, names it, since a genome names no platform;
     - `SDD scope`, and the solution rows for a process genome;
     - `Template validation`, as the template check sets it;
     - last, `| **Genome** | <relative path to the genome> · genome-sha256 <fingerprint> |` (item 4). This row tells every reader that the genome is the source.
   - **Decisions Made** (§2; its fixed rows are `design`'s): what the genome decides, one row each, the reason taken from the genome's own words:
     - each component's skill;
     - each `Decided:` split;
     - an implementation mode or package pin the Build With rationale states;
     - each decided Open Decisions entry that changes the design (a component, a queue, an application, a failure route) or a business outcome, in words, its genome id in the row;
     - last, when any are left, one row counting the other decided entries, which change only how the build works, and naming the genome's Open Decisions as their record.
   - **Recommended Scope** (§2): the genome's Components (or its one Build With product) as the recommendation.
   - **Action Required — SME Review Items** (after §12): [open-questions-guide.md](open-questions-guide.md).
3. **The body: each template section written from the genome section that owns its subject**, at § Grain, in the template's words for people. The genome's ids stay where a reader looks them up: criteria and Configuration Questions by number, entries as `D<n>`, and each activity's genome steps in its `Genome steps` cell.

   | RPA template section | Written from |
   |---|---|
   | 1 Solution Overview | Overview, and Actors and Systems. In Scope: the work built, by business activity. Out of Scope: the Source Map's `Not covered` and `Unused` rows and retired targets. Assumptions: each open reading, marked `[SME REVIEW]` |
   | 3 Solution Flow: Process Map | the business activities (§ Grain item 3), one node each; a process genome's Process Map. The As-is process map when the genome holds one |
   | 3 Solution Flow: Detailed Process Steps | the Workflow, grouped into business activities (§ Grain item 3); substeps stay in the genome |
   | 4 Business Rules; 5 Data: Value Mappings | Business Rules; § 5 Value Mappings takes each mapping of one value to another that an operator maintains or a reviewer checks, a rule's or a substep's |
   | 5 Data: Data Definitions; Data model; Data Fabric entities | Interface, the queues' item fields; the Data model objects; with an `Ontology:` line under them, a solution overview's fields and links listing ([sdd-data-model-guide.md](../design/sdd-data-model-guide.md) rule 7), and what [sdd-data-model-guide.md](../design/sdd-data-model-guide.md) rule 8 gives: the pending line or the entity table in the SDD that holds the Data model (a solution's overview, a single project's SDD), and in each project SDD of a solution the `Objects used:` line of the objects whose Written by or Read by names the component, with the line that points at the overview |
   | 6 People and Human Tasks: Human Steps | the Workflow steps a person performs or decides, with their actors from Actors and Systems |
   | 7 Systems and Integrations: Application Inventory | Target Applications or Actors and Systems, Connections, Credentials |
   | 8 Exceptions and Error Handling: Exception Handling; Error Handling | Error Handling, business exceptions to § 8 Exception Handling and system errors to § 8 Error Handling; the Transactional Shape's outcomes |
   | 9 Running the Solution | Deployment, Interface and the Triggers table |
   | 10 Testing and Acceptance | Acceptance Criteria, by number ranges and groups, never copied |
   | 11 Build Specification: Master Project Architecture; Project Structure; Queue Architecture | Components or Build With; the Transactional Shape; Queues |
   | 11 Build Specification: Implementation Mode; Packages | the Build With rationale, where it decides them |
   | 11 Build Specification: Credentials & Assets | Assets, Credentials, and the Configuration Questions by number |
   | 11 Build Specification: Deployment Environment; Environments (DEV / UAT / PROD) | Deployment; the environments themselves as decided when the build is prepared |
   | 12 Next Steps | preparing the build (optional) and building with `uipath-genome` |

   The other templates take the same subjects into their own sections.

   **What the genome leaves to the build** is written as its options, never as a pick of the SDD's own: a split with no `Decided:` line, the libraries' layout, the implementation mode, the packages, the template. Each option comes with what it requires and changes, and the line "Decided when the build is prepared". A section whose subject the genome does not have says so in one line; within a section, the rows the genome leaves to the build are named in one line, `Decided when the build is prepared: <rows>`, never one row each. A template instruction to add an Action Required item for a fact the source leaves out is met by the genome's own entry for that fact. The SDD adds no question the genome lacks: a missing one is a genome edit first.

   Length follows the content § Grain keeps, and the template-superset check passes ([sdd-writing-guide.md](../design/sdd-writing-guide.md) Step 4 items 5 and 8).

   An extracted genome's provenance stays in its Source Map. The SDD names the source once, in § 1, and nothing more of it.
4. **Fingerprint.** `node "<SKILL_DIR>/scripts/sdd-fingerprint.mjs" --genome "<GENOME_MD>"` prints the genome's fingerprint: the process genome and every component genome it links. It goes in the root SDD's `Genome` row once the genome is final; a per-project SDD's row names its component genome, `| **Genome** | <relative path to its component genome> |`, with no fingerprint. The strict check fails an SDD whose row no longer matches its genome.
5. **Written again on every write.**
   - `edit` writes again the sections the edit changed, and Action Required, keeping its answers ([open-questions-guide.md](open-questions-guide.md) Writing Rule 1), then the fingerprint.
   - A person's edit to any other section is a change request: `edit` "The SDD was edited: update the genome" ([edit-guide.md](../edit/edit-guide.md)). The genome takes the change, and the SDD is written from it again.
6. **A designed genome's SDD** keeps its body as `design` wrote it. After the genome is written and after every edit, its Action Required section is written again from the genome, holding:
   - the SDD's own items carried as entries, under the ids the genome gives them, a process genome's named with their component ([open-questions-guide.md](open-questions-guide.md) § Items), each naming the id the SDD's body marks it with where the two differ (`was D3`);
   - the SDD's items that touch no genome section, as the SDD wrote them, under their SDD ids;
   - the genome's Configuration Questions;
   - every entry the genome added.

   The SDD's fingerprint leaves this section out, so the genome's `Designed in:` line stays current. An SDD a component is built from is never written again: [genome-from-sdd-guide.md](../author/genome-from-sdd-guide.md) item 8. For a solution, the section is written into the root SDD only, holding every child's items; every child SDD stays byte for byte as `design` wrote it — no `## Action Required` section is added to a child.
7. **A client Word document** is made on request, as `design` makes one ([sdd-writing-guide.md](../design/sdd-writing-guide.md) § Client Word Document). It is for reading and sign-off: answers come back through the markdown, an interview or a reply.
