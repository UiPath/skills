# Genome Approval Guide — from a written genome to its build

The one approval every genome gets before it is built, whatever it was written from, and the hand-over. `author` reads it when a build follows, extraction before a rebuild, `edit` for a change that waits in the genome.

## Get It Approved

One message the user can decide from without opening the file:

- the path, and in two sentences what the automation will do;
- the projects;
- what people do before and after it;
- a new automation: what it will do on each case the user did not think of; a rebuild: what will differ from today, what is dropped and what stays although it looks wrong;
- the decisions you took yourself, each with its reason;
- each `*[Inferred]*` line as a question;
- where the steps stand, when that is not in the genome, and that they can be written in later.

A build planned for later gets the same message now, while the people who know are at hand. Nothing is built before the yes. A correction is written in and its lines shown again. On the yes, write `Approved` in Status, dated and by role, remove the marks the answers settled and move their entries to Decided.

A yes given before the genome was written ("write it, then build, I trust you") is an approval once nothing is open; "write it, then build it" alone is an order of work, not a yes. **An agreed SDD is the approval of what it holds:** `Approved` names it with its date, and the message asks only about what the genome adds or reads differently. **An answer sits with somebody else, or nobody replies:** `Approved` stays `not yet`, and Open Decisions holds each question with its options, what each does, and who answers it; one about the build itself (when the old automation stops, where the robot may be run) is named by its line in Conditions of the Build. Name them, and stop.

## Hand It Over

Invoke `uipath-genome` with `build "<GENOME_MD>"` and the user's request quoted verbatim, in the same session; for a build planned for later, say that asking for it then is enough. Nothing is handed over while a question is open: the genome holds it with who answers it, and the build is asked for again once it is answered. `prepare "<GENOME_MD>"` is for a request to prepare the build. The hand-over adds nothing the genome does not hold, and never a waiver of a question the user did not write. `uipath-genome` not installed → say that the build needs it, and stop.
