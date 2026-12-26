# Working with UiPath genomes

A genome is a plain-language blueprint of one automation, written in markdown. It says what the automation does step by step, its business rules, what happens when something fails, how to tell that it is done, and which UiPath skill builds each part. People review it, and agents build from it.

Two skills work with a genome:

- **`uipath-planner` writes it** from what you have: an idea, a process document, or an automation you already run. It also asks you the questions the genome leaves open, writes a solution design (SDD) when people need one, and makes every later change to the genome.
- **`uipath-genome` builds it.** It asks what is still open, hands each part to the UiPath skill that builds that product, and gives every acceptance criterion a verdict. It never changes the genome, except a [light one](working-with-uipath-genome/existing-automations.md#light-or-full-genome), which it updates to describe what was built.

The genome says what to build. Each product's own skill knows how, and validates, builds and packs with the `uip` command line. Where the build can reach the real applications, it checks itself against them and fixes what fails.

That leaves you three things to focus on: the review of the design, the answers to its open questions, and the yes before anything runs on a real application.

Use a genome to:

- design a new automation from an idea, an SOP or a meeting transcript;
- document an automation you run, in words people review and agents act on;
- rebuild an existing automation onto the UiPath products that fit it.

## Where to start

| You want to | Read |
| --- | --- |
| See the whole path once, on a small example with no application | [A first run, start to finish](working-with-uipath-genome/first-run.md) |
| Learn what is in a genome and how to read one | [What a genome holds](working-with-uipath-genome/what-a-genome-holds.md) |
| Rebuild, refactor or document an automation you run | [Existing automations](working-with-uipath-genome/existing-automations.md) |
| Rebuild many automations to one standard | [Many automations](working-with-uipath-genome/many-automations.md) |
| Look up what to type | [What to say](working-with-uipath-genome/what-to-say.md) |
| Sort out something unexpected | [When something is not as you expect](working-with-uipath-genome/troubleshooting.md) |
| See why the approach holds up, and what to expect from it | [Why it holds up, and what to expect](working-with-uipath-genome/why-it-holds-up.md) |

## The steps

**Before the first genome**, once per team or project:

- [Set up](working-with-uipath-genome/set-up.md): the tools, your rights to the material, and where the work happens when the applications are out of the agent's reach.
- [Gather what you know about the automation](working-with-uipath-genome/gather-your-inputs.md): the automation, its documents, the files it reads, test data and run history. The genome is only as complete as what the agent reads.
- [Write a preferences file](working-with-uipath-genome/preferences-and-standards.md): your team's standing answers and coding standards, given once and followed by every genome and build.

**Then, for each automation:**

| Step | Page | You end with |
| --- | --- | --- |
| 1 · Get a genome | [Get a genome](working-with-uipath-genome/get-a-genome.md) | A genome, and a list of what is still open |
| 2 · Review and settle | [Review the genome](working-with-uipath-genome/review-the-genome.md), then [Answer the open questions](working-with-uipath-genome/answer-the-open-questions.md) | A genome that says what you want, its questions answered by the people who own them |
| 3 · Build | [Build](working-with-uipath-genome/build-the-genome.md) | Projects that validate and build, and a verdict on every acceptance criterion |
| 4 · Check and run | [Check and run on the real application](working-with-uipath-genome/live-healing-pass.md) | Targets that match the real application, and runs that pass on it |
| 5 · Close out | [After the build](working-with-uipath-genome/after-the-build.md) | An automation someone can deploy and maintain, with every open item written down |

![You take five turns and answer when asked; the agent does the rest](images/who-does-what.svg)

*Who does what in the five steps*

Blue boxes are your turns. Answer the questions ahead, in the SDD and in the readiness file [when you prepare](working-with-uipath-genome/answer-the-open-questions.md#answer-the-builds-own-questions-ahead-optional), and the build has little left to ask. Say "take the defaults" in the build request and it asks only what has no default: the decisions still open in the genome, and any constant without a value. With nobody there to answer them, it stops and names who has to.

## Three things hold in every run

1. **Only `uipath-planner` changes what a full genome says.** When the build finds the genome wrong, it reports it and offers the edit, which is made on your yes. In a [light genome](working-with-uipath-genome/existing-automations.md#light-or-full-genome) the build records what it built, and a rule, a recipient or an outcome still changes only on your yes.
2. **Nothing reaches a tenant unless an answer allows it.** The build creates the automation's resources in the connected tenant only when you answer yes to that question, and deploys only when you choose to once the hand-off is written. A build that takes the defaults creates nothing there unless the request allows it, and deploys nothing.
3. **Nothing runs on a real application without your yes.**
