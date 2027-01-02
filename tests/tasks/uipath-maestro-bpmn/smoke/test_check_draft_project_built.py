#!/usr/bin/env python3
"""Unit tests for check_draft_project_built.wired_activities. Stdlib and pytest only.

The bare boxes of a model must not count; a script task and an assignment task
(`.task(id, { set })`, compiled to a `uipath:mapping` payload) must.
"""

from __future__ import annotations

import importlib.util
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("check_draft_project_built", HERE / "check_draft_project_built.py")
assert _spec and _spec.loader
build = importlib.util.module_from_spec(_spec)
sys.modules["check_draft_project_built"] = build
_spec.loader.exec_module(build)

_HEAD = ('<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
         'xmlns:uipath="http://uipath.org/schema/bpmn"><bpmn:process id="p">')
_TAIL = "</bpmn:process></bpmn:definitions>"


def _root(body: str) -> ET.Element:
    return ET.fromstring(_HEAD + body + _TAIL)


def _left(body: str) -> list[str]:
    root = _root(body)
    return [build.label(s) for s in build.steps(root) if build.wiring(root, s) is None]


def _ext(inner: str) -> str:
    return f"<bpmn:extensionElements>{inner}</bpmn:extensionElements>"


def test_bare_boxes_are_not_built() -> None:
    assert _left('<bpmn:task id="a" name="Compute cost"/><bpmn:task id="b"/>') == ["Compute cost", "b"]


def test_blank_script_is_not_built() -> None:
    assert _left('<bpmn:scriptTask id="s"><bpmn:script></bpmn:script></bpmn:scriptTask>') == ["s"]


def test_script_is_built() -> None:
    assert _left('<bpmn:scriptTask id="s"><bpmn:script>return 1;</bpmn:script></bpmn:scriptTask>') == []


def test_assignment_is_built() -> None:
    mapping = '<uipath:mapping version="v1"><uipath:output name="x" source="=1" var="x"/></uipath:mapping>'
    assert _left(f'<bpmn:task id="a">{_ext(mapping)}</bpmn:task>') == []


def test_tagged_stand_in_is_not_built() -> None:
    tag = '<uipath:tags><uipath:tag key="unboundType">Intsvc.ActivityExecution</uipath:tag></uipath:tags>'
    assert _left(f'<bpmn:sendTask id="a">{_ext(tag)}</bpmn:sendTask>') == ["a"]
