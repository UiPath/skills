#!/usr/bin/env python3
"""Grading checks for the ontology tasks, run from the sandbox root via $REFERENCE_DIR.

    check_ontology.py artifacts <WORKDIR> <NAME>       every artifact passes `uip ont artifacts check`, no GUID
    check_ontology.py validate  <SOLUTION_DIR> <NAME>  `uip ont validate --local` is clean and the service ran
    check_ontology.py package   <SOLUTION_DIR> <NAME>  one packed zip; it holds the schema and mapping
    check_ontology.py classes   <WORKDIR> <NAME> [CLASS…] [--count N]
                                                       offline: each CLASS is declared in <NAME>.ofn, and every
                                                       declared class has rdfs:label, rdfs:comment and a property
                                                       whose domain it is; --count N pins how many are declared
    check_ontology.py relates   <SOLUTION_DIR> [FROM:TO…]
                                                       offline: each local native entity FROM depends on entity TO
                                                       (a RELATIONSHIP field); with no pairs, at least one native
                                                       entity depends on another
    check_ontology.py choiceset <SOLUTION_DIR> <CHOICE_SET> <VALUE…>
                                                       `uip df choice-sets list-values --local` lists exactly VALUEs
    check_ontology.py depends   <SOLUTION_DIR> <ENTITY> <KIND:NAME…>
                                                       offline: local native entity ENTITY depends on each resource,
                                                       by kind and name (ChoiceSet:OrderStatus, Entity:Customer)
    check_ontology.py fieldtype <SOLUTION_DIR> <ENTITY> <FIELD:TYPE…>
                                                       offline: each FIELD of the built entity has display type TYPE
                                                       (File, ChoiceSetSingle, Relationship, Basic…)
    check_ontology.py operations <SOLUTION_DIR> <NAME> <OPERATION:KIND|TERM@Class.field=VALUE|key@Class…>
                                                       offline: `uip ont operations list` shows each OPERATION with
                                                       KIND (READ, WRITE) and state current, the ontology's zip holds
                                                       <NAME>.d.ts and operations/<OPERATION>.ts, no source has an
                                                       import or an export besides the default one, the shapes file in
                                                       the zip gives Class.field each ont: TERM (filter, required,
                                                       sort, group, aggregate, writable) with VALUE among its values,
                                                       and for key@Class the mapping in the zip has a field of Class
                                                       that reads the column its s names, which filters with "="
    check_ontology.py oprun <SOLUTION_DIR> <NAME> <OPERATION> <INPUT_JSON> <RECORDS_FILE> <FIELD> <KEY_FIELD> <KEY…>
                                                       offline: a mock run of the READ OPERATION over the records in
                                                       RECORDS_FILE (in a copy of the solution, each record given a
                                                       value for its object's key field) issues a statement
                                                       whose WHERE tests FIELD and returns exactly the rows whose
                                                       KEY_FIELD is one of the KEYs

Exit 0 on pass; exit 1 prints the reason. UIP_CLI overrides the `uip` binary (a JS entry point runs with node).
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

GUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
# file-name suffix -> artifact type; `{name}` prefixes each. The CLI resolves the type from the name too.
ARTIFACTS = {
    ".ofn": "schema",
    "-mapping.yarrrml.yml": "mapping",
    "-summary.json": "summary",
    "-context.json": "context",
}
# Constraints are optional: the ontology service stores them without using them.
REQUIRED_TYPES = {"schema", "mapping"}


def uip(*args: str, cwd: Path | None = None) -> dict:
    cli = os.environ.get("UIP_CLI", "uip")
    command = ["node", cli] if cli.endswith((".js", ".mjs", ".cjs")) else [cli]
    env = {**os.environ, "UIPATH_CLI_DISABLE_VERSION_SYNC": "1"}
    result = subprocess.run([*command, *args, "--output", "json"], text=True, capture_output=True, env=env,
                            timeout=180, cwd=cwd)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        fail(f"uip {' '.join(args)}: non-JSON output (exit {result.returncode}): {result.stdout}{result.stderr}")


def fail(reason: str):
    print(f"FAIL: {reason}")
    sys.exit(1)


def field(data: dict, name: str):
    for candidate in (name, name[:1].upper() + name[1:], name[:1].lower() + name[1:]):
        if candidate in data:
            return data[candidate]
    return None


def errors(violations) -> list:
    return [v for v in violations or [] if field(v, "severity") == "ERROR"]


def artifact_files(workdir: Path, name: str) -> list[tuple[Path, str]]:
    files = []
    for suffix, kind in ARTIFACTS.items():
        path = workdir / f"{name}{suffix}"
        if path.is_file():
            files.append((path, kind))
    files += [(p, "constraints") for p in sorted(workdir.glob(f"{name}-constraints*.ttl"))]
    files += [(p, "constraints") for p in sorted(workdir.glob(f"{name}-shapes.ttl"))]
    return files


def check_artifacts(workdir: Path, name: str):
    files = artifact_files(workdir, name)
    kinds = {kind for _, kind in files}
    if not REQUIRED_TYPES <= kinds:
        fail(f"{workdir} is missing {sorted(REQUIRED_TYPES - kinds)}")
    for path, kind in files:
        if GUID.search(path.read_text()):
            fail(f"{path.name} holds a GUID; artifacts reference entities by name")
        checked = uip("ont", "artifacts", "check", str(path))
        if field(checked.get("Data") or {}, "type") not in (None, kind):
            fail(f"artifacts check resolved {path.name} as {field(checked.get('Data') or {}, 'type')}, not {kind}")
        if checked.get("Result") != "Success" or errors(field(checked.get("Data") or {}, "violations")):
            fail(f"artifacts check {path.name}: {json.dumps(checked)[:2000]}")
    print(f"OK: {len(files)} artifacts pass `uip ont artifacts check`")


def check_validate(solution: Path, name: str):
    payload = uip("ont", "validate", "--local", "--solution-folder", str(solution))
    entries = [e for e in payload.get("Data") or [] if isinstance(e, dict) and field(e, "name") == name]
    if payload.get("Result") != "Success" or len(entries) != 1:
        fail(f"validate: {json.dumps(payload)[:2000]}")
    if errors(field(entries[0], "violations")) or field(entries[0], "serviceValidation") != "Done":
        fail(f"validate not clean: {json.dumps(entries[0])[:2000]}")
    print("OK: validate is clean and the service validated")


def check_package(solution: Path, name: str):
    packages = sorted((solution / "out").glob("*.zip"))
    if len(packages) != 1:
        fail(f"expected one package in {solution / 'out'}, found {[p.name for p in packages]}")
    listed = uip("ont", "files", "list", name, "--package", str(packages[0]))
    artifacts = field(listed.get("Data") or {}, "artifacts") or []
    kinds = {field(a, "type") for a in artifacts}
    if listed.get("Result") != "Success" or not REQUIRED_TYPES <= kinds:
        fail(f"files list --package: {json.dumps(listed)[:2000]}")
    print(f"OK: {packages[0].name} holds {len(artifacts)} ontology files")


def schema_term(name: str) -> str:
    """A class or property as written in the schema: `:X` or the full `<…#X>` IRI."""
    return r"(?::|<https://ontology\.uipath\.com/" + re.escape(name) + r"#)([A-Za-z_][\w.-]*)>?"


def check_classes(workdir: Path, name: str, expected: list[str], count: int | None):
    schema_path = workdir / f"{name}.ofn"
    if not schema_path.is_file():
        fail(f"{schema_path.name} does not exist in {workdir}")
    schema = schema_path.read_text()
    term = schema_term(name)
    declared = re.findall(r"Declaration\(\s*Class\(\s*" + term + r"\s*\)\s*\)", schema)
    if not declared:
        fail(f"{schema_path.name} declares no class")
    for cls in expected:
        if cls not in declared:
            fail(f"{cls} is not declared: no Declaration(Class(:{cls})) in {schema_path.name}")
    if count is not None and len(set(declared)) != count:
        fail(f"expected {count} classes, found {len(set(declared))}: {sorted(set(declared))}")
    domains = set(re.findall(r"(?:Data|Object)PropertyDomain\(\s*" + term + r"\s+" + term + r"\s*\)", schema))
    domain_classes = {cls for _, cls in domains}
    for cls in sorted(set(declared)):
        for annotation in ("rdfs:label", "rdfs:comment"):
            if not re.search(r"AnnotationAssertion\(\s*" + annotation + r"\s+(?::|<[^>]*#)" + re.escape(cls) + r">?\s",
                             schema):
                fail(f"{cls} has no {annotation}")
        if cls not in domain_classes:
            fail(f"{cls} is not the domain of any property")
    print(f"OK: {len(set(declared))} classes declared, each labelled, commented and a property domain: "
          f"{', '.join(sorted(set(declared)))}")


def native_entity_dependencies(solution: Path) -> dict[str, set[str]]:
    """Each local native entity's name -> the entity names its resource depends on."""
    folder = solution / "resources" / "solution_folder" / "entity" / "native"
    found = {}
    for path in sorted(folder.glob("*.json")):
        resource = json.loads(path.read_text()).get("resource") or {}
        found[path.stem] = {d.get("name") for d in resource.get("dependencies") or []
                            if str(d.get("kind", "")).lower() == "entity"}
    if not found:
        fail(f"no local native entity under {folder}")
    return found


