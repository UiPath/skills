# After the build

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 5 of 5

**Goal:** an automation someone can deploy and maintain, with every open item written down.

Everything the build leaves for people is in the hand-off folder, `<name>-handoff/`. Start with its `README.md`.

## Read the report

Read the completion report in this order:

1. **Status:** how many acceptance criteria are met, how many only statically, what was created in the tenant, and whether anything was deployed.
2. **Next steps:** what to do before the first run.
3. **Acceptance criteria:** the verdict on each ([Build](build-the-genome.md#what-you-get) lists the five).
4. **Decisions and differences:** the decisions the build made, where it did other than the genome says and why, and the changes it made to existing projects, with any change to a library's public workflows marked as breaking for its other consumers.
5. **What is still yours:** questions that came up during the build and nobody has answered yet, each with the default in place; the steps not built because they wait for a decision; the failures to expect on a first live run; and every change the build's runs made in a target system, with how to undo it.

## Fix what is left

Say "fix them" about the criteria not yet met: the agent fixes each one, re-runs what the fix touches, and undoes a fix that breaks a criterion already met.

When the report finds the genome itself wrong, the build does not fix the genome. Its final message offers to send those corrections to `uipath-planner`; on your yes, the genome is edited, and you build again. A ruling still to make, or an unconfirmed decision you want changed, goes the same way: answer it, the genome changes, and the next build follows.

## Open items

`open-items.md` is the checklist for whoever deploys, written whenever the target environment needs any setup. An automation of several projects also gets one file per project under `open-items/`, and `open-items.md` holds the steps they share; with several solutions, it takes each solution's folder and deploy step in the order they deploy. It covers the folder and robots, packages, queues and assets with the values the build used, machine setup (applications, browser extension, network access), and triggers last. It lists every resource the target tenant needs, also the ones the build created in its own tenant, since those do not exist in the target.

- **Credentials** list the username only. The password is entered in Orchestrator.
- **Asset values** under a solution deploy are set in the solution's deploy configuration, and changed later only there: the next upgrade puts back a value changed on the asset itself.
- **A refactor** ends the list with the cutover: the shadow runs and the write test when those modes were built, an access check when a connection changes identity, the switch in one change window, the rollback, the first live runs compared with the source's, and what to retire.

## Deploy

Once the hand-off is written, the build asks whether to deploy, naming the tenant. Nothing is recommended, since whether and where the automation goes is your call:

- **Deploy, triggers off.** The agent first reads the tenant for what the open items take as given, such as the parent folder and each service the automation uses, and names what is missing. It then publishes and deploys into a new folder you name, works through the open items that tenant still needs in their order, ticking each one done, and asks before each step that gives someone access, such as a robot account or a role. Each trigger is created switched off. What only a person can do (signing a connection in, entering a password, switching a trigger on, a refactor's cutover) is named in its final message.
- **Deploy and start the triggers:** the same, with each trigger switched on once the steps before it are done. Offered only when the open items leave nothing to a person, since a trigger that fires before a sign-in fails its jobs.
- **Not now.** The hand-off holds what a deploy needs: `open-items.md` takes the build to any tenant, by hand or by asking the agent later ("Deploy the solution to the Finance folder of `<tenant>` and work through `open-items.md`").

A deploy ends by naming where the automation runs: each process with its folder, and each app's address, read from the deployment.

## Check it on the real application

When the build could not reach the applications, `live-checks/` lists what only they can settle, screen by screen. Work through it before the first production run: [Check and run on the real application](live-healing-pass.md).

## Share the results

The hand-off is written as Markdown for the next agent and the engineer. For other readers, ask the agent to turn it into what they read:

- **A reviewable record of the rebuild.** "Render the correspondence as a searchable HTML page, one row per step renamed, merged, split, dropped or added, with the reason." Whoever knows the old automation can then check the new one side by side. The [hand-off report example](../preferences-example/handoff-report-example.html) shows one shape; this works only when the build wrote the correspondence table, which it does when you ask for it before the build, in the request or in your [preferences file](preferences-and-standards.md)'s Hand-off standard; to get a report like it from every build, ask for both there.
- **A test-case document in your format.** Give the agent your template, or just its column headers, and ask it to fill it from the genome's acceptance criteria and the tests the build wrote: "Fill this test case sheet, one row per scenario, from the acceptance criteria and the built tests." The business reviews it before acceptance testing, as with any project.
- **An overview for the people who run it.** "Write a one-page overview of what this automation does, what it needs and who to call when it fails."

## Change it later

**To change what the finished automation does,** give the agent the ticket, or describe the change in a message, with the projects and the genome at hand:

1. You get one message before anything is changed: what will be different, what the genome already settled about it, and what your request leaves open, each question with a real case. A change request approved beforehand that leaves nothing open needs no such message.
2. After your answers the agent changes the projects and runs their tests. Everything the change does not touch stays as it is.
3. It then brings the genome in line with the changed projects.

A change that adds or retires a project, an application or a product is written into the genome first, and the projects are built from it. Any other change goes that way too when you ask to approve it in the genome beforehand.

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
| You confirm every reading | "Remove the inferred flags" | Every mark goes, and each reading it named is decided |

After a change to the genome that the projects do not hold yet, build again and name the projects built before, in the request or in the readiness file. The build changes them in place, after taking a copy, and the report lists every change it made to them.

A genome extracted only to document an automation has its own upkeep: [Keeping a documented automation current](existing-automations.md#keeping-a-documented-automation-current).
