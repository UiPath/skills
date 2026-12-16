"""What every Data Fabric connector checker reads off a node: its operation
type and the entity its `detail` names (tenant, or folder through the root bindings)."""

PREVIEW_SUFFIX = "-preview-"


def plain_type(node):
    """`node.type` without alpha's `-preview-` V3 suffix: `...create-entity-record-preview-` -> `...create-entity-record`."""
    return (node.get("type") or "").removesuffix(PREVIEW_SUFFIX)


def entity_name(detail, bindings=None):
    """v2 names it in `pathParameters.entityName`, V3 in `queryParameters.tenantEntityName`,
    V3 folder scope in `folderEntityName: "=bindings.<id>"` (the root resource=entity name binding's default)."""
    query = detail.get("queryParameters") or {}
    tenant = query.get("tenantEntityName") if query.get("entityScope") != "folder" else None
    ref = query.get("folderEntityName")
    if query.get("entityScope") == "folder" and isinstance(ref, str) and ref.startswith("=bindings."):
        tenant = next((b.get("default") for b in bindings or [] if isinstance(b, dict) and b.get("id") == ref[10:]
                       and str(b.get("resource", "")).lower() == "entity"
                       and str(b.get("propertyAttribute", "")).lower() == "name"), None)
    return detail.get("entityName") or (detail.get("pathParameters") or {}).get("entityName") or tenant
