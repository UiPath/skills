# Live Application Guide — driving a reachable application, its runs, and an authored genome's targets

Where the Live application answer names a reachable application — the target application or a comparable instance of it ([configuration-questions-guide.md](configuration-questions-guide.md)) — the build drives it as § Driving the application states and runs on it as § Runs states. An authored genome captures its targets there (§ Authored genomes); a migration explores it and heals its targets there ([live-migration-guide.md](live-migration-guide.md)).

## Driving the application

1. **Drive it yourself, read-only, outside the healing pass's runs.** Open pages, menus and lists, type into a field to make a popup appear, and cancel out; never submit, save or confirm. A sign-in is passed by the automation's own sign-in workflow, run locally once its targets are captured and it validates, reading the credential from its asset (a sign-in changes no data); before that workflow exists (a migration's exploration), or where no asset the build may read holds the credential, the user signs in. The secret is never typed on a command line or written to a file. Where another step the run does not take blocks the way — a page reached only through a step that writes — ask the user to get past that step, then carry on.
2. **Leave the machine as it was.** Record the window baseline before driving and close only the windows the build opened, as the owning skill's run procedure prescribes; never close what the Live application answer says must stay open.
3. **Use the UIA package's live capabilities** — driver default, attribute listing, selector evaluator, target validation, snapshot reload, element-interaction probes ([selector-translation-guide.md](selector-translation-guide.md) rule 15) — with their syntax routed from the package guide. Stale refs are normal: every capture re-mints them, a driver-default call can invalidate the refs of the capture it read from, and a click that re-renders a widget (a search box or prompt moving into a popup) invalidates its refs too; re-capture rather than retry.
4. **A comparable instance is checked through copies.** Copy the definition to a scratch file, give the copy that instance's scope, and run the validator against the copy with values present on that screen for its selector variables — the project's own definitions and scope are never pointed at the other instance.
5. **Captures and probes work in a scratch project in the working folder**, on the build's package versions, never in a project of the build — exploration's, the contract probe's and the healing pass's recaptures alike: every live command that captures names the scratch project, because a definition generated from a capture stores the capture's screenshot, whatever the screen showed, in that project's `.screenshots/` folder, and the owning skill's target-capture procedure registers what it finds in that project's Object Repository. Probe workflows are written there too; what a probe settles goes into the notes, so no part of the offline migration runs one.

## Runs — only on the user's yes

Where the Healing pass answer allows it, once the targets are checked (a migration's read-only check, an authored genome's validation on capture), on the instance and the data the answer named — the runs enter and change data in the systems the automation drives:

1. **Run the workflows and test cases the answer covers,** those the `run` rows name first, through the owning skill's debug-run procedure, with the run's settings pointing at the named instance.
2. **What the runs need only for the instance and the session they run on goes into a copy of the project, never into the project.** The copy attaches to the session the user opened in place of the automation's own start, sign-in, log-off and process kills of an application the Live application answer says must stay open; runs on an instance the export did not come from use records found there read-only, kept as a set of their own beside the migrated rows, never over them; a delivery to a system the runs must not reach is skipped. Each such change is marked in the copy. A fix for what the migration got wrong goes into the project, a target's through its spec entry, and the copy takes it again. Every change is classified as one or the other before it is applied.
3. **A target that fails** takes the owning skill's runtime selector-failure recovery; its accepted selector is folded into the spec entry as a recaptured one is ([live-migration-guide.md § Checking every target read-only](live-migration-guide.md)), and written back through the run's target tool.
4. **A failure is put down to the instance's data only with evidence:** the element the step reads, on screen in the case's own state, and the step compared with its last passing run. A step that passed before a fix and fails after it is that fix's regression.
5. **A step that went through can still be a miss**, and a miss is fixed like a failure:
   - a target found only through a semantic step or another fallback, which a target carries only where the user or the owning skill's recovery added one: the run log warns `<target> was found using fallback method '<method>'.`, every lookup first waits out the strict step's timeout, on every item of a loop, and nothing confirms the fallback reached the intended control — a target is healed when its strict selector resolves it;
   - a read or a collection that came back empty while the screen showed something to find;
   - a pick whose verify passed on another entry than the step asked for.
6. **A fix re-runs every workflow and test that uses what it changed**, as [execution-guide.md § 3.2](execution-guide.md) states for acceptance fixes.
7. **Every data change the runs made** goes into the hand-off's README, under Data the runs changed ([handoff-guide.md](handoff-guide.md)), or into the completion report's section for it ([completion-report-guide.md](completion-report-guide.md)).

The runs are the local runs the acceptance verdicts cite ([execution-guide.md § 3.1](execution-guide.md)), and each `run` row closes with what its run showed.

## Authored genomes — capturing targets live

An authored genome has no export, so its targets are captured, not migrated. Where the Live application answer names a reachable application:

1. **Drive it** as § Driving the application items 1–4 state; exploration's notes and the contract probe are a migration's.
2. **Capture each target in the project of the build** through the owning skill's target-capture procedure, the screen in the state the step needs, so it registers in that project's Object Repository; item 5's scratch project holds probes only.
3. **Validate each captured target's strict selector** with target validation; one that does not resolve, or resolves another node, is captured again.
4. **Read the data a step parses from the screen before writing the parsing**: the text a list, table or page gives the driver, saved to the working folder in every form the genome names that the application shows now (each record type, a row with and without an optional field, a later page), and the parsing tested against those copies. A form the application does not show now is a live check the report lists.
5. **Runs** follow § Runs, on the Healing pass answer.

Where the answer is Neither, each UI activity gets the owning skill's placeholder target, and the report lists every placeholder with the live check it owes.
