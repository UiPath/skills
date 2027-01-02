# Change Guide — the `change` verb

`change` alters an automation that is finished and has a genome: first its projects, then the genome. What the request leaves open is settled before a file is touched, and the genome is written once, at the end, from projects that work. This guide takes the place of [build-guide.md](build-guide.md) and its read plan; the Critical Rules of [SKILL.md](../SKILL.md) hold.

## Which Changes

A request is `change`'s when all of these hold:

- The genome describes the automation as it runs today, and the projects of that version are at hand: the README of the hand-off folder names them, or the Source Map does, with no rebuild of them still to come; otherwise ask where they are.
- The change stays inside those projects: it adds and retires no project, application, connector or product, and what counts as one work item stays.
- Nobody wants to approve the change in the genome before it is made, and none waits there: no `Approved change` row.

A change that waits in the genome is `build`'s. Any other is large enough to be read and approved in the genome before it is made, whatever the genome was written from: say why in one sentence, invoke `uipath-planner` with `edit "<GENOME_MD>"`, "Apply an approved change" and the request quoted verbatim, and stop.

## Read Plan

| When | Condition | Read |
|---|---|---|
| start | — | the request with its files; the genome, of a process genome the component genomes the change reaches too |
| start | — | [existing-project-guide.md](existing-project-guide.md) whole, but for the questions it names, which Step 2 replaces; the request and the answers stand there for the change genome and its row |
| Step 3 | — | the skill that owns each project to change, and what it asks to be read for the files the change touches; [execution-guide.md](execution-guide.md) § 2.2, § 2.3 and § 2.4, the request and the answers standing beside the genome there |
| Step 3 | the change adds or alters a UI activity | [ui-verification-guide.md](ui-verification-guide.md) and [composite-interactions-guide.md](composite-interactions-guide.md); where the application is in reach, [live-application-guide.md](live-application-guide.md), each before the first such activity |
| Step 3 | a package doc or a tool that [package-doc-errata-guide.md](package-doc-errata-guide.md) corrects | its row, with the doc |
| end | the changed version needs setting up, or the automation is deployed | [open-items-guide.md](open-items-guide.md) rule 11, and by sections: each headed "every file", and those of the UiPath services the change touches |
| end | — | [handoff-guide.md](handoff-guide.md); [deploy-guide.md](deploy-guide.md), before the question whether to deploy |

No guide about writing a genome is read here.

## Steps

### 1. Follow the change

Find the steps and rules the request names in the genome, and in the projects the workflows that carry them out and those that call them. Then follow what the change newly lets through (an item, a value, a state, an order the run did not meet before) from its step to the end of the run, in every project, once for each of these runs: the first one after the change, on what the old version left undone, half done or done wrong; several new items, in the order their source delivers them; an item that came before; a value exactly on a limit the change touches; a run that stops half way and starts again. A later step that holds only within the old limit changes too. Where the change depends on what an application or a file shows, look at it now, without changing anything there.

Write these runs into `runs.md` in the working folder: each with one real case from the files, what the changed automation will do with it, and the words of the request, of the genome or of pages approved with the request that say so, quoted with their place. Where no words say it, the entry reads `open`, however likely the answer is. A sentence that only leaves the rest as it is says nothing about a run the automation did not meet before.

See now, too, whether the projects can be built: every package they name stands in a feed they use, in the tenant's library feed or in this machine's package cache. One that stands in none is asked for in Step 2, by name and version, and never looked for in other folders: a copy found there may not be the one the robot runs with.

### 2. Ask before the first file is changed

Send one message and end your turn on it. No file of the projects or the genome is changed or copied before the user has replied, also when the request looks complete: what it leaves open shows only in what each run of Step 1 does. A line written between two tool calls is no message, since the user may never see it. The message holds:

