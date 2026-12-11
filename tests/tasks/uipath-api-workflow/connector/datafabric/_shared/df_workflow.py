"""Read the Data Fabric activities of an API workflow for the datafabric graders.

An API workflow keeps every activity as a single-key object in a `do` array,
nested under Sequence / If / ForEach / TryCatch wrappers. A Data Fabric
activity is one whose `call` is `UiPath.IntSvc` (or, for a trigger,
`UiPath.IntSvcEvent`) and whose `with.connector` is
`uipath-uipath-dataservice`. Its operation is read off the essential
configuration's `objectName` (`CreateEntityRecord_V3`, ...) or the trigger's
`with.eventType` (`trigger_created` / `trigger_updated`), its entity off
`with.queryParameters` (`tenantEntityName` / `folderEntityName`), and its
output bucket off `export.as` (`"<bucket>": $output`).

Graders import this module; it is staged through `reference.directory: ..`
and never mounted into the agent's sandbox.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from dataclasses import dataclass, field

DF_CONNECTOR = "uipath-uipath-dataservice"

# objectName prefix (any catalog spelling) -> operation, matched with startswith.
_OPERATIONS = [
    ("QueryMultipleEntityRecords", "query_multiple"),
    ("QueryEntityRecords", "query"),
    ("CreateEntityRecord", "create"),
    ("GetEntityRecord", "get"),
    ("UpdateEntityRecord", "update"),
    ("DeleteEntityRecord", "delete"),
    ("UploadFileToRecordField", "upload_file"),
    ("DownloadFileFromRecordField", "download_file"),
    ("DeleteFileFromRecordField", "delete_file"),
]

_EXPORT_KEY = re.compile(r'"([^"]+)"\s*:\s*\$output')


_INVENTORY: list[str] = []
_CANDIDATES: list[str] = []


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    for line in _CANDIDATES:
        print(line)
    if _INVENTORY:
        print("Activities found:")
        for line in _INVENTORY:
            print(f"  {line}")
    sys.exit(1)


def ok(message: str) -> None:
    print(f"OK: {message}")
    sys.exit(0)


def _rank(path: str) -> tuple:
    """Sort key among same-named projects: the one with Data Fabric
    activities first, then one inside a solution, then the shortest path."""
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        text = ""
    folder, in_solution = os.path.dirname(os.path.abspath(path)), False
    while True:
        if glob.glob(os.path.join(folder, "*.uipx")):
            in_solution = True
            break
        parent = os.path.dirname(folder)
        if parent == folder or not parent.startswith(os.path.abspath(".")):
            break
        folder = parent
    return (DF_CONNECTOR not in text, not in_solution, len(path))


def find_workflow(project: str | None = None) -> str:
    """The project's Workflow.json; never a bare one at the workspace root."""
    candidates = [
        p
        for p in glob.glob("**/Workflow.json", recursive=True)
        if os.path.dirname(p) not in ("", ".")
        and "node_modules" not in p.split(os.sep)
        and not any(part.startswith(".") for part in p.split(os.sep)[:-1])
    ]
    if project:
        named = [p for p in candidates if os.path.basename(os.path.dirname(p)) == project]
        if named:
            chosen = sorted(named, key=_rank)[0]
            if len(named) > 1:
                _CANDIDATES[:] = [f"graded {chosen}; other {project}/Workflow.json: {[p for p in named if p != chosen]}"]
            return chosen
        fail(f"no {project}/Workflow.json found (saw: {candidates or 'none'})")
    if not candidates:
        fail("no Workflow.json found inside a project folder")
    return sorted(candidates, key=len)[0]


def load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        fail(f"{path} is not readable JSON: {exc}")
    return {}


def _config_state(body: dict) -> str:
    raw = (body.get("metadata") or {}).get("configuration")
    if raw is None:
        return "missing"
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return f"unparseable string ({raw[:60]!r})"
    if not isinstance(raw, dict):
        return f"a {type(raw).__name__}"
    essential = raw.get("essentialConfiguration")
    if not isinstance(essential, dict):
        return f"no essentialConfiguration (keys {sorted(raw)[:6]})"
    return "ok"


def _essential(body: dict) -> dict:
    raw = (body.get("metadata") or {}).get("configuration")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    if not isinstance(raw, dict):
        return {}
    return raw.get("essentialConfiguration") or {}


@dataclass
class Activity:
    slot: str
    body: dict
    order: int
    object_name: str = ""
    operation: str = ""
    bucket: str = ""
    with_: dict = field(default_factory=dict)

    @property
    def query(self) -> dict:
        value = self.with_.get("queryParameters")
        return value if isinstance(value, dict) else {}

    @property
    def body_params(self) -> dict:
        value = self.with_.get("bodyParameters")
        return value if isinstance(value, dict) else {}

    @property
    def entity(self) -> str | None:
        q = self.query
        return q.get("tenantEntityName") or q.get("folderEntityName")

    @property
    def is_trigger(self) -> bool:
        return self.body.get("call") == "UiPath.IntSvcEvent"

    @property
    def essential(self) -> dict:
        return _essential(self.body)

    @property
    def is_v3(self) -> bool:
        return self.object_name.endswith("_V3")


