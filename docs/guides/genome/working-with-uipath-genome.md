# Working with UiPath genomes

A genome is a plain-language blueprint of one automation, written in markdown. It says what the automation does, its business rules, what it sends, what happens when something fails, how to tell that it is done, and which UiPath skill builds each part. People review it, and agents build from it. After a build it says what was built, so it can be built again or changed later.

Two skills work with a genome:

- **`uipath-planner` writes it** from what you have: an idea, a process document, or an automation you already run. It asks you what only you can answer, gets your approval before a build, writes a solution design (SDD) when people need one, and makes every later change to the genome.
- **`uipath-genome` builds it.** It hands each part to the UiPath skill that builds that product, checks the result against the genome, brings the genome in line with what was built, and writes a hand-off folder that says where everything is and what was checked.

The genome says what to build. Each product's own skill knows how, and validates, builds and packs with the `uip` command line. Where the build can reach the real applications, it checks itself against them and fixes what fails.

That leaves three things to you: the answers to the agent's questions, the approval of the genome, and the yes before anything runs on a real application.

**Not every build needs one.** Ask for a robot, and the skill for that product builds it, with no genome. A genome is written when you ask for one, and always when an automation moves to UiPath from another platform. For work across several projects the agent offers it.

Use a genome to:

- design a new automation from an idea, an SOP or a meeting transcript;
- document an automation you run, in words people review and agents act on;
- move an automation from another platform to UiPath, or rebuild one onto the products that fit it;
- change a finished automation and keep its description in step with it.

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
| 1 · Get a genome | [Get a genome](working-with-uipath-genome/get-a-genome.md) | A genome with your answers in it, and a list of what is still open |
| 2 · Review and settle | [Review the genome](working-with-uipath-genome/review-the-genome.md), then [Answer the open questions](working-with-uipath-genome/answer-the-open-questions.md) | A genome that says what you want, approved, with its questions answered by the people who own them |
| 3 · Build | [Build](working-with-uipath-genome/build-the-genome.md) | Projects that validate and build, a genome that describes them, and a hand-off folder that says where each step stands and what was checked |
| 4 · Check and run | [Check and run on the real application](working-with-uipath-genome/live-healing-pass.md) | Targets that match the real application, and runs that pass on it |
| 5 · Close out | [After the build](working-with-uipath-genome/after-the-build.md) | An automation someone can deploy and maintain, with every open item written down |

![You take five turns and answer when asked; the agent does the rest](images/who-does-what.svg)

*Who does what in the five steps*

Blue boxes are your turns. The agent asks little before it writes: only what would change the design. Once the genome stands, it offers to go through the open points with you, and when none is left it asks for your approval. The build then asks what it needs to know itself, such as what it may run and create. It starts only when no decision is open: with nobody there to answer one, it stops and names who has to.

## Three things hold in every run

1. **A rule, an outcome or a recipient changes only on your yes.** The build writes into the genome what it built and corrects a line it had to build otherwise. When one of these three would have to change, it asks you.
2. **Nothing reaches a tenant unless an answer allows it.** The build creates the automation's resources in the connected tenant only when you have said yes to that, and deploys only when you choose to at the end. A run with nobody to answer creates nothing there unless the request allows it, and deploys nothing.
3. **Nothing runs on a real application without your yes.**
