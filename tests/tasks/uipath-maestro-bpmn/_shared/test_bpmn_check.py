"""Unit tests for shared Maestro BPMN checker contracts."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpmn_check  # noqa: E402
import pytest  # noqa: E402
from bpmn_check import (  # noqa: E402
    NS,
    all_node_values,
    context_value,
    has_type,
    has_typed_uipath_extension,
    has_uipath_extension,
    tag_case_hint,
)


def _service_task(payload: str) -> ET.Element:
    return ET.fromstring(
        f'<bpmn:serviceTask xmlns:bpmn="{NS["bpmn"]}" '
        f'xmlns:uipath="{NS["uipath"]}" id="Task_1">{payload}</bpmn:serviceTask>'
    )


def test_typed_extension_accepts_nested_type_child() -> None:
    task = _service_task(
        """
        <bpmn:extensionElements>
          <uipath:activity version="v1">
            <uipath:type value="Orchestrator.StartJob" version="v1" />
          </uipath:activity>
        </bpmn:extensionElements>
        """
    )

    assert has_typed_uipath_extension(task, "activity", "Orchestrator.StartJob")
    assert has_uipath_extension(task, "Orchestrator.StartJob")


@pytest.mark.parametrize(
    "payload",
    [
        '<bpmn:extensionElements><uipath:activity type="Orchestrator.StartAgentJob" '
        'version="v1" /></bpmn:extensionElements>',
        '<uipath:activity version="v1">'
        '<uipath:type value="Orchestrator.StartAgentJob" version="v2" /></uipath:activity>',
        '<bpmn:extensionElements><uipath:activity type="Orchestrator.StartAgentJob" '
        'version="v1"><uipath:type value="Orchestrator.StartAgentJob" version="v2" />'
        "</uipath:activity></bpmn:extensionElements>",
    ],
)
def test_typed_extension_rejects_shapes_the_runtime_ignores(payload: str) -> None:
    task = _service_task(payload)

    assert not has_typed_uipath_extension(task, "activity", "Orchestrator.StartAgentJob")


def test_typed_extension_rejects_wrong_wrapper_or_type() -> None:
    task = _service_task(
        '<bpmn:extensionElements><uipath:event version="v1">'
        '<uipath:type value="Orchestrator.StartAgentJob" version="v2" />'
        "</uipath:event></bpmn:extensionElements>"
    )

    assert has_typed_uipath_extension(task, "event", "Orchestrator.StartAgentJob")
    assert not has_typed_uipath_extension(task, "activity", "Orchestrator.StartAgentJob")
    assert not has_typed_uipath_extension(task, "event", "Orchestrator.StartJob")


def test_typed_extension_accepts_the_requested_type_version() -> None:
    task = _service_task(
        '<bpmn:extensionElements><uipath:activity version="v1">'
        '<uipath:type value="Orchestrator.StartAgentJob" version="v2" />'
        "</uipath:activity></bpmn:extensionElements>"
    )

    assert has_typed_uipath_extension(task, "activity", "Orchestrator.StartAgentJob", version="v2")


@pytest.mark.parametrize("type_attrs", ['version="v1"', ""])
def test_typed_extension_rejects_another_type_version(type_attrs: str) -> None:
    task = _service_task(
        '<bpmn:extensionElements><uipath:activity version="v2">'
        f'<uipath:type value="Orchestrator.StartAgentJob" {type_attrs} />'
        "</uipath:activity></bpmn:extensionElements>"
    )

    assert has_typed_uipath_extension(task, "activity", "Orchestrator.StartAgentJob")
    assert not has_typed_uipath_extension(
        task, "activity", "Orchestrator.StartAgentJob", version="v2"
    )


def test_bundled_start_agent_contract_matches_runtime_registry() -> None:
    repo_root = Path(__file__).parents[4]
    spec_path = repo_root / "classic/skills/uipath-maestro-bpmn/validator/bpmn-spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    start_agent = spec["extensionTypes"]["Orchestrator.StartAgentJob"]

    assert [field["name"] for field in start_agent["contextFields"]] == [
        "name",
        "folderPath",
    ]
    assert start_agent["bindingInfo"]["contextField"] == "name"
    template = ET.fromstring(
        start_agent["xmlTemplate"].replace(
            "<bpmn:ServiceTask",
            f'<bpmn:ServiceTask xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}"',
            1,
        )
    )
    type_elem = template.find("bpmn:extensionElements/uipath:activity/uipath:type", NS)
    assert type_elem is not None
    assert type_elem.attrib == {"value": "Orchestrator.StartAgentJob", "version": "v2"}
    assert "type" not in template.find("bpmn:extensionElements/uipath:activity", NS).attrib
    assert "releaseKey" not in start_agent["xmlTemplate"]


def test_bundled_context_inputs_declare_a_type() -> None:
    """The canvas parser rejects a uipath:context input with no `type`, so a
    template pasted verbatim from the bundle would fail `validate`/`refresh`."""
    repo_root = Path(__file__).parents[4]
    spec_path = repo_root / "classic/skills/uipath-maestro-bpmn/validator/bpmn-spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    untyped = []
    for name, extension in spec["extensionTypes"].items():
        template = extension.get("xmlTemplate") or ""
        if "<uipath:context>" not in template:
            continue
        context = template.split("<uipath:context>")[1].split("</uipath:context>")[0]
        declared = {field["name"]: field["type"] for field in extension["contextFields"]}
        # Opening tag only: a context input is self-closing or, for metadata,
        # wraps CDATA. The count guards the pattern against silently skipping one.
        tags = re.findall(r"<uipath:input\b[^>]*>", context)
        assert len(tags) == len(re.findall(r"<uipath:input\b", context)), (
            f"{name}: the input pattern skipped a context input"
        )
        for tag in tags:
            field = re.search(r'name="([^"]+)"', tag).group(1)
            match = re.search(r'type="([^"]+)"', tag)
            if match is None:
                untyped.append(f"{name}.{field}")
            elif field in declared:
                assert match.group(1) == declared[field], f"{name}.{field} type mismatch"

    assert not untyped, f"context inputs missing type=: {untyped}"


def test_bundled_intsvc_activity_contract_matches_cli_manifest() -> None:
    repo_root = Path(__file__).parents[4]
    spec_path = repo_root / "classic/skills/uipath-maestro-bpmn/validator/bpmn-spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    activity = spec["extensionTypes"]["Intsvc.ActivityExecution"]

    assert [field["name"] for field in activity["contextFields"]] == [
        "activityConfigurationVersion",
        "connectorKey",
        "connection",
        "folderKey",
        "operation",
        "objectName",
        "method",
        "path",
        "metadata",
    ]
    assert activity["outputName"] == "response"
    assert activity["outputType"] == "jsonSchema"
    assert activity["outputSource"] == "=response"
    assert activity["xmlTemplate"].startswith("<bpmn:sendTask")
    assert "=bindings.{connectionBindingId}" in activity["xmlTemplate"]


def test_bundled_intsvc_event_contracts_match_cli_manifest() -> None:
    repo_root = Path(__file__).parents[4]
    spec_path = repo_root / "classic/skills/uipath-maestro-bpmn/validator/bpmn-spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    for extension_type in ("Intsvc.EventTrigger", "Intsvc.WaitForEvent"):
        event = spec["extensionTypes"][extension_type]
        connection = next(
            field for field in event["inputFields"] if field["name"] == "connectionId"
        )
        assert connection["bindingInfo"] == {
            "resource": "Connection",
            "resourceKeyPattern": "${resourceKey}",
            "propertyAttribute": "ConnectionId",
        }
        assert "<uipath:context>" in event["xmlTemplate"]
        assert "=bindings.{connectionBindingId}" in event["xmlTemplate"]


def test_find_bpmn_file_without_hint_prefers_the_project_file(tmp_path, monkeypatch) -> None:
    """Two .bpmn files and no hint: the one beside project.uiproj wins.

    Flow graders aggregated over every ``*.flow``; BPMN graders that pass no
    name hint must not die on a stray draft or fixture copy.
    """
    project = tmp_path / "Proj"
    project.mkdir()
    (project / "Proj.bpmn").write_text("<x/>", encoding="utf-8")
    (project / "project.uiproj").write_text("{}", encoding="utf-8")
    (tmp_path / "draft.bpmn").write_text("<draft/>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.find_bpmn_file().endswith("Proj/Proj.bpmn")

    (tmp_path / "project.uiproj").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit):
        bpmn_check.find_bpmn_file()


def test_find_bpmn_file_with_hint_prefers_the_project_file(tmp_path, monkeypatch) -> None:
    """A hint narrows to a basename, not to a project.

    ``Proj-old.bpmn`` matches the hint ``Proj`` and sorts before ``Proj.bpmn``
    (``-`` is 0x2D, ``.`` is 0x2E), so returning the first match graded the
    stray draft -- the hazard resolve_project's docstring names.
    """
    project = tmp_path / "Proj"
    project.mkdir()
    (project / "Proj.bpmn").write_text("<x/>", encoding="utf-8")
    (project / "project.uiproj").write_text("{}", encoding="utf-8")
    (tmp_path / "Proj-old.bpmn").write_text("<x/>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.find_bpmn_file("Proj").endswith("Proj/Proj.bpmn")

    # Two files beside a project.uiproj: the file the task NAMED (`Proj.bpmn`)
    # beats a substring match, wherever it sorts.
    (tmp_path / "project.uiproj").write_text("{}", encoding="utf-8")
    assert bpmn_check.find_bpmn_file("Proj").endswith("Proj/Proj.bpmn")

    # Two exact matches beside a project.uiproj: the rule cannot pick, so the
    # pre-existing first-match behaviour stands rather than a spurious FAIL.
    (tmp_path / "Proj.bpmn").write_text("<x/>", encoding="utf-8")
    assert bpmn_check.find_bpmn_file("Proj") == "Proj.bpmn"


@pytest.mark.parametrize(
    "leftover",
    [
        "ShipmentReview.baseline.bpmn",
        "ShipmentReview.edited.bpmn",
        "ShipmentReview.merged.bpmn",
        "ShipmentReview.original.bpmn",
        "_created-scaffolds/ShipmentReview.bpmn",
        ".flow-sdk/original/ShipmentReview.bpmn",
        "tmp/ShipmentReview.bpmn",
        "tmp.Xa81kQ/ShipmentReview.bpmn",
        "bpmn-draft/ShipmentReview/baseline/Process.bpmn",
        "_setup/_shared/testdata/ShipmentReview/ShipmentReview.bpmn",
    ],
)
def test_find_bpmn_file_skips_brownfield_scratch_files(tmp_path, monkeypatch, leftover) -> None:
    """The brownfield pipeline's leftovers are never the graded file (builder-sdk#1871).

    `compile -o X.baseline.bpmn` holds the UNEDITED process and sorts before
    `X.bpmn`; seven correct v2 edits failed on it. No hint and a hint must both
    reach the target, and the validate-every-file helper must skip the leftover.
    """
    (tmp_path / "ShipmentReview.bpmn").write_text("<edited/>", encoding="utf-8")
    scratch = tmp_path / leftover
    scratch.parent.mkdir(parents=True, exist_ok=True)
    scratch.write_text("<unedited/>", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.is_scratch_bpmn(leftover)
    assert bpmn_check.find_bpmn_file("ShipmentReview") == "ShipmentReview.bpmn"
    assert bpmn_check.find_bpmn_file() == "ShipmentReview.bpmn"
    validate_bpmn = _load("validate_bpmn")
    assert validate_bpmn._bpmn_files() == [tmp_path / "ShipmentReview.bpmn"]


def test_is_scratch_bpmn_tests_directories_not_the_file_name() -> None:
    assert not bpmn_check.is_scratch_bpmn("tmp.bpmn")
    assert not bpmn_check.is_scratch_bpmn("Temp/Proj/Proj.bpmn")
    assert not bpmn_check.is_scratch_bpmn("ProjSolution/Proj/Proj.bpmn")
    assert bpmn_check.is_scratch_bpmn("node_modules/pkg/x.bpmn")


def test_resolve_project_skips_an_archived_scaffold(tmp_path, monkeypatch) -> None:
    """An agent archived a superseded scaffold under `_created-scaffolds/`
    (R15 generic-dynamic-node); the live project is the only candidate."""
    for root in (tmp_path / "AcrUserList" / "AcrUserList",
                 tmp_path / "_created-scaffolds" / "AcrUserListSolution" / "AcrUserList"):
        root.mkdir(parents=True)
        (root / "AcrUserList.bpmn").write_text("<x/>", encoding="utf-8")
        (root / "project.uiproj").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.resolve_project("AcrUserList.bpmn") == Path.cwd() / "AcrUserList" / "AcrUserList"


def _project_with_entry_point(root, entry_point: str):
    project = root / "Sol" / "Proj"
    project.mkdir(parents=True)
    (project / "project.uiproj").write_text("{}", encoding="utf-8")
    (project / "Proj.bpmn").write_text("<definitions/>", encoding="utf-8")
    (project / "Process.bpmn").write_text("<definitions/>", encoding="utf-8")
    (project / "entry-points.json").write_text(
        json.dumps({"entryPoints": [{"filePath": f"/content/{entry_point}#Event_start"}]}),
        encoding="utf-8",
    )


def test_find_bpmn_file_grades_the_entry_point_not_a_file_beside_it(tmp_path, monkeypatch) -> None:
    _project_with_entry_point(tmp_path, "Process.bpmn")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.find_bpmn_file("Proj").endswith("Proj/Process.bpmn")


def test_find_bpmn_file_keeps_the_named_file_when_it_is_the_entry_point(tmp_path, monkeypatch) -> None:
    _project_with_entry_point(tmp_path, "Proj.bpmn")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.find_bpmn_file("Proj").endswith("Proj/Proj.bpmn")


def test_context_value_strips_and_falls_back_to_element_text() -> None:
    """One canonical reading of an input, so one artifact gets one verdict.

    The copies this replaced disagreed on whitespace: some stripped, some did
    not, so the same file read as two different values depending on which
    grader opened it.
    """
    task = _service_task(
        """
        <bpmn:extensionElements>
          <uipath:activity type="Intsvc.ActivityExecution">
            <uipath:context>
              <uipath:input name="objectName" value="  send_files_to_channel  " />
              <uipath:input name="path">
                /v1/messages
              </uipath:input>
              <uipath:input name="empty" value="" />
            </uipath:context>
          </uipath:activity>
        </bpmn:extensionElements>
        """
    )

    assert context_value(task, "objectName") == "send_files_to_channel"
    # No value attribute: the element text carries it, stripped the same way.
    assert context_value(task, "path") == "/v1/messages"
    # An empty value attribute falls through to the (absent) text, not to the
    # literal "" of the attribute -- either way the caller sees "".
    assert context_value(task, "empty") == ""
    assert context_value(task, "notThere") == ""
    # Exact name matching: a re-cased name is a miss, not a loose hit.
    assert context_value(task, "objectname") == ""
    # all_node_values is the raw sweep: it keeps the attribute verbatim and
    # strips only the text form, which is why callers substring-match on it.
    assert sorted(all_node_values(task)) == [
        "  send_files_to_channel  ",
        "/v1/messages",
    ]


def test_has_type_matches_any_token_in_the_serialised_node() -> None:
    task = _service_task(
        '<uipath:activity type="Intsvc.ActivityExecution" version="v1" />'
    )

    assert has_type(task, "Intsvc.ActivityExecution")
    assert not has_type(task, "Orchestrator.StartJob")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # The CLI quotes the identifier; this is the artifact that made CI run
        # 35538478362 fail with `found 0` score-sorted nodes.
        ("ORDER BY 'score' ASC", ("score", "asc")),
        ("ORDER BY score DESC", ("score", "desc")),
        ("order by [score]", ("score", "")),
        ('ORDER BY "score"', ("score", "")),
        ("`score`", ("", "")),
        ("('active' = true)", ("", "")),
        ("", ("", "")),
    ],
)
def test_order_by_reads_every_identifier_quoting(text: str, expected: tuple) -> None:
    assert bpmn_check.order_by(text) == expected


def test_order_by_accepts_backticked_identifier() -> None:
    assert bpmn_check.order_by("... ORDER BY `score` desc") == ("score", "desc")


def test_query_filter_text_excludes_binding_values() -> None:
    """The filter blob must not inherit an `=` from a binding reference.

    With every input value in the blob, `=bindings.Binding_DataFabricFolder`
    satisfied the `string` row's `equals|=` operator half for free, so the
    operator assertion could not fail.
    """
    import importlib.util

    here = Path(__file__).parent
    spec = importlib.util.spec_from_file_location(
        "_check_df_smoke_query_filter", here / "check_df_smoke_query_filter.py"
    )
    grader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grader)

    task = ET.fromstring(
        f'<bpmn:sendTask xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}" id="Q">'
        "<bpmn:extensionElements><uipath:activity type=\"Intsvc.ActivityExecution\">"
        '<uipath:input name="folderKey" value="=bindings.Binding_DataFabricFolder" />'
        '<uipath:input name="queryExpression" target="query" '
        "value=\"'title' LIKE 'FilterFixture-Matrix'\" />"
        "</uipath:activity></bpmn:extensionElements></bpmn:sendTask>"
    )
    _pairs, text = grader.node_representation(task)

    assert "=bindings" not in text
    assert "folderkey" not in text
    field, tokens, operators = grader.EXPECTED["string"]
    assert not grader.has_expected_filter(text, field, tokens, operators)
    # The same node with a real equality operator still passes.
    assert grader.has_expected_filter(
        text + " 'title' = 'filterfixture-matrix'", field, tokens, operators
    )


def _load(name: str):
    import importlib.util

    path = Path(__file__).parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _outlook_receive_task(payload: str) -> ET.Element:
    return ET.fromstring(
        f'<bpmn:receiveTask xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}" '
        f'id="Wait_1"><bpmn:extensionElements><uipath:event '
        f'type="Intsvc.WaitForEvent">{payload}'
        "</uipath:event></bpmn:extensionElements></bpmn:receiveTask>"
    )


def _on_inbox_x(grader, task: ET.Element) -> bool:
    return grader.has_subject_contains_filter(task, ["X"])


def test_waitfor_reads_only_the_runtime_body_filter() -> None:
    grader = _load("check_outlook_waitfor_email")

    untargeted = _outlook_receive_task(
        '<uipath:input name="filter" type="json"><![CDATA['
        '{"expression":"(contains(subject, \'TestWaitFor\'))",'
        '"tree":{"filters":[{"id":"subject","operator":"Contains","value":"TestWaitFor"}]}}'
        "]]></uipath:input>"
    )
    assert not _on_inbox_x(grader, untargeted)

    tree_only = _outlook_receive_task(
        '<uipath:input name="metadata" type="json"><![CDATA['
        '{"essentialConfiguration":{"filter":{"filters":['
        '{"id":"subject","operator":"Contains","value":"TestWaitFor"}]}}}'
        "]]></uipath:input>"
    )
    assert not _on_inbox_x(grader, tree_only)

    body = _outlook_receive_task(
        '<uipath:input name="body" type="json" target="body"><![CDATA['
        '{"filters":{"expression":"(parentFolderId == \'X\') && '
        '(contains(subject, \'TestWaitFor\'))"},"queryParams":{"parentFolderId":"X"}}'
        "]]></uipath:input>"
    )
    assert _on_inbox_x(grader, body)


def _waitfor_body(expression: str, query_params: str = '{"parentFolderId":"X"}') -> ET.Element:
    return _outlook_receive_task(
        '<uipath:input name="body" type="json" target="body"><![CDATA['
        f'{{"filters":{{"expression":"{expression}"}},"queryParams":{query_params}}}'
        "]]></uipath:input>"
    )


def test_waitfor_rejects_negated_subject_clause() -> None:
    grader = _load("check_outlook_waitfor_email")
    scope = "(parentFolderId == 'X') && "
    for negated in (
        "!contains(subject, 'TestWaitFor')",
        "!(contains(subject, 'TestWaitFor'))",
        "not contains(subject, 'TestWaitFor')",
        "(contains(subject, 'TestWaitFor')) == false",
        "contains(subject, 'TestWaitFor') || true",
        "contains(subject, 'TestWaitFor') || contains(subject, 'Other')",
    ):
        assert not _on_inbox_x(grader, _waitfor_body(scope + negated)), negated


def test_waitfor_requires_the_subject_clause_in_exact_case() -> None:
    grader = _load("check_outlook_waitfor_email")
    scope = "(parentFolderId == 'X') && "

    assert _on_inbox_x(grader, _waitfor_body(scope + "contains(subject,'TestWaitFor')"))
    for wrong_case in ("contains(Subject,'TestWaitFor')", "Contains(subject,'TestWaitFor')", "CONTAINS(SUBJECT,'TestWaitFor')"):
        assert not _on_inbox_x(grader, _waitfor_body(scope + wrong_case)), wrong_case


def test_waitfor_requires_inbox_scope() -> None:
    grader = _load("check_outlook_waitfor_email")
    subject = "(contains(subject, 'TestWaitFor'))"

    assert not _on_inbox_x(grader, _waitfor_body(subject))
    assert not _on_inbox_x(grader, 
        _waitfor_body("(parentFolderId == 'X') && " + subject, "{}")
    )
    assert not _on_inbox_x(grader, 
        _waitfor_body("(parentFolderId == 'Y') && " + subject)
    )


def test_waitfor_requires_the_live_inbox_id() -> None:
    grader = _load("check_outlook_waitfor_email")
    task = _waitfor_body("(parentFolderId == 'X') && (contains(subject, 'TestWaitFor'))")

    assert grader.has_subject_contains_filter(task, ["X"])
    assert grader.has_subject_contains_filter(task, ["Other", "X"])
    assert not grader.has_subject_contains_filter(task, ["Other"])
    assert not grader.has_subject_contains_filter(task, ["XX"])
    # The clause names the Inbox but queryParams still points at another folder.
    mismatch = _waitfor_body("(parentFolderId == 'X') && (contains(subject, 'TestWaitFor'))", '{"parentFolderId":"Y"}')
    assert not grader.has_subject_contains_filter(mismatch, ["X"])


def test_waitfor_rejects_double_quoted_operands() -> None:
    grader = _load("check_outlook_waitfor_email")
    folder = "(parentFolderId == 'X')"
    subject = "(contains(subject, 'TestWaitFor'))"

    def body(expression: str) -> ET.Element:
        payload = json.dumps({"filters": {"expression": expression}, "queryParams": {"parentFolderId": "X"}})
        return _outlook_receive_task(
            f'<uipath:input name="body" type="json" target="body"><![CDATA[{payload}]]></uipath:input>'
        )

    assert _on_inbox_x(grader, body(f"{folder} && {subject}"))
    for double in (
        f'{folder} && (contains(subject, "TestWaitFor"))',
        f'{folder} && (contains(subject, `TestWaitFor`))',
        f'(parentFolderId == "X") && {subject}',
        f'(parentFolderId == `X`) && {subject}',
    ):
        assert not _on_inbox_x(grader, body(double)), double


def test_waitfor_rejects_ored_inbox_scope() -> None:
    grader = _load("check_outlook_waitfor_email")
    subject = "(contains(subject, 'TestWaitFor'))"

    for ored in ("(parentFolderId == 'X') || true", "(parentFolderId == 'X') || (parentFolderId == 'Y')"):
        assert not _on_inbox_x(grader, _waitfor_body(ored + " && " + subject)), ored


_WAIT_EVENT = (
    '<bpmn:extensionElements><uipath:event version="v1">'
    '<uipath:type value="Intsvc.WaitForEvent" version="v1" /><uipath:context>'
    '<uipath:input name="connectorKey" value="uipath-microsoft-outlook365" />'
    '<uipath:input name="operation" value="EMAIL_RECEIVED" />'
    "</uipath:context>"
    '<uipath:input name="body" type="json" target="body"><![CDATA['
    '{"filters":{"expression":"(parentFolderId == \'X\') && '
    '(contains(subject, \'TestWaitFor\'))"},"queryParams":{"parentFolderId":"X"}}'
    "]]></uipath:input></uipath:event></bpmn:extensionElements>"
)


def _waitfor_process(
    host: str, event_definition: str = "", payload: str = _WAIT_EVENT
) -> ET.Element:
    return ET.fromstring(
        f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}">'
        f'<bpmn:process id="P"><bpmn:{host} id="Wait_1">{payload}{event_definition}'
        f"</bpmn:{host}></bpmn:process></bpmn:definitions>"
    )


def test_waitfor_hosts() -> None:
    grader = _load("check_outlook_waitfor_email")
    message = "<bpmn:messageEventDefinition />"
    timer = "<bpmn:timerEventDefinition />"

    for host, definition in (("receiveTask", ""), ("intermediateCatchEvent", message)):
        nodes = grader.wait_for_event_nodes(_waitfor_process(host, definition))
        assert nodes and _on_inbox_x(grader, nodes[0]), host
    assert not grader.wait_for_event_nodes(_waitfor_process("intermediateCatchEvent"))
    assert not grader.wait_for_event_nodes(_waitfor_process("intermediateCatchEvent", timer))
    assert not grader.wait_for_event_nodes(
        _waitfor_process("intermediateCatchEvent", message + timer)
    )
    assert not grader.wait_for_event_nodes(_waitfor_process("boundaryEvent", message))

    for other in (
        _WAIT_EVENT.replace("Intsvc.WaitForEvent", "Maestro.ReceiveMessageEvent"),
        _WAIT_EVENT.replace("uipath-microsoft-outlook365", "uipath-google-gmail"),
    ):
        catch = _waitfor_process("intermediateCatchEvent", message, other)
        assert not grader.wait_for_event_nodes(catch)


_WAIT_CONNECTION = "75dfafb4-3717-470c-a5f6-bdc144757a67"
_WAIT_BINDING = (
    f'<uipath:binding id="bConn" default="{_WAIT_CONNECTION}" resource="Connection" '
    f'resourceKey="{_WAIT_CONNECTION}" propertyAttribute="ConnectionId" />'
)


_UNFILTERED_EVENT = _WAIT_EVENT.replace("(parentFolderId == \'X\') && ", "")


def _waitfor_file(
    tmp_path: Path,
    connection: str = '<uipath:input name="connection" value="=bindings.bConn" />',
    second_wait: str = "",
    second_first: bool = False,
) -> None:
    event = _WAIT_EVENT.replace("<uipath:context>", f"<uipath:context>{connection}")
    waits = [f'<bpmn:receiveTask id="Wait_1">{event}</bpmn:receiveTask>']
    if second_wait:
        second = second_wait.replace("<uipath:context>", f"<uipath:context>{connection}")
        waits.insert(0 if second_first else 1, f'<bpmn:receiveTask id="Wait_2">{second}</bpmn:receiveTask>')
    xml = (
        f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}">'
        f'<bpmn:process id="P"><bpmn:extensionElements><uipath:bindings version="v1">{_WAIT_BINDING}'
        "</uipath:bindings></bpmn:extensionElements>"
        '<bpmn:startEvent id="Start_1" />'
        f'{"".join(waits)}</bpmn:process></bpmn:definitions>'
    )
    folder = tmp_path / "OutlookWaitForEmail"
    folder.mkdir(exist_ok=True)
    (folder / "OutlookWaitForEmail.bpmn").write_text(xml, encoding="utf-8")


def _grade_waitfor(tmp_path: Path, monkeypatch, inbox_ids: list[str], **file_args) -> list[tuple]:
    grader = _load("check_outlook_waitfor_email")
    asked: list[tuple] = []

    def lookup(connection_id: str, env=None, deadline=None) -> list[str]:
        asked.append((connection_id, env))
        return inbox_ids

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(grader, "inbox_folder_ids", lookup)
    monkeypatch.setattr(grader, "grader_env", lambda: {"AUTH": "yes"})
    _waitfor_file(tmp_path, **file_args)
    grader.main()
    return asked


def test_waitfor_lists_the_inbox_on_the_bound_connection(tmp_path: Path, monkeypatch) -> None:
    asked = _grade_waitfor(tmp_path, monkeypatch, ["X"])

    assert asked == [(_WAIT_CONNECTION, {"AUTH": "yes"})]


def test_waitfor_starts_one_deadline_before_authentication_and_passes_it_to_the_lookup(tmp_path: Path, monkeypatch) -> None:
    grader = _load("check_outlook_waitfor_email")
    events: list[object] = []

    def start() -> float:
        events.append("deadline")
        return 123.0

    def auth() -> dict:
        events.append("auth")
        return {"AUTH": "yes"}

    def lookup(connection_id: str, env=None, deadline=None) -> list[str]:
        events.append(deadline)
        return ["X"]

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(grader, "start_deadline", start)
    monkeypatch.setattr(grader, "grader_env", auth)
    monkeypatch.setattr(grader, "inbox_folder_ids", lookup)
    _waitfor_file(tmp_path, second_wait=_WAIT_EVENT)
    grader.main()

    assert events == ["deadline", "auth", 123.0]


def test_waitfor_accepts_every_wait_filtered_with_one_inbox_lookup(tmp_path: Path, monkeypatch) -> None:
    asked = _grade_waitfor(tmp_path, monkeypatch, ["X"], second_wait=_WAIT_EVENT)

    assert asked == [(_WAIT_CONNECTION, {"AUTH": "yes"})]


@pytest.mark.parametrize("second_first", [False, True], ids=["unfiltered-second", "unfiltered-first"])
def test_waitfor_rejects_an_unfiltered_wait_beside_a_filtered_one(tmp_path: Path, monkeypatch, second_first: bool) -> None:
    with pytest.raises(SystemExit, match="Wait_2"):
        _grade_waitfor(tmp_path, monkeypatch, ["X"], second_wait=_UNFILTERED_EVENT, second_first=second_first)


def test_waitfor_fails_when_the_inbox_is_another_folder(tmp_path: Path, monkeypatch) -> None:
    with pytest.raises(SystemExit, match="live Inbox folder id"):
        _grade_waitfor(tmp_path, monkeypatch, ["AAMkInbox="])


def test_waitfor_fails_when_the_inbox_lookup_fails(tmp_path: Path, monkeypatch) -> None:
    grader = _load("check_outlook_waitfor_email")
    monkeypatch.chdir(tmp_path)
    _waitfor_file(tmp_path)

    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "not logged in")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(grader, "grader_env", dict)
    with pytest.raises(SystemExit, match="could not be resolved"):
        grader.main()


def test_waitfor_fails_without_a_bound_connection(tmp_path: Path, monkeypatch) -> None:
    grader = _load("check_outlook_waitfor_email")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(grader, "grader_env", dict)
    _waitfor_file(tmp_path, connection="")

    with pytest.raises(SystemExit, match="no bound Outlook connection"):
        grader.main()


def test_trigger_inbox_reads_parent_folder_from_body_query_params() -> None:
    grader = _load("check_outlook_trigger_inbox")

    trigger = ET.fromstring(
        f'<bpmn:startEvent xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}" '
        'id="Start_1"><bpmn:extensionElements><uipath:event version="v1">'
        '<uipath:input name="body" type="json" target="body"><![CDATA['
        '{"filters":{"expression":"(parentFolderId == \'X\')"},"queryParams":{"parentFolderId":"X"}}'
        "]]></uipath:input></uipath:event></bpmn:extensionElements></bpmn:startEvent>"
    )

    assert grader.find_parent_folder_id(trigger) == "X"


def test_trigger_inbox_ignores_body_outside_the_runtime_contract() -> None:
    grader = _load("check_outlook_trigger_inbox")

    def trigger(body_input: str) -> ET.Element:
        return ET.fromstring(
            f'<bpmn:startEvent xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}" '
            'id="Start_1"><bpmn:extensionElements><uipath:event version="v1">'
            f"{body_input}</uipath:event></bpmn:extensionElements></bpmn:startEvent>"
        )

    untargeted = trigger(
        '<uipath:input name="body" type="json"><![CDATA['
        '{"queryParams":{"parentFolderId":"X"}}]]></uipath:input>'
    )
    top_level = trigger(
        '<uipath:input name="body" type="json" target="body"><![CDATA['
        '{"parentFolderId":"X"}]]></uipath:input>'
    )

    assert grader.find_parent_folder_id(untargeted) == ""
    assert grader.find_parent_folder_id(top_level) == ""


def test_validate_bpmn_fails_malformed_xml_without_calling_the_cli(tmp_path, monkeypatch) -> None:
    """`validate` tokenizes tolerantly, so the CLI cannot carry this criterion.

    An unbound namespace prefix is the case the skill calls out: the CLI
    reports Valid, a real parser does not.
    """
    validate_bpmn = _load("validate_bpmn")

    (tmp_path / "Broken.bpmn").write_text(
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">'
        '<bpmn:process id="p"><ghost:task id="t"/></bpmn:process></bpmn:definitions>',
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    def _no_cli(*args, **kwargs):
        raise AssertionError("CLI must not run on a file that does not parse")

    monkeypatch.setattr(validate_bpmn.subprocess, "run", _no_cli)

    assert validate_bpmn.main([]) == 1


def test_find_bpmn_file_without_hint_accepts_identical_copies(tmp_path, monkeypatch) -> None:
    """Two byte-identical .bpmn files, both beside a project.uiproj: one
    artifact, not ambiguity (the agent copied its scaffold into the solution
    wrapper on CI run 35538279757). Differing content still fails."""
    for d in ("Proj", "ProjSolution/Proj"):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / "Proj.bpmn").write_text("<x/>", encoding="utf-8")
        (tmp_path / d / "project.uiproj").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.find_bpmn_file().endswith("Proj.bpmn")

    (tmp_path / "Proj" / "Proj.bpmn").write_text("<y/>", encoding="utf-8")
    with pytest.raises(SystemExit):
        bpmn_check.find_bpmn_file()


def _studio_web_project(root: Path, solution: str, project: str) -> Path:
    """Studio Web's export layout: ``<Solution>/<Project>/Process.bpmn`` beside ``project.uiproj``."""
    directory = root / solution / project
    directory.mkdir(parents=True)
    (directory / "Process.bpmn").write_text("<x/>", encoding="utf-8")
    (directory / "project.uiproj").write_text("{}", encoding="utf-8")
    return directory


