# Traces (`uip traces`)

> Retrieve LLM execution traces (spans) for agentic automation jobs.

## When to use this

Use `uip traces` to debug Agent-type processes with LLM calls and inspect tool calls, LLM interactions, agent decisions, or observability data beyond `uip or jobs logs`.

## One command, keyed by job or by trace

```bash
uip traces spans get --job-key <job-key> --output json
```

## Command: `uip traces spans get`

Run `uip traces spans get --job-key <job-key> --output json` with a job key, or run `uip traces spans get <trace-id> --output json` with a trace ID. `<trace-id>` is optional with `--job-key` and must be a 32-char hex or GUID.

| Option | Description |
|--------|-------------|
| `[trace-id]` | Trace ID (32-char hex or GUID format) |
| `--job-key <guid>` | Orchestrator job key; alternative to trace-id |
| `--folder-path <path>` | Folder path for context |
| `--folder-key <guid>` | Folder key for context |
| `--profile <name>` | Named login profile. For another tenant, run `uip login tenant set <tenant>` first (`--tenant` is deprecated) |

`uip or jobs traces <job-key>` is removed. It still parses, prints a pointer here, and exits non-zero; replace it in scripts.

## Related

- [Run Jobs](../orchestrator/run-jobs.md) — the job lifecycle these traces come from
- [Trace Feedback](feedback.md) — annotate spans with sentiment; includes span selection guidance for nested jobs
- [Trace Decisions](decisions.md) — write and query decisions recorded against a trace
- `uip traces spans get --help` for full option details
