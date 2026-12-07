"""The timer example in the maestro-case skill is one copyable chain.

Agents paste it as their `.case.ts`. An earlier version started the chain after
a semicolon with the builder inside a comment (skills#5579 review), and nothing
caught it. The structural tier always runs; the SDK tier runs `case-check
--source` on the block verbatim when a builder SDK `case-check` is on PATH.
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
    for part in (".trigger(manual)", "{ from: manual }", "waitForTimer({ duration: '=js:vars.holdFor' })", ".completeWhen("):
        assert part in chain


@pytest.mark.skipif(shutil.which("case-check") is None, reason="no builder SDK case-check on PATH")
def test_the_example_passes_case_check(tmp_path: Path) -> None:
    src = tmp_path / "TimerHold.case.ts"
    src.write_text(_example() + "\n", encoding="utf-8")
    (tmp_path / "package.json").write_text('{"type":"module"}')
    out = subprocess.run(["case-check", src.name, "--source"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