def test_find_bpmn_file_takes_studio_webs_process_bpmn_for_the_named_project(tmp_path, monkeypatch) -> None:
    _studio_web_project(tmp_path, "ExpenseApprovalBpmn", "ExpenseApprovalBpmn")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.find_bpmn_file("ExpenseApprovalBpmn") == "ExpenseApprovalBpmn/ExpenseApprovalBpmn/Process.bpmn"


def test_find_bpmn_file_refuses_process_bpmn_in_another_project(tmp_path, monkeypatch) -> None:
    _studio_web_project(tmp_path, "Sol", "OtherProject")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit):
        bpmn_check.find_bpmn_file("ExpenseApprovalBpmn")


def test_resolve_project_takes_studio_webs_process_bpmn(tmp_path, monkeypatch) -> None:
    project = _studio_web_project(tmp_path, "Sol", "Proj")
    _studio_web_project(tmp_path, "Sol", "Other")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.resolve_project("Proj.bpmn") == project


def test_resolve_bpmn_file_returns_studio_webs_process_bpmn(tmp_path, monkeypatch) -> None:
    project = _studio_web_project(tmp_path, "Sol", "Proj")
    monkeypatch.chdir(tmp_path)

    assert bpmn_check.resolve_bpmn_file("Proj.bpmn") == project / "Process.bpmn"


