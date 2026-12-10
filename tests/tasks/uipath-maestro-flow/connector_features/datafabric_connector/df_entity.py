"""The tenant entity a Data Fabric connector node's `detail` names: v2 in
`pathParameters.entityName`, V3 in `queryParameters.tenantEntityName`."""


def entity_name(detail):
    query = detail.get("queryParameters") or {}
    tenant = query.get("tenantEntityName") if query.get("entityScope") != "folder" else None
    return detail.get("entityName") or (detail.get("pathParameters") or {}).get("entityName") or tenant
