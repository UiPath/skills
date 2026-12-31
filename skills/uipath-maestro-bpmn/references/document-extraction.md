# Document extraction (IXP)

Use the registry type `IXP.Extraction` when the process must read fields out of a document with a deployed IXP model.
There is no typed method, so author it with [`.activity()`](bpmn-registry.md#registry-extension-types).

## Find the deployment

Never invent these values; read them from the signed-in tenant:

```bash
uip ixp projects list --limit 10000 --output json
uip ixp deployments list '<PROJECT_NAME>' --output json
uip solution resources list --kind IxpDeployment --source remote --search '<DEPLOYMENT_TITLE>' --limit 100 --output json
```

1. `<PROJECT_NAME>` is the project's `Name`, not its `Title`.
2. The deployment row gives `<DEPLOYMENT_NAME>` (`DeploymentName`), `<DEPLOYMENT_TITLE>` (`DeploymentTitle`) and `<FOLDER_KEY>` (`FolderKey`).
3. In the resources list, take the row whose `Name` equals `DeploymentTitle` and whose `FolderKey` matches: its `Key` is `<DEPLOYMENT_KEY>` and its `Folder` is `<FOLDER>`.

Ask the user when several deployments fit, or when none does.

<!--skill-flavor:ixp-declare:start-->
When the project is in a solution, add the deployment to it with the `uipath-solution` skill: a remote `IxpDeployment` named `<DEPLOYMENT_TITLE>` in folder `<FOLDER>`.
Without that skill, run this from the solution folder: `uip solution resources add --source remote --kind IxpDeployment --name '<DEPLOYMENT_TITLE>' --folder-path '<FOLDER>' --output json`.
<!--skill-flavor:ixp-declare:end-->
Refreshing the project or the solution does not add it and `validate` does not notice, but Studio Web reports the model as not found in the solution.

## Author the step

```ts
import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';

const deploymentKey = '<DEPLOYMENT_KEY>';

export default bpmn('ReadInvoice')
  .name('ReadInvoice')
  .flowMode('sequence')
  .input('invoiceFile', 'file', { name: 'Invoice file' })
  .output('totalText', 'string', { name: 'Total', elementId: 'end' })
  .binding('invoiceModel', { name: 'name', value: '<DEPLOYMENT_TITLE>', resource: 'ixpDeployment', resourceKey: deploymentKey, propertyAttribute: 'name' })
  .var('invoice', 'file', { elementId: 'start' })
  .var('extraction', 'jsonSchema', { elementId: 'extract' })
  .var('extractionError', 'jsonSchema', { elementId: 'extract' })
  .startEvent('start', { name: 'Invoice received', payload: { type: 'BPMN.Variables', outputRows: [
    { name: 'Invoice file', type: 'file', source: '=vars.invoiceFile', var: 'invoice' },
  ] } })
  .activity('extract', 'IXP.Extraction', { name: 'Extract invoice', typeVersion: 'v2',
    context: { solutionResourceKey: deploymentKey, name: '=bindings.invoiceModel', folderKey: '<FOLDER_KEY>', folderName: '<FOLDER>', modelName: '<DEPLOYMENT_NAME>', modelDisplayName: '<DEPLOYMENT_TITLE>', digitizationMode: 'fileUpload' },
    inputRows: [
      { name: 'input', type: 'json', target: 'bodyField', body: { downloadedFileOutput: '=js:vars.invoice' } },
    ],
    outputRows: [
      { name: 'output', type: 'jsonSchema', source: '=result', var: 'extraction' },
      { name: 'error', type: 'jsonSchema', source: '=Error', var: 'extractionError' },
    ] })
  .endEvent('end', { name: 'Invoice read', payload: { type: 'BPMN.Variables', outputRows: [
    { name: 'Total', type: 'string', source: '=js:vars.extraction.ExtractionResult.ResultsDocument.Fields.find((f) => f.FieldName === "Total")?.Values?.[0]?.Value', var: 'totalText' },
  ] } })
  .build();
```

`downloadedFileOutput` takes a whole `file` variable, from a process input or an earlier step, not its name or id.

The step reads every page.
Only when the request names pages, replace `inputRows` with these two rows, both with the requested range:

```ts
inputRows: [
  { name: 'input', type: 'json', target: 'bodyField', body: { downloadedFileOutput: '=js:vars.invoice', pageRange: '<PAGE_RANGE>' } },
  { name: 'pageRange', type: 'string', target: 'header', value: '<PAGE_RANGE>' },
],
```

For example, `1-3`.
The run reads the one in the `input` body and Studio Web shows the header row; `validate` accepts either one alone.
A save from the Studio Web designer writes the `input` body without `pageRange` and keeps the header row: copy the header's value back into the body.

## Read the result

`extraction` holds `ExtractionResult` and `Taxonomy`.
Each field is an entry of `ExtractionResult.ResultsDocument.Fields[]`: `FieldName` is the model's name for it, and `Values[]` holds what was read, each `Value` with its `Confidence`.
A field that was not found has `IsMissing: true`.

A field group, such as an invoice's line items, is in `Fields[]` too, not in `Tables[]`, with `FieldType: "FieldGroup"`.
Each of its `Values[]` is one row, and the row's `Components[]` are fields of the same shape.
This reads the `Amount` of every row of `Line items`:

```text
=js:(vars.extraction.ExtractionResult.ResultsDocument.Fields.find((f) => f.FieldName === "Line items")?.Values ?? []).map((row) => row.Components?.find((c) => c.FieldName === "Amount")?.Values?.[0]?.Value)
```

Take field names from the model, with the deployment row's `ModelVersion`:

```bash
uip ixp deployments get-taxonomy '<PROJECT_NAME>' --version <MODEL_VERSION> --output json
```

## Moving to another folder or tenant

`refresh` adds no entry for the deployment to `bindings_v2.json`; do not add one by hand.
The published process uses the deployment named by `folderKey` and `modelName` on the step, wherever the process itself is deployed.
To use another deployment, look its values up again, change the step, and publish a new version.