def check_relates(solution: Path, pairs: list[str]):
    deps = native_entity_dependencies(solution)
    if not pairs:
        linked = sorted(f"{e}->{t}" for e, targets in deps.items() for t in targets if t in deps and t != e)
        if not linked:
            fail(f"no native entity depends on another: {json.dumps({e: sorted(t) for e, t in deps.items()})}")
        print(f"OK: {', '.join(linked)}")
        return
    for pair in pairs:
        source, _, target = pair.partition(":")
        if not target:
            fail(__doc__)
        if source not in deps:
            fail(f"{source} is not a local native entity: {sorted(deps)}")
        if target not in deps[source]:
            fail(f"{source} does not depend on {target}: {sorted(deps[source])}")
    print(f"OK: {', '.join(pairs)}")


def native_entity_resource(solution: Path, entity: str) -> dict:
    path = solution / "resources" / "solution_folder" / "entity" / "native" / f"{entity}.json"
    if not path.is_file():
        fail(f"{entity} is not a local native entity: {path} does not exist")
    return json.loads(path.read_text()).get("resource") or {}


def check_depends(solution: Path, entity: str, wanted: list[str]):
    have = {(str(d.get("kind", "")).lower(), d.get("name"))
            for d in native_entity_resource(solution, entity).get("dependencies") or []}
    for item in wanted:
        kind, _, name = item.partition(":")
        if not name:
            fail(__doc__)
        if (kind.lower(), name) not in have:
            fail(f"{entity} does not depend on {item}: {sorted(f'{k}:{n}' for k, n in have)}")
    print(f"OK: {entity} depends on {', '.join(wanted)}")


