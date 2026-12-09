# What a genome holds

[Working with UiPath genomes](../working-with-uipath-genome.md)

**Goal:** know what each part of a genome is for, so you can review one and say what to change.

## Why a genome

An agent asked to build an automation straight from a request has to guess what you meant, and its guesses end up in code, where nobody reviews them. A genome puts one reviewed document between understanding and building:

1. The agent writes down everything it understood, in plain words.
2. You read it, correct it and answer what it could not know.
3. The build follows it and is judged against it, criterion by criterion.

A wrong reading is then fixed in a text file before the build, not found after go-live. [Why it holds up](why-it-holds-up.md) lists what else this buys.

## The sections

A genome is a PDD (process definition document) and an SDD (solution design document) in one, written for the agent that builds it. When a solution design was agreed first, the genome is written from that design and names it. A person reviews it, so it is in plain words, with no activity or variable names, and file names only in its Source Map. An agent builds from it, so every section is there for something the build does:

| Question | Sections | What the build does with them |
| --- | --- | --- |
| What it is | Overview, Target Applications | Machine setup and network access go to the open items |
| How it is built | Build With, Platform Dependencies, Interface, Configuration Questions | Each part goes to its UiPath skill; the resources it declares and hands over (queues, assets, credentials, triggers, connections) are one table per kind, with how and where it runs; the open values are asked before anything is written |
| What is still to decide | Open Decisions | Asks the business outcomes and the missing material nobody has answered, and reports the other open entries as not confirmed |
| What it does | Workflow, Business Rules, Error Handling, Transactional Shape | Builds each step, rule and failure handler; asks how to split work done item by item |
| When it is done | Acceptance Criteria | Gives each numbered criterion a verdict in the completion report |
| Where it came from (extracted genomes only) | Source Map | Carries the UI targets and test data over from the source. In a genome of several projects whose rebuild changes the source's shape, its as-is process map draws the source as it runs and marks what each part becomes: a project, part of another, or not rebuilt |

One project gives a **component genome**, a single file named `<name>-genome.md`. Two or more projects give a **process genome**: that file then holds the process map, the handoffs between the projects and the deployment, and each project has its own component genome in the folder `<name>-genome/` beside it.