@pytest.mark.parametrize(
    ("path", "named"),
    [
        ("Sol/Proj/Proj.bpmn", True),
        ("Sol/Proj/Process.bpmn", True),
        ("Sol/Other/Process.bpmn", False),
        ("Sol/Proj/Draft.bpmn", False),
    ],
)
def test_bpmn_file_is_named(path: str, named: bool) -> None:
    assert bpmn_check.bpmn_file_is_named(path, "Proj") is named


def _check_present(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    script = Path(__file__).with_name("check_bpmn_present.py")
    return subprocess.run([sys.executable, str(script), *args], cwd=cwd, capture_output=True, text=True)


def test_check_bpmn_present_checks_files_beside_and_text_inside_the_bpmn(tmp_path) -> None:
    project = _studio_web_project(tmp_path, "Sol", "Proj")
    (project / "Process.bpmn").write_text("<x>Article not found</x>", encoding="utf-8")

    assert _check_present(tmp_path, "Proj", "--beside", "project.uiproj", "--contains", "Article not found").returncode == 0
    missing = _check_present(tmp_path, "Proj", "--beside", "operate.json")
    assert missing.returncode != 0
    assert "operate.json missing beside" in missing.stderr
    absent = _check_present(tmp_path, "Proj", "--contains", "exclusiveGateway")
    assert absent.returncode != 0
    assert "does not contain" in absent.stderr


def test_resolve_project_excludes_the_live_run_copy(tmp_path, monkeypatch) -> None:
    """A live grader's ephemeral solution holds an imported copy of the
    project; ``exclude_under`` keeps it out of the candidate set."""
    for d in ("ProjSolution/Proj", "proj-live/ProjLiveEval/Proj"):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / "Proj.bpmn").write_text("<x/>", encoding="utf-8")
        (tmp_path / d / "project.uiproj").write_text("{}", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit):
        bpmn_check.resolve_project("Proj.bpmn")
    resolved = bpmn_check.resolve_project("Proj.bpmn", exclude_under=[Path("proj-live")])
    assert resolved == tmp_path / "ProjSolution" / "Proj"


