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
uip or triggers list --type form --folder-path "<FOLDER_PATH>" --output json
```

1. Hand over the entry's `Url`. `uip or triggers get <TRIGGER_KEY> --type
   form --folder-path "<FOLDER_PATH>" --output json` returns one entry.
2. `<FOLDER_PATH>` is the folder the solution was deployed to: `FolderPath`
   in the deploy result, or the solution's folder in
   `uip or folders list --output json`.
3. An empty list means the flow is not deployed in that folder yet. A
   deployment can finish after publish returns: check again once it has.
4. `Url` is `null` on a standalone Orchestrator, which has no form page to
   link to. Say so.
5. If `uip` rejects `--type form`, it predates form triggers. Tell the user
   to copy the link in Orchestrator: the deployed folder → **Triggers** →
   **Form triggers** → **Copy form URL**.

Never compose the link from parts, and never tell the user the form has no
link.

## Evidence boundary

No local rung renders a form — `--input` supplies the values locally, so a
green ladder proves the trigger type, the derived schema, and that the graph
runs. A person actually seeing and submitting the form is platform evidence.
