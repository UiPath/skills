# Get a genome

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 1 of 5

**Goal:** a genome you can review, with your answers in it.

Say what you have. The agent writes the genome with `uipath-planner`, checks it, and then offers to go through what is open. Already have a genome? Go to [Review the genome](review-the-genome.md).

## What to say

| You have | Say | The agent |
| --- | --- | --- |
| An idea, an SOP, a transcript or a PDD, to be built from a genome you approve | "Write a genome for `<document or idea>`, then build it" | Asks what would change the design, writes the genome, goes through the open points with you, and builds it once you approve it ([Straight on to the build](#straight-on-to-the-build)) |
| An idea, an SOP, a transcript or a PDD, to be read before anything is built | "Write a genome for `<document or idea>`. Do not build anything in this run." | Asks what would change the design, writes the genome, and offers to go through the open points, now or later |
| A process document whose design several people have to sign | "Design a solution from `<document>`" | Asks whether to decide on its own or pause at checkpoints for your review, and where the automation will run. Writes a solution design (SDD) and stops there. Ask for the genome when the design is agreed: "Write the genome" |
| A solution design already agreed | "Write a genome from `<sdd>`" | Writes the genome of that design, names the SDD in it, and asks only what the design leaves open |
| An automation you run, to rebuild it now | "Migrate `<folder>` to UiPath", or "Write the genome of `<folder>`, then refactor it" for a UiPath project | Asks for what sits beside it, reads it, writes the genome, goes through the open points with you, and builds it once you approve it. [Existing automations](existing-automations.md) covers what it asks |
| An automation you run, to document it or to rebuild it later | "Extract a genome from `<folder>`" | Reads every file, asks for what sits beside the source, and writes down every step |
| A product to try, with no process of your own | "Propose a demo scenario with `<product>`" | Asks which products to exercise and which systems are within reach, then offers up to three scenarios to pick from |

"Build a robot for `<idea>`", "Build `<sdd>`", "Build `<pdd>`" and "Refactor `<folder>`" on their own ask for no genome. The skill for the product builds from your idea, your projects or your design, once you have answered what the design leaves open. A PDD gets a design (SDD) first. When the work takes several projects, or several UiPath projects are to be refactored, the agent offers a genome in one line; say no and it goes on without one.

Name your inputs in the same request: the documents, the files the automation reads, the test data, the preferences file ([Gather what you know](gather-your-inputs.md)).

A request can name its skill: "Use the `uipath-planner` skill to extract a genome from `<folder>`". Do that when the agent takes another route.

## What it asks, and when

**Before it writes, little.** The agent first looks at your files and at the applications you let it open. For a new automation it then asks only what it would have to write the genome again for, as multiple choice in at most two rounds:

- what the description leaves open about its shape: what starts the automation, how much work there is, which steps a person decides, how each system is reached, and what is in scope;
- where the robot will run;
- whether you have a preferences file.

For an automation you run, it asks only for what sits beside the source ([What extraction asks](existing-automations.md#what-extraction-asks)).

**Once the genome is written, the rest.** Every other point only a person can settle is in the genome, with its options and the role that answers it, so you can read what each one rests on. The agent offers to go through them with you:

- a few at a time, as multiple choice; each question shows what happens today or in one real case, and what each option would do;
- "I don't know yet" leaves a point open, and "Not now" leaves them all open until you have looked them up;
- what the agent is nearly sure of comes as statements to confirm or correct.

It checks your answers against your files and asks again about whatever they open. A question that belongs to somebody else stays open in the genome with the role that answers it, and nothing is built until it is answered. To have the questions first, say "Interview me before you write it".

**Before the build, what the build needs:** which applications it may run the robot on and with which data, what it may create in your tenant, where the project goes ([Build](build-the-genome.md#what-it-asks)).

Two requests are asked differently:

- **A design (SDD) from a process document.** When a point that changes the design is open (the product, the scope, the architecture), the agent offers to interview you, in a message of its own, and waits for your answer. Accept, and it asks those points a few at a time; you can stop or take the defaults at any moment. The other open points go into the SDD as questions, each with the role that answers it. "Interview me before you write it" in your request accepts the offer ahead.
- **A run with nobody to answer, or a request that says to ask nothing.** The agent asks nothing and writes each gap down as an open question.

Whatever nobody has answered is written into the genome: a value becomes a Configuration Question with a default, and a choice becomes an Open Decisions entry with what the genome describes until someone decides. [Answer the open questions](answer-the-open-questions.md) covers both.

## What you get

- **One file, `<name>-genome.md`:** what the automation does, its rules, messages, failures and acceptance criteria, then how it is set up and which UiPath skill builds each part. With several projects, each has a file of its own in the folder `<name>-genome/`, and this file holds what they share. [What a genome holds](what-a-genome-holds.md) shows the format.
- **An SDD beside it,** in two cases: you designed from a document (the SDD came first), or you asked for one, in the request ("… and write the SDD") or afterwards ("Write the SDD for `<name>-genome.md`"). It holds the same automation in the solution-design form people review, and ends with every question still open, each with the role that answers it.
- **Without an SDD,** the genome holds the questions still open, and "Interview me on the open questions" asks them.

## Straight on to the build

A migration, and any other request that asks for the genome and the build, go on to the build in the same way:

1. **You go through the open points,** as described above. While one is open, the genome waits.
2. **You approve the genome from one message.** It names the projects, what the automation will do in the cases you did not mention or, in a rebuild, what will differ from today, and what the agent decided itself. Nothing is built before your yes.
3. **The build follows on your yes.** It first asks what it needs to know itself. Afterwards the hand-off folder says which file each step stands in and what was checked, so the automation can be changed later.

## How the run ends

A run that goes on to the build ends as [Build](build-the-genome.md) describes. Any other run ends with a message that names the files and says that the genome is ready to build, or lists each question still open with the role that answers it. It also says how to answer them: the interview, or an SDD for the people who are not in the session. It then asks "Want to adjust anything?".

> **Common mistake.** Approving the genome while other people still have to review it: the build starts on your yes. Add "Do not build anything in this run" to the first request, let them review it, then build.

Next: [Review the genome](review-the-genome.md).