def walk_activities(workflow: dict) -> list[Activity]:
    """Every activity with a `call`, in document order."""
    found: list[Activity] = []

    def visit(node, key=None):
        if isinstance(node, dict):
            if key is not None and isinstance(node.get("call"), str):
                found.append(Activity(slot=key, body=node, order=len(found)))
            for k, v in node.items():
                visit(v, k)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    for step in workflow.get("do") or []:
        visit(step)
    return found


def data_fabric_activities(workflow: dict) -> list[Activity]:
    result = []
    every = list(walk_activities(workflow))
    for act in every:
        with_ = act.body.get("with") if isinstance(act.body.get("with"), dict) else {}
        if act.body.get("call") not in ("UiPath.IntSvc", "UiPath.IntSvcEvent"):
            continue
        if with_.get("connector") != DF_CONNECTOR:
            continue
        essential = _essential(act.body)
        instance = essential.get("instanceParameters") or {}
        act.object_name = str(
            essential.get("objectName") or instance.get("objectName") or with_.get("objectName") or ""
        )
        if act.body.get("call") == "UiPath.IntSvcEvent":
            event = str(with_.get("eventType") or instance.get("eventOperation") or "")
            act.operation = {"CREATED_V3": "trigger_created", "UPDATED_V3": "trigger_updated"}.get(event, "trigger")
        else:
            act.operation = next(
                (op for prefix, op in _OPERATIONS if act.object_name.startswith(prefix)), ""
            )
        export = (act.body.get("export") or {}).get("as")
        match = _EXPORT_KEY.search(export) if isinstance(export, str) else None
        act.bucket = match.group(1) if match else ""
        act.with_ = with_
        result.append(act)
    _INVENTORY[:] = []
    paths = _slot_paths(workflow)
    for text, sets, exports in _derivations(workflow):
        if sets:
            _INVENTORY.append(f"assign {sorted(sets)} = {text[:220]}")
    for a in every:
        with_ = a.body.get("with") if isinstance(a.body.get("with"), dict) else {}
        meta = a.body.get("metadata") if isinstance(a.body.get("metadata"), dict) else {}
        line = f"{a.slot}: call={a.body.get('call') or meta.get('activityType')!r} in={paths.get(a.slot, '?')}"
        if a.body.get("then"):
            line += f" then={a.body.get('then')!r}"
        if with_.get("connector"):
            line += f" connector={with_.get('connector')!r} endpoint={with_.get('endpoint')!r} config={_config_state(a.body)}"
        if a in result:
            line += (
                f" objectName={a.object_name or '?'} op={a.operation or '?'} entity={a.entity!r}"
                f" scope={a.query.get('entityScope')!r} recordId={a.query.get('recordId')!r} bucket={a.bucket!r}"
                f" saved={a.essential.get('savedResourceSelections')!r}"
            )
            if not a.object_name:
                instance = a.essential.get("instanceParameters") or {}
                line += (
                    f"\n      no objectName: essentialConfiguration keys={sorted(a.essential)}"
                    f" instanceParameters={json.dumps(instance)[:300]}"
                )
            params = {k: v for k, v in a.query.items() if k not in ("entityScope", "tenantEntityName", "folderEntityName", "folderEntityName_folderKey", "recordId")}
            line += f"\n      query={json.dumps(params)[:300]} body={json.dumps(a.body_params)[:300]}"
        _INVENTORY.append(line)
    return result


def by_operation(activities: list[Activity], operation: str, entity: str | None = None) -> list[Activity]:
    return [
        a
        for a in activities
        if a.operation == operation and (entity is None or a.entity == entity)
    ]


def is_expression(value) -> bool:
    return isinstance(value, str) and "${" in value


def _derivations(workflow: dict) -> list[tuple[str, set[str], set[str]]]:
    """(source text, variables it sets, output buckets it exports) per derivation.

    Each key an Assign sets is its own derivation, from that key's expression
    only. Any other activity with an `export.as` of the `"<bucket>": $output`
    shape exports that bucket, from its definition without export and
    metadata, so a JavaScript activity's code counts.
    """
    found: list[tuple[str, set[str], set[str]]] = []

    def visit(node):
        if isinstance(node, dict):
            for value in node.values():
                if isinstance(value, dict) and (isinstance(value.get("call"), str) or "set" in value or "run" in value):
                    meta = value.get("metadata") if isinstance(value.get("metadata"), dict) else {}
                    body = {k: v for k, v in value.items() if k not in ("export", "metadata", "do")}
                    if meta.get("activityType") == "Assign" and isinstance(value.get("set"), dict):
                        for name, expr in value["set"].items():
                            found.append((json.dumps(expr), {name}, set()))
                    else:
                        export = (value.get("export") or {}).get("as")
                        match = _EXPORT_KEY.search(export) if isinstance(export, str) else None
                        if match:
                            found.append((json.dumps(body), set(), {match.group(1)}))
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(workflow.get("do") or [])
    return found