Two excerpts from the genome of [a small run](why-it-holds-up.md#what-a-run-looks-like), as written.

**A step** is behaviour: what goes in, what comes out, and each sub-step in order.

```text
8. **Look up the sleigh** (input: the request's Item Number; output: build year, model code, sleigh number, description, production date, delivery date):
   a. Accept the registry's notice when one is shown — Sleigh Registry library, Close Notice
   b. Search the Item Number — Sleigh Registry library, Search Sleigh No
   c. Close the result message — Sleigh Registry library, Close popup; when it fails with a detail that contains `There is no data`, apply the no-data rule (Business Rules, Step 8)
   d. Open the sleigh's details — Sleigh Registry library, Open Sleigh Details
   e. Read the six values — Sleigh Registry library, Get Data
```

**An acceptance criterion** is specific enough to test.

```text
6. Given a request whose sleigh number the registry knows, the Sleigh Case List gains exactly one row with Created On as today's UTC date in month.day.year form, the sleigh number, description, model code, build year, production date and delivery date as the registry shows them, and Requested By as the sender's address.
```

A genome extracted from an existing automation also writes down each bug it found in the source, at the step where it acts ([Source defects](existing-automations.md#source-defects)).

## Read one, top to bottom

The fastest way to learn the format is to read a small genome in the order it is written. This one was written from a single paragraph, the one [A first run](first-run.md) starts from:

> Every weekday at 07:00, download the euro foreign exchange reference rates the European Central Bank publishes, keep the rates for USD, GBP, CHF and RON, and e-mail them as a table to finance@contoso.com. If today's rates are not published yet, try again every 30 minutes until 10:00, then e-mail finance that they are missing.

Each section below says what it is for and what to check when you review it.

**Overview** says what the automation is for and how a run goes, in a few paragraphs. Check that it describes your process. Here the agent looked up when the rates are published, found that the request could not work as written, asked, and wrote down the answer:

```text
The ECB publishes each working day's rates at about 16:00 CET and publishes none on TARGET closing days. At 07:00 the rates finance expects are therefore those of the previous ECB working day.
```

**Target Applications** lists every system the automation reads from or acts on, with how it is reached. Check that none is missing and none is wrong.

**Build With** says which UiPath skill builds which steps, and why. Check the reason, since it is where the product choice is made:

```text
| 1–7 (whole process) | `uipath-rpa` | One unattended process: an HTTP download, XML reading, a date calculation, timed waits and a mail sent through an Integration Service connector activity. An RPA process on a serverless robot holds all of that in one project. A Maestro flow is only for coordination one run cannot hold, and nothing here outlives the run. An API workflow is meant for short runs, and this one can wait up to three hours. |
```

**Platform Dependencies** lists what the automation needs in Orchestrator and Integration Service: assets, credentials, queues, connections, triggers, one table per kind. Whoever deploys reads this.

**Interface** says what the automation takes in and gives back: arguments for a process, public workflows for a library.

**Configuration Questions** are the values the build needs and somebody must set. Each has a number that never changes, a kind and a default:

```text
1. Which mailbox or mailboxes receive the rates e-mail and the missing-rates notice? (setting; default: finance@contoso.com)
3. Which mailbox sends them, signed in through the connection? (setting; default: none)
5. Which currencies are kept, and in what order are they listed? (constant; default: USD, GBP, CHF, RON)
```

- A **setting** differs between environments (test, production), or must change without a new version. The build asks where settings are kept.
- A **constant** is the same in every environment, and changing it changes the automation.
- A default of `none` means the automation cannot run without an answer. The build asks it; a setting left open is built empty, and the run stops on it. Question 3 above is one.

**Open Decisions** are the choices the description leaves to a person. This is the section to read most carefully:

```text
1. When one of the kept currencies is absent from the published file (the ECB has suspended a currency before), what is sent? (business outcome; answered by: the process owner; builds now: the rates e-mail with the currencies found, plus a line naming each absent currency; instead: the missing-rates notice, as if the day's rates were not published; instead: the rates e-mail with the absent currency's row reading "not published") — step 4, Keep the four currencies
```

Read an entry in four pieces:

1. **The question**, which nobody stated and the agent would otherwise have to guess.
2. **Its tier and its owner** (`business outcome; answered by: the process owner`): how much a wrong guess costs, and who decides.
3. **What is built until someone answers** (`builds now:`), then each alternative (`instead:`). The build never has to guess: until someone answers, it builds what the entry says. For missing material, that can be a placeholder or a stop.
4. **Where it acts** (`step 4`), so you can read the step it changes.

[Answer the open questions](answer-the-open-questions.md) explains the tiers and how to answer.

**Workflow** is the automation step by step. Each step names what goes in and what comes out, then its sub-steps in order. A line the agent had to infer carries a mark that names the decision asking about it:

```text
4. **Keep the four currencies** (input: the list of currency and rate pairs; output: the rates table and the list of absent currencies):
   a. From the list keep only the currencies Configuration Question 5 names, in its order: USD, GBP, CHF, RON.
   b. Keep each rate as the text the file carries (for example 1.0989, 0.83305, 0.9233, 5.3482), with no rounding or recalculation.
   c. Each configured currency missing from the file goes into the list of absent currencies. *[Inferred: D1]*
```

`*[Inferred: D1]*` means: this line is the agent's reading, and Open Decisions entry 1 asks you about it. Once the entry is decided, the mark goes.

**Business Rules** holds the decisions the steps make about the work: what changes where an item goes, its outcome or who acts on it, such as a check that rejects an item, a threshold or an eligibility. Each sits under the step where it acts, and the rules that hold throughout under General. A condition that only changes how a step does its work is a sub-step of that step instead.

```text
### General
- Each run sends exactly one e-mail to finance: the rates e-mail or the missing-rates notice, never both and never more than one.
```

**Error Handling** says what happens when a step fails, again under its step:

```text
### Step 3: Download the daily reference rates
- The download fails (no connection, timeout after 60 seconds, an HTTP error) or the file cannot be read (no rate date, malformed content): the check counts as "not yet published". The run waits for the next check as in step 3d and keeps the last error for the missing-rates notice. A failure does not stop the run.
```

Check these against how the process behaves on a bad day, not a good one.

**Transactional Shape** matters when the automation works items one by one (invoices, rows, mails). It then describes the unit of work, how items are produced and consumed today, and the ways the work can be split, and the build asks you which split to use. This automation has no items, so the section says so:

```text
Not transactional: the run is one unit of work. One file is read and one e-mail is sent per run, and the four currencies are rows of that one e-mail, not items worked on their own.
```

**Acceptance Criteria** are the definition of done, numbered and specific enough to test. The build gives each one a verdict:

```text
8. Given a file with the expected rate date but no RON rate, the rates e-mail lists USD, GBP and CHF, plus the line "Not published by the ECB for {rate date}: RON".
```

Criterion 8 tests what Open Decisions entry 1 builds now. If you decide entry 1 differently, the agent changes step 4, the criterion and the e-mail text together.

**Source Map** is present only in a genome extracted from an existing automation. [Existing automations](existing-automations.md#what-an-extracted-genome-adds) covers it.

## The files you will meet

| File | What it is | Written by | What you do with it |
| --- | --- | --- | --- |
| `<name>-genome.md` | The genome | `uipath-planner` | Review it. Ask for changes in plain words |
| `<name>-genome/` | One genome per project, when there are several | `uipath-planner` | The same |
| `<name>-sdd.md` | The same automation as a solution design for people, ending with every question still open. Written when you design from a process document, when you extract to document an automation in a session you take part in, or when you ask for it. With several projects, `<name>-solution-sdd.md` sits beside the process genome, holding the questions, and each project's SDD sits beside its genome in `<name>-genome/` | `uipath-planner` | Share it. Write answers after each `Answer` |
| `<name>-readiness.md` (optional) | The build's own questions and tasks, with the answers so far and the decisions still open | `uipath-genome`, with "Prepare the build" | Fill it in with the engineer and the system owners |
| A preferences file (optional) | Your team's standing answers and development standards | You, from the planner's `preferences-template.md` | Give it once ([Write a preferences file](preferences-and-standards.md)) |
| The projects | The automation itself | Each product's UiPath skill, through `uipath-genome` | Run, check, deploy |
| `<name>-handoff/` | The completion report, the setup steps for the target environment, and what is still to check on the real applications | `uipath-genome` | Read its `README.md` first ([After the build](after-the-build.md)) |

## Words used in these guides

| Word | Meaning |
| --- | --- |
| Acceptance criterion | One numbered, testable statement of done. The build gives each a verdict |
| Component genome | The genome of one project |
| Configuration Question (`CQ3`) | A value the build needs, with its kind (setting or constant) and its default |
| Hand-off folder | `<name>-handoff/`, written by the build: the completion report and everything the person who deploys needs |
| *[Inferred]* | The mark on a line the agent had to infer. It names the decision that asks about it: `*[Inferred: D3]*` |
| Interview | The agent asking you the open questions in the chat, a few at a time |
| Live healing pass | The check of a finished build against the real application, and the runs that fix what fails there |
| Open Decision (`D3`) | A choice left to a person, with who answers it and what is built until then |
| Owning skill | The UiPath skill that builds one kind of project: `uipath-rpa`, `uipath-maestro-flow` and the others. Build With names it per step |
| PDD | Process definition document: the process as people do it. It is input; the agent never writes one |
| Preferences file | Your team's standing answers and development standards, given once |
| Process genome | The genome of an automation with several projects: the map, the handoffs and the deployment, with one component genome per project |
| Readiness file | `<name>-readiness.md`, written by "Prepare the build": the build's questions and tasks, and the decisions still open |
| Refactor review | The agent's look, on request, for places the rebuild may be better shaped than the source, discussed with you before anything changes |
| Ruling | Your decision on a source defect: fix it, or keep the source's behaviour |
| SDD | Solution design document: the automation as a design for people, ending with the open questions |
| Source defect | A bug found and verified in the source of an extracted genome |
| Source Map | The section of an extracted genome that says where each step came from and what was left out |
| Transactional Shape | The section that describes work done item by item, and the ways it can be split into projects and queues |
| Verdict | What the build says about one acceptance criterion: met, met (static), partial, not met or not verifiable |
