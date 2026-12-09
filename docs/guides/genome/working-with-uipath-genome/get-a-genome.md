# Get a genome

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 1 of 5

**Goal:** a genome you can review, and a list of what is still open.

Say what you have, and the agent writes the genome with `uipath-planner`, checks it, names the questions still open and asks what to change. Already have a genome? Go to [Review the genome](review-the-genome.md).

## What to say

| You have | Say | The agent |
| --- | --- | --- |
| A PDD or another process document | "Design a solution from `<document>`" | Asks whether to decide on its own or pause at checkpoints for your review, and where the automation will run. Writes a solution design (SDD) and stops there. Ask for the genome when the design is agreed: "Write the genome", or ask to build it |
| A solution design already agreed | "Write a genome from `<sdd>`" | Writes the genome of that design and names the SDD in it |
| An idea, an SOP or a transcript | "Write a genome for `<idea>`" | Offers to interview you first on what decides the design (the product, the scope); declined, it asks one round of questions on the largest gaps |
| An automation you run | "Extract a genome from `<folder>`" | Reads every file and asks only for what sits beside the source. [Existing automations](existing-automations.md) covers what it asks and what an extracted genome adds |
| A UiPath project to refactor | "Refactor `<folder>`" | Extracts the genome with your refactor answers in it, waits for your edits, then builds |
| A product to try, with no process of your own | "Propose a demo scenario with `<product>`" | Asks which products to exercise and which systems are within reach, then offers up to three scenarios to pick from |

Name your inputs in the same request: the documents, the files the automation reads, the test data, the preferences file ([Gather what you know](gather-your-inputs.md)).

A request can name its skill: "Use the `uipath-planner` skill to extract a genome from `<folder>`". Do that when the agent takes another route.

## What it asks before it writes

As little as it can.

- **From a document or an idea,** it asks where the automation will run when neither your request nor its documents say. When a point that changes the design is open (the product, the scope, the architecture) and someone is there to answer, it then offers to interview you, in a message of its own, and waits for your answer. Accept, and it asks those points a few at a time, its first batch also asking whether you have a preferences file; you can stop or take the defaults at any moment. Decline, and it asks one round of questions on the largest gaps, then writes. The offer is not made when a design run decides on its own, from a solution design already agreed, or in an unattended run. "Interview me before you write it" in your request accepts it ahead.
- **From an existing automation,** it never asks what the automation does: it reads it. It asks only for what sits beside the source, then which UiPath product each part runs on ([What extraction asks](existing-automations.md#what-extraction-asks)).

Whatever it does not ask, it writes down: a value becomes a Configuration Question with a default, and a choice becomes an Open Decisions entry with what is built until someone answers. Those are the open questions you settle next.

## What you get

- **One genome per project:** its steps, business rules, acceptance criteria and the UiPath skill that builds each part. With several projects, also a process genome that holds the map, the handoffs and the deployment. [What a genome holds](what-a-genome-holds.md) shows the format.
- **An SDD beside it,** in three cases: you designed from a document (the SDD came first), you extracted to document an automation in a session you take part in (an unattended run writes one only when asked), or you asked for one ("Write the SDD for `<name>-genome.md`"). It holds the same automation in the solution-design form people review, and ends with every question still open, each with the role that answers it.
- **Without an SDD,** the genome holds the questions, and "Interview me on the open questions" asks them.

## How the run ends

The closing message names the files, counts the open questions by kind and by who answers them, says how many must be answered before the build, and tells you how to answer them: the interview, or an SDD for the people who are not in the session. An extraction offers the interview there and then. It then asks "Want to adjust anything?".

> **Common mistake.** Asking for the genome and the build in one request when you have not seen the genome yet. Add "Do not build anything in this run" to the first request, review, then build.

Next: [Review the genome](review-the-genome.md).
