"""The timer example in the maestro-case skill is one valid module.

An earlier version started the chain after a semicolon with the builder inside
a comment (skills#5579 review), and nothing caught it. Syntax is checked by a
real parser, `node --check` (the example carries no type annotations, so it is
valid JavaScript); `test-helpers.yml` runs `setup-node`, so this runs in CI.
The semantic checks are what a parser cannot see: every builder called is
imported, the chain ends in `.build()`, an input is bound to the manual trigger,
and the timer reads an input the example declares. The SDK tier runs
`case-check --source` on the block verbatim only where a builder SDK
`case-check` is on PATH (not in CI); on SDK 6.130.1 that also rejects an unbound
`vars.<id>`. Neither tier proves `validate --strict`.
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
BUILDERS = ("casePlan", "manualTrigger", "rule")


def _example(text: str | None = None) -> str:
    text = DOC.read_text(encoding="utf-8") if text is None else text
    blocks = [m.group(2) for m in re.finditer(r"^( *)```ts\n(.*?)\n\1```$", text, re.DOTALL | re.MULTILINE)]
    assert len(blocks) == 1, f"expected one ```ts block in {DOC.name}, found {len(blocks)}"
    return textwrap.dedent(blocks[0])


def _code_only(code: str) -> str:
    """The example with string literals emptied first, then comments removed."""
    code = re.sub(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`(?:[^`\\]|\\.)*`", "''", code)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    return re.sub(r"//[^\n]*", "", code)


def _node() -> str:
    node = shutil.which("node")
    if node is None:
        if os.environ.get("CI"):
            pytest.fail("node is not on PATH in CI; test-helpers.yml must run setup-node")
        pytest.skip("node is not on PATH")
    return node


def test_the_example_is_a_valid_module(tmp_path: Path) -> None:
    src = tmp_path / "example.mjs"
    src.write_text(_example() + "\n", encoding="utf-8")
    out = subprocess.run([_node(), "--check", str(src)], capture_output=True, text=True)
    assert out.returncode == 0, f"the example does not parse:\n{out.stderr}"


def test_the_example_imports_what_it_calls_and_ends_in_build() -> None:
    code = _code_only(_example())
    imp = re.search(r"^import\s*\{([^}]*)\}\s*from\s*''", code, re.MULTILINE)
    assert imp, "the example has no `import { ... } from '@uipath/maestro-builder-sdk/case'`"
    imported = {name.strip().split(" as ")[-1] for name in imp.group(1).split(",") if name.strip()}
    for name in BUILDERS:
        if re.search(rf"(?<![.\w]){name}\(", code):
            assert name in imported, f"the example calls {name}() but does not import it"
    assert "export default casePlan(" in code, "the example does not `export default casePlan(...)`"
    assert re.search(r"\.build\(\)\s*;?\s*$", code), "the chain does not end with `.build()`"
    assert re.search(r"\{\s*from\s*:\s*manual\s*\}", code), "no input is bound with `{ from: manual }`"
    assert re.search(r"\b(?:const|let)\s+manual\s*=\s*manualTrigger\(", code), (
        "the example uses `manual` but does not declare `const manual = manualTrigger()` as code"
    )


def test_the_timer_reads_an_input_the_example_declares() -> None:
    raw = _example()
    read = re.search(r"waitForTimer\(\s*\{[^}]*?duration\s*:\s*[`'\"]=js:vars\.(\w+)[`'\"]", raw)
    assert read, "the timer does not read a variable as `duration: '=js:vars.<id>'`"
    declared: set[str] = set()
    for block in re.finditer(r"\.input\(\s*\{(.*?)\}\s*,\s*\{\s*from\s*:", raw, re.DOTALL):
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


def test_the_example_says_how_it_fits_a_seeded_source() -> None:
    text = DOC.read_text(encoding="utf-8")
    after = text[text.index("```ts") :]
    assert re.search(r"splice", after, re.IGNORECASE) and "preserveCaseJson" in after, (
        "the example must say to splice `.input` and `.stage` into the decompiled chain (SKILL.md step 5)"
    )


@pytest.mark.skipif(shutil.which("case-check") is None, reason="no builder SDK case-check on PATH")
def test_the_example_passes_case_check(tmp_path: Path) -> None:
    src = tmp_path / "TimerHold.case.ts"
    src.write_text(_example() + "\n", encoding="utf-8")
    out = subprocess.run(["case-check", src.name, "--source"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
