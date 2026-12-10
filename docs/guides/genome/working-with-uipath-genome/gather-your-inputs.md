# Gather what you know about the automation

[Working with UiPath genomes](../working-with-uipath-genome.md) › Before the first genome

**Goal:** everything the agent needs in one place before it writes the genome, so the genome has as few gaps as possible.

The agent reads only what you give it. It never searches your machine or your network for documents you did not name. What it does not have becomes a question in the genome: a value it cannot find becomes a Configuration Question, and a file it needs and nobody gave becomes an open decision about missing material, which leaves a placeholder in the build or stops it. Think of the agent as a developer joining the project: given only half the files, a person would leave the same gaps.

So give everything you have, even when you are not sure it helps. The agent reads an extra file in minutes; a gap found after the build means building again.

## What to gather

Not every automation has all of these. Collect what exists.

| What | Examples | What it gives the genome |
| --- | --- | --- |
| The automation itself | The project folder or the full export, at the version that runs in production | Every step, rule and value. The agent reads the source, so it never asks you what the automation does |
| What the automation calls | Other automations it starts, shared components it uses, kept in another folder or another export | Steps the genome can describe instead of naming as a call it cannot see into |
| Files it reads when it runs | Configuration workbooks, templates, lookup tables, the stored procedures and queries it calls | The values and the logic that live outside the code. Without them, each value is a question and each database step a guess |
| Documents about the process | A PDD, an SOP, a business requirements document, runbooks, an earlier SDD | Why each rule exists, who acts, volumes and what counts as success: what the source cannot show |
| Test data | Input files with the outputs they produced, test cases, a sample of real items | Acceptance criteria that test real cases, and test data for the rebuild |
| Run history | Job logs, error reports, tickets, recordings of a run; for a UiPath project, the Orchestrator folder it runs in | How often it runs and with what volumes, which failures happen, and how a run looks from outside. A UiPath project's job history also shows which entry points still run |
| The applications | Screenshots, the application's version, a test instance and who gives access to it | What the screens look like when the build cannot reach them |
| Where it will run | Automation Cloud, Automation Suite and its version, or a standalone Orchestrator; the Studio and Robot versions on the robot machines | The product choice, and projects that open and run there ([Set up](set-up.md#where-the-automation-will-run)) |
| Your libraries | UiPath libraries your team already publishes, and the feed they are on | Reuse instead of a second copy ([Many automations](many-automations.md#shared-components)) |
| Related automations | Which automation produces this one's input, and which uses its output | Interfaces that match the automations around it ([Many automations](many-automations.md#automations-that-depend-on-each-other)) |
| Your standards | A preferences file, a coding standards document | A build shaped the way your team works ([Write a preferences file](preferences-and-standards.md)) |

## Old documents are still worth giving

Documents drift from the automation: a PDD written before three change requests, an SDD nobody updated. Give them anyway. For an automation you already run, the source decides what the automation does: a document never adds, removes or changes a step, a rule or a value. It settles only what the source cannot show, such as why a rule exists, and the line it settles loses its *[Inferred]* mark. Where a document and the source disagree, the genome records the disagreement in the Source Map and asks you about it as an open decision, so you see every place the documents are out of date.

For a new automation, the document is the design: a PDD or an SOP is what the agent writes the genome from.

## How to give it

Put the material in one folder, one subfolder per kind if there is much of it, and name each path in your request:

```text
Extract a genome from C:\Work\Invoices\source.
Also read:
- the PDD and the BRD in C:\Work\Invoices\docs
- the configuration workbook the process reads: C:\Work\Invoices\config\Settings.xlsx
- the stored procedures it calls: C:\Work\Invoices\sql
- test inputs and the outputs they produced: C:\Work\Invoices\test-data
Our preferences file: C:\Work\standards\preferences.md
Do not build anything in this run.
```

If your request does not name them, the agent asks once, before it reads: "Besides the automation, do you have other resources for this process (PDD, SOP, runbooks, test evidence, recordings, tickets)? Paths or links, or none." It asks for your preferences file the same way.

When the automation calls another automation the export does not hold, the agent names it in its reading plan and asks once for its export. If you never give it, the genome describes the call (what goes in, what comes back) and the rebuild calls that automation without building it.

## Something turned up later

Give it at any time. Say "Here is the PDD too" with its path: the agent reads it and settles what it can in the genome, as above. A new export of the automation is a different request: say "The source changed" ([Change it later](after-the-build.md#change-it-later)).

## What never to give

Passwords and other secrets. The build never copies a secret: it declares one credential asset per account, and the password is entered in Orchestrator. Check also that you have the right to give the agent each file ([Set up](set-up.md#your-rights-and-your-setup)).

Next: [Write a preferences file](preferences-and-standards.md), or, if your team has one, [Get a genome](get-a-genome.md).
