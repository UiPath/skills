# Form trigger

*Exact signatures, fields, and defaults: `formTrigger()`.*

A person starts the flow by submitting a form (`core.trigger.form`). The
submitted values ARE the flow's inputs — read them exactly like any other
input (`input('name')` / `$vars.start.output.name`).

Signature: `.trigger(formTrigger())` — the factory takes no arguments.

```ts
export default flow('expense-request')
  .input({
    invoiceAmount: types.number,
    reason: types.string,
    urgent: { type: types.boolean, default: false },
  })
  .trigger(formTrigger())
  .step('assess', script({ code: 'return $vars.start.output.invoiceAmount > 500;' }))
  .return({})
  .build();
```

## At a glance

A person starts the flow by submitting a form (`core.trigger.form`); the
submitted values ARE the flow's inputs.

```ts
export default flow('expense')
  .input({ amount: types.number, reason: types.string })
  .trigger(formTrigger())
  .step('log', script({ code: 'return $vars.start.output.amount;' }))
  .build();
```

Locally `--input` supplies the values; no rung renders a form.

## The derived schema

The form's fields are derived from `.input()` at compile time, the same rule
the designer applies to a flow's arguments: one field per input, the field id
IS the input's name (so submitted values line up by name), the label is the
name sentence-cased (`invoiceAmount` → "Invoice amount"), the field type
follows the input's type, and a field is **required exactly when its input
declares no default**. There is nothing to author on the trigger itself —
shape the form by shaping the inputs.

`check` warns (`FORM_TRIGGER_NO_INPUTS`) when the flow declares no inputs: the
person would get an empty form with only a submit button.

A `types.file` input becomes an upload field whose value is a reference to the
file, not its content ([author.md](author.md#variable-types)).
The form takes no title, description or accepted file types.

## The form's link

A deployed form trigger has a production link: the page where a person fills
in the form and submits it. When the user asks for it, read it from
Orchestrator:

```bash
uip solution deploy list --personal-workspace --output json
uip solution deploy list --output json
uip or triggers list --type form --folder-key "<FOLDER_KEY>" --output json
uip or triggers get <TRIGGER_KEY> --type form --folder-key "<FOLDER_KEY>" --output json
```

1. Find the deployment: the first entry in `solution deploy list` whose
   `PackageName` matches the solution (the list is newest first). Pass the
   `--feed` or `--personal-workspace` the publish used. When you don't know
   it, check both `--personal-workspace` and the tenant feed (no flag) before
   deciding. Only when no feed lists the solution is it not deployed: say so.
   `<FOLDER_KEY>` is that entry's `FolderKey`, the folder the solution was
   installed into. Its `FolderPath` is the folder above it, which does not
   hold the solution's triggers: never list triggers by `FolderPath`.
2. Hand over the trigger's `Url`. When the folder has more than one form
   trigger, run `triggers get` on each: its `EntryPointPath` starts with
   `content/<FLOW_NAME>.bpmn`, where `<FLOW_NAME>` is the `.flow` file's
   name. `Name` does not tell them apart (`Flow_Form Trigger_<id>`). When the
   user describes the form ("the expense form"), open each candidate `.flow`
   file and match its form fields. If that leaves more than one trigger, or
   none, list each flow with its `Url` and let the user choose. Never pick
   one by guessing.
3. An empty list means the flow is not deployed in that folder, or its
   deployment has not finished: the entry's `OperationStatus` says which.
   - `InProgress`: run `solution deploy list` again, at most three times.
     If it is still running, tell the user so, with the folder, and stop.
   - `Failed` or `FailedRollback`: tell the user the deployment failed.
   - `Successful` and the list is still empty: the deployed version has no
     form trigger. Say so.
4. `Url` is `null` on a standalone Orchestrator, which has no form page to
   link to. Say so.
5. If `uip` rejects `--type form`, it predates form triggers. If
   Orchestrator refuses the form-trigger call while other `uip or` calls on
   that folder work, that Orchestrator does not serve form triggers to `uip`
   yet. In both cases, tell the user to copy the link in Orchestrator: the
   deployed folder → **Triggers** → **Form triggers**, then the trigger's
   copy button (**Copy form URL**).
6. Anyone signed in to the tenant can open the link, but only people whose
   role can start jobs in the trigger's folder can submit the form; others
   get "Folder does not exist or the user does not have access to the
   folder." A personal workspace has no one but its owner. When the user
   wants other people to fill in a form deployed to their personal
   workspace, say so with the link, and offer to deploy the solution to a
   shared folder where those people have such a role.

Never compose the link from parts. Outside steps 3 and 4, never tell the
user the form has no link.

## Evidence boundary

No local rung renders a form — `--input` supplies the values locally, so a
green ladder proves the trigger type, the derived schema, and that the graph
runs. A person actually seeing and submitting the form is platform evidence.
