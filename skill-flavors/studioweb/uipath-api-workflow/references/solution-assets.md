<!--skill-flavor:solution-asset-setup:start-->
## Add a solution asset

For a Text, Integer, Bool or JSON asset the workflow reads as `$assets.<alias>`:

1. Add the asset to the active solution with its type and a value through the relevant Studio Web resource capability. Inspect its live schema and pass exactly its declared fields. Report the exact host capability gap when none is exposed.
2. Declare the asset in `document.metadata.assets`: [workflow-file-format.md § Solution Assets](workflow-file-format.md#solution-assets). Studio Web writes the matching `asset` binding; treat host-generated bindings and solution resources as authoritative.

> A declared `valueType` that differs from the asset's type fails the run with a type mismatch ([troubleshooting.md § `error.assets.type_mismatch`](troubleshooting.md#errorassetstype_mismatch-400)).
<!--skill-flavor:solution-asset-setup:end-->
