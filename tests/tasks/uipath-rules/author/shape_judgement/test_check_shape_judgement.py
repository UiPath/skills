"""check_shape_judgement.py passes each reference rule and fails it with the shape trap taken."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_shape_judgement.py")
TESTDATA = Path(__file__).parent.parent / "testdata"
MODES = {"single": "ShippingRules", "shared": "ClaimsRules", "model": "MemberPrices", "routes": "ParcelIncidents"}

SPLIT_DECISION = """  <decision id="decision_oversized" name="oversized" label="oversized">
    <variable id="variable_oversized" name="oversized" typeRef="boolean" />
    <literalExpression id="le_oversized" typeRef="boolean">
      <text>weightKg &gt; 30</text>
    </literalExpression>
  </decision>
  <inputData id="inputData_weightKg\""""


def run(tmp_path: Path, mode: str, old: str = "", new: str = "", graph: bool = False) -> subprocess.CompletedProcess[str]:
    project = MODES[mode]
    shutil.copytree(TESTDATA / project, tmp_path / project)
    dmn = tmp_path / project / "Business rule.dmn"
    text = dmn.read_text(encoding="utf-8")
    assert old in text
    text = text.replace(old, new)
    if graph:
        # A rule of several decisions declares the canvas surface; without it the surface check fails first.
        text = text.replace('surface="decision-table"', 'surface="decision-graph"', 1)
    dmn.write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, str(CHECKER), mode], cwd=tmp_path, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("mode", sorted(MODES))
def test_reference_rule_passes(tmp_path: Path, mode: str) -> None:
    result = run(tmp_path, mode)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("mode, old, new, message", [
    # One answer split across two decisions.
    ("single", '  <inputData id="inputData_weightKg"', SPLIT_DECISION, "holds 2 decisions"),
    # Routing reads the claim amount itself instead of the shared tier decision.
    ("shared", '<requiredDecision href="#decision_tier" />\n    </informationRequirement>\n    <decisionTable id="dt_routing"',
     '<requiredInput href="#inputData_claimAmount" />\n    </informationRequirement>\n    <decisionTable id="dt_routing"',
     "require no common decision"),
    # The delivery fee inlines the calculation the model holds.
    ("model", "<text>memberPrice(deliveryFee)</text>", "<text>decimal(deliveryFee * 0.9, 2)</text>",
     "computes the discount itself"),
    # The structure is untyped, so the contract lists no fields.
    ("routes", 'name="incident" typeRef="tIncident"', 'name="incident" typeRef="Any"', "not by an itemDefinition"),
    # The shared limit is repeated in a route instead of read from its decision.
    ("routes", '<text>incident.repairCost</text>', '<text>if incident.declaredValue &gt; 2000 then 0 else incident.repairCost</text>',
     "the high value limit is written in"),
    ("routes", "<text>&quot;Voucher&quot;</text>", "<text>&quot;Refund&quot;</text>", "expected 'Voucher'"),
    # A wrong value on a correct shape.
    ("single", "<text>&quot;Courier&quot;</text>", "<text>&quot;Post&quot;</text>", "expected 'Courier'"),
])
def test_trap_fails(tmp_path: Path, mode: str, old: str, new: str, message: str) -> None:
    result = run(tmp_path, mode, old, new, graph=new is SPLIT_DECISION)
    assert result.returncode != 0 and message in result.stdout, result.stdout


MEMBER_PRICE = re.compile(r'  <businessKnowledgeModel id="bkm_memberPrice".*?</businessKnowledgeModel>\n', re.S)


def test_a_copy_of_the_model_per_price_fails(tmp_path: Path) -> None:
    """Each price calls its own identical model: valid DMN, but the calculation is not shared."""
    shutil.copytree(TESTDATA / "MemberPrices", tmp_path / "MemberPrices")
    dmn = tmp_path / "MemberPrices" / "Business rule.dmn"
    text = dmn.read_text(encoding="utf-8")
    for old, new in (('<requiredKnowledge href="#bkm_memberPrice" />\n    </knowledgeRequirement>\n    <literalExpression id="le_memberDeliveryFee"',
                      '<requiredKnowledge href="#bkm_memberFeePrice" />\n    </knowledgeRequirement>\n    <literalExpression id="le_memberDeliveryFee"'),
                     ("<text>memberPrice(deliveryFee)</text>", "<text>memberFeePrice(deliveryFee)</text>")):
        assert text.count(old) == 1
        text = text.replace(old, new)
    copy = MEMBER_PRICE.search(text).group(0).replace("memberPrice", "memberFeePrice")
    dmn.write_text(MEMBER_PRICE.sub(lambda match: match.group(0) + copy, text, count=1), encoding="utf-8")
    result = subprocess.run([sys.executable, str(CHECKER), "model"], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode != 0 and "no model is shared" in result.stdout, result.stdout


@pytest.mark.parametrize("mode, table, expression", [
    ("single", "dt_carrier",
     "if weightKg &gt; 30 then &quot;Freight&quot; else if zone = &quot;Domestic&quot; then &quot;Post&quot; else &quot;Courier&quot;"),
    ("shared", "dt_tier", "if claimAmount &gt; 10000 then &quot;Large&quot; else &quot;Standard&quot;"),
])
def test_literal_expression_decision_passes(tmp_path: Path, mode: str, table: str, expression: str) -> None:
    # The skill offers a literal expression for a single conditional, so it grades like a table.
    project = MODES[mode]
    shutil.copytree(TESTDATA / project, tmp_path / project)
    dmn = tmp_path / project / "Business rule.dmn"
    text, count = re.subn(rf'<decisionTable id="{table}".*?</decisionTable>',
                          f"<literalExpression><text>{expression}</text></literalExpression>",
                          dmn.read_text(encoding="utf-8"), flags=re.S)
    assert count == 1
    dmn.write_text(text, encoding="utf-8")
    result = subprocess.run([sys.executable, str(CHECKER), mode], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout


def test_one_wide_table_fails(tmp_path: Path) -> None:
    """Every route's columns in one table: the shape MST-19745 reports."""
    shutil.copytree(TESTDATA / "ParcelIncidents", tmp_path / "ParcelIncidents")
    dmn = tmp_path / "ParcelIncidents" / "Business rule.dmn"
    text = dmn.read_text(encoding="utf-8")
    column = '<input id="wide_{0}"><inputExpression typeRef="string"><text>incident.type</text></inputExpression></input>'
    text, count = re.subn(r'(<decisionTable id="dt_handling"[^>]*>)',
                          lambda m: m.group(1) + "".join(column.format(n) for n in range(9)), text)
    assert count == 1
    dmn.write_text(text, encoding="utf-8")
    result = subprocess.run([sys.executable, str(CHECKER), "routes"], cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode != 0 and "input columns" in result.stdout, result.stdout
