# File Attachments Reference

Data Fabric stores FILE fields per entity record and field.

> **⚠ Do NOT put FILE-typed keys in `records insert`, `records update`, or `records import` payloads.** The platform silently strips FILE values—paths, base64, filenames, UUIDs, CSV cells, and `null`—and returns `Result: Success` while leaving the FILE column unchanged (data-fabric.md Rules 6 and 20). Never interpret Success as a file change: `records update receipt:null` does **not** clear, and `records update receipt:"<uuid>"` does **not** swap. Required write path: `records insert` (without the FILE column) → capture `Data.Id` → `files upload <entity-id> <record-id> <field-name> --file <path>`. To clear, run `files delete`; never use `records update`.

## Creating a FILE field correctly

When creating a FILE field through the CLI, use only `{"name":"X","type":"FILE"}`. The server auto-wires the `EntityAttachment` binding. See [`entity-schema.md` → FILE Fields](entity-schema.md#file-fields).

## Prerequisites

1. **The entity must have a FILE field.** Run `uip df entities get <entity-id> --output json`; verify `FieldDataType.Name: "FILE"`, `FieldDisplayType: "File"`, `IsForeignKey: true`, and `ReferenceEntity.Name == "EntityAttachment"`.
2. **The target record must already exist.** Run `records insert`, omit the FILE column (Rule 6), and capture `Data.Id`.
3. **All three `files` commands accept `--folder-key <GUID>`.** Pass it when the parent entity is in a folder; omit it for tenant-scoped entities.

## Upload or Replace a File

Run `files upload` as the only verb for writing a FILE field. It attaches an empty field or replaces an existing file in place — no `files delete` is needed first.

```bash
uip df files upload <entity-id> <record-id> '<field-name>' \
  --file /path/to/document.pdf \
  [--folder-key <folder-guid>] \
  --output json
```

`<field-name>` is case-sensitive and must exactly match `entities get`. The record must exist first; pass `--folder-key` for folder-scoped parents. Replacement preserves the per-record-per-field UUID handle (the value at `expansionLevel: 0`, or `Document.Id` at level 1+); only bytes, filename, `Size`, `Type`, and `UpdateTime` change. Do not use the handle to detect content changes—compare bytes or watch `UpdateTime`.

Response: `{ Code: "FileUploaded", Data: { EntityId, RecordId, FieldName, FileName } }`

## Download a File

```bash
uip df files download <entity-id> <record-id> '<field-name>' \
  --destination /path/to/save/document.pdf \
  [--folder-key <folder-guid>] \
  --output json
```

If `--destination` is omitted, the CLI saves the file as `<record-id>_<field-name>.bin` in the current directory.

Response: `{ Code: "FileDownloaded", Data: { EntityId, RecordId, FieldName, OutputPath } }`

## Delete a File

```bash
uip df files delete <entity-id> <record-id> '<field-name>' \
  [--folder-key <folder-guid>] \
  --yes --reason '<why>' \
  --output json
```

Response: `{ Code: "FileDeleted", Data: { EntityId, RecordId, FieldName, Reason } }`; `Reason` echoes `--reason`.

## What records reads return for a FILE field

`records get` and `records list` always use `expansionLevel: 0` and cannot raise it. `records query` accepts `expansionLevel` inside `--body` (default `0`).

**`expansionLevel: 0` (default):** the FILE field is a UUID string, or omitted/`null` when unattached:

```json
{ "Id": "<record-uuid>", "Document": "16633BC7-F76A-F111-AC99-000D3A98AF8F" }
```

**`expansionLevel: 1` or higher:** it is attachment metadata:

```json
{"Id":"<record-uuid>","Document":{"Id":"16633BC7-F76A-F111-AC99-000D3A98AF8F","Name":"file-upload-test.txt","Size":123,"Type":"application/octet-stream","Path":"<entity>/<record-id>/<field-name>","RecordId":"<record-uuid>","EntityId":"<entity-uuid>","FieldId":"<field-uuid>","CreatedBy":"<user-uuid>","UpdatedBy":"<user-uuid>","CreateTime":"<iso8601>","UpdateTime":"<iso8601>"}}
```

Inspect the runtime type (string or object), or explicitly set `expansionLevel` in `--body`. The FILE object shape is identical at levels 1 and 2; only related fields such as `UpdatedBy` and `CreatedBy` expand beyond level 1.

The value remains read-only metadata:

- Do not set, swap, or clear it through `records insert` or `records update`; values are silently dropped (see the warning above). To clear, run `files delete`.
- Do not use the UUID handle or `Document.Id` to detect content changes; it remains identical across `files upload` calls. Compare downloaded bytes or watch `UpdateTime`.
- To check attachment, inspect the field's presence and non-null value.

To read the filename through the CLI, query with `expansionLevel: 1` and read `Data.Items[].<field-name>.Name`. `files upload` also returns it as `Data.FileName`; verify bytes with `files download` when content matters.
