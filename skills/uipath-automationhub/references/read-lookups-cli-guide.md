# Look Up Automation Hub Data — CLI flow

Read-only answers about the pipeline, the Automation Store, the Automation Hub audit log, an automation's business case, and the assessment questions. CLI only.

> **Use this flow only after the preflight in [`cli-commands.md`](cli-commands.md) passed.** All commands: append `--output json`.

**Every list below:** the default page is 20 records. Pass `--limit 1000` when the answer needs all of them (`--output-filter` also requires an explicit `--limit`), and check that `Pagination.HasMore` is `false` before you report a total. An empty `Data` with `Result: Success` means there are none: say so, don't retry.

**An automation named instead of given by id:** resolve it first with [`get-process-cli-guide.md`](get-process-cli-guide.md) → Step 1. `store-reviews` and `business-cases` take the id only.

If a command fails because Automation Hub isn't available on the tenant, report the message from [`cli-commands.md`](cli-commands.md) → **Automation Hub not available on this tenant**, and stop.

## Pipeline: which automations are in which phase

```bash
uip ah pipelines list --limit 1000 --output json --output-filter "[?Phase=='Qualification'].{Id: Id, Name: Name, Status: PhaseStatus}"
```

- Drop the filter for the whole pipeline, and group by `Phase` in `PhaseOrder` order.
- `Phase` and `PhaseStatus` are display names. If a phase filter returns nothing, list the distinct phases with `--output-filter "[].Phase"` before saying the phase is empty: the tenant may name it differently.
- Don't use `automations list --search` for this: it searches text, not phases.
- Other fields: `Priority`, `AutomationScore`, `EstimatedBenefitFtes`, `EstimatedBenefitPerYear`, `EaseOfImplementation`, `BusinessUnit`, `Department`. A value of `null` or `-1` in the score and benefit fields means not estimated. Never add it to a total.

## Automation Store: listings and reviews

```bash
uip ah store-listings list --limit 1000 --output json
uip ah store-reviews list <automation-id> --limit 1000 --output json
```

- Listings carry `Id` (the automation id), `Name`, `ReviewCount`, `ReviewScore`, `DownloadCount`. Narrow with `--search "<text>"`.
- Reviews carry `Score`, `Title`, `Description`, `UserId`. A 404 means there is no such automation.

## Audit log

Automation Hub keeps its own audit log, separate from the tenant audit trail. It comes as one CSV file per week.

```bash
uip ah audit-logs list --start-date <YYYY-MM-DD> --end-date <YYYY-MM-DD> --output json
uip ah audit-logs download --uri "<Name>" --destination "./<file>.csv" --output json
```

- Each entry has a `Name`, which contains the week it covers, and an `EntryCount`. Pass `Name` to `--uri` exactly as returned, in quotes: it contains parentheses.
- Download only when the user asks for the entries or a file. To the question "is there a log for last week?", the list is the answer.
- Download to the current working directory, never `/tmp`: hosted runtimes can't read it back from there.
- **The CSV holds personal data** (user emails, request details). Tell the user where the file is, and summarize it instead of pasting rows, unless they ask for specific entries.

## Business case: cost and benefit of one automation

```bash
uip ah business-cases get <automation-id> --output json
```

`Data.Sections` is a tree of titled sections (project plan, robots and benefits, cost estimates), with values in each section's `InputFields`. `BaselineIsSet: 1` means the baseline is frozen. A `null` value was never filled in: report it as missing, never as zero. If every value is `null`, say that the business case hasn't been filled in.

## Assessment questions

```bash
uip ah questionnaires list --assessment high-level --all-fields --limit 1000 --output json --output-filter "[].{Section: Section.QuestionnaireSectionTitle, Questions: Questions[].{Text: QuestionText, Mandatory: QuestionIsMandatory}}"
```

- `--assessment` is required: `high-level`, `detailed` or `citizen-development`. If the user doesn't say which one, run all three.
- Keep `--all-fields`: without it, some `uip` versions return the questions without their text.
- Only active questions are listed. Add `--no-active-only` for inactive ones too, or `--mandatory-only` for the required ones.
- These are the classic assessments. For the questions of a specific idea flow, such as Business Process, fetch that flow's schema instead: [`publish-process-cli-guide.md`](publish-process-cli-guide.md) → Step 3.