def _send_task(payload: str) -> ET.Element:
    return ET.fromstring(
        f'<bpmn:sendTask xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}" '
        f'id="Send_1"><bpmn:extensionElements><uipath:activity version="v1">'
        f"{payload}</uipath:activity></bpmn:extensionElements></bpmn:sendTask>"
    )


def test_body_object_reads_a_single_json_blob() -> None:
    task = _send_task(
        '<uipath:input name="body" type="json" target="body"><![CDATA['
        '{"title": "T", "score": 7.25, "active": true, "viewCount": 3}'
        "]]></uipath:input>"
    )
    assert bpmn_check.body_object(task) == {
        "title": "T",
        "score": 7.25,
        "active": True,
        "viewCount": 3,
    }


@pytest.mark.parametrize(
    "payload",
    [
        '<uipath:input name="body" type="json" target="body"><![CDATA[{"a": 1}]]></uipath:input>'
        '<uipath:input name="extra" type="json" target="body"><![CDATA[{"b": 2}]]></uipath:input>',
        '<uipath:input name="score" type="number" target="body" value="7" />'
        '<uipath:input name="title" type="string" target="body" value="T" />',
    ],
)
def test_body_object_rejects_several_body_inputs(payload: str) -> None:
    with pytest.raises(bpmn_check.BodyShapeError, match="does not merge"):
        bpmn_check.body_object(_send_task(payload))


