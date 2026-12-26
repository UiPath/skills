# New Automation Guide — a light genome from a description, straight on to its build

A new automation has no export, so its light genome holds the steps too: what is done, in the order it is done, with every rule, in the words of the people who do the work. How a step is carried out on a screen is the build's. [SKILL.md § Which Genome First](../../SKILL.md#which-genome-first) decides when it is written. This guide replaces [author-guide.md](author-guide.md) for that run.

## Read Plan

| Phase | Condition | Read |
|---|---|---|
| start | — | every file of the request; the [template](../../assets/templates/light-genome-template.md); [author-guide.md](author-guide.md) § Step 6, its item "What the description rules out", and § Step 8, its list of gaps; [genome-questions-guide.md](../shared/genome-questions-guide.md) § What settles an entry and § What no single step shows; [light-genome-guide.md](../extract/light-genome-guide.md) § 4. Get it approved |
| start | a step reads documents, judges or classifies, decides by a table the business maintains, waits for a person, needs a page for people, calls an API or works in a SaaS system, or the request names a product other than a robot | [skill-mapping-guide.md](../shared/skill-mapping-guide.md) § Decision Tree for Ambiguous Steps |
| start | the robot runs on Automation Suite or a standalone Orchestrator | [platform-availability-guide.md](../shared/platform-availability-guide.md) § Gating Rules and § Availability Matrix, the rows of the services used |

## Steps

### 1. Look at the work itself

Open every file the automation will read or write, as it stands today: its columns, formats and order, the kinds of entry it holds, how its last entries look. Where the request lets you use the application, look at the pages the work goes through and change nothing there: which kinds of item there are, what states they have, what an item shows, whether a list goes on over several pages. Pages behind a sign-in that only the user has wait for them to sign in; what could not be seen is said with the questions that rest on it. What is seen settles questions and raises others. How a control is found is left to the build.

### 2. Ask everything in one message

Before anything is written, every question a person has to answer, in the words of the people who do the work, each with what the files and the application show and what you would do:

1. **The gaps** of author-guide.md § Step 8, and what the run does on finding each state that its § Step 6 names.
2. **What no single step shows:** the runs of that section, and what each leaves behind; where something waits for a person or for another system, what goes on meanwhile, and what the next run finds.
3. **What people do around the automation:** who makes each input, what they do with each result, and what they do with an item the robot leaves or fails.
4. **What the build needs, where the request does not say it:** where the robot runs; the applications the build can reach, and whether it may run the robot on them and with which data; who may receive what a test run sends; what it may create in the tenant, and whether a part that runs only there (a flow, an agent, a business rule) may be uploaded and run for a test; which of the services and connections the parts need the tenant has; the folder for the projects; the team's preferences file.

What you are nearly sure of goes into one list of plain statements to confirm or correct. A technical choice the user leaves to you is no question: it is a decision, written with its reason. Answers are checked as § What settles an entry states, and what they open is asked again, until nothing is open.

### 3. Write the light genome

`<slug>-genome.md` from the template, without its parts marked for a migration, in the folder the user named or else the working directory:

- **The Normal Course holds every step,** numbered through the whole automation: what is done, on what, with which values, and what comes out of it. A step on a screen names the page and what is chosen, typed or read there as the application names it.
- **Every rule once,** with its condition, its boundary, what follows, and the text it gives, spelled as the user or the application spells it, in the order the run applies them.
- **A value that differs between environments is a setting:** addresses, paths, mailboxes, recipients, the names of queues and credentials.
- **As few projects as the work needs.** A robot's work is one project, unless items are shared between robots or collected on another schedule than they are worked: then one project fills a queue and another works it. A project that works items one by one starts from the REFramework template, unless the request or the preferences file says otherwise. A part that § Decision Tree gives to another product is a project of that product, and what it leaves inside the coordinator or the robot stays there. Kind names the product, the template where there is one, and the skill that builds it.
- **What passes between projects is settled here,** since each may be built by an agent that sees this file and its own project alone. Between the Projects says for each hand-over who starts whom and how, each value under the one name and type both sides use, what comes back, and what the caller does when the other fails; and describes each table, queue or file that several projects use, field by field.
- **Cases to Check** names each case the user's files or the application give, with the result the rules lead to.
- **Each decision has a row in Decided:** its date, who took it (the user by role, you as `planner`), and why. A line that rests on neither the request nor an answer ends with `*[Inferred]*`, and Still Open holds its question.

Then go through the request and the answers once more, statement by statement, and correct the file where one is missing or different.

### 4. Get it approved

As [light-genome-guide.md § 4. Get it approved](../extract/light-genome-guide.md) says, with what the robot will do on each case the user did not think of in the place of what differs from today.

### 5. Hand over

Invoke `uipath-genome` with `build "<GENOME_MD>"` and the user's request quoted verbatim, in the same session; it has it built by agents that start with the genome. Not installed → say the build needs it.

A change later, and the full genome for documentation once the robot is built: [light-genome-guide.md](../extract/light-genome-guide.md) § A Change Later and § The Full Genome After the Build, with the request in the place of the export.
