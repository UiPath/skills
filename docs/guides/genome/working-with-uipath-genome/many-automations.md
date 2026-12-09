# Many automations

[Working with UiPath genomes](../working-with-uipath-genome.md)

**Goal:** a set of automations rebuilt to one standard, with what they share built once.

One genome describes one automation, or one set of projects that run together. A programme of tens of automations needs a few decisions before the first build, or each build makes them on its own and the results drift apart.

## Start with one

Picture folding a hundred envelopes. You would not make the first fold on all hundred sheets, then the second fold on all hundred: you fold one envelope completely, check it, and then fold the rest the way that worked. Rebuilding many automations is the same.

1. **Pick one automation of medium to high complexity.** A simple one shows too few problems to learn from; one with branches, several applications and real data shows most of them in the first round.
2. **Take it through every step,** from the genome to the hand-off, with the people who will maintain the result.
3. **Write down what you would change** in the [preferences file](preferences-and-standards.md#calibrate-it-on-the-first-build), and decide the questions below.
4. **Then build the rest,** in waves, each wave with the updated file.

Customers learn what they want from the first build too: some want each automation on the products that fit it best, others want every one to look like the last. The first build is where that gets decided, at the cost of one automation instead of all of them.

## Shared components

Most estates keep reusable pieces apart from the automations that use them: a sign-in to a common application, a report download, a file conversion. Rebuilt with each automation that uses them, they would be copied into every project, and a fix found in testing would have to be made in each copy.

Decide them before development starts:

- **Each shared component becomes a UiPath library,** a package every consumer installs. Group them by what they work on, such as one library per application, rather than one library for everything: unrelated pieces in one package change together and are tested together.
- **Build the libraries first,** often by one person, and publish them to a feed every build can read. Name that feed in your preferences file's Package feed line.
- **Each later build looks for them.** The build searches your tenant's feed for libraries earlier work published, and offers one that holds what its genome needs as an option, recommended when it lacks nothing ([Build](build-the-genome.md#existing-projects-and-libraries)). Say so in the request when you already know: "Use the libraries on our feed: `Portal.Login`, `Reports.Download`."
- **A later export may carry a changed copy** of a shared component. Building into the existing library updates it in place under a new version, and the report lists every change, with any change to a public workflow marked as breaking for its other consumers.

Each automation's genome stays the record of its own export: a later build reuses the library, never an earlier genome.

## Map the estate before you design the libraries

The shared components the source keeps apart are only the obvious ones. The same logic often sits copied, with small differences, inside automations that never shared anything. To find it, look across the estate before anything is built:

1. **Extract a genome for each automation** in scope, without building. Nothing is built yet, so no design is fixed before you have seen them all.
2. **Ask the agent to read the genomes together,** in one session: "Read these genomes. Which steps recur across them, which differ only slightly, and what would you build as shared libraries? List each with the automations that use it."
3. **Decide the libraries** from that list, write the decisions into the preferences file, and build them first.
4. **Build each automation** against the libraries.

## Duplicated logic and mixed standards

Inside one automation, the source can repeat itself too: the same procedure copied in several places, or the same kind of work done three ways because three people wrote it over the years (one hard-coding each country's rules, the next moving some of them to a configuration file, the last driving everything from configuration). Rebuilt as it is, the rebuild keeps all three ways, and every fix found in testing has to be found three times.

Whether to unify them is a decision about how much the rebuild may change, and it belongs to whoever signs the result off, often the customer. Settle it before the build:

- **Keep the source's shape** when the rebuild must be easy to compare with the source. Every difference is listed, and the automation can be refactored later, with the genome as its plan.
- **Unify in the rebuild** when it may change: name the change in the request that extracts the genome ("Refactor `<folder>`: the country steps follow three patterns; build them once, with each country's rules as configuration"). A refactor or migration request that names a change records it in the genome's Source Map as a requested change, in your words; the build applies it and lists it among its differences from the source. To re-author the whole automation, ask for a full refactor ([Existing automations](existing-automations.md#as-a-refactor)).

Unifying before the build is cheaper than after: a library extracted once testing has started sends the tested automations back to testing.

## Automations that depend on each other

Some automations hand work to others: the output of one is the input of the next, or one starts another.

- **A call the export shows.** When the automation starts another one the export does not hold, the genome names the call, states what goes in and what comes back, and the rebuild calls that automation without building it. Extraction asks once for its export; given later, it is read in.
- **A handover the export does not show,** such as a file one automation writes and another reads on its own schedule, is invisible to the agent. Tell it when you ask for the genome: "This process reads the workbook the intake process writes to `\\share\intake\`". The genome then describes that input as an interface, not a guess.
- **Build them in either order.** Each one can be built and tested on its own, with test data in place of the other's output. When both exist, check the handover between them with real output, and fix the side that disagrees.
- **Automations that always run together,** one starting the next within the same process, belong in one process genome: it holds the map, the handoffs between the projects and the deployment, with one genome per project.

## Several people at once

When several people build in parallel, give them the same three things: the preferences file, the feed with the shared libraries, and the list of which automation depends on which. Then each build follows the same standard, reuses the same libraries and matches the same interfaces, without the people having to know each other's automations.

Next: [Gather what you know](gather-your-inputs.md) about the first automation.
