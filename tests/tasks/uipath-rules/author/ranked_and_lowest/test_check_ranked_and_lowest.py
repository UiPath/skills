"""check_ranked_and_lowest.py passes the reference and refuses the near misses."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_ranked_and_lowest.py")
REFERENCE = Path(__file__).parent.parent / "testdata" / "ParcelRules"
RANKS = '"Temperature reading","Customs papers","Weigh again","Label scan"'
LEVELS = '<text>"Economy","Standard","Express"</text>'


# `uip rules format` writes `&quot;` in text, where a plain quote means the same.
TEXT = (REFERENCE / "Business rule.dmn").read_text(encoding="utf-8").replace("&quot;", '"')


def rule(name: str) -> str:
    return re.search(rf'      <rule id="{name}">.*?</rule>\n', TEXT, re.S).group(0)


def run(tmp_path: Path, edits: list[tuple[str, str]]) -> subprocess.CompletedProcess[str]:
    shutil.copytree(REFERENCE, tmp_path / "ParcelRules")
    text = TEXT
    for old, new in edits:
        assert old in text
        text = text.replace(old, new)
    (tmp_path / "ParcelRules" / "Business rule.dmn").write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER)], cwd=tmp_path, capture_output=True, text=True, check=False)


LEFTOVER = rule("rule_storageLimit_5")
CATCH_ALL = re.sub(r'(<inputEntry[^>]*>\s*<text>).*?(</text>)', r"\1-\2", LEFTOVER)
RANKED_HOURS = [
    ('hitPolicy="COLLECT" aggregation="MIN"', 'hitPolicy="PRIORITY"'),
    ('name="storageHours" typeRef="number" />',
     'name="storageHours" typeRef="number"><outputValues><text>12,24,36,96,72</text></outputValues></output>'),
]


@pytest.mark.parametrize("edits", [
    [],
    # Ranked numbers return the same values as MIN, and let the default row be a catch-all.
    [*RANKED_HOURS, (LEFTOVER, CATCH_ALL)],
    # The default first is still one row per clause in clause order.
    [(LEFTOVER, ""), (rule("rule_storageLimit_1"), LEFTOVER + rule("rule_storageLimit_1"))],
])
def test_correct_rule_passes(tmp_path: Path, edits: list[tuple[str, str]]) -> None:
    result = run(tmp_path, edits)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("edits, message", [
    ([('hitPolicy="OUTPUT ORDER"', 'hitPolicy="COLLECT"')], "returned checks="),
    ([('hitPolicy="OUTPUT ORDER"', 'hitPolicy="RULE ORDER"')], "returned checks="),
    ([('hitPolicy="OUTPUT ORDER"', 'hitPolicy="PRIORITY"')], "returned checks='Temperature reading'"),
    ([(RANKS, '"Customs papers","Temperature reading","Weigh again","Label scan"')], "returned checks="),
    ([(RANKS, '"Temperature reading","Customs papers","Weigh again"')], "leave out ['Label scan']"),
    # The right order, but by sorting the rows.
    ([('hitPolicy="OUTPUT ORDER"', 'hitPolicy="COLLECT"'), (rule("rule_parcelChecks_1"), ""),
      (rule("rule_parcelChecks_4"), rule("rule_parcelChecks_4") + rule("rule_parcelChecks_1"))], "clause order"),
    ([('aggregation="MIN"', 'aggregation="MAX"')], "returned storageHours="),
    # 72 joins every total, so an Economy parcel that may stay 96 hours gets 72.
    ([(LEFTOVER, CATCH_ALL)], "returned storageHours=72.0, expected 96"),
    ([(LEFTOVER, "")], "returned storageHours=None, expected 72"),
    ([(LEFTOVER, ""), ('name="storageHours" typeRef="number" />',
                       'name="storageHours" typeRef="number"><defaultOutputEntry><text>72</text></defaultOutputEntry></output>')],
     "the designer cannot open it"),
    # Neither name is a declared list: the file validates and the engine refuses it.
    ([('name="parcelChecks" typeRef="tTextList"', 'name="parcelChecks" typeRef="string list"')], "result type 'string list'"),
    ([(' isCollection="true"', "")], "result type 'tTextList'"),
    ([("7.3 Chilled", "Chilled")], "expected clause number 7.3"),
    ([("8.1 Chilled", "8.2 Chilled")], "expected clause number 8.1"),
    ([("8.1 Chilled", "8.10 Chilled")], "expected clause number 8.1"),
    ([(LEVELS, '<text>"Economy,Standard,Express"</text>')], "allowed values are"),
    ([(LEVELS, '<text>"Economy","Express"</text>')], "allowed values are"),
    # The list as an attribute: the file validates and the column has no allowed values.
    ([(LEVELS, ""), ('<inputValues ', """<inputValues text='"Economy","Standard","Express"' """)], "allowed values are []"),
])
def test_near_miss_fails(tmp_path: Path, edits: list[tuple[str, str]], message: str) -> None:
    result = run(tmp_path, edits)
    assert result.returncode != 0 and message in result.stdout, result.stdout
