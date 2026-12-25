# Search guide — answer a question with `uip tm search`

`uip tm search` sends one plain-language question about one project to Test Manager's Autopilot Search. It covers requirements, test cases, test sets, executions, and test case logs. A new question takes about 20 s and spends one AI Search unit, so ask once and reuse the answer.

## Search or list

| The request | Use |
|---|---|
| Describes records by topic, outcome, time or a mix ("checkout tests that failed last week", "requirements about refunds with no test cases") | `uip tm search` |
| Gives a key, id, name, name prefix, or label | `list`/`get` with that filter (Rule 8) |
| Is about a named test set or execution (results, stats, triage, flakiness) | The list and log commands scoped to it |
| Needs defects, test steps, assertions, or custom field definitions | Their own commands; search does not return them |
| Is a lookup you need for your own next step, such as key to id | `list`/`get` |

## Ask

1. Ask one question that keeps every condition the user gave, in their words. Name the record type they want ("test cases", "executions"). Do not split it into several searches.

   ```bash
   uip tm search --project-key <PROJECT_KEY> --query "<QUESTION>" --limit 20 --output json
   ```

   Pass `--limit 100` (the maximum) when the user wants every match. Use a shell time limit of at least 200 s (Claude Code Bash `timeout: 200000`).
2. Read `Data`: one block per record type, with `EntityType`, `Status`, `QueryId`, `Total`, `Returned`, `Items`. Answer from the blocks the user asked about and give `Total`, not the row count.
3. Check the rows against the question. A misread question still returns a normal answer. When a row contradicts a condition (wrong `Result`, a date outside the range), discard that answer and use the list commands. Some rows cannot show a condition: `testCases` rows carry no result and no run date. Then compare them once with one page of the matching list command (for results, the `testcaselog list` call below). If the two disagree, discard the search answer. If no list command can check it, tell the user which condition you could not verify.
4. When `Total` is higher than `Returned` and the user wants the rest, read on by id. This is free; asking again in other words is not:

   ```bash
   uip tm search --project-key <PROJECT_KEY> --query-id <QUERY_ID> --offset <ROWS_READ> --limit 100 --output json
   ```

5. `Status: Completed` with `Total: 0` means no matches. Check it once with a list command when one has a matching filter (table below), then report what you found. Do not rephrase and search again.
6. Never change or delete records straight from a search answer. Read every row, show the user the list, and follow Rule 5.

## Fall back to the list commands

Search is optional, so its failure does not stop the task (Rule 10 (i)). Never repeat or rephrase a failed search. Use the list commands at once when:

| Search returned | Also tell the user |
|---|---|
| `unknown command 'search'`: this `uip` is older than the command | Nothing |
| `Status: Failed` on a block, also named in `Warning`. Other blocks are still valid | Nothing, if the list commands answer it |
| `server_error`, `timeout`, or `network_error` | Nothing, if the list commands answer it |
| `not_supported`, `permission_denied`, or an `HTTP 400` | Search's `Message` in one line: the feature or AI policy is off, access is missing, units ran out, or the question was refused |

A wrong project (`not_found`), an expired login, or a wrong flag is not a search failure: Rules 1 and 10 apply.

| Records | Command | Filters |
|---|---|---|
| Test cases | `uip tm testcases list` | `--filter`, `--labels`, `--automated` |
| Failed or passed results, also for a period | `uip tm testcaselog list` | `--results`, `--labels`, `--search` (start of the test case name or key), `--sort-by` |
| Runs of a test set | `uip tm executions list` | `--filter`, `--status`, `--execution-finished-interval` |
| Requirements | `uip tm requirements list` | `--filter`, `--labels`, `--test-case-id`, `--changed-since` |
| Test sets | `uip tm testsets list` | `--filter`, `--labels`, `--folder-key` |

`testcaselog list` has no date filter, so for a period sort by end date, read pages, and stop at the first row whose `ExecutionEnd` is older than the period:

```bash
uip tm testcaselog list --project-key <PROJECT_KEY> --results Failed --sort-by 'executionEnd desc' --limit 100 --offset 0 --output json
```

Do not collect results through `executions list`: it leaves out runs started with `testcases run`, so their failures would look absent.

If no filter fits the question, say what the list commands can answer and what they cannot. Do not download the whole project to filter it yourself (Rule 8).
