# What a genome holds

[Working with UiPath genomes](../working-with-uipath-genome.md)

**Goal:** know what each part of a genome is for, so you can review one and say what to change.

## Why a genome

An agent asked to build an automation straight from a request has to guess what you meant, and its guesses end up in code, where nobody reviews them. A genome puts one reviewed document between understanding and building:

1. The agent asks what it cannot know and writes down everything it understood, in plain words.
2. You read it, correct it and approve it.
3. The build follows it and is checked against it, criterion by criterion.

A wrong reading is then fixed in a text file before the build. [Why it holds up](why-it-holds-up.md) has the other reasons.

## The sections

A genome is a PDD (process definition document) and an SDD (solution design document) in one. Its first part says what the automation does, its second how it is set up and built. When a solution design was agreed first, the genome is written from that design and names it. People review it, so it is in plain words, with no activity or variable names, and file names only where it says what stands where. An agent builds from it, so every section is there for something the build does:

| Question | Sections | What the build does with them |
| --- | --- | --- |
| How far it is | Status | Writes when, where and in which version it was built, and where it is deployed |
| What it does | Overview, Workflow, Business Rules, Messages, Files and Reports, Error Handling | Builds each step, rule, message and failure |
| When it is done | Acceptance Criteria | Tries each numbered case or reads it in the code, and writes down which |
| What was decided | Differences from the Source (a rebuild only), Open Decisions, Decided | Builds nothing while a decision is open, and adds the decisions it took itself |
| How it is built | Conditions of the Build, Components, Handoffs (several projects only), Target Applications | Gives each project to its UiPath skill, and uses only the applications and resources you allowed |
| How it is set up | Platform Dependencies, Configuration Questions, Transactional Shape, Interface (when something else calls it), Deployment | Declares the queues, assets, credentials, triggers and connections, one table per kind, and lists what the target environment still needs |
| What was built | Record of the Build | Writes which file each step stands in and what was checked |
| Where it came from (extracted genomes only) | Source Map | Finds each step in the source, and carries its UI targets and test data over |

### Where the steps stand

The first line of the Workflow says how much of the steps the genome holds:

| The line reads | The Workflow holds | When |
| --- | --- | --- |
| **Steps:** in full | Every step with its fields and values | A new automation, since nothing else holds its steps. An existing one when people will study or sign off each step, when you want it documented, or when whoever builds it will not have the source |
| **Steps:** the course only | What happens, in a few numbered steps per process. How each step is done stays in the export or the projects, in the parts the Source Map names | A migration, a test suite or a refactor that goes on to the build, which reads the rest in the source |

The rules, messages, failures, decisions and settings are written in full either way. The agent says in its first message which of the two it will write, and you can ask for the other. You can also have the steps written in later: say "Write the steps in".

### One file or several

An automation with one project has one file, `<name>-genome.md`. With several projects, each has a file of its own in the folder `<name>-genome/`, and `<name>-genome.md` beside it holds what they share: the status and the approval, the process map, what passes between the projects, the rules that hold for more than one, the deployment and the record of the build. Start with that file: its Components table links the others. A robot that collects the work into a queue and the one that works the queue are described in one file when the automation is new, since you can still decide on one robot instead.

### Two excerpts

