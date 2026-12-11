"""Unit tests for check_inputs_declared: when a process input counts as used.

A step outside the start event uses an input when it reads the variable a start
row maps it into, or when a script task's body reads the input itself. A debug
run (smoke run 48603161551's ParkingFee) showed a script body receives every
process input in `vars` with no start row, returns the right value, and the
canvas flags nothing. An expression field that reads the input directly still
does not count: the canvas shows it as unresolved. Neither does a script
comment or plain string that names an input, nor a script task no sequence flow
reaches.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

GRADER = Path(__file__).parents[1] / "expressions" / "input_scope" / "check_inputs_declared.py"
NS = 'xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:uipath="http://uipath.org/schema/bpmn"'
DECLS = (
    '<uipath:variables><uipath:input id="hours" elementId="start"/>'
    '<uipath:input id="pass" elementId="start"/></uipath:variables>'
)
BARE_START = '<bpmn:startEvent id="start"/>'
MAPPED_START = (
    '<bpmn:startEvent id="start"><bpmn:extensionElements>'
    '<uipath:output name="hours" source="=vars.hours" var="hoursIn"/>'
    '<uipath:output name="pass" source="=vars.pass" var="passIn"/>'
    "</bpmn:extensionElements></bpmn:startEvent>"
)


def _script(body: str, *, wired: bool = True) -> str:
    flow = '<bpmn:sequenceFlow id="f1" sourceRef="start" targetRef="calc"/>' if wired else ""
    return f'<bpmn:scriptTask id="calc" scriptFormat="JavaScript"><bpmn:script>{body}</bpmn:script></bpmn:scriptTask>{flow}'


def _row_task(source: str) -> str:
    return (
        f'<bpmn:task id="calc"><bpmn:extensionElements><uipath:output name="fee" source="{source}" var="fee"/>'
        "</bpmn:extensionElements></bpmn:task>"
    )


def _grade(tmp_path: Path, body: str) -> subprocess.CompletedProcess[str]:
    project = tmp_path / "P"
    project.mkdir()
    (project / "project.uiproj").write_text("{}")
    (project / "P.bpmn").write_text(
        f'<bpmn:definitions {NS}><bpmn:process id="p"><bpmn:extensionElements>{DECLS}'
        f"</bpmn:extensionElements>{body}</bpmn:process></bpmn:definitions>"
    )
    return subprocess.run(
        [sys.executable, str(GRADER), "P.bpmn", "2"],
        cwd=tmp_path, capture_output=True, text=True, timeout=30,
    )


CASES = [
    ("start rows mapped and read by a script", MAPPED_START + _script("return vars.passIn ? 0 : vars.hoursIn * 3;"), True),
    ("script body reads the inputs with no start row", BARE_START + _script("return vars.pass ? 0 : vars.hours * 3;"), True),
    ("one input mapped, the other read in a script", MAPPED_START + _script("return vars.pass ? 0 : vars.hoursIn * 3;"), True),
    ("inputs declared and never read", BARE_START + _script("return 0;"), False),
    ("expression field reads an input directly", BARE_START + _row_task("=js:vars.pass ? 0 : vars.hours * 3"), False),
    ("script reads a longer name sharing the prefix", BARE_START + _script("return vars.passes ? 0 : vars.hoursTotal;"), False),
    ("script names the inputs only in comments", BARE_START + _script("// vars.hours\n/* vars.pass */\nreturn 0;"), False),
    ("script reads inputs after a // inside a string", BARE_START + _script('var u = "a//b"; return vars.pass ? 0 : vars.hours;'), True),
    ("script names the inputs only in plain strings", BARE_START + _script("return 'vars.pass' + \"vars.hours\";"), False),
    ("script reads the inputs inside a template literal", BARE_START + _script("return `${vars.pass ? 0 : vars.hours}`;"), True),
    ("script task no sequence flow reaches", BARE_START + _script("return vars.pass ? 0 : vars.hours;", wired=False), False),
]


@pytest.mark.parametrize("body,passes", [pytest.param(b, p, id=d) for d, b, p in CASES])
def test_input_use(tmp_path: Path, body: str, passes: bool) -> None:
    result = _grade(tmp_path, body)
    assert (result.returncode == 0) is passes, result.stdout + result.stderr
