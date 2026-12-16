# Retired `uip` CLI Verbs

Verbs the CLI used to ship but has since renamed or removed. Drives the **Medium**-severity hint in `/lint-task`'s CLI-verb axis: when a task's `command_pattern` only matches a verb in this table, the linter suggests the canonical replacement.

The catalog at `assets/uip-catalog-snapshot.json` is the source of truth for which verbs **currently exist**. This file is the source of truth for which verbs **used to exist** and where they moved.

| Retired                | Canonical            | Retired at |
|------------------------|----------------------|------------|
| `flow`                 | `maestro flow`       | uip 1.2.0  |
| `solution new`         | `solution init`      | uip 1.2.0  |
| `solution resource`    | `solution resources` | uip 1.196.0|
| `solution project`     | `solution projects`  | uip 1.199.0|
| `is resources execute` | `is resources run`   | uip 1.1.0  |
| `resource`             | `or`                 | uip 1.196.0|
| `functions`            | `function`           | uip 1.200.0 (plural still accepted as an alias; the uipath-feedback `functions-alias` task uses it on purpose, so its Medium finding is expected)|
| `sc`                   | `aops`               | uip 1.201.0|
| `cicd`                 | `aops`               | uip 1.201.0|
| `or eval`              | `eval`               | uip 1.202.0|
| `maestro bpmn debug-instance` | `maestro bpmn debug-instances?` | uip 1.206.0 (singular kept as alias; skill teaches singular — accept both)|


## When to add an entry

Add a row when the CLI renames or removes a verb that was previously documented in this repo (skill examples or task YAMLs). Drop the row once `grep -r '<retired verb>' tests/ skills/` returns nothing — the registry is for verbs still referenced somewhere in the repo. When the canonical verb only appends to the retired one (`debug-instance` → `debug-instances`), grep so the plural and hyphenated ids don't count: `grep -rE 'debug-instance($|[^s-])' tests/ skills/`.

## How it's used

`scripts/check-cli-verbs.py` parses this table at runtime. The first two pipe-delimited columns are read as `retired` and `canonical`. The third column is informational only.