Both are from the genome of [a small run](why-it-holds-up.md#what-a-run-looks-like), as written.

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

**Status** says what the genome was written from, whether somebody approved it, and, once it is built, when, where and in which version. Look here first when you are handed a genome.

**Overview** says what the automation is for and how a run goes, in a few paragraphs, and what people do before, during and after it. Check that it describes your process. Here the agent looked up when the rates are published, found that the request could not work as written, asked, and wrote down the answer:

```text
The ECB publishes each working day's rates at about 16:00 CET and publishes none on TARGET closing days. At 07:00 the rates finance expects are therefore those of the previous ECB working day.
```

**Workflow** is the automation step by step. Each step names what goes in and what comes out, then its sub-steps in order. A line the agent had to infer carries a mark that names the decision asking about it:

```text
**Steps:** in full

4. **Keep the four currencies** (input: the list of currency and rate pairs; output: the rates table and the list of absent currencies):
   a. From the list keep only the currencies Configuration Question 5 names, in its order: USD, GBP, CHF, RON.
   b. Keep each rate as the text the file carries (for example 1.0989, 0.83305, 0.9233, 5.3482), with no rounding or recalculation.
   c. Each configured currency missing from the file goes into the list of absent currencies. *[Inferred: D1]*
```

`*[Inferred: D1]*` means: this line is the agent's reading, and Open Decisions entry 1 asks you about it. Once the decision is taken, the mark goes.

**Business Rules** holds the decisions the steps make about the work: what changes where an item goes, its outcome or who acts on it, such as a check that rejects an item, a threshold or an eligibility. Each sits under the step where it acts, and the rules that hold throughout under General. Each ends with an ID that never changes, so a question, a test or a ticket can name it. A condition that only changes how a step does its work is a sub-step of that step instead.

```text
### General
- Each run sends exactly one e-mail to finance: the rates e-mail or the missing-rates notice, never both and never more than one. (BR-03)
```

**Messages, Files and Reports** lists every mail, message, file and report with when it is sent or written, to whom or where, and what it holds, then what a run writes to its log. Check the recipients and the wording.

**Error Handling** says what happens when something fails, one row per failure: what becomes of the item, what the run does, who acts, and what the next run finds.

```text
| What goes wrong | The item | The run | Who acts | What the next run finds |
|---|---|---|---|---|
| The download fails (no connection, timeout after 60 seconds, an HTTP error) or the file cannot be read (no rate date, malformed content) (step 3) | counts as "not yet published" | waits for the next check, as in step 3d, and keeps the last error for the missing-rates notice; it does not stop | nobody, unless the notice goes out at 10:00 | nothing left over: each run downloads the file again |
```

Check these against how the process behaves when something goes wrong.

**Acceptance Criteria** are the definition of done, numbered and specific enough to test. The build says for each one whether a run showed it, it was only read in the code, or it is not met:

```text
8. Given a file with the expected rate date but no RON rate, the rates e-mail lists USD, GBP and CHF, plus the line "Not published by the ECB for {rate date}: RON".
```

Criterion 8 tests what the genome describes until Open Decisions entry 1 is answered. If you decide entry 1 differently, the agent changes step 4, the criterion and the e-mail text together.

**Differences from the Source** is present only in a rebuild. It names what looks odd and stays on purpose, what the new automation does differently, and what is not rebuilt, each with the reason.

**Open Decisions** are the choices nobody has made yet. This is the section to read most carefully:

```text
1. When one of the kept currencies is absent from the published file (the ECB has suspended a currency before), what is sent? (business outcome; answered by: the process owner; builds now: the rates e-mail with the currencies found, plus a line naming each absent currency; instead: the missing-rates notice, as if the day's rates were not published; instead: the rates e-mail with the absent currency's row reading "not published") — step 4, Keep the four currencies
```

Read an entry in four pieces:

1. **The question**, which nobody has answered and the agent would otherwise have to guess.
2. **Its tier and its owner** (`business outcome; answered by: the process owner`): how much a wrong guess costs, and who decides.
3. **What the genome describes until someone answers** (`builds now:`), then each alternative (`instead:`). The build waits for the answer, so nothing is built on a guess.
4. **Where it acts** (`step 4`), so you can read the step it changes.

[Answer the open questions](answer-the-open-questions.md) explains the tiers and how to answer.

**Decided** is the table of every decision taken, with its date, who took it and why. An answered question moves here under the number it had, and the technical choices the agent made are here too:

```text
| D2 | <date> | The 07:00 run sends the rates of the previous ECB working day. | the process owner | the ECB publishes at about 16:00 CET, so the day's own rates are never there at 07:00 |
```

**Conditions of the Build** is present when a build follows. It holds what you allowed: where the robot runs, which applications the build may use and with which data, who may receive a test mail, and what may be created in the tenant.

**Components** lists each project with the UiPath skill that builds it, the steps it holds, and why that skill. Check the reason, since it is where the product choice is made:

```text
| 1 | EcbReferenceRates | RPA process | `uipath-rpa` | 1–7 | An HTTP download, XML reading, a date calculation, timed waits and a mail sent through an Integration Service connector activity: an RPA process on a serverless robot holds all of that in one project. A Maestro flow is only for coordination one run cannot hold, and nothing here outlives the run. An API workflow is meant for short runs, and this one can wait up to three hours. |
```

**Target Applications** lists every system the automation reads from or acts on, with how it is reached. Check that none is missing and none is wrong.

**Platform Dependencies** lists what the automation needs in Orchestrator and Integration Service: queues, assets, credentials, connections, triggers, one table per kind. Whoever deploys reads this.

**Configuration Questions** are the values that somebody must set. Each has a number that never changes, a kind and a default:

```text
1. Which mailbox or mailboxes receive the rates e-mail and the missing-rates notice? (setting; default: finance@contoso.com)
3. Which mailbox sends them, signed in through the connection? (setting; default: none)
5. Which currencies are kept, and in what order are they listed? (constant; default: USD, GBP, CHF, RON)
```

- A **setting** differs between environments (test, production), or must change without a new version.
- A **constant** is the same in every environment, and changing it changes the automation.
- A default of `none` means the automation cannot run without an answer. The build waits for a constant's. A setting left open is built empty, so the run stops on it. Question 3 above is one.

**Transactional Shape** matters when the automation works items one by one (invoices, rows, mails). It then describes one item, how the work is divided between projects and who decided that, and how an item can end. This automation has no items, so the section says so:

```text
Not transactional: the run is one unit of work. One file is read and one e-mail is sent per run, and the four currencies are rows of that one e-mail, not items worked on their own.
```

**Deployment** says how the projects are packaged, what starts each of them, what kind of robot runs them, and which data stays out of the logs.

**Record of the Build** reads "Not built yet." until the build fills it with the file each step stands in and what was checked. A later change starts from this table.

**Interface**, for an automation that others call, says what it takes in and gives back. **Handoffs**, when there are several projects, says what passes between them. **Source Map** is present only in a genome extracted from an existing automation; [Existing automations](existing-automations.md#what-an-extracted-genome-adds) covers it.

## The files you will meet

| File | What it is | Written by | What you do with it |
| --- | --- | --- | --- |
| `<name>-genome.md` | The genome | `uipath-planner`; the build adds what was built | Review and approve it. Ask for changes in plain words |
| `<name>-genome/` | One file per project, when the automation has several | `uipath-planner` | The same |
| `<name>-sdd.md` | The same automation as a solution design for people, ending with every question still open. Written when you design from a process document, or when you ask for it. With several projects, `<name>-solution-sdd.md` holds the questions, with one SDD per project | `uipath-planner` | Share it. Write answers after each `Answer` |
| `<name>-readiness.md` (optional) | The build's questions and tasks, with the answers so far and the decisions still open | `uipath-genome`, with "Prepare the build" | Fill it in with the engineer and the system owners |
| A preferences file (optional) | Your team's standing answers and development standards | You, from the planner's `preferences-template.md` | Give it once ([Write a preferences file](preferences-and-standards.md)) |
| The projects | The automation itself | Each product's UiPath skill, through `uipath-genome` | Run, check, deploy |
| `<name>-handoff/` | What is left to do: the setup steps for the target environment, and what is still to check on the real applications. For a rebuild whose source is too large for two agents, also the completion report | `uipath-genome` | Work through `open-items.md` ([After the build](after-the-build.md)) |

## Words used in these guides

| Word | Meaning |
| --- | --- |
| Acceptance criterion | One numbered, testable statement of done. The build checks each one |
| Completion report | `README.md` in the hand-off folder of a rebuild whose source is too large for two agents: what was built, with a verdict on each acceptance criterion |
| Component genome | The genome of an automation with one project, or the file of one project in a larger one |
| Configuration Question (`CQ3`) | A value somebody must set, with its kind (setting or constant) and its default |
| Hand-off folder | `<name>-handoff/`, written by the build: everything the person who deploys needs |
| *[Inferred]* | The mark on a line the agent had to infer. It names the decision that asks about it: `*[Inferred: D3]*` |
| Interview | The agent asking you the open questions in the chat, a few at a time |
| Live healing pass | The check of a finished build against the real application, and the runs that fix what fails there |
| Open Decision (`D3`) | A choice nobody has made yet, with who answers it and what the genome describes until then. The build waits for it. Once made, it stands in Decided under the same number |
| Owning skill | The UiPath skill that builds one kind of project: `uipath-rpa`, `uipath-maestro-flow` and the others. Components names it for each project |
| PDD | Process definition document: the process as people do it. You usually give one as input; ask for one ("Write the PDD") when the process owner needs it from a genome |
| Preferences file | Your team's standing answers and development standards, given once |
| Process genome | The genome of an automation with several projects |
| Readiness file | `<name>-readiness.md`, written by "Prepare the build": the build's questions and tasks, and the decisions still open |
| Record of the Build | The section the build fills: which file each step stands in, and what was checked |
| Refactor review | The agent's look, on request, for places the rebuild may be better shaped than the source, discussed with you before anything changes |
| Ruling | Your decision on a source defect: fix it, or keep the source's behaviour |
| SDD | Solution design document: the automation as a design for people, ending with the open questions |
| Source defect | A bug found and verified in the source of an extracted genome |
| Source Map | The section of an extracted genome that says where each step came from and what was left out |
| Transactional Shape | The section that describes work done item by item, and how it is divided between projects |
| Verdict | What the build says about one acceptance criterion. In the genome's Record of the Build: run, read in the code, or not met. In a completion report: met, met (static), partial, not met or not verifiable |
