# PDD From Genome Guide — the process document written from a genome

A PDD is written from a genome once the genome passes its strict check, only on request: by `edit` ("Write the PDD"), or by `extract` when the request asks for one. It is the process owner's document: what the automation does for the business, who acts, the rules with every value, the exceptions and what people receive. How the automation does it stays in the genome; how it is built and run is the SDD's ([sdd-from-genome-guide.md](sdd-from-genome-guide.md)).

**The genome is the source.** An answer, a change or a correction goes into the genome first, and the PDD is written again from it.

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| the genome passed its strict check | — | this guide whole; [pdd-template.md](../../assets/templates/pdd-template.md); [open-questions-guide.md](open-questions-guide.md) § Items |
| the genome passed its strict check | an extracted genome (a Source Map with a step table) | [extracted-genome-guide.md](extracted-genome-guide.md) § Source Defects |
| the genome passed its strict check | the genome and every component genome it links are over about 300 KB together | § A Genome Too Large for One Reader; [extraction-parts-guide.md](extraction-parts-guide.md) § Running in Parts |

## What the PDD Holds

1. **Its reader** is the process owner or a business reviewer. That person has read neither the genome nor its SDD. Every sentence is one they could confirm or correct from their own work.
2. **The work:** who acts, what starts the work, what happens to each item and why, the decisions with their values, the outcomes, the texts people receive, the systems and screens people use, and the settings a business person changes. A decision a model or an agent makes, and what it decides from, is the work's.
3. **How the automation does it stays in the genome**, and in the SDD where the SDD designs it:
   - how it is built and run: platform services, projects, components, queues, frameworks, packages, versions, how many robots run it and under which accounts;
   - which records it reads and writes, and in what order;
   - how it formats, cleans, converts or computes a value, and field-by-field mappings;
   - UI substeps: screens opened, fields typed, buttons pressed, waits for an element;
   - retries and their counts, waits and timeouts, screenshots, logs and log texts, error and status codes, telemetry;
   - an agent's or model's instructions, and connector calls.
4. **What is not the process at all:**
   - acceptance criteria and test data, seeded or demonstration records;
   - environment values: addresses, accounts, URLs, folder paths, connection names. The PDD names the thing ("the refunds mailbox", "the input folder");
   - the Source Map.

   Business settings are not environment values: thresholds, code lists, statuses, schedules and recipient lists that the rules read are rule values.
5. **Only what the genome states.** A fact it lacks is asked in § Open Points, never inferred or filled in: a scope boundary, where a list is kept, what a change would take.

## Steps

1. **A step is a business activity**, one that a person in the work would name as done: the requests read, the refunds checked, the payments made. Steps run in the order the work runs and are numbered `1`… in the PDD's own series.
2. **The step inventory.**
   - **A process genome:** its Process Map stages.
   - **A component genome:** its Workflow steps, grouped into the activities that each end in one outcome a person would name.

   These are folded into the step they serve, never steps of their own:
   - a step that only moves or reads data inside the build: it writes or copies a record, loads a list, waits for a file or prepares a folder;
   - a step that only runs the automation: it takes the next item or marks it done;
   - closing the applications at the end of the run: one sentence on the last step.

   Signing in and opening the systems the items need, once per run, is a step of its own. A task a person does is a step of its own, with that person's role as actor.
3. **A run that works items one at a time has one loop:** the per-item steps, then "More <items>?", which leads back to the first step the run repeats for each item. When the run stops before the items run out is a rule.
4. **Each step holds:**
   - its actor: a role, or "the automation", never a robot account or a component;
   - the systems a person would name;
   - what happens to the item, in a few sentences;
   - each decision, with where each outcome goes;
   - the rules it applies, by number and name, never their text;
   - the messages it sends, by name;
   - its exceptions, by number.

   A step the automation runs names systems, never their screens' labels, fields or buttons. A person's step names the screen and the fields that person uses.
5. **The process map is one diagram of these steps,** in business words.
   - Its nodes are the steps, and the decisions that change what a person or the item gets.
   - A handler that catches the failures of many steps is drawn once, from an event node named for the failure, never with an edge from each step.
   - A component, a workflow or a genome step number is never a node.

## Business Words

1. **The build's own identifiers appear nowhere in the body.** This covers:
   - variable, argument and field names (`approvalOutcome`);
   - the codes the build routes or marks items by (`RefundStatus 3`);
   - workflow, project, component and store names;
   - error codes, line numbers and hashes.

   Write what each means: "the refund is marked failed" for `RefundStatus 3`.
