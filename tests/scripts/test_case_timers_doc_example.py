"""The timer example in the maestro-case skill is pinned and parses.

An earlier version started the chain after a semicolon with the builder inside
a comment (skills#5579 review), and nothing caught it; regex checks on the
example kept missing the next way it could drift. So the example is pinned as a
whole: `EXPECTED` is the verified block (it passed `case check --source`,
compiled and validated `--strict` by hand at builder SDK 6.130.1 and `uip`
1.207.0). Editing the example means editing `EXPECTED` too, on purpose, and
re-running that check. On top of the pin:

- syntax by a real parser, `node --check` (the example has no type annotations,
  so it is valid JavaScript; `test-helpers.yml` runs `setup-node`, so this runs
  in CI, and fails rather than skips there if node is missing);
- the splice sentence that says how the example fits a decompile-seeded source;
- `case-check --source` on the block verbatim, only where a builder SDK
  `case-check` is on PATH (not in CI).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "skills" / "uipath-maestro-case" / "references" / "case-timers.md"

EXPECTED = """
import { casePlan, manualTrigger, rule } from '@uipath/maestro-builder-sdk/case';

const manual = manualTrigger();
export default casePlan('timer-hold')
  .trigger(manual)
  .input({ holdFor: { type: 'string', default: 'PT10S' } }, { from: manual })
  .stage('Wait', (s) =>
    s.required().entryWhen(rule('case-entered'))
      .exitWhen(rule('required-tasks-completed'), { marksStageComplete: true })
      .task('Hold', (t) =>
        t.waitForTimer({ duration: '=js:vars.holdFor' }).required().entryWhen(rule('current-stage-entered'))))
  .completeWhen(rule('required-stages-completed'))
  .build();
"""


def _example(text: str | None = None) -> str:
    text = DOC.read_text(encoding="utf-8") if text is None else text
    blocks = [m.group(2) for m in re.finditer(r"^( *)```ts\n(.*?)\n\1```$", text, re.DOTALL | re.MULTILINE)]
    assert len(blocks) == 1, f"expected one ```ts block in {DOC.name}, found {len(blocks)}"
    return textwrap.dedent(blocks[0])


def _normalized(code: str) -> str:
    return " ".join(code.split())


def test_the_example_is_the_verified_block() -> None:
    assert _normalized(_example()) == _normalized(EXPECTED), (
        "the timer example changed: re-run `case check --source` (and compile, validate --strict) on it, "
        "then update EXPECTED in this test to the new block"
    )


def test_the_example_parses(tmp_path: Path) -> None:
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("node is not on PATH in CI; test-helpers.yml must run setup-node")
        pytest.skip("node is not on PATH")
    src = tmp_path / "example.mjs"
    src.write_text(_example() + "\n", encoding="utf-8")
    out = subprocess.run([node, "--check", str(src)], capture_output=True, text=True)
    assert out.returncode == 0, f"the example does not parse:\n{out.stderr}"


def test_the_example_says_how_it_fits_a_seeded_source() -> None:
    text = " ".join(DOC.read_text(encoding="utf-8").split())
    expected = (
        "Seeded source (SKILL.md step 5): splice only the `.input(...)` and `.stage(...)` calls into the "
        "decompiled chain, binding the input to the seeded trigger (`{ from: trigger1 }`; its plan id is "
        "`trigger_1`). Keep its `casePlan` id, `.name`, `.identifier` and `preserveCaseJson(...)`."
    )
    assert expected in text, "the splice sentence under the example changed; update it here on purpose"


@pytest.mark.skipif(shutil.which("case-check") is None, reason="no builder SDK case-check on PATH")
def test_the_example_passes_case_check(tmp_path: Path) -> None:
    src = tmp_path / "TimerHold.case.ts"
    src.write_text(_example() + "\n", encoding="utf-8")
    out = subprocess.run(["case-check", src.name, "--source"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
