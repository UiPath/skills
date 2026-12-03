# HITL AppTask Node — Compiled JSON Reference

The AppTask variant uses a deployed coded app (Studio Web) as the task form. Node type: `uipath.human-in-the-loop.coded-action-app`. Handles: `input`, `completed` — static, unlike QuickForm's outcome-derived `outcome-<outcome.id>` ports. Difference from QuickForm: `inputs.app` points to the deployed app (no inline schema) — do not add an `inputs.schema` block here, which would wrongly switch the port to an outcome-derived one.

---

<!--skill-flavor:flow-sdk-apptask-gate:start-->
**Builder-SDK Flow projects (`.flow.ts`) — the default:** author a human task with `hitl({...})` in `<Name>.flow.ts` through the `uipath-maestro-flow` skill — see [hitl.md](../../uipath-maestro-flow/references/hitl.md). `compile` emits the node and overwrites the compiled `.flow`, so never write the JSON below into it by hand. Edit every `.flow` that way, including one with no `.flow.ts`: that skill decompiles it first.

<!--skill-flavor:flow-sdk-apptask-gate:end-->
## App Lookup and Solution Registration

Before writing the node JSON, resolve the app and register it with the solution. All API calls use auth from the stored login session (`uip login`).

### Step 1 — Resolve solution context and credentials

**Read session details from the active `uip` session** — never read, `cat`, or `source` the CLI's credentials file:

```bash
uip login status --output json
```

Map to working variables (`Data.Status` must be `Logged in`; otherwise ask the user to run `uip login`):

| Variable | Source |
|---|---|
| `BASE_URL` | `Data.BaseUrl` |
| `ORG_NAME` | `Data.Organization` |
| `ORG_ID` | `Data.OrganizationId` |
| `TENANT_ID` | `Data.TenantId` |
| `USER_ID` | `Data.UserId` |

**Sending the requests below** — use `uip api`, which adds `{BASE_URL}`, `{ORG_NAME}` and the token itself (never extract the token). All three are organization-level `studio_` calls: pass the path after `{ORG_NAME}/`, `--level organization`, and the tenant header. For a POST, write the JSON body to a file first:

```bash
uip api "studio_/backend/api/resourcebuilder/solutions/<SOLUTION_ID>/resources/search?kind=app&..." \
  --level organization --header "x-uipath-tenantid: <TENANT_ID>" --output json
uip api "studio_/backend/api/resourcebuilder/solutions/<SOLUTION_ID>/resources/retrieve-configuration" \
  --level organization --method POST --input "<BODY_FILE>" --header "x-uipath-tenantid: <TENANT_ID>" --output json
```

The response is in `Data.Body`. If `uip api` is an unknown command, run `uip update`, then retry.

**Resolve solution context:**

Find the `.uipx` file: look in the flow file's directory first, then its parent directory.

Parse it as JSON:

```json
{
  "SolutionId": "<SOLUTION_ID>",
  "Projects": [
    { "Id": "<PROJECT_KEY>", "ProjectRelativePath": "<ProjectName>/<ProjectName>.uiproj" }
  ]
}
```

Extract `SolutionId` → `SOLUTION_ID`. Find the entry in `Projects[]` whose directory matches the flow file's directory → its `Id` is `PROJECT_KEY`.

> If no project entry matches, the project is not registered. Run `uip solution projects add` first.

### Step 2 — Search for apps

```
GET {BASE_URL}/{ORG_NAME}/studio_/backend/api/resourcebuilder/solutions/{SOLUTION_ID}/resources/search
  ?kind=app
  &pageSize=25
  &projectKey={PROJECT_KEY}
  &includeSolutionResources=true
  &types=VB%20Action
  &types=Workflow%20Action
  &types=Coded%20Action
  &types=CodedAction
  &searchTerm={APP_NAME}
```

Headers: `x-uipath-tenantid: {TENANT_ID}` (`uip api` adds authorization and `Accept: application/json`)

Response:

```json
{
  "solutionResources": [
    {
      "fullyQualifiedName": "Shared",
      "path": "Shared",
      "key": "<folderKey>",
      "resources": [
        { "key": "<appKey>", "name": "Invoice Approval", "type": "Coded Action", "kind": "app" }
      ]
    }
  ],
  "availableResources": [...],
  "nextPageCursor": null
}
```

