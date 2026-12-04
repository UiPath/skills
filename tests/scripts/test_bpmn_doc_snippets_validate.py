"""Compile every complete BPMN pattern, and the variable-update examples, on the released SDK.

`uip maestro bpmn validate` is what an agent runs on a copied snippet. A fence
that only typechecks, or a one-liner whose source the validator rejects, still
ships. This runs each complete `export default bpmn` program under
`references/patterns/`, plus the plain-task, script-task, and business-rule
`outputRows` examples in `bpmn-runtime.md`, against published
`@uipath/maestro-builder-sdk` 6.129.1. `Status == Valid` is not enough: a
recipe program must emit no warnings, and a pattern sketch may emit only the
warnings its `outputs` maps and placeholder send tasks already produce.

Fragments (a gateway arm, a call with placeholders) are not programs and are
left out. The contract job installs `@uipath/cli` and Node. A missing `uip` or `npm`
fails the executable cases; they do not skip.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "uipath-maestro-bpmn"
PATTERNS = SKILL / "references" / "patterns"
RUNTIME = SKILL / "references" / "bpmn-runtime.md"
SDK = "6.129.1"

FENCE = re.compile(r"```ts\n(.*?)```", re.DOTALL)
CALL = re.compile(r"(\.(?:task|scriptTask)\('sum')")


def _programs() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    docs = sorted(PATTERNS.glob("*.md")) + [RUNTIME]
    for path in docs:
        text = path.read_text(encoding="utf-8")
        for index, block in enumerate(FENCE.findall(text)):
            if "export default bpmn" not in block:
                continue
            found.append((f"{path.relative_to(ROOT)}#{index}", block))
    return found


def _inline_calls() -> list[tuple[str, str]]:
    text = RUNTIME.read_text(encoding="utf-8")
    found: list[tuple[str, str]] = []
    for match in CALL.finditer(text):
        start = match.start(1)
        open_paren = text.find("(", start)
        depth = 0
        end = None
        for index in range(open_paren, len(text)):
            if text[index] == "(":
                depth += 1
            elif text[index] == ")":
                depth -= 1
                if depth == 0:
                    end = index
                    break
        assert end is not None
        call = text[start : end + 1]
        kind = "task" if call.startswith(".task(") else "script"
        found.append((f"bpmn-runtime.md#{kind}", _wrap(call, kind)))
    return found


def _wrap(call: str, kind: str) -> str:
    return (
        "import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';\n\n"
        f"export default bpmn('{kind}-rows')\n"
        f"  .name('{kind}')\n"
        "  .flowMode('sequence')\n"
        "  .var('total', 'number')\n"
        "  .startEvent('start')\n"
        f"  {call}\n"
        "  .endEvent('done')\n"
        "  .build();\n"
    )


def _last_json(stdout: str) -> dict:
    decoder = json.JSONDecoder()
    last = None
    index = 0
    while True:
        start = stdout.find("{", index)
        if start < 0:
            break
        try:
            obj, end = decoder.raw_decode(stdout, start)
        except json.JSONDecodeError:
            index = start + 1
            continue
        if isinstance(obj, dict) and ("Result" in obj or "Data" in obj):
            last = obj
        index = end
    if last is None:
        raise AssertionError(stdout[-800:])
    return last


@pytest.fixture(scope="module")
def sdk_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    if shutil.which("uip") is None or shutil.which("npm") is None:
        pytest.fail("uip and npm are required; the contract job installs @uipath/cli and Node")
    dest = tmp_path_factory.mktemp("maestro-sdk")
    (dest / "package.json").write_text(
        json.dumps({"private": True, "type": "module", "dependencies": {"@uipath/maestro-builder-sdk": SDK}}),
        encoding="utf-8",
    )
    installed = subprocess.run(
        [
            "npm", "install", "--no-fund", "--no-audit",
            "--registry=https://registry.npmjs.org",
        ],
        cwd=dest,
        capture_output=True,
        text=True,
    )
    assert installed.returncode == 0, installed.stderr or installed.stdout
    return dest


def _warning_lines(payload: dict) -> list[str]:
    warnings = (payload.get("Data") or {}).get("Warnings")
    if not isinstance(warnings, str) or not warnings:
        return []
    return [line.strip()[2:].strip() for line in warnings.splitlines() if line.strip().startswith("- ")]


# Pattern sketches write process variables with builder `outputs`. Marking that
# row `custom: true` while it still reads `=result` is `VARIABLE_DOES_NOT_EXIST`
# on a string, number, or boolean, and a second mapping is rejected on an
# agent, a human task, and a message event. Those sketches may keep
# UNMARKED_VARIABLE_UPDATE, and a placeholder send task may warn that it
# invokes nothing. The runtime examples can carry the row as `custom: true`
# with a source that does not read `result`, so they must emit no warnings.
# Any other warning is unexpected.
def _unexpected_warnings(name: str, lines: list[str]) -> list[str]:
    if "/patterns/" not in name:
        return lines
    unexpected: list[str] = []
    for line in lines:
        if "UNMARKED_VARIABLE_UPDATE" in line or "has no uipath:activity payload" in line:
            continue
        unexpected.append(line)
    return unexpected


def _validate(sdk_dir: Path, slug: str, source: str, case: str) -> None:
    src = sdk_dir / f"{slug}.ts"
    bpmn = sdk_dir / f"{slug}.bpmn"
    src.write_text(source if source.endswith("\n") else source + "\n", encoding="utf-8")
    compiled = subprocess.run(
        ["uip", "maestro", "bpmn", "compile", str(src), "-o", str(bpmn)],
        cwd=sdk_dir,
        capture_output=True,
        text=True,
    )
    assert compiled.returncode == 0, compiled.stderr or compiled.stdout
    formatted = subprocess.run(
        ["uip", "maestro", "bpmn", "format", str(bpmn)],
        cwd=sdk_dir,
        capture_output=True,
        text=True,
    )
    assert formatted.returncode == 0, formatted.stderr or formatted.stdout
    validated = subprocess.run(
        ["uip", "maestro", "bpmn", "validate", str(bpmn)],
        cwd=sdk_dir,
        capture_output=True,
        text=True,
    )
    payload = _last_json(validated.stdout)
    status = (payload.get("Data") or {}).get("Status")
    assert validated.returncode == 0 and status == "Valid", payload.get("Instructions") or payload
    unexpected = _unexpected_warnings(case, _warning_lines(payload))
    assert unexpected == [], unexpected
    if "EligibilityRules" in source:
        artifact = bpmn.read_text(encoding="utf-8")
        for needle in (
            'default="EligibilityRules"',
            'default="Shared"',
            'resource="BusinessRule"',
            'propertyAttribute="folderPath"',
            'version="v3"',
            'name="folderPath"',
        ):
            assert needle in artifact, needle
        assert artifact.count('var="tier"') == 1
        assert artifact.count('var="auditId"') == 1


def test_snippet_set_is_nonempty() -> None:
    assert len(_programs()) >= 10
    assert len(_inline_calls()) == 2


def test_pattern_reads_the_rule_response() -> None:
    text = (PATTERNS / "ai-decision-review-guide.md").read_text(encoding="utf-8")
    assert "updates:" not in text
    predicate = (
        "vars.validate_businessRuleResponse && vars.validate_businessRuleResponse.decision1 "
        "&& vars.validate_businessRuleResponse.decision1.passed === true"
    )
    assert text.count(predicate) == 2
    assert "Work dispatch" not in text.split("## What to bind", 1)[1]


def test_runtime_does_not_put_outputrows_on_business_rule() -> None:
    text = RUNTIME.read_text(encoding="utf-8")
    rule = text.split("<!-- RULE:bpmn.orchestrator.business-rule -->", 1)[1].split("<!-- RULE:", 1)[0]
    assert ".businessRule()` has no `outputRows`" in rule
    assert "Keep existing `outputs` whose variable is not `<var>`" in rule
    assert "Each variable has exactly one row" in rule
    assert "=result.eligibility.id" in rule
    assert "The same text in `updates` is not" not in rule
    assert "typeVersion: 'v3'" in rule
    assert "not only `<var>`" in rule
    assert "Unrelated output rows stay" not in rule
    program = text.split("export default bpmn('rule-rows')", 1)[1].split(".build();", 1)[0]
    assert "source: '=js:vars.rule_businessRuleResponse.eligibility.id', custom: true" in program
    assert "source: '=result.eligibility.id'" not in program
    payloads = text.split("export default bpmn('payloads')", 1)[1].split(".build();", 1)[0]
    assert "source: '=js:vars.total', custom: true" in payloads
    assert "process: 'EligibilityRules'" not in rule
    assert "put those on that same `updates` map" not in rule
    updates = text.split("<!-- RULE:bpmn.brownfield.variable-updates -->", 1)[1].split("<!-- RULE:", 1)[0]
    assert ".task(id, { set })" in updates
    assert ".subProcess(" in updates
    assert "payload: { type: 'BPMN.Variables'" in updates
    assert "vars.sum" not in updates
    flavor = (ROOT / "skill-flavors/studioweb/uipath-maestro-bpmn/references/bpmn-runtime.md").read_text(encoding="utf-8")
    assert "Each variable has exactly one row" in flavor
    assert "not only `<var>`" in flavor
    assert "Unrelated output rows stay" not in flavor


# Built in two pieces so this file does not contain the contiguous flag.
_AGE_BYPASS = "--" + "safe-chain-skip-minimum-package-age"
_CONTRACT_JOB = "bpmn-contract-guards"
_AGE_EXCLUSION = "SAFE_CHAIN_MINIMUM_PACKAGE_AGE_EXCLUSIONS"


def _contract_job(text: str) -> dict[str, object]:
    loaded: object = yaml.safe_load(text)
    if not isinstance(loaded, dict):
        raise AssertionError("workflow is not a mapping")
    jobs = loaded.get("jobs")
    if not isinstance(jobs, dict) or _CONTRACT_JOB not in jobs:
        raise AssertionError(f"missing jobs.{_CONTRACT_JOB}")
    job = jobs[_CONTRACT_JOB]
    if not isinstance(job, dict):
        raise AssertionError(f"jobs.{_CONTRACT_JOB} is not a mapping")
    return job


def _step_surfaces(job: dict[str, object]) -> list[tuple[str, str]]:
    steps = job.get("steps")
    if not isinstance(steps, list):
        raise AssertionError(f"jobs.{_CONTRACT_JOB} has no steps")
    surfaces: list[tuple[str, str]] = []
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            raise AssertionError(f"step {index} is not a mapping")
        name = step.get("name")
        label = name if isinstance(name, str) and name else f"step {index}"
        run = step.get("run")
        if isinstance(run, str):
            surfaces.append((label, run))
        elif run is not None:
            raise AssertionError(f"{label} run is not a string")
        env = step.get("env")
        if env is None:
            continue
        if not isinstance(env, dict):
            raise AssertionError(f"{label} env is not a mapping")
        for key, value in env.items():
            surfaces.append((label, f"{key}={value}"))
    return surfaces


def _age_bypass_steps(text: str) -> list[str]:
    return [label for label, blob in _step_surfaces(_contract_job(text)) if _AGE_BYPASS in blob]


def _age_exclusions(text: str) -> list[str]:
    found: list[str] = []
    steps = _contract_job(text).get("steps")
    if not isinstance(steps, list):
        raise AssertionError(f"jobs.{_CONTRACT_JOB} has no steps")
    for step in steps:
        if not isinstance(step, dict):
            continue
        env = step.get("env")
        if isinstance(env, dict) and _AGE_EXCLUSION in env:
            found.append(str(env[_AGE_EXCLUSION]))
    return found


def _sample_workflow(install_run: str, later_run: str) -> str:
    return (
        "jobs:\n"
        "  bpmn-contract-guards:\n"
        "    steps:\n"
        "      - name: Install the CLI\n"
        f"        run: {install_run}\n"
        "      - name: Run BPMN contract guards\n"
        "        env:\n"
        f'          {_AGE_EXCLUSION}: "@uipath/maestro-builder-sdk"\n'
        "        run: pytest tests/scripts/test_bpmn_doc_snippets_validate.py\n"
        "  catalog-build-guards:\n"
        "    steps:\n"
        "      - name: Run catalog guard tests\n"
        f"        run: {later_run}\n"
    )


def test_contract_job_scopes_the_package_age_exclusion() -> None:
    workflow = (ROOT / ".github/workflows/test-helpers.yml").read_text(encoding="utf-8")
    assert _age_bypass_steps(workflow) == []
    assert _age_exclusions(workflow) == ["@uipath/maestro-builder-sdk"]
    assert _AGE_BYPASS not in Path(__file__).read_text(encoding="utf-8")


def test_age_bypass_in_the_install_step_is_caught() -> None:
    caught = _sample_workflow(
        f"npm install -g {_AGE_BYPASS} @uipath/cli@1.207.0",
        f"echo {_AGE_BYPASS}",
    )
    assert _age_bypass_steps(caught) == ["Install the CLI"]
    later_only = _sample_workflow(
        "npm install -g --registry=https://registry.npmjs.org @uipath/cli@1.207.0",
        f"echo {_AGE_BYPASS}",
    )
    assert _age_bypass_steps(later_only) == []


_CASES = _programs() + _inline_calls()


def test_warning_check_rejects_an_unmarked_recipe_and_a_new_pattern_warning() -> None:
    unmarked = "[rule] UNMARKED_VARIABLE_UPDATE: 'rule' writes 'auditId' without a variable update"
    runtime = "skills/uipath-maestro-bpmn/references/bpmn-runtime.md#6"
    assert _unexpected_warnings(runtime, [unmarked]) == [unmarked]
    sketch = "skills/uipath-maestro-bpmn/references/patterns/ai-decision-review-guide.md#0"
    assert _unexpected_warnings(sketch, [
        "[analyze] UNMARKED_VARIABLE_UPDATE: 'Score claim' writes 'aiDecision' without a variable update",
        '[bpmn:sendTask#notify "Tell requester"] sendTask has no uipath:activity payload, so it invokes nothing',
    ]) == []
    fresh = "[start] VARIABLE_NOT_SET: vars.claim"
    assert _unexpected_warnings(sketch, [fresh]) == [fresh]
    assert _unexpected_warnings(runtime, []) == []


@pytest.mark.parametrize("name,source", _CASES, ids=[name for name, _source in _CASES])
def test_snippet_validates_on_released_sdk(sdk_dir: Path, name: str, source: str) -> None:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")
    _validate(sdk_dir, slug, source, name)
