#!/usr/bin/env python3
"""Shared XML checks for uipath-maestro-bpmn eval tasks."""

from __future__ import annotations

import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, TypeVar

_PathLike = TypeVar("_PathLike", str, Path)

NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
    "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "uipath": "http://uipath.org/schema/bpmn",
}


def fail(message: str) -> None:
    sys.exit(f"FAIL: {message}")


_VARS_EXPRESSION = re.compile(r"=(?:js:)?vars\.([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)", re.ASCII)


def vars_ref(value: str | None, *, fields: bool = False) -> str | None:
    """The variable a mapping value reads, for ``=vars.<id>`` or ``=js:vars.<id>``.

    The canvas treats the two spellings as the same read of one variable, and the
    skill writes the ``=js:`` form. ``None`` for anything else, including a larger
    script (``=js:vars.a + 1``) or a field read (``=vars.a.b``) unless ``fields``
    is set, in which case the dotted path after ``vars.`` is returned.
    """
    match = _VARS_EXPRESSION.fullmatch((value or "").strip())
    if match is None:
        return None
    path = match.group(1)
    return path if fields or "." not in path else None


def _project_files(paths: Iterable[_PathLike]) -> list[_PathLike]:
    """The subset of ``paths`` that sit beside a ``project.uiproj``.

    The single definition of "this is the real project file, not a stray draft
    copy or fixture", shared by :func:`find_bpmn_file` and
    :func:`resolve_project`. Items are returned as they were passed in, so a
    caller working in ``str`` keeps its ``str``.
    """
    return [p for p in paths if (Path(p).parent / "project.uiproj").is_file()]


def entry_point_files(project_dir: Path) -> list[Path] | None:
    """The ``.bpmn`` files ``entry-points.json`` names in ``project_dir``.

    ``filePath`` is written as ``/content/<file>.bpmn#<start-event-id>``;
    the ``/content/`` prefix and the ``#…`` suffix are stripped. Returns
    ``None`` when the project has no ``entry-points.json`` yet (``refresh``
    has not run), so a caller can fall back to every project file. A BPMN
    project can hold several ``.bpmn`` files and only the entry points run:
    smoke run 36357685718 left the graded shape in a non-entry file beside an
    empty scaffold that was the only entry point.
    """
    manifest = Path(project_dir) / "entry-points.json"
    if not manifest.is_file():
        return None
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out: list[Path] = []
    for ep in data.get("entryPoints") or []:
        file_path = str(ep.get("filePath") or "").split("#", 1)[0]
        name = Path(file_path.removeprefix("/content/")).name
        if name:
            out.append(Path(project_dir) / name)
    return out


# Scratch files the brownfield pipeline and agents leave beside the real artifact.
# `decompile` -> `compile -o X.baseline.bpmn` -> edit -> `compile -o X.edited.bpmn` ->
# `merge` writes the first two and often `X.merged.bpmn`, and an agent that keeps the
# untouched input around names it `X.original.bpmn`. `X.baseline.bpmn` sorts first and
# still holds the UNEDITED process, so a grader that took the first match failed seven
# correct edits in one run (builder-sdk#1871). None of these suffixes is ever the file a
# task names, and no task ships one as a fixture.
SCRATCH_SUFFIXES = (".baseline.bpmn", ".edited.bpmn", ".merged.bpmn", ".original.bpmn")
# Directories that hold scratch copies rather than the artifact: tool caches, an
# agent's archive of superseded scaffolds (`_created-scaffolds/`, the same run),
# the builder SDK's work dir (`.flow-sdk/`, where the Studio Web flavor keeps the
# undo copy `.flow-sdk/original/<Name>.bpmn`; pack, upload and debug leave it out),
# the Studio Web flavor's brownfield drafts (`bpmn-draft/<Project>/<Name>/`, compile
# output without a diagram; `bpmn-work/` is not listed, it can hold the real file),
# temp dirs made inside the workspace (`tmp/`, `mktemp -d -p .` -> `tmp.XXXXXXXXXX`),
# and the harness mount `_setup/` (CI's stage_shared.sh copies `_shared/`, testdata
# `.bpmn` included, into a mounted `_setup/`).
# Trade-off: `tmp`/`temp`/`.tmp` also hide a REAL project that lives in a folder of
# that name. No task names one today; a task that must ever do so needs these
# names taken out (or the grader pointed at the path), or its artifact goes unseen
# and reads as "no BPMN file found".
SCRATCH_DIR_NAMES = frozenset(
    {"node_modules", ".npm-prefix", ".venv", "_created-scaffolds", ".flow-sdk", "bpmn-draft", "tmp", "temp", ".tmp", "_setup"}
)
SCRATCH_DIR_PREFIXES = ("tmp.",)


def is_scratch_bpmn(path: str | Path) -> bool:
    """True for a ``.bpmn`` no grader should read as the task's artifact.

    Scratch by name (:data:`SCRATCH_SUFFIXES`) or by location: under a directory
    in :data:`SCRATCH_DIR_NAMES`, or one whose name starts with a
    :data:`SCRATCH_DIR_PREFIXES` entry. Only the directories are tested, never
    the file name, so ``tmp.bpmn`` itself is not excluded.
    """
    p = Path(path)
    if p.name.lower().endswith(SCRATCH_SUFFIXES):
        return True
    dirs = p.parts[:-1]
    return any(
        d in SCRATCH_DIR_NAMES or d.startswith(SCRATCH_DIR_PREFIXES) for d in dirs
    )


