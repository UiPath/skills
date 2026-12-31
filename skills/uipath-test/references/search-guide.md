# Search guide — ask a project a question with `uip tm search`

## What you can ask

| Filter | Example |
|---|---|
| Labels | "Find all requirements labelled 'Release 1.0' and 'Design'" |
| Custom fields | "Find all requirements where Owner is Joe and Priority is High" |
| Text | "Find all requirements ending with 'Request'" |
| Links | "Find all requirements that aren't linked to any test cases" |
| Dates and people | "Find all test cases executed by Emerald Koe in the last week" |
| Counts | "Find all test sets containing more than 20 test cases" |
| Run history | "Find all test cases that failed at least once in their last 5 executions" |
| Automation | "Find all automated test cases" |
| Defects | "Find test cases with critical defects" |
| Assignee | "Show test case logs assigned to me" |
| Logs | "Show all logs executed by robot 'Robot_ABC123'" |
| Healing, live streaming | "Show the executions where auto-healing happened" |

Search returns only requirements, test cases, test sets, test executions, and test case logs. For the defects, steps, or assertions themselves, use their own commands. It covers one project, so never name another project in the question.

## Fill in what is missing

Search does not see the chat, and it refuses a question that names no record type.

| User says | Send |
|---|---|
| "show me test cases that failed last week" | The same text |
| "what failed last week?" | "what test cases failed last week?" |
| "which of those have no tests?", after listing the Release 1.0 requirements | "which requirements labelled Release 1.0 have no test cases?" |

## Run it

- Use a shell time limit of at least 200 s (Claude Code Bash `timeout: 200000`).
- Rows come 20 at a time. Pass `--limit 100` (the maximum) when the user wants all of them.
- For more rows, use the block's `QueryId`. This is free:

  ```bash
  uip tm search --project-key <PROJECT_KEY> --query-id <QUERY_ID> --offset <ROWS_READ> --limit 100 --output json
  ```

## Answer

- `Data` has one block per record type. Give its `Total`, not the number of rows you read.
- Name records by key, never by GUID. Give executions and logs by name.
- Show the matching records. For a long list, show the first ones and offer the rest.
- `Status: Completed` with `Total: 0` means no matches. Do not reword the question and search again.
- "Failed test cases" usually means that their latest run failed. Say so if the user may expect every failure.
- "Never executed" leaves out test cases whose only run is still pending. Say so if it matters.
- Before you change or delete anything found by search, show the full list and follow Rule 5.

## If search fails

Do not repeat the search. Use the list commands:

| Records | Command |
|---|---|
| Requirements | `uip tm requirements list` |
| Test cases | `uip tm testcases list` |
| Test sets | `uip tm testsets list` |
| Test executions | `uip tm executions list` |
| Results | `uip tm testcaselog list --results <RESULT> --sort-by 'executionEnd desc'`. Leave out `--results` when the user names no result |

- A block with `Status: Failed` was not searched. The other blocks are still valid.
- For `not_supported`, `permission_denied`, or `HTTP 400`, also tell the user search's `Message` in one line.
- For results in a period, read pages until `ExecutionEnd` is older than the period. Do not use `executions list` for this: it leaves out runs started with `testcases run`.
- The result list shows every run. When the user asks what is failing now, keep only the test cases whose newest result is still `Failed`: `uip tm testcaselog latest --project-key <PROJECT_KEY> --test-case-ids <TEST_CASE_ID...>`, at most 100 ids per call. When they ask what failed in a period, keep every failure in it.
- A wrong project (`not_found`), an expired login, or a wrong flag is not a search failure: Rules 1 and 10 apply.
- If the list commands cannot answer the question, say so.
