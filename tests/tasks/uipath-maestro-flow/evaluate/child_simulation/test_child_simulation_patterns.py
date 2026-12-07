"""The four `--parent` command patterns of child_simulation_crud.yaml, matched the way the grader runs them.

An agent may put the shared flags, `--parent` included, in a bash array and pass
it as `"${S[@]}"`; the CLI then runs the call on the parent (a correct run, stored
twice). The patterns accept that form only when an array defined earlier in the
same Bash call holds `--parent` and the command expands that same array.

Matching mirrors coder_eval's `CommandExecutedChecker`: the pattern is tried
against the raw command and its shell-normalized form. The port below is the one
in tests/tasks/uipath-maestro-bpmn/_shared/test_fault_triage_mock_read_pattern.py
(coder_eval criteria/command_executed.py; the repo pins coder_eval 0.12.18 in
tests/.coder-eval-version). This job installs pytest only, so neither coder_eval
nor pyyaml is imported; test_local_normalizer_agrees_with_coder_eval checks the
port against the real grader whenever coder_eval is installed.
"""

from __future__ import annotations

import re
import shlex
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


STATIC = "Agent added a Static child simulation with --parent and --mock-value"
LLM = "Agent added an Llm child simulation with --parent and --strategy Llm"
LIST = "Agent listed child simulations with --parent"
REMOVE = "Agent removed a child simulation with --parent"
ALL = (STATIC, LLM, LIST, REMOVE)

SIM = "uip maestro flow eval simulation"
MOCK = "--mock-value '{\"results\":[]}'"
SHARED = '--set "Agent Tools" --data-point search-test --path ./ChildSimEval/ChildSimEval --output json'

# One Bash call running the whole lifecycle; real shape of nightly 2026-12-07 / 2026-12-04.
ARRAY_CALL = (
    f"P=./ChildSimEval/ChildSimEval; S=(--set \"Agent Tools\" --data-point search-test --parent agent_1 --path $P --output json)\n"
    f"{SIM} add Web_Search \"${{S[@]}}\" --strategy Static {MOCK}\n"
    f"{SIM} add Send_Email \"${{S[@]}}\" --strategy Llm --simulation-instructions \"Return a success status.\"\n"
    f"{SIM} list \"${{S[@]}}\"\n"
    f"{SIM} remove Send_Email \"${{S[@]}}\""
)


def _literal(parent: str = "--parent agent_1") -> str:
    return (
        f"{SIM} add Web_Search {SHARED} {parent} --strategy Static {MOCK}\n"
        f"{SIM} add Send_Email {SHARED} {parent} --strategy Llm --simulation-instructions x\n"
        f"{SIM} list {SHARED} {parent}\n"
        f"{SIM} remove Send_Email {SHARED} {parent}"
    )


ACCEPTED = {
    "flags in a bash array": ARRAY_CALL,
    "flags inline": _literal(),
    "--parent=agent_1": _literal("--parent=agent_1"),
    "behind timeout": "timeout 60 " + ARRAY_CALL,
    "behind env": "env FOO=1 " + _literal(),
    "behind exec": ARRAY_CALL.replace(f"{SIM} remove", f"exec {SIM} remove"),
    "inside bash -lc": "/bin/bash -lc " + shlex.quote(ARRAY_CALL),
    "inside $(...)": ARRAY_CALL.replace(f"{SIM} list \"${{S[@]}}\"", f"out=$({SIM} list \"${{S[@]}}\")"),
}

REJECTED = {
    "no --parent anywhere": _literal(""),
    "array without --parent": ARRAY_CALL.replace("--parent agent_1 ", ""),
    "command expands another array": ARRAY_CALL.replace("; S=(", "; T=(--set x); S=(").replace('"${S[@]}"', '"${T[@]}"'),
}


# Known gap, same as the literal pattern before it: shell text cannot tell a call from
# a heredoc that only writes it into a file or an echo that only quotes it.
KNOWN_GAP = {
    "heredoc that only writes the calls to a file": "cat > run.sh <<'EOF'\n" + ARRAY_CALL + "\nEOF",
    "echo quoting an array with --parent": "echo 'S=(--parent agent_1)'; " + ARRAY_CALL.replace("--parent agent_1 ", ""),
    "echo quoting the inline calls": 'echo "next: ' + _literal().replace("\n", "; ") + '"',
}


@pytest.mark.parametrize("description", ALL)
@pytest.mark.parametrize("label", sorted(ACCEPTED))
def test_correct_child_simulation_call_counts(description: str, label: str) -> None:
    assert _hits(description, ACCEPTED[label]), f"{label}: {description}"


@pytest.mark.parametrize("description", ALL)
@pytest.mark.parametrize("label", sorted(REJECTED))
def test_call_without_parent_does_not_count(description: str, label: str) -> None:
    assert not _hits(description, REJECTED[label]), f"{label}: {description}"


@pytest.mark.xfail(strict=True, reason="known gap: shell text counts a heredoc or echo that only quotes the call")
@pytest.mark.parametrize("description", ALL)
@pytest.mark.parametrize("label", sorted(KNOWN_GAP))
def test_quoted_call_is_still_counted(description: str, label: str) -> None:
    assert not _hits(description, KNOWN_GAP[label]), f"{label}: {description}"


def test_local_normalizer_agrees_with_coder_eval() -> None:
    """The stand-in above must not drift from the checker's own normalizer."""
    module = pytest.importorskip(
        "coder_eval.criteria.command_executed",
        reason="coder_eval is not installed in the checker-unit-tests job",
    )
    for description in ALL:
        pattern = _pattern(description)
        for command in (*ACCEPTED.values(), *REJECTED.values(), *KNOWN_GAP.values()):
            real = any(pattern.search(h) for h in module._match_haystacks(command, is_shell=True))
            assert real == _hits(description, command), f"verdict differs for {command!r}"
