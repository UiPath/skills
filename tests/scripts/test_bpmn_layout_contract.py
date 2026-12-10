"""Guard when the BPMN skill lays out the whole diagram (CA-237).

Studio Web builds every process by merging it into the template Process.bpmn,
so the "new process: format" path never fires there. Before the template case
named `format --relayout`, a new process kept the merge placement: the main line
drifted down a row at each branch (a staircase), and the agent then placed
shapes by hand.

`--relayout` and the incremental plain `format` shipped in the same CLI release
(1.207.0). A CLI that rejects `--relayout` is therefore one whose plain `format`
lays out the whole diagram again, so falling back to it is correct and the
canonical sentence saying so holds in every flavor.

These checks fail if a later edit:

* drops the template relayout step from the Studio Web validation loop,
* stops a user's tidy-up request from running `--relayout`,
* drops the plain `format` fallback for a CLI without `--relayout`, or
* moves a canonical layout sentence into a flavor block, where a flavor
  override could replace it.

Run from repo root:
    pytest tests/scripts/test_bpmn_layout_contract.py -v
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILL = REPO_ROOT / "skills" / "uipath-maestro-bpmn"
STUDIOWEB = REPO_ROOT / "skill-flavors" / "studioweb" / "uipath-maestro-bpmn"


def _flat_text(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _flat(path: Path) -> str:
    return _flat_text(path.read_text(encoding="utf-8"))


def _outside_flavor_blocks(text: str) -> str:
    """Text every flavor inherits: a flavor override can only replace a named block."""
    return re.sub(
        r"<!--skill-flavor:([a-z0-9-]+):start-->.*?<!--skill-flavor:\1:end-->",
        "",
        text,
        flags=re.S,
    )


REQUIRED = [
    # Canonical: a tidy-up request runs --relayout, never hand-placed coordinates.
    (SKILL / "SKILL.md", "When the user asks to tidy or re-lay out the diagram"),
    (SKILL / "SKILL.md", "run `format --relayout`, then `refresh` and `validate`"),
    (SKILL / "SKILL.md", "never set shape coordinates by hand"),
    (SKILL / "SKILL.md", "For a tidy-up request, run `format --relayout`, then refresh/validate (Critical Rule 5)"),
    (SKILL / "references/bpmn-runtime.md", "Do not relayout a merged process unless the user asks for a tidy-up"),
    # Studio Web: the template build and a tidy-up request both take step 5a.
    (STUDIOWEB / "SKILL.md", "uip maestro bpmn format <Name>.bpmn --relayout"),
    (STUDIOWEB / "SKILL.md", "Only when step 1 seeded a template"),
    (STUDIOWEB / "SKILL.md", "or the user asks for a tidy-up"),
    (STUDIOWEB / "SKILL.md", "A tidy-up request also takes step 5a"),
    # A tidy-up with no edit must skip steps 2-3, or the `diff -q` stop rule ends the turn.
    (STUDIOWEB / "SKILL.md", "run only the `mkdir` line and step 1's `cp` line (the undo copy), then step 5a, then step 4"),
    (STUDIOWEB / "SKILL.md", "A request that asks only for a tidy-up has no edit to merge"),
    (STUDIOWEB / "SKILL.md", "Never set coordinates by hand"),
    # A CLI without --relayout re-lays out with plain `format`; say so in every flavor.
    (SKILL / "SKILL.md", "If `format --help` has no `--relayout`, plain `format` lays out the whole diagram again"),
    (STUDIOWEB / "SKILL.md", "If `format` rejects `--relayout` (`unknown option`), run it with no flag"),
    (STUDIOWEB / "SKILL.md", "tell the user it dropped pools, lanes and colors"),
]


@pytest.mark.parametrize(
    "path,phrase",
    REQUIRED,
    ids=[f"{p.relative_to(REPO_ROOT)}:{phrase}" for p, phrase in REQUIRED],
)
def test_layout_rule_is_still_taught(path: Path, phrase: str) -> None:
    assert phrase in _flat(path), f"{path.relative_to(REPO_ROOT)} no longer says {phrase!r}"


# Canonical sentences every flavor must inherit. A flavor override replaces
# only named blocks, so a sentence outside every block reaches every build.
INHERITED = [
    (SKILL / "SKILL.md", "When the user asks to tidy or re-lay out the diagram"),
    (SKILL / "SKILL.md", "never set shape coordinates by hand"),
    (SKILL / "SKILL.md", "If `format --help` has no `--relayout`, plain `format` lays out the whole diagram again"),
    (SKILL / "references/bpmn-runtime.md", "Do not relayout a merged process unless the user asks for a tidy-up"),
]


@pytest.mark.parametrize(
    "path,phrase",
    INHERITED,
    ids=[f"{p.relative_to(REPO_ROOT)}:{phrase}" for p, phrase in INHERITED],
)
def test_layout_rule_is_outside_every_flavor_block(path: Path, phrase: str) -> None:
    # Plain `format` re-lays out exactly when `--relayout` is missing, in the
    # terminal and in Studio Web alike, so no flavor may replace these sentences.
    inherited = _flat_text(_outside_flavor_blocks(path.read_text(encoding="utf-8")))
    assert phrase in inherited, f"{path.relative_to(REPO_ROOT)} says {phrase!r} only inside a flavor block"


def test_studioweb_does_not_contradict_the_fallback() -> None:
    assert "only adds missing shapes" not in _flat(STUDIOWEB / "SKILL.md")
