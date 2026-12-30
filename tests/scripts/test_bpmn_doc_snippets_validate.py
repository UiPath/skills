"""Compile every complete BPMN pattern, and the variable-update examples, on the released SDK.

`uip maestro bpmn validate` is what an agent runs on a copied snippet. A fence
that only typechecks, or a one-liner whose source the validator rejects, still
ships. This runs each complete `export default bpmn` program under
`references/patterns/`, plus the plain-task, script-task, and business-rule
`outputRows` examples, the payload example in `bpmn-runtime.md` and the
`minimal-shape.md` programs, against published
`@uipath/maestro-builder-sdk` 6.129.2. `Status == Valid` is not enough: a
runtime example may emit only the warning its text says it keeps, and a pattern
sketch only the warnings its placeholder send tasks produce. Every program under
`examples/` validates, apart from MISSING_BINDING on placeholder connections,
with no warning beyond the one it keeps and PLATFORM_BINDINGS_UNVERIFIED, which
says the connections were not checked against a tenant.
The decision-review pattern's compiled "High confidence" condition is also
evaluated in node against sample rule responses.

Fragments (a gateway arm, a call with placeholders) are not programs and are
left out. The fixture installs exact versions of public `@uipath/cli` 1.207.0,
the SDK, and the tool the CLI would otherwise fetch at run time, with
`--ignore-scripts`, in its temporary directory, so no `uip` on PATH is used or
needed. Every `uip` call gets an empty home, so no login or pulled registry on
the machine is read, and the examples compile against the two connector actions
in `support/bpmn-connector-library`; nothing past the npm install needs the
network. A missing `npm` fails the executable cases; they do not skip.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "uipath-maestro-bpmn"
PATTERNS = SKILL / "references" / "patterns"
EXAMPLES = SKILL / "examples"
RUNTIME = SKILL / "references" / "bpmn-runtime.md"
SDK = "6.129.2"
CLI = "1.207.0"
# The tool CLI 1.207.0 otherwise installs into the project at run time, unpinned
# and outside this fixture's npm flags.
TOOL = "1.207.0"
# Exact versions only, installed with --ignore-scripts: neither package needs an
# install script (the CLI's optional kerberos build is not used by `maestro bpmn`).
DEPENDENCIES = {"@uipath/cli": CLI, "@uipath/maestro-builder-sdk": SDK, "@uipath/maestro-tool": TOOL}
# Without it, uip's daily freshness check moves the tool to the newest release on its line.
UIP_ENV = {**os.environ, "UIPATH_CLI_DISABLE_VERSION_SYNC": "1"}
# The two connector actions the examples call, from the published connectors
# library (icon URLs blanked), so compile needs no login, pull or network.
LIBRARY = Path(__file__).resolve().parent / "support" / "bpmn-connector-library"

IMPORT = "import { bpmn } from '@uipath/maestro-builder-sdk/bpmn';"
FENCE = re.compile(r"```ts\n(.*?)```", re.DOTALL)
CALL = re.compile(r"(\.(?:task|scriptTask)\('sum')")


def _programs() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    docs = sorted(PATTERNS.glob("*.md")) + [RUNTIME, SKILL / "references" / "minimal-shape.md"]
    for path in docs:
        text = path.read_text(encoding="utf-8")
        for index, block in enumerate(FENCE.findall(text)):
            if "export default bpmn" not in block:
                continue
            if "@uipath/maestro-builder-sdk/bpmn" not in block:
                block = f"{IMPORT}\n\n{block}"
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
        f"{IMPORT}\n\n"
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
    if shutil.which("npm") is None:
        pytest.fail("npm is required; the tests job in test-helpers.yml sets up Node")
    dest = tmp_path_factory.mktemp("maestro-sdk")
    (dest / "package.json").write_text(
        json.dumps({"private": True, "type": "module", "dependencies": DEPENDENCIES}),
        encoding="utf-8",
    )
    installed = subprocess.run(
        [
            "npm", "install", "--ignore-scripts", "--no-audit", "--no-fund",
            "--registry=https://registry.npmjs.org",
        ],
        cwd=dest,
        capture_output=True,
        text=True,
    )
    assert installed.returncode == 0, installed.stderr or installed.stdout
    assert _uip(dest).is_file(), "npm install did not create node_modules/.bin/uip"
    (dest / "home").mkdir()
    return dest


def _uip(sdk_dir: Path) -> Path:
    return sdk_dir / "node_modules" / ".bin" / "uip"


def _env(sdk_dir: Path) -> dict[str, str]:
    """An empty home, so no login, profile or pulled registry on this machine reaches uip, as in CI."""
    home = str(sdk_dir / "home")
    return {**UIP_ENV, "HOME": home, "USERPROFILE": home}


def _warning_lines(payload: dict) -> list[str]:
    warnings = (payload.get("Data") or {}).get("Warnings")
    if not isinstance(warnings, str) or not warnings:
        return []
    return [line.strip()[2:].strip() for line in warnings.splitlines() if line.strip().startswith("- ")]


# A placeholder send task in a pattern sketch may warn that it invokes nothing. A
# runtime example emits no warnings, except that `rule-rows` keeps the user's
# untouched `auditId` row and its one UNMARKED_VARIABLE_UPDATE.
_KEPT_WARNING = {"rule-rows": ("UNMARKED_VARIABLE_UPDATE", "'auditId'")}
_PROGRAM_ID = re.compile(r"bpmn\('([^']+)'\)")


def _program_id(source: str) -> str:
    match = _PROGRAM_ID.search(source)
    return match.group(1) if match else ""


def _unexpected_warnings(name: str, program: str, lines: list[str]) -> list[str]:
    if "/patterns/" in name:
        return [line for line in lines if "has no uipath:activity payload" not in line]
    kept = _KEPT_WARNING.get(program)
    if kept is None:
        return lines
    matches = [line for line in lines if all(token in line for token in kept)]
    if len(matches) != 1:
        return lines + [f"expected exactly one warning with {kept}"]
    return [line for line in lines if line is not matches[0]]


def _validate(sdk_dir: Path, slug: str, source: str, case: str) -> None:
    src = sdk_dir / f"{slug}.ts"
    bpmn = sdk_dir / f"{slug}.bpmn"
    src.write_text(source if source.endswith("\n") else source + "\n", encoding="utf-8")
    compiled = subprocess.run(
        [str(_uip(sdk_dir)), "maestro", "bpmn", "compile", str(src), "-o", str(bpmn)],
        cwd=sdk_dir,
        env=_env(sdk_dir),
        capture_output=True,
        text=True,
    )
    assert compiled.returncode == 0, compiled.stderr or compiled.stdout
    formatted = subprocess.run(
        [str(_uip(sdk_dir)), "maestro", "bpmn", "format", str(bpmn)],
        cwd=sdk_dir,
        env=_env(sdk_dir),
        capture_output=True,
        text=True,
    )
    assert formatted.returncode == 0, formatted.stderr or formatted.stdout
    validated = subprocess.run(
        [str(_uip(sdk_dir)), "maestro", "bpmn", "validate", str(bpmn)],
        cwd=sdk_dir,
        env=_env(sdk_dir),
        capture_output=True,
        text=True,
    )
    payload = _last_json(validated.stdout)
    status = (payload.get("Data") or {}).get("Status")
    assert validated.returncode == 0 and status == "Valid", payload.get("Instructions") or payload
    manifest = json.loads((sdk_dir / "package.json").read_text(encoding="utf-8"))
    assert manifest["dependencies"] == DEPENDENCIES, f"uip installed a package at run time: {manifest['dependencies']}"
    unexpected = _unexpected_warnings(case, _program_id(source), _warning_lines(payload))
    assert unexpected == [], unexpected
    if _program_id(source) == "claims-review":
        _check_review_gate(bpmn)
    if _program_id(source) == "rule-rows":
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


# Rule responses the compiled "High confidence" condition sees, and whether it
# takes the automatic route. A missing response or decision must not throw, and
# a string "true" or a number 1 is not a pass.
_GATE_CASES = [
    ({"aiConfidenceLevel": 0.9, "validate_businessRuleResponse": {"decision1": {"passed": True}}}, True),
    ({"aiConfidenceLevel": 0.5, "validate_businessRuleResponse": {"decision1": {"passed": True}}}, False),
    ({"aiConfidenceLevel": 0.9, "validate_businessRuleResponse": {"decision1": {"passed": "true"}}}, False),
    ({"aiConfidenceLevel": 0.9, "validate_businessRuleResponse": {"decision1": {"passed": 1}}}, False),
    ({"aiConfidenceLevel": 0.9, "validate_businessRuleResponse": {"decision1": {"passed": False}}}, False),
    ({"aiConfidenceLevel": 0.9, "validate_businessRuleResponse": {}}, False),
    ({"aiConfidenceLevel": 0.9}, False),
]


def _check_review_gate(bpmn: Path) -> None:
    ns = {"bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL"}
    flows = ElementTree.parse(bpmn).getroot().findall(".//bpmn:sequenceFlow[@name='High confidence']", ns)
    assert len(flows) == 1, "no single 'High confidence' flow"
    condition = flows[0].findtext("bpmn:conditionExpression", default="", namespaces=ns)
    assert condition.startswith("=js:"), condition
    script = (
        "const expr = process.argv[1];"
        "const cases = JSON.parse(process.argv[2]);"
        "const gate = new Function('vars', 'return (' + expr + ');');"
        "console.log(JSON.stringify(cases.map((vars) => Boolean(gate(vars)))));"
    )
    evaluated = subprocess.run(
        ["node", "-e", script, condition[len("=js:"):], json.dumps([vars for vars, _taken in _GATE_CASES])],
        capture_output=True,
        text=True,
    )
    assert evaluated.returncode == 0, evaluated.stderr
    assert json.loads(evaluated.stdout) == [taken for _vars, taken in _GATE_CASES], condition


def test_snippet_set_is_nonempty() -> None:
    assert len(_programs()) >= 10
    assert len(_inline_calls()) == 2
    ids = {_program_id(source) for _name, source in _programs()}
    assert {"rule-rows", "payloads", "claims-review"} <= ids, ids


_AGE_BYPASS = "--safe-chain-skip-minimum-package-age"
_AGE_EXCLUSION = "SAFE_CHAIN_MINIMUM_PACKAGE_AGE_EXCLUSIONS"


def _age_settings(workflow: str) -> tuple[list[str], list[str]]:
    """Every string that passes the age bypass, and every age exclusion, at any level of the workflow."""
    bypasses: list[str] = []
    exclusions: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == _AGE_EXCLUSION:
                    exclusions.append(str(value))
                walk(key)
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, str) and _AGE_BYPASS in node:
            bypasses.append(node)

    walk(yaml.safe_load(workflow))
    return bypasses, exclusions


def test_workflow_scopes_the_package_age_exclusion() -> None:
    workflow = (ROOT / ".github/workflows/test-helpers.yml").read_text(encoding="utf-8")
    assert _age_settings(workflow) == ([], ["@uipath/maestro-builder-sdk"])


_CASES = _programs() + _inline_calls()


def test_warning_check_allows_only_the_documented_warnings() -> None:
    audit = "[rule] UNMARKED_VARIABLE_UPDATE: 'rule' writes 'auditId' without a variable update"
    tier = "[rule] UNMARKED_VARIABLE_UPDATE: 'rule' writes 'tier' without a variable update"
    runtime = "skills/uipath-maestro-bpmn/references/bpmn-runtime.md#6"
    assert _unexpected_warnings(runtime, "rule-rows", [audit]) == []
    assert _unexpected_warnings(runtime, "rule-rows", [audit, tier]) == [tier]
    assert _unexpected_warnings(runtime, "rule-rows", []) != []
    assert _unexpected_warnings(runtime, "payloads", [audit]) == [audit]
    assert _unexpected_warnings(runtime, "payloads", []) == []
    sketch = "skills/uipath-maestro-bpmn/references/patterns/ai-decision-review-guide.md#0"
    send = '[bpmn:sendTask#notify "Tell requester"] sendTask has no uipath:activity payload, so it invokes nothing'
    unmarked = "[analyze] UNMARKED_VARIABLE_UPDATE: 'Score claim' writes 'aiDecision' without a variable update"
    assert _unexpected_warnings(sketch, "claims-review", [send]) == []
    assert _unexpected_warnings(sketch, "claims-review", [unmarked, send]) == [unmarked]
    fresh = "[start] VARIABLE_NOT_SET: vars.claim"
    assert _unexpected_warnings(sketch, "claims-review", [fresh]) == [fresh]


@pytest.mark.parametrize("name,source", _CASES, ids=[name for name, _source in _CASES])
def test_snippet_validates_on_released_sdk(sdk_dir: Path, name: str, source: str) -> None:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")
    _validate(sdk_dir, slug, source, name)


_EXAMPLES = sorted(EXAMPLES.glob("*.bpmn.ts"))
# The imported InvoiceApproval process keeps its original reference to `poCount2`.
_KEPT_EXAMPLE_WARNING = {"InvoiceApproval.bpmn.ts": ("MISSING_REFERENCED_VARIABLE", "poCount2")}


@pytest.mark.parametrize("path", _EXAMPLES, ids=[path.name for path in _EXAMPLES])
def test_example_validates_without_unexpected_warnings(sdk_dir: Path, path: Path) -> None:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", path.name).strip("-")
    src = sdk_dir / f"{slug}.ts"
    bpmn = sdk_dir / f"{slug}.bpmn"
    src.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    for args in (["compile", str(src), "-o", str(bpmn), "--library", str(LIBRARY)], ["format", str(bpmn)]):
        step = subprocess.run(
            [str(_uip(sdk_dir)), "maestro", "bpmn", *args], cwd=sdk_dir, env=_env(sdk_dir), capture_output=True, text=True
        )
        assert step.returncode == 0, step.stderr or step.stdout
    validated = subprocess.run(
        [str(_uip(sdk_dir)), "maestro", "bpmn", "validate", str(bpmn)],
        cwd=sdk_dir,
        env=_env(sdk_dir),
        capture_output=True,
        text=True,
    )
    payload = _last_json(validated.stdout)
    findings = f"{payload.get('Instructions') or ''}\n{(payload.get('Data') or {}).get('Warnings') or ''}"
    lines = [line.strip() for line in findings.splitlines() if line.strip().startswith("- ")]
    errors = [line for line in lines if "[error]" in line]
    assert (payload.get("Data") or {}).get("Status") == "Valid" or errors, payload
    assert all("MISSING_BINDING" in line for line in errors), errors
    # With no login, validate cannot check connections against a tenant and says so.
    warnings = [line for line in lines if line not in errors and "PLATFORM_BINDINGS_UNVERIFIED" not in line]
    kept = _KEPT_EXAMPLE_WARNING.get(path.name)
    if kept:
        matched = [line for line in warnings if all(token in line for token in kept)]
        assert len(matched) == 1, warnings
        warnings = [line for line in warnings if line not in matched]
    assert warnings == [], warnings


# Every typed process call but `.startAgent()`, which writes its own binding pair.
_PROCESS_CALL = re.compile(r"\.(?:startProcess|executeApiWorkflow|startAgenticProcess|startCaseProcess)\('")


def _process_call_snippets() -> list[tuple[str, str]]:
    return [
        (f"{RUNTIME.name}#{index}", block)
        for index, block in enumerate(FENCE.findall(RUNTIME.read_text(encoding="utf-8")))
        if _PROCESS_CALL.search(block)
    ]


def _process_call_program(block: str) -> str:
    chain = block[re.search(r"^\s*\.\w+\(", block, re.MULTILINE).start() :].rstrip()
    if ".startEvent(" not in chain:
        call = _PROCESS_CALL.search(chain).start()
        chain = f"{chain[:call]}.startEvent('start')\n  {chain[call:]}"
    return (
        f"{IMPORT}\n"
        "export default bpmn('calls').flowMode('sequence').var('annualIncome', 'number')\n"
        f"{chain}\n  .endEvent('done')\n  .build();\n"
    )


def test_documented_process_calls_cover_deployed_and_in_solution() -> None:
    blocks = "".join(block for _name, block in _process_call_snippets())
    assert "<FOLDER_PATH>.<PROCESS_NAME>" in blocks and "CreditAssessment" in blocks


@pytest.mark.parametrize("name,block", _process_call_snippets(), ids=[n for n, _b in _process_call_snippets()])
def test_documented_process_call_reads_one_binding_pair(sdk_dir: Path, name: str, block: str) -> None:
    """`refresh` lists a called process from this pair, and the designer finds it in the solution by it."""
    src, bpmn = sdk_dir / "calls.ts", sdk_dir / "calls.bpmn"
    src.write_text(_process_call_program(block), encoding="utf-8")
    compiled = subprocess.run(
        [str(_uip(sdk_dir)), "maestro", "bpmn", "compile", str(src), "-o", str(bpmn)],
        cwd=sdk_dir,
        env=_env(sdk_dir),
        capture_output=True,
        text=True,
    )
    assert compiled.returncode == 0, compiled.stderr or compiled.stdout
    root = ElementTree.parse(bpmn).getroot()
    bindings = {f"=bindings.{el.get('id')}": el for el in root.iter() if el.tag.endswith("}binding")}
    context = [el for el in root.iter() if el.tag.endswith("}input") and el.get("name") in ("name", "folderPath")]
    pair = {el.get("name"): bindings[el.get("value")] for el in context}
    assert set(pair) == {"name", "folderPath"}, pair
    assert all(half.get("propertyAttribute") == attribute for attribute, half in pair.items())
    assert len({(b.get("resource"), b.get("resourceKey"), b.get("resourceSubType")) for b in pair.values()}) == 1
