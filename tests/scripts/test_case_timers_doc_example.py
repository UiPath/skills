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


_TOKENS = re.compile(
    r"(?P<str>'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`(?:[^`\\]|\\.)*`)"
    r"|(?P<com>/\*.*?\*/|//[^\n]*)",
    re.DOTALL,
)


def _no_comments(code: str) -> str:
    """The example with comments removed and string literals kept (a `//` inside a string is not a comment)."""
    return _TOKENS.sub(lambda m: m.group("str") or "", code)


def _code_only(code: str) -> str:
    """The example with comments removed and string literals emptied."""
    return _TOKENS.sub(lambda m: "''" if m.group("str") else "", code)


def _documented_rules() -> set[str]:
    """Rule ids the case skill itself uses (SKILL.md and examples/): the example may use only these."""
    skill = ROOT / "skills" / "uipath-maestro-case"
    texts = [(skill / "SKILL.md").read_text(encoding="utf-8")] + [p.read_text(encoding="utf-8") for p in (skill / "examples").glob("*.case.ts")]
    return {m for t in texts for m in re.findall(r"rule\('([a-z-]+)'", t)}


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
    imported = {name.strip() for name in imp.group(1).split(",") if name.strip()}
    assert not any(" as " in name for name in imported), "use the builders' own names; aliased imports are not supported here"
    for name in BUILDERS:
        if re.search(rf"(?<![.\w]){name}\(", code):
            assert name in imported, f"the example calls {name}() but does not import it"
    assert "export default casePlan(" in code, "the example does not `export default casePlan(...)`"
    assert re.search(r"\.build\(\)\s*;?\s*$", code), "the chain does not end with `.build()`"
    assert re.search(r"\{\s*from\s*:\s*manual\s*\}", code), "no input is bound with `{ from: manual }`"
    assert re.search(r"\.trigger\(\s*manual\s*\)", code), "the chain does not call `.trigger(manual)`"
    assert re.search(r"\b(?:const|let)\s+manual\s*=\s*manualTrigger\(", code), (
        "the example uses `manual` but does not declare `const manual = manualTrigger()` as code"
    )


def test_the_example_uses_only_documented_rules_and_marks_completion() -> None:
    code = _no_comments(_example())
    used = set(re.findall(r"rule\('([a-z-]+)'", code))
    unknown = used - _documented_rules()
    assert used and not unknown, f"rule ids not used anywhere else in the skill: {sorted(unknown)}"
    assert code.count(".required()") >= 2, "both the stage and the task must be `.required()`"
    assert re.search(r"marksStageComplete\s*:\s*true", code), "the stage exit must mark the stage complete"


def test_the_timer_reads_an_input_the_example_declares() -> None:
    raw = _no_comments(_example())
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
    text = " ".join(DOC.read_text(encoding="utf-8").split())
    assert re.search(r"splice only the `\.input\(\.\.\.\)` and `\.stage\(\.\.\.\)` calls into the decompiled chain", text), (
        "the doc must say to splice only `.input` and `.stage` into the decompiled chain (SKILL.md step 5)"
    )
    assert "`{ from: trigger1 }`" in text, "the doc must say to bind the input to the seeded trigger1"
    assert re.search(r"Keep its `casePlan` id, `\.name`, `\.identifier` and `preserveCaseJson\(\.\.\.\)`", text)


@pytest.mark.skipif(shutil.which("case-check") is None, reason="no builder SDK case-check on PATH")
def test_the_example_passes_case_check(tmp_path: Path) -> None:
    src = tmp_path / "TimerHold.case.ts"
    src.write_text(_example() + "\n", encoding="utf-8")
    out = subprocess.run(["case-check", src.name, "--source"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
