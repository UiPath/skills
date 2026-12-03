"""smoke-skills.yml: the eval report is uploaded only after scrub-run-artifacts.py succeeded."""

from __future__ import annotations

import importlib.util
import pathlib
import re

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/smoke-skills.yml"
EXPERIMENT = ROOT / "tests/experiments/smoke.yaml"
SCRUB = ROOT / ".github/scripts/scrub-run-artifacts.py"
SECRET_REF = re.compile(r"\$\{\{\s*secrets\.(\w+)\s*\}\}")
EVAL = re.compile(r"^\s*coder-eval run ", re.MULTILINE)


def _runs_eval(step):
    return bool(EVAL.search(step.get("run", "")))


def _steps():
    for job in yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"].values():
        steps = job.get("steps", [])
        if any(_runs_eval(s) for s in steps):
            return steps
    raise AssertionError("no job runs coder-eval")


def _index(steps, predicate, what):
    found = [i for i, s in enumerate(steps) if predicate(s)]
    assert len(found) == 1, f"expected one {what} step, found {len(found)}"
    return found[0]


def _scrub_index(steps):
    return _index(steps, lambda s: "scrub-run-artifacts.py /tmp/runs" in s.get("run", ""), "scrub")


def _secrets(step):
    return {m for v in (step.get("env") or {}).values() for m in SECRET_REF.findall(str(v))}


def test_the_scrub_always_runs_and_has_an_id():
    scrub = _steps()[_scrub_index(_steps())]
    assert "always()" in str(scrub.get("if", ""))
    assert scrub.get("id")


def test_nothing_is_uploaded_unless_the_scrub_succeeded():
    steps = _steps()
    i = _scrub_index(steps)
    uploads = [j for j, s in enumerate(steps) if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert uploads, "expected the eval report upload"
    # The whole condition, so no `||` or extra clause can let a failed or skipped scrub through.
    condition = f"always() && steps.{steps[i]['id']}.outcome == 'success'"
    for j in uploads:
        assert j > i, f"{steps[j].get('name')!r} uploads before the scrub"
        assert " ".join(str(steps[j].get("if", "")).split()) == condition, f"{steps[j].get('name')!r} does not require the scrub"


def test_steps_that_read_full_task_results_run_before_the_scrub():
    # The scrub rebuilds task.json without llm_review, pre_run_results or stderr.
    steps = _steps()
    i = _scrub_index(steps)
    readers = [j for j, s in enumerate(steps) if "task.json" in s.get("run", "")]
    assert readers, "expected the summary and gate steps"
    assert all(j < i for j in readers), [steps[j].get("name") for j in readers if j > i]


def test_the_scrub_gets_every_secret_the_mint_and_the_sandbox_get():
    steps = _steps()
    scrub = steps[_scrub_index(steps)]
    mint = steps[_index(steps, lambda s: "rotate-auth.sh" in s.get("run", ""), "mint")]
    smoke = steps[_index(steps, _runs_eval, "coder-eval")]
    assert _secrets(mint) | _secrets(smoke) <= _secrets(scrub)
    spec = importlib.util.spec_from_file_location("scrub", SCRUB)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert set(scrub["env"]) <= set(mod.SECRET_ENV), "the scrub only reads the names in SECRET_ENV"


def test_tokens_are_minted_through_the_recording_rotation():
    # The scrub fails closed in CI without $RUNNER_TEMP/issued-tokens, which only rotate-auth.sh writes.
    steps = _steps()
    assert not any("refresh-auth.sh" in s.get("run", "") for s in steps), "mint via rotate-auth.sh, not refresh-auth.sh"
    mint = _index(steps, lambda s: "rotate-auth.sh" in s.get("run", ""), "mint")
    assert mint < _index(steps, _runs_eval, "coder-eval")


def test_sandboxes_only_get_a_read_only_seed_of_the_login():
    # Each sandbox copies the seed without the refresh token, so it cannot mint a token the record lacks.
    experiment = yaml.safe_load(EXPERIMENT.read_text(encoding="utf-8"))
    mounts = experiment["defaults"]["sandbox"]["docker"]["extra_mounts"]
    uipath = [m for m in mounts if m.split(":", 1)[0] == "~/.uipath"]
    assert uipath and all(m.endswith(":ro") and ":/.uipath:" not in m for m in uipath), uipath
    assert experiment["defaults"]["pre_run"][0]["command"] == "seed-uipath-auth"
