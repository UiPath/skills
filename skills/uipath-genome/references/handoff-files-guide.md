# Hand-off Files Guide — what a full hand-off adds

Read when the Hand-off answer is full ([configuration-questions-guide.md](configuration-questions-guide.md)). A full hand-off holds, beside the files of [completion-report-guide.md](completion-report-guide.md):

| File | Holds | Written |
|---|---|---|
| `live-checks/<project-slug>.md` | what only the live application can settle, by screen | with each UI target ([ui-target-migration-guide.md § Verifying targets](ui-target-migration-guide.md)) |
| `correspondence/<component>.md` | where the rebuild departs from the source's names and shape, and why | with each component of an extracted genome, unless the Source fidelity answer takes the build's own names and grouping ([source-migration-guide.md § What the executor records](source-migration-guide.md)) |
| `integration-check.md` | the review of the projects against each other and what became of each finding | after every project is built ([execution-guide.md § 3.5](execution-guide.md)) |
| `reports/<project-slug>.md` | each project's group reports: files, validation and link counts, the activity kinds read, what each step's source defects became, what the cleanup sweep removed and added | at each group's end ([execution-guide.md § 2.2](execution-guide.md) step 4), and after the cleanup sweep ([execution-guide.md § 3.2a](execution-guide.md)) |

The README counts and links each file; its Files section lists them.
