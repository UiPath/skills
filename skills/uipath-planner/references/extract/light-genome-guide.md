# Light Genome Guide — a migration that goes straight on to its build

A light genome says what an automation does, every rule with it, and how it is set up on UiPath. The steps stay in the export, which the build reads beside it. One list of questions comes before it and the user's approval after it; the build then makes it the record of what was built. [SKILL.md § Which Genome First](../../SKILL.md#which-genome-first) decides when it is written. This guide replaces [extract-guide.md](extract-guide.md) for that run.

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| start | a migration's light genome is written, or checked before its build | [source-frameworks-guide.md](source-frameworks-guide.md) § Other frameworks — the framework migration pack, then the pack's README § Frameworks and the framework's source guide whole |
| Step 2 | — | [genome-questions-guide.md](../shared/genome-questions-guide.md) § What settles an entry and § What no single step shows |
| Step 2 | the request asks what could be better than today | [refactor-hotspots-guide.md](../shared/refactor-hotspots-guide.md) § Hot spots |
| Step 2 | a part goes to another product than the source guide's § Component Detection gives | [refactor-targets-guide.md](../shared/refactor-targets-guide.md) whole; [platform-availability-guide.md](../shared/platform-availability-guide.md), the rows of the products offered |
| Step 2 | work items go into an Orchestrator queue | [transactional-cases-guide.md](../shared/transactional-cases-guide.md) § Item state beyond the queue |
| Step 3 | — | the [template](../../assets/templates/light-genome-template.md) |

## Steps

### 1. Read the export

Run the pack's script as the source guide says, into a scratch folder outside the source, then read the rendering the script writes of every object a run reaches, whole and yourself: the questions and the rules come out of the steps, which a helper's summary leaves out. What the source guide says a genome or its Source Map holds is what the new automation has to do. A value a rendering does not show is read from the export itself, the way the source guide gives, before it is relied on; secrets stay masked.

**Too large for one session:** renderings of the reached objects above about 450 KB for a context of 1M tokens, in proportion for a smaller one. Say so and recommend the full genome, whose build can run in parts. The user decides.

### 2. Ask everything in one list

One message, before anything is written: every question the migration needs a person for, in the words of the people who do the work, each with what the export shows and what you would do. It replaces the interview and the build's configuration questions. Six kinds of question:

1. **What people do around the automation.** Who or what makes each file, mail and record it reads; what people do with each one it writes or sends; what they do by hand with an item it skips, refuses or fails; who else reads its files, queues and tables. The export shows the automation's side only, so each of these is asked, also where a likely answer suggests itself.
2. **What the export leaves open.** An automation or file it uses and does not hold, an empty setting, the schedule, the accounts, the form of an input nobody supplied.
3. **What looks wrong or odd.** Checked in the export itself first, then asked with what it does to one real case. Under a request to do what it does today, what you would do is keep it; you suggest a change only where UiPath cannot do the same, or where the request asks what could be better. What the texts say wrongly counts too.
4. **What no single step shows:** the runs of that section, and what each leaves behind.
5. **How it is set up on UiPath, where the export and the request do not settle it.** The kind of each project and its expression language, how each application, mailbox and file is reached, where work items, settings and credentials live, what a construct with no counterpart becomes, what replaces a step of today that UiPath's rules would not build (a database statement put together from values, a password in a file). How a control is found is no part of this and is not offered: the build makes every locator of the source a target in the Object Repository, one kept in a settings file included, and evaluates none with a script in the page. Only a user who asks by themselves to go on editing the locators keeps them as settings. A part nothing in the new automation will use is not built: one the export calls nowhere, or only from a step the answers replace, a shared one included. Name it among what is dropped; whoever knows another caller says so. The source's processes and libraries stay as they are cut, except where several libraries drive one application: ask whether they become one, named after it, and recommend it, since its screens and selectors then stand in one place. Work that two or more of the projects do the same way becomes a library they all install, as soon as it is more than one activity: reading the settings, the mail about a failure, a picture on a failure, filling and reading the fields of a work item that one project adds and another works. Propose it by name also where the request lists the projects: the build adds no project the approved genome does not name, and otherwise writes such work into each of them, where every later change has to be made as often. Where the request asks what could be better, each hot spot found is a question with the source's shape among its options.
6. **What the build needs:** where the robot will run (Automation Cloud, Automation Suite and its version, standalone Orchestrator), which decides the products and connectors to choose from; the Robot version of the machines, which decides the .NET version the projects may target (`net8.0` when nobody knows); the package versions, the latest stable ones unless the team holds to others; the folder for the projects; what it may create in the tenant; the applications it can reach, and whether it may run the robot on them and with which data, since a run changes data there; for a website, a web service or a desktop application nobody can reach from here, whether the build may make a stand-in for it (not for SAP GUI, a terminal, a remote desktop or an application whose controls are known only by pictures or by positions, on the screen or in the window's tree), a small program on this machine written from the old automation, and either run a copy of the new one on it that reaches nothing real, or only try whether its selectors find the controls (recommend the run: it finds steps, selectors and failures handled wrongly, and says nothing about the system as it is today; it opens windows on this machine, the log lines of its runs, with invented data, also go to the Orchestrator this machine's robot is signed in to, and for a website the browser needs the UiPath extension), asked for every such system, also when the request says that it can't be reached; when the old automation stops: before the new one starts, or after both ran side by side for a while, which takes something that keeps them apart (an input, a queue, recipients or an account of the new one's own). Also other documents about the process, and the team's preferences file.

