# Document classify and Extract document

*Exact signatures, fields, and defaults: `documentClassify()` and `dynamicExtract()`.*

The Extract document node (`uipath.ixp.extract-document-builder`) is opt-in:
add it only when the user names it. "We don't have a trained model yet" does
not name it. Every other extraction request, including one with no model yet,
goes to a published IXP model or an IXP project ([ixp.md](ixp.md)), never to
this node.

Two document steps that need no trained IxP fields: classification
(`uipath.document.classify`) labels a document, and the Extract document node
pulls fields against a taxonomy you author INLINE
([Authoring it](#authoring-it-the-processor)).

Signatures: `documentClassify({ fileRef, pageRange?, splitPages?, modelConfig? })`;
`dynamicExtract({ fileRef, schema?, pageRange?, modelConfig? })`.

```ts
.input({ file: types.file })
.step('classify', documentClassify({ fileRef: input('file'), splitPages: true }))
.step('extract', dynamicExtract({ fileRef: input('file'), schema: invoiceTaxonomy }),
  { label: 'Extract invoice' })
.step('total', script({ code: 'return $vars.extract.output.result.output;' }))
```

## At a glance

Classify a document (`uipath.document.classify`), or extract fields against an
INLINE taxonomy (`uipath.ixp.extract-document-builder`) instead of a published
IxP project's trained fields.
Signatures: `documentClassify({ fileRef, pageRange?, splitPages?, modelConfig? })`;
`dynamicExtract({ fileRef, schema?, pageRange?, modelConfig? })`.

```ts
.step('classify', documentClassify({ fileRef: input('file'), splitPages: true }))
.step('extract', dynamicExtract({ fileRef: input('file'), schema: invoiceTaxonomy }),
  { label: 'Extract invoice' })
```

## Authoring it: the processor

`dynamicExtract()` takes no `model` argument (`check` refuses it).
In this build compile writes the step's `schema` as `inputs.schemaDocument`, mints `inputs.processorKey` (one per step, the same on every recompile) and `inputs.source`, and writes no processor resource file and no binding row for it ([extract-document-node.md](extract-document-node.md#making-it-actually-extract)).
Give the step a `label` that says what it extracts: the node's canvas name comes from it.

```ts
.step('extract', dynamicExtract({ fileRef: input('invoice'), schema: invoiceTaxonomy }),
  { label: 'Extract invoice' })
```

A flow with no TypeScript source takes the same route: decompile it, add or
edit the step, and merge ([SKILL.md, Editing an existing flow](../SKILL.md#editing-an-existing-flow)).
Never hand-edit the node in the `.flow`.

[extract-document-taxonomy.md](extract-document-taxonomy.md) is where
the taxonomy is designed and written. Keep every group and field id a decompiled
source carries; this build mints none, so a new entry has none.

## Schema and outputs

`schema` is the extraction taxonomy: an object with `prompt` (the overall
instructions) and `outputSchema` (the field groups and the field types they
reference). It is emitted as the node's `schemaDocument`. `check` does not read it
in this build: a bare JSON-Schema object (`properties` alone) or the legacy
`{taxonomy, fieldTypes}` form passes, and the processor gets no fields from
either, so write `{ prompt, outputSchema }` only
([What check does not do](extract-document-taxonomy.md#what-check-does-not-do)).
The format, with a worked example, is in
[extract-document-taxonomy.md](extract-document-taxonomy.md).

Classification lands at `out('classify', ...)`. What the node emits at run time
is a processed document, with the extracted values at `result.output`, one
property per field group holding its fields, and their page provenance under
`result.attribution` ([Reading what it extracts](extract-document-node.md#reading-what-it-extracts)).
Read a value with `out('extract', 'result.output.<group>.<field>')`. `check`
does not verify the processed document's keys in this build: a read of a key
the document does not have passes. `ExtractionResult` is not one of them: it is the
published-model node's shape ([ixp.md](ixp.md)), not this one. Group and field
names under `result.output` are not checked against the taxonomy either, so a
misspelt one (`result.output.Invoice.Totl`) passes `check`. Copy them from the
taxonomy.

## Evidence boundary

Both calls hit real document-understanding services — no local rung runs a
model. Offline `validate` proves the emitted shape (fileRef wiring, the
taxonomy, the classify `success` port); classification quality and extraction
values are platform evidence.