- **What will be different,** in the words of the work, with the later steps that change along, and that the genome is brought in line at the end.
- **What each run of Step 1 will then do.** An `open` one is a question: its result on its real case, and what you would do. What is written, sent, paid, skipped or repeated is the user's to decide, and so is anything somebody has to prepare. One with quoted words is told as a fact, with where it says so ("an order without a delivery address waits for the sales desk, as decided on <DATE>"). An entry still open in the genome on a step the change touches is asked too.
- **What the work may touch, where neither the request nor the genome says it:** whether the changed robot and its tests may run on the applications the change touches, and with which data; what may be created in the tenant, when the change needs something there.

**Every change gets this message once.** One that comes with approved pages, or an approved document, that state what the automation then does in these runs has had it before its approval: when `runs.md` holds no `open` entry, change the projects at once. An `open` one, one whose result the projects cannot give as stated, and a package Step 1 did not find are asked as above, alone, before the first file is changed; nothing the pages state is put to the user again. An approval of the request itself, such as a manager's yes on a ticket, settles what the request says and nothing it leaves open: there the message goes out. What the pages do not say about running the robot or creating something in the tenant is no reason to stop: neither is done, and the final message offers it.

A technical choice is no question. "You choose" settles nothing alone: name the option you would take and what it does to the real case, and ask for a yes. An answer that opens another question is followed up the same way, until none is open. In a run nobody can reply to, the change goes on only when `runs.md` holds no `open` entry; otherwise name each question with who answers it, and stop.

### 3. Change the projects

Copy the projects of the running version into the working folder as the state before, and change them where they stand, or where the request wants them, through the skill that owns each: the workflows the change touches and nothing else. Every other behaviour, name, setting and file stays as it is, also one you would have built differently; what you notice about it goes into the final message. Change a workflow with edits, all of one file in one message, never by writing it anew.

Run the changed step on each case of Steps 1 and 2 that the files at hand give, then the automation's existing tests, as far as Step 2 allows; the rest is read in the code.

### 4. Check

Go through the request and the answers once more, sentence by sentence, against the changed files: shown by a run, read in the code, or missing. Compare the projects with their copy: every difference belongs to the change. Then each changed project is validated, built and packed under its new version.

### 5. Bring the genome in line

- **An SDD or a PDD stands beside the genome:** invoke `uipath-planner` with `edit "<GENOME_MD>"` and "The robot was changed: update the genome", followed by the request's name and file, the version of each changed project, each changed workflow with what it does now, and each answer with its date and who gave it, what was approved beforehand with the date of its approval, what Step 4 showed of each acceptance criterion the change touches, and the paths of the lists of Step 6. `uipath-planner` not installed → the final message holds that list and says the genome is behind.
- **Any other genome** is brought in line here: every line the change makes false is rewritten where it stands, found by searching every file of the genome for each value, name and wording it replaces; the request and each answer, its approval too where it came approved, are dated rows of Decided. `Approved` names the yes that let the change through, with its date and role: the reply to the message of Step 2, or the approval the change came with. Steps, rules and criteria keep their numbers: a new step or rule takes the number after the highest, a new criterion goes at the end, and none is used again. In a Source Map, each step the change adds gets its row of the step table with the delivered files that do it, each step it withdraws loses its row, and a row that records the version names the new one.

### 6. Hand over

The hand-off folder is brought to the changed version as [handoff-guide.md](handoff-guide.md) says: in its `README.md` the version, the last decision the projects hold, each new or moved step's file, the result of each acceptance criterion the change touches, the changed projects with every difference from their copy, and how they were checked. An automation without the folder gets it, its Steps for what the change touched.

`<slug>-handoff/open-items.md` is written beside the projects when anything has to be done before the changed version runs, its upgrade included. Where the change touches an application that was not in reach, `live-checks.md` stands beside it: it gains a row for each target and each result of the change that only that application can show, in the columns Screen (or system) | Element or step | Check | Why | Needs (read-only, or run) | State (open), and keeps every row still open but those of what the change took out.

The final message: what is different now, what the runs showed, what was only read in the code, what the first run after the change will do with what the old version left, what the user has to do, and the paths of the projects, their packages, the genome and the lists. It ends with one question, unless the request answers it: deploy the new version, or not now? Once it is deployed, the README and the Source Map row that names the version that runs are brought to it; nothing else of the genome changes with a deploy.
