# Report Issues: Where Each One Lives

For Path A of [SKILL.md](../SKILL.md): what each issue code of `conversion-report.json` looks like
in the generated code, what to do about it, and where to find what a refused expression refers to.

## Where each issue lives

| issue code | what you will find | what to do |
|---|---|---|
| `expression-no-rule`, `expression-unbound` (property) | In `src/pages/<Page>.tsx` the prop reads `notConvertedValue("<VB>")` or `notConvertedFlag("<VB>", <default>)`; `where` and `location` name page, control and prop. | Replace the marker with TypeScript computing the VB's value. Read state through the accessors already imported in that page. |
| `expression-no-rule` (source binding, column, page, tab) | `src/pages/<Page>.bindings.ts` has a `TODO` block returning empty rows or `undefined`. | Implement the binding with the helpers in `src/lib/data.ts` and `src/lib/compat.ts`. |
| `rule-unimplemented`, `rule-expression-unconverted` | In `<Page>.bindings.ts`, the handler `<control>_<event>` holds a `// TODO` or a `notConvertedInput("<VB>")`. | Implement the statement the rule describes (`method` names the Apps rule kind, e.g. `vb-set-value`). |
| `rule-bad-target` | Same handler; the assignment target was not understood. | Write the assignment the VB intends. |
| `event-undeliverable` | The handler exists but the component never calls it. | Wire the prop the message names, in `src/components/ui/`. |
| `property-unmapped` | An authored property reached no component prop. | Add the prop to the component and pass it from the page — unless Apps' own control ignores that property too, in which case log it and change nothing. |
| `style-unmapped` | An authored style produced no CSS. | Add the rule to the control's class in `src/pages/<Page>.module.css`. |
| `control-unsupported` | An inert placeholder. | Implement it only if the message gives enough to go on; otherwise leave it and say why. |
| `custom-html-verbatim` (by-design) | A Custom HTML control whose HTML/CSS/JS runs as authored: the files named in the message under `src/custom-html/<Page>/`, passed as `code={…}` in `<Page>.tsx`. | It already works. Rewrite it as React only where [custom-html-guide.md](custom-html-guide.md) says it pays off. |
| `custom-html-document-missing` | The same control, with one of its documents empty because the export does not carry it. | Ask the developer for the document's content from Apps Studio (the control's Code editor); never write one from guesswork. |
| `emit-inconsistent` | Described in the message. | Fix as described. |
| `workflow-activity-unconverted` | In `src/workflows.ts`, inside the function `handler` (the workflow `where` became), the statement whose thrown text ends with `(activity <location>)` is `throw new Error("<activity> was not converted …")`. | If `blame` is `converter`, implement what the activity does, from `message`, the original XAML and the activity's own reference page (see [What an activity does](generated-project-guide.md#what-an-activity-does)); `remedy` says the rewrite that works today when there is one. If `blame` is `by-design` or `source-app`, leave the marker and say why: `remedy` tells the designer what to change in Studio Web (a Storage Bucket for a file, a process the app starts for a robot step, the expression to fix) — except an `InvokeCode`, which you port by hand (see [invoke-code-guide.md](invoke-code-guide.md)). |
| `workflow-activity-degraded` | In `src/workflows.ts`, a Log Message or WriteLine whose text did not convert: the statement logs `notConvertedValue("<VB>")` in place of the text, and the handler runs on. | Replace the marker with TypeScript computing the message the VB builds. `causedBy` names the property, and the expression's own issue at the same location says why it refused. |
| `runtime-*` | The app was driven beside the low-code app: `step` is what was done, `expected` what Apps showed or sent, `actual` what this app did. | Make the code produce `expected`. For `runtime-request-differs` compare the bodies field by field. For `runtime-text-differs` find the binding behind the control. For `runtime-request-missing`/`-extra` look at the control's source hook and its handler. |

## Resolving what an unconverted expression REFERS to

Rewriting a refused expression needs more than its VB text: what an identifier in it
denotes, and what that thing holds. Most of it is already in the project directory.

| you need to know | read |
|---|---|
| an entity's fields and what each holds | `src/types/entities.ts` — the doc comment on each interface lists every field with its declared type (`Guid`, `Decimal`, `DateTimeOffset`, `file attachment`, `list of number`, or a related entity). The shape is open, so the compiler will not tell you; this table will. |
| which entity a control's rows came from | the control's `entity` prop in `src/pages/<Page>.tsx`, and `src/lib/entity-ids.ts` |
| a process's real key, a bucket's real name, the folder any resource was authored in | `src/lib/resource-folders.ts` |
| what a media name resolves to | `src/lib/app-media.ts` |
| a control's authored literal defaults | `src/store/defaults.ts`, keyed `<Page>/<Control>` |
| a control's id in the original app | `src/components/ui/provenance.ts` |
| an action app's arguments and outcomes | `src/lib/action-schema.ts` |
| the VB that failed, and where it sat | the issue's `vb`, `where` and `location`; `expressionRows` for expressions that converted with a measured approximation |

<!--skill-flavor:source-export:start-->
**The `.uiapp` is NOT in the project directory.** The report's `generatedFrom` names the
file; ask the developer for it when the tables above are not enough — a rule's nesting, a
property you cannot find, or an expression whose identifiers resolve to nothing you can
see.
<!--skill-flavor:source-export:end-->

A `.uiapp` is JSON, and the parts worth knowing are:

- `models[]` — one per page (`type: "form"`) and one container per Data Service
  connection (`type: "entity"`). A page carries `controls`, keyed by control id, each with
  `name`, `component`, `config`, `properties` and `ruleInstances`.
- `models[].instances[]` on an entity container — the entities themselves, each with typed
  `fields[]`. This is where `src/types/entities.ts` gets its table, so you rarely need it.
- `models[].expressions` — the VB. Every scope holds
  `expressions: { "<expressionId>": { "expression": "<VB text>" } }`.
- A bound property is `properties.<name> = { valueType: "vb-expression", value: {
  expressionId } }`. Follow the id into the expression map to read what was authored.

<!--skill-flavor:solution-source:start-->
**For a Solution app the specification is the XAML.** The `.uis` is a zip; ask the developer
for it when the handler and the report are not enough.
<!--skill-flavor:solution-source:end-->

Inside it, `<App>/WorkflowFiles/*.xaml`
are the workflows, one per event, named like the handlers. An activity's properties are the
attributes on its element — `Top="1000" Skip="[SkipIndex]"` on a `QueryEntityRecords`, the
`Message` on a `ShowAppsToast` — and `[…]` marks a VB expression where a bare value is a
literal. A `Switch` on the request's action is one case per branch of the handler; `Req` is
the parsed JSON the Custom HTML control sent. The `x:Members` In arguments the report lists as
by-design are set by the handler itself. `.app/models/*.json` holds the pages exactly as a
`.uiapp` does; `.entities/EntitiesStore.json` the entities; the Solution's `bindings` and
`resources/` the assets, queues and buckets it declares. What each activity's properties MEAN
— defaults, ranges, which output is which — is in the `uipath-rpa` skill's activity pages, not
in the XAML; see [What an activity does](generated-project-guide.md#what-an-activity-does).

**An expression id with no text is a slot the designer never filled in.** Apps writes an
id for every bindable property whether or not anything was authored there, so the presence
of an id proves nothing — only text does. That distinction is load-bearing and easy to get
backwards: an image control with no `url` text renders nothing in Apps, while one whose
`url` was authored but evaluates to nothing renders its "unable to render" placeholder.
Where the emitted code omits a prop entirely, the slot was blank; where it passes one that
happens to be undefined at run time, it was authored.