2. **Genome ids appear in two places only:** § Open Points and Appendix C. A genome id is an Open Decisions entry (`D12`), a Configuration Question (`CQ4`), or a step's or an acceptance criterion's number. A Business Rules or Error Handling entry is cited by its section and the step heading it sits under (`§ Business Rules, Step 4: Check the refund, item 2`). The PDD numbers its own rules `R1`… and its exceptions `X1`…. Each keeps its number when the PDD is written again, since the SDD and the sections an edit leaves cite it (`R3`): a new one takes the number after the highest, and a removed one's number is not reused.
3. **Text a person sees that decides what they do is quoted as spelled.** That is an answer they choose, a field they fill, a subject they search for, a reason shown to them, or a status or title they act on.
   - A reason a step gives about the item ("no record found") is quoted.
   - A technical failure is described in business words.
   - Other screen text and every log line stay in the genome.
4. **Every text the automation sends people is quoted in full once, in Appendix A**, from the genome's Messages, Files and Reports and from the rule or failure that gives it. That covers a mail's subject and body, and a notification.
   - Each value the text inserts is named in braces.
   - Messages that differ only in an inserted value share one entry, with the values listed.
   - The step that sends a message names it, and says who receives it and why.
5. **Names people see in a system are written once, in Appendix B, under that system:** a workbook's sheets and columns, a folder's name, the rule that names an input file. Steps and rules use the business name ("the refunds workbook"). A value a rule tests, such as a keyword or a code list, stays in the rule.
6. **A component is named by what it does** ("the refund-payment automation"), never by its project name.

## Rules Are Copied Whole

1. **A rule is one business decision.** It is a check that passes or blocks the item, a route, an eligibility, a threshold, an order the work follows, or a policy on who acts or who receives. It holds:
   - every condition, in the order the decision tests them;
   - boundaries ("on or after", "200 or more"), exemptions and overrides;
   - each outcome;
   - every value: thresholds, list members, offsets, a formula with its rounding;
   - the reason text a person sees, quoted.

   A rule is never summarised.
2. **A statement is a rule when the item's route, its outcome or who acts on it changes with it.** When only how the automation gets there changes, it is the build's (§ What the PDD Holds item 3): how many tries it makes, what it logs, which folder or dialog it uses, which robot takes the item. A formula the decision tests stays in its rule.
3. **The settings a rule reads are written into it:** "configurable; today <value>". An environment value is "configurable" alone.
4. **Each rule has two levels.**
   - A row in § Business Rules' index: `R<n>`, its name and the steps that apply it.
   - Its own `### R<n> <name>` heading, holding the whole rule.
5. **Every rule the genome states is in the PDD or in Appendix C.** That covers every Business Rules bullet and every rule a Workflow substep states. Either it is a rule here, or Appendix C lists it with the reason it is the build's.

## Exceptions

1. **A business exception** states its step, what triggers it, what happens to the item, who is told and what they do.
2. **A system failure** is one line per outcome the business tells apart: what happens to the item, who is told and by which message, and how the work goes on, never how often or how long the automation tries first. Failures that end the same way share a line ("a system cannot be reached when the run starts").

## Changes and Limitations

The PDD describes the process the automation runs once it is built. For an extracted genome, that is today's process with the decided changes.

1. **§ Changes From Today's Process** has one line per change: today's behaviour, the change, the date it was decided and, when the genome records it, who decided. A change comes from one of:
   - a row of Decided that changes a business outcome;
   - what Differences from the Source makes different or does not rebuild, a ruled defect included, where a person notices it;
   - a Source Map `Requested change` row.

   A decision that changes only how the build works stays in the genome. An authored genome's today is the work as its Overview describes it, often done by hand: one short paragraph, then one line per change a person notices (who no longer does a task, what they receive instead). A genome that describes no today says so in one line.
2. **§ Known Limitations** lists what the process will not do at sign-off, the most serious first: a material entry still open that stops the work, and a behaviour kept as today that a person notices (Differences from the Source, what is kept although odd), in plain words, never as mechanics inside a rule. A kept behaviour names the date it was decided and, when the genome records it, who decided.
3. **The sign-off confirms both sections.** A change or a kept behaviour decided for the process owner is theirs to confirm there; one they reject comes back with the answers (§ Open Points item 7) and reopens its entry.

## Open Points

1. **Each open Open Decisions entry about the work** (§ What the PDD Holds item 2) is one item, whichever role its `answered by:` names:
   - its genome id;
   - the question, in business words;
   - for a choice, its options lettered, the one built now and the recommended one marked;
   - what happens until it is answered;
   - who answers.
