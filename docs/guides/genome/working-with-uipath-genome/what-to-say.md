# What to say

[Working with UiPath genomes](../working-with-uipath-genome.md)

Each use is a few requests in a row. The step pages say what each request does and what you get from it.

## Start

| You want to | Say | Then |
| --- | --- | --- |
| Build a new automation from a genome you approve | "Write a genome for `<document or idea>`, then build it" | Answer its questions, approve the genome; the build follows ([Straight on to the build](get-a-genome.md#straight-on-to-the-build)) |
| Have the genome of a new automation reviewed before anything is built | "Write a genome for `<document or idea>`. Do not build anything in this run." | Answer its questions, [review](review-the-genome.md), [settle what is open](answer-the-open-questions.md), [build](build-the-genome.md) |
| Design a new automation several people have to sign | "Design a solution from `<document>`" | Review the SDD it writes; ask for its genome when the design is agreed |
| Build from the genome of a solution design already agreed | "Write the genome of `<sdd>`, then build it" | Answer what the design leaves open, approve the genome; the build follows |
| Try a product on a scenario of its own, for a demo or a workshop | "Propose a demo scenario with `<product>`" | Pick a scenario; its genome is reviewed and built like any other |
| Document an automation you run | "Document `<folder>`: extract its genome" | A genome; add "and write the SDD" for the document people review. Review it; nothing is built |
| Rebuild an automation that is not a UiPath project | "Migrate `<folder>` to UiPath" | Answer its questions, approve the genome; the build follows and keeps the source's names and shape ([When the rebuild follows](existing-automations.md#when-the-rebuild-follows)) |
| Rebuild an existing test suite | "Migrate the test suite in `<folder>` to UiPath" | The same, into a test project whose cases assert each checkpoint the source checked, or list it as not asserted, with the reason |
| Refactor a UiPath project from its genome | "Write the genome of `<folder>`, then refactor it" | The same, with the tests written first and the cutover ([As a refactor](existing-automations.md#as-a-refactor)) |
| Extract a genome to rebuild from later | "Extract a genome from `<folder>`: we will rebuild it later" | A genome with every step. Review it, settle what is open, build |

Add to any of them: the paths of your documents, data and preferences file ([Gather what you know](gather-your-inputs.md)), and "Do not build anything in this run" when you want to read the genome first.

## Review and change the genome

| You want to | Say | Then |
| --- | --- | --- |
| Understand a part of it | "Explain step 8 in business terms", "Draw the process as a diagram" | The agent explains; nothing changes ([Use the agent to understand it](review-the-genome.md#use-the-agent-to-understand-it)) |
| Change what it does | The change, in plain words: "step 4 should also …" | The step, its rules and its criteria change together, and the SDD when there is one |
| Find a better shape for a rebuild | "Check the refactoring opportunities" | A discussion of each spot, then the design you agree, applied on your yes |
| Rule on a source defect | "Fix this defect in the rebuild", or "keep the source's behaviour" | The ruling is written at the step |
| Question a defect | "Is this really a defect? Check it against the source" | The finding is checked again and re-marked |
| Give a document found later (extracted genomes) | "Here is the PDD too" | It settles what it can; it never changes what the source does |
| Have every step in a genome that holds the course only | "Write the steps in" | They are written into the same file ([When the rebuild follows](existing-automations.md#when-the-rebuild-follows)) |
| Bring it up to date with the source | "The source changed" | The changed parts are read again ([Change it later](after-the-build.md#change-it-later)) |
| Check a genome you were given | "Check `<name>-genome.md`" | One line per problem found; the genome is not changed. Ask for the fixes as changes |

## Answer the questions

| You want to | Say | Then |
| --- | --- | --- |
| Answer them yourself | "Interview me on the open questions", or "Interview me on the process owner's questions" | Your answers go into the genome when the interview ends |
| Get them answered by other people | Share the SDD (no SDD yet: "Write the SDD for `<name>-genome.md`" first) | When it comes back filled in, "Apply the answers" |
| Use an answer someone sent | Paste it: "D2: b. CQ3: the asset is called ApMailbox", then "Apply the answers" | Each answer lands on its item by id |
| Know what the build still needs | "Prepare the build of `<name>-genome.md`" on the machine that will build | It asks what you can answer now and writes a readiness file to share: "Apply the answers" once it comes back, then build ([Answer the build's own questions ahead](answer-the-open-questions.md#answer-the-builds-own-questions-ahead-optional)) |
| Change answers after the build was prepared | Edit the SDD or the readiness file, then "Prepare the build" again | Your changes stay; what rested on a changed answer is drawn again |

## Build and after

| You want to | Say | Then |
| --- | --- | --- |
| Build | "Build `<name>-genome.md`" | It asks what is still open, builds, writes into the genome what was built, and asks whether to deploy |
| Build with nobody to answer | "Build `<name>-genome.md`, take the defaults" | It asks nothing that has a default. With a decision of the genome still open, or a constant without a value, it builds nothing and names who has to answer. Nothing is created in the tenant unless the request allows it, and nothing is deployed |
| Build on another machine than the one prepared | "Build `<name>-genome.md`" on that machine | The file's answers hold; a question whose options differ there is asked again |
| Fix what the build left | "Fix them" | Each fixed, what it touched re-run |
| Change an automation built from a genome | The change, in plain words, naming the genome and the projects | Answer its questions; the projects are changed, then the genome is brought in line ([Change it later](after-the-build.md#change-it-later)) |
| Deploy later | "Deploy the solution to `<folder>` of `<tenant>` and work through `open-items.md`" | The open items are worked through in order, asking before each step that gives access |
| A document for reviewers | "Render the correspondence table as a searchable HTML page" (ask for the table itself in the request or your preferences file before the build), "Fill this test case sheet from the acceptance criteria" | [Share the results](after-the-build.md#share-the-results) |
