# Check and run on the real application

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 4 of 5

**Goal:** UI targets that match the real application, and runs that pass on it.

A build made without the application has never seen a screen: its targets are translated from the source, or placeholders for a new automation. This step checks them against the real application and fixes what the offline build got wrong. The agent calls it the live healing pass.

## What the build asks

The agent asks two things, among its questions before the genome is written when a build follows, otherwise before it builds:

- **Live application:** can the build reach the target application, or a comparable instance of it? A comparable instance is another tenant, environment or version of the same product, such as a test or training copy, rather than the target application itself.
- **Healing pass:** when it can, may it only check the targets read-only, or also run the workflows and tests and fix what fails?

Without an answer it takes the cautious ones: not reachable, and no runs.

## Prepare the machine

Open the application in a test environment and sign in yourself: the agent never types or reads a password. Then keep off the mouse and keyboard, since the agent takes over the screen; a VM or a spare machine works best. When the application is only on another machine, say so in your answer: the RPA skill can work there through a remote session on an Orchestrator unattended robot ([Set up](set-up.md#where-the-work-happens)). Name the window or URL it may use and what it must never close.

## What happens

**For a migration,** the agent first explores. Before any workflow is written, it walks the screens the genome's UI steps reach and writes what it learned in `applications/` of the hand-off folder. It then probes each shape the build will repeat, such as how a dialog is checked for or how a table cell is read, once, read-only, so a wrong shape is fixed before hundreds of files use it. The build then runs offline from those notes.

**For a new automation,** there is nothing to translate: the agent captures each target on the screen, in the state its step needs, and validates it.

**Once the workflows are built, the targets are checked.** The agent goes through every Object Repository element on its screens without saving anything: it opens pages, menus and lists, types to show a popup, then cancels. It repairs each selector that does not match, trims one that matches to what its control needs, and lists the elements it could not reach. Some screens only appear with data the workflows pull from other systems, such as a record an upstream feed creates; the runs check those.

**The runs, only on your yes.** Allow them in your Healing pass answer and name the test data they may change. The agent then runs the workflows and tests in debug mode, so a failure pauses on the failing step with the application left as it was, and fixes it:

| Failure | Fix |
| --- | --- |
| A control is not found | Repairs the selector on the paused application and saves it in the Object Repository, so every workflow that uses it gets the fix |
| An error in the logic | Fixes the workflow and checks it again |
| A step passes but missed | Treated as a failure: a control found only through a fallback, a read that came back empty while the screen showed something, a pick that landed on another entry |
| The genome is wrong | Corrects the line and says so, and asks you when a rule, an outcome or a recipient would change or when the genome leaves a gap |

After each fix it re-runs what the fix touches and undoes a fix that breaks something that already worked. It tells you about each failure it cannot fix, and about every change a run made in the application, with how to undo it. You answer only when asked: a decision or a missing value.

## 1. Set the scene before it touches the application

Answer both questions in full:

> Build `<name>-genome.md`.
> **Live application:** a comparable instance, `<system and environment>`, window `<title or URL>`. I sign in myself; you never type or read a password. Never close `<applications that must stay open>`.
> **Healing pass:** read-only check first. Run only on `<named records>` and only these test cases: `<list>`. Do not touch `<what must stay as it is>`.

The agent already works read-only outside the runs you allow, changes no rule, outcome or recipient without asking, and closes only the windows it opened. It does not know your system, your data or your limits. Add the rules only you know:

- "Fixes for what the rebuild got wrong go into the project. Anything the run needs only on this instance, such as attaching to my session, skipping the sign-out or local test data, goes into a copy of the project. Tell me which is which before you apply each change."
- "Do not change a wait or a timeout without asking me. They are the source's design."
- "Ask before you close an application or answer a security or permission prompt."
- When the build's captures came from another instance: "The captions, menu texts and column headers in the build came from a different instance than this one. Treat them as instance data and check each one on this screen before relying on it."

## 2. Questions to ask before any run

1. "Which instance were the captures taken on, and which one are we healing on?" Captions, tooltips and layouts differ between instances of the same system.
2. "Show me the contract probe for each shape the build repeats: a dialog check and its action, a key press, a table cell read, a list longer than one screen, a tab, a menu path." One probe per shape settles it before hundreds of files depend on it. When the application was reachable during a migration's build, the results are in `applications/<application>.md` in the hand-off folder; otherwise ask for the probes now.
3. "Which tables, menus and lists do the workflows use that the build has no entry for yet?" A missing entry fails only when a case reaches it, so list them up front.
4. "Which steps could the build not exercise live, such as steps that write? List them as unverified." They are the likeliest to fail on first contact, and they are the `run` rows of the live checks.
5. "Which accounts and secrets does each case need, and does each one exist on this machine?" A missing one can be skipped silently and fail three steps later.

## 3. When something fails

Ask these in order. Do not accept "probably the data" without the second.

1. "What exactly failed: which activity, in which workflow, with what message? What is on the screen right now?" Look at the live screen, not only the log.
2. "Is this the project or the data? Show me the element the step reads, on screen in this case's state, and when this step last passed." A step that passed before a fix and fails after it is that fix's regression.
3. "Did the step go through a fallback, read nothing while the screen showed something, or pick the wrong entry?" A step that passes this way still needs fixing.
4. "What else uses what you are about to change, and which cases will you re-run?"
5. When the run uses a copy: "Fix it in the project first, then show me the same change in the copy."

To save time, say: "Run each case once in debug mode, stop at the first real failure and fix it there. Check the fix with a one-workflow probe instead of re-running the whole case. If the application shows the record is already past the step, cancel and move on."

## 4. Before you trust a green

- "Which run is this verdict from? Show me that run's own start line and status line." A time window can hold the previous case's report.
- "Does this case report a status at all? If not, what rule makes it a pass?"
- "When a case passes, re-run the cases that run after it on the same record: they last ran on a record that case had not moved on yet."
- "A stop is data only if you can show it on screen. Otherwise call it *not shown to be data*."

## 5. What the final report must say

Ask for these, in this form:

- Counts: cases run, passed, stopped, and not run, with the reason.
- Every stop classed as **data** (shown, with the evidence), **account**, or **not shown to be data**.
- A data request: for each chain of cases, the state its record must be in at the start and how to check it.
- Every change the runs made in the application.
- What changed in the project, and what was kept only in the copy.

## Prompts that go wrong

| Prompt | Why it fails | Say instead |
| --- | --- | --- |
| "Make all the tests pass." | The agent bends the project to the data. | "Fix defects of the rebuild; stop and report where the data is the limit." |
| "Speed it up, shorten the waits." | Changes the source's behaviour. | "Speed up the copy only, and ask me before a verdict rests on it." |
| "It's probably a data problem, move on." | Hides defects: stops blamed on data often pass once the project is fixed. | "Show the element on screen in this state, then decide." |
| "Run everything again." | Long runs for one fix. | "Re-run the cases that use what the fix changed, starting with the ones whose stop it addresses." |

## No application within reach

Build anyway. The build ends at projects that validate and build, and lists what only the application can settle, screen by screen, in `live-checks.md` of the hand-off folder (`live-checks/`, a file per project, for a rebuild whose source is too large for one session to read). A new automation has no targets to carry over: each placeholder target is a row there, with the check still to do.

When the applications are in an environment the agent may not enter, take the projects and the hand-off folder there and work through the live checks with whatever is allowed in that environment: a coding agent its owner runs, or a person ([Set up](set-up.md#where-the-work-happens)). Every target still needs a check before the first production run, however good the translation looks. The numbered sections above apply to a person supervising that work as much as to an agent.

Next: [After the build](after-the-build.md).