def _mentions_bucket(text: str, bucket: str) -> bool:
    escaped = re.escape(bucket)
    return bool(
        re.search(rf"outputs\??\.{escaped}\b", text)
        or re.search(rf"outputs\??\.?\[\s*\\?['\"]{escaped}\\?['\"]\s*\]", text)
    )


def _mentions_variable(text: str, name: str) -> bool:
    return bool(re.search(rf"variables\??\.{re.escape(name)}\b", text))


def _previous_sibling(workflow: dict, slot: str) -> str | None:
    """The slot run just before `slot` in the same `do` list, if any."""
    def visit(node):
        if isinstance(node, dict):
            for value in node.values():
                hit = visit(value)
                if hit is not None:
                    return hit
        elif isinstance(node, list):
            keys = [next(iter(item)) for item in node if isinstance(item, dict) and len(item) == 1]
            if slot in keys:
                index = keys.index(slot)
                return keys[index - 1] if index > 0 else ""
            for item in node:
                hit = visit(item)
                if hit is not None:
                    return hit
        return None

    hit = visit(workflow.get("do") or [])
    return hit or None


def _reads_other_field(text: str, buckets: set, field: str) -> bool:
    """True when `text` reads `.content.<x>` of one of `buckets` and never `.content.<field>`."""
    seen = []
    for b in buckets:
        seen += re.findall(rf"outputs\??\.{re.escape(b)}\??\.content\??\.(\w+)", text)
    return bool(seen) and field not in seen


def _reads_wrong_field(text: str, derivations, variables: set, outputs: set, bucket: str, field: str) -> bool:
    """True when `text`, or a derivation that feeds it, reads `.content.<x>` of
    `bucket` and never `.content.<field>`. Only derivations `text` depends on
    count, followed backwards; an unrelated Assign reading another field does not."""
    if _reads_other_field(text, outputs, field):
        return True
    needed = {v for v in variables if _mentions_variable(text, v)} | {b for b in outputs if b != bucket and _mentions_bucket(text, b)}
    seen: set[str] = set()
    while needed - seen:
        seen |= needed
        for t, sets, exports in derivations:
            if (sets | exports) & needed:
                if _reads_other_field(t, {bucket}, field):
                    return True
                needed = needed | {v for v in variables if _mentions_variable(t, v)} | {b for b in outputs if b != bucket and _mentions_bucket(t, b)}
    return False


def references_output(workflow: dict, value, bucket: str, slot: str | None = None, field: str | None = None) -> bool:
    """True when `value` reads activity output `bucket`, directly or through
    anything derived from it: variables an Assign sets from it, the output of
    a JavaScript (or any) activity whose definition reads it, at any depth.
    With `slot`, `$input` also counts when the activity just before `slot`
    is `bucket`'s activity or derives from it. With `field`, a read of
    `.content.<other>` of the output (e.g. `id` for `Id`) does not count."""
    if not bucket or not is_expression(value):
        return False
    outputs, variables = {bucket}, set()
    derivations = _derivations(workflow)
    changed = True
    while changed:
        changed = False
        for text, sets, exports in derivations:
            if (sets | exports) <= (variables | outputs):
                continue
            if any(_mentions_bucket(text, b) for b in outputs) or any(_mentions_variable(text, v) for v in variables):
                if not sets <= variables or not exports <= outputs:
                    variables |= sets
                    outputs |= exports
                    changed = True
    text = str(value)
    if field and _reads_wrong_field(text, derivations, variables, outputs, bucket, field):
        return False
    if any(_mentions_bucket(text, b) for b in outputs) or any(_mentions_variable(text, v) for v in variables):
        return True
    if slot and re.search(r"\$input\b(?!\w)", text):
        previous = _previous_sibling(workflow, slot)
        if previous:
            for act in walk_activities(workflow):
                if act.slot == previous:
                    export = (act.body.get("export") or {}).get("as")
                    match = _EXPORT_KEY.search(export) if isinstance(export, str) else None
                    if match and match.group(1) in outputs:
                        return True
    return False


