"""check_deploy_and_describe.py passes a deployed rule that serves its local contract, and fails one that does not.

`uip` is a stub on PATH that logs its argv to `$ARGV_LOG`: `rules validate` succeeds, and
`rules describe` prints the envelope the test wrote, shaped like the tenant's answer (one whole-file
entry point, schemas as JSON strings). A list of envelopes is answered one per call, the last one
repeated. The retry tests load the checker in-process to set `WAIT` to 0.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_deploy_and_describe.py")
TESTDATA = Path(__file__).with_name("testdata") / "ClaimRulesabcd1234Solution"
STUB = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["ARGV_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if sys.argv[1:3] == ["rules", "validate"]:
    print('{"Result":"Success","Code":"RulesValidate","Data":{"Status":"Valid","Diagnostics":[]}}')
elif sys.argv[1:3] == ["rules", "describe"]:
    answers = json.load(open(os.environ["DESCRIBE"]))
    answers = answers if isinstance(answers, list) else [answers]
    calls = sum('"describe"' in line for line in open(os.environ["ARGV_LOG"]))
    answer = answers[min(calls, len(answers)) - 1]
    print(json.dumps(answer))
    sys.exit(0 if answer.get("Result") == "Success" else 1)
else:
    sys.exit(2)
"""
DESCRIBE_ARGV = ["rules", "describe", "ClaimRulesabcd1234", "--folder-path", "Shared/claims-abcd1234", "--output", "json"]


def served(project: Path, **change: object) -> dict:
    local = next(e for e in json.loads((project / "entry-points.json").read_text())["entryPoints"]
                 if e["filePath"] == "/Business rule.dmn")
    output = dict(local["output"], **change.pop("output", {}))
    entry = {"UniqueId": local["uniqueId"], "Path": local["filePath"], "DisplayName": local["displayName"],
             "InputArguments": json.dumps(local["input"]), "OutputArguments": json.dumps(output)}
    return {"Result": "Success", "Code": "RulesEntryPoints", "Data": [dict(entry, **change)]}


def stage(tmp_path: Path, describe: dict | list | None = None, edits: list[tuple[str, str]] = (),
          seed: bool = True) -> dict:
    """The sandbox and the stub; returns the environment the checker runs with."""
    shutil.copytree(TESTDATA, tmp_path / TESTDATA.name)
    project = tmp_path / TESTDATA.name / "ClaimRulesabcd1234"
    dmn = project / "Business rule.dmn"
    text = dmn.read_text(encoding="utf-8")
    for old, new in edits:
        assert old in text
        text = text.replace(old, new)
    dmn.write_text(text, encoding="utf-8")
    if seed:
        (tmp_path / "seed.json").write_text('{"uuid8": "abcd1234"}')
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uip").write_text(STUB)
    (bin_dir / "uip").chmod(stat.S_IRWXU)
    (tmp_path / "describe.json").write_text(json.dumps(describe if describe is not None else served(project)))
    return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "DESCRIBE": str(tmp_path / "describe.json"),
            "ARGV_LOG": str(tmp_path / "argv.log")}


def calls(tmp_path: Path) -> list[list[str]]:
    log = tmp_path / "argv.log"
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def run(tmp_path: Path, mode: str, describe: dict | list | None = None, edits: list[tuple[str, str]] = (),
        seed: bool = True) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, **stage(tmp_path, describe, edits, seed))
    return subprocess.run([sys.executable, str(CHECKER), mode], cwd=tmp_path, env=env, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("mode", ["local", "deployed"])
def test_deployed_rule_serving_its_contract_passes(tmp_path: Path, mode: str) -> None:
    result = run(tmp_path, mode)
    assert result.returncode == 0, result.stdout
    if mode == "deployed":
        assert calls(tmp_path) == [DESCRIBE_ARGV]
    else:
        assert [call[:2] for call in calls(tmp_path)] == [["rules", "validate"]]
        assert calls(tmp_path)[0][-2:] == ["--output", "json"]


def test_wrong_team_fails_local(tmp_path: Path) -> None:
    result = run(tmp_path, "local", edits=[("<text>&quot;Gold&quot;</text>", "<text>&quot;Silver&quot;</text>")])
    assert result.returncode != 0 and "expected 'Fast track'" in result.stdout, result.stdout


@pytest.mark.parametrize("change, message", [
    ({"UniqueId": "00000000-0000-4000-8000-000000000999"}, "is not the local"),
    ({"output": {"x-uipath-decision-keyed": False}}, "differs from the local"),
    ({"Path": "/Other.dmn"}, "serves no entry point"),
])
def test_deployed_contract_that_differs_fails(tmp_path: Path, change: dict, message: str) -> None:
    project = TESTDATA / "ClaimRulesabcd1234"
    result = run(tmp_path, "deployed", served(project, **change))
    assert result.returncode != 0 and message in result.stdout, result.stdout


def test_rule_not_deployed_fails_without_retrying(tmp_path: Path) -> None:
    missing = {"Result": "Failure", "ErrorCode": "not_found", "Message": "Failed to describe business rule",
               "Retry": "RetryWillNotFix"}
    result = run(tmp_path, "deployed", missing)
    assert result.returncode != 0 and "Failed to describe business rule" in result.stdout, result.stdout
    assert calls(tmp_path) == [DESCRIBE_ARGV]


@pytest.mark.parametrize("mode", ["local", "deployed"])
def test_no_seed_fails(tmp_path: Path, mode: str) -> None:
    result = run(tmp_path, mode, seed=False)
    assert result.returncode != 0 and "no seed.json" in result.stdout, result.stdout


def test_team_that_does_not_read_severity_fails_local(tmp_path: Path) -> None:
    requirement = """    <informationRequirement id="ir_t1">
      <requiredDecision href="#decision_severity" />
    </informationRequirement>
"""
    result = run(tmp_path, "local", edits=[(requirement, "")])
    assert result.returncode != 0 and "does not require the one returning severity" in result.stdout, result.stdout


RETRY = {"Result": "Failure", "Message": "not yet", "Retry": "RetryAfter60Seconds"}
LATER = {"Result": "Failure", "Message": "service timeout", "Retry": "RetryLater"}


@pytest.mark.parametrize("answers, passes, tries", [
    ("RetryAfter then served", True, 2),
    ("RetryLater then served", True, 2),
    ("RetryLater every time", False, 3),
])
def test_describe_retries_a_retry_hint(tmp_path: Path, monkeypatch, answers: str, passes: bool, tries: int) -> None:
    project = TESTDATA / "ClaimRulesabcd1234"
    sequence = {"RetryAfter then served": [RETRY, served(project)],
                "RetryLater then served": [LATER, served(project)],
                "RetryLater every time": [LATER]}[answers]
    for key, value in stage(tmp_path, sequence).items():
        monkeypatch.setenv(key, value)
    monkeypatch.chdir(tmp_path)
    spec = importlib.util.spec_from_file_location("check_deploy_and_describe", CHECKER)
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    monkeypatch.setattr(checker, "WAIT", 0)
    if passes:
        checker.main("deployed")
    else:
        with pytest.raises(SystemExit):
            checker.main("deployed")
    assert calls(tmp_path) == [DESCRIBE_ARGV] * tries