def test_body_object_rejects_a_per_field_scalar() -> None:
    task = _send_task('<uipath:input name="score" type="number" target="body" value="7" />')
    with pytest.raises(bpmn_check.BodyShapeError, match="must be an object"):
        bpmn_check.body_object(task)


def test_body_object_ignores_non_body_inputs() -> None:
    task = _send_task(
        '<uipath:input name="body" type="json" target="body"><![CDATA[{"title": "T"}]]></uipath:input>'
        '<uipath:input name="entityName" type="string" target="path" value="FlowCodeEvalEntity" />'
    )
    assert bpmn_check.body_object(task) == {"title": "T"}


def test_body_object_leaves_expressions_as_strings() -> None:
    task = _send_task(
        '<uipath:input name="body" type="json" target="body"><![CDATA['
        '{"score": "=vars.Score", "active": "=js:vars.flag"}]]></uipath:input>'
    )
    assert bpmn_check.body_object(task) == {
        "score": "=vars.Score",
        "active": "=js:vars.flag",
    }


def test_body_object_rejects_a_whole_body_expression() -> None:
    task = _send_task('<uipath:input name="body" type="json" target="body" value="=vars.payload" />')
    with pytest.raises(bpmn_check.BodyShapeError, match="expression"):
        bpmn_check.body_object(task)


