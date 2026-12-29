# Answer the open questions

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 2 of 5

**Goal:** every decision the genome leaves open answered by the person who owns it, and every value answered or knowingly left to its default.

When a build follows, the agent asks all its questions in one message before it writes the genome ([What it asks before it writes](get-a-genome.md#what-it-asks-before-it-writes)). Answer the ones that are yours and say whose the others are. This page is for the questions still open once the genome is written: those that belong to somebody else, and those of a genome written with no build in mind, such as the documentation of an automation you run or the genome of a solution design. By then each question names the step it changes, so you can read the step and ask the agent about it before you answer.

Read every question, even the ones you cannot answer. Some change what the automation does; others only confirm what the agent read. Reading them all is how you tell which is which.

## The two kinds of question

A genome keeps its questions in two lists:

| | Configuration Questions | Open Decisions |
| --- | --- | --- |
| Asks for | A value: an address, a folder, a name, a limit | A choice: what the automation should do |
| Cited as | `CQ3` | `D3` |
| Until answered | Built with its default. A default of `none`, or "not in the export", means an answer is needed: the build waits for a constant's. A setting's left open is built empty, so the run stops on it | The build waits. What stands after `builds now:`, `recommended:`, `reading:` or `until answered:` is what the genome describes until then |
| Answered by | The environment's owners for a setting, the process owner for a constant | The role the entry names |

A genome extracted from an existing automation asks a value only when the source leaves it open: it differs per environment, it is missing from the export, the source never faced the choice, or the source reads it from its own configuration store. Every other value the source states is written where it acts, as a fact.

Open Decisions come in four tiers, ordered by what a wrong guess costs:

| Tier | What it decides | What the genome describes until someone answers | Does the build wait for it? |
| --- | --- | --- | --- |
| Business outcome | What is written to a system, what is sent and to whom, which item is worked or skipped, an amount | What stands after `builds now:`. Nothing is recommended: the owner decides | Yes |
| Run behaviour | How a run counts, retries, recovers, stops, logs or reports | What stands after `builds now:`, otherwise the recommended option, which is the evident intent | Yes |
| Reading | A point the agent inferred that changes no outcome of its own: a purpose, a name, a format | The agent's reading | Yes, except a point the agent can check on the application, which it settles itself |
| Material | A file or object the build needs and nobody supplied | What the automation would do without it: a placeholder, or a stop | Yes |

The build starts only when no decision is open. An answer counts when its owner gives it knowing what the automation will then do, so the agent explains each option on one real case. "I don't know", "you choose" and "use the defaults" settle no decision: the agent then names the option it would take and asks for a yes.

Numbers never shift. An answered entry moves to the table Decided under the number it had, so an answer written last week on a copy of the document still lands on the right item:

```text
| D2 | <date> | Handled mails are left unread. | the process owner | as the source leaves them today |
```

## Who answers

Each item names a role, so one person's questions can be picked out:

| Role | Usually answers |
| --- | --- |
| The process owner | Business outcomes, rules, exceptions, scope, and values that are constants |
| Whoever knows the process | How a step is done today, and the agent's readings |
| Whoever holds the source | A missing file, export or document |
| The system's owner | How a system is reached, its accounts, a test instance |
| The environment's owners | Hosts, mailboxes, folders and schedules per environment |
| The delivery lead or the centre of excellence | Organisation standards, the preferences file |

Whoever answers needs to understand the process, or be willing to learn it. That does not mean studying it before you start: the genome and the agent are the fastest way in ([Use the agent to understand it](review-the-genome.md#use-the-agent-to-understand-it)).

## Do not send everything to the business

A large automation can leave a hundred questions or more. Sent to the process owner as they are, they tend to come back with a request to explain first what you understood. Sort them before anyone outside the session sees them:

1. **Read them all,** and settle with the agent what the source and the documents already show. Ask where the source decides the point and what each option would change.
2. **Accept the readings and run behaviours you agree with.** They need a yes too, and one answer can confirm several.
3. **Send each person only their items.** Values go to the environment's owners, access to the system's owners, missing files to whoever holds the source.
4. **Send the process owner the business outcomes,** with what the genome describes now for each. That leaves them a short list of decisions.

A default the agent picked may be sensible and still not what the people who maintain the automation want. When a choice keeps coming back across automations, such as whether workbook macros are kept or rebuilt with the Excel activities, write the answer into your [preferences file](preferences-and-standards.md) once instead.

## Three ways to answer

**In the chat.** Say "Interview me on the open questions", or add a role ("the process owner's"). The interview goes like this:

1. It asks how you want to answer:
   - every item, a batch at a time;
   - only what needs a decision: the items with no default and the business outcomes. The other choices stay open, and the build waits for them;
   - the defaults: each value takes its default, and each choice stays open, since a default nobody confirmed decides nothing;
   - the defaults, with the overrides you name.
2. It asks which roles you answer for, unless your request said ("I'm the process owner") or every item has the same owner. It then asks only those roles' items.
3. It asks a few items at a time: items with no default first, then business outcomes, run behaviours, readings, material and values. While items remain, each batch also offers "use the defaults for the rest".

In each question the recommended option comes first. A business outcome has none, so there the option built now comes first:

```text
D2 — Handled mails stay unread today, so every later run takes them again and re-queues or re-notifies. Should a handled mail be marked read?

- Leave unread (built now) — Keep the source's behaviour: mails stay unread and are taken again next run.
- Mark read when done — Mark each mail read once its outcome is recorded.
- Move to processed folder — Move each handled mail to a processed mailbox folder.
```

When the interview ends, also when you stop it early, it writes your answers into the genome and any SDD or readiness file, and checks the genome: there is nothing left to apply. With no SDD and no readiness file, the interview asks the decisions, and of the values only a constant that has no default.

**In the SDD.** Share it with the people each item names. No SDD yet? Say "Write the SDD for `<name>-genome.md`". Its questions are at its end, under Action Required, grouped as business decisions, material to supply, configuration values and, when the genome names no preferences file, which one to follow. Each item has one answer line, which names who answers:

```text
**D7. How is the run started, and on how many robots?**
- **Context:** The project was never deployed and holds no trigger. It is unattended and takes the mail folder as a start argument.
- **Options:**
  - a. A time trigger on one unattended robot, passing the mail folder. (built now)
  - b. Something else, in your words.
- **Answer (by whoever knows the process):**

**CQ3. Which credential asset signs in to the AP mailbox?**
- **Kind:** setting
- **Until answered:** built as an empty setting the run stops on. The source sets no password.
- **Answer (by the environment's owners):**
```

After `Answer`, write the letter of the option you choose, a value, `default` to keep a value's default, or your own words. An item left blank stays open.

**In a reply.** Paste what someone sent back ("D2: b. CQ3: the asset is called ApMailbox") and the agent matches each answer to its item by id. Two different answers to one item come back to you with both.

## Apply the answers

Once answers are written into the SDD or the readiness file by hand, or pasted from a reply, say "Apply the answers". The agent then:

- writes into the genome what each answer changes: the step, its rules, its criteria;
- moves each answered entry to the table Decided, with the date and who decided it, and removes the *[Inferred]* marks it settled;
- writes any SDD again, keeping what is still open;
- keeps each configuration value where you wrote it, for the build to read.

An answer that keeps what the genome builds still decides its entry: it is confirmed, and no step changes. When the SDD came first (you designed from a document), an answer that changes the design updates the SDD first, and the genome follows.

If you skip this step, the build names the answers not yet applied and offers to have them applied before it asks anything.

## Documents for people who sign off

The genome holds everything the build needs, which is more than the people who sign off want to read. Send them the SDD: the same automation as a solution design, in chapters a reviewer knows, ending with the questions.

Treat it as a first draft for that audience. It holds what the agent could know: the steps, the rules, the systems. It has no screenshots when the build could not reach the applications. Add what only you have, such as the screens and the format your customer signs, before you send it. The agent can also make a Word copy of any SDD in your organisation's template: ask for it and give the template's path; the conversion needs pandoc installed. The copy is for reading and sign-off; answers still come back through the markdown SDD, an interview or a reply.

Agree with the reviewers which document is the source of truth for the scope: the signed SDD, or the automation the genome was extracted from. Changes they ask for go into the genome through the agent, so the build follows them.

## Answer the build's own questions ahead (optional)

The build has questions of its own: whether each library stays a package of its own, the technology for each capability, where the project goes, what may be created in the tenant. When the genome is written for a build, the agent asks the ones only you can answer in its one message and settles the technical ones itself, each with its reason. What the build may use is handed to it and written into its hand-off folder, since it holds for that build only.

Prepare the build when someone else should answer the rest, or you want to review the architecture before anything is built. On the machine that will build, say "Prepare the build of `<name>-genome.md`". The agent runs the first checks of a build (what is installed, which templates exist, where the source is) and asks each UiPath skill how it would build each capability the genome uses: mail, documents, spreadsheets, databases, applications, connectors. It reads the docs of the packages it would use, in a throwaway project, and looks on your tenant's feed for libraries earlier work published. It then asks you the build's questions, as many as you want to answer now, and writes `<name>-readiness.md` beside the genome with your answers and the rest, building nothing:

- **Architecture decisions**, each with its recommended option: how work done item by item is split when the genome does not say, whether each library stays a package of its own, the technology for each capability (for mail: Microsoft 365 over Graph, or the desktop Outlook activities), how closely the rebuild follows the source. They are the build's answers and change nothing in the genome.
- **Genome edits:** the gaps it finds in the genome, each with its fix or its options. Applying the answers fixes them.
- **Build setup:** every other question the build would ask on that machine, except how it runs its parts, which the building session answers.
- **The systems to make reachable and the build environment**, each with a `Status:` line. Start these first: access takes the longest.
- **Decisions still open:** the questions nobody has answered yet, the SDD's, or the genome's when it has no SDD, so one file goes round.

An item in the readiness file reads like an SDD item, with the build's proposal marked and the answer's source written beside it:

```text
**R2. E-mail: which mail service sends the rates e-mail and the missing-rates e-mail?**
- **Context:** […] The genome's default is Microsoft Outlook 365 through an Integration Service connection. […]
- **See:** Target Applications; Platform Dependencies, Connections; Workflow steps 5 and 6; Configuration Question 6.
- **Options:**
  - a. Send Email (`UiPath.MicrosoftOffice365.Activities`) over the `EcbRatesMailbox` Integration Service connection. It sends an HTML body with the table, runs cross-platform and needs no app registration. (recommended)
  - b. Send SMTP Mail (`UiPath.Mail.Activities`), cross-platform. Needs an SMTP server, a port and a credential asset instead of the connection.
  - […]
- **Answer:** a (the user, in prepare, <date>)
```

Fill it in the same way, then say "Apply the answers". Or say "Interview me on the open questions" with the file beside the genome: the interview then asks its blank items too, offers the engineer and the architect among the roles, and applies what you answer when it ends.

To change an answer after preparing, edit the SDD or the readiness file and say "Prepare the build" again. Your changes stay; a decision whose recommendation rests on an answer you changed is drawn again, and an answer that chose the option the change replaced is cleared. A build on another machine reads the same file, and asks again only a question whose options are not the same there, such as one about the packages installed.

> **Check before you go on.** Every item needed before the build has an answer, or you know who will give it. Every open decision is answered, since the build waits for them.

Next: [Build](build-the-genome.md).
