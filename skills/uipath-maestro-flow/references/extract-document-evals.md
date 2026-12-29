# Extract document evals — test documents, predictions, annotations, scores

*Commands: `uip maestro flow eval sets create`, `eval documents`, `eval predictions`, `eval annotations`, `eval runs` and `eval field-metrics`, all on a project folder (`--path`). The Studio Web commands `eval sets download` and `upload` are in [evaluate.md](evaluate.md#annotating-an-extract-document-nodes-test-documents).*

An Extract document node (`uipath.ixp.extract-document-builder`) has one eval set. The eval set holds the node's test documents. Each test document carries the node's latest prediction and, once it is annotated, its annotation: the values that the document should yield. An eval run scores the node against the annotated test documents. This guide covers the eval set of a flow in a local project folder. The node itself is in [extract-document-node.md](extract-document-node.md), and its taxonomy is in [extract-document-taxonomy.md](extract-document-taxonomy.md).

For this work, never search for an IXP project and never call `uip ixp` commands. If `uip maestro flow eval --help --output json` lists no `annotations` or `field-metrics`, the installed CLI is older than these commands. Tell the user to update `uip`, and stop.

## Choose where to work

The node's eval set is one file in the project. The same file exists in the local project folder and in the Studio Web project, and each copy has its own commands. Choose one copy for the task, and say which.

| Question | Local project folder | Studio Web project |
|---|---|---|
| Which commands | `eval documents`, `predictions`, `annotations`, `runs`, `field-metrics` with `--path` | `eval sets download` and `upload` with `--project-id` and `--solution-id` |
| What the commands cover | Adding and removing test documents, predictions, annotations, eval runs and scores | Annotations only |
| How a change reaches Studio Web | The next `eval runs start` or solution upload replaces the whole Studio Web solution with the local project folder | `upload` writes the one eval set file |
| What happens to an annotation that someone changed in Studio Web after the download | The local project folder replaces it, with no warning | `upload` refuses with a conflict and writes nothing |
| What you can read of a test document | The original file, and the OCR words at each predicted value | The original file and its whole digitized text |
| What happens to a test document whose predicted values are all correct | It is stored as annotated | It stays unannotated |

Use the local project folder when you are building or changing the flow in that folder and the task needs test documents, predictions or scores. Use the Studio Web project when the request gives a designer URL and no local project folder, when the task is annotation only, or when other people are editing the project in Studio Web.

When the request gives both a local project folder and a designer URL, and the task needs more than annotation, ask which copy is current. When nobody can answer, use the local project folder, and report that the next eval run replaces the Studio Web copy.

The two copies overwrite each other, and no command warns about it. After an `eval sets upload`, or after anyone annotates in Studio Web, the local project folder is out of date. Ask the user to download the solution again before any local command, because the next `eval runs start` would replace those annotations with the old ones. After a local annotation, the Studio Web copy is out of date until the next `eval runs start` or solution upload.

Close the project in Studio Web before any local command that writes: `documents create` or `delete`, `predictions create`, or `annotations update`. An open designer saves its own copy of the eval set over the change.

## Create the node's eval set

`<project>` is the Flow project folder. `<node-id>` is the Extract document step's id in the `.flow`.

```bash
uip maestro flow eval sets create "<name>" --entry-point <node-id> --path <project> --output json
```

This command writes the eval set and the evaluator that scores the node's fields, and binds both to the node. A node has one eval set. When the node already has one, the command refuses, and that eval set is the one to use. `eval documents list` answers `not_found` with `has no eval set` when the node has none.

## Manage test documents

```bash
uip maestro flow eval documents create --node-id <node-id> --input-file ./invoice.pdf --path <project> --output json
uip maestro flow eval documents list   --node-id <node-id> --path <project> --output json
uip maestro flow eval documents export --node-id <node-id> --name invoice.pdf --output-dir ./exported --path <project> --output json
uip maestro flow eval documents delete --node-id <node-id> --name invoice.pdf --path <project> --output json
```

Add one test document per call. `documents create` refuses a file whose content is already in the eval set. It also refuses a name that another test document already uses, and it compares names ignoring case. When a different document has the same name, propose a name and pass it with `--display-name`, with the same extension. Never rename or change a file to get past the refusal of content that is already in the eval set.

`documents list` returns one row per test document, with `Name`, `AnnotationStatus` (`Annotated` or `AnnotationRequired`), `HasAnnotationDraft` and `PredictionStatus`. Find a test document by its `Name` in these rows. No command searches test documents by their content, so say that when asked.

`documents delete` removes the test document together with its prediction and its annotation. Name what is lost and ask first. When nobody can answer, delete only a test document that this run added.

Choose test documents that cover the layouts the flow will receive, not the first files in a folder, and tell the user which ones you added.

## Make predictions

A prediction is what the node's model extracts from one test document. An annotation starts from it.

```bash
uip maestro flow eval predictions list   --node-id <node-id> --path <project> --output json
uip maestro flow eval predictions create --node-id <node-id> --name invoice.pdf --path <project> --output json
uip maestro flow eval predictions create --node-id <node-id> --path <project> --output json
```

`predictions create` needs `uip login`. It runs the extraction on the tenant for one test document (`--name`) or for every test document, waits, and stores each result in the project. It runs in the personal workspace folder unless `--folder-key` or `--folder-path` names another folder.

Each predicted test document is a model call that the tenant pays for. Before predicting, tell the user how many test documents will run. Ask first when the request did not ask for predictions. Predict by name the test documents that need a prediction, and predict the whole eval set only when every test document needs one.

`predictions list` returns `PredictionStatus` and `Freshness` for each test document:

| `Freshness` | Meaning | Do |
|---|---|---|
| `Current` | The prediction matches the node's fields, instructions and model settings | Use it |
| `Outdated` | The node changed after the prediction | Predict again before reviewing the test document |
| `Unknown` | The prediction cannot be compared with the node | Predict again before reviewing the test document |
| `None` | The document has no prediction | Predict before reviewing the test document |

A row with `PredictionStatus: Error` carries the reason in `Error`, and the test document keeps its earlier prediction. Report the error. Do not predict the same test document again and again.

## Annotate a test document

Annotating a test document stores the values that it should yield. Eval runs score the node against those values, so a wrong annotation makes every later score wrong.

```bash
uip maestro flow eval annotations get --node-id <node-id> --name invoice.pdf --path <project> --output json
```

`Data.Annotation` holds `output`, the values, and `attribution`, where each value is in the document, keyed by JSON pointer into `output`. `Data.Source` says where the values came from:

| `Source` | Meaning |
|---|---|
| `Annotation` | Submitted in Studio Web's annotation editor |
| `ExpectedOutput` | Annotated another way, such as by this command |
| `Prediction` | Not annotated. These are the latest prediction's values |
| `None` | No annotation and no prediction. Predict first |

Review a test document only when `predictions list` shows it `Current`. Annotate only the test documents whose `Source` is `Prediction`. A test document whose `Source` is `Annotation` or `ExpectedOutput` is already annotated, and its values may be ones that the user chose. Never run `annotations update` on it unless the user asks for that change. When you believe that one of its values is wrong, report the test document, the field, the stored value and the value you read, and continue with the other test documents.

Check every field before you store the annotation:

1. Export the test document, and read it.
2. For each value, read its entry in `attribution`. In that entry, `boundingBoxes[].label` holds the OCR words at the place the value was taken from, and `pageNumber` holds the page.
3. Confirm a value when those words are the value and that place is the right field, with the right label, party, row and column.

These rules apply to that check:

- A value written differently from the page is still the same value. Confirm `12 March 2026` for `12.03.2026`, and `5279.34 GBP` for `£5,279.34`.
- When a value is absent and the field's instructions say where it is, look for it in the document before you accept that it is missing.
- Check each value against the business rules that the user stated, such as a total that equals the sum of its lines.

When the document shows that a predicted value is wrong, store the value that the document shows. In your reply, list every value that you stored differently from the prediction, with the test document, the field, the predicted value, the value you stored and where you read it. The user can then change any of them. When the document does not settle which value is right, do not store that test document's annotation, and ask the user.

When every value of a test document is confirmed or corrected, write the file and store it. The file is `Data.Annotation` as `annotations get` returned it, with only the values in `output` changed. Keep every key and the shape.

```bash
uip maestro flow eval annotations update --node-id <node-id> --name invoice.pdf \
  --input-file ./invoice.annotation.json --etag <Data.Etag from annotations get> \
  --path <project> --output json
```

The test document becomes `Annotated`. Store an annotation only after every field is checked. A request to "confirm everything" does not change this rule. Say how many fields you have not checked, and ask.

| Answer | Meaning | Do |
|---|---|---|
| `Data.Warnings` | A box is the stored location of a value on the page. A changed value lost its box, or the file held a new box. The command cannot store a new or moved box | Tell the user the warnings. The values are stored |
| Unsubmitted annotation edits | A person has a draft on the test document in Studio Web | Stop. Never write over it. Tell the user |
| The annotation, or the node's fields, changed after `annotations get` | The etag is old | Run `annotations get` again, check the document against the new values, and apply again only what still differs |
| `invalid_argument` naming a group or field | `output` does not fit the node's fields | Fix the file. Never change the node's taxonomy to fit an annotation |

An eval run scores only `Annotated` test documents. Tell the user how many test documents are annotated and how many are not.

## Start an eval run

Read [Never upload as part of an eval workflow](evaluate.md#never-upload-as-part-of-an-eval-workflow) first. `eval runs start` replaces the Studio Web solution with the local project folder, so ask before the first eval run, and name what it replaces.

An eval run is a model call for every annotated test document. Before an eval run, tell the user how many test documents it scores. Before a series of eval runs, give the total and ask.

```bash
uip maestro flow eval runs start --set "<name>" --path <project> --wait --timeout <seconds> --output json
uip maestro flow eval runs status <eval-set-run-id> --set "<name>" --path <project> --output json
uip maestro flow eval runs list   --set "<name>" --path <project> --output json
```

Always pass `--wait` with a `--timeout` sized to the number of test documents, and tell the user how long you will wait. When the wait ends before the eval run does, the eval run continues. Poll `runs status` with the returned `EvalSetRunId` at a fixed interval, for a limited time. Never start a second eval run to replace one that is still running.

| Answer | Meaning | Do |
|---|---|---|
| `Solution <id> was not found in Studio Web` | The solution was never uploaded. An eval run replaces a solution that is in Studio Web, and does not create one | With the go-ahead for the eval run, upload the solution with `uip solution upload`, then start the eval run again |
| Refused before anything is uploaded, no annotated test document | The eval set has nothing to score | Annotate first |
| `not_supported`, a field is scored by an LLM judge | The CLI cannot run this eval set | Tell the user to start the eval run from Studio Web |
| Refused, the node's schema carries an editor draft | Someone left an invalid edit in Studio Web | Report the draft ([Draft protection](extract-document-taxonomy.md#what-compile-and-merge-do-for-you)) |
| A failed eval run, a timeout, or a test document reported as failed | The scores are incomplete | Report it. Base no decision on that eval run |

An eval run has no name. Keep your own record of each eval run: its `EvalSetRunId`, what changed before it, and how many test documents it scored. `eval runs start` has no option that limits an eval run to some of the annotated test documents. To look at one test document after a change, predict that document and read its values, and do not call the result a score.

The eval run is stored in the tenant of the login. When Studio Web shows no eval runs for the node, compare its tenant with the CLI's tenant.

## Read the scores

```bash
uip maestro flow eval field-metrics get <eval-set-run-id> --set "<name>" --path <project> --output json
```

`Data.FieldMetrics` holds the scores. `Data.Config` holds the settings that the eval run used, including the node's instructions and model settings at that time.

| Key | What it holds |
|---|---|
| `DocsTotal`, `DocsAggregated`, `Partial` | How many test documents the eval run had, how many are in these scores, and whether some are missing |
| `Summary.AvgFieldF1`, `Summary.FieldsBelowThreshold` | The average over fields, and how many fields are under the evaluator's threshold |
| `Groups[].Fields[]` | One row per field, with `FieldId` (group and field name), `Tp` (correct), `Fp` (extra or wrong), `Fn` (missed), `F1`, `Measure.Precision`, `Measure.Recall`, `DocsScored`, `DocsWithErrors` and `ErroredDocs` |
| `Documents[]` | One row per test document, with `Name`, `Status` and `FieldsWithErrors` |

Read scores only from an eval run, never from predictions. When asked for the score, use the latest eval run whose `Config` matches the node as it is now and whose test documents are the ones annotated now. When no eval run matches, say so and offer to start one. With `Partial: true`, report the scores as incomplete.

Report each field's `Tp`, `Fp` and `Fn` beside its `F1`, and name the eval run and the number of test documents behind every number.

## Compare two eval runs

Compare two eval runs yourself, field by field, from two `field-metrics get` results.

- Compare only eval runs over the same test documents with the same annotations. `DocsTotal` and the document names must match, and no annotation may have changed between the two eval runs. Otherwise refuse the comparison, and propose a new eval run to compare against.
- Read both `Config` blocks first, and state every difference between them before any score.
- Compare every field, not the average. Report the fields that got worse even when you did not change them.
- `FieldId` is the group and field name. After a rename, match the old and new rows yourself, and say that you did.
- Report a difference as an improvement or a regression only when it is significant. Give each field's `Tp`, `Fp` and `Fn` from both eval runs, so that the user can judge the difference.

## Improve the node

To improve the node, change the instructions of the fields that have errors, start an eval run, and keep the change when the accuracy is significantly improved. Repeat this until a stop condition is met. The annotations do not change while you do this. The baseline is the eval run made before the first change.

Before the baseline, tell the user in one message which fields you will work on, that you will run up to three iterations unless they give another number, and how many test documents each eval run scores. Ask there for the go-ahead that the first eval run needs. After that, continue without asking until one of the cases at the end of this section applies.

1. **Check the annotations.** Confirm that every test document that should count is `Annotated`, and tell the user which ones are not.
2. **Start the baseline,** and record it.
3. **Make one change.** Change either the instructions of the fields you are working on, or one model setting, and never both ([extract-document-taxonomy.md](extract-document-taxonomy.md), [Configuring the model](extract-document-node.md#configuring-the-model)). Keep a copy of the step's `schema` and `modelConfig` from before the change.
4. **Start another eval run,** and compare it with the last eval run whose change you kept.
5. **Decide for each field.** Keep the change for a field whose accuracy is significantly improved. For a field that got significantly worse, restore that field's instructions from the copy. Start a new eval run before you quote a score for a restored instruction or setting.
6. **Stop** when the fields you are working on have no errors left, at the iteration limit, or after two iterations with no significant improvement.

These rules apply in every iteration:

- Never change an annotation to raise a score, or to agree with the model. After an annotation is corrected, start a new baseline, and never compare with an eval run that was scored on the old annotations.
- Never add, rename or remove a field to raise a score. The user decides the node's fields.
- Do not review predictions again. An eval run extracts every annotated test document itself.

Ask the user in these cases, and continue with the other fields while you wait:

- An eval run suggests that an annotation is wrong. Ask as [Annotate a test document](#annotate-a-test-document) says.
- A field stays wrong after its instructions changed, and the instructions can be read in two ways. Ask which reading the user means.
- A field can improve only if the node's fields change.
- The user named this point as a checkpoint.
- The next step is to publish or deploy.

End with a report for the user to review:

- Each eval run, with its id, what changed before it, and the test documents it scored
- Each field, with its baseline and final `Tp`, `Fp`, `Fn` and `F1`, and whether the change was kept or reverted
- The instructions and settings as they are now, compared with the baseline
- The fields that got worse and did not recover
- The test documents and fields left for a person: unannotated test documents, values that you could not confirm and the user has not decided, and a person's annotations that look wrong
- Whether the node uses a model in Preview

The user decides whether the node is good enough and whether it goes live. Never state either.

## Evidence boundary

A score says how the node's values compare with these annotations on these test documents. It does not say that the annotations are right, or that the node will do as well on other documents. No person reviewed an annotation that you stored, and the project may not record that. List the test documents you annotated in your report, and say that wherever you report a score that depends on them.