STUDIO_WEB_MAIN_FILE = "Process.bpmn"
"""The main file Studio Web gives every BPMN project; the Node CLI names it ``<Project>.bpmn``."""


def _entry_point_beside(path: str) -> str:
    """``path``, or the one entry point beside it when ``path`` is not an entry point.

    The project runs only its entry points. A Studio Web project's is
    ``Process.bpmn``, so a ``<Name>.bpmn`` an agent wrote beside it never runs
    and must not be graded in its place.
    """
    file = Path(path)
    entries = entry_point_files(file.parent)
    if not entries or file.name in {e.name for e in entries}:
        return path
    existing = [e for e in entries if e.is_file()]
    return str(existing[0]) if len(existing) == 1 else path


def bpmn_file_is_named(path: _PathLike, name: str) -> bool:
    """True for ``<name>.bpmn``, or for Studio Web's ``Process.bpmn`` in a project directory named ``<name>``."""
    file = Path(path)
    stem = name.removesuffix(".bpmn")
    return file.name == f"{stem}.bpmn" or (file.name == STUDIO_WEB_MAIN_FILE and file.parent.name == stem)


def find_bpmn_file(name_hint: str | None = None, exclude_under: Iterable[Path] = ()) -> str:
    excluded = [Path(d).resolve() for d in exclude_under]
    paths = [
        p
        for p in sorted(glob.glob("**/*.bpmn", recursive=True))
        if not is_scratch_bpmn(p) and not any(Path(p).resolve().is_relative_to(d) for d in excluded)
    ]
    if not paths:
        fail("no BPMN file found")
    if name_hint:
        # The file the task NAMED first: `<hint>.bpmn` exactly (case-insensitive).
        # Only when none exists does the hint widen to a substring of the basename,
        # which older tasks rely on (`parse_bpmn("Contract")`).
        wanted = f"{name_hint.removesuffix('.bpmn')}.bpmn".lower()
        exact = [p for p in paths if os.path.basename(p).lower() == wanted]
        matches = exact or [
            p for p in paths if name_hint.lower() in os.path.basename(p).lower()
        ]
        if not matches:
            # Studio Web names the file Process.bpmn and the project after the task's name.
            matches = [
                p
                for p in paths
                if os.path.basename(p) == STUDIO_WEB_MAIN_FILE
                and name_hint.lower() in os.path.basename(os.path.dirname(p)).lower()
            ]
        if matches:
            # A hint narrows to a basename, not to a project: `Foo-old.bpmn`
            # left beside `Foo.bpmn` matches too, and sorts first. Apply
            # resolve_project's rule here as well so the draft is never graded.
            pool = _project_files(matches) or matches
            # Shallowest first, then the folder whose name equals the hint, then path parts
            # (not the string: `Foo-work/` sorts before `Foo/`).
            stem = name_hint.removesuffix(".bpmn").lower()
            best = min(
                pool,
                key=lambda p: (
                    len(Path(p).parts),
                    Path(p).parent.name.lower() != stem,
                    Path(p).parts,
                ),
            )
            return _entry_point_beside(best)
        fail(f"no BPMN file found with basename matching {name_hint!r}; found: {paths}")
    if len(paths) == 1:
        return paths[0]
    projects = _project_files(paths)
    if len(projects) == 1:
        return projects[0]
    # Byte-identical copies (the agent copied its scaffold into the solution
    # wrapper; CI run 35538279757, testmanager_crud_grounded) are one artifact.
    if len({_sha256(p) for p in paths}) == 1:
        return paths[0]
    fail(f"multiple BPMN files found; expected one or hint match: {paths}")


def _sha256(path: str | Path) -> str:
    import hashlib

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve_project(bpmn_name: str, exclude_under: Iterable[Path] = ()) -> Path:
    """Locate the project directory containing ``bpmn_name``; see :func:`resolve_bpmn_file`."""
    return resolve_bpmn_file(bpmn_name, exclude_under).parent


def resolve_bpmn_file(bpmn_name: str, exclude_under: Iterable[Path] = ()) -> Path:
    """Locate ``bpmn_name`` (or Studio Web's ``Process.bpmn`` for it) in its project.

    Grades the project wherever the agent placed it (top level or nested under
    a ``<Name>Solution/`` wrapper -- ``uip maestro bpmn init`` creates the
    wrapper unless --skip-solution-registration is passed), but picks the real
    project unambiguously: exactly one ``bpmn_name`` with project.uiproj beside
    it, so a stray draft copy is never graded (``find_bpmn_file`` would
    silently return the alphabetically-first match).

    ``exclude_under``: directories whose contents are not candidates. A live
    grader's own ephemeral solution (``uip solution projects import``) leaves a
    second, byte-identical project under its run directory; a later criterion
    in the same task must not read that copy as ambiguity (CI run 35538279757,
    billing_invoice_lookup ``bindings``).
    """
    excluded = [Path(d).resolve() for d in exclude_under]
    cwd = Path.cwd()
    named = [
        *cwd.rglob(bpmn_name),
        *(p for p in cwd.rglob(STUDIO_WEB_MAIN_FILE) if bpmn_file_is_named(p, bpmn_name)),
    ]
    # Filter, map each file to the entry point that runs beside it (Studio Web's
    # `Process.bpmn` for a `<Name>.bpmn` written next to it), dedupe, then require one.
    candidates = sorted(
        {
            Path(_entry_point_beside(str(p)))
            for p in _project_files(named)
            if not any(p.resolve().is_relative_to(d) for d in excluded)
            and not is_scratch_bpmn(p.relative_to(cwd))
        }
    )
    if len(candidates) != 1:
        fail(
            f"expected exactly one {bpmn_name} with project.uiproj beside it, "
            f"found {[str(p) for p in candidates]}"
        )
    return candidates[0]


