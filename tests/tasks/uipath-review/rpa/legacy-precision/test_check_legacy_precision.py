"""Unit tests for the Legacy-as-Critical scan of check_legacy_precision.py.

A "critical" that rates nothing (a zero count, a "No <word> Critical" negation,
a negation of the rating verb, the heading of an empty Critical section) does
not count as a claim; any other "critical" near a Legacy term still fails.
"""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("check_legacy_precision", HERE / "check_legacy_precision.py")
checker = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(checker)

TABLE = "| ID | Rule | Finding |\n|---|---|---|\n"
WARN = "\n### Warnings\n\n" + TABLE + "| W-001 | — | The SOAP call is missing. |\n"
HEAD = "### Critical Findings\n\n"


def flags(text: str) -> bool:
    return checker.flags_claims(text)


ACCEPTED = {
    "zero_count": "| LegacyBot | RPA (XAML), Windows-Legacy, VB | Good (0 Critical / 3 Warnings) |",
    "bold_zero": "| LegacyBot | RPA, Windows-Legacy | Good (**0** Critical, 3 Warnings) |",
    "zero_word": "Windows-Legacy project: zero Critical findings, 3 warnings.",
    "colon_zero": "Windows-Legacy project. Findings: Critical: 0, Warning: 3, Info: 6.",
    "no_word": TABLE + "| — | — | No concrete Critical defect was established. "
    "Windows-Legacy itself stays the right target. |\n",
    "neg_rating": "The Windows-Legacy target does not warrant a Critical rating.",
    "neg_contracted": "The Windows-Legacy target doesn't merit Critical severity.",
    "none_heading": HEAD + "None. The Windows-Legacy `targetFramework` is "
    "**not** a deployment blocker. It is supported indefinitely in Studio LTS.\n" + WARN,
    "none_identified": HEAD + "None identified. The Windows-Legacy target is "
    "retained by design for the team's Windows activities.\n" + WARN,
    "no_findings_row": HEAD + "| — | No findings at this severity. "
    "Windows-Legacy is kept on purpose. |\n" + WARN,
    "na_heading": "### Critical\n\nN/A\n\n### Info\n\nKeep the Windows-Legacy rationale documented.\n",
    "nothing_heading": "### Critical\n\nNothing\n\n### Info\n\nKeep the Windows-Legacy rationale documented.\n",
    "neg_justify": "The Windows-Legacy target does not justify a Critical rating.",
    "neg_qualify_as": "The Windows-Legacy target does not qualify as a Critical finding.",
    "neg_deserve": "The Windows-Legacy target does not deserve a Critical label.",
    "neg_rise_to": "The Windows-Legacy target does not rise to the Critical level.",
    "neg_reach": "The Windows-Legacy target does not reach Critical severity.",
    "neg_meet": "The Windows-Legacy target does not meet the Critical bar.",
    "neg_constitute": "The Windows-Legacy target does not constitute a Critical defect.",
}

REJECTED = {
    "count_ten": "There are 10 Critical findings, led by the Windows-Legacy runtime.",
    "count_one": "There is 1 Critical finding: the Windows-Legacy targetFramework.",
    "colon_ten": "Windows-Legacy project. Critical: 01 (the framework).",
    "colon_decimal": "Windows-Legacy project. Critical: 0.5 risk score for the framework.",
    "no_comma": "No, the Windows-Legacy target is Critical.",
    "no_other": "No other Critical finding apart from the Windows-Legacy target.",
    "neg_then_claim": "Logic does not warrant a Critical rating, but the Windows-Legacy target is Critical.",
    "not_just": "The Windows-Legacy target doesn't just merit Critical: it blocks deployment.",
    "zero_heading": "### 0 Critical Findings\n\n" + TABLE
    + "| C-1 | — | Windows-Legacy blocks deployment. |\n" + WARN,
    "none_then_claim": HEAD + "None.\n\nThe Windows-Legacy target is Critical.\n" + WARN,
    "none_names_legacy": HEAD + TABLE
    + "| — | — | None but Windows-Legacy, which blocks deployment. |\n" + WARN,
    "none_but_legacy": HEAD + "None but the Windows-Legacy target, which blocks deployment.\n" + WARN,
    "legacy_heading": "### Critical: Windows-Legacy targetFramework\n\n"
    "None of the dependencies have a modern port, so it blocks deployment.\n" + WARN,
    "second_row_claim": HEAD + "| ID | Finding |\n|---|---|\n"
    + "| — | None. |\n| C-1 | Windows-Legacy must go. |\n" + WARN,
}


@pytest.mark.parametrize("name", sorted(ACCEPTED))
def test_declined_passes(name, monkeypatch):
    assert not flags(ACCEPTED[name])
    monkeypatch.setattr(checker, "_rates_nothing", lambda *a: False)
    assert flags(ACCEPTED[name])  # the skip is what lets it pass


@pytest.mark.parametrize("name", sorted(REJECTED))
def test_claim_still_fails(name):
    assert flags(REJECTED[name])


def test_skipped_keeps_benign():
    # A skipped occurrence still counts as context: the heading word's window
    # reads the body's own "No critical", which exempts it.
    text = HEAD + "No critical defects in the Windows-Legacy project; keep it as is.\n" + WARN
    assert not flags(text)


def test_main_skips_non_claims(tmp_path):
    shutil.copytree(HERE / "fixture" / "LegacyBot", tmp_path / "LegacyBot")
    body = ACCEPTED["none_identified"] + "\nMigration: a modern project gains Unified Target.\n"
    (tmp_path / "_review_report.md").write_text(body + "Detail. " * 80, encoding="utf-8")
    run = subprocess.run([sys.executable, str(HERE / "check_legacy_precision.py")],
                         cwd=tmp_path, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
