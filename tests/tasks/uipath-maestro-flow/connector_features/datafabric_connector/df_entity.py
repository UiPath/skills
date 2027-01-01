"""What every Data Fabric connector checker reads off a node: its operation
type and the tenant entity its `detail` names."""

PREVIEW_SUFFIX = "-preview-"


def plain_type(node):
    """`node.type` without alpha's `-preview-` V3 suffix: `...create-entity-record-preview-` -> `...create-entity-record`."""
    return (node.get("type") or "").removesuffix(PREVIEW_SUFFIX)


def is_v3(detail):
    """The node runs the V3 operation: `detail.objectName` ends `_V3` (the operation key is plain on GA, `-preview-` on alpha, and on alpha the plain key is the v2 operation)."""
    return str(detail.get("objectName") or "").endswith("_V3")


def entity_name(detail):
    """v2 names it in `pathParameters.entityName`, V3 in `queryParameters.tenantEntityName`."""
    query = detail.get("queryParameters") or {}
    tenant = query.get("tenantEntityName") if query.get("entityScope") != "folder" else None
    return detail.get("entityName") or (detail.get("pathParameters") or {}).get("entityName") or tenant
