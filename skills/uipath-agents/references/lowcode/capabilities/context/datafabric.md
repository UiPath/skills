# DataFabric Entity Set Context

Walkthrough for adding a context resource backed by one or more DataFabric entity sets.

For other context variants, see [context.md](context.md).

## When to Use

- Agent needs to query against UiPath DataFabric entity sets
- The entity sets already exist in DataFabric, or are authored in the same solution

## Agent-Level Resource Shape

**Path:** `<AgentName>/resources/<ContextName>/resource.json`

```jsonc
{
  "$resourceType": "context",
  "id": "<uuid>",
  "referenceKey": null,
  "name": "<ContextName>",
  "description": "",
  "contextType": "datafabricentityset",
  "entitySet": [
    {
      "id": "<ENTITY_ID>",
      "referenceKey": "<ENTITY_ID>",
      "name": "<EntityName>",
      "folderId": "<FOLDER_KEY>",
      "folderDisplayName": "Shared",
      "description": null
    }
    // ...more entities
  ]
}
```

No `indexName` and no `settings` for DataFabric contexts. The shape is entirely different from index/attachments.

**Set `id` and `referenceKey` to the same value: the entity's own id.** Never generate a UUID for `id`. `uip agent validate` does not look the entity up, so a wrong id only shows when the agent runs.

| The entity | `id` and `referenceKey` | `folderId` |
|---|---|---|
| Is live in a folder | `Id` from `uip df entities list --folder-key <FOLDER_KEY> --output json` | `FolderId` from the same row |
| Is authored in this solution | `resource.key` in `resources/solution_folder/entity/native/<EntityName>.json` | `"solution_folder"` |

An entity authored in the solution exists only once the solution is deployed, so `uip agent debug` cannot read it. To debug first, use an entity that is live in a folder, then run `uip agent refresh`. Switch back to the solution's key before you deploy.

## Solution-Level Files

**Not auto-generated.** Solution-level resource generation for DataFabric contexts is not yet supported by `uip solution resources refresh` — the agent-level `resource.json` is written, but you must hand-author any solution manifests needed.

## Gotchas

`contextType` value MUST be `"datafabricentityset"` (all lowercase) — see [../../critical-rules/critical-rules.md](../../critical-rules/critical-rules.md) Anti-pattern 12.

Run fails with `No Data Fabric entity schemas could be fetched. Check entity identifiers and permissions.` → the ids match no live entity. Check them against the table above. In `uip agent debug`, an entity authored in the solution always fails this way.

## References

- [context.md](context.md) — capability overview
- [index.md](index.md) — Context Grounding RAG
- [attachments.md](attachments.md) — runtime file attachments
