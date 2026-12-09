# Write a preferences file

[Working with UiPath genomes](../working-with-uipath-genome.md) › Before the first genome

**Goal:** one file that tells every genome and every build how your team wants UiPath automations built, so nobody answers the same questions twice and every build comes out the same way.

## Why it matters

A build asks the questions every UiPath project must settle: the template, the project type, where settings and logs go, how libraries are laid out. Your team also has rules no build asks about: how workflows are named, how large one may grow, which activities to use for mail, how errors are reported, what the hand-off looks like. Without a file, each build asks the first kind again, and makes its own choice for the second. The result works but looks different from what your team maintains, and the review turns into a list of changes.

A preferences file holds both. Give it once, and the planner applies it while it writes the genome, and the build reads it before its first question.

## What it holds

Start from the planner's template, [`preferences-template.md`](../../../../skills/uipath-planner/assets/templates/preferences-template.md). It has three parts:

| Part | What goes in it | Example line |
| --- | --- | --- |
| **Standing answers** | One line for each build question the file answers for every genome: settings store, project template, target framework and expression language, workflow type, library layout, log target, source fidelity in a migration, package feed | `Log target: Orchestrator's job log, not the source's logging components.` |
| **Standards** | The rules the build follows beyond the genome: a standards document by path, naming, project structure, logging, error handling, UI automation, code, testing, packaging and versioning; add any other your team keeps, such as the hand-off's format | `Workflows: no workflow holds more than 20 activities; a longer step is split into workflows named after what each does.` |
| **Left open** | The questions the file leaves to each build, by name | `Settings store, Package feed.` |

A line you leave out is asked each time. A filled-in example, written for a team that rebuilds existing automations: [migration-preferences.md](../preferences-example/migration-preferences.md), with the [hand-off report](../preferences-example/handoff-report-example.html) its Hand-off standard asks for.

## Write standards the agent can follow

The agent follows what the file says literally. A standard it can check is followed every time. A vague one is interpreted, and differently in each run.

| Vague | Followable |
| --- | --- |
| Keep workflows small. | No workflow holds more than 20 activities. |
| Use good names. | Workflows are named after the step in PascalCase: `Login Portal` → `LoginPortal.xaml`. |
| Log properly. | Each workflow logs its start and end at Information level; a business milestone logs at Information with the item's id; nothing personal is ever logged. |
| Prefer native activities. | Excel work goes through the Excel activities inside Use Excel File, never through clicks on Excel's window. |
| Make it maintainable. | Catches route by exception type, never by message text; a Try Catch that only rethrows is removed. |

Give an example with a rule whenever the rule can be read two ways, as the naming rule above does.

If your team already has a coding standards document, name it in the Standards document line instead of copying it: it is read as part of the file. Add the lines it does not cover, and the ones where it leaves a choice open.

## Give it to both skills

Name the same file when you ask for the genome and when you ask for the build:

```text
Extract a genome from C:\Work\Invoices\source. Our preferences file: C:\Work\standards\preferences.md
```

If your request names no file, the agent asks whether you have one before it writes. The genome then records the file in its opening lines, and the build reads the same file as standing answers. When a preference conflicts with a rule of either skill, the agent puts both statements to you and follows your ruling.

## Calibrate it on the first build

Nobody writes a complete preferences file before they see a build. Write what you know, then let the first build show you the rest:

1. Build one automation with the file as it is.
2. Review the result the way the people who will maintain it would. Open the workflows, the logs and the hand-off.
3. Turn each thing you would change into a line of the file: "logs go to a file" becomes a Log target answer; "this workflow has 900 activities" becomes a workflow size rule; "I wanted the report as a web page" becomes a Hand-off standard.
4. Build the next automation, or rebuild this one, with the updated file.

Repeat until a build leaves nothing to add to the file. That is the main reason to [start with one automation](many-automations.md#start-with-one) before you build many.

## Keep it current

- **One file per team or per customer.** Two customers rarely want the same standards. Name the file after whom it serves.
- **Keep it in version control** beside the projects it shapes, so a change to it is reviewed like a change to code.
- **A change applies from the next genome and the next build.** Projects built before stay as they are until you build them again.
- **Who owns it:** the delivery lead or the centre of excellence. They are also the people the SDD names when a genome has no preferences file and asks which one to follow.

Next: [Get a genome](get-a-genome.md).
