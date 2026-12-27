"""A tidy-up request must reach `--relayout`; canonical layout rules stay outside flavor blocks.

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


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _inherited(path: Path) -> str:
    """Text every flavor inherits: a flavor override can only replace a named block."""
    return re.sub(
        r"<!--skill-flavor:([a-z0-9-]+):start-->.*?<!--skill-flavor:\1:end-->",
        "",
        path.read_text(encoding="utf-8"),
        flags=re.S,
    )


def _rule_4() -> str:
    match = re.search(r"^4\. .*$", _inherited(SKILL / "references" / "by-hand-guide.md"), re.M)
    assert match, "by-hand-guide.md rule 4 is missing or sits inside a flavor block"
    return match.group(0)


# Load-bearing tokens of rule 4 in by-hand-guide.md, outside every flavor block.
RULE_4_TOKENS = ["tidy", "`format --relayout`", "offer the relayout", "by hand", "no `--relayout`"]

# Load-bearing tokens of the Studio Web override's tidy-up path (step 5a).
STUDIOWEB_TOKENS = [
    "--relayout",
    "tidy-up",
    "no edit to merge",
    "unknown option",
    "pools, lanes and colors",
    "by hand",
]


@pytest.mark.parametrize("token", RULE_4_TOKENS)
def test_rule_4_keeps_the_tidy_up_rule(token: str) -> None:
    assert token in _rule_4(), f"rule 4 no longer says {token!r} outside every flavor block"


def test_brownfield_rule_allows_the_tidy_up() -> None:
    assert "tidy-up" in _flat(_inherited(SKILL / "references" / "bpmn-runtime.md"))


@pytest.mark.parametrize("token", STUDIOWEB_TOKENS)
def test_studioweb_keeps_the_tidy_up_path(token: str) -> None:
    assert token in _flat((STUDIOWEB / "references" / "by-hand-guide.md").read_text(encoding="utf-8")), (
        f"Studio Web override no longer says {token!r}"
    )
