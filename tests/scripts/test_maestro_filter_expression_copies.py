"""The Flow, BPMN and Case graders each import their own copy of filter_expression.py and outlook_inbox.py; the copies must not drift.

Their unit tests live only in the Flow copy, so this test is what covers the BPMN and Case copies.

Run from repo root:
    pytest tests/scripts/test_maestro_filter_expression_copies.py
"""

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("module", ["filter_expression.py", "outlook_inbox.py"])
def test_shared_copies_are_identical(module: str) -> None:
    copies = [REPO_ROOT / "tests" / "tasks" / f"uipath-maestro-{flavour}" / "_shared" / module for flavour in ("flow", "bpmn", "case")]
    contents = {path.relative_to(REPO_ROOT).as_posix(): path.read_bytes() for path in copies}
    assert len(set(contents.values())) == 1, (
        f"{module} must stay byte-identical in the Flow, BPMN and Case _shared dirs; "
        f"update all three when you change one: {sorted(contents)}"
    )
