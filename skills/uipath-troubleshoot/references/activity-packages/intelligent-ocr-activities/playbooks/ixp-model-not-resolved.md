---
confidence: medium
---

# Extract Document Data — IXP Model could not be resolved

## Context

**Extract Document Data** (`ExtractDocumentDataWithDocumentData`, package `UiPath.DocumentUnderstanding.Activities`) with `UseSolutionResource="True"` and an **IXP Model (Standalone)** faults in about 0 s. It looks the deployment up in the resource catalog by `ExtractionModel` + `FolderPath` before it calls the model, so the document and the model's quality play no part.

What this looks like (3.7.0) — the parameter name says which step failed:

| Message | Meaning |
|---|---|
| `The IXP Model could not be resolved. Verify the IXP Model selection and folder path. (Parameter 'ExtractionModel')` | Name and folder were both given, and the lookup returned no usable deployment |
| `The selected model could not be resolved. Verify the model selection and folder path. (Parameter 'modelName')` | `ExtractionModel` or `FolderPath` is empty |

What can cause the `'ExtractionModel'` form:
- **Wrong name** — `ExtractionModel` must be the deployment's title. `DeploymentName` from `uip ixp deployments list` (ends in `-ixp`) is not found.
- **Wrong folder** — `FolderPath` must equal the fully qualified folder path, including upper and lower case. The last segment of a nested folder is not enough.
- **No such deployment for this caller** — it was deleted or sits in another folder or tenant, or the account that runs the job can't see it.
- **Incomplete catalog entry** — the deployment is found but has no model URL name.

What to look for:
- The **model version is not a cause**: the lookup never reads it. Upgrading, pinning or re-tagging a version doesn't fix this error.
- **Local runs from the CLI (Helm)** pass no binding overrides. Only the literals in the XAML count; `bindings_v2.json` and `debug_overwrites.json` are ignored. In a deployed job, a binding override replaces the literals.

> **Different cause — do not apply this playbook:**
> - `No IDP model named '<name>' was found...` / `More than one IDP model is named...` → the activity uses **IXP Model (Flow)** (`IdpModel`), a different resource.
> - `DuFrameworkResourceNotFoundException` → a Document Understanding project (`UseSolutionResource="False"`), not a solution resource.

## Investigation

1. **Read the parameter name** at the end of the message and the activity's `ExtractionModel` and `FolderPath` in the XAML. For a deployed job, read the process's binding overrides too.
2. **List the deployments the catalog returns**, signed in to the tenant the job runs in:

   ```bash
   uip solution resources list --kind IxpDeployment --source remote --solution-folder <SOLUTION_DIR> --output json
   ```

   Compare `Name` with `ExtractionModel` and `Folder` with `FolderPath`, character by character. Check `Pagination.HasMore` before you conclude that an entry is missing.
3. **If an entry matches,** read it. Check that `ModelUrlName` has a value in `Data.LiveSpec` if present, otherwise in `Data.Spec` (`Spec` can be a stale local copy):

   ```bash
   uip solution resources get <KEY> --solution-folder <SOLUTION_DIR> --output json
   ```
4. **If the entry matches and is complete,** check whether the job runs as another account or in another tenant than the CLI session.

## Resolution

- **If the name differs:** set `ExtractionModel` to the listed `Name`.
- **If the folder differs:** set `FolderPath` to the listed `Folder`.
- **If no entry matches:** deploy the model to that folder (`uip ixp deployments create`), or point the activity at a listed deployment.
- **If the job's account can't see the deployment:** ask an admin to give that account access to the folder.
- **If `ExtractionModel` or `FolderPath` is empty (`'modelName'` form):** set both as literals in the XAML.
- **If everything matches and it still fails:** escalate to the Document Understanding activities team with the package version, the `Name`, `Folder` and `Key` from step 2, and the time of the run.