If this returns 401, upload the solution uipx file first by just using the solution-tool cli upload command, do not bundle the solution.

Flatten both `solutionResources` and `availableResources` folder groups into a single list. Each item carries: `key`, `name`, `type`, `kind`, and its parent `folder` (`fullyQualifiedName`, `path`, `folderKey`).

**Selection rules:**

- **Exactly one match** → use it, proceed to Step 3.
- **Multiple matches** → never block waiting for a choice. Pick the best match automatically (prefer an exact case-insensitive name match in a `Shared` folder, else the first result), proceed, and state the choice plus the alternatives so the user can correct it:

  > I found multiple apps matching that name and used **Invoice Approval** (Shared / Coded Action). Other matches, if this was the wrong one: **Invoice Approval** (Finance / VB Action). Tell me to swap it if I picked wrong.

  Use `nextPageCursor` to fetch additional pages if the list is truncated.

- **Zero matches** → never block. Fall back to QuickForm (per SKILL.md Step 3's fallback rule) and proceed. State: "No deployed app named `<APP_NAME>` was found, so I used QuickForm instead. Verify the name and that the app is deployed, then ask me to swap it in."

### Step 3 — Retrieve app configuration

```
POST {BASE_URL}/{ORG_NAME}/studio_/backend/api/resourcebuilder/solutions/{SOLUTION_ID}/resources/retrieve-configuration
Content-Type: application/json

{
  "key": "<selectedApp.key>",
  "name": "<selectedApp.name>",
  "kind": "app",
  "type": "<selectedApp.type>",
  "folder": <selectedApp.folder>
}
```

Headers: `x-uipath-tenantid: {TENANT_ID}` (`uip api` adds authorization; `--input` sets `Content-Type: application/json`)

The response is a resource object. Key extractions from `spec`:

| Extract | Field | Notes |
|---|---|---|
| `APP_SYSTEM_NAME` | `spec.appSystemName` | |
| `APP_VERSION_REF` | `spec.appVersionRef` | object `{ key, name }` |
| `VERSION` | `spec.version` | default `"1.0.0"` if absent |
| `inputSchema` | parsed from `spec.actionSchema` → `.inputs` | `spec.actionSchema` is a **JSON string** — parse it first |
| `inOutSchema` | parsed from `spec.actionSchema` → `.inOuts` | |
| `folder` | `raw.folder.fullyQualifiedName`, `.path`, `.folderKey` | fall back to `selectedApp.folder` values |

> If this call fails, warn and continue with empty `inputSchema`/`inOutSchema`.

### Step 4 — Write solution resource files

Create directories as needed. All paths are relative to `<solutionDir>` (the directory containing the `.uipx` file).

**File 1: `resources/solution_folder/app/<app.type>/<AppName>.json`**

```json
{
  "docVersion": "1.0.0",
  "resource": {
    "name": "<app.name>",
    "kind": "app",
    "type": "<app.type>",
    "apiVersion": "apps.uipath.com/v1",
    "isOverridable": true,
    "dependencies": [{ "name": "<app.name>", "kind": "appVersion" }],
    "runtimeDependencies": [],
    "files": [],
    "folders": [{ "fullyQualifiedName": "solution_folder" }],
    "spec": {
      "name": "<app.name>",
      "description": "<spec.description or null>",
      "type": "<spec.type or 'Regular'>",
      "appSystemName": "<APP_SYSTEM_NAME or app.key>",
      "version": "<VERSION or '1.0.0'>",
      "appVersionRef": "<APP_VERSION_REF or { name: app.name, key: app.key }>",
      "actionSchema": "<raw spec.actionSchema string — do not re-serialize>"
    },
    "locks": [],
    "key": "<app.key>"
  }
}
```

> Write `spec.actionSchema` verbatim from the API response. Re-serializing it changes unicode escapes vs. plain quotes and will break schema matching.

**File 2: `resources/solution_folder/appVersion/<AppName>.json`** *(skip if `APP_SYSTEM_NAME` or `APP_VERSION_REF` are absent)*

```json
{
  "docVersion": "1.0.0",
  "resource": {
    "name": "<app.name>",
    "kind": "appVersion",
    "apiVersion": "apps.uipath.com/v1",
    "isOverridable": true,
    "dependencies": [],
    "runtimeDependencies": [],
    "files": [
      {
        "name": "<app.name>.uiapp",
        "kind": "appVersion",
        "url": "<BASE_URL>/<ORG_ID>/apps_/default/api/v1/default/models/<APP_SYSTEM_NAME>/publish/versions/<MAJOR_VERSION>/package",
        "key": "<APP_VERSION_REF.key>"
      }
    ],
    "folders": [],
    "spec": {
      "name": "<app.name>",
      "description": "",
      "appSystemName": "<APP_SYSTEM_NAME>",
      "version": "<VERSION or '1.0.0'>",
      "isAppPublic": false,
      "expressionLanguage": null,
      "publishNote": null,
      "uiappFile": "<APP_VERSION_REF.key>",
      "uiappFileName": "<app.name>.uiapp",
      "isUnifiedProject": null
    },
    "locks": [],
    "key": "<APP_VERSION_REF.key>"
  }
}
```

`MAJOR_VERSION` = first segment of `VERSION` (e.g. `"2.0.1"` → `"2"`).

### Step 5 — Register app reference

```
POST {BASE_URL}/{ORG_NAME}/studio_/backend/api/resourcebuilder/solutions/{SOLUTION_ID}/resources/reference?api-version=2&forceUpdate=true
Content-Type: application/json

{
  "kind": "app",
  "type": "<app.type>",
  "key": "<app.key>",
  "folder": {
    "fullyQualifiedName": "<folder.fullyQualifiedName>",
    "path": "<folder.path>",
    "folderKey": "<folder.folderKey>"
  }
}
```

> If this call fails, warn and continue.

### Step 6 — Write debug overwrites

Read `<solutionDir>/userProfile/<USER_ID>/debug_overwrites.json` if it exists. Merge in the new entry — do not overwrite unrelated entries.

Structure:

```json
{
  "docVersion": "1.0.0",
  "tenants": [
    {
      "tenantKey": "<TENANT_ID>",
      "resources": [
        {
          "solutionResourceKey": "<app.key>",
          "reprovisioningIndex": 0,
          "overwrite": {
            "resourceKey": "<app.key>",
            "resourceName": "<app.name>",
            "folderKey": "<folder.folderKey>",
            "folderFullyQualifiedName": "<folder.fullyQualifiedName>",
            "folderPath": "<folder.path>",
            "type": "Reference",
            "kind": "app"
          }
        }
      ]
    }
  ]
}
```

Merge rules:
- Tenant entry for `TENANT_ID` exists → find resource by `solutionResourceKey` and replace, or append if not found.
- No tenant entry → add a new tenant object.

> If this write fails, warn and continue.

---

## Full Node JSON

```json
{
  "id": "invoiceReview1",
  "type": "uipath.human-in-the-loop.coded-action-app",
  "typeVersion": "1.0",
  "display": { "label": "Invoice Review" },
  "inputs": {
    "recipient": {
      "channels": ["ActionCenter"],
      "connections": {},
      "assignee": { "type": "group" }
    },
    "app": {
      "displayName": "Invoice Approval",
      "name": "Invoice Approval",
      "key": "c0ba97df-8a30-4fe0-b4b4-4611a631d77b",
      "folderPath": "Shared",
      "inputSchema": {
        "type": "object",
        "properties": {
          "AI Agent Decision": { "type": "string" },
          "Invoice Amount":    { "type": "integer" }
        }
      },
      "outputSchema": {
        "type": "object",
        "properties": {
          "Human Agent Decision": { "type": "string" }
        }
      }
    },
    "appInputBindings": {
      "AI Agent Decision": "=vars.<nodeId>.output.<field>",
      "Invoice Amount":    "=metadata.InstanceId"
    },
    "schema": {
      "fields": [],
      "outcomes": [{ "id": "submit", "name": "Submit", "type": "string", "isPrimary": true, "action": "Continue" }]
    }
  },
  "outputs": {
    "output": {
      "type": "object",
      "description": "Task result data",
      "source": "=result",
      "var": "output",
      "properties": {
        "Action": { "type": "string", "enum": ["Submit"], "default": "Submit" }
      }
    },
    "status": {
      "type": "string",
      "description": "Task completion status",
      "source": "=result.Action",
      "var": "status",
      "enum": ["Submit"],
      "default": "Submit"
    }
  }
}
```

### `inputs.app` field mapping

| Field | Source | Example |
|---|---|---|
| `displayName` | `selectedApp.name` from search | `"Invoice Approval"` |
| `name` | `selectedApp.name` from search | `"Invoice Approval"` |
| `key` | `selectedApp.key` from search | `"c0ba97df-8a30-4fe0-b4b4-4611a631d77b"` |
| `folderPath` | `selectedApp.folder.fullyQualifiedName` from search | `"Shared"` |
| `inputSchema` | JSON Schema object built from `config.actionSchema.inputs` — `{ "type": "object", "properties": { "<param>": { "type": "string" }, ... } }` | See note |
| `outputSchema` | JSON Schema object built from `config.actionSchema.outputs` — `{ "type": "object", "properties": { "<param>": { "type": "string" }, ... } }` | See note |

> `inputSchema` and `outputSchema` are JSON Schema objects (`{ "type": "object", "properties": { ... } }`), **not arrays**. Parse `spec.actionSchema` (a JSON string) from the retrieve-configuration response and extract `inputs`/`outputs` to build the property maps.

### `inputs.appInputBindings` format

Maps app parameter names to binding expressions. Format: `"=vars.<path>"` (with `=` prefix, no `js:`):

```json
"appInputBindings": {
  "AI Agent Decision": "=vars.<nodeId>.output.<field>",
  "Invoice Amount":    "=metadata.InstanceId"
}
```

### `inputs.recipient` options

```json
// Action Center (default — no specific assignee)
"recipient": { "channels": ["ActionCenter"], "connections": {}, "assignee": { "type": "group" } }

// Specific user by email
"recipient": { "channels": ["Email"], "assignee": { "type": "user", "value": "user@company.com" } }

// Everyone in a group
"recipient": { "channels": ["ActionCenter"], "assignee": { "type": "group", "value": "Finance Team" } }
```

---

## Definition Entry

AppTask uses a **separate** definition entry — `nodeType` is `"uipath.human-in-the-loop.coded-action-app"`, not `"uipath.human-in-the-loop.quick-form"`. Add it once to `workflow.definitions`, deduplicated by `nodeType`.

```json
{
  "nodeType": "uipath.human-in-the-loop.coded-action-app",
  "version": "1.0",
  "category": "human-task",
  "description": "App-based human task using a deployed coded action app",
  "tags": ["human-task", "hitl", "human-in-the-loop", "coded-action-app", "approval"],
  "sortOrder": 28,
  "display": {
    "label": "App Task",
    "icon": "users",
    "shape": "square"
  },
  "handleConfiguration": [
    {
      "position": "left",
      "handles": [{ "id": "input", "type": "target", "handleType": "input" }],
      "visible": true
    },
    {
      "position": "right",
      "handles": [
        { "id": "completed", "type": "source", "handleType": "output", "showButton": true, "constraints": { "forbiddenTargetCategories": ["trigger"] } }
      ],
      "visible": true
    }
  ],
  "model": { "type": "bpmn:UserTask", "serviceType": "Actions.HITL" },
  "outputDefinition": {
    "output": { "type": "object", "description": "Task result data", "source": "=result", "var": "output" },
    "status": { "type": "string", "description": "Task completion status", "source": "=result.Action", "var": "status" }
  }
}
```

---

## Edge Wiring

Unlike QuickForm, this node's port stays a static `completed` regardless of the app's own outcomes — there are no `cancelled` or `timeout` handles in v1.0:

```json
{ "id": "invoiceReview1-completed-nextNode1-input", "sourceNodeId": "invoiceReview1", "sourcePort": "completed", "targetNodeId": "nextNode1", "targetPort": "input" }
```

---

## `variables.nodes` — Regenerate After Adding

Same rule as QuickForm — add `output` and `status` entries for the new node, then replace the entire `variables.nodes` array. See [hitl-node-quickform.md](hitl-node-quickform.md) for the regeneration algorithm.

---

## Runtime Variables

Same as QuickForm:

| Variable | What it contains |
|---|---|
| `$vars.<nodeId>.output` | Outputs the human filled in via the app |
| `$vars.<nodeId>.status` | Selected outcome's action value (`"Continue"` or `"End"`) |