def check_fieldtype(solution: Path, entity: str, wanted: list[str]):
    spec = native_entity_resource(solution, entity).get("spec") or {}
    try:
        fields = json.loads(spec.get("resourceJson") or "{}").get("Fields") or []
    except json.JSONDecodeError as error:
        fail(f"{entity}: spec.resourceJson is not JSON: {error}")
    types = {f.get("Name"): str(f.get("FieldDisplayType", "")) for f in fields}
    for item in wanted:
        name, _, expected = item.partition(":")
        if not expected:
            fail(__doc__)
        if name not in types:
            fail(f"{entity} has no field {name}: {sorted(n for n in types if n)}")
        if types[name].lower() != expected.lower():
            fail(f"{entity}.{name} has display type {types[name]}, expected {expected}")
    print(f"OK: {entity} fields {', '.join(wanted)}")


def check_choiceset(solution: Path, choice_set: str, expected: list[str]):
    listed = uip("df", "choice-sets", "list-values", choice_set, "--local", cwd=solution)
    values = field(listed.get("Data") or {}, "values") or []
    names = sorted(field(v, "name") for v in values)
    if listed.get("Result") != "Success" or names != sorted(expected):
        fail(f"{choice_set} values {names}, expected {sorted(expected)}: {json.dumps(listed)[:2000]}")
    print(f"OK: {choice_set} holds {', '.join(expected)}")


def shape_terms(shapes: str) -> dict[str, dict[str, set[str]]]:
    """The values of each `ont:` term by `Class.field`, from the property blocks of a shapes file:
    `sh:property [ sh:path :SalesOrder.status ; ont:filter ( "=" "IN" ) ]`.

    `ont:` is the platform namespace `https://ontology.uipath.com/ont#`, written with the prefix or in full."""
    found: dict[str, dict[str, set[str]]] = {}
    for block in re.findall(r"\[([^\[\]]*)\]", shapes):
        path = re.search(r"sh:path\s+(?:[\w-]*:|<[^>]*#)([A-Za-z_][\w.-]*?)>?\s*(?:;|$)", block)
        if path is None:
            continue
        terms = found.setdefault(path.group(1), {})
        for term, value in re.findall(r"(?:\bont:|<https://ontology\.uipath\.com/ont#)(\w+)>?\s+(\([^)]*\)|[^\s;]+)",
                                      block):
            terms.setdefault(term, set()).update(re.findall(r'"([^"]*)"', value) or [value])
    return found


