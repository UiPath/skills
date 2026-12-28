# After the build

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 5 of 5

**Goal:** an automation someone can deploy and maintain, with every open item written down.

What was built stands in the genome. What is left to do stands in the hand-off folder, `<name>-handoff/`.

## Read what was built

1. **The final message:** what was built and where, what the runs showed, what was not tried, and what you still have to decide.
2. **The genome's Status and Record of the Build:** the version and where the projects are, the file each step stands in, and for each criterion whether a run showed it, it was only read in the code, or it is not met.
3. **Decided,** its latest rows: the choices the build made, each with its reason. Say which ones you want changed.

For a rebuild whose source was too large for two agents, the hand-off folder also holds a completion report. Read its `README.md` in this order:

1. **Status:** how many acceptance criteria are met, how many only statically, what was created in the tenant, and whether anything was deployed.
2. **Next steps:** what to do before the first run.
3. **Acceptance criteria:** the verdict on each ([Build](build-the-genome.md#the-report-of-a-large-rebuild) lists the five).
4. **Decisions and differences:** the decisions the build made, where it did other than the genome says and why, and the changes it made to existing projects, with any change to a library's public workflows marked as breaking for its other consumers.
5. **What is still yours:** questions that came up during the build and nobody has answered yet, each with the default in place; the steps not built because they wait for a decision; the failures to expect on a first live run; and every change the build's runs made in a target system, with how to undo it.

## Fix what is left

Say "fix them" about the criteria not yet met: the agent fixes each one, re-runs what the fix touches, and undoes a fix that breaks a criterion already met.

When the build finds a line of the genome wrong, it corrects the line and says so. When a rule, an outcome or a recipient would change, it asks you first. A larger correction goes to `uipath-planner` on your yes, and the build follows the corrected genome. A decision of the build that you want changed goes the same way: say so, the genome changes, and the build follows.

## Open items

`open-items.md` is the checklist for whoever deploys, written whenever the target environment needs any setup. It holds the steps of every project. For a rebuild whose source is too large for two agents, each project's own steps are in a file under `open-items/`, and `open-items.md` holds the steps they share; with several solutions, it takes each solution's folder and deploy step in the order they deploy. It covers the folder and robots, packages, queues and assets with the values the build used, machine setup (applications, browser extension, network access), and triggers last. It lists every resource the target tenant needs, also the ones the build created in its own tenant, since those do not exist in the target.

- **Credentials** list the username only. The password is entered in Orchestrator.
- **Asset values** under a solution deploy are set in the solution's deploy configuration, and changed later only there: the next upgrade puts back a value changed on the asset itself.
- **A refactor** ends the list with the cutover: the shadow runs and the write test when those modes were built, an access check when a connection changes identity, the switch in one change window, the rollback, the first live runs compared with the source's, and what to retire.

## Deploy

At its end the build asks whether to deploy, naming the tenant. Nothing is recommended, since whether and where the automation goes is your call:

- **Deploy, triggers off.** The agent first reads the tenant for what the open items take as given, such as the parent folder and each service the automation uses, and names what is missing. It then publishes and deploys into a new folder you name, works through the open items that tenant still needs in their order, ticking each one done, and asks before each step that gives someone access, such as a robot account or a role. Each trigger is created switched off. What only a person can do (signing a connection in, entering a password, switching a trigger on, a refactor's cutover) is named in its final message.
- **Deploy and start the triggers:** the same, with each trigger switched on once the steps before it are done. Offered only when the open items leave nothing to a person, since a trigger that fires before a sign-in fails its jobs.
- **Not now.** The hand-off holds what a deploy needs: `open-items.md` takes the build to any tenant, by hand or by asking the agent later ("Deploy the solution to the Finance folder of `<tenant>` and work through `open-items.md`").

A deploy ends by naming where the automation runs: each process with its folder, and each app's address, read from the deployment. The genome's Status then says which version runs where.

## Check it on the real application

When the build could not reach the applications, the live checks in the hand-off folder list what only they can settle, screen by screen. Work through them before the first production run: [Check and run on the real application](live-healing-pass.md).

## Share the results

The hand-off is written as Markdown for the next agent and the engineer. For other readers, ask the agent to turn it into what they read:

- **A reviewable record of the rebuild.** "Render the correspondence as a searchable HTML page, one row per step renamed, merged, split, dropped or added, with the reason." Whoever knows the old automation can then check the new one side by side. The [hand-off report example](../preferences-example/handoff-report-example.html) shows one shape; this works only when the build wrote the correspondence table, which it does when you ask for it before the build, in the request or in your [preferences file](preferences-and-standards.md)'s Hand-off standard; to get a report like it from every build, ask for both there.
- **A test-case document in your format.** Give the agent your template, or just its column headers, and ask it to fill it from the genome's acceptance criteria and the tests the build wrote: "Fill this test case sheet, one row per scenario, from the acceptance criteria and the built tests." The business reviews it before acceptance testing, as with any project.
- **An overview for the people who run it.** "Write a one-page overview of what this automation does, what it needs and who to call when it fails."

## Change it later

You can change any automation built from a genome in the same way, since the genome's Record of the Build says which file each step stands in.

**To change what the finished automation does,** give the agent the ticket, or describe the change in a message, with the projects and the genome at hand:

1. You get one message before anything is changed: what will be different, what the genome already settled about it, and what your request leaves open, each question with a real case. Each change is asked about once: when you approved it together with pages that already say what the automation then does, you are asked only what they leave open.
2. After your answers the agent changes the projects and runs their tests. Everything the change does not touch stays as it is.
3. It then brings the genome in line with the changed projects.

A larger change, one that adds or retires a project, an application or a product, is written into the genome first. You approve it there, and the projects are then changed from it. Any other change goes that way too when you ask to approve it in the genome beforehand.

**To change the genome itself,** before a build or when something it describes has moved on, ask in plain words. The agent edits it in place, checks it, and writes its SDD again when it has one, keeping your answers.

| What changed | Say | What happens |
| --- | --- | --- |
| The behaviour you want, before it is built | The change: "step 4 should also …" | The step, its rules and its criteria are edited together |
| The source automation (extracted genomes) | "The source changed" | Only the parts that changed are read again. Their steps are rewritten with their rules, handlers, criteria and Source Map rows; every other line stays as written, your edits included. When projects were added, removed or regrouped, the extraction runs again from the start, keeps your edits the source does not contradict, and says which it kept |
| A part the genome left out (extracted genomes) | "Also translate what is not covered" | Those parts are read and added as steps |
| A document turned up (extracted genomes) | "Here is the PDD too" | It is read, and what it settles loses its *[Inferred]* mark. It never changes what the source does |
| A source defect | "Fix this defect in the rebuild", or "keep the source's behaviour" | Your ruling is written at the step, and the step's lines and criteria follow it |
| A part of the design (extracted genomes) | "Retire `<component>`", "fold `<component>` into `<component>`", "rebuild `<component>` on `<product>`" | The refactor answer is recorded in the genome, for the build to apply |
| The SDD's design sections, edited by a person | "The SDD was edited: update the genome" for an SDD written from the genome; "The SDD was revised: update the genome" when the SDD came first (you designed from a document) | Written from the genome: each change is applied to the genome, then the SDD is written again from it. Came first: the SDD is the source, and the genome is rewritten wherever the SDD changed |
| You confirm every reading | "Remove the inferred flags" | You get the readings as one list of statements. On your yes their marks go, and each is a row of Decided |
| Every step is wanted in a genome that holds the course only | "Write the steps in" | They are written into the genome, from the source or, once the automation is built, from the finished projects. The rules and decisions stay as they are |

After a change to the genome that the projects do not hold yet, build again. The genome's Status names the projects built before; the build changes them in place, after taking a copy, and says what it changed.

A genome extracted only to document an automation has its own upkeep: [Keeping a documented automation current](existing-automations.md#keeping-a-documented-automation-current).