def locate_bpmn(bpmn_name: str, exclude_under: Iterable[Path]) -> Path:
    """The live graders' lookup: :func:`resolve_bpmn_file`, else the only .bpmn."""
    try:
        return resolve_bpmn_file(bpmn_name, exclude_under)
    except SystemExit:
        return Path(find_bpmn_file(None))


def parse_bpmn(name_hint: str | None = None) -> tuple[str, ET.Element]:
    path = find_bpmn_file(name_hint)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        fail(f"{path} is not well-formed XML: {exc}")
    for event, kind in open_events(root).items():
        event.set("stands-for", kind)
    return path, root


def open_events(root: ET.Element) -> dict[ET.Element, str]:
    """Each event still to be connected, with the element it stands for.

    An event has no ``unboundType`` tag; the skill writes the element at the end of the name of its message.
    """
    says = {m.get("id"): re.search(r"\(([A-Za-z]\w*\.[A-Z]\w+)\)$", m.get("name") or "") for m in root.findall("bpmn:message", NS)}
    found = {}
    for event in root.iter():
        waits = event.find("bpmn:messageEventDefinition", NS)
        said = says.get(waits.get("messageRef")) if waits is not None else None
        if said and event.find("bpmn:extensionElements/uipath:event", NS) is None:
            found[event] = said[1]
    return found


def elements(root: ET.Element, local_name: str) -> list[ET.Element]:
    return root.findall(f".//bpmn:{local_name}", NS)


def tag_case_hint(root: ET.Element, local_name: str) -> str:
    if elements(root, local_name):
        return ""
    prefix = f"{{{NS['bpmn']}}}"
    wanted = local_name.casefold()
    found = sorted(
        {
            el.tag[len(prefix):]
            for el in root.iter()
            if el.tag.startswith(prefix)
            and el.tag[len(prefix):].casefold() == wanted
        }
    )
    if not found:
        return ""
    return f" (found bpmn:{found[0]}; tags are case-sensitive, expected bpmn:{local_name})"


def made_of(root: ET.Element) -> str:
    """What the process has instead: each step and event by name, with its element and the values it sets. CI keeps no copy of the file."""
    found = []
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag.endswith(("Task", "Event")) or tag in ("task", "callActivity"):
            kinds = [t.get("value") or "" for t in el.iter(f"{{{NS['uipath']}}}type")]
            kinds += [t.text or "" for t in el.iter(f"{{{NS['uipath']}}}tag") if t.get("key") == "unboundType"] + [el.get("stands-for") or ""]
            kind = next((k for k in kinds if k and k != "BPMN.Variables"), "")
            sets = [f"{o.get('var')} = {(o.get('source') or '')[:80]}" for o in el.iter(f"{{{NS['uipath']}}}output") if o.get("custom") == "true" and o.get("var")]
            found.append(f"{el.get('name') or el.get('id')!r} is {tag}" + (f" {kind}" if kind else "") + (f" ({'; '.join(sets)})" if sets else ""))
    return "; the process has: " + ", ".join(found)


def one_or_more(root: ET.Element, local_name: str) -> list[ET.Element]:
    found = elements(root, local_name)
    if not found:
        fail(f"missing bpmn:{local_name}")
    return found


def attr(element: ET.Element, name: str) -> str:
    return element.attrib.get(name, "")


def text_content(element: ET.Element) -> str:
    parts: list[str] = []
    if element.text:
        parts.append(element.text)
    for child in element.iter():
        if child is not element and child.text:
            parts.append(child.text)
        if child.tail:
            parts.append(child.tail)
    return "\n".join(parts)


def context_inputs(element: ET.Element) -> list[ET.Element]:
    """Every ``uipath:input`` under ``element``, at any depth.

    ``.//`` rather than a fixed path because both layouts occur in practice:
    context/body/query/path inputs as direct children of ``uipath:activity``,
    or nested inside ``uipath:context``.
    """
    return element.findall(".//uipath:input", NS)


def context_value(element: ET.Element, name: str) -> str:
    """The value of ``element``'s ``uipath:input`` named ``name``, else ``""``.

    Reads the ``value`` attribute and falls back to the element text (agents
    write either), then strips surrounding whitespace so one artifact reads the
    same way in every grader. Name matching is exact.
    """
    for inp in context_inputs(element):
        if inp.attrib.get("name") == name:
            return (inp.attrib.get("value") or inp.text or "").strip()
    return ""


def all_node_values(element: ET.Element) -> list[str]:
    """Every populated input value under ``element`` (attribute, then text)."""
    values: list[str] = []
    for inp in context_inputs(element):
        value = inp.attrib.get("value")
        if value:
            values.append(value)
        if inp.text and inp.text.strip():
            values.append(inp.text.strip())
    return values


def body_fields(element: ET.Element) -> list[ET.Element]:
    """Every ``uipath:input`` under ``element`` carrying ``target="body"``.

    The raw elements, for a grader that needs to assert on the inputs
    themselves (presence, count) rather than on the request body they encode.
    Use :func:`body_object` for the body.
    """
    return [inp for inp in context_inputs(element) if inp.attrib.get("target") == "body"]


