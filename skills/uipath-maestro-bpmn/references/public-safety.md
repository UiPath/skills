# Public safety — what may appear in a file that leaves the project

The user's own project takes real values; everything else takes synthetic ones.
Real connection and folder ids belong in the user's `<Name>.bpmn.ts`, the compiled `<Project>/<Name>.bpmn` and the CLI-generated `bindings_v2.json`.
Notes, summaries, examples, fixtures, and any file the user asks to make safe to share or commit stay synthetic.

## Use instead

- Synthetic names and ids: process `InvoiceApproval`, element `Task_ValidateRequest`, a person as `the approver`.
- Angle-bracket placeholders where the user must supply a real value: `<TENANT_URL>`, `<FOLDER_KEY>`, `<CONNECTION_NAME>`, `<PROCESS_NAME>`.
- A summary of what the process does, rather than its copied private source or XML.

## Sanitizing a process

Replace each private value in the `.bpmn.ts`, not in the XML.
A placeholder is a plain string in the source, and `compile` escapes it where XML needs it: `value: '<FOLDER_KEY>'` becomes `default="&lt;FOLDER_KEY&gt;"`, so the file stays well-formed.
An unescaped `<FOLDER_KEY>` typed into an XML attribute by hand breaks the file.

- **The project has `<Name>.bpmn.ts`:** edit the source and run the [validation loop](../SKILL.md#validation-loop).
- **Only a `.bpmn` (an export):** scrub it as a [brownfield edit](bpmn-runtime.md#brownfield-editing): decompile, edit the source, merge and validate as that section says, so every id, flow and diagram shape stays as it was.

The scrub-specific parts of that edit:

- **Decompile with `-o` and `--style nested` only.** `uip` refuses `--keep-unused-bindings` and `--connectors` with `unknown option`, even though `decompile` prints a hint to pass the first.
- **Keep private copies outside the workspace.** Write every intermediate `.bpmn` the brownfield steps produce, such as the compiled baseline, into a scratch directory, `S=$(mktemp -d)`. A baseline is compiled before the edit, so it holds the private values.
- **Write the result over the export,** because a scrub request usually asks for the file in place. If the user wants to keep the original, copy it first (`cp Export.bpmn Export.public.bpmn`) and run every step on the copy.
- **Stop at the first step that fails,** fix it through the [validation loop](../SKILL.md#validation-loop), and go on only when that step passes.
  One exception: once a connection is a placeholder, `refresh` fails with `default must be a GUID` and `validate` reports `MISSING_BINDING` on its task. Do not put the real id back; tell the user and go on.
  Keep `$S` until `validate` reports nothing else and the check below finds nothing; a fix may need its baseline again.

### Check that no private value is left

`merge` copies from the original every part the `.bpmn.ts` does not carry, so a private value there comes back unchanged.
These parts include:

- data objects and data stores, which the `.bpmn.ts` lists only in its `// DATA ELEMENTS LEFT TO THE ORIGINAL` header comment;
- `bpmn:documentation` text, pool and lane names, text annotations and XML comments, even on an element you edit;
- extension content the builder does not model, such as `caseManagement`;
- binding rows `decompile` reports as dropped: `merge` keeps them unless your edit changes the process's bindings;
- in a connector task written as `.connector()`, the `metadata` row and the output schemas, even after you edit that task;
- the diagram section, `bpmndi:BPMNDiagram`, including its labels.

Build the list of values to search for in two steps:

1. Take every private value you replaced in the `.bpmn.ts`.
2. Read the whole merged `Export.bpmn`, those kept parts above all, and add every private value still in it. Step 1 misses them.

The file stores some characters escaped, in more than one way: `&` can be `&amp;` or `&#38;`, `"` can be `&quot;` or `&#34;`, `'` can be `&apos;` or `&#39;`, and inside a JSON body `"` is `\"` and `\` is `\\`.
So for a value with `&`, `<`, `>`, `"`, `'`, `\` or a line break, search its longest part without those characters: `Smith` for `Smith & Co`. Search any other value whole.
Search both files that hold process text, the merged `Export.bpmn` and the left-behind `Export.bpmn.ts` with its header comment:

```bash
grep -n -F -e 'Smith' -e '<OTHER_VALUE>' Export.bpmn Export.bpmn.ts   # one -e per value
```

No output means the check passed. A hit on a plain part can be harmless text; read it and skip it when it is not the private value.
For each other hit:

- **In `Export.bpmn.ts`:** replace the value in the source or the header comment.
- **In `Export.bpmn`, in a part the source carries:** fix it in the source, then run the brownfield steps after the edit again, through `validate`.
- **In `Export.bpmn`, in a part `merge` kept from the original:** edit that value in `Export.bpmn` directly, XML-escaped (`&lt;FOLDER_KEY&gt;`) except inside `<![CDATA[…]]>`, where it stays raw (`<FOLDER_KEY>`), then run `uip maestro bpmn validate Export.bpmn --output json` again.

Run the search again until no private value is left. Only then delete the scratch directory, which still holds the private values:

```bash
rm -rf "$S"
```
