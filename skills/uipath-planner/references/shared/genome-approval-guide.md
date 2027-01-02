# Genome Approval Guide — from a written genome to its build

The one approval every genome gets before it is built, whatever it was written from, and the hand-over. `author` reads it when a build follows, extraction before a rebuild, `edit` for a change that waits in the genome. It is asked once nothing in the genome is open.

## Get It Approved

One message the user can decide from without opening the file:

- the path, and in two sentences what the automation will do;
- the projects;
- what people do before and after it;
- a new automation: what it will do on each case the user did not think of; a rebuild: what will differ from today, what is dropped and what stays although it looks wrong;
- the decisions you took yourself, each with its reason;
- what the checks left: a `FAIL` that stays, a check that did not run; of another framework's export also what the pack's rendering got wrong or nobody could settle about the old platform, for the pack's owners;
- the value of each Configuration Question, in one list to confirm or correct; a setting with no value yet is the build's to ask.

A build planned for later gets the same message now, while the people who know are at hand. Nothing is built before the yes, and the yes is a reply to this message. A correction is written in and its lines shown again. On the yes, and never before it, write `Approved` in Status, dated and by role, and remove `(default, unattended)` from each option the message named and, of a source defect, the mark of a value the yes confirmed (`*[Inferred: CQ<n>]*`, `(ruling open: CQ<n>)`).

**A request to build, rebuild or migrate made before the genome was written is an order of work and no yes,** however complete it is, and so is a yes given with the answers ("go ahead", "build once that's settled", "I trust you"): writing a genome brings up cases the questions did not hold and takes decisions nobody has seen yet. The message is sent all the same, and neither the questions nor this message offers to go on without it. Where the genome holds nothing new to the user, it says so and is a few lines long.

**An agreed SDD is the approval of what it holds:** `Approved` names it with its date, and the message asks only about what the genome adds or reads differently.

**An answer is still to be looked up, or sits with somebody else:** `Approved` stays `not yet`, and Open Decisions holds each question with its options, what each does, and who answers it. Name them, and say that `interview`, the build, or `prepare` before it asks for them, and that nothing is built until they are answered.

## Hand It Over

Invoke `uipath-genome` with `build "<GENOME_MD>"` and, quoted verbatim, the user's request and everything they said about the build while the genome was written (the folder, the package versions, what it may run, touch and create), in the same session; the build asks the rest. For a build planned for later say that asking for it then is enough, and that it asks for these again, since they hold for one build; offer `prepare "<GENOME_MD>"` with the same answers quoted, which writes them into the readiness file, where they are to be kept until then. A genome with an open question may be handed over too, when the user wants the build now: it asks for each before anything else and builds nothing while one is open. `prepare "<GENOME_MD>"` is for a request to prepare the build. The hand-over adds nothing the genome does not hold, and never a waiver of a question the user did not write. `uipath-genome` not installed → say that the build needs it, and stop.
