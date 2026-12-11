"""Fixtures for verify_local_reference_fields.py's relation check.

The CLI writes a relationship's target field as ReferenceField.Definition.Name;
a bare ReferenceField.Name (which the CLI's validator rejects) and a wrong
target field fail.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CHECKER = Path(__file__).with_name("verify_local_reference_fields.py")
LOCAL = "99999999-9999-9999-9999-999999999999"


def _solution(tmp_path: Path, reference_field: dict) -> Path:
    root = tmp_path / "HelpdeskSol"
    native = root / "resources" / "solution_folder" / "entity" / "native"
    native.mkdir(parents=True)
    (root / "HelpdeskSol.uipx").write_text("{}")
    customer = {
        "Name": "customer",
        "IsForeignKey": True,
        "ReferenceEntity": {"Name": "Customer", "FolderId": LOCAL},
        "ReferenceField": reference_field,
    }
    entity = {"Name": "SupportTicket", "FolderId": LOCAL, "Fields": [customer]}
    resource = {"resource": {"spec": {"resourceJson": json.dumps(entity)}}}
    (native / "SupportTicket.json").write_text(json.dumps(resource))
    return tmp_path


def _run(cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CHECKER), "SupportTicket", "relation:customer:Customer"],
        cwd=cwd, capture_output=True, text=True,
    )


@pytest.mark.parametrize(
    "reference_field",
    [
        pytest.param({"Definition": {"Name": "Id"}}, id="cli-definition-name"),
    ],
)
def test_target_field_id_passes(tmp_path, reference_field):
    result = _run(_solution(tmp_path, reference_field))
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "reference_field",
    [
        pytest.param({"Definition": {"Name": "Name"}}, id="other-target-field"),
        pytest.param({"Definition": {"Name": "Name"}, "Name": "Id"}, id="definition-wins"),
        pytest.param({"Name": "Id"}, id="bare-name-only"),
        pytest.param({"Definition": {}}, id="no-target-field"),
        pytest.param(None, id="no-reference-field"),
    ],
)
def test_wrong_or_missing_target_field_fails(tmp_path, reference_field):
    result = _run(_solution(tmp_path, reference_field))
    assert result.returncode == 1
    assert "points at field" in result.stdout