def mapping_keys(mapping: str) -> dict[str, str]:
    """Each mapped class's key field: the field whose `po` entry reads the one column its `s` names."""
    keys: dict[str, str] = {}
    for cls, block in re.findall(r"^  ([A-Za-z_][\w-]*):[ \t]*\n((?:(?:    .*)?\n)*)", mapping + "\n", re.M):
        subject = re.search(r"^    s:\s*\S*?((?:\$\(\w+\)[^\s$]*)+)\s*$", block, re.M)
        columns = re.findall(r"\$\((\w+)\)", subject.group(1)) if subject else []
        if len(columns) != 1:
            continue
        read = re.search(r"\[\s*\S*?" + re.escape(cls) + r"\.([\w-]+)\s*,\s*\$\(" + columns[0] + r"\)\s*[,\]]", block)
        if read:
            keys[cls] = read.group(1)
    return keys


def zip_texts(solution: Path, name: str) -> tuple[Path, dict[str, str]]:
    """The ontology's one zip under resources/files/ontology, and the text of each entry."""
    zips = sorted((solution / "resources/files/ontology").glob(f"{name}*.zip"))
    if len(zips) != 1:
        fail(f"expected one {name} zip under resources/files/ontology, found {[z.name for z in zips]}")
    with zipfile.ZipFile(zips[0]) as z:
        return zips[0], {n: z.read(n).decode(errors="replace") for n in z.namelist()}


def check_operations(solution: Path, name: str, wanted: list[str]):
    listed = uip("ont", "operations", "list", "--ontology", name, "--local", "--solution-folder", str(solution))
    rows = {field(r, "name"): r for r in listed.get("Data") or [] if isinstance(r, dict)}
    if listed.get("Result") != "Success":
        fail(f"operations list: {json.dumps(listed)[:2000]}")
    path, texts = zip_texts(solution, name)
    entries = set(texts)
    shapes = next((texts[n] for n in sorted(entries) if n.endswith("-shapes.ttl")), "")
    mapping = next((texts[n] for n in sorted(entries) if n.endswith((".yarrrml.yml", ".yarrrml.yaml"))), "")
    if f"{name}.d.ts" not in entries:
        fail(f"{path.name} has no {name}.d.ts: {sorted(entries)}")
    annotations = [w for w in wanted if "@" in w]
    wanted = [w for w in wanted if "@" not in w]
    for item in wanted:
        operation, _, kind = item.partition(":")
        row = rows.get(operation)
        if row is None or field(row, "kind") != kind or field(row, "state") != "current":
            fail(f"{operation}: expected {kind} and state current, got {row}")
        if f"operations/{operation}.ts" not in entries:
            fail(f"{path.name} has no operations/{operation}.ts: {sorted(entries)}")
    for source in sorted((solution / "ontology" / name / "operations").glob("*.ts")):
        text = source.read_text()
        for line in re.findall(r"^\s*import\b.*$", text, re.M):
            fail(f"{source.name} has an import, which an operation refuses: {line.strip()}")
        for line in re.findall(r"^\s*export\s+(?!default\b).*$", text, re.M):
            fail(f"{source.name} exports more than the default operation: {line.strip()}")
    terms = shape_terms(shapes)
    keys = mapping_keys(mapping)
    for item in annotations:
        term, _, rest = item.partition("@")
        if term == "key":
            key = keys.get(rest)
            if key is None:
                fail(f"the mapping in the zip gives {rest} no key: no field reads the column its s names")
            if "=" not in terms.get(f"{rest}.{key}", {}).get("filter", set()):
                fail(f'the shapes file in the zip gives the key {rest}.{key} no ont:filter with "="')
            continue
        target, _, value = rest.partition("=")
        if value not in terms.get(target, {}).get(term, set()):
            fail(f"the shapes file in the zip has no ont:{term} with {value} on {target}")
    print(f"OK: {', '.join(wanted)} are current and packaged in {path.name}"
          + (f"; the shapes file and mapping give {', '.join(annotations)}" if annotations else ""))


