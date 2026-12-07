"""The timer example in the maestro-case skill is one copyable chain.

Agents paste it as their `.case.ts`. An earlier version started the chain after
a semicolon with the builder inside a comment (skills#5579 review), and nothing
caught it. The structural tier runs in CI (test-helpers.yml): one chain from
import to `.build()`, and the timer reads an input the example declares. The SDK
tier runs `case-check --source` on the block verbatim only where a builder SDK
`case-check` is on PATH (not in CI). On SDK 6.130.1 that also rejects an unbound
`vars.<id>` (CASE_MGMT_REFERENCE_UNBOUND); below the skill's 6.70.7 minimum it
confirms parsing only. Neither proves `validate --strict`.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "skills" / "uipath-maestro-case" / "references" / "case-timers.md"


def _example() -> str:
    blocks = re.findall(r"^   ```ts\n(.*?)\n   ```$", DOC.read_text(encoding="utf-8"), re.DOTALL | re.MULTILINE)
    assert len(blocks) == 1, f"expected one ts block in {DOC.name}, found {len(blocks)}"
    return "\n".join(line[3:] if line.startswith("   ") else line for line in blocks[0].splitlines())


BUILDERS = ("casePlan", "manualTrigger", "rule")


def _code_only(code: str) -> str:
    """The example with // and /* */ comments removed, so a commented-out line does not count."""
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    return re.sub(r"//[^\n]*", "", code)


def test_the_example_is_one_chain_from_import_to_build() -> None:
    code = _code_only(_example())
    imp = re.search(r"^import\s*\{([^}]*)\}\s*from\s*['\"]@uipath/maestro-builder-sdk/case['\"];?", code, re.MULTILINE)
    assert imp, "the example has no `import { ... } from '@uipath/maestro-builder-sdk/case'`"
    imported = {name.strip() for name in imp.group(1).split(",") if name.strip()}
    for name in BUILDERS:
        if re.search(rf"(?<![.\w]){name}\(", code):
            assert name in imported, f"the example calls {name}() but does not import it"
    assert re.search(r"^const manual = manualTrigger\(\);", code, re.MULTILINE), (
        "the example does not declare `const manual = manualTrigger();` as code"
    )
    start = code.find("export default casePlan(")
    assert start >= 0, "the example does not `export default casePlan(...)`"
    chain = code[start:]
    assert re.search(r"\.build\(\)\s*;\s*$", chain), "the chain does not end with `.build();`"
    assert re.search(r"\.trigger\(\s*manual\s*\)", chain), "the chain does not call `.trigger(manual)`"
    assert re.search(r"\{\s*from\s*:\s*manual\s*\}", chain), "no input is bound with `{ from: manual }`"
    assert ".completeWhen(" in chain, "the chain has no `.completeWhen(...)`"
    statement_ends = [m.start() for m in re.finditer(r";\s*\n(?=\S)|;\s*$", chain)]
    assert len(statement_ends) == 1, "the chain is split into several statements; keep it one expression ending in `.build();`"


def test_the_timer_reads_an_input_the_example_declares() -> None:
    code = _code_only(_example())
    read = re.search(r"waitForTimer\(\s*\{[^}]*?duration\s*:\s*[`'\"]=js:vars\.(\w+)[`'\"]", code)
    assert read, "the timer does not read a variable as `duration: '=js:vars.<id>'`"
    declared: set[str] = set()
    for block in re.finditer(r"\.input\(\s*\{(.*?)\}\s*,\s*\{\s*from\s*:", code, re.DOTALL):
        depth = 0
        for token in re.finditer(r"[{}]|['\"]?(\w+)['\"]?\s*:", block.group(1)):
            if token.group(0) == "{":
                depth += 1
            elif token.group(0) == "}":
                depth -= 1
            elif depth == 0:
                declared.add(token.group(1))
    assert declared, "could not read the declared input names (top-level keys of `.input({ ... }, { from })`)"
    assert read.group(1) in declared, f"the timer reads vars.{read.group(1)} but the example declares {sorted(declared)}"


@pytest.mark.skipif(shutil.which("case-check") is None, reason="no builder SDK case-check on PATH")
def test_the_example_passes_case_check(tmp_path: Path) -> None:
    src = tmp_path / "TimerHold.case.ts"
    src.write_text(_example() + "\n", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"type":"module"}')
    out = subprocess.run(["case-check", src.name, "--source"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
