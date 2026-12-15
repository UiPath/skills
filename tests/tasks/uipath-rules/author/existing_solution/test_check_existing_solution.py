"""check_existing_solution.py passes work done inside Logistics and fails work beside it or over it."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("check_existing_solution.py")
FIXTURE = Path(__file__).parents[2] / "_fixtures" / "solution_with_rule" / "Logistics"
RETURNS = Path(__file__).parent.parent / "testdata" / "ReturnsRules"


def surcharge_project(tmp_path: Path, name: str = "ShippingRules2", literal: bool = False, limit: str = "20") -> None:
    """A surcharge rule, derived from the ReturnsRules testdata, added to Logistics as `name`."""
    project = tmp_path / "Logistics" / name
    shutil.copytree(RETURNS, project)
    (project / "project.uiproj").write_text(json.dumps({"Name": name, "ProjectType": "BusinessRules"}), encoding="utf-8")
    dmn = project / "Business rule.dmn"
    text = (dmn.read_text(encoding="utf-8").replace("daysSinceDelivery", "weightKg").replace("returnable", "surcharge")
            .replace('typeRef="boolean"', 'typeRef="number"').replace("30</text>", f"{limit}</text>")
            .replace("<text>true</text>", "<text>0</text>").replace("<text>false</text>", "<text>5</text>"))
    if literal:
        text = re.sub(r"<decisionTable.*</decisionTable>",
                      f"<literalExpression><text>if weightKg &gt; {limit} then 5 else 0</text></literalExpression>",
                      text, flags=re.S).replace('name="returns"', 'name="surcharge"')
    dmn.write_text(text, encoding="utf-8")
    manifest = tmp_path / "Logistics" / "Logistics.uipx"
    body = json.loads(manifest.read_text(encoding="utf-8"))
    body["Projects"].append({"Type": "BusinessRules", "ProjectRelativePath": f"{name}/project.uiproj", "Id": "id2"})
    manifest.write_text(json.dumps(body), encoding="utf-8")


def sandbox(tmp_path: Path, returns_at: str | None = None, register: bool = True) -> Path:
    """The fixture, plus ReturnsRules copied to `returns_at` and listed in Logistics.uipx when asked."""
    shutil.copytree(FIXTURE, tmp_path / "Logistics")
    if returns_at:
        shutil.copytree(RETURNS, tmp_path / returns_at)
    if register:
        manifest = tmp_path / "Logistics" / "Logistics.uipx"
        body = json.loads(manifest.read_text(encoding="utf-8"))
        body["Projects"].append({"Type": "BusinessRules", "ProjectRelativePath": "ReturnsRules/project.uiproj", "Id": "id"})
        manifest.write_text(json.dumps(body), encoding="utf-8")
    return tmp_path


def run(sandbox_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(CHECKER), *args], cwd=sandbox_dir, capture_output=True, text=True, check=False)


def test_new_project_in_the_solution_passes(tmp_path: Path) -> None:
    result = run(sandbox(tmp_path, "Logistics/ReturnsRules"), "new")
    assert result.returncode == 0, result.stdout


def test_untouched_fixture_fails_existing(tmp_path: Path) -> None:
    # Doing nothing leaves ShippingRules unchanged too; the row also needs the surcharge rule.
    result = run(sandbox(tmp_path, register=False), "existing")
    assert result.returncode != 0 and "expected one new project" in result.stdout


@pytest.mark.parametrize("literal", [False, True])
def test_surcharge_under_a_free_name_passes_existing(tmp_path: Path, literal: bool) -> None:
    sandbox(tmp_path, register=False)
    surcharge_project(tmp_path, literal=literal)
    result = run(tmp_path, "existing")
    assert result.returncode == 0, result.stdout


def test_wrong_surcharge_fails_existing(tmp_path: Path) -> None:
    sandbox(tmp_path, register=False)
    surcharge_project(tmp_path, limit="25")
    result = run(tmp_path, "existing")
    assert result.returncode != 0 and "expected" in result.stdout


def test_literal_returns_rule_passes_new(tmp_path: Path) -> None:
    sandbox(tmp_path, "Logistics/ReturnsRules")
    dmn = tmp_path / "Logistics" / "ReturnsRules" / "Business rule.dmn"
    dmn.write_text(re.sub(r"<decisionTable.*</decisionTable>",
                          "<literalExpression><text>daysSinceDelivery &lt;= 30</text></literalExpression>",
                          dmn.read_text(encoding="utf-8"), flags=re.S).replace('name="returns"', 'name="returnable"'),
                   encoding="utf-8")
    result = run(tmp_path, "new")
    assert result.returncode == 0, result.stdout


def test_number_output_fails_new(tmp_path: Path) -> None:
    sandbox(tmp_path, "Logistics/ReturnsRules")
    dmn = tmp_path / "Logistics" / "ReturnsRules" / "Business rule.dmn"
    dmn.write_text(dmn.read_text(encoding="utf-8").replace("<text>true</text>", "<text>1</text>")
                   .replace("<text>false</text>", "<text>0</text>"), encoding="utf-8")
    result = run(tmp_path, "new")
    assert result.returncode != 0 and "expected True" in result.stdout


def test_unknown_row_fails(tmp_path: Path) -> None:
    result = run(sandbox(tmp_path, register=False), "validate", "${row.id}")
    assert result.returncode != 0 and "row must be one of" in result.stdout


def test_new_project_in_its_own_solution_fails(tmp_path: Path) -> None:
    sandbox(tmp_path, "ReturnsRulesSolution/ReturnsRules", register=False)
    (tmp_path / "ReturnsRulesSolution" / "ReturnsRulesSolution.uipx").write_text('{"Projects": []}', encoding="utf-8")
    result = run(tmp_path, "new")
    assert result.returncode != 0 and "2 .uipx files" in result.stdout


def test_unregistered_project_fails(tmp_path: Path) -> None:
    result = run(sandbox(tmp_path, "Logistics/ReturnsRules", register=False), "new")
    assert result.returncode != 0 and "does not list ReturnsRules" in result.stdout


@pytest.mark.parametrize("mode", ["new", "existing"])
def test_overwritten_existing_rule_fails(tmp_path: Path, mode: str) -> None:
    sandbox(tmp_path, "Logistics/ReturnsRules")
    dmn = tmp_path / "Logistics" / "ShippingRules" / "Business rule.dmn"
    dmn.write_text(dmn.read_text(encoding="utf-8").replace("Freight", "Pallet"), encoding="utf-8")
    result = run(tmp_path, mode)
    assert result.returncode != 0 and "ShippingRules/Business rule.dmn changed" in result.stdout


def test_new_policy_in_another_solution_fails_existing(tmp_path: Path) -> None:
    # The request is for the Logistics solution; a new solution leaves it without the rule.
    sandbox(tmp_path, "ShippingRulesSolution/ShippingRules", register=False)
    (tmp_path / "ShippingRulesSolution" / "ShippingRulesSolution.uipx").write_text('{"Projects": []}', encoding="utf-8")
    result = run(tmp_path, "existing")
    assert result.returncode != 0 and "expected one new project" in result.stdout
