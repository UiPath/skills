# Genome Questions Guide

Content rules for a genome's Configuration Questions, Open Decisions and Decided sections and for the `*[Inferred]*` mark, however the genome is produced. The sections' place among the others, their stubs and the rules every section follows: [genome-format-guide.md](genome-format-guide.md).

## Configuration Questions

Format: `N. {Question}? ({setting | constant}; default: {value})` — every question names its kind (below) before its default. A question keeps its number, since business rules, the SDD and answers cite it (`CQ3`): a new question goes at the end, and one the genome no longer needs stays as `N. Withdrawn: {why}.`

**Authored genomes** ask what the description leaves open, and every value it gives that depends on the environment (a path, a URL, an address, a server, credential or queue name) or that the business sets and may set otherwise next year (a threshold, a limit, an amount, a count), the given value being the default: the build keeps it in the project's configuration, where it is changed without opening a workflow. They are confirmed as one list, never asked one by one. A given value that belongs to what the automation is (a column name, the application itself) is a fact where it acts. A business value the description does not give (a limit, an amount) reads `default: none`: its question holds the build as an open entry does, and no value is invented for it, also when the request asks for defaults. One given for some cases and missing for others is split: the missing value is a question of its own. The answer becomes its default: `(constant; default: 500, given {YYYY-MM-DD} by {role})`. A constant an extracted source leaves out (`not in the export`) holds the build the same way.

**Extracted genomes ask only what the source leaves open**, and state every other value as a fact where it acts: [extracted-genome-guide.md § Open values](extracted-genome-guide.md).

**A setting depends on the environment.** Every Orchestrator connection the automation is deployed to is its own environment — dev, UAT, prod — and the build is often made on another machine and tenant than the one it runs on. Mark each Configuration Question as:

- a *setting* when its answer differs between environments (hosts and URLs, mailboxes and recipients, shares and paths, credential, queue, bucket, asset and Data Fabric entity names, schedules, language models) or must change without a new version (a key the source reads from its configuration store);
- a *constant* when it is the same in every environment and a change to it is a change to the automation (thresholds, limits, retry counts, message texts).

The kind is written in the question's parenthesis, before the default: `(setting; default: …)` or `(constant; default: …)`. A question that asks each environment's value gives a default per environment: `(setting; default: Test in test, Live in production)`; an environment with no default reads `none`, and the question is needed for it. A configuration key is not by itself one setting: several keys that always carry the same value (one recipient list repeated per notification type) are one setting, and a key whose value only names another resource (a vault alias, a table name fixed by the setup) is a fact. A source's own configuration store (a config table, a properties file, a workbook) is not a Platform Dependency of the rebuild: its keys become questions or facts, and where the rebuild's settings and constants live is decided by execution's configuration questions.

Both modes: when the open values run to dozens (a configuration table or procedure), group them by theme into one question per theme and name every key inside its question, before the question mark, so the list stays readable and the build can still map each key: `4. Which folders does the run use — the drive letter (row 5) and the in-process, processed and invalid folders (rows 6–8)? (setting; default: not in the export)`. A grouped question holds values of one kind; a theme whose values are settings and constants is two questions. When an empty value would change the flow instead of failing (an end time that compares as reached, a list matched by containment), the question says so — "required: empty ends the run" — so the build guards it. What the user said about the scaffolding (the folder, the target framework, the expression language, package versions) is handed to the build, never listed here.

## Open Decisions

