# Summarize Evals Guide

Check how good a summary is. `summarization checklist draft` drafts a checklist from one to five Summarize runs of a document: the key facts the runs agree on and, with the prompt, the rubric and the slots it asks for. `summarization judge` grades one finished summary against a checklist: which key facts it covers, which claims the document does not support, which forbidden claims it makes, and whether it follows the rubric and the prompt's sections.

Both start runs like any capability: every call starts a new run, and runs are read and resumed with `runs get` (SKILL.md Critical Rule 5). Neither takes a document: both read the Summarize runs you name, in the folder they ran in. The shared rules (the same folder choice on every call, `--wait` with a lower `--timeout`, never starting a run again to resume it, acting on `Retry` and `ErrorCode`) are in SKILL.md.

## The loop

1. Summarize the document 1–5 times with the same `--prompt` ([Summarize Guide](summarize-guide.md)). Keep each `RunId`. More runs give the drafter more to compare.
2. Draft a checklist from those runs, with the same `--prompt` ([checklist draft](#summarization-checklist-draft)).
3. Show the draft to the user. They correct it and add forbidden claims (the drafter writes none). Save it to a file.
4. Judge a run against the saved checklist, with the same `--prompt` ([judge](#summarization-judge)).
5. Report the judgement as returned ([Judgement](#judgement)).

## Rules

1. **Draft and judge only succeeded Summarize runs, from the folder they ran in.** A run still going answers `run-not-final`, a failed one `run-failed`; a judge, drafting, or Digitize run answers `settings-invalid` (`is not a summarize run`). Every `--run-id` of one draft must be a run of the same document.
2. **Pass the prompt the summary was written from, unchanged, to both commands, and the schema of a JSON summary to `judge`.** The judge reads the summary with the prompt, and both commands take the sections from its markdown headings: the drafter places facts under them, and the judge checks the summary's structure against them. For a `--format json` summary, pass the same schema to `judge` with `--output-schema-file` (or `--output-schema`): the judge reads each value with its field's description. Without `--prompt`, the drafter drafts key facts only, and the judge reads the summary without it and checks no structure. Keep a long prompt in a file and pass `--prompt "$(cat <PROMPT_PATH>)"` each time.
3. **Judge with a drafted checklist only when the user asked for that judgement.** A drafted checklist is the drafter's guess at what matters; the user decides. When the user asked how good a summary is but gave no checklist, draft one, save `Data.Result.Checklist` to a file, show it, ask for corrections and forbidden claims, and stop: run no `summarization judge` until they have reviewed it. "Is this summary any good?" is not a request to judge with your draft, even when judging it would answer the question faster. When the user asked you to draft and then judge with the draft, do both, and say in the report that the checklist is an unreviewed draft.
4. **Start each run once, and resume it with `runs get`.** `judge` and `checklist draft` start a new run on every call. On `Result: TimeoutError` run the `runs get` command printed in `Instructions` as it is printed: keep its `--wait` and its folder, and add only your own `--timeout` (SKILL.md Critical Rules 5 and 6). Without `--wait` it can print a run that is still going.
5. **Report the judgement as the judge returned it.** Give `Passed`, each score, and every failed id with its item's `text` from the checklist. Do not re-grade the summary yourself, and do not call a summary that `Passed: false` good enough.

## Task Navigation

| User request | Action |
|---|---|
| "Is this summary any good?" / "Judge run X against my checklist" | [judge](#summarization-judge) with the user's checklist file and the summary's prompt, plus its schema for a JSON summary. |
| "Is this summary any good?" with no checklist | [The loop](#the-loop): draft from the user's runs, save and show the draft, and stop for their review (Rule 3). No judge run in this turn: judge after they reply. |
| "Make a checklist for this document" | [checklist draft](#summarization-checklist-draft) from 1–5 Summarize runs of it; save and show `Data.Result.Checklist`. |
| "Use the same checklist items for every document" / "Draft the next document" | [checklist draft](#summarization-checklist-draft) with `--items-file` set to the previous draft's saved checklist file, so its facts fill the same [slots](#slots-and---items). |
| "Check more values of each item" | `--max-facts-per-slot <COUNT>` (1 to 10; default 3). |
| "Add that it must not say X" | Add `{ "id": "x<N>", "text": "<CLAIM>" }` to `forbiddenClaims` in the checklist file, with an id unique in that list. |
| "Why did it fail?" | Each failed id in the [Judgement](#judgement) names a checklist item or a summary claim; `Data.Result.Report` holds the judge's evidence and reason for each. |
| "Check on judge run X" / the wait timed out | `uip documents runs get "<RUN_ID>" [--folder-path '<FOLDER_PATH>'] --wait --timeout <SECONDS> --output json`. |
<!--skill-flavor:eval-set-row:start-->
| "Run my eval set" / "Evaluate over a dataset" / "Add this checklist to the node's evals" | Not in `uip documents`, which judges one summary at a time. A Summarize node's eval set in a flow (documents, checklists, runs) is `uip maestro flow eval` →uipath-maestro-flow. A checklist drafted here goes into it with `uip maestro flow eval checklists set --draft`. |
<!--skill-flavor:eval-set-row:end-->

## summarization checklist draft

```bash
uip documents summarization checklist draft --run-id "<RUN_ID>" ["<RUN_ID_2>"…] --prompt '<PROMPT>' [--folder-path '<FOLDER_PATH>'] [--items-file "<ITEMS_PATH>" | --items '<ITEMS_JSON>'] [--max-facts-per-slot <COUNT>] [--wait] [--timeout <SECONDS>] --output json
```

| Option | Default | Meaning |
|---|---|---|
| `--run-id <run-id...>` | required | 1–5 `RunId`s of succeeded Summarize runs of the same document, space-separated after one `--run-id`. Repeats are dropped; none, or more than 5, fail locally. |
| `--prompt <text>` | none | The prompt the runs were written from (Rule 2). The rubric, the slots and the sections come from it. Quote it as in the [Summarize Guide](summarize-guide.md#summarization-start). Without it, the draft has key facts only. |
| `--items-file <path>` | none | Items every document's draft fills: a JSON list of `{ "id", "text" }` items (optional `summarySection`, a list of headings), or an earlier draft's saved checklist, whose slots it reads. At most 60 items, ids unique. See [Slots and --items](#slots-and---items). |
| `--items <json>` | none | The same inline. Pass one of the two, never both. |
| `--max-facts-per-slot <count>` | `3` | How many facts the draft keeps for each slot, a whole number from 1 to 10. A checklist samples the most telling values; it doesn't list every value. Raise it only when the user wants more of each item checked. |
| `--wait`, `--timeout <seconds>` | off, `300` | Poll until the run is final (Rule 4). |
| `--folder-path` / `--folder-key` | the Personal Workspace | The folder the runs ran in, or none when they ran without one; the drafting run starts there too. |

A finished draft prints:

```json
{
  "Result": "Success",
  "Code": "DocumentsSummarizationChecklistDraft",
  "Data": {
    "RunId": "<RUN_ID>",
    "Capability": "DraftSummaryChecklist",
    "Status": "Succeeded",
    "Result": {
      "Checklist": {
        "keyFacts": [
          { "id": "k1", "text": "The invoice total is $1,240.00.", "importance": "mustHave", "slot": "s1" }
        ],
        "slots": [{ "id": "s1", "text": "The total" }],
        "rubric": [
          { "id": "r1", "text": "States who issued the invoice and to whom.", "kind": "must" }
        ]
      }
    }
  }
}
```

`Data.Result.Checklist` is the draft as the service wrote it, with camelCase keys. Save it to a file; once the user has reviewed it (Rule 3), pass that file to `judge --checklist-file`. `judge` also takes the whole saved `Data.Result` (`{ "Checklist": … }`) as it is. `cut`, when present, says how many statements and facts the drafter's caps left out: mention it, since the draft is incomplete.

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
| `keyFacts[]` | `id`, `text`, `importance`: `mustHave` or `niceToHave`. Optional `detail`: what the fact is about, which the judge uses to tell which statement of the summary is the fact; keep it when editing the fact, and drop it if you change what the fact is about. The drafter's own fields, such as `slot`, the judge ignores. At least one key fact is required. |
| `forbiddenClaims[]` | `id`, `text`: a claim a good summary never makes. |
| `rubric[]` | `id`, `text`, `kind`: `must` or `mustNot`. |

Every item needs an `id` and a `text`, and the `id` is unique within its list: the judgement reports failures by these ids. `judge` checks this, and that there is at least one key fact, before any call. When editing a checklist, keep existing ids and give new items new ones.

## Slots and --items

With `--prompt`, a draft also lists `slots`: the things every summary written to the prompt should report, such as "The parties" or "The total". Each key fact names the `slot` it fills. The judge ignores both, so the checklist still goes to `judge` as it is.

To compare documents slot by slot, draft each next document with `--items-file` set to the last saved checklist file. The CLI reads that draft's slots as the items to fill: a slot with an `itemId` fills the item it names, and any other slot is an item by its own `id`. The new draft fills the same ids, and its slots without an `itemId` are things the prompt asks for that the items don't cover. Show the user those new slots, and keep the ones they accept for the next document. A document that has no fact for an item isn't judged on it.

## summarization judge

```bash
uip documents summarization judge "<RUN_ID>" --checklist-file "<CHECKLIST_PATH>" --prompt '<PROMPT>' [--folder-path '<FOLDER_PATH>'] [--output-schema-file "<SCHEMA_PATH>" | --output-schema '<SCHEMA_JSON>'] [--wait] [--timeout <SECONDS>] --output json
```

| Option | Default | Meaning |
|---|---|---|
| `<run-id>` | required | The `RunId` of a succeeded Summarize run. |
| `--checklist-file <path>` | required, or `--checklist` | A [checklist](#checklist) file, or a drafting run's saved `Data.Result`. |
| `--checklist <json>` | none | The same inline. Pass one of the two, never both. |
| `--prompt <text>` | none | The prompt the summary was written from (Rule 2). The judge reads the summary with it and checks the structure against its headings. Quote it as in the [Summarize Guide](summarize-guide.md#summarization-start). |
| `--output-schema-file <path>` | none | The JSON Schema a `--format json` summary was written with (Rule 2). Checked before any call: it must be a JSON object. |
| `--output-schema <json>` | none | The same inline. Pass one of the two, never both. |
| `--wait`, `--timeout <seconds>` | off, `300` | Poll until the run is final (Rule 4). |
| `--folder-path` / `--folder-key` | the Personal Workspace | The folder the Summarize run ran in, or none when it ran without one; the judge run starts there too. |

## Judgement

```json
{
  "Result": "Success",
  "Code": "DocumentsSummarizationJudge",
  "Data": {
    "RunId": "<RUN_ID>",
    "Capability": "JudgeSummary",
    "Status": "Succeeded",
    "Result": {
      "Passed": false,
      "Scores": { "Coverage": 0.75, "Faithfulness": 1, "Adherence": 1, "Structure": 1, "CitationAccuracy": 0.9 },
      "MustHaveMissed": ["f2"],
      "UnsupportedClaims": [],
      "ContradictedClaims": [],
      "ForbiddenAsserted": [],
      "MiscitedClaims": ["s4"],
      "PartialCitations": [],
      "Report": { "scores": { "passed": false } }
    }
  }
}
```

| Field | Meaning |
|---|---|
| `Result.Passed` | The judge's verdict. Report it as is (Rule 5). |
| `Result.Scores` | `Coverage` (key facts stated), `Faithfulness` (claims the document supports), `Adherence` (rubric followed), `Structure` (prompt sections followed), `CitationAccuracy` (citations that back their claims), each from 0 to 1, or `null` when there was nothing to score. |
| `Result.MustHaveMissed` | Ids of `mustHave` key facts the summary left out. |
| `Result.ForbiddenAsserted` | Ids of forbidden claims the summary makes. |
| `Result.UnsupportedClaims`, `Result.ContradictedClaims` | Ids of the summary's claims the document does not support, or contradicts. |
| `Result.MiscitedClaims`, `Result.PartialCitations` | Ids of claims whose citations point at the wrong passages, or back them only in part. |
| `Result.Report` | The judge's full report: each verdict with its evidence and reason. Quote it when the user asks why. |

## Evals errors

| `Result` / code | Cause | Do |
|---|---|---|
| `ValidationError` / `invalid_argument`, before any call | No checklist; a checklist without key facts, with an item missing its `id` or `text`, or with a repeated id; no `--run-id` or more than 5; `--items` that is not a list of items or a draft, over 60 items, or with a repeated id; `--max-facts-per-slot` outside 1 to 10; a schema that is not a JSON object | Fix what `Message` names. |
| `Context.ErrorCode: run-not-final` or `run-failed` | A `--run-id` or `<run-id>` that is not a succeeded Summarize run | Rule 1: wait for the run with `runs get --wait`, or pass a succeeded one, with the folder it ran in. |
| `Context.ErrorCode: settings-invalid`, `Run <RUN_ID> is not a summarize run` | A `RunId` of a judge, drafting, or Digitize run | Pass the `RunId` of the `summarization start` run. |
| `Context.ErrorCode: run-not-found` | A wrong id, or another folder | Pass the folder the Summarize run ran in, or none when it ran without one. |
| `Failure` / `not_supported`, `Context.ErrorCode: capability-disabled-for-tenant` | The capability is turned off for the tenant | Report it; an administrator has to turn it on. Do not retry. |
| `Failure` / `not_supported`, `Context.ErrorCode: not-supported-yet` | The tenant doesn't have the capability yet | Report it. Do not retry. |
| `Failure` on a `Failed` run, `Retry: RetryLater` | A transient fault in the service; the run did not finish | Wait, then start the same judge or draft once more. On a second `RetryLater`, report it (SKILL.md Critical Rule 7). |
| `Failure` on a `Failed` run, `Retry: RetryWillNotFix` | The run failed; `Message` carries the service's code and reason | Report it with the `RunId`; run again only after the checklist, runs, or prompt changed ([Results Guide § Errors](results-guide.md#errors)). |
| `TimeoutError` | The wait ran out; the run keeps going | Rule 4. |

Exit codes are the shared ones ([CLI Reference § Exit codes](cli-reference.md#exit-codes)).