What the export, the request or a document the user gave settles is no question. The build is ready to start only when every question is answered: answers are checked as § What settles an entry states, and what they or the writing raise is asked again.

### 3. Write the light genome

`<slug>-genome.md` from the template, named by the source's solution or process, in the folder the user named or else the working directory. Write for somebody who has never seen the old automation:

- **Every rule once,** with its condition, its boundary, what follows, and the text it gives, in the order the run applies them. Texts that people read or search for (subjects, messages, failure texts, file names, column headings) are spelled as in the source.
- **The normal course is a few lines a process.** How a step is carried out, and how a control is recognised, stay in the export.
- **A value that differs between environments is a setting,** also where the source has it typed into a step: addresses, paths, shares, mailboxes, recipients, the names of queues and credentials.
- **Each decision has a row in Decided:** its date, who took it (the user by role, you as `migration`), and why. A row of yours says how the new automation is set up or built. A rule that comes out otherwise than in the export is the user's row; without their answer it stays as the export has it, also where it looks like a mistake.
- **A line that rests on neither the export nor an answer ends with `*[Inferred]*`,** and Still Open holds its question.

Then go through the renderings once more, object by object, and correct the file where a rule, message, file or failure path is missing or different.

### 4. Get it approved

One message the user can decide from without opening the file: the path; the projects; what people do before and after the automation; what will differ from today and what is dropped; the decisions you took yourself; each `*[Inferred]*` line as a question. Nothing is built before the yes. A correction is written in and its lines shown again. On the yes, write `Approved` and remove the marks and the Still Open rows the answers settled.

**An answer sits with somebody else, or nobody replies:** `Approved` stays `not yet`, and Still Open lists each question with its options, what each does, and who answers it, also one that no line shows yet. Name them, and stop.

### 5. Hand over

Invoke `uipath-genome` with `build "<GENOME_MD>"` and the user's request quoted verbatim, in the same session. Not installed → say the build needs it.

## A Change Later

A change to an automation whose genome is light, when the request says "Apply an approved change", when the user wants to approve it there, or when the automation is not built yet:

1. Ask first, in one message, what the change leaves open. Follow what it newly lets through (an item, a value, a state the run did not meet before) from its step to the end of the run, in every project, and ask about each effect the request does not mention.
2. Write the change into the lines it touches and every other line it makes false, with a dated row in Decided. Set `Approved` to the date of the user's yes; `State` keeps the last build's date and the last decision it holds, so the rows after that decision are what is still to be built.
3. Invoke `uipath-genome` with `build "<GENOME_MD>"` and the request quoted verbatim. A request for the document alone ends before this.

## The Full Genome After the Build

Asked for once the robot is built: [extract-guide.md](extract-guide.md) on the finished projects, as a documentation request, with the light genome as what people decided:

- **The projects say what the robot does.** Where the light genome differs, the projects count, and the closing message names the difference.
- **The light genome settles what the projects cannot show:** the purpose, what people do before and after, why a rule exists, which oddities stay on purpose. Its decisions are the user's answers: written as facts or decided entries, never asked again.
- **One genome per automation.** Rename the light genome to `<slug>-migration-record.md`, a new automation's to `<slug>-build-record.md`, replace the comment it opens with and its blueprint line with "Record of the migration (or of the build); what the automation does today: `<slug>-genome.md`.", and give the full genome its file name.