def test_body_object_is_empty_without_body_inputs() -> None:
    task = _send_task('<uipath:input name="limit" type="number" target="query" value="100" />')
    assert bpmn_check.body_object(task) == {}
    assert bpmn_check.body_fields(task) == []


def test_path_parameters_reads_v1_per_field_inputs() -> None:
    task = _send_task(
        '<uipath:input name="entityName" type="string" target="path" value="FlowCodeEvalEntity" />'
        '<uipath:input name="recordId" type="string" target="path" value="=vars.Id" />'
        '<uipath:input name="limit" type="number" target="query" value="100" />'
    )
    assert bpmn_check.path_parameters(task) == {
        "entityName": "FlowCodeEvalEntity",
        "recordId": "=vars.Id",
    }


def test_path_parameters_reads_the_v2_json_input() -> None:
    task = _send_task(
        '<uipath:input name="pathParameters" type="json" target="pathParameters"><![CDATA['
        '{"entityName": "NonExistentEntity", "fieldName": " file "}]]></uipath:input>'
        '<uipath:input name="queryParameters" type="json" target="queryParameters"><![CDATA['
        '{"entityName": "QueryOnly"}]]></uipath:input>'
    )
    assert bpmn_check.path_parameters(task) == {
        "entityName": "NonExistentEntity",
        "fieldName": "file",
    }


def test_query_parameters_reads_both_shapes() -> None:
    task = _send_task(
        '<uipath:input name="isAscending" type="boolean" target="query" value="false" />'
        '<uipath:input name="queryParameters" type="json" target="queryParameters"><![CDATA['
        '{"entityScope": "tenant", "tenantEntityName": "NonExistentEntity", "limit": 5, '
        '"ratio": 0.5, "count": true}]]></uipath:input>'
        '<uipath:input name="pathParameters" type="json" target="pathParameters"><![CDATA['
        '{"entityName": "PathOnly"}]]></uipath:input>'
    )
    assert bpmn_check.query_parameters(task) == {
        "isAscending": "false",
        "entityScope": "tenant",
        "tenantEntityName": "NonExistentEntity",
        "limit": "5",
        "ratio": "0.5",
        "count": "true",
    }


@pytest.mark.parametrize(
    "payload",
    [
        "not json",
        '["NonExistentEntity"]',
        '{"entityName": null}',
        '{"entityName": {"name": "X"}}',
        '{"entityName": ["X"]}',
        "",
    ],
)
def test_path_parameters_skips_a_v2_payload_that_names_nothing(payload: str) -> None:
    task = _send_task(
        f'<uipath:input name="pathParameters" type="json" target="pathParameters"><![CDATA[{payload}]]></uipath:input>'
    )
    assert bpmn_check.path_parameters(task) == {}


QUERY_V2_SEND_AS = (
    '<uipath:input name="queryParameters" type="json" target="queryParameters">'
    '<![CDATA[{{"send_as": {}}}]]></uipath:input>'
)
QUERY_V1_SEND_AS = '<uipath:input name="send_as" type="string" target="query" value="user" />'


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (QUERY_V1_SEND_AS, ["user"]),
        (QUERY_V2_SEND_AS.format('"user"'), ["user"]),
        (QUERY_V2_SEND_AS.format('"bot"'), ["bot"]),
        (QUERY_V1_SEND_AS.replace('"user"', '"user "'), ["user "]),
        (QUERY_V2_SEND_AS.format('" user"'), [" user"]),
        (QUERY_V2_SEND_AS.format("true"), ["true"]),
        (QUERY_V2_SEND_AS.format("null"), ["null"]),
        (QUERY_V1_SEND_AS + QUERY_V2_SEND_AS.format('"user"'), ["user", "user"]),
        (QUERY_V2_SEND_AS.format('"user"') * 2, ["user", "user"]),
        (QUERY_V2_SEND_AS.format('"user"').replace("send_as", "other"), []),
        (QUERY_V2_SEND_AS.format('"user"').replace('{"send_as": "user"}', "not json"), []),
        (
            '<uipath:input name="pathParameters" type="json" target="pathParameters">'
            '<![CDATA[{"send_as": "user"}]]></uipath:input>',
            [],
        ),
    ],
    ids=[
        "v1",
        "v2",
        "v2-bot",
        "v1-unstripped",
        "v2-unstripped",
        "v2-bool",
        "v2-null",
        "both-shapes",
        "two-v2-inputs",
        "v2-other-key",
        "v2-not-json",
        "v2-path",
    ],
)
def test_query_values_counts_every_occurrence(payload: str, expected: list[str]) -> None:
    assert bpmn_check.query_values(_send_task(payload), "send_as") == expected


def test_query_filter_text_reads_a_v2_query_expression() -> None:
    grader = _load("check_df_smoke_query_filter")
    task = _send_task(
        '<uipath:input name="queryParameters" type="json" target="queryParameters"><![CDATA['
        '{"queryExpression": "title = \'FilterFixture-Matrix\' ORDER BY score DESC", '
        '"folderKey": "=bindings.Binding_DataFabricFolder"}]]></uipath:input>'
    )
    pairs, text = grader.node_representation(task)

    assert "=bindings" not in text
    assert grader.has_expected_filter(text, *grader.EXPECTED["string"])
    assert grader.sorted_field(pairs, text) == "score"
    assert grader.is_descending(pairs, text)


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ('{"queryExpression": "=js:\'InvoiceNumber = \' + vars.Var_Invoice"}', True),
        ('{"queryExpression": ""}', False),
        ('{"limit": 100}', False),
    ],
    ids=["v2-expression", "v2-empty", "v2-no-filter"],
)
def test_billing_filter_reads_a_v2_query_expression(query: str, expected: bool) -> None:
    grader = _load("check_billing_invoice_lookup")
    task = _send_task(
        '<uipath:input name="queryParameters" type="json" target="queryParameters">'
        f"<![CDATA[{query}]]></uipath:input>"
    )
    assert grader.has_nonempty_filter(task) is expected


def test_body_object_is_empty_for_an_empty_body_input() -> None:
    task = _send_task('<uipath:input name="body" type="json" target="body" />')
    assert bpmn_check.body_object(task) == {}


def test_body_object_fails_a_malformed_body_blob() -> None:
    bad_json = _send_task(
        '<uipath:input name="body" type="json" target="body"><![CDATA[{"a": ]]></uipath:input>'
    )
    with pytest.raises(bpmn_check.BodyShapeError, match="not valid JSON"):
        bpmn_check.body_object(bad_json)

    not_object = _send_task(
        '<uipath:input name="body" type="json" target="body"><![CDATA[[1, 2]]]></uipath:input>'
    )
    with pytest.raises(bpmn_check.BodyShapeError, match="must be an object"):
        bpmn_check.body_object(not_object)


def _process(nodes: str) -> ET.Element:
    return ET.fromstring(f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}"><bpmn:process id="P">{nodes}</bpmn:process></bpmn:definitions>')


def test_tag_case_hint_names_the_pascal_case_tag() -> None:
    hint = tag_case_hint(_process('<bpmn:UserTask id="T" />'), "userTask")
    assert hint == " (found bpmn:UserTask; tags are case-sensitive, expected bpmn:userTask)"


@pytest.mark.parametrize(
    "nodes",
    ['<bpmn:userTask id="T" />', '<bpmn:userTask id="T" /><bpmn:UserTask id="U" />', '<bpmn:serviceTask id="S" />'],
    ids=["exact-case", "both-cases", "absent"],
)
def test_tag_case_hint_silent(nodes) -> None:
    assert tag_case_hint(_process(nodes), "userTask") == ""


def _connector_task(type_value: str, context: str, body: dict | None = None) -> str:
    body_input = (
        f'<uipath:input name="body" type="json" target="body"><![CDATA[{json.dumps(body)}]]></uipath:input>'
        if body is not None
        else ""
    )
    return (
        f'<bpmn:sendTask id="Task_{type_value}"><bpmn:extensionElements><uipath:activity version="v1">'
        f'<uipath:type value="{type_value}" version="v1" /><uipath:context>{context}</uipath:context>'
        f"{body_input}</uipath:activity></bpmn:extensionElements></bpmn:sendTask>"
    )


