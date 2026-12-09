# Summarize Evals Guide

Check how good a summary is. `summarize checklist draft` drafts a checklist from one to five Summarize runs of a document: the key facts a good summary states and the rubric it follows. `summarize judge` grades one finished summary against a checklist: which key facts it covers, which claims the document does not support, which forbidden claims it makes, and whether it follows the rubric and the prompt's sections.

Both run on the same service as Summarize, so [Summarize Guide § How Summarize differs](summarize-guide.md#how-summarize-differs) applies: every call starts a new run, and runs are read with `summarize get`, never `runs get`. Neither uploads the file: both read the pages the Summarize run read. The shared rules (folder on every call, `--wait` with a lower `--timeout`, never starting a run again to resume it, acting on `Retry` and `ErrorCode`) are in SKILL.md.

## The loop

1. Summarize the document 1–5 times with the same `--prompt` ([Summarize Guide](summarize-guide.md)). Keep each `RunId`. More runs give the drafter more to compare.
2. Draft a checklist from those runs, with the same `--prompt` ([checklist draft](#summarize-checklist-draft)).
3. Show the draft to the user. They correct it and add forbidden claims (the drafter writes none). Save it to a file.
4. Judge a run against the saved checklist, with the same `--prompt` ([judge](#summarize-judge)).
5. Report the judgement as returned ([Judgement](#judgement)).

## Rules

1. **Draft and judge only successful Summarize runs, from the folder they ran in.** Anything else (a run still going, a failed run, a judge or drafting run, a Digitize run) is refused before anything starts. Every `--run-id` of one draft must be a run of the same document.
2. **Pass the prompt the summary was written from, unchanged, to both commands, and the schema of a JSON summary to `judge`.** The judge reads the summary with the prompt, and the drafter and judge both take the sections from its markdown headings: the drafter places items under them, and the judge checks the summary's structure against them. For a `--format json` summary, pass the same `--schema` file to `judge`: the judge reads each value with its field's description. Without `--prompt`, the drafter drafts key facts only, and the judge reads the summary without it and checks no structure. If the summary used `--variable`, pass the prompt and schema with the values filled in. Keep a long prompt in a file and pass `--prompt "$(cat <PROMPT_PATH>)"` each time.
3. **Judge with a drafted checklist only when the user asked for that judgement.** A drafted checklist is the drafter's guess at what matters; the user decides. When the user asked how good a summary is but gave no checklist, draft one, save `Data.Checklist` to a file, show it, ask for corrections and forbidden claims, and stop: judge once they have reviewed it. When the user asked you to draft and then judge with the draft, do both, and say in the report that the checklist is an unreviewed draft.
4. **Start each run once, and resume it with `summarize get`.** `judge` and `checklist draft` start a new run on every call. On `Result: TimeoutError` run the `summarize get … --wait` command printed in `Instructions`, with your own `--timeout` (SKILL.md Critical Rules 5–6).
5. **Report the judgement as the judge returned it.** Give `Passed`, each score, and every failed id with its item's `text` from the checklist. Do not re-grade the summary yourself, and do not call a summary that `Passed: false` good enough.

## Task Navigation

| User request | Action |
|---|---|
| "Is this summary any good?" / "Judge run X against my checklist" | [judge](#summarize-judge) with the user's checklist file and the summary's prompt, plus its `--schema` for a JSON summary. |
| "Is this summary any good?" with no checklist | [The loop](#the-loop): draft from the user's runs, save and show the draft, and stop for their review (Rule 3). Judge after they reply. |
| "Make a checklist for this document" | [checklist draft](#summarize-checklist-draft) from 1–5 Summarize runs of it; save and show `Data.Checklist`. |
| "Use the same checklist items for every document" / "Draft the next document" | [checklist draft](#summarize-checklist-draft) with `--items` set to the previous draft's saved checklist file, so its facts fill the same [prompt checklist items](#prompt-checklist-items). |
| "Add that it must not say X" | Add `{ "id": "x<N>", "text": "<CLAIM>" }` to `forbiddenClaims` in the checklist file, with an id unique in that list. |
| "Why did it fail?" | Each failed id in the [Judgement](#judgement) names a checklist item or a summary claim; `Data.Judgement` holds the judge's evidence and reason for each. |
| "Check on judge run X" / the wait timed out | `uip documents summarize get "<RUN_ID>" --folder-path "<FOLDER_PATH>" --wait --timeout <SECONDS> --output json`. |
| "Run my eval set" / "Evaluate over a dataset" | Not in `uip documents`. Report that this skill judges one summary at a time. |

## summarize checklist draft

```bash
uip documents summarize checklist draft --run-id "<RUN_ID>" ["<RUN_ID_2>"…] --prompt "<PROMPT>" --folder-path "<FOLDER_PATH>" [--items <ITEMS_FILE>] [--max-facts-per-slot <COUNT>] [--model <MODEL>] [--wait] [--timeout <SECONDS>] --output json
```

| Option | Default | Meaning |
|---|---|---|
| `--run-id <run-id...>` | required | 1–5 `RunId`s of successful Summarize runs of the same document, space-separated after one `--run-id`. Repeats are dropped; more than 5 fail locally. |
| `--prompt <prompt>` | none | The prompt the runs were written from (Rule 2). The rubric and the sections come from it. |
| `--items <path>` | none | A prompt checklist to fill: a JSON list of `{ "id", "text" }` items, or an earlier draft's saved checklist file, whose `items` it reads. See [Prompt checklist items](#prompt-checklist-items). |
| `--max-facts-per-slot <count>` | 3 | How many facts the draft keeps for each item, 1 to 10. A checklist samples the most telling values (abnormal or changing ones first); it doesn't list every value. Raise it only when the user wants more of each item checked. |
| `--model <model>` | the Summarize processor's default | Another model, only when the user names one. |
| `--wait`, `--timeout <seconds>` | off, `300` | Poll until the run is final (Rule 4). |
| `--folder-path` / `--folder-key` | required | The folder the runs ran in; the drafting run starts there too. |

A finished draft prints:

```json
{
  "Result": "Success",
  "Code": "DocumentsSummarizeChecklistDraft",
  "Data": {
    "RunId": "<RUN_ID>",
    "Status": "Successful",
    "Checklist": {
      "keyFacts": [
        { "id": "f1", "text": "The invoice total is $1,240.00.", "importance": "mustHave", "pages": [1], "summarySection": ["Amounts"] }
      ],
      "forbiddenClaims": [],
      "rubric": [
        { "id": "r1", "text": "States who issued the invoice and to whom.", "kind": "must", "summarySection": ["Parties"] }
      ]
    }
  }
}
```

`Data.Checklist` is ready for `judge --checklist` once the user has reviewed it (Rule 3). `Data.Cut`, when present, says how many statements and facts the drafter's caps left out: mention it, since the draft is incomplete.

## Checklist

A checklist is a JSON file in this shape:

```json
{
  "keyFacts": [{ "id": "f1", "text": "The total is $1,240.00.", "importance": "mustHave" }],
  "forbiddenClaims": [{ "id": "x1", "text": "The invoice is overdue." }],
  "rubric": [{ "id": "r1", "text": "Names both parties.", "kind": "must" }]
}
```

| Item | Fields |
|---|---|
| `keyFacts[]` | `id`, `text`, `importance`: `mustHave` or `niceToHave`. Optional `detail`: what the fact is about, which the judge uses to tell which statement of the summary is the fact; keep it when editing the fact, and drop it if you change what the fact is about. Optional `pages` and `summarySection` (from the drafter; the judge ignores them). At least one is required. |
| `forbiddenClaims[]` | `id`, `text`: a claim a good summary never makes. |
| `rubric[]` | `id`, `text`, `kind`: `must` or `mustNot`. Optional `summarySection`. |

Every item needs an `id`, unique within its list: the judgement reports failures by these ids. When editing a checklist, keep existing ids and give new items new ones.

## Prompt checklist items

A drafted checklist also lists `items`: the things every summary written to the prompt should report, such as "The parties" or "The total". Each key fact names the `item` it fills. The judge ignores both, so the checklist still goes to `judge` as it is.

```json
"items": [
  { "id": "parties", "text": "The parties" },
  { "id": "item-s2", "text": "The total", "new": true, "required": true }
]
```

To compare documents item by item, draft each next document with `--items` set to the last saved checklist file. The draft fills the same ids, and lists what the prompt asks for that they don't cover with `"new": true`. Show the user the new items, and keep the ones they accept for the next document. A new item's `required` says whether the prompt asks for it in every summary (`true`: every document needs a value, one that says the document lacks it if so) or only when the document has it (`false`). Must-have or nice-to-have stays on each key fact, so an optional item can be must-have where it appears. A document that has no fact for an item isn't judged on it.

## summarize judge

```bash
uip documents summarize judge "<RUN_ID>" --checklist "<CHECKLIST_PATH>" --prompt "<PROMPT>" --folder-path "<FOLDER_PATH>" [--schema "<SCHEMA_PATH>"] [--model <MODEL>] [--wait] [--timeout <SECONDS>] --output json
```

| Option | Default | Meaning |
|---|---|---|
| `<run-id>` | required | The `RunId` of a successful Summarize run. |
| `--checklist <path>` | required | A [checklist](#checklist) file. Checked before any call: it must be JSON with at least one key fact, every item with an `id` and `text`, ids unique. |
| `--prompt <prompt>` | none | The prompt the summary was written from (Rule 2). The judge reads the summary with it and checks the structure against its headings. |
| `--schema <path>` | none | The JSON Schema file a `--format json` summary was written with (Rule 2). Checked before any call: it must be a JSON object. |
| `--model <model>` | the processor's default | Another model, only when the user names one. |
| `--wait`, `--timeout <seconds>` | off, `300` | Poll until the run is final (Rule 4). |
| `--folder-path` / `--folder-key` | required | The folder the Summarize run ran in; the judge run starts there too. |

## Judgement

```json
{
  "Result": "Success",
  "Code": "DocumentsSummarizeJudge",
  "Data": {
    "RunId": "<RUN_ID>",
    "Status": "Successful",
    "Passed": false,
    "Scores": { "Coverage": 0.83, "Faithfulness": 1, "Adherence": 1, "Structure": 1, "CitationAccuracy": 1 },
    "MustHaveMissed": ["f5"],
    "UnsupportedClaims": [],
    "ContradictedClaims": [],
    "ForbiddenAsserted": [],
    "MiscitedClaims": [],
    "PartialCitations": [],
    "Judgement": { "scores": { "coverage": 0.83, "passed": false } }
  }
}
```

| Field | Meaning |
|---|---|
| `Passed` | The judge's verdict. Report it as is (Rule 5). |
| `Scores` | `Coverage` (key facts stated), `Faithfulness` (claims the document supports), `Adherence` (rubric followed), `Structure` (prompt sections followed), `CitationAccuracy` (citations that back their claims), each from 0 to 1. |
| `MustHaveMissed` | Ids of `mustHave` key facts the summary left out. |
| `ForbiddenAsserted` | Ids of forbidden claims the summary makes. |
| `UnsupportedClaims`, `ContradictedClaims` | Ids of the summary's claims the document does not support, or contradicts. |
| `MiscitedClaims`, `PartialCitations` | Ids of claims whose citations point at the wrong passages, or back them only in part. |
| `Judgement` | The judge's full output: each verdict with its evidence and reason. Quote it when the user asks why. |

## Evals errors

| `Result` / `ErrorCode` | Cause | Do |
|---|---|---|
| `ValidationError` / `invalid_argument`, before any call | Missing `--checklist` or `--run-id`, more than 5 runs, an unreadable or malformed checklist file, no folder | Fix what `Message` names. |
| `ValidationError` / `invalid_argument`, before any run starts | A run id that is not a successful Summarize run, or one that recorded no digitization | Rule 1: pass successful Summarize runs, with the folder they ran in. |
| `not_supported` (exit 2), `Retry: RetryWillNotFix` | Summarize is off for the tenant | Report it; an administrator has to turn it on. Do not retry. |
| `Failure` / `execution_failed` | The run failed; `Message` carries ECS's reason | Report it with the `RunId`. Run again only after the checklist, runs or prompt changed. |
| `TimeoutError` | The wait ran out; the run keeps going | Rule 4. |
| `Failure`, "succeeded, but its judgement (or checklist) could not be read" | The output's download failed | Run the `summarize get` command in `Instructions`. Do not start a new run. |

Exit codes are those of `summarize` ([Summarize Guide § Summarize errors](summarize-guide.md#summarize-errors)).
