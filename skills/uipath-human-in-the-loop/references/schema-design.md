# Schema Design Guide

## Step 4b — Schema Design Resilience (QuickForm — Flow and Case)

Apply these checks while designing the schema, before writing it; per Critical Rule 1, do not wait for user confirmation. This covers Flow QuickForm nodes and Case form designs.

The Case SDK cannot author a quick form. Put Case designs in a Coded Action App or the report for the Studio Web designer. Field intent (direction, type, outcomes) carries over, but serialization does not: QuickForm uses `fields[]` and `outcomes[]`; the app's `action-schema.json` uses `input` fields in `inputs.properties`, `output` fields in `outputs.properties`, `inOut` fields in `inOuts.properties`, and each outcome as a `string` property in `outcomes.properties`. For example, an editable `amount` belongs in `"inOuts": { "type": "object", "properties": { "amount": { "type": "number" } } }`. Write the app schema according to the `uipath-coded-apps` skill's `action-schema.json` rules (its *Create a UiPath Coded Action App* reference), not the QuickForm shape.

### Field direction

Choose direction from the human's interaction:

| Signal | Direction |
|---|---|
| "can see", "shown to", "read-only", "displays", "context for reviewer" | `input` |
| "fills in", "enters", "types", "selects", "required decision", "approves" | `output` |
| "can edit", "can correct", "pre-filled but editable", "suggested value the reviewer can adjust" | `inOut` |

`inOut` is pre-populated from an upstream node and editable before submission. The runtime exposes it under `$vars.<nodeId>.output.<fieldId>`, like an output field.

### Field types

Use the fitting JS/JSON type: `string`, `number`, `boolean`, `date`, or `file`; these are the only valid values, and do not use `text`. Case also supports `datetime` (distinct from `date` for full date+time values); see [hitl-casetask-action.md](hitl-casetask-action.md) for the Case-specific type table.

### Vague or incomplete schema descriptions

For requests such as "just add some fields" or "use whatever makes sense":

1. Infer sensible defaults from upstream data and downstream needs: on Flow, use the request and the `.flow.ts` after the flow skill has decompiled it, never the compiled `.flow`; on Case, use the upstream task's `outputs[]` and `root.data.uipath.variables` in `caseplan.case`.
2. Show the proposed schema before writing it: "Here's what I'm proposing — let me know if you want to change anything."
3. If nothing upstream can be bound (Flow with only a trigger, or Case with this as the first task), use output-direction fields only and note: "There are no upstream values to pull data from, so the reviewer will fill in all fields from scratch."

### Empty field labels block validation

Every field in `inputs.schema.fields` must have a non-empty `label`. `flow validate` emits `HITL_QUICK_FORM_FIELD_LABEL_REQUIRED` (error severity) for each empty or whitespace-only `label`; Debug and Publish are blocked until all labels are filled in. Never generate a field with `"label": ""` or omit the `label` key.