def where_clause(sql: str) -> str:
    """The text of a statement's WHERE, up to its ORDER BY, GROUP BY or LIMIT; empty when it has none."""
    found = re.search(r"\bwhere\b(.*?)(?=\border\s+by\b|\bgroup\s+by\b|\blimit\b|$)", sql, re.I | re.S)
    return found.group(1) if found else ""


def check_oprun(solution: Path, name: str, operation: str, input_json: str, records: Path, column: str,
                key_field: str, expected: list[str]):
    try:
        json.loads(input_json)
        json.loads(records.read_text())
    except (OSError, json.JSONDecodeError) as error:
        fail(f"input or records are not valid JSON: {error}")
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / solution.name
        shutil.copytree(solution, copy)
        workspace = copy / "ontology" / name
        if not workspace.is_dir():
            fail(f"{workspace} does not exist")
        rows = json.loads(records.read_text())
        mapping = ""
        if list((copy / "resources/files/ontology").glob(f"{name}*.zip")):
            mapping = next((t for n, t in zip_texts(copy, name)[1].items()
                            if n.endswith((".yarrrml.yml", ".yarrrml.yaml"))), "")
        keys = mapping_keys(mapping)
        for cls, key in keys.items():
            for index, row in enumerate(rows.get(cls) or [], start=1):
                if isinstance(row, dict):
                    row.setdefault(key, f"{cls}-{index}")
        (workspace / "sample-records.json").write_text(json.dumps(rows))
        run = uip("ont", "operations", "run", operation, "--ontology", name, "--local", "--solution-folder", str(copy),
                  "--input", input_json)
    data = run.get("Data") or {}
    if run.get("Result") != "Success":
        fail(f"operations run {operation}: {json.dumps(run)[:2000]}")
    statements = [s for s in field(data, "statements") or [] if isinstance(s, dict)]
    if not any(re.search(rf"\b{re.escape(column)}\b", where_clause(str(field(s, "sql") or ""))) for s in statements):
        fail(f"no statement of {operation} filters on {column} in its WHERE: {json.dumps(statements)[:2000]}")
    result = field(data, "result")
    if not isinstance(result, list):
        fail(f"{operation} did not return rows: {json.dumps(result)[:1000]}")
    got = sorted(str(field(r, key_field)) for r in result if isinstance(r, dict))
    if got != sorted(expected):
        fail(f"{operation} {input_json} returned {key_field} {got}, expected {sorted(expected)}")
    print(f"OK: {operation} {input_json} filters on {column} and returns {key_field} {', '.join(got)}")


def main():
    if sys.argv[1:2] == ["oprun"]:
        if len(sys.argv) < 10:
            fail(__doc__)
        solution, name, operation, input_json, records, column, key_field = sys.argv[2:9]
        check_oprun(Path(solution).resolve(), name, operation, input_json, Path(records).resolve(), column,
                    key_field, sys.argv[9:])
        return
    if len(sys.argv) >= 5 and sys.argv[1] == "operations":
        check_operations(Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4:])
        return
    if len(sys.argv) >= 4 and sys.argv[1] == "classes":
        folder, name, rest = Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4:]
        count = None
        if "--count" in rest:
            at = rest.index("--count")
            if at + 1 >= len(rest) or not rest[at + 1].isdigit():
                fail(__doc__)
            count = int(rest[at + 1])
            rest = rest[:at] + rest[at + 2:]
        check_classes(folder, name, rest, count)
        return
    if len(sys.argv) >= 3 and sys.argv[1] == "relates":
        check_relates(Path(sys.argv[2]).resolve(), sys.argv[3:])
        return
    if len(sys.argv) >= 5 and sys.argv[1] == "choiceset":
        check_choiceset(Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4:])
        return
    if len(sys.argv) >= 5 and sys.argv[1] in ("depends", "fieldtype"):
        check = check_depends if sys.argv[1] == "depends" else check_fieldtype
        check(Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4:])
        return
    if len(sys.argv) != 4 or sys.argv[1] not in ("artifacts", "validate", "package"):
        fail(__doc__)
    command, folder, name = sys.argv[1], Path(sys.argv[2]).resolve(), sys.argv[3]
    if not folder.is_dir():
        fail(f"{folder} does not exist")
    {"artifacts": check_artifacts, "validate": check_validate, "package": check_package}[command](folder, name)


if __name__ == "__main__":
    main()
