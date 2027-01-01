# Execution Journeys Catalog — turn-budgeted build journeys

<!--skill-flavor:host-scope:start-->
<!--skill-flavor:host-scope:end-->
What every journey shares (source precedence, gate versus runtime proof, sequential gates, failure exits, cross-session memory) is in [execution-maps-guide.md](execution-maps-guide.md). Each row is one assistant message.

## Journey: Greenfield XAML (no UIA)

No `project.json` exists before T1 and only the untouched scaffold after it, so the skip gate trips ([environment-setup.md § Skip gate](environment-setup.md#skip-gate-nothing-to-discover-yet)): no discovery; the context files are written at T5. A parent-directory `ls` opens T1's chain.

| Turn | One message |
|---|---|
| **T1 — Scaffold + context** | One `Bash` chain: `uip rpa init --name "<NAME>" --location "<PARENT_DIR>" --template-id BlankTemplate --expression-language <VisualBasic\|CSharp> --target-framework <Windows\|Portable> --output json` (Rule 2a) `&&` `uip rpa packages versions --package-id <PackageId> --include-prerelease --project-dir "<PROJECT_DIR>" --output json` per package the request names `&&` `node -e "require('fs').rmSync(process.argv[1],{force:true})" "<PROJECT_DIR>/Main.xaml"`. In parallel: Grep `^### ` on [common-activity-card.md](common-activity-card.md) and [common-pattern-card.md](common-pattern-card.md) (Rule 21); Grep `^## ` on [xaml/common-pitfalls.md](xaml/common-pitfalls.md) (Rule 22); ask the package version question ([§ Sequential gates](execution-maps-guide.md#sequential-gates--never-batch-across-these)); recall memory; fan out `activities find` for off-card activities. |
| **T2 — Vet** | In parallel, Read: [xaml/xaml-basics-and-rules.md](xaml/xaml-basics-and-rules.md) whole (Rule 22); the card entries the plan needs (a card whole beyond 5); every pitfalls section whose heading matches a planned activity, property or feature, unsure → read it (an activity chosen later: its section with its doc, [SKILL.md § Step 2](../SKILL.md#step-2--find-activity-docs)); `project.json`; the [xaml/xaml-editing-catalog.md](xaml/xaml-editing-catalog.md) entries for operations the cards lack; off-card docs, plus their `get-default-xaml`. Not `Main.xaml`: T1 deleted it. |
| **T3 — Author + install** | Row processing decides its design first: per-row parse + validate + branch + accumulate escalates to code ([data-manipulation-guide.md § Choose the approach](data-manipulation-guide.md#choose-the-approach)); the pattern card's `ForEach` shapes cover only one `If`/`Switch` per row. `Write` each workflow whole (Rule 18), with any data files it reads; `Edit` `project.json` `fileInfoCollection` for test cases (Rule 10); one `Bash` `uip rpa packages install` for every package at the versions T1 settled ([cli-reference.md § packages install](cli-reference.md#packages-install)); on `Invalid packages input`, run `uip rpa packages install --help`. |
| **T4 — Gate** | One sequential `Bash` chain: `uip rpa validate --file-path "<RELATIVE_FILE>" --project-dir "<PROJECT_DIR>" --output json` per written file `&&` `uip rpa build "<PROJECT_DIR>" --output json` `&&`, when outputs are observable without an external system or UI, `uip rpa run --file-path "<RELATIVE_FILE>" --project-dir "<PROJECT_DIR>" --skip-build --output json` on the entry point, its input cut to two items where it loops over items, `&&` `cat` every requested output file. `--file-path` is relative to the project directory. |
| **T5 — Report** | No shell calls. Judge T4's verdict fields and output against the request: wrong or empty output behind a clean gate is a silent failure ([execution-maps-guide.md § Failure exits](execution-maps-guide.md#failure-exits)). In parallel: `Write` `.claude/rules/project-context.md` and `AGENTS.md` per [environment-setup.md § Project Context Discovery](environment-setup.md#project-context-discovery), step 3 (first line `<!-- discovery-metadata: cs=N xaml=N deps=N -->`; in `AGENTS.md` between `<!-- PROJECT-CONTEXT:START -->` and `<!-- PROJECT-CONTEXT:END -->`; no Read or Grep first), qualifying memory `Write`s, and SKILL.md § Completion Output. Nothing runs afterward. |

The rows name the reads every build of this kind needs; read other references only when a rule's trigger fires (SKILL.md and xaml-basics-and-rules.md name them) or a step fails, `environment-setup.md` included. The first chain call pays the cold host restore (30–90 s): do not split it to watch progress. `init` may return `success: false` while creating files: check that `project.json` exists before retrying.

**Repair cycle:** one turn `Edit`s one root cause (Rule 19, Package first: a skipped `packages install` fails before activity issues), the next reruns the batched gate. A card-covered failure rechecks the card, never discovery. Build only once every file validates. More than 2 errors of unclear origin: bisect (Rule 18). At most 5 attempts per loop (Rule 3).

## Journey: Brownfield XAML edit

| Turn | One message |
|---|---|
| **T1 — Context** | [environment-setup.md § Skip gate](environment-setup.md#skip-gate-nothing-to-discover-yet) first, the discovery subagent only when it does not trip (a tripped gate leaves T3 nothing to wait for). In parallel: Read `project.json` and the target `.xaml`; the card and pitfalls Greps of greenfield T1; `packages versions` for every package the edit uses; recall memory; off-card `activities find`. |
| **T2 — Vet** | Read [xaml/xaml-basics-and-rules.md](xaml/xaml-basics-and-rules.md) whole (Rule 22) and the card entries, matching pitfalls sections, editing-catalog entries and off-card docs the edit needs; ask the package version question when one is due. |
| **T3 — Edit** | Only after T1's discovery result has arrived or the gate tripped. Batch `Edit`s, each anchored on its own block (same-file edits serialize; overlapping anchors fail); `packages install` at the versions T2 settled. |
| **T4 — Gate** | Greenfield T4's chain over every edited file. |
| **T5 — Report** | As greenfield T5, except the context files: the discovery agent wrote them, so do not read or rewrite them (the next session judges staleness by counts). A tripped gate means writing both as greenfield T5 does. |

## Journey: Greenfield coded

| Turn | One message |
|---|---|
| **T1 — Scaffold + context** | One `Bash` chain: greenfield XAML T1's `init` `&&` `packages versions` per known package; ask the package version question beside it. In parallel, Read [coded/codedworkflow-reference.md](coded/codedworkflow-reference.md) and [coded/operations-guide.md](coded/operations-guide.md), each up to its `## Conditional Sections` marker, plus [operations-guide.md § Initialize a New Coded Project](coded/operations-guide.md#initialize-a-new-coded-project) and [assets/codedworkflow-template.md](../assets/codedworkflow-template.md); recall memory. |
| **T2 — Author + install** | `Write` each `.cs`; Read and `Edit` `project.json` for `entryPoints` (Rule 15) and `fileInfoCollection` (Rule 10); `packages install`; Read the sections the services used need in each package's `.local/docs/packages/<PackageId>/coded/coded-api.md` ([coded/codedworkflow-reference.md § Coded Quick Reference](coded/codedworkflow-reference.md#coded-quick-reference)). |
| **T3 — Gate** | Greenfield XAML T4's chain over every written file. |
| **T4 — Report** | As greenfield XAML T5. |

## Journey: Brownfield coded edit

The brownfield XAML journey with coded reads and no pitfalls turn: T1 Reads the target `.cs`, [coded/codedworkflow-reference.md](coded/codedworkflow-reference.md) and [coded/operations-guide.md](coded/operations-guide.md) up to their `## Conditional Sections` markers, the operation sections that file's § Task Navigation — Coded names, and the sections the services it touches need in each package's `.local/docs/packages/<PackageId>/coded/coded-api.md`, with `packages versions` for every package the edit uses; T2 `Edit`s, only after T1's discovery result or a tripped gate, and asks the version question when due; T3 runs `packages install` `&&` the gate; T4 reports.

## Journey: UIA capture + build (XAML)

Budget: about 4 fixed turns + 3 per capture screen + a 2-turn debug cycle; a new project adds T1–T2. Capture serializes across screens by application state (complete, then advance, per the target-capture orchestration reference the UIA package guide routes); never batch across an advance. Concrete UIA CLI syntax: `{PROJECT_DIR}/.local/docs/packages/UiPath.UIAutomation.Activities/ui-automation-guide.md` § Documentation.

| Turn | One message |
|---|---|
| **T1 — Scaffold (new project)** | Greenfield XAML T1's `init` chain, `UiPath.UIAutomation.Activities` among its `packages versions`, with the version question beside it. In parallel: Read [uia-starter-guide.md](uia-starter-guide.md) whole (its minimum version bounds the question); the card and pitfalls Greps. |
| **T2 — Install (new project)** | One `Bash` `packages install` at the settled versions; `Edit` `runtimeOptions.requiresUserInteraction` to `true` in `project.json` ([environment-setup.md § After Creation](environment-setup.md#after-creation)). The package docs exist only after it, so T0 cannot share this turn. |
| **T0 — Reads + pre-flight** | In parallel: Read [uia-starter-guide.md](uia-starter-guide.md) unless T1 did and the package core guide, both whole, and the target-capture orchestration reference as the core guide's § Configuring Targets says, plus, when the plan reads a value from the screen, the guide its § Reading Values from the UI names before capture; check prerequisites (Rule 7a); one `Bash` window baseline through the UIA snapshot CLI; the card and pitfalls Greps unless T1 ran them; build the element checklist from the user's manual steps. |
| **Per capture screen** | One run of the create target procedure for all checklist elements on the screen, through OR registration; then the in-page advances and text checks of the capture loop the core guide's § Multi-Step UI Flows routes to; then one state advance with the interact CLI to reach the next screen. No other interaction, and none to test behaviour. |
| **T-vet — after all screens** | In parallel, Read: the package's XAML authoring guide as the core guide's § Documentation says and the task guides it makes mandatory for the captured controls (both routed from the core guide § Documentation); [xaml/xaml-basics-and-rules.md](xaml/xaml-basics-and-rules.md) whole, the matching pitfalls sections and card entries (Rule 22); each off-card activity's doc plus `get-default-xaml`. |
| **T-author** | Finish the Capture-First Fast Path prerequisites ([uia-starter-guide.md](uia-starter-guide.md#capture-first-fast-path)); `Write` every screen's activities once (Rule 18). |
| **T-gate** | One sequential `Bash` chain: attach the OR targets per the package's target-attachment guide `&&` `validate` with relative `--file-path` on every edited file `&&` `build`. |
| **Debug cycle** (consent-gated, [uia-policies-catalog.md § Running UI Automation Workflows](uia-policies-catalog.md#running-ui-automation-workflows)) | One `Bash` chain: window baseline `&&` `debug start`, the input cut to two items where the robot loops over items, `&&` `execution cancel` `&&` re-list windows. Next turn: diff, reset the apps the run drove and close stray windows in one interact-CLI `Bash`; a reset that raises a prompt the run never captured adds one snapshot-and-answer turn. The message that finishes cleanup reports, as greenfield T5. Read the verdict from the `debug start` envelope; never redirect it to a file to parse later. |

Batch Object Repository definition updates, registration and linking as sequential CLI chains, one `Bash` call per phase; split only when a later call needs a returned reference or a file edit. Link screens before elements, and verify links in the files. State advances and consent stay gates.

Coded: settle the skip gate and any discovery it calls for, then install the needed packages and `Write` the empty `[Workflow]` stub before T0's window baseline (Rule 19a: the first command that loads the project snapshots the coded partials; a missing stub then means `CS0246`/`CS0103`). In T-vet, one `Bash` per-file `validate` regenerates `.local/.codedworkflows/ObjectRepository.cs`; Read it at the start of T-author and write targets as `Descriptors.*`, never string names.

Author once after capture (package guide § Multi-Screen Authoring), with every OR reference in the conversation; only a long capture (5+ screens) under real context pressure interleaves per-screen authoring, and `validate`/`build` still run once at the end. For later screens in the same window, pass the previous OR screen reference into the next run of the create target procedure to skip the screen lookup (the package's invocation guide, routed from § Documentation). Indication fallback (a physical user click) and every interact advance stay sequential. A selector failing at debug time goes through the recover selector flow; never hand-edit selectors.