def slots_inside_try(workflow: dict) -> set[str]:
    """Slots of the activities nested under any Try/Catch `try` block."""
    inside: set[str] = set()

    def visit(node, in_try: bool):
        if isinstance(node, dict):
            for key, value in node.items():
                if in_try and isinstance(value, dict) and isinstance(value.get("call"), str):
                    inside.add(key)
                visit(value, in_try or key == "try")
        elif isinstance(node, list):
            for item in node:
                visit(item, in_try)

    visit(workflow.get("do") or [], False)
    return inside


def response_text(workflow: dict) -> str:
    """Every Response activity's `response`, joined, for output-mapping checks."""
    texts = []

    def visit(node):
        if isinstance(node, dict):
            meta = node.get("metadata") if isinstance(node.get("metadata"), dict) else {}
            if meta.get("activityType") == "Response":
                texts.append(json.dumps(node.get("response")))
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(workflow.get("do") or [])
    return "\n".join(texts)


def as_number(value):
    """A literal number (or numeric string); None for anything else."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def load_bindings(workflow_path: str) -> list[dict]:
    """The `resources` of the `bindings_v2.json` beside a Workflow.json; [] when absent."""
    path = os.path.join(os.path.dirname(workflow_path), "bindings_v2.json")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh).get("resources") or []
    except (OSError, ValueError):
        return []


_FIXTURE_NAMES = {
    "picker_entity.json": "SkillPickerEvalEntity",
    "picker_entity_join.json": "SkillPickerEvalJoinEntity",
    "folder_eval_entity.json": "ApiwfFolderEvalEntity",
}


def picker_entity(name: str = "picker_entity.json") -> dict:
    """A folder entity `ensure_folder_entity.py` recorded in pre_run, in
    `_setup/<name>`. The file sits in the agent's workspace, so its entity
    name must match the fixture the task names."""
    path = os.path.join("_setup", name)
    if not os.path.exists(path):
        fail(f"{path} missing; the pre_run folder-entity setup did not run")
    with open(path, encoding="utf-8") as fh:
        entity = json.load(fh)
    expected = _FIXTURE_NAMES.get(name)
    if expected and entity.get("name") != expected:
        fail(f"{path} names {entity.get('name')!r}, not the fixture {expected!r}")
    return entity


def solution_root(workflow_path: str) -> str | None:
    """The nearest folder above the project that holds a `.uipx`."""
    folder = os.path.dirname(os.path.abspath(workflow_path))
    while True:
        if glob.glob(os.path.join(folder, "*.uipx")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def _slot_paths(workflow: dict) -> dict[str, str]:
    """slot -> the chain of containing slot keys, e.g. 'Sequence_1 > Do_While_1#Body'."""
    paths: dict[str, str] = {}

    def visit(node, chain: list[str]):
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(value, dict) and isinstance(value.get("call"), str):
                    paths[key] = " > ".join(chain) or "(root)"
                nested = chain + [key] if isinstance(value, (dict, list)) and key not in ("with", "metadata", "export", "output", "set") else chain
                visit(value, nested if key not in ("do",) else chain)
        elif isinstance(node, list):
            for item in node:
                visit(item, chain)

    visit(workflow.get("do") or [], [])
    return paths


def slots_inside_loop(workflow: dict) -> set[str]:
    """Slots of the activities nested under a ForEach / DoWhile `#Body`."""
    inside: set[str] = set()

    def visit(node, in_loop: bool):
        if isinstance(node, dict):
            for key, value in node.items():
                if in_loop and isinstance(value, dict) and isinstance(value.get("call"), str):
                    inside.add(key)
                visit(value, in_loop or str(key).endswith("#Body"))
        elif isinstance(node, list):
            for item in node:
                visit(item, in_loop)

    visit(workflow.get("do") or [], False)
    return inside


def folder_scope_problems(a: "Activity", entity: dict, picker: str = "folderEntityName") -> list[str]:
    """Problems with an activity's folder-entity scope on `picker`: scope, name,
    folder key, and the picker's resource key in `savedResourceSelections`."""
    q = a.query
    problems = []
    if q.get("entityScope") != "folder":
        problems.append(f"{a.slot} entityScope={q.get('entityScope')!r}, want 'folder'")
    if q.get(picker) != entity["name"]:
        problems.append(f"{a.slot} {picker}={q.get(picker)!r}, want {entity['name']!r}")
    if q.get(f"{picker}_folderKey") != entity["folderKey"]:
        problems.append(f"{a.slot} {picker}_folderKey={q.get(f'{picker}_folderKey')!r}, want the folder's key")
    if (a.essential.get("savedResourceSelections") or {}).get(picker) != entity["key"]:
        problems.append(f"{a.slot} savedResourceSelections does not pick {entity['name']}'s key on {picker}")
    return problems


def derivations(workflow: dict) -> list[tuple[str, set[str], set[str]]]:
    """Public view of `_derivations`: (source text, variables set, buckets exported)."""
    return _derivations(workflow)
