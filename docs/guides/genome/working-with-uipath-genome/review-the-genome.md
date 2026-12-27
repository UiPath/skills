# Review the genome

[Working with UiPath genomes](../working-with-uipath-genome.md) › Step 2 of 5

**Goal:** a genome that says what you want built, before anything is built from it.

This is your main decision point. The build follows the genome and is checked against it. A wrong reading fixed here costs an edit to a text file; found after go-live, it costs a fix in production.

## Approve it from one message

When a build follows, the agent sends you one message once the genome is written, and builds nothing before your yes. You can decide from the message without opening the file. It holds:

- what the automation will do, its projects, and what people do before and after it;
- for a new automation, what it will do in each case you did not mention; for a rebuild, what will differ from today, what is dropped, and what stays although it looks wrong;
- the decisions the agent took itself, each with its reason;
- each line it had to infer, as a question.

Say what is wrong, and the agent corrects the genome and shows you the changed lines. On your yes it writes the date and your role into the genome's Status, and the build starts. When a question belongs to somebody else, the genome waits for that answer.

Read the genome itself when other people review it, or when you want to check more than the message shows.

## Read it in this order

1. **Acceptance criteria:** the definition of done, in the genome's Acceptance Criteria and in chapter 10, Testing and Acceptance, of an SDD. Check that each one is testable on your data.
2. **Business decisions:** the entries of Open Decisions, which an SDD lists at its end. These are the choices nobody has made yet, each with what the genome describes until someone decides. The build waits for all of them. Read business outcomes first, then how a run behaves, then the agent's readings, each marked *[Inferred]* in the genome. [Answer the open questions](answer-the-open-questions.md) explains the tiers. The table Decided below them shows what was decided so far, by whom and why.
3. **Configuration values:** the values the build needs, such as URLs, accounts and settings, each with its default.
4. **The steps:** that each one does what your process does, including on a bad day: read the rows of Error Handling, not only the Workflow. When the genome holds the course only, ask the agent to show you a step in the source, or have the steps written in: "Write the steps in".
5. **For an extracted genome, what changes and what is left out:** Differences from the Source, then the Source Map's `Not covered` and `Unused` rows, which are under Out of Scope in an SDD. They are the parts of the source the rebuild leaves out; ask now if you want them. The source defects the agent found are in the same review ([Existing automations](existing-automations.md#source-defects)).

[What a genome holds](what-a-genome-holds.md#read-one-top-to-bottom) walks through each section with what to check in it.

## Use the agent to understand it

A genome holds everything the build needs, so a large one is slow to read in one go. You do not need to know the process before you start. The genome is how you learn it, and the agent that wrote it can explain any part of it. Ask in plain words:

```text
Explain step 8 in business terms: what goes in, what comes out, and why.
Which steps send mail or write to another system, and to whom?
Draw the process as a diagram, one box per step, with the decisions as branches.
Where does the source decide which invoices are skipped? Show me the file and the lines.
What happens to an item when step 5 fails, and who finds out?
```

To dig into one question without disturbing the session that holds the genome, open a second session in the same folder and ask there. Once you understand the point, come back and answer it or ask for the change.

For the people outside the session, such as the process owner, the SDD is the readable form: it describes the same automation as a solution design, its flow drawn as a diagram where the product's template has one ([Documents for people who sign off](answer-the-open-questions.md#documents-for-people-who-sign-off)).

## Ask for changes in plain words

Say what is wrong ("step 4 is wrong: it should also check the due date") and the agent edits the genome, checks it, and writes any SDD again, keeping the answers already in it. The step, its rules and its criteria change together.

Ask for the change rather than editing the file by hand: the agent keeps the numbering, the *[Inferred]* marks and the SDD in step. If someone did edit it by hand, say "Check `<name>-genome.md`" to find what the edit broke.

## Reshape it before the build

The genome is the plan of the rebuild, so the cheapest place to change the design is here, before any workflow exists. For a genome extracted from an existing automation, say "Check the refactoring opportunities". The agent looks for places the rebuild may be better shaped than the source, for example:

- a sub-process started once per item by one caller, which could be part of the caller;
- polling for new work where a trigger would start the run;
- an output file several jobs write at once, where two runs can lose each other's lines;
- a person's decision waited for by hand, where a task in Action Center would hold it.

It presents what it found in one message, each with the options and what each changes, the source's shape always among them. It asks what it needs to know (another caller, the owners, release cycles), says which option the facts point to, and lets you decide each one. It then shows the design your decisions make and applies it to the genome on your yes. A spot you leave open keeps the source's shape. Its catalogue does not cover logic copied in several places: name that yourself ([Many automations](many-automations.md#duplicated-logic-and-mixed-standards)).

When the rebuild follows in the same session, ask for it in the request ("Write the genome of `<folder>`, tell me what could be better, then refactor it"): each spot is then one of the questions you get before the genome is written. The review never runs unless you ask.

> **Check before you go on.** Each acceptance criterion is testable. Each step does what your process does. Everything left out of an extracted genome is left out on purpose.

Next: [Answer the open questions](answer-the-open-questions.md).
