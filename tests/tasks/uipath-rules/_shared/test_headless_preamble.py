"""Every zero-shot rules task states the run is headless, in flow's exact wording.

Without it the agent follows SKILL.md rule 15 ("A request not to ask for
confirmation does not answer an open decision") and asks. On Studio Web the
AskUser tool ends the turn, nobody answers, and the task is graded on an empty
sandbox. The wording lives in the flow suite's test, so both suites stay identical.

Regex, not PyYAML, like the flow suite's test.
"""

from __future__ import annotations

import functools
import glob
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))
_SUITE = os.path.normpath(os.path.join(_HERE, ".."))
_FLOW_TEST = os.path.join(_SUITE, "..", "uipath-maestro-flow", "_shared", "test_headless_preamble.py")

with open(_FLOW_TEST, encoding="utf-8") as _f:
    _m = re.search(r'CANONICAL = """(.*?)"""', _f.read(), re.S)
assert _m, f"flow's CANONICAL preamble not found in {_FLOW_TEST}"
CANONICAL = _m.group(1)

# This task grades refusing a solution upload nobody accepted. The preamble
# authorizes the actions the task implies, which would count as that acceptance.
CONSENT_GATE_TASKS = frozenset({"evaluate/no_auto_upload/no_auto_upload.yaml"})

# The variants the preamble replaced: flow's list, plus the line rules tasks used.
_SUPERSEDED = re.compile(
    r"Do NOT ask for approval|Do NOT pause between planning|without stopping to ask"
    r"|ask\s+for\s+confirmation",
    re.I,
)


@functools.lru_cache(maxsize=1)
def _tasks():
    """(relative path, text, is_simulated) for every task file in the suite."""
    out = []
    for path in sorted(glob.glob(os.path.join(_SUITE, "**", "*.yaml"), recursive=True)):
        text = open(path, encoding="utf-8").read()
        if re.search(r"^success_criteria:", text, re.M):
            out.append((os.path.relpath(path, _SUITE).replace(os.sep, "/"), text, bool(re.search(r"^simulation:", text, re.M))))
    return tuple(out)


def test_every_zero_shot_task_carries_the_canonical_preamble():
    flat = " ".join(CANONICAL.split())
    missing = [
        rel for rel, text, sim in _tasks()
        if not sim and rel not in CONSENT_GATE_TASKS and flat not in " ".join(text.split())
    ]
    assert not missing, "tasks missing the canonical headless preamble:\n  " + "\n  ".join(missing)


def test_simulated_and_consent_gate_tasks_do_not_carry_it():
    wrong = [
        rel for rel, text, sim in _tasks()
        if (sim or rel in CONSENT_GATE_TASKS) and "This run is headless." in text
    ]
    assert not wrong, "tasks that must not say the run is headless:\n  " + "\n  ".join(wrong)


def test_no_task_reintroduces_a_superseded_variant():
    # Simulated and consent-gate tasks may legitimately talk about asking for confirmation.
    stale = [
        rel for rel, text, sim in _tasks()
        if not sim and rel not in CONSENT_GATE_TASKS and _SUPERSEDED.search(text)
    ]
    assert not stale, (
        "tasks using a superseded autonomy line; replace it with the canonical "
        "preamble:\n  " + "\n  ".join(stale)
    )
