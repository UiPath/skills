# A first run, start to finish

[Working with UiPath genomes](../working-with-uipath-genome.md)

**Goal:** see the whole path once, on a small automation, before you use it on your own.

This walk-through writes and builds the genome [What a genome holds](what-a-genome-holds.md#read-one-top-to-bottom) walks through. It takes one paragraph of input and drives no application, so it works on any machine with the [tools set up](set-up.md#the-tools). The agent words things differently every time, so compare the structure of the excerpts with what you get, not the sentences.

**1. Say what you want.** Start Claude Code in an empty folder and type the idea in your own words. Add that nothing should be built yet, so you can read the genome first:

```text
Write a genome for this automation, in this folder:

Every weekday at 07:00, download the euro foreign exchange reference rates the European Central Bank publishes, keep the rates for USD, GBP, CHF and RON, and e-mail them as a table to finance@contoso.com. If today's rates are not published yet, try again every 30 minutes until 10:00, then e-mail finance that they are missing.

Do not build anything in this run.
```

**2. Answer its questions.** Before it writes, the agent looks at what it can check itself, here the page where the ECB publishes the rates. It then asks everything in one message: what the request leaves open, each question with what it would do, and a list of statements it takes as given unless you correct them:

```text
The ECB publishes each day's rates at about 16:00 CET, so at 07:00 today's rates are never there. As written, every run would wait until 10:00 and then send the "missing" e-mail. Should the 07:00 run send the rates of the previous working day? That is what I would do.

The ECB has suspended a currency before. When one of the four is not in the file, should finance get the other rates with a line that names the missing one, or the "missing" e-mail?

I take these as given unless you correct me: the table lists the currencies in the order you named them, and each rate is shown exactly as the ECB publishes it.
```

It also asks whether you have a preferences file. A question that is not yours to answer can stay open: say whose it is. In this example, the 07:00 run sends the previous working day's rates, and the question about a missing currency is left for the process owner.

**3. Read what it wrote.** You get one file, `ecb-fx-reference-rates-genome.md`, and a closing message that says what is still open:

```text
**Open decisions:** one, for the process owner: what is sent when one of the four currencies is not in the file (D1).

**Configuration questions:** seven. Only question 3, which mailbox sends the e-mails, has no default. […]

To answer the open decision, run `interview ecb-fx-reference-rates-genome.md`. If the answer comes from someone outside this session, I can write an SDD for them instead.

Want to adjust anything?
```

Read the genome as [What a genome holds](what-a-genome-holds.md#read-one-top-to-bottom) shows. If a step is wrong, say so in plain words ("step 6 should also name the last check's time") and the agent edits the file.

**4. Settle what is still open.** The build waits for every open decision. Once you have the answer, say it ("D1: send the other rates and name the missing one"), or say "Interview me on the open questions" and the agent asks each one with its options. The answer goes into the step, the rules and the criteria it changes, and the decision moves to the table Decided, with the date and who decided it.

**5. Build.** Say "Build `ecb-fx-reference-rates-genome.md`". With nothing left open, asking for the build approves the genome. The agent asks only what the genome does not say yet, such as where the project goes, which address a test run may write to, and whether it may create the mail connection in your tenant. If you let it create the connection, it waits until you sign in to the connection in the browser. It ends with the project, the genome brought up to date, and a hand-off folder. The genome's Record of the Build says which file each step stands in, what a run showed and what was only read in the code. `open-items.md` in the hand-off folder lists what is left to do before the first run.

**6. Decide what happens next.** The build asks whether to deploy, naming the tenant. For a first run, choose "Not now": the setup steps for any environment are in `open-items.md`, and you can deploy later.

[The steps](../working-with-uipath-genome.md#the-steps) cover each of these stages in full, with the choices you have at each one.