def _requests(*tasks: str) -> list[tuple[str, str, str, bpmn_check.RequestShape]]:
    root = ET.fromstring(
        f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}">'
        f'<bpmn:process id="P">{"".join(tasks)}</bpmn:process></bpmn:definitions>'
    )
    return [
        (task.attrib["id"], method, path, shape)
        for task, method, path, shape in bpmn_check.connector_requests(root, "uipath-uipath-testmanager")
    ]


HTTP_CONTEXT = '<uipath:input name="connectorKey" type="string" value="uipath-uipath-http" />'


def test_connector_requests_reads_activity_execution_context() -> None:
    task = _connector_task(
        "Intsvc.ActivityExecution",
        '<uipath:input name="connectorKey" type="string" value="uipath-uipath-testmanager" />'
        '<uipath:input name="method" type="string" value="GETBYID" />'
        '<uipath:input name="path" type="string" value="/v2/{projectId}/testexecutions/{id}" />',
    )
    assert _requests(task) == [
        (
            "Task_Intsvc.ActivityExecution",
            "GETBYID",
            "/v2/{projectId}/testexecutions/{id}",
            bpmn_check.RequestShape.ACTIVITY,
        )
    ]


@pytest.mark.parametrize(
    "url, expected",
    [
        ("=js:'/v2/' + vars.P + '/testexecutions/' + vars.Id", "/v2/{}/testexecutions/{}"),
        ('=js:"/v2/" + vars.P + "/teststeplogs"', "/v2/{}/teststeplogs"),
        ("=js:`/v2/${vars.P}/testcaselogs/${vars.Id}`", "/v2/{}/testcaselogs/{}"),
        ("=js:'/v2/' + vars.P + `/testcaselogs/${vars.Id}`", "/v2/{}/testcaselogs/{}"),
        ("=js:('/v2/' + vars.P + '/teststeplogs')", "/v2/{}/teststeplogs"),
        ("=vars.Url", "{}"),
        ("/v2/{projectId}/teststeplogs", "/v2/{projectId}/teststeplogs"),
        ("/v2/{}/teststeplogs", "/v2/{literal}/teststeplogs"),
        ("=js:'/v2/{}/testcaselogs/' + vars.Id", "/v2/{literal}/testcaselogs/{}"),
        ("=js:`/v2/{}/testcaselogs/${vars.Id}`", "/v2/{literal}/testcaselogs/{}"),
    ],
)
def test_connector_requests_reads_connector_mode_http_body(url: str, expected: str) -> None:
    body = {
        "authentication": "connector",
        "targetConnector": "uipath-uipath-testmanager",
        "method": "GET",
        "url": url,
    }
    task = _connector_task("Intsvc.UnifiedHttpRequest", HTTP_CONTEXT, body)
    assert _requests(task) == [
        ("Task_Intsvc.UnifiedHttpRequest", "GET", expected, bpmn_check.RequestShape.HTTP)
    ]


def test_connector_requests_falls_back_to_body_path() -> None:
    body = {
        "authentication": "connector",
        "targetConnector": "uipath-uipath-testmanager",
        "method": "DELETE",
        "path": "/v2/p/testexecutions/1",
    }
    task = _connector_task("Intsvc.UnifiedHttpRequest", HTTP_CONTEXT, body)
    assert _requests(task) == [
        (
            "Task_Intsvc.UnifiedHttpRequest",
            "DELETE",
            "/v2/p/testexecutions/1",
            bpmn_check.RequestShape.HTTP,
        )
    ]


@pytest.mark.parametrize(
    "overrides",
    [
        {"authentication": "manual"},
        {"targetConnector": "uipath-salesforce-slack"},
        {"targetConnector": None},
    ],
)
def test_connector_requests_skips_other_http_requests(overrides: dict) -> None:
    body = {
        "authentication": "connector",
        "targetConnector": "uipath-uipath-testmanager",
        "method": "GET",
        "url": "/v2/p/teststeplogs",
    }
    body.update(overrides)
    body = {k: v for k, v in body.items() if v is not None}
    task = _connector_task("Intsvc.UnifiedHttpRequest", HTTP_CONTEXT, body)
    assert _requests(task) == []


def test_connector_requests_skips_mismatched_shells() -> None:
    body = {
        "authentication": "connector",
        "targetConnector": "uipath-uipath-testmanager",
        "method": "GET",
        "url": "/v2/p/teststeplogs",
    }
    other_connector = _connector_task(
        "Intsvc.ActivityExecution",
        '<uipath:input name="connectorKey" type="string" value="uipath-salesforce-slack" />',
    )
    http_on_tm_key = _connector_task(
        "Intsvc.UnifiedHttpRequest",
        '<uipath:input name="connectorKey" type="string" value="uipath-uipath-testmanager" />',
        body,
    )
    assert _requests(other_connector, http_on_tm_key) == []


def test_connector_requests_skips_unreadable_body() -> None:
    task = _connector_task("Intsvc.UnifiedHttpRequest", HTTP_CONTEXT).replace(
        "</uipath:activity>",
        '<uipath:input name="body" type="json" target="body" value="=vars.Body" /></uipath:activity>',
    )
    assert _requests(task) == []


def test_connector_requests_skips_legacy_sdk_http() -> None:
    body = {
        "authentication": "connector",
        "targetConnector": "uipath-uipath-testmanager",
        "method": "GET",
        "url": "=js:'/v2/' + vars.P + '/teststeplogs'",
    }
    context = (
        '<uipath:input name="connectorKey" type="string" value="uipath-uipath-testmanager" />'
        '<uipath:input name="objectName" type="string" value="http-request" />'
        '<uipath:input name="method" type="string" value="POST" />'
        '<uipath:input name="path" type="string" value="/http-request" />'
    )
    task = _connector_task("Intsvc.ActivityExecution", context, body)
    assert _requests(task) == []


ITEM_OPERATIONS = [
    bpmn_check.ConnectorOperation("get an item", "Item", {"getbyid", "get"}, "/v2/{p}/items/{id}"),
    bpmn_check.ConnectorOperation("list items", "Item", {"get"}, "/v2/{p}/items"),
]


def _item_requests(*methods: str) -> list[tuple[ET.Element, str, str, bpmn_check.RequestShape]]:
    tasks = "".join(
        _connector_task(
            "Intsvc.ActivityExecution",
            '<uipath:input name="connectorKey" type="string" value="uipath-uipath-testmanager" />'
            '<uipath:input name="objectName" type="string" value="Item" />'
            f'<uipath:input name="method" type="string" value="{method}" />',
        ).replace('id="Task_Intsvc.ActivityExecution"', f'id="Task_{i}"')
        for i, method in enumerate(methods)
    )
    root = ET.fromstring(
        f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}">'
        f'<bpmn:process id="P">{tasks}</bpmn:process></bpmn:definitions>'
    )
    return list(bpmn_check.connector_requests(root, "uipath-uipath-testmanager"))


def test_require_operations_needs_a_node_per_operation() -> None:
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations(_item_requests("GET"), ITEM_OPERATIONS, "item")
    assert "\n  list items (" in str(exc.value)
    assert "get an item (" not in str(exc.value)


def test_require_operations_matches_regardless_of_order() -> None:
    bpmn_check.require_operations(_item_requests("GET", "GETBYID"), ITEM_OPERATIONS, "item")


def test_require_operations_names_only_http_verbs_for_http() -> None:
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations([], ITEM_OPERATIONS[:1], "item")
    assert "method in ['get', 'getbyid'], or HTTP GET '/v2/{p}/items/{id}'" in str(exc.value)


def test_require_operations_names_the_operation_that_took_the_node() -> None:
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations(_item_requests("GET"), ITEM_OPERATIONS, "item")
    assert "already used: Task_0 by 'get an item'" in str(exc.value)

    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations([], ITEM_OPERATIONS, "item")
    assert "already used" not in str(exc.value)


