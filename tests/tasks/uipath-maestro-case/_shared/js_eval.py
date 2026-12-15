"""Evaluate case expressions with node, the way the canvas does.

Same pattern as uipath-maestro-flow/brownfield/check_brownfield_edit.py: `node -e` over a JSON
scope; vm with a timeout, so an agent-written loop cannot hang the grader.
"""

from __future__ import annotations

import json
import shutil
import subprocess

from _shared.case_run_evidence import fail

JS_BATCH = """
const vm = require('vm');
const items = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(items.map(([expr, scope]) => {
  try {
    const value = vm.runInNewContext('(' + expr + ')', scope, {timeout: 500});
    return {value: value === undefined ? null : value};
  } catch (e) { return {error: String((e && e.message) || e)}; }
})));
"""


def js_eval(items: list[tuple[str, dict]]) -> list[dict]:
    """`{value}` or `{error}` for each `[expression, scope]` pair."""
    if not items:
        return []
    if shutil.which("node") is None:
        fail("node is not on PATH; the case's expressions cannot be evaluated")
    try:
        proc = subprocess.run(["node", "-e", JS_BATCH], input=json.dumps(items), capture_output=True, text=True,
                              timeout=60)
    except subprocess.TimeoutExpired:
        fail("evaluating the case's expressions timed out")
    if proc.returncode:
        fail(f"node failed evaluating the case's expressions: {proc.stderr[-400:]}")
    return json.loads(proc.stdout)


def expression(text: object) -> str | None:
    """The JS in a `=js:` or `=` value, or None for a literal."""
    text = str(text or "").strip()
    if text.startswith("=js:"):
        return text[4:]
    return text[1:] if text.startswith("=") else None
