"""The timer example in the maestro-case skill is one copyable chain.

Agents paste it as their `.case.ts`. An earlier version started the chain after
a semicolon with the builder inside a comment (skills#5579 review), and nothing
caught it. The structural tier runs in CI (test-helpers.yml): one chain from
import to `.build()`, and the timer reads an input the example declares. The SDK
tier runs `case-check --source` on the block verbatim only where a builder SDK
`case-check` is on PATH (not in CI); it proves the block parses and imports, not
that it validates.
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


def test_the_example_is_one_chain_from_import_to_build() -> None:
    code = _example()
    assert code.startswith("import { casePlan, manualTrigger, rule } from '@uipath/maestro-builder-sdk/case';")
    chain = code[code.index("export default casePlan(") :]
    assert chain.rstrip().endswith(".build();")
    assert chain.count(";") == 1, "a semicolon inside the chain ends the statement early"
    assert re.search(r"^const manual = manualTrigger\(\);$", code, re.MULTILINE), "the manual trigger is not declared on its own line"
    imported = set(re.match(r"import \{([^}]*)\}", code).group(1).replace(" ", "").split(","))
    called = set(re.findall(r"(?<![.\w])(\w+)\(", code)) - {"import"}
    assert called <= imported, f"called but not imported: {sorted(called - imported)}"
    for part in (".trigger(manual)", "{ from: manual }", ".completeWhen("):
        assert part in chain


def test_the_timer_reads_an_input_the_example_declares() -> None:
    chain = _example()
    read = re.search(r"waitForTimer\(\{\s*duration:\s*['\"]=js:vars\.(\w+)['\"]\s*,?\s*\}\)", chain)
    assert read, "the timer does not read a variable as =js:vars.<id> (or its call shape changed)"
    block = re.search(r"\.input\(\{(.*?)\}\s*,\s*\{\s*from:", chain, re.DOTALL)
    assert block, "the example declares no input bound to a trigger"
    declared = set(re.findall(r"(\w+)\s*:\s*\{\s*type\s*:", block.group(1)))
    assert read.group(1) in declared, f"the timer reads vars.{read.group(1)} but the example declares {sorted(declared)}"


@pytest.mark.skipif(shutil.which("case-check") is None, reason="no builder SDK case-check on PATH")
def test_the_example_passes_case_check(tmp_path: Path) -> None:
    src = tmp_path / "TimerHold.case.ts"
    src.write_text(_example() + "\n", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"type":"module"}')
    out = subprocess.run(["case-check", src.name, "--source"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