@pytest.mark.parametrize(
    "operation",
    [
        bpmn_check.ConnectorOperation("any", "Item", {"get"}, ""),
        bpmn_check.ConnectorOperation("any", "Item", {"get"}, "/"),
        bpmn_check.ConnectorOperation("no verb", "Item", set(), "/v2/{p}/items/{id}"),
        bpmn_check.ConnectorOperation(
            "empty alternative", "Item", {"get"}, "/v2/{p}/items/{id}", alternatives=(("Order", ""),)
        ),
    ],
)
def test_require_operations_rejects_operations_that_fail_open(
    operation: bpmn_check.ConnectorOperation,
) -> None:
    with pytest.raises(ValueError):
        bpmn_check.require_operations([], [operation], "item")


def _http_item_requests(
    *requests: tuple[str, str],
) -> list[tuple[ET.Element, str, str, bpmn_check.RequestShape]]:
    tasks = "".join(
        _connector_task(
            "Intsvc.UnifiedHttpRequest",
            HTTP_CONTEXT,
            {
                "authentication": "connector",
                "targetConnector": "uipath-uipath-testmanager",
                "method": method,
                "url": url,
            },
        ).replace('id="Task_Intsvc.UnifiedHttpRequest"', f'id="Task_{i}"')
        for i, (method, url) in enumerate(requests)
    )
    root = ET.fromstring(
        f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}">'
        f'<bpmn:process id="P">{tasks}</bpmn:process></bpmn:definitions>'
    )
    return list(bpmn_check.connector_requests(root, "uipath-uipath-testmanager"))


ANY_RECORD = bpmn_check.ConnectorOperation(
    "get a record", "Item", {"getbyid"}, "/v2/{p}/items/{id}",
    alternatives=(("Order", "/v2/{p}/orders/{id}"),),
)


def _element_requests(*tasks: str) -> list[tuple[ET.Element, str, str, bpmn_check.RequestShape]]:
    tasks = tuple(t.replace('id="Task_', f'id="Task_{i}_', 1) for i, t in enumerate(tasks))
    root = ET.fromstring(
        f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}">'
        f'<bpmn:process id="P">{"".join(tasks)}</bpmn:process></bpmn:definitions>'
    )
    return list(bpmn_check.connector_requests(root, "uipath-uipath-testmanager"))


def _activity(object_name: str, method: str) -> str:
    return _connector_task(
        "Intsvc.ActivityExecution",
        '<uipath:input name="connectorKey" type="string" value="uipath-uipath-testmanager" />'
        f'<uipath:input name="objectName" type="string" value="{object_name}" />'
        f'<uipath:input name="method" type="string" value="{method}" />',
    )


def _http(method: str, url: str) -> str:
    body = {
        "authentication": "connector",
        "targetConnector": "uipath-uipath-testmanager",
        "method": method,
        "url": url,
    }
    return _connector_task("Intsvc.UnifiedHttpRequest", HTTP_CONTEXT, body)


@pytest.mark.parametrize(
    "task",
    [
        _activity("Item", "GETBYID"),
        _activity("Order", "GETBYID"),
        _http("GET", "=js:'/v2/' + vars.P + '/items/' + vars.Id"),
        _http("GET", "=js:'/v2/' + vars.P + '/orders/' + vars.Id"),
    ],
)
def test_require_operations_accepts_any_target(task: str) -> None:
    bpmn_check.require_operations(_element_requests(task), [ANY_RECORD], "record")


@pytest.mark.parametrize(
    "task",
    [
        _activity("Other", "GETBYID"),
        _activity("Order", "GET"),
        _http("GETBYID", "=js:'/v2/' + vars.P + '/orders/' + vars.Id"),
        _http("GET", "=js:'/v2/' + vars.P + '/others/' + vars.Id"),
        _http("GET", "=js:'/v2/{p}/orders/' + vars.Id"),
    ],
)
def test_require_operations_rejects_unlisted_target(task: str) -> None:
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations(_element_requests(task), [ANY_RECORD], "record")
    assert (
        "get a record (objectName in ['Item', 'Order'] with method in ['getbyid'], "
        "or HTTP GET on one of ['/v2/{p}/items/{id}', '/v2/{p}/orders/{id}']"
    ) in str(exc.value)


def test_require_operations_any_target_needs_a_node_each() -> None:
    operations = [ANY_RECORD, ANY_RECORD._replace(label="get another record")]
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations(
            _element_requests(_activity("Order", "GETBYID")), operations, "record"
        )
    assert "\n  get another record (" in str(exc.value)

    two = _element_requests(_activity("Order", "GETBYID"), _http("GET", "/v2/p/items/1"))
    bpmn_check.require_operations(two, operations, "record")


UPDATE_AND_EXECUTE = [
    bpmn_check.ConnectorOperation("update an item", "Item", {"patch"}, "/v2/{p}/items/{id}"),
    bpmn_check.ConnectorOperation("execute items", "ExecuteItems", {"post"}, "/v2/{p}/items/startexecute"),
]


def test_require_operations_keeps_placeholders_off_sibling_literals() -> None:
    requests = _http_item_requests(("PATCH", "/v2/p/items/startexecute"), ("POST", "/v2/p/items/startexecute"))
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations(requests, UPDATE_AND_EXECUTE, "item")
    assert "\n  update an item (" in str(exc.value)
    assert "execute items (" not in str(exc.value)

    requests = _http_item_requests(("PATCH", "/v2/p/items/5"), ("POST", "/v2/p/items/startexecute"))
    bpmn_check.require_operations(requests, UPDATE_AND_EXECUTE, "item")


@pytest.mark.parametrize("methods", [{"getbyid"}, {"GETBYID"}])
def test_require_operations_reads_getbyid_only_as_http_get(methods: set[str]) -> None:
    operations = [bpmn_check.ConnectorOperation("get an item", "Item", methods, "/v2/{p}/items/{id}")]
    bpmn_check.require_operations(_item_requests("GETBYID"), operations, "item")
    bpmn_check.require_operations(_http_item_requests(("GET", "/v2/p/items/5")), operations, "item")
    with pytest.raises(SystemExit):
        bpmn_check.require_operations(_item_requests("GET"), operations, "item")


def test_require_operations_keeps_placeholders_off_alternative_literals() -> None:
    execute = bpmn_check.ConnectorOperation(
        "execute", "Run", {"post"}, "/v2/{p}/runs", alternatives=(("ExecuteItems", "/v2/{p}/items/startexecute"),)
    )
    operations = [UPDATE_AND_EXECUTE[0], execute]
    requests = _http_item_requests(("PATCH", "/v2/p/items/startexecute"), ("POST", "/v2/p/runs"))
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations(requests, operations, "item")
    assert "\n  update an item (" in str(exc.value)


@pytest.mark.parametrize(
    "item",
    [
        "=js:vars.Var_ReqCreate_body.id",
        "=vars.Var_ReqCreate_body.id",
        "vars.Var_ReqCreate_body.id",
        "$vars.Var_ReqCreate_body.id",
        "x=js:vars.Var_ReqCreate_body.id",
    ],
)
def test_require_operations_rejects_expression_written_mid_url(item: str) -> None:
    operations = [
        bpmn_check.ConnectorOperation("get an item", "Item", {"get"}, "/v2/{p}/requirements/{id}"),
    ]
    requests = _http_item_requests(("GET", f"/v2/253699db-0c2e/requirements/{item}"))
    with pytest.raises(SystemExit) as exc:
        bpmn_check.require_operations(requests, operations, "item")
    assert "\n  get an item (" in str(exc.value)



def test_require_operations_ignores_method_case() -> None:
    operations = [
        bpmn_check.ConnectorOperation("get an item", "Item", {"GETBYID", "GET"}, "/v2/{p}/items/{id}"),
    ]
    bpmn_check.require_operations(_item_requests("getbyid"), operations, "item")
    bpmn_check.require_operations(_http_item_requests(("get", "/v2/p/items/5")), operations, "item")


@pytest.mark.parametrize(
    ("value", "literal"),
    [
        ('=js:"user"', "user"),
        ("=js:'user'", "user"),
        ("user", "user"),
        ('=js:""', ""),
        ('=js:"us" + vars.x', '=js:"us" + vars.x'),
        ("=js:'user\"", "=js:'user\""),
        ("=js:vars.sendAs", "=js:vars.sendAs"),
        ('"user"', '"user"'),
    ],
)
def test_js_constant(value: str, literal: str) -> None:
    assert bpmn_check.js_constant(value) == literal