2. **A configuration value a business person sets** is one line: a threshold, a schedule, a recipient list. The line gives today's default.
3. **The other questions are not listed:** the entries about how the automation is built or run (§ What the PDD Holds item 3: robots, accounts, packaging, environments) and the environment values. One line gives their count and names the SDD's Action Required, or the genome's Open Decisions when no SDD is written.
4. **The defects the rebuild fixes** (the SDD's block of that name) are one item: how many there are, that the process owner names any to keep as today, and where they are listed.
5. **A gap the PDD finds in what the automation does is a genome edit first:** two genome statements that contradict, an outcome or a recipient the genome leaves out, a message whose wording it lacks, how a failed item is done again. Each becomes an Open Decisions entry, written as [genome-questions-guide.md § Open Decisions](genome-questions-guide.md) writes one, with what the genome builds now as its default. The strict check runs again, and the PDD lists the entry under its id.
6. **Facts only the PDD asks for** are written `Not recorded` and asked here with no id: volumes, handling time, the owner's and contacts' names, service levels, data classification, who watches for failed or stuck items. An answer goes into the genome's Overview, and the PDD is written from it again.
7. **Answers come back in a reply or a review meeting**, never by editing the PDD. The PDD names no tool command. The delivery team applies them with `edit` "Apply the answers" or an interview: the genome takes them, and the PDD is written again.

## Write the PDD

1. **One PDD per genome**, `<slug>-pdd.md` beside it, from the template. A process genome gets one PDD for the whole process: its components are how the process is built.
2. **Document Control:**
   - one Version history row per write;
   - the `Genome` row: `<relative path> · genome-sha256 <fingerprint>`, the value `node "<SKILL_DIR>/scripts/sdd-fingerprint.mjs" --genome "<GENOME_MD>"` prints. It is the one line of build metadata in the PDD; a Version history comment says what changed, never the verb or the tool.
3. **Appendix C (Traceability)** is the coverage record:
   - each PDD step, with the genome steps it covers;
   - each PDD rule, with the genome rules and steps it comes from;
   - each genome rule and Error Handling entry that is not in the body, grouped by its reason ("how the build does it", "test data", "environment").

   Take the genome's items from a search of its sections, never from memory, so the coverage can be counted.
<!--skill-flavor:pdd-check:start-->
4. **Check:** `node "<SKILL_DIR>/scripts/pdd-check.mjs" "<PDD_PATH>"`. Repair each `FAIL:` line in the PDD and run it again until it prints `OK`. It checks the template's sections, the fingerprint, and genome ids, build identifiers and robots in the body.
<!--skill-flavor:pdd-check:end-->
5. **Then reread the body as its reader.** A sentence that only someone who knows the genome understands is reworded, or moved to Appendix C.
6. **Written again on every write of the genome.** `edit` writes again the sections the edit changed, the Open Points and the fingerprint. A person's edit to the PDD is a change request: `edit` "The PDD was edited: update the genome". The genome takes the change, and the PDD is written from it again.
<!--skill-flavor:pdd-word-copy:start-->
7. **A Word copy** is made on request: `node "<SKILL_DIR>/scripts/sdd-to-docx.mjs" "<PDD_PATH>"`. It is for reading and sign-off; answers come back as § Open Points item 7 states. On exit 2 (pandoc missing) or 3 (conversion failed) no copy is made: the markdown PDD is the deliverable, and the reply names the cause.
<!--skill-flavor:pdd-word-copy:end-->

## A Genome Too Large for One Reader

Write the PDD in parts when the genome and every component genome it links total over about 300 KB. An SDD already written from the genome at [sdd-from-genome-guide.md § Grain](sdd-from-genome-guide.md) holds the step inventory and the rules: with it, one reader writes the PDD, and reads the genome by section to verify each rule's values and each message's text.

1. **The lead agent reads and writes the shared parts:**
   - the Overview with its Before, During, After, Target Applications, the Process Map or the Workflow's step headings, Business Rules, Messages, Files and Reports, Error Handling, Differences from the Source, Open Decisions and Decided;
   - `names.md` in the working folder: every name the PDD uses for a role, system, status, outcome, message and business object, one per line. Under `## Wording`, each word the genome uses for how the build works, with the business words the PDD writes instead;
   - the step inventory (§ Steps): each PDD step with the genome steps it covers.
2. **One subagent per part,** each a run of steps of about 200 KB of genome, run as [extraction-parts-guide.md § Running in Parts](extraction-parts-guide.md) states. Each subagent reads this guide, `names.md` and its own genome steps. It returns the following and writes no shared section:
   - its steps, in the template's step form;
   - its rules, numbered `R<part>.<k>`;
   - the messages its steps send, in full;
   - its exceptions;
   - its Appendix C rows.
3. **Stitch:** number the new rules in step order, from `R1` or after the highest number a PDD written before holds (§ Business Words item 2), and merge two rules that state the same decision into the first, keeping every value of both. Then write the shared sections and Appendix C, and run the check.
