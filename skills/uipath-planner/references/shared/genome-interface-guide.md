# Genome Interface — the component genome's Interface section

Read when writing or reading a component genome's **Interface** section ([genome-format-guide.md](genome-format-guide.md) § Interface).

Inputs, outputs, side effects: the contract the Handoffs table relies on. A project with a file of its own that takes and returns nothing says so: "Runs unattended with no arguments; outputs are the side effects listed in Workflow." Name each input and output by the contract name its callers bind to, spelled as the source spells it, without the source's direction and type prefixes (`in_`, `out_`, `io_`, `dt_`, `str`): `MailboxFolder`, not `in_strMailboxFolder`. A contract name that is a reserved word of Visual Basic or C#, or a .NET namespace or type name (`To`, `Sub`, `Date`, `Type`, `Object`, `System`), takes a qualifier (`ToAddresses`, `KeyDate`, `SapSystem`). Reason: the expression language is chosen at build, and such a name breaks the expressions of one of the two. The source argument is provenance and goes to the Source Map. A component built from its SDD: [genome-component-kinds-guide.md § Components Built from the SDD](genome-component-kinds-guide.md#components-built-from-the-sdd).

**Library components** (a project other components consume as a package, or modules delivered to them without a feed) carry, instead of the three bullets, one table per public workflow — never one table shared by several, which hides each workflow's types and directions: `Argument | Direction | Type | Description`. The Type is the one the rebuild gives the argument — a flag is a Boolean and a count a number, whatever text the source carried them in. The description states the default and the value format (what a flag means, how a date is rendered, which side quotes a value), plus the conventions consumers rely on (naming, defaults, what a failed final check does). This table is the contract consumers are authored against before the library packs; every detail it omits becomes a question between two build groups. A workflow over the analyzer's argument cap (20) carries its optional switches and values in one options object — one In argument with its own table (`Field | Type | Default | Description`).

**State kept between calls.** A library workflow starts each call from its declared defaults, and a library project holds no global variables or constants. State the source keeps from one call of its actions to the next therefore lives in the consumer and crosses each call as an argument. Such state is a value one action stores and another reads, an attached application or handle, or its own instance of another component it calls. The argument is Out from the workflow that produces it, In to each that reads it, In/Out where one changes it. A coded library's static field does outlive a call, but as one value for every caller in the job and none inside an isolated invoke, and no Interface shows it, so it holds none of this state. An attached application crosses as the application handle the owning skill's public-workflow contract has workflows return and accept. The conventions name the holder and the work the source ran on its own — set-up before the first call, a close-down when the run ends, after a failure too — each a public workflow the holder calls at that point. The holder follows the source's instances, as the source guide's § Call Graph Rules state them:

- An instance per caller is held by each caller: a process in its entry workflow for its whole run, passed to the workflows that call the library, and a calling library in its own Interface, since it holds nothing either.

- One instance per run is held by the run's entry workflow and passed to every caller, calling libraries included.

A stored value no action changes is no state: it is a fact or a Configuration Question ([genome-questions-guide.md § Configuration Questions](genome-questions-guide.md)).

**A value passed down only to reach its reader is the reader's own read.** A value is read by the step that uses it, and is no argument of the workflows it passes through, when both hold:

- It is the same wherever and whenever the run reads it — the machine name, the user name, the robot's name.

- The source reads it once and passes it through calls only to reach that step.

A value the caller computes or changes, or one that must hold the value of one moment for the whole run (the run's start time), stays an argument.

**Test components** (a group of test cases over data rows in the single test project) list the row schema per test case: the fields that vary per scenario, separately from the constants in the project's configuration. Credentials appear as the name of a credential asset per row, never as values. Each case names its data set — a single row included — with its row count and where the source keeps it, since the rebuild keeps it there:

- A data set kept in a store is the case's data source, the project's test-data entity filtered on the data set's name.

- One shipped with the project is a variation file in the owning skill's format, named after the case, whose fields stay within the analyzer's argument cap (above).

A case with no data set takes its values from configuration constants.
