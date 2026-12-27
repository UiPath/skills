# Existing automations

[Working with UiPath genomes](../working-with-uipath-genome.md)

**Goal:** a genome of an automation you already run, and a clear choice of what to do with it.

A genome can be read out of an automation you run today. You then choose what to do with it:

| You want | Say | You get |
| --- | --- | --- |
| A document of what runs today | "Document `<folder>`: extract its genome" | A genome with every step; add "and write the SDD" for the document people review. Nothing is built |
| An automation that is not a UiPath project, or a test suite, rebuilt on UiPath | "Migrate `<folder>` to UiPath" | A genome you approve, then a rebuild that keeps the source's names and shape, with every difference listed |
| The automation on the UiPath products that fit it, or a UiPath project rebuilt | "Write the genome of `<folder>`, then refactor it" | A genome you approve, then a rebuild re-authored per product, proven beside the source before the switch |
| A genome to rebuild from later, or by other people | "Extract a genome from `<folder>`: we will rebuild it later" | A genome with every step, to review and settle first. Build it when you are ready |
| Ideas for a better shape first | "Extract a genome from `<folder>` and check the refactoring opportunities" | The genome, then a discussion of where the rebuild may be better shaped than the source ([Reshape it before the build](review-the-genome.md#reshape-it-before-the-build)) |

A document request is one that asks for the automation to be documented, recorded as built, or catalogued to be built again without its source. "Extract a genome" with no purpose is not one: its refactor questions recommend a rebuild's answers rather than keeping the source as it is, and it stops before the build. Say what you want the genome for.

Before you start, collect what sits beside the automation: its documents, the files it reads when it runs, its test data and its run history ([Gather what you know](gather-your-inputs.md)).

## When the rebuild follows

A migration, and a refactor whose genome you ask for, go on to the build in the same session, for one project or several, and for a test suite. The genome then holds what the automation does, every rule, message and failure, what was decided, and how it will be set up on UiPath. The steps stay where they are: the genome gives the course of each process in a few steps and names the part of the source that holds the rest, and the build reads it there.

The agent says so in its first message. Ask for every step to be written down instead when people will study or sign off the automation step by step first, or when whoever builds it will not have the source. When the source is too large for two agents to build, the agent recommends it and you decide.

1. **All questions come in one message,** before anything is written: what people do around the automation, what the source leaves open, what looks wrong, how it is set up on UiPath and divided into projects, and what the build may use. They take the place of the interview and of the build's own questions.
2. **You approve the genome from one message.** It names the projects, what will differ from today, what is dropped, and what the agent decided itself. Nothing is built before your yes.
3. **The result can be tried on stand-ins.** When a website, a web service or a desktop application cannot be reached from the build machine, the agent can write a small program that answers as the old automation expects, and run a copy of the new automation on it with invented data. This finds wrong selectors and wrongly handled answers. It does not show how the real system looks or behaves today. The agent asks you first.
4. **The build writes into the genome what was built:** which file each step stands in, what it took over from the old automation, and what was checked. The hand-off folder holds two lists: `open-items.md`, the setup before the first run, and `live-checks.md`, what to check on the real applications.
5. **The steps can be written in later,** into the same file. Say "Write the steps in": before the build they come from the source, afterwards from the finished projects. It is worth having when other people will maintain the automation or need its documentation, or when you want a process map.

To change the automation later, say what should change: [Change it later](after-the-build.md#change-it-later).

## What extraction asks

Extraction reads the source; it never asks you what the automation does. When the rebuild follows, its questions are the ones [above](#when-the-rebuild-follows). When the genome is all you asked for, it asks, once, for what it cannot read:

1. **What sits beside the source:** the related documents (PDD, SOP, runbooks, test evidence, recordings, tickets) and your preferences file, unless your request names them or says there are none. For a UiPath project, also the Orchestrator folder it runs in, whose processes, triggers, bindings and job history it reads without changing anything.
2. **Two reading choices:** when the source has parts nothing uses today, such as a library workflow nothing in the export calls, whether the genome also carries them, so the rebuild keeps them for a caller to come (recommended: only what the entry points reach, with the rest named in the Source Map); and, when the reading runs in parts, which model the parts run on and how many run at once.
3. **Its reading plan,** in one message, before it reads: the components, the parts with their sizes, and every automation the source calls that the export does not hold, asking once for its export. It then goes on without waiting: the plan is stated so you can redirect it.
4. **The target design, per component,** once the genome is written: which UiPath product each component runs on, whether to fold a component that only re-reads what another already knew into that one, and, for a UiPath project, whether to retire an entry point that has not run in the period it could read. A request to document the automation is not asked: the genome takes the answers that keep the source as it is, and the closing message names them.

It then reads every file, verifies each bug it suspects in the source itself before writing it down as a defect, and writes where everything came from in the Source Map, so you see every part of the source the rebuild leaves out. Once the genome is written, it offers to interview you on what is still open.

## What an extracted genome adds

**The Source Map** ties the genome to the source. It names the source and when it was read, the part of the source each step came from, the documents it read and what each settled, and what no step rebuilds:

```text
| Not covered | none | The one entry point is covered |
| Unused | none | All three workflows are reached from `Main.xaml` |
| Finding S3 — total matched inside "Subtotal" | `ExtractInvoiceFields.xaml` line 25 | Source defect. […] Intent from the step's name "Total amount after 'Total'" only (D3) |
```

Check the `Not covered` and `Unused` rows when you review: they are the parts of the source the rebuild leaves out. A `Not covered` object is also a decision, open until you have said that it stays out. An `Unused` one is a decision only when the project calls something by a name it works out while it runs, since that could be the unused part. When a rebuild of several projects merges, splits or drops parts of the source, the Source Map's as-is process map draws the source as it runs, beside the Process Map of the rebuild.

### Source defects

Source defects are bugs in the source. When the rebuild follows, each one is a question in the message you get before the genome is written, with what it does to one real case; what you decide stands in the step or rule and under Differences from the Source. In a genome with every step, each is written at the step where it acts, with what the source does and what it evidently meant to do. What the rebuild does with one then depends on how the intent is known:

| The intent is | The rebuild | Your part |
| --- | --- | --- |
| Stated by the source: a comment, a log text or another copy of the step says what was meant | Does what was meant | When the fix changes no business outcome, an SDD lists it under "Defects the rebuild fixes": name any you want kept as the source has it. When it changes one, it is an open decision, and the build waits for your ruling |
| Shown only by what the step is for | Is described with the source's behaviour, bug included, until you rule | It is an open decision, and the build waits for your ruling |

A request that says the rebuild keeps today's behaviour ("rebuild it as it behaves today, defects included") changes the first row: every defect outside the changes the request names then keeps the source's behaviour, and what was meant is offered as a ruling.

A ruling reads like any other answer. This defect was found in a project that reads invoice totals from PDF text:

```text
**Source defect:** `Total` is matched anywhere, so a `Subtotal` printed before the total is read as the total. Evident intent, from the step's purpose only: the invoice's total. User ruling (<date>): keep the source's matching — the first `Total` anywhere (D3).
```

Here the owner kept the source's behaviour. Either answer is theirs to give, and the genome records what was decided and when. To question a finding, say "Is this really a defect? Check it against the source".

## Not a one-to-one translation

A genome says what the automation does, not how the source did it. However closely a rebuild follows the source's steps, the mechanics underneath are written the UiPath way:

| In the source | In the UiPath build |
| --- | --- |
| One automation whose parts need different UiPath products, such as a flow that starts robot work | A project per product: a coordinator and the processes it starts, each built by its own UiPath skill |
| Shared procedures kept as libraries of their own | A library each, packed and installed as a package by every project that uses it. Where several libraries drive the same application, the agent asks whether to make them one, and recommends it |
| A loop over items with hand-made retries and status | Split as you choose: one process, a producer and a consumer, or one process with a queue; REFramework when picked |
| A target recorded per step or per window | One Object Repository element per control, shared by every step that uses it; a widget that repeats on many fields is one element that takes the field's label |
| A wait-and-check step after each action | Verification on the action itself; a separate check only where the outcome changes what happens next. A test's checkpoints stay assertions |
| Passwords and hosts in files or code | One credential asset per account; per-environment values as settings |

Kept as the source has it: every business rule, outcome and log line, the schedule, the settings and fallbacks, and every output. The source's own log file is rebuilt only when the genome treats it as data the automation uses, or you ask for it.

What changes is listed with its reason, in the genome's Differences from the Source: a source defect fixed because the source states what was meant or you ruled so, a refactor answer, or a platform limit.

## Rebuilding an existing automation

A genome extracted from an existing automation is rebuilt in one of two ways, both keeping what [the source has](#not-a-one-to-one-translation).

**As it is.** The build keeps the source's step names, order and folders, so whoever knows the old automation can check the new one side by side. The genome's Record of the Build says which file each step stands in and what it took over from the source. Every difference keeps its reason: a workflow renamed, merged or split names its source step in a `Built from` annotation, an added step says why it is there, and a dropped step is listed with the reason. If you want the differences in one table, ask for the correspondence table in the request or your preferences file. How closely the build follows the source is your choice. The first is what you get when you say nothing:

1. Names, and the shape wherever UiPath's way does not differ: a workflow or loop whose work one or a few UiPath activities do becomes those activities, and the libraries left merge by application.
2. Names and shape throughout.
3. The build's own names and grouping.

### As a refactor

Every part is re-authored on the UiPath product its shape fits, and the build names its steps in the business's words. A UiPath project is rebuilt as a refactor; a smaller change is made in the project itself. The product is chosen for the shape, never as an upgrade, and every capability it relies on is checked first:

| Its steps | UiPath product |
| --- | --- |
| Screens, or work only the robot's machine reaches | RPA process, Portable unless an activity exists only for Windows |
| Connector and HTTP calls, a short run of few steps | API workflow |
| Connector and HTTP calls in a long run, with waits, or with every run inspectable step by step | Maestro flow |
| Items worked one by one, each retried and reported on its own | An RPA process that takes the queue and starts each item's connector and HTTP work as an API workflow |
| A step that waits for a person | A task in Action Center inside a long-running RPA process, or the coordinator's own human task |
| Waits of days, events or timers, parallel branches, or several automations that run on their own | Maestro flow, BPMN process or case |
| A rule table, a document-extraction model, judgment no rule decides, code several parts call | A decision table, extraction model, agent or function of its own, when the business maintains it apart, it is trained, or several parts call it |

A refactor is proven before the switch, with a way back:

1. **Questions**, in the one message before the genome is written. For each component: rebuild or retire it (retire only when its owner confirms nobody uses it), fold it into another when it only re-reads what that part already knew, and the product it runs on. For the whole: what to do about each thing that looks wrong, how the new automation takes over (first beside the old one without writing anything, or at once), how a run reports what it did, and which identity each connection signs in as.
2. **The genome you approve is the plan.** It holds the decisions, every output the rebuild produces differently with its reason, and the outputs it keeps.
3. **Tests first.** Before a step's logic is written, its tests pin what the source does for every rule and branch, texts compared word for word; recorded runs are replayed when you have them.
4. **Shadow,** when you chose to run beside the old one first. The rebuild runs beside the source on the same inputs and records what it would write instead of writing it; a comparison lists each item as the same, different as the plan expects, or to look at.
5. **Write test,** in the same case. One item written for real and read back.
6. **Switch**, in one change window: the source's triggers off and its jobs finished first, so two implementations never write at once; a rollback ready; the source kept deployed until it is retired. The cutover steps are the last open items ([After the build](after-the-build.md#open-items)).

A change needs a reason: a source defect, your ruling, a refactor answer or a platform limit, each listed with the difference it makes. A retried write first checks that it has not already gone through.

## Keeping a documented automation current

A genome extracted to document an automation goes stale when the automation changes. Say "The source changed": the agent finds what differs from the source the Source Map records, reads those parts again and rewrites only the steps they touch. Your edits elsewhere stay. When projects were added, removed or regrouped, the extraction runs again from the start and keeps the edits the source does not contradict.

Next: [Review the genome](review-the-genome.md).