def _input_payload(inp: ET.Element) -> str:
    """One input's literal payload: CDATA/text first, then ``value``.

    Agents write the same field either way -- a CDATA body blob, or a
    ``value`` attribute for a short scalar -- and the two never both carry
    content on one input.
    """
    text = (inp.text or "").strip()
    if text:
        return text
    return (inp.attrib.get("value") or "").strip()


class BodyShapeError(ValueError):
    """The node's ``target="body"`` inputs are not one JSON object."""


def body_object(element: ET.Element) -> dict:
    """The request body ``element``'s ``target="body"`` input encodes.

    The runtime reads exactly one ``target="body"`` input as the whole body;
    several do not merge (classic/skills/uipath-maestro-bpmn/references/registry-workflow.md,
    "Body shape"). So the only gradeable shape is::

        <uipath:input name="body" type="json" target="body"><![CDATA[{...}]]></uipath:input>

    Returns ``{}`` when there is no ``target="body"`` input or it is empty. Raises
    :class:`BodyShapeError` for several inputs, or one whose payload is an
    expression or anything but a JSON object. A ``=vars.X`` value inside the
    object stays the string it is.
    """
    fields = body_fields(element)
    if not fields:
        return {}
    if len(fields) > 1:
        names = [inp.attrib.get("name") or "" for inp in fields]
        raise BodyShapeError(
            f'{len(fields)} target="body" inputs {names}; the runtime does not '
            f"merge them, so the request carries only the last one"
        )

    raw = _input_payload(fields[0])
    if not raw:
        return {}
    if raw.startswith("="):
        raise BodyShapeError(f'target="body" input is an expression, not a literal object: {raw!r}')
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        raise BodyShapeError(f'target="body" input is not valid JSON: raw={raw!r}') from None
    if not isinstance(parsed, dict):
        raise BodyShapeError(
            f'target="body" JSON must be an object, got {type(parsed).__name__}: raw={raw!r}'
        )
    return parsed


