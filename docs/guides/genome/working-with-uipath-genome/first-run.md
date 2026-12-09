# A first run, start to finish

[Working with UiPath genomes](../working-with-uipath-genome.md)

**Goal:** see the whole path once, on a small automation, before you use it on your own.

This walk-through writes and builds the genome [What a genome holds](what-a-genome-holds.md#read-one-top-to-bottom) walks through. It takes one paragraph of input and drives no application, so it works on any machine with the [tools set up](set-up.md#the-tools). The excerpts come from a real run; the agent words things differently every time, so compare the structure with what you get, not the sentences.

**1. Say what you want.** Start Claude Code in an empty folder and type the idea in your own words. Add that nothing should be built yet, so you can read the genome first:

```text
Write a genome for this automation, in this folder:

Every weekday at 07:00, download the euro foreign exchange reference rates the European Central Bank publishes, keep the rates for USD, GBP, CHF and RON, and e-mail them as a table to finance@contoso.com. If today's rates are not published yet, try again every 30 minutes until 10:00, then e-mail finance that they are missing.

Do not build anything in this run.
```

**2. Answer what changes the design.** Before it writes, the agent asks only the points that would change the product, the scope or the architecture. Everything else it writes into the genome as a question with a default. In this run it found one such point and offered to ask it:

```text
The request leaves 1 point open that changes the design: which rates count as "today's" when the ECB only publishes around 16:00 CET (this decides whether the 30-minute retry until 10:00 is needed at all). Should I ask it before I write? Everything else I write as questions in the genome, each with who answers it and what is built until then.

- Interview me (Recommended)
- No interview
```

The agent had checked the ECB's own page. As written, every run would have waited until 10:00 and sent the "missing" e-mail. Asked which rates the 07:00 run should expect, the answer was the previous working day's. The agent also asks where the automation will run when the request does not say, and whether you have a preferences file.

What to learn from this: the agent checks facts it can check, and asks instead of choosing when your request and a fact disagree.

**3. Read what it wrote.** One file, `ecb-fx-reference-rates-genome.md`, and a closing message that tells you what is open:

```text
**Open decisions:** four, all for the process owner. Each has a fallback the build uses until it's answered, so none blocks the build.
[…]

**Configuration questions:** seven. Only question 3, which mailbox sends the e-mails, has no default, so it must be answered before the build. […]

To answer the open decisions, run `interview ecb-fx-reference-rates-genome.md`. If the answers come from someone outside this session, I can write an SDD for them instead. […]

Want to adjust anything?
```

Read the genome as [What a genome holds](what-a-genome-holds.md#read-one-top-to-bottom) shows. If a step is wrong, say so in plain words ("step 6 should also name the last check's time") and the agent edits the file.

**4. Settle the open decisions.** Say "Interview me on the open questions". The agent first asks how you want to answer (every item, only what needs a decision, or the defaults), then asks each decision with its options. When you finish, it writes your answers into the genome: each entry then reads `decided`, with the date and the answer, and the steps change where your answer differs from what was built.

**5. Build.** Say "Build `ecb-fx-reference-rates-genome.md`". The build asks the configuration values, each with the genome's default as its recommended answer (the sending mailbox has none), then its own questions, such as where the project goes, which mail activities to use, and whether to create the mail connection in your tenant now. It then builds. If you let it create the connection, it waits until you sign in to the connection in the browser. It ends with a hand-off folder. Open its `README.md` and read the Status section first: it says how many acceptance criteria are met and what is left to do before the first run.

**6. Decide what happens next.** The build asks whether to deploy, naming the tenant. For a first run, choose "Not now": the setup steps for any environment are in the hand-off folder's `open-items.md`, and you can deploy later.

[The steps](../working-with-uipath-genome.md#the-steps) cover each of these stages in full, with the choices you have at each one.
