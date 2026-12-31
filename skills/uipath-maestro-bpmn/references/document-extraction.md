# Document extraction (IXP)

Use the registry type `IXP.Extraction` when the process must read fields out of a document with a deployed IXP model.
There is no typed method, so author it with [`.activity()`](bpmn-registry.md#registry-extension-types).

## Find the deployment

Never invent these values; read them from the signed-in tenant:

```bash
uip ixp projects list --output json
uip ixp deployments list <PROJECT_NAME> --output json
uip solution resources list --kind IxpDeployment --source remote --output json
```

1. `<PROJECT_NAME>` is the project's `Name`, not its `Title`.
2. The deployment row gives `<DEPLOYMENT_NAME>` (`DeploymentName`), `<DEPLOYMENT_TITLE>` (`DeploymentTitle`) and `<FOLDER_KEY>` (`FolderKey`).
3. In the resources list, take the row whose `Name` equals `DeploymentTitle` and whose `FolderKey` matches: its `Key` is `<DEPLOYMENT_KEY>` and its `Folder` is `<FOLDER>`.

Ask the user when several deployments fit, or when none does.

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
      { name: 'input', type: 'json', target: 'bodyField', body: { downloadedFileOutput: '=js:vars.invoice', pageRange: '1-3' } },
      { name: 'pageRange', type: 'string', target: 'header', value: '1-3' },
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

- **File**: `downloadedFileOutput` takes a whole `file` variable, from a process input or an earlier step, not its name or id.
- **Page range**: set `pageRange` in both rows, with the same value. The run reads the one in the `input` body; Studio Web shows the header row. Leave out both for every page. `validate` accepts either one alone, so it does not catch a missing one.
- **After an edit in Studio Web**: check that the `input` body still has `pageRange`.

## Read the result

`extraction` holds `ExtractionResult` and `Taxonomy`.
Single values are in `ExtractionResult.ResultsDocument.Fields[]`, tables in `ExtractionResult.ResultsDocument.Tables[]`.
`FieldName` names the model's field and `Values[]` holds what was read, with a `Confidence` on each value.
A field that was not found has `IsMissing: true`.
Take field names from the model, with the deployment row's `ModelVersion`:

```bash
uip ixp deployments get-taxonomy <PROJECT_NAME> --version <MODEL_VERSION> --output json
```

## Moving to another folder or tenant

`refresh` adds no entry for the deployment to `bindings_v2.json`; do not add one by hand.
The published process uses the deployment named by `folderKey` and `modelName` on the step, wherever the process itself is deployed.
To use another deployment, look its values up again, change the step, and publish a new version.
