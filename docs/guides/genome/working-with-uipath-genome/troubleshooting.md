# When something is not as you expect

[Working with UiPath genomes](../working-with-uipath-genome.md)

| Stage | Problems |
| --- | --- |
| [Writing the genome](#writing-the-genome) | Building started too early · no genome written · a design with no genome · a genome without the steps · hand edits to the genome or the SDD |
| [Answering the questions](#answering-the-questions) | Too many questions · an answer you do not know · a process you do not know · a genome too technical for the business · two answers to one item |
| [Building](#building) | Values asked again · answers not applied · the genome is wrong · a second copy of a library · projects that do not run on your robots |
| [The real application](#the-real-application) | No application to test against · an environment the agent may not enter |
| [After the build](#after-the-build) | Where the passwords went |

## Writing the genome

### The build started before everybody had reviewed the genome

**Cause:** a request for a new automation, a migration or a refactor goes on to the build, which starts on your yes to the approval message.

**Fix:** add "Do not build anything in this run" to the request, or answer the approval message once the others have read the genome.

### The agent took another route and wrote no genome

**Cause:** the request read as one for another skill.

**Fix:** name the skill: "Use the `uipath-planner` skill to write a genome for …".

### I asked for a design and got no genome

**Cause:** a design run ends at the SDD.

**Fix:** once the design is agreed, ask for the genome, or ask to build it.

### The genome does not hold every step

**Cause:** the rebuild follows at once and reads the steps in the source, so the genome holds the course only and says where the rest stands.

**Fix:** say "Write the steps in". They go into the same file, from the source or, once the automation is built, from the finished projects.

### Someone edited the genome by hand

**Cause:** a hand edit can shift a number, leave a mark that names no entry, or put the SDD out of step.

**Fix:** say "Check `<name>-genome.md`" to find what the edit broke, then ask for the fixes in plain words. Next time, ask for the change itself in words: the agent keeps the numbering, the marks and the SDD in step.

### Someone edited the SDD's design sections

**Cause:** the genome no longer matches the SDD.

**Fix:** tell the agent, with the request that fits the SDD:

| The SDD | Say | What happens |
| --- | --- | --- |
| Written from the genome | "The SDD was edited: update the genome" | Each change goes into the genome, then the SDD is written again from it |
| Came first (you designed from a document) | "The SDD was revised: update the genome" | The genome is rewritten wherever the SDD changed |

## Answering the questions

### There are more questions than anyone will answer

**Cause:** every gap in the material becomes a question, and a large automation has many.

**Fix:** sort them before they go out, then pick a way to take the load off:

1. Settle with the agent what the source and the documents already show, accept the readings you agree with, and send each person only their items ([Do not send everything to the business](answer-the-open-questions.md#do-not-send-everything-to-the-business)).
2. Take the defaults for the values: "use the defaults for the rest" in an interview batch, or "take the defaults" at the build. The decisions still need an answer, since the build waits for them.
3. Answer what you know. The rest stays open in the genome with the role that answers each question, and an SDD puts them to those people.
4. For the next automation, give a [preferences file](preferences-and-standards.md): it answers what it covers in every run.

### I do not know an answer

**Cause:** the question needs someone who knows the process or the system.

**Fix:** do not guess. Ask the agent where the source decides the point and what each option changes. If that does not settle it, leave it open and send the SDD, or the readiness file, to the person the item names. The build waits for that answer.

### I do not know the process

**Cause:** whoever rebuilds an automation seldom knows its process when the work starts.

**Fix:** read the genome with the agent's help, one question at a time ([Use the agent to understand it](review-the-genome.md#use-the-agent-to-understand-it)), and bring in the process owner for the business outcomes.

### The genome is too technical for the business

**Cause:** it holds everything the build needs.

**Fix:** send the SDD instead, with what only you can add, such as screenshots ([Documents for people who sign off](answer-the-open-questions.md#documents-for-people-who-sign-off)).

### Two people answered the same item differently

**Cause:** two answers arrived for one id, in the SDD, the readiness file or a reply.

**Fix:** nothing to do ahead: the agent brings both answers back to you and waits for your ruling.

## Building

### The build asks values the genome already has

**Cause:** nobody has confirmed these values yet: the genome was written with no build in mind, or the source of the rebuild is too large for two agents. The build then asks each configuration value, with the genome's default as the recommended option.

**Fix:** answer them ahead in the SDD or the readiness file, or pick "take the defaults" or "the SDD's defaults" when the build asks how you want to answer. A question a file answers is asked again only when its options differ on the machine that builds.

### The build stopped and names answers not applied

**Cause:** the SDD or the readiness file holds answers that change the genome and are not in it yet.

**Fix:** say yes when it offers to apply them, or say "Apply the answers" yourself, then build again.

### The build says the genome is wrong

**Cause:** the source, the files or the application show something the genome does not say, or say otherwise. What the build does depends on the problem:

| It found | The build |
| --- | --- |
| A point that decides a rule, an outcome or a recipient | Asks you, and writes your answer into the genome |
| A line it had to build otherwise | Corrects the line in the genome and tells you |
| Anything larger | Offers to have the genome corrected first |

**Fix:** answer the question, or say yes to the correction: `uipath-planner` makes it, and the build goes on from the corrected genome.

### The build made a second copy of a library we already have

**Cause:** the build reuses a library you pick, or one that is the recommended option when you take the defaults. It did not find yours, or you did not pick it.

**Fix:** name the library in the request, or publish it to your tenant's feed, which the build searches ([Shared components](many-automations.md#shared-components)).

### The projects do not run on our robots

**Cause:** the build targeted a newer Robot, or newer packages, than yours.

**Fix:** name the Robot versions and the packages installed on the robot machines in the request or the preferences file, and build again ([Where the automation will run](set-up.md#where-the-automation-will-run)).

## The real application

### There is no application to test against

**Cause:** the build could not reach the application, so nothing was checked on a screen.

**Fix:** build anyway. The live checks in the hand-off folder say what the application must still confirm. Run the [live healing pass](live-healing-pass.md) when the application is in reach.

### The agent may not enter the environment where the applications are

**Cause:** the environment's owner keeps coding agents out, or allows only their own.

**Fix:** build where the agent runs, then finish the checks where the applications are ([Where the work happens](set-up.md#where-the-work-happens)).

## After the build

### Where did the passwords go?

**Cause:** the build never copies a secret. It declares one credential asset per account, and the open items list its username.

**Fix:** enter each password in Orchestrator, in the credential asset the open items name.
