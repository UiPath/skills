# Source Lines Guide — a genome written and checked by the lines of its source

Read when nobody will have the source at hand later (a documentation request) or no session has read all of it (an extraction in parts), so the genome itself has to prove that it leaves nothing out ([extract-guide.md](extract-guide.md) Steps 8 and 11). `SCRIPT` and `<WORK_DIR>` are that guide's.

## Writing

**Every line that states source behaviour ends with the source lines it rests on**, `{@12-18,40}`: steps and substeps, never a `#` heading, rules, handlers, table rows, Configuration Questions, the evidence policy and the Source Map rows of dead and unused code. A line resting on several places names them all; a statement no single line shows has none. A fact the source leaves unreadable is written from the best evidence, flagged `*[Inferred: D<n>]*` and named in the Source Map; a number or a value nothing shows is named as not readable, never filled with a plausible one. Write each statement from its lines at that moment — every condition, operand, boundary, default and literal they hold ([extracted-genome-guide.md § Source values](../shared/extracted-genome-guide.md)) — since the reference is the claim that nothing in them was lost. A step also says what its lines mean together and none of them shows: what follows when what it reads is empty, missing, malformed or several; what nothing checks, a record or file of an earlier run included; what a failure or a repeat leaves behind; what it receives and never uses. A numbered line the genome rightly leaves out goes to `<WORK_DIR>/left-out.txt` as `<LINES>: <reason>`, written in the same message: a value no step reads, an argument handed on unchanged, a wrapper with no content, a part the plan of the reading leaves out. A new `read` into the same folder sets the file aside, since its numbers no longer hold.

## Checking

```bash
SCRIPT trace "<WORK_DIR>" "<GENOME_MD>"        # the process genome, its component genomes included, or the one component genome
```

One run prints everything a script can find, the strict check of [SKILL.md § Check](../../SKILL.md#check) included:

| Printed | Do |
|---|---|
| `OPEN` — source lines no statement names | Write what they do, or give the reason in `left-out.txt`. A reference added to a statement that does not carry the line is a false claim |
| `TEXT` — a text the source writes, shows or compares that no genome holds as spelled | Write it as spelled; leave it when the genome quotes it with the inserted values named in braces, or the text embeds an activity name or path: then quote it in its step's Source Map row |
| `WIDE` — lines that only a statement on more than 15 lines names | Confirm it says what each line does, else write what it leaves out |
| `NOT READ` — files the script could not read | Read and compare each yourself |
| `REFERENCE`, `STEP TABLE`, `ENTRY` | Fix the reference, or the row (Step 9 there) |
| `FAIL` | Fix the form |
| `UNSOURCED` — steps, rules and handlers that name no source line; the other sections are not looked at | Each is an answer, a decision or what follows from several lines: name its lines, its entry (`D3`) or take it out. What is left is judged once, by the readers in the first round and by you in a later one |
| `TWICE` — files two projects hold, numbered in the first alone | The genome of each project says what they do there, or names the component that does it: no `OPEN` line shows that one is missing |
| `CHECK <file>`, once no `OPEN`, `REFERENCE`, `STEP TABLE`, `ENTRY` or `FAIL` is left, whatever else is printed beside it; a part's notes get none | A reader for each file, below |
| `CHANGED <file>`, in a later round | Read it yourself and judge each statement against its lines, a new one without a line against the source, since a fix can state something the source does not do |

In the first round, follow the runs of [genome-questions-guide.md § What no single step shows](../shared/genome-questions-guide.md#what-no-single-step-shows). Settle in the same round what no script sees of [genome-format-guide.md § Writing Rules](../shared/genome-format-guide.md): code wording, a rule that only repeats a substep, a rule no criterion meets, a composite action with no contract.

**Fresh readers judge what no script can**: which statements are wrong, and what the lines mean together that no statement says. Where the host has subagents, start one per `CHECK` file, all in one message, on a smaller model of the lead agent's family but never its smallest (none between: the lead agent's own), with this prompt alone: "Follow the instructions at the top of `<CHECK file>`." For another framework's export the prompt goes on: "First read the signal tables and the expression translation of `<SOURCE_GUIDE>`: an option's stored name does not always say what it does." Without subagents, read each `CHECK` file and judge it yourself. Confirm each point they return in the reading, or with `show`, before editing: a reader's verdict is a claim. An `UNSAID` point the lines prove goes into the step, rule or handler it belongs to, with its lines; one that turns on what a package or the platform does is written as its documentation states it, or `*[Inferred]*`. Wait for every reader's reply. One that ends without its lists is started again once; a file still without a verdict, and every file where the host starts no reader, you judge yourself before the references are removed.

All of a round's edits go out in one message; a rewritten line keeps or updates its references. Run the command again and judge its `CHANGED` file. The check is done once every returned point and every verdict on a suspected source defect is edited in. At most three rounds, counted from the first that writes `CHECK` files, after at most three that clear what keeps them from being written; a `FAIL` or `OPEN` left then sends you to judge the genome against the readings yourself. What the last round leaves is named in the closing message. An extraction in parts: [extraction-parts-guide.md § What Extraction Adds](../shared/extraction-parts-guide.md) item 9.

## Closing

```bash
SCRIPT close "<GENOME_MD>"        # removes the references, then runs the strict check
```
