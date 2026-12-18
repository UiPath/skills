# Read an apply plan

**Short version:** `apply` (and stages 2 and 5 of `build`) first prints a plan, one line per difference between the solution file and the folder. Then it runs one `uip solution` command per line and prints each as `ok` or failed. Read the plan before you trust the run: the plan says what changed, and the exit code only says whether the commands ran.

Every output on this page is real: `solution-sdk` at the head of its preview branch against `@uipath/cli` 1.207.0, offline. Ids and folder names are replaced with placeholders. The refresh lines are the SDK README's own example, because a refresh needs a login.

## The symbols

| Line starts with | Means | Command it runs |
|---|---|---|
| `+ solution` | No `.uipx` yet: create it | `uip solution init <Name>`, from the parent folder |
| `+ project` | Register a member (and first run its type's `init` when the folder holds no project) | `[<type> init]`, `uip solution projects add` |
| `- project` | The last `apply` declared it and the file no longer does: unregister it | `uip solution projects remove` |
| `+ resource` | Add a declared local resource | `resources add --source local`, then `resources edit` for any stated field |
| `~ resource` | A stated field differs from the file | `resources edit <key> --patch` with only those fields |
| `- resource` | Declared before, now absent | `resources remove <key>` |
| `?` | In the folder, not in the file, and no `apply` ever declared it | Nothing. `--prune` removes it |
| `= project` | A registered foreign project (RPA, agent, coded app, …): its own tool manages it, not the file | Nothing, ever: no flag removes it |
| `remote` | A declared `remote.*` row | `resources add --source remote`, on every run |
| `✗ [CODE]` | A refusal: a difference `apply` will not fix safely | Nothing at all: the whole plan stops |

`Unchanged` means no step ran, refresh added nothing and every remote import answered `Unchanged`.

## Example: a new solution from one file

The folder held only `Billing.solution.ts`, with two new members and two resources:

```
$ solution-sdk apply Billing.solution.ts --no-refresh
+ solution  Billing              (solution init, from the parent folder)
+ project   Intake               (init Flow, register: write package + process resources)
+ project   Claims               (init Case, decompile to source [interim until case init --sdk-source], register: write package + process resources)
+ resource  Queue/IncomingOrders (new, local: resources add, then edit maxNumberOfRetries 3)
+ resource  Asset/ApiBaseUrl     (new, local: resources add)
  ok  uip solution init Billing
  ok  uip maestro flow init Intake --skip-solution-registration --sdk-source
  ok  uip solution projects add ./Intake Billing.uipx
  ok  uip maestro case init Claims --skip-solution-registration
  ok  uip maestro case decompile caseplan.case -o .flow-sdk/Claims.case.ts --no-pipeline
  ok  uip solution projects add ./Claims Billing.uipx
  ok  uip solution resources add --source local --kind Queue --name IncomingOrders
  ok  uip solution resources edit <QUEUE_KEY> --patch {"maxNumberOfRetries":3}
  ok  uip solution resources add --source local --kind Asset --name ApiBaseUrl --type Text
  next: [SOLUTION_ID_UNRECORDED] Billing.uipx: Billing.uipx states SolutionId <SOLUTION_ID>, and the solution file does not record it; write: solution('Billing', { id: '<SOLUTION_ID>' })
  next: [SOLUTION_PROJECT_ID_UNRECORDED] Intake: Billing.uipx registers Intake with Id <INTAKE_ID>, and the solution file does not record it; write: project('./Intake', { type: 'Flow', id: '<INTAKE_ID>' })
  next: [SOLUTION_PROJECT_ID_UNRECORDED] Claims: Billing.uipx registers Claims with Id <CLAIMS_ID>, and the solution file does not record it; write: project('./Claims', { type: 'Case', id: '<CLAIMS_ID>' })
apply: Billing: 9 command(s) applied
```

What to do with it:

1. Copy each `write:` line into the file: `solution('Billing', { id: '00771383-…' })` and the two `project(…)` lines. `check` fails with `SOLUTION_ID_UNRECORDED` until you do.
2. The Case member got a source from `case decompile`, because `case init` writes none. Write the case in `Claims/.flow-sdk/Claims.case.ts` and the flow in `Intake/.flow-sdk/Intake.flow.ts`.
3. Commit `.solution-sdk/last-applied.json`, which this run wrote.

A second `apply` with nothing changed prints `Unchanged` and runs no command.

## Example: changing resources

The file then changed `IncomingOrders`, added a bucket and dropped the asset. Someone had also added a queue `Scratch` by hand with `uip solution resources add`:

```
$ solution-sdk apply Billing.solution.ts --dry-run --no-refresh
~ resource  Queue/IncomingOrders (description (none) -> "Orders from the web shop", maxNumberOfRetries 3 -> 5)
+ resource  Bucket/Invoices      (new, local: resources add)
- resource  Asset/ApiBaseUrl     (declared before, now absent: resources remove)
? resource  Queue/Scratch        (not declared, and no member binds it; deploy still provisions it; --prune removes it)
apply: Billing: 3 change(s) planned; dry run, nothing ran
```

- `~` lists only the fields the file states. Fields it does not state are never touched.
- `-` happens because the last-applied record says `ApiBaseUrl` was declared. With no record (a first `apply`, or a folder just adopted with `decompile`), nothing is "declared before", so nothing is removed without `--prune`.
- `?` is left alone. Deploy still provisions it. Remove it only when the user wants it gone: add it to the file to keep it, or `apply --prune` to delete it.

## Example: `?` and `remote` lines that are held

`Reporter` is a Flow someone registered with `uip solution projects add` and has not compiled yet:

```
? project   Reporter             (registered, not in the solution file, never declared by apply: left alone; --prune unregisters it)
? resource  Queue/Scratch        (not declared; a member's bindings could not be read, so one may bind it: left alone, even with --prune)
note: the bindings of Reporter could not be read (not compiled yet, or a project type apply has no bindings reader for), so apply cannot tell whether a member binds an undeclared resource: it removes none of them, even with --prune; compile the members and apply again
```

Without a last-applied record for this solution (none yet, a deleted one, or one written under another solution name), `apply` cannot know what an earlier `apply` declared, so the line reads `? project   Reporter             (registered, not in the solution file, and no last-applied record says apply declared it: left alone; --prune unregisters it)`. With `--prune` it reads `- project   Reporter             (not in the solution file, no last-applied record for this solution, --prune: unregister, delete its package + process resources)`.

A line that ends `left alone, even with --prune` is held: `apply` cannot prove nothing binds it. Reasons: a member's bindings cannot be read (not compiled yet), a foreign project is registered (next example), or the kind is not one `apply` checks (only queue, asset, bucket, process and package are pruned).

```
  remote    Queue/Dup            (in FolderA; in the folder as Dup_1: resources add --source remote, every run, Unchanged when the solution holds it; needs a login)
No file change planned; refresh and remote imports run every apply
```

A `remote` line is not a change. It is the import `apply` re-runs every time. "in the folder as `<Name>_1`" means the second same-name import got a suffix.

## Example: a foreign project is registered

`SdkPoc1207Sol/` holds a Flow `Intake` and an RPA process `Rp`, both registered. The file lists only `Intake`, as it must ([Foreign members](sdk-route.md#foreign-members)). A local queue no member's bindings name sits in the folder:

```
$ solution-sdk apply SdkPoc1207Sol.solution.ts --no-refresh --dry-run
? resource  Queue/SdkPoc1207Local (not declared; a project the solution file does not manage may use it: left alone, even with --prune; uip solution resources remove <QUEUE_KEY> removes it)
= project   Rp                   (RPA; not managed by the solution file)
Unchanged
note: Rp (RPA) is a project the solution file does not manage, and apply does not read its bindings, so it cannot tell which undeclared resources it uses: it removes none of them, even with --prune. Remove one you know is unused with uip solution resources remove <key>
apply: SdkPoc1207Sol: Unchanged; dry run, nothing ran
```

- `= project` is information. `Rp` stays registered with `--prune`, and also when an older `last-applied.json` names it.
- The queue is held because `Rp` may bind it. Remove it by hand only when the user knows `Rp` does not use it. With `Rp` unregistered, the same `--prune` would remove it.
- Adding `project('./Rp')` to the file does not bring `Rp` under the file: `check` and `apply` refuse it with `SOLUTION_MEMBER_FOREIGN`.

## Example: the folder changed outside the SDK

After every `apply` that ran, `.solution-sdk/last-applied.json` also keeps `observed`: the Flow, Case and BPMN members the `.uipx` registered, the on-disk value of each field the file states for each declared resource, and the `remote.*` imports the folder held. Never an id, a key or a secret. When the folder moved since (a Studio Web edit pulled back, or another tool) and the file still describes the old state, `apply` refuses instead of undoing the edit without a word:

```
$ solution-sdk apply Inv2.solution.ts --no-refresh
  ✗ [SOLUTION_CHANGED_OUTSIDE_SDK] Inv2.uipx: the folder changed outside solution-sdk since the last apply (a Studio Web edit pulled back, or another tool), and Inv2.solution.ts still describes the old state: resource Queue/InvoiceQueue: maxNumberOfRetries 3 -> 5. apply would undo it (~ resource Queue/InvoiceQueue). Reconcile first: …
apply: Inv2: 1 refusal(s); nothing ran
```

- **To keep the outside edit** (the usual case), make the file match: `solution-sdk decompile . -o -` prints the file the folder states now. Merge what you keep, here `maxNumberOfRetries: 5`, or edit the file by hand. A file that matches the folder passes with no flag. In a mixed solution, the `decompile -o -` output leaves out every resource no Flow, Case or BPMN member makes, so a merge drops those declarations: keep each one the file should manage.
- **To keep the file and undo the edit**, only when the user asks for that: `apply --accept-outside-changes` (also on `check` and `build`). The plan then shows the undo, `~ resource  Queue/InvoiceQueue   (maxNumberOfRetries 5 -> 3)`.
- **Not a change:** what `apply` and its refresh did themselves, a field the file does not state, a Flow, Case or BPMN project registered outside the SDK (a `?` row; it counts only with `--prune`), and anything about a foreign project.
- **A `rawResource` is recorded but never refused**, since `apply` never writes its file. A raw field changed outside is named in the plan's note with its old and new value, and a raw file removed outside makes `SOLUTION_RAW_RESOURCE_MISSING` say so.

## Example: refresh lines (logged in)

Without `--no-refresh`, `apply` runs `uip solution resources refresh` after the project steps and prints what it created or imported:

```
refresh: Created 1, Imported 1, Skipped 0, Pruned 0
+ resource  Queue/Escalatoins    (new, local)
+ resource  Queue/Invoices       (imported by refresh from Finance)
```

- `(new, local)` for a binding means the cloud had no such resource, so deploy will create one. That is right for a new queue and wrong for a typo: `Escalatoins` above is a misspelled binding in a member. Fix the member and build again.
- An ambiguous binding prints `(new, local: refresh found no single queue "X" in folder Z, so deploy creates one; check the name and folder)`. Refresh itself reports success there (UiPath/cli#6874).
- `apply` exits 1 when refresh fails or warns, or when a member's binding row did not end as a resource file. Refresh's own `Success` is not trusted.

## Example: refusals

A refusal stops the whole plan before any command runs, and `apply` exits 1:

```
$ solution-sdk apply Fresh.solution.ts --dry-run --no-refresh
+ solution  Fresh                (solution init, from the parent folder)
  ✗ [SOLUTION_SCAFFOLD_NOT_EMPTY] Notes: Notes/ holds no project.uiproj or project.json, and holds readme.txt; Flow init refuses a folder that is not empty, and apply never passes --force, which would overwrite what is there: move them aside, apply (it scaffolds and registers Notes), then move them back
apply: Fresh: 1 refusal(s); nothing ran
```

```
$ solution-sdk apply Inv2b.solution.ts --dry-run --no-refresh
+ solution  Inv2b                NEW SolutionId: Studio Web will see a different solution (--new-identity)
+ project   Intake               (register: write package + process resources) NEW Id: Studio Web will see a different project (--new-identity)
+ project   Claims               (register: write package + process resources) NEW Id: Studio Web will see a different project (--new-identity)
+ resource  Queue/InvoiceQueue   (new, local: resources add, then edit maxNumberOfRetries 3)
+ resource  Asset/ApiKey         (new, local: resources add)
  ✗ [SOLUTION_NEW_IDENTITY] Inv2b.uipx: the folder has no Inv2b.uipx, and the solution file states ids (the solution, Intake, Claims); solution init and projects add would mint new ones, which Studio Web treats as a different solution: run apply where the .uipx is, or pass --new-identity to accept new ids
apply: Inv2b: 1 refusal(s); nothing ran
```

Each refusal message says the way out. The full list is in [Check codes](check-codes.md#codes-apply-refuses-with). Never pass `--new-identity` unless the user wants a new Studio Web solution: history, runs and links stay with the old ids.

## Exit codes

`apply` exits 1 when any command fails or warns, when a stated field did not land after `resources edit` (the CLI can report `Success` for a property it dropped, UiPath/cli#6714), or on any refusal. It does not retry. Fix the cause and run it again: it is idempotent.
