"""The four `--parent` command patterns of child_simulation_crud.yaml, matched the way the grader runs them.

Agents may put the shared flags, `--parent` included, in a bash array and pass it
as `"${S[@]}"` (claude-opus-5-5 did on the 2026-11-16, 2026-12-04 and 2026-12-07
runs; the CLI ran the calls on the parent). The patterns count that form only when
an array defined on an earlier line of the same Bash call holds `--parent` and the
command expands that same array.

For calls up to 2,000 characters, matching mirrors `CommandExecutedChecker`: the pattern is tried against the raw
command and its shell-normalized form. The port is the one in
tests/tasks/uipath-maestro-bpmn/_shared/test_fault_triage_mock_read_pattern.py
(coder_eval criteria/command_executed.py, pinned in tests/.coder-eval-version).
This job installs pytest only, so neither coder_eval nor pyyaml is imported;
test_local_normalizer_agrees_with_coder_eval checks the port whenever coder_eval is.
"""

from __future__ import annotations

import re
import shlex
import time
from pathlib import Path

import pytest

TASK = Path(__file__).with_name("child_simulation_crud.yaml")
MAX_PATTERN_SEARCH_LEN = 2000


def _is_shell_program(arg0):
    return arg0.rsplit("/", 1)[-1].endswith("sh")


def _is_command_flag(tok):
    return len(tok) >= 2 and tok[0] == "-" and tok[1] != "-" and tok[1:].isalpha() and "c" in tok[1:]


def _normalize_shell(cmd_text):
    try:
        tokens = shlex.split(cmd_text, posix=True)
    except ValueError:
        return None
    if not tokens:
        return None
    if _is_shell_program(tokens[0]):
        for i in range(1, len(tokens) - 1):
            tok = tokens[i]
            if _is_command_flag(tok):
                rest = tokens[i + 1 :]
                if len(rest) == 1:
                    try:
                        tokens = shlex.split(rest[0], posix=True)
                    except ValueError:
                        return None
                else:
                    tokens = rest
                break
            if not tok.startswith("-"):
                break
    return " ".join(tokens)


def _match_haystacks(cmd_text):
    window = cmd_text[:MAX_PATTERN_SEARCH_LEN]
    haystacks = [window]
    normalized = _normalize_shell(window)
    if normalized is not None and normalized != window:
        haystacks.append(normalized)
    return haystacks


def _pattern(description: str) -> re.Pattern[str]:
    text = TASK.read_text(encoding="utf-8")
    found = re.findall(
        r'description: "' + re.escape(description) + r'"\n\s+tool_name: "Bash"\n\s+command_pattern: \'([^\']+)\'',
        text,
    )
    assert len(found) == 1, f"expected one criterion {description!r}, got {len(found)}"
    return re.compile(found[0], re.DOTALL)


def _hits(description: str, command: str) -> bool:
    pattern = _pattern(description)
    return any(pattern.search(h) for h in _match_haystacks(command))


ALL = (
    "Agent added a Static child simulation with --parent and --mock-value",
    "Agent added an Llm child simulation with --parent and --strategy Llm",
    "Agent listed child simulations with --parent",
    "Agent removed a child simulation with --parent",
)

SIM = "uip maestro flow eval simulation"
# The shape of the 2026-12-07 run: one call defines S and runs the lifecycle on it.
ARRAY_CALL = (
    'P=./ChildSimEval/ChildSimEval; S=(--set "Agent Tools" --data-point search-test --parent agent_1 --path $P --output json)\n'
    f"{SIM} add Web_Search \"${{S[@]}}\" --strategy Static --mock-value '{{\"results\":[]}}'\n"
    f'{SIM} add Send_Email "${{S[@]}}" --strategy Llm --simulation-instructions "Return a success status."\n'
    f'{SIM} list "${{S[@]}}"\n'
    f'{SIM} remove Send_Email "${{S[@]}}"'
)
INLINE_CALL = ARRAY_CALL.split("\n", 1)[1].replace('"${S[@]}"', '--set "Agent Tools" --parent agent_1 --path ./P')

ACCEPTED = {
    "flags in a bash array": ARRAY_CALL,
    "flags inline": INLINE_CALL,
    "behind timeout": "timeout 60 " + ARRAY_CALL,
    "behind env": "env FOO=1 " + ARRAY_CALL,
    "behind cd &&": "cd /work && " + ARRAY_CALL,
    "inside bash -lc": "/bin/bash -lc " + shlex.quote(ARRAY_CALL),
    "behind exec": "exec " + ARRAY_CALL,
    "inside $(...)": "OUT=$(" + ARRAY_CALL + ")",
}

REJECTED = {
    "no --parent anywhere": INLINE_CALL.replace("--parent agent_1 ", ""),
    "array without --parent": ARRAY_CALL.replace("--parent agent_1 ", ""),
    "command expands another array": ARRAY_CALL.replace("; S=(", "; T=(--set x); S=(").replace('"${S[@]}"', '"${T[@]}"'),
    "array defined after the commands": ARRAY_CALL.split("\n", 1)[1] + "\n" + ARRAY_CALL.split("\n", 1)[0],
    "array holds --parent, commands do not expand it": ARRAY_CALL.replace('"${S[@]}"', "--path ./P"),
    "--parent only in a later ; segment": 'S=(--set x)\n' + f'{SIM} list "${{S[@]}}" ; echo --parent agent_1',
    "--parent only in a later && segment": 'S=(--set x)\n' + f'{SIM} remove Send_Email "${{S[@]}}" && echo --parent agent_1',
    "stored parent-level list": f"{SIM} list --set 'Agent Tools' --path ./P --output json",
    "stored remove agent-1": f"{SIM} remove agent-1 --set 'Agent Tools' --path ./P",
}


@pytest.mark.parametrize("description", ALL)
@pytest.mark.parametrize("label", sorted(ACCEPTED))
def test_correct_child_simulation_call_counts(description: str, label: str) -> None:
    assert _hits(description, ACCEPTED[label]), f"{label}: {description}"


@pytest.mark.parametrize("description", ALL)
@pytest.mark.parametrize("label", sorted(REJECTED))
def test_call_without_parent_does_not_count(description: str, label: str) -> None:
    assert not _hits(description, REJECTED[label]), f"{label}: {description}"


def test_local_normalizer_agrees_with_coder_eval() -> None:
    """The stand-in above must not drift from the checker's own normalizer."""
    module = pytest.importorskip(
        "coder_eval.criteria.command_executed",
        reason="coder_eval is not installed in the checker-unit-tests job",
    )
    for description in ALL:
        pattern = _pattern(description)
        for command in (*ACCEPTED.values(), *REJECTED.values()):
            real = any(pattern.search(h) for h in module._match_haystacks(command, is_shell=True))
            assert real == _hits(description, command), f"verdict differs for {command!r}"


def test_array_prefix_does_not_backtrack_on_a_long_line():
    command = ("S=(--parent x)uip maestro flow eval simulations add " * 40)[:MAX_PATTERN_SEARCH_LEN]
    for description in ALL:
        pattern = _pattern(description)
        start = time.perf_counter()
        pattern.search(command)
        assert time.perf_counter() - start < 0.05, description