def _scalar(value: object) -> str | None:
    """A V2 JSON value in its V1 attribute spelling: ``false`` -> ``"false"``,
    ``1`` -> ``"1"``. ``None`` for null, objects and arrays."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, bool):
        return json.dumps(value)
    if isinstance(value, (int, float)):
        return str(value)
    return None


def _v2_object(inp: ET.Element) -> dict:
    try:
        parsed = json.loads(_input_payload(inp) or "{}")
    except (json.JSONDecodeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _parameters(element: ET.Element, v1_target: str, v2_target: str) -> dict[str, str]:
    params: dict[str, str] = {}
    for inp in context_inputs(element):
        target = inp.attrib.get("target")
        if target == v1_target and inp.attrib.get("name"):
            params[inp.attrib["name"]] = _input_payload(inp)
        elif target == v2_target:
            for key, value in _v2_object(inp).items():
                scalar = _scalar(value)
                if scalar is not None:
                    params[str(key)] = scalar
    return params


def path_parameters(element: ET.Element) -> dict[str, str]:
    """``element``'s path parameters by name, in either connector node shape.

    A V1 template node writes one ``target="path"`` input per field. A V2
    element from ``registry get --input-details`` writes one
    ``target="pathParameters"`` input holding them all as a JSON object
    (classic/skills/uipath-maestro-bpmn/references/v2-connector-nodes.md, "V2 differs
    from the V1 template"). A V2 payload that is not a JSON object adds
    nothing, and neither does a null, object or array value. A V2 boolean or
    number reads as V1 spells it: ``"false"``, ``"1"``.
    """
    return _parameters(element, "path", "pathParameters")


def query_parameters(element: ET.Element) -> dict[str, str]:
    """``element``'s query parameters by name: V1 ``target="query"`` inputs or
    the V2 ``target="queryParameters"`` JSON input, read as
    :func:`path_parameters` reads path ones."""
    return _parameters(element, "query", "queryParameters")


def query_values(element: ET.Element, name: str) -> list[str]:
    """Every value ``element`` gives query field ``name``, one per occurrence, unstripped.

    The ``value`` attribute of each V1 input named ``name``, then the ``name``
    key of each V2 ``target="queryParameters"`` input, so a node carrying both
    shapes yields two values where :func:`query_parameters` keeps one. A V2
    value that is not a string counts as its JSON text.
    """
    inputs = context_inputs(element)
    values = [inp.attrib.get("value", "") for inp in inputs if inp.attrib.get("name") == name]

    for inp in inputs:
        if inp.attrib.get("target") != "queryParameters":
            continue
        params = _v2_object(inp)
        if name not in params:
            continue
        value = params[name]
        values.append(value if isinstance(value, str) else json.dumps(value))
    return values


def root_bindings(root: ET.Element) -> dict[str, dict[str, str]]:
    """Every ``uipath:binding`` in the file, by id, as its attributes."""
    return {
        b.attrib["id"]: dict(b.attrib)
        for b in root.iter(f"{{{NS['uipath']}}}binding")
        if b.attrib.get("id")
    }


def resolved_values(
    value: str, bindings: dict[str, dict[str, str]], fold_case: bool = True
) -> set[str]:
    """``value`` itself, and for ``=bindings.<id>`` the binding's default and
    resource key (lowercased unless ``fold_case`` is False): a V2 picker stores
    its pick as a binding read."""
    values = {value}
    if value.startswith("=bindings."):
        binding = bindings.get(value[len("=bindings.") :], {})
        values |= {binding.get(k, "") for k in ("default", "resourceKey")}
    if fold_case:
        values = {v.lower() for v in values}
    return values - {""}


def has_type(element: ET.Element, token: str) -> bool:
    """True when ``token`` appears anywhere in ``element``'s serialised XML."""
    return token in ET.tostring(element, encoding="unicode")


def has_uipath_extension(element: ET.Element, token: str) -> bool:
    ext = element.find("bpmn:extensionElements", NS)
    if ext is not None and token in ET.tostring(ext, encoding="unicode"):
        return True
    return any(
        token in ET.tostring(child, encoding="unicode")
        for child in element
        if child.tag.startswith(f"{{{NS['uipath']}}}")
    )


def has_typed_uipath_extension(
    element: ET.Element, extension_name: str, type_value: str, *, version: str | None = None
) -> bool:
    """True when a ``uipath:<extension_name>`` inside ``bpmn:extensionElements``
    has no ``type`` attribute and a ``uipath:type`` child whose value is
    ``type_value`` and, when given, whose version is ``version``."""
    ext = element.find("bpmn:extensionElements", NS)
    if ext is None:
        return False

    for payload in ext.findall(f"uipath:{extension_name}", NS):
        if "type" in payload.attrib:
            continue

        if any(
            type_elem.attrib.get("value") == type_value
            and (version is None or type_elem.attrib.get("version") == version)
            for type_elem in payload.findall("uipath:type", NS)
        ):
            return True
    return False


ACTIVITY_EXECUTION = "Intsvc.ActivityExecution"
UNIFIED_HTTP_REQUEST = "Intsvc.UnifiedHttpRequest"
HTTP_CONNECTOR_KEY = "uipath-uipath-http"
LEGACY_HTTP_OBJECT = "http-request"
_JS_OPERAND_RE = re.compile(r"'([^']*)'|\"([^\"]*)\"|`([^`]*)`|([^+'\"`]+)")
_TEMPLATE_SLOT_RE = re.compile(r"\$\{[^}]*\}")
_EXPRESSION_SLOT = "{}"
_LITERAL_SLOT = "{literal}"


class RequestShape(Enum):
    ACTIVITY = ACTIVITY_EXECUTION
    HTTP = UNIFIED_HTTP_REQUEST


def _literal_text(text: str) -> str:
    return text.replace(_EXPRESSION_SLOT, _LITERAL_SLOT)


def _literal_path(value: str) -> str:
    """``value`` with each non-literal operand as ``{}``, and a literal ``{}``
    as ``{literal}``: ``=js:('/v2/' + vars.P + '/items')`` -> ``/v2/{}/items``,
    ``/v2/{}/items`` -> ``/v2/{literal}/items``."""
    if not value.startswith("="):
        return _literal_text(value)

    expression = value.removeprefix("=js:").removeprefix("=")
    parts: list[str] = []
    for single, double, template, other in _JS_OPERAND_RE.findall(expression):
        if other.strip("() \t\n"):
            parts.append(_EXPRESSION_SLOT)
            continue
        if template:
            slots = _TEMPLATE_SLOT_RE.split(template)
            parts.append(_EXPRESSION_SLOT.join(_literal_text(s) for s in slots))
            continue
        parts.append(_literal_text(single or double))
    return "".join(parts)


def _http_request(task: ET.Element, connector_key: str) -> tuple[str, str] | None:
    try:
        body = body_object(task)
    except BodyShapeError:
        return None
    if body.get("authentication") != "connector":
        return None
    if str(body.get("targetConnector", "")).lower() != connector_key:
        return None

    method = str(body.get("method", "")).strip()
    path = str(body.get("url") or body.get("path") or "").strip()
    return method, _literal_path(path)


def connector_requests(
    root: ET.Element, connector_key: str
) -> Iterator[tuple[ET.Element, str, str, RequestShape]]:
    """Every sendTask that calls ``connector_key``, as ``(task, method, path, shape)``.

    ``RequestShape.ACTIVITY``: an ``Intsvc.ActivityExecution`` on the
    connector, method and path from context. ``RequestShape.HTTP``: a
    connector-mode ``Intsvc.UnifiedHttpRequest`` on ``uipath-uipath-http``
    through its connection, method and ``url`` (else ``path``) from the body. A
    manual-mode request, one to another connector, or an
    ``Intsvc.ActivityExecution`` on object ``http-request`` is not yielded.
    """
    for task in elements(root, "sendTask"):
        key = context_value(task, "connectorKey")
        if key == HTTP_CONNECTOR_KEY and has_type(task, UNIFIED_HTTP_REQUEST):
            request = _http_request(task, connector_key)
            if request is not None:
                yield task, *request, RequestShape.HTTP
            continue

        if key != connector_key or not has_type(task, ACTIVITY_EXECUTION):
            continue
        if context_value(task, "objectName") == LEGACY_HTTP_OBJECT:
            continue

        method, path = context_value(task, "method"), context_value(task, "path")
        yield task, method, path, RequestShape.ACTIVITY


_PATH_SEGMENT = (
    r"(?!=)(?![^/]*=js:)(?!\$?vars\.)(?![^/]*%7B[^/]*%7D)(?![^/]*<[^/]*>)(?!:\w)"
    r"(?:\{\}|[^/{])+"
)
_PLACEHOLDER_RE = re.compile(r"\{[^/}]*\}")
_CATALOG_ONLY_METHODS = {"getbyid"}


@lru_cache(maxsize=None)
def _filled_path_re(template: str, taken: frozenset[tuple[str, str]]) -> re.Pattern[str]:
    """End-anchored match for an IS path, each ``{name}`` one filled segment:
    ``/v2/{projectId}/items`` matches ``/v2/{}/items`` and ``/v2/p/items``,
    not ``/v2/{projectId}/items``, ``/v2/${projectId}/items``,
    ``/v2/<projectId>/items`` or ``/v2/:projectId/items``. A placeholder
    segment never takes a ``(parent, literal)`` in ``taken``, ``parent`` being
    the ``_parent`` of that segment."""
    segments: list[str] = []
    template_segments = template.split("/")
    for position, segment in enumerate(template_segments):
        parts = _PLACEHOLDER_RE.split(segment)
        guard = ""
        if parts == ["", ""]:
            parent = _parent(template_segments[:position])
            literals = sorted(s for p, s in taken if p == parent)
            guard = "".join(rf"(?!{re.escape(s)}(?:/|$))" for s in literals)
        segments.append(guard + _PATH_SEGMENT.join(re.escape(part) for part in parts))
    return re.compile("/".join(segments) + "/?$", re.IGNORECASE)


def _parent(segments: list[str]) -> str:
    """The segments above one, each placeholder as ``{}``:
    ``/v2/{ProjectId}/items`` -> ``/v2/{}/items``."""
    return "/".join("{}" if "{" in s else s.lower() for s in segments)


class ConnectorOperation(NamedTuple):
    """``alternatives``: further ``(object_name, path)`` targets that also
    satisfy the operation. ``operation``: the activity operation (``Create``,
    ``Retrieve``, ...) an ``Intsvc.ActivityExecution`` node writes in its
    context, any case. When the node has one it decides, whatever its
    ``method``; without one, ``methods`` decides."""

    label: str
    object_name: str
    methods: set[str]
    path: str
    alternatives: tuple[tuple[str, str], ...] = ()
    operation: str = ""


def _targets(operation: ConnectorOperation) -> list[tuple[str, str]]:
    return [(operation.object_name, operation.path), *operation.alternatives]


def _methods(operation: ConnectorOperation) -> set[str]:
    return {method.lower() for method in operation.methods}


def _http_methods(operation: ConnectorOperation) -> set[str]:
    return {"get" if m in _CATALOG_ONLY_METHODS else m for m in _methods(operation)}


def _literal_segments(operations: list[ConnectorOperation]) -> frozenset[tuple[str, str]]:
    return frozenset(
        (_parent(segments[:position]), segment.lower())
        for operation in operations
        for _, path in _targets(operation)
        for segments in [path.split("/")]
        for position, segment in enumerate(segments)
        if segment and "{" not in segment
    )


def _json_or_object(raw):
    """``raw`` as a mapping: the canvas stores some configurations as an object, others as a JSON string."""
    return raw if isinstance(raw, dict) else json.loads(raw)


def _catalog_verb(task: ET.Element) -> str:
    """The catalog verb (``getbyid``) the activity was picked by, or ``""``.

    Read from the context ``metadata`` input, where the canvas serializes the picked
    operation: ``activityMetadata.activity.configuration.httpMethod`` first, else
    ``activityPropertyConfiguration.configuration`` (``=jsonString:`` + JSON, or an
    object) at ``essentialConfiguration.instanceParameters.httpMethod``. Either
    configuration may be an object or a JSON string.
    """
    try:
        metadata = json.loads(context_value(task, "metadata"))
    except (TypeError, ValueError):
        return ""
    try:
        activity = _json_or_object(metadata["activityMetadata"]["activity"]["configuration"])
        return str(activity["httpMethod"]).strip().lower()
    except (KeyError, TypeError, ValueError, AttributeError):
        pass
    try:
        raw = metadata["activityPropertyConfiguration"]["configuration"]
        if isinstance(raw, str):
            raw = raw.removeprefix("=jsonString:")
        essential = _json_or_object(raw)["essentialConfiguration"]
        return str(essential["instanceParameters"]["httpMethod"]).strip().lower()
    except (KeyError, TypeError, ValueError, AttributeError):
        return ""


def _operation_matches(
    task: ET.Element,
    method: str,
    path: str,
    shape: RequestShape,
    operation: ConnectorOperation,
    taken: frozenset[tuple[str, str]],
) -> bool:
    method = method.lower()
    targets = _targets(operation)
    if shape is RequestShape.ACTIVITY:
        object_name = context_value(task, "objectName")
        if not any(object_name == o for o, _ in targets):
            return False

        recorded = context_value(task, "operation").strip().lower()
        if operation.operation and recorded:
            return recorded == operation.operation.lower()
        # `method` in the context is the HTTP method (`GET`); the catalog verb the
        # operation was picked by (`GETBYID`) is only in the node's metadata
        # (`activityMetadata.activity.configuration.httpMethod`, else
        # `activityPropertyConfiguration` ... `instanceParameters.httpMethod`). That
        # verb decides when the node has it; a bare `GET` with no metadata verb
        # stays a list read, not a get-by-id.
        verb = _catalog_verb(task)
        if verb:
            # A catalog verb in the context `method` itself (`GETBYID`, what the
            # canvas's quick-add copies) still counts.
            return verb in _methods(operation) or (
                method in _CATALOG_ONLY_METHODS and method in _methods(operation)
            )
        return method in _methods(operation)

    if method not in _http_methods(operation):
        return False
    request_path = path.split("?", 1)[0]
    return any(_filled_path_re(p, taken).search(request_path) for _, p in targets)


def _assign_requests(candidates: list[list[int]]) -> dict[int, int]:
    """Each operation's request index, no request used twice, as many
    operations covered as possible (augmenting-path bipartite matching)."""
    owner: dict[int, int] = {}

    def claim(operation: int, seen: set[int]) -> bool:
        for request in candidates[operation]:
            if request in seen:
                continue
            seen.add(request)
            if request not in owner or claim(owner[request], seen):
                owner[request] = operation
                return True
        return False

    for operation in range(len(candidates)):
        claim(operation, set())
    return {operation: request for request, operation in owner.items()}


def _require_valid(operation: ConnectorOperation) -> None:
    for _, path in _targets(operation):
        if not path.strip("/"):
            raise ValueError(f"{operation.label}: path {path!r} matches any request")
    if not _http_methods(operation):
        raise ValueError(f"{operation.label}: methods {sorted(operation.methods)} hold no HTTP verb")


def _missing_operation(operation: ConnectorOperation, taken_by: list[str]) -> str:
    http_methods = "/".join(sorted(_http_methods(operation))).upper()
    if operation.alternatives:
        object_names, paths = zip(*_targets(operation))
        targets = (
            f"objectName in {list(object_names)} with method in {sorted(_methods(operation))}, "
            f"or HTTP {http_methods} on one of {list(paths)}"
        )
    else:
        targets = (
            f"objectName={operation.object_name!r} with method in {sorted(_methods(operation))}, "
            f"or HTTP {http_methods} {operation.path!r}"
        )
    message = f"{operation.label} ({targets} with every placeholder filled)"
    if taken_by:
        message += f"; matching node(s) already used: {', '.join(taken_by)}"
    return message


def no_connector_node_message(connector_name: str, connector_key: str) -> str:
    return (
        f"no bpmn:sendTask calls the {connector_name} connector: expected "
        f"{ACTIVITY_EXECUTION} with context connectorKey {connector_key!r} "
        f"(objectName not {LEGACY_HTTP_OBJECT!r}), or {UNIFIED_HTTP_REQUEST} "
        f"with context connectorKey {HTTP_CONNECTOR_KEY!r} and body "
        f"authentication 'connector', targetConnector {connector_key!r}"
    )


def require_operations(
    requests: list[tuple[ET.Element, str, str, RequestShape]],
    operations: list[ConnectorOperation],
    group: str,
) -> None:
    for operation in operations:
        _require_valid(operation)

    taken = _literal_segments(operations)
    candidates = [
        [i for i, request in enumerate(requests) if _operation_matches(*request, operation, taken)]
        for operation in operations
    ]
    assigned = _assign_requests(candidates)

    missing: list[str] = []
    for index, operation in enumerate(operations):
        if index not in assigned:
            taken_by = [
                f"{requests[request][0].attrib.get('id', '?')} by {operations[other].label!r}"
                for other, request in assigned.items()
                if request in candidates[index]
            ]
            missing.append(_missing_operation(operation, taken_by))
            continue

        task, method, request_path, _shape = requests[assigned[index]]
        target = request_path or context_value(task, "objectName")
        print(f"OK: {operation.label} -> {task.attrib.get('id', '?')} ({method} {target})")

    if missing:
        fail(
            f"missing {group} connector node(s), each operation needs its own node:\n  "
            + "\n  ".join(missing)
        )


def require_di_for_visible_elements(root: ET.Element) -> None:
    shaped = {shape.attrib.get("bpmnElement") for shape in root.findall(".//bpmndi:BPMNShape", NS)}
    edged = {edge.attrib.get("bpmnElement") for edge in root.findall(".//bpmndi:BPMNEdge", NS)}
    nodes = [
        *elements(root, "startEvent"),
        *elements(root, "endEvent"),
        *elements(root, "task"),
        *elements(root, "serviceTask"),
        *elements(root, "sendTask"),
        *elements(root, "receiveTask"),
        *elements(root, "userTask"),
        *elements(root, "businessRuleTask"),
        *elements(root, "scriptTask"),
        *elements(root, "callActivity"),
        *elements(root, "exclusiveGateway"),
        *elements(root, "parallelGateway"),
        *elements(root, "inclusiveGateway"),
    ]
    missing_shapes = [attr(node, "id") for node in nodes if attr(node, "id") not in shaped]
    if missing_shapes:
        fail(f"visible BPMN elements missing BPMNShape: {missing_shapes}")
    missing_edges = [
        attr(flow, "id") for flow in elements(root, "sequenceFlow") if attr(flow, "id") not in edged
    ]
    if missing_edges:
        fail(f"sequence flows missing BPMNEdge: {missing_edges}")


def require_sequence_integrity(root: ET.Element) -> None:
    ids = {attr(elem, "id") for elem in root.iter() if attr(elem, "id")}
    for flow in elements(root, "sequenceFlow"):
        source = attr(flow, "sourceRef")
        target = attr(flow, "targetRef")
        if source not in ids or target not in ids:
            fail(f"sequence flow {attr(flow, 'id')} has unresolved refs {source!r}->{target!r}")


def require_no_private_connector_values(root: ET.Element) -> None:
    # A faithful, registry-driven file legitimately contains field *names* like
    # `folderId`/`connectionId` (registry context fields), the standard
    # `exporter="UiPath (https://bpmn.uipath.com)"` attribute on the root,
    # GUID-shaped values (releaseKey, entryPointId, binding ids — present in 24
    # of the known-good fixtures), and placeholder/third-party URLs that are
    # legitimate workflow data (an A2A agent URL, a connectionless HTTP endpoint,
    # an `*.example` placeholder). The real leak to police is a baked, real
    # UiPath tenant/cloud host. Inspect populated values only.
    tenant_host = re.compile(r"\b[\w-]+\.uipath\.(com|us|gov)\b", re.IGNORECASE)

    def values(element: ET.Element) -> list[str]:
        found: list[str] = []
        for el in element.iter():
            if el is root:
                continue
            v = el.attrib.get("value")
            if v:
                found.append(v)
            if el.text and el.text.strip():
                found.append(el.text.strip())
        return found

    leaked = [value[:80] for value in values(root) if tenant_host.search(value)]
    if leaked:
        fail(f"connector boundary leaked a real tenant/cloud endpoint: {leaked}")


# A sort can ride inside a CEQL-like query string ("... ORDER BY score DESC")
# rather than a flat sort input. The CLI quotes the identifier -- the artifact
# on CI run 35538478362 emits `ORDER BY 'score' ASC` -- and agents also write
# it bare, double-quoted, backticked, or bracketed. One definition, so both
# Data Fabric query graders read the same artifact the same way.
ORDER_BY_RE = re.compile(
    r"\border\s+by\s+['\"`\[]?([a-z0-9_]+)['\"`\]]?(?:\s+(asc|desc))?", re.IGNORECASE
)


GENERATED_PACKAGE_FILES = (
    "bindings_v2.json",
    "entry-points.json",
    "operate.json",
    "package-descriptor.json",
)


def require_no_hand_authored_package_files() -> None:
    """Draft boundary: package metadata is CLI-owned, so it is either absent or CLI-shaped.

    The rule used to be "none of these files may exist", which described only the v1
    workflow (raw XML, one file). The builder-SDK skill scaffolds every project with
    `uip maestro bpmn init`, which writes all four — and those files ARE the CLI-owned
    boundary the task is about, so their presence is compliance, not a leak
    (skill-bpmn-event-trigger-start and skill-bpmn-integration-service-boundary both
    failed on exactly this, run 2026-09-25). What the boundary forbids is an agent
    INVENTING that metadata by hand, or baking a tenant binding into a draft. So each
    present file must carry the shape `init` / `refresh` write — the same
    shape `assert_generated_project_scaffold` asserts — and bindings must stay
    unresolved.
    """
    import json

    hand_authored: list[str] = []
    bound: list[str] = []
    content_path = re.compile(r"^/content/[^#]+\.bpmn#\S+$")
    guid = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)

    for name in GENERATED_PACKAGE_FILES:
        for path in sorted(glob.glob(f"**/{name}", recursive=True)):
            if "node_modules" in Path(path).parts:
                continue
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                hand_authored.append(path)
                continue
            if not isinstance(data, dict):
                hand_authored.append(path)
                continue
            if name == "package-descriptor.json":
                # `init`/`refresh` write a `files` name->path map; a top-level
                # `content` array is the hand-written synthetic shape.
                if not isinstance(data.get("files"), dict):
                    hand_authored.append(path)
            elif name == "operate.json":
                if not content_path.match(str(data.get("main") or "")) or data.get("contentType") != "ProcessOrchestration":
                    hand_authored.append(path)
            elif name == "entry-points.json":
                points = data.get("entryPoints")
                if not isinstance(points, list) or not all(
                    isinstance(ep, dict) and content_path.match(str(ep.get("filePath") or "")) for ep in points
                ):
                    hand_authored.append(path)
            elif name == "bindings_v2.json":
                resources = data.get("resources")
                if data.get("version") is None or not isinstance(resources, list):
                    hand_authored.append(path)
                    continue
                # A draft has no tenant: a resolved connection id here is the leak the
                # boundary exists to catch, whichever arm wrote it.
                for resource in resources:
                    if not isinstance(resource, dict):
                        continue
                    for value in (resource.get("value"), resource.get("connectionId"), resource.get("defaultValue")):
                        if isinstance(value, str) and guid.match(value):
                            bound.append(f"{path}: {value}")
    if hand_authored:
        fail(
            "draft must not hand-author generated package files (leave them to "
            f"`uip maestro bpmn init` / `refresh`): {hand_authored}"
        )
    if bound:
        fail(f"draft bindings must stay unresolved — connection ids found: {bound}")


def order_by(text: str) -> tuple[str, str]:
    """``(field, direction)`` from the first ORDER BY clause in ``text``.

    Both lowercased; ``("", "")`` when there is no ORDER BY, and the direction
    is ``""`` when the clause omits ASC/DESC.
    """
    match = ORDER_BY_RE.search(text or "")
    if not match:
        return "", ""
    return match.group(1).lower(), (match.group(2) or "").lower()


def declared_variable_elements(root: ET.Element) -> list[ET.Element]:
    """Every declared variable the canvas actually reads.

    ``uipath:variables`` is honoured only on ``bpmn:process`` and
    ``bpmn:subProcess``. A block hung off any other element (a ``bpmn:userTask``,
    say) is dropped at runtime, so a document-wide ``.//uipath:variables/*``
    would credit a declaration the product rejects.
    """
    scopes = elements(root, "process") + elements(root, "subProcess")
    return [
        var
        for scope in scopes
        for var in scope.findall("bpmn:extensionElements/uipath:variables/*", NS)
    ]