Every point the genome leaves to a person, one numbered entry each — and every SDD Build Assumption, which a build skill answers ([genome-from-sdd-guide.md](../author/genome-from-sdd-guide.md) item 7; [open-questions-guide.md](open-questions-guide.md) lists it apart from the people's items) — in the file that owns it: a component's point in its component genome, a point spanning components in the process genome. The interview asks them ([interview-guide.md](../interview/interview-guide.md)), an SDD lists them for the people who answer them when there is one ([sdd-from-genome-guide.md](sdd-from-genome-guide.md)), and the build reads the same list. Format: `N. {The decision as a question}? ({tier}; answered by: {role}; {Builds now | Recommended | Reading | Until answered}: {…}; instead: {an option}) — {step <N>, <step name>, or the section}`, one `instead:` per other option, and `Builds now:` after `Recommended:` when the genome builds something other than the recommendation.

Tiers, in the order the owner reads them, by what a wrong default costs:
1. **business outcome** — what is written to a system of record, what the business is sent and who receives it, which item is worked, skipped, charged or paid, the amount an outcome rests on (gross or net, the currency). No option is recommended: the owner rules, and `Builds now:` says what the genome describes until then. An inferred point that decides an outcome is this tier too, with `Reading:` beside its options.
2. **run behaviour** — how a run counts, retries, recovers, stops, logs or reports: the reason, message or comment it records for an item, a failure notice and what it carries, never its outcome. `Recommended:` the evident intent, in words ("retries every failure three times"). Under a request that keeps the rebuilt behaviour as it is ([extracted-genome-guide.md § Source Defects](extracted-genome-guide.md)), `Recommended:` the source's behaviour, which the request chose, and the intent is the `instead:` option.
3. **reading** — an inferred point with no outcome of its own: a purpose, a caller, a name, a format. `Reading:` what the genome takes it to be, and why it is inferred. One the build can settle by looking (a screen label, a window title, whether a connector offers an operation) ends its parenthesis with `; checked against the application`, and nobody is asked it.
4. **material** — an object or file the build needs that nobody has supplied. That is an automation the source calls that the export does not hold, or a file from outside the export whose content a step rests on (a template it fills, a workbook whose sheets and columns it reads). It is also the expected results of logic that runs over tables the source ships, when no expected results ship with it. `Until answered:` what the build does without it — a placeholder, a stop, expected values taken from the genome's rules alone.

**Answerer roles.** Every entry names one in its `answered by:`; an SDD item, an interview question and the closing counts take it from there:
- `the process owner` — business outcomes, rules, exceptions, scope: the business outcome and run behaviour tiers;
- `whoever knows the process` — how a step is done today: the reading tier;
- `whoever holds the source` — an object or file the build needs: the material tier;
- `the system's owner` — access route, accounts, test instance;
- `the environment's owners` — hosts, mailboxes, folders, schedules per environment;
- `the delivery lead or the centre of excellence` — organisation standards, the preferences file.

A tier's role holds unless the point is another owner's (a system's owner, the environment's owners). A Configuration Question is the environment's owners' when it is a setting, and the process owner's when it is a constant.

Only what nothing else answers is an entry. A point the source, an agreed SDD, the request, the preferences file or the tenant settles is a fact, written where it acts. What follows from how a flow is divided (a unique reference, a lock) belongs to that entry, never to one of its own. The platform the automation is delivered on (Automation Cloud, Automation Suite, standalone) is a condition of the build, asked with the others and never an entry. Every other point is classed before it is written:
- a safe default (a retry count, a timeout, a format the target fixes) is the genome's own value, a fact or a Configuration Question's default;
- one whose reading changes what is built or a business outcome is an entry with its default (`builds now:`, `recommended:`, `reading:`);
- one with no reading and no safe default is an entry with `until answered:`, or a Configuration Question whose default the build cannot run with.

Each of these is an entry:

- every `*[Inferred]*` point;
- every source defect with no `User ruling`, except one whose rebuild follows an intent the source states and that changes no business outcome, and one in a value a Configuration Question asks ([extracted-genome-guide.md § Source Defects](extracted-genome-guide.md));
- a detail an evident intent leaves open, with the options the step lists;
- each `Not covered` object of the Source Map, its row ending with its entry (`(D3)`), a business outcome since it decides what is built (`Builds now:` left out; `instead:` translate it now): decided when the request or the user's Unused parts answer left the object out, open when only an unattended default did. An `Unused` object is none, since nothing runs it today and leaving it out changes nothing the automation does, unless its project makes a call whose target is computed at run time: it may be the callee, so it is an entry that asks;
- each `Resource discrepancies` row (`Builds now:` the source; `instead:` the resource);
- each behaviour a reached step of the source has that the rebuild drops for want of a counterpart (a scheduler's own options, a runner's selection switch), run behaviour (`Recommended:` the target's nearest counterpart, naming what it does not keep; `instead:` leave it out). Where the target can express part of the behaviour — a switch some of whose choices it has, such as local runs among remote ones — the recommended option builds that part, as a setting or a value per test set, and leaves out only the rest;
- material.

A value a Configuration Question asks is that question, never an entry. Points one answer settles — one defect repeated, one reading applied throughout — are one entry whose location names every place; two points on one line that one answer does not settle are two entries, each with its mark.

**An open entry holds the build:** `uipath-genome` builds a genome once Open Decisions holds none. Until then `Builds now:`, `Recommended:` and `Reading:` say what the genome describes, never what gets built. The build itself settles two kinds, which hold nothing: an SDD Build Assumption, by its skill, and a reading checked against the application.

Every open entry is named where the genome states its point: a marked line (`*[Inferred: D3]*`), a defect's `(ruling open: D3)`, a defect index row or a Source Map row (`(D3)`), or, for a process genome's entry, a component's `process D3`. An entry nothing in the genome names is no question about it, and is not written.

A number is given once, across both sections, and never reused, so it stays the one every SDD and answer cites (`D3`); a new point takes the next free one. An open entry carries it in its own line, `- **D3.** {question}? (…)`, since a plain list is counted anew by whatever displays it once an entry before has left. An entry that is settled leaves Open Decisions and becomes a row of Decided.

### Decided

One row per decision taken, in the order of the numbers: `| D3 | 2026-11-04 | An order without a delivery date waits for the sales desk. | the process owner | it is shipped twice otherwise |`.

- **An answered entry** (it then *reads decided*): the answer as a statement of what the automation does, the role that gave it, and the reason where one was given. The section that owns the point states it too, since the build and the reader look there.
- **A choice the writer or the build made itself** (how an application is reached, how the work is divided into projects, a timeout), when somebody maintaining the automation would ask about it: by `the planner` or `the build`, with why. A rule, an outcome or a recipient is never one of these.
- **A decision that replaces another** says so (`replaces D7`), and the older row gains `replaced by D19` and stays.
- **An entry the genome no longer raises**: `Withdrawn: {why}` in the Decision cell.
- **A decision that came with a change request** names the request in its Why cell.
- An SDD Build Assumption keeps its trailer (`— SDD Build Assumption A2`) in the Decision cell.

### What settles an entry

The answer of the person its `answered by:` names settles it, given knowing what the automation will then do:
1. **The question is theirs to judge:** in their words, with what each option does to one real case from their files ("order 1042 has no delivery date: shipped with the others, or held until somebody gives one"). Each business outcome and each run behaviour is a question of its own; readings go in one list of plain statements to confirm or correct. A technical choice (a timeout, a log level, how a locked file is retried) is no entry: the genome decides it.
2. **The answer is checked** against the request, the files and the other answers; one that contradicts them goes back with both statements. An answer in the person's own words is said back as what the automation will do; an option taken as shown needs no saying back.
3. **"I don't know", "you choose" and "use the defaults" settle nothing alone.** Name the option you would take and what it does to that real case, for several points in one list, and ask for one yes. Without one, ask who knows; the entry stays open for that person.

### What no single step shows

Once the Workflow is written, follow one run through every step and component, once for each of these: no item; several new items, in the order their source delivers them; an item that came before; a run that stopped half way and starts again. A step that is right for one item can give an outcome nobody described there: a comparison with the last row or the item before, a count, a file name two items share, a page or a limit that hides the rest. State that outcome at the step it shows at. When the source or the description does not show it is meant, it is a business outcome entry too, `builds now` what the source does.

## Ambiguity Marker

When intent is unclear from the source:

- write the best interpretation;
- append `*[Inferred: D<n>]*` to that line, naming the Open Decisions entry that asks it — `process D<n>`, in a component genome, for an entry of the process genome, `CQ<n>` when a Configuration Question asks the value;
- in an extracted genome, record the uncertainty in the Source Map.

Never leave a section empty because the source is ambiguous. Wherever a genome content rule says a line or a value is `*[Inferred]*`, the mark takes this form. A confirmed reading loses its marker, and its entry reads decided.

## Preferences Question

`author` and `extract` ask it once, before writing, skipped when the request names a file or says none: "Do you have a preferences file: your team's standing answers and development standards for UiPath builds? A path, or none." When each verb asks it, and where it goes when no question is asked: that verb's guide. A file named is applied as [genome-format-guide.md § Design Links](genome-format-guide.md) states.
