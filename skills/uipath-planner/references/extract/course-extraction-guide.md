# Course Extraction Guide — a genome whose steps stay in the source

`extract` writes such a genome when an export or finished projects hold the steps and whoever builds from it reads them there ([SKILL.md § Where the Steps Stand](../../SKILL.md#where-the-steps-stand)): a migration, a test suite of another framework or a refactor of UiPath projects that goes on to its build. The genome holds the course of each process in a few steps, and everything else every genome holds: each rule, message and failure, how it is set up on UiPath, what was decided. One list of questions comes before it and the user's approval after it; the build then writes into it where each part stands. This guide replaces [extract-guide.md](extract-guide.md) for that run.

A **rendering** is the text a script writes of one object's steps: the framework pack's script for an export, `source-reading.mjs` for UiPath projects.

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| start | — | the [template](../../assets/templates/genome-template.md), whose placeholders say what each section holds; [genome-format-guide.md](../shared/genome-format-guide.md) § Writing Rules and § Platform Dependencies; [genome-questions-guide.md](../shared/genome-questions-guide.md) § What settles an entry and § What no single step shows; [genome-approval-guide.md](../shared/genome-approval-guide.md) |
| start | the run is unattended ([SKILL.md](../../SKILL.md) Critical Rule 9), or an answer will sit with somebody else | [genome-questions-guide.md](../shared/genome-questions-guide.md) § Open Decisions and § Ambiguity Marker |
| start | another framework's export | [source-frameworks-guide.md](source-frameworks-guide.md) § Other frameworks — the framework migration pack, then the pack's README § Frameworks and the framework's source guide whole |
| start | UiPath projects | [uipath-source-guide.md](uipath-source-guide.md) whole; once the inventory is printed, the § Signals sections of what it holds, in [uipath-rpa-signals-guide.md](uipath-rpa-signals-guide.md) and [uipath-non-rpa-signals-guide.md](uipath-non-rpa-signals-guide.md) |
| start | UiPath projects, and `source-reading.mjs` does not run on this host | [reading-without-the-script-guide.md](reading-without-the-script-guide.md), items 1–4 and 8: the workflow file itself is then the rendering |
| start | the user names the folder it runs in, or the bindings name one the signed-in tenant has | [uipath-deployed-state-guide.md](uipath-deployed-state-guide.md) |
| the source is read | it holds test cases, or a library, a coded app or a business-rule project comes out of it | [genome-component-kinds-guide.md](../shared/genome-component-kinds-guide.md), the sections of those kinds |
| the source is read | two or more projects come out of it | [process-genome-sections-guide.md](../shared/process-genome-sections-guide.md) § Handoffs and § Deployment |
| the source is read | work items go into an Orchestrator queue | [transactional-cases-guide.md](../shared/transactional-cases-guide.md) § Item state beyond the queue |
| the source is read | how the items are divided between projects may change | [transactional-shape-guide.md](../shared/transactional-shape-guide.md) § Rules, rules 1–4 and 8 |
| Step 2 | the request asks what could be better than today, or to clean it up | [refactor-hotspots-guide.md](../shared/refactor-hotspots-guide.md) § Hot spots |
| Step 2 | a refactor, or a part goes to another product than the source guide's § Component Detection gives | [refactor-targets-guide.md](../shared/refactor-targets-guide.md) whole; [platform-availability-guide.md](../shared/platform-availability-guide.md), the rows of the products offered |
| the first suspected source defect | — | [defect-verification-guide.md § Two passes](../shared/defect-verification-guide.md) |

## Steps

### 1. Read the source

- **Another framework's export:** run the pack's script as the source guide says, into a scratch folder outside the source.
- **UiPath projects:** `node "<SKILL_DIR>/scripts/source-reading.mjs" read "<SOURCE_ROOT>" --out "<WORK_DIR>"` writes the readings and prints the inventory. Of a large data file or sheet it shows the first rows and says so: open the file for the rest where a rule or a table rests on it.

Then read the rendering of every object a run reaches, whole and yourself: the questions and the rules come out of the steps, which a helper's summary leaves out. What the source guide says a genome or its Source Map holds is what the new automation has to do. A value a rendering does not show is read from the source itself, the way the source guide gives, before it is relied on; secrets stay masked. A file beside the source that explains it (a README, an instruction file) is evidence for the purpose and for how failures are handled, never for a step.

**Larger than two builders hold:** renderings of the reached objects above about 500 KB for a context of 1M tokens, in proportion for a smaller one. Say so and recommend a genome with the steps in full ([extract-guide.md](extract-guide.md)), since a source of that size is built in parts, which work from the genome's steps. The user decides; an unattended run takes the recommendation.

### 2. Ask everything in one list

One message, before anything is written: every question the rebuild needs a person for, in the words of the people who do the work, each with what the source shows and what you would do. Send it and end the turn, unless the run is unattended: a genome written on defaults is written twice. It opens with one line on what you will write: what the automation does, every rule and how it is set up, the steps staying in the source, unless somebody has to study or sign off each step; and that the user approves it before anything is built. It replaces the interview and the build's configuration questions. Six kinds of question:

1. **What people do around the automation.** Who or what makes each file, mail and record it reads; what people do with each one it writes or sends; what they do by hand with an item it skips, refuses or fails; who else reads its files, queues and tables. The source shows the automation's side only, so each of these is asked, also where a likely answer suggests itself. Of a test suite: who starts a run and when, what a red case makes them do, who reads the evidence.
2. **What the source leaves open.** An automation or file it uses and does not hold, an empty setting, the accounts, the form of an input nobody supplied. And what starts each process in daily use: a time, an item that waits, a person, or the end of another process, then also after one that failed. This is asked also where the user starts the first runs by hand or somebody else sets up the schedule: a time is only set up, while a start that follows another process is built.
3. **What looks wrong or odd.** Checked in the source itself first ([defect-verification-guide.md § Two passes](../shared/defect-verification-guide.md)), then asked with what it does to one real case. Under a request to do what it does today it is asked too, and what you would do is keep it: that request chose today's behaviour, and does not show that its writer knows this case. You suggest a change only where UiPath cannot do the same, or where the request asks what could be better. What the texts say wrongly counts too.
4. **What no single step shows:** the runs of [that section](../shared/genome-questions-guide.md#what-no-single-step-shows), and what each leaves behind.
5. **How it is set up on UiPath, where the source and the request do not settle it.**
   - The kind of each project and its expression language, how each application, mailbox and file is reached, where work items, settings and credentials live, what a construct with no counterpart becomes, what replaces a step of today that UiPath's rules would not build (a database statement put together from values, a password in a file).
   - How a control is found is no part of this and is not offered: the build makes every locator of the source a target in the Object Repository, one kept in a settings file included, and evaluates none with a script in the page. Only a user who asks by themselves to go on editing the locators keeps them as settings.
   - A part nothing in the new automation will use is not built: one the source calls nowhere, or only from a step the answers replace, a shared one included. Name it among what is dropped; whoever knows another caller says so.
   - The source's processes and libraries stay as they are cut, except where several libraries drive one application: ask whether they become one, named after it, and recommend it, since its screens and selectors then stand in one place. Work that two or more of the projects do the same way becomes a library they all install when it is more than one or a few activities ([genome-format-guide.md § Two Levels](../shared/genome-format-guide.md) rule 6): reading and checking the settings, a mail about a failure built from rules of its own, filling and reading the fields of a work item that one project adds and another works. Propose it by name also where the request lists the projects: the build adds no project the approved genome does not name, and otherwise writes such work into each of them, where every later change has to be made as often.
   - A refactor: which product runs each part ([refactor-targets-guide.md](../shared/refactor-targets-guide.md)), what runs today and need not come back, what two parts do twice; how the new one takes over: first beside the old one without writing anything, with a comparison of the two and one test write, or at once (recommend the first when it writes to a system of record or reaches people and no test environment holds data like production's); how a run tells its owner what it skipped or failed; which account a connection signs in with that is a person's today. An input or output another party reads changes only on the user's word.
   - Where the request asks what could be better, each hot spot found is a question with the source's shape among its options. Otherwise say in one line that the user can ask for that.
6. **What the build needs** (Conditions of the Build): where the robot will run (Automation Cloud, Automation Suite and its version, standalone Orchestrator), which decides the products and connectors to choose from; the Robot version of the machines, which decides the .NET version the projects may target (`net8.0` when nobody knows); the package versions, the latest stable ones unless the team holds to others; the folder for the projects; what it may create in the tenant; the applications it can reach, and whether it may run the robot on them and with which data, since a run changes data there. Then:
   - for a website, a web service or a desktop application nobody can reach from here, whether the build may make a stand-in for it (not for SAP GUI, a terminal, a remote desktop or an application whose controls are known only by pictures or by positions, on the screen or in the window's tree), a small program on this machine written from the old automation, and either run a copy of the new one on it that reaches nothing real, or only try whether its selectors find the controls (recommend the run where nobody will try the finished automation on a test copy of that system before it works on real data, and the selectors alone where somebody will: a run also finds steps and failures handled wrongly, takes far longer, and like the other says nothing about the system as it is today; it opens windows on this machine, the log lines of its runs, with invented data, also go to the Orchestrator this machine's robot is signed in to, and for a website the browser needs the UiPath extension), asked for every such system, also when the request says that it can't be reached;
   - when the old automation stops: before the new one starts, or after both ran side by side for a while, which takes something that keeps them apart (an input, a queue, recipients or an account of the new one's own);
   - other documents about the process, and the team's preferences file.

What the source, the request or a document the user gave settles is no question. The build is ready to start only when every question is answered: answers are checked as § What settles an entry states, and what they or the writing raise is asked again.

### 3. Write the genome

`<slug>-genome.md` from the template, named by the source's solution or process, in the folder the user named or else the working directory; of several components the process genome and a file for each ([genome-format-guide.md § Two Levels](../shared/genome-format-guide.md) rule 1a), in one message. Write for somebody who has never seen the old automation:

- **The Workflow of each component is a few numbered steps,** under `**Steps:** the course only; …`. How a step is carried out, and how a control is recognised, stay in the source. A test suite has one numbered step per test case, in a line that says what it proves.
- **Every rule once,** with its condition, its boundary, its rounding where it computes, what follows, and the text it gives. Texts that people read or search for (subjects, messages, failure texts, file names, column headings) are spelled as in the source. A choice the code makes and nobody would guess (which of two rows wins, what an empty value counts as, what the errors a handler takes are) is a rule too, where it decides what comes out.
- **A value that differs between environments is a Configuration Question,** also where the source has it typed into a step: addresses, paths, shares, mailboxes, recipients, the names of queues and credentials.
- **A rule that comes out otherwise than in the source is the user's decision;** without their answer it stays as the source has it, also where it looks like a mistake. Differences from the Source names each, with what is kept although odd and what is not rebuilt.
- **Acceptance Criteria are the cases a person can try on the finished automation,** taken from the source, its tests and the answers: the plain good one, each outcome a rule or a failure leads to, and each case an answer decided, with what the run then leaves. The build gives each one a result.
- **A line that rests on neither the source nor an answer** ends with `*[Inferred: D<n>]*`, and Open Decisions holds its question.
- **The Source Map** holds its contract rows and one row per step with the objects that carry it out ([extracted-genome-guide.md § Source Map](../shared/extracted-genome-guide.md)); the build reads the rest of each object's facts from the source. Where the steps are the course only, the table needs the columns Step, Source objects and Notes.

Then go through the renderings once more, object by object, and correct the file where a rule, message, file or failure path is missing or different, and through the file, where a statement stands in no rendering and in no answer. Run [SKILL.md § Check](../../SKILL.md#check).

### 4. Approval and hand-over

[genome-approval-guide.md](../shared/genome-approval-guide.md).

## Steps Written In Later

"Write the steps in" on a genome whose Steps line says the course only, asked for before a build by people who sign off each step, or afterwards for documentation or a process map. [extract-guide.md](extract-guide.md) on the source the Steps line names, or, once `Built` carries a date, on the finished projects, into the same files. Of that guide, Steps 2, 4 to 6, 8, 11 and 12 alone: its questions (Steps 1 and 10) are about a rebuild, and nobody asked for one.

- **The source says what is done.** Where the genome differs from finished projects, the projects count, and the closing message names the difference.
- **The genome settles what the source cannot show:** the purpose, what people do before and after, why a rule exists, which oddities stay on purpose. Its Decided rows are the user's answers: never asked again.
- **The numbers stay:** the detail of a course step goes under it as substeps, a step the course did not name takes the next free number where it runs, and rules and decisions keep theirs. The Steps line then reads `in full`, and what stands about the old automation stays: its Source Map, with the finished projects' version in a row of its own, and the Record of the Build.
