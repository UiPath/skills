# Test environments and variations (`uip tm test-environments`, `uip tm testsets environment`)

A test environment is a named **parameter schema** scoped to a project. A
**variation** supplies a set of values for that schema. You bind one environment
to a test set, enable the variations you want, and run the set once per enabled
variation. The surface splits in two: `uip tm test-environments` defines
environments and their variations; `uip tm testsets environment` binds an
environment to a test set and runs it. Run each verb with `--help` for its
flags. Everything is project-scoped and takes `--output json` (Critical Rule 2).
This guide covers only what `--help` cannot and what instinct gets wrong.

## Everything is id-only, not key-addressable

Test environments, variations, and test sets here are addressed by **GUID**, not
by an object key. There is no `--test-environment-key` or `--variation-key`.
Discover ids with the `list` reads first:

- `uip tm test-environments list --project-key <PROJECT_KEY>` → environment ids.
- `uip tm test-environments variations list --test-environment-id <UUID>` →
  variation ids.
- `uip tm testsets environment variations list --test-set-id <UUID>` → the
  variation ids bound to a test set, each with `IsEnabled`.

Do not hand-assemble a call from a stored id you did not read back; list first,
then act on the id the list prints.

## A schema field has a name and a type

Each field is `"<name>[:<type>]"`. `<type>` is `Text` or `OrchestratorAsset`
and defaults to `Text` when you omit it. `OrchestratorAsset` means the field's
value names an Orchestrator asset, not a literal string. Give the schema one of
two ways on `create` and `update`:

- Repeatable `--field "<name>:<type>"` for a small schema typed inline.
- `--schema-file <path>` for a larger schema. The file is a JSON array of
  `{"name","type"}` objects. An empty array is refused.

`--schema-file` suits a large schema because the file is easy to version and
review. `--field` suits a small schema because the name and type sit together on
the command line and are easy to read. The name-field form and the schema file
are two ways to write the same thing.

### A UTF-8 BOM in the schema file is tolerated

PowerShell `Set-Content -Encoding utf8` writes a UTF-8 byte-order mark (BOM) at
the start of the file. The CLI strips a leading BOM before it parses the JSON,
so a file written that way loads. You do not need to re-encode the file.

## `update` replaces the schema, it does not patch it

`update --test-environment-id <UUID>` changes `--name` and replaces the whole
schema when you pass `--field`/`--schema-file`. Anything you omit from the new
schema is gone. Read the current schema with `test-environments get` first, then
pass back every field you want to keep.

## A variation's parameters, and how to clear one

A variation supplies values as repeatable `--parameter "<name>=<value>"`, one
per schema field. `create` can seed the **first** variation in the same call
with `--variation-name <name>` and `--parameter`, so you do not need a second
command for a single-variation environment. To clear a field's value to null,
pass `"<name>="` with an empty value. An omitted field keeps its stored value on
`variations update`.

## Binding to a test set — one environment at a time

`testsets environment set --test-set-id <UUID> --source-environment-id <UUID>`
binds one environment to a test set. A test set holds one environment binding;
`set` replaces whatever was bound. `environment delete --test-set-id <UUID>`
clears the binding. `environment get --test-set-id <UUID>` reads the bound
environment.

## Only enabled variations run

`environment variations list --test-set-id <UUID>` lists the set's variations
with `IsEnabled`. Add `--enabled-only` to list just the enabled ids.
`environment variations set-enabled --test-set-id <UUID> --variation-id <UUID>
--enabled <true|false>` toggles one variation. A disabled variation is skipped
when the set runs.

## `execute` starts a run; `execute-pending` creates not-yet-started runs

- `environment execute --test-set-id <UUID> --variation-ids <UUID...>
  --execution-type <Automated|Manual>` starts a run across the listed
  variations. `--execution-type` defaults to a sensible value when omitted; set
  `Automated` for an unattended robot run and `Manual` for a manual run.
- `environment execute-pending --test-set-id <UUID> --variation-ids <UUID...>
  [--name ... --description ...]` creates pending executions that are not yet
  started. Use this to queue runs for a later start.

Both take the variation ids you want to run, not the whole set. Read the ids
with `environment variations list --enabled-only` first.

## The feature flag and the 403

The surface needs the `TestEnvironmentsEnabled` feature on the tenant. A `403`
or `permission_denied` means the feature is off, not that your token is wrong.
Report it and stop (Rule 10); do not retry. These endpoints accept the normal
authenticated session; no scope beyond `TestEnvironmentsEnabled` is needed.

## What this does not tell you

What a run produces. `execute` starts the run; read its result with
`uip tm executions list` and the execution-lifecycle verbs.
