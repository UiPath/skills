"""`check_eval_run.py run` against a fake `uip` on PATH.

The task is disabled, so this is what keeps the grader's reading of the CLI's envelopes honest.
Each fake reply is shaped like the matching example in UiPath/cli
packages/rules-tool/src/commands/eval-run.ts (`runs list`, `status`, `results`).
"""

import json
import shutil
import sys
import uuid
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TASKS = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(TASKS / "_shared"))

import check_eval_run as ce  # noqa: E402

PROJECT = TASKS / "edit" / "templates" / "initial_table" / "RiskRulesSolution" / "RiskRules"
RUN_ID, OLD_RUN_ID = "a1b2c3d4-0000-0000-0000-000000000101", "a1b2c3d4-0000-0000-0000-000000000102"
CASES = [({"creditScore": 550, "income": 90000}, "High"), ({"creditScore": 700, "income": 0}, "Low")] + [
    (case, band) for case, band in zip(ce.BOUNDARIES, ["High", "Medium", "High", "Medium", "Low"])]

FAKE_UIP = """#!/usr/bin/env python3
import json, os, sys, time
args = sys.argv[1:]
verb = args[3] + (" --only-failed" if "--only-failed" in args else "")
reply = json.load(open(os.environ["FAKE_UIP_SPEC"]))[verb]
time.sleep(reply.get("sleep", 0))
if reply.get("run_id") and args[4] != reply["run_id"]:
    print(json.dumps({"Result": "Failure", "Message": "wrong run " + args[4]}))
    sys.exit(1)
print(reply["stdout"] if isinstance(reply["stdout"], str) else json.dumps(reply["stdout"]))
sys.exit(reply.get("code", 0))
"""


def envelope(code: str, data: object) -> dict:
    return {"Result": "Success", "Code": code, "Data": data}


def row(name: str, score: float = 1) -> dict:
    return {"DataPoint": name, "Status": "Completed", "Score": score, "EvaluatorScores": f"exact: {score}",
            "Tokens": "-", "Duration": "1.2s", "Error": "-"}


def set_run(run_id: str, created: str) -> dict:
    return {"EvalSetRunId": run_id, "Status": "Completed", "Score": 1, "DataPoints": len(CASES),
            "Duration": "12.4s", "EvaluatorScores": "exact: 1", "CreatedAt": created}


def passing() -> dict:
    return {
        "list": {"stdout": envelope("RulesEvalRunList", [set_run(OLD_RUN_ID, "2026-11-20T10:00:00Z"),
                                                         set_run(RUN_ID, "2026-11-20T10:30:00Z")])},
        "status": {"run_id": RUN_ID, "stdout": envelope("RulesEvalRunStatus", {
            "EvalSetRunId": RUN_ID, "Status": "Completed", "Score": 1})},
        "results": {"run_id": RUN_ID,
                    "stdout": envelope("RulesEvalRunResults", [row(f"p{i}") for i in range(len(CASES))])},
        "results --only-failed": {"run_id": RUN_ID, "stdout": envelope("RulesEvalRunResults", [])},
    }


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    project = tmp_path / "RiskRules"
    shutil.copytree(PROJECT, project)
    evals = project / "evals" / "rule"
    (evals / "evaluators").mkdir(parents=True)
    (evals / "eval-sets").mkdir()
    (evals / "evaluators" / "exact-1.json").write_text(json.dumps(
        {"id": "exact-1", "name": "exact", "evaluatorTypeId": "uipath-exact-match",
         "evaluatorConfig": {"targetOutputKey": "*"}}), encoding="utf-8")
    points = []
    for i, (inputs, band) in enumerate(CASES):
        expected = {"decision1": {"riskBand": band}}
        points.append({"id": str(uuid.uuid4()), "name": f"p{i}", "inputs": inputs, "expectedOutput": expected,
                       "evaluationCriterias": {"exact-1": {"expectedOutput": expected}}})
    (evals / "eval-sets" / "policy.json").write_text(json.dumps(
        {"id": "s", "name": ce.SET_NAME, "evaluatorRefs": ["exact-1"], "evaluations": points}), encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "uip").write_text(FAKE_UIP, encoding="utf-8")
    (bin_dir / "uip").chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", f"{bin_dir}:{Path(sys.executable).parent}")
    monkeypatch.setattr(ce, "POLL_SECONDS", 0)

    def reply(spec: dict) -> None:
        path = tmp_path / "spec.json"
        path.write_text(json.dumps(spec), encoding="utf-8")
        monkeypatch.setenv("FAKE_UIP_SPEC", str(path))
    return reply


def grade(capsys) -> str:
    with pytest.raises(SystemExit) as exit_info:
        ce.check_run()
        raise SystemExit(0)
    out = capsys.readouterr().out
    return out if exit_info.value.code else f"PASS {out}"


def test_a_completed_latest_run_with_no_misses_passes(sandbox, capsys):
    sandbox(passing())
    out = grade(capsys)
    assert out.startswith("PASS") and f"OK: run {RUN_ID} completed" in out


@pytest.mark.parametrize("change, message", [
    ({"list": {"stdout": envelope("RulesEvalRunList", [])}}, "0 run(s) of Policy recorded"),
    ({"list": {"stdout": envelope("RulesEvalRunList", [set_run(RUN_ID, "2026-11-20T10:30:00Z")])}},
     "1 run(s) of Policy recorded"),
    ({"status": {"stdout": envelope("RulesEvalRunStatus", {"Status": "workloadFailed"})}},
     "ended 'workloadFailed', not Completed"),
    ({"results": {"stdout": envelope("RulesEvalRunResults", [row("p0")])}}, "scored 1 data points"),
    ({"results --only-failed": {"stdout": envelope("RulesEvalRunResults", [row("p3", 0)])}}, "missed ['p3']"),
    ({"status": {"stdout": "not json"}}, "with no JSON envelope"),
    ({"list": {"stdout": {"Result": "Failure", "Code": "RulesEvalRunList"}, "code": 1}}, "exited 1"),
])
def test_a_wrong_or_broken_run_fails(sandbox, capsys, change, message):
    sandbox({**passing(), **change})
    assert message in grade(capsys)


def test_the_latest_run_is_graded_not_the_first_listed(sandbox, capsys):
    spec = passing()
    spec["list"]["stdout"]["Data"].reverse()
    sandbox(spec)
    assert f"run {RUN_ID} completed" in grade(capsys)


def test_a_run_still_going_past_the_wait_fails(sandbox, capsys, monkeypatch):
    monkeypatch.setattr(ce, "WAIT_SECONDS", 0)
    sandbox({**passing(), "status": {"stdout": envelope("RulesEvalRunStatus", {"Status": "Running"})}})
    assert "ended 'Running', not Completed" in grade(capsys)


def test_a_hung_uip_fails_with_a_message(sandbox, capsys, monkeypatch):
    monkeypatch.setattr(ce, "CALL_TIMEOUT", 1)
    sandbox({**passing(), "list": {**passing()["list"], "sleep": 5}})
    assert "did not answer within 1 seconds" in grade(capsys)


def test_no_uip_on_path_fails_with_a_message(sandbox, capsys, monkeypatch):
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent))
    sandbox(passing())
    assert "uip is not on PATH" in grade(capsys)
