import os
import sys
import xml.etree.ElementTree as ET

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bpmn_check import NS  # noqa: E402
from check_action_app_task import check  # noqa: E402

APP_INPUTS = (
    '<uipath:input name="name" value="=bindings.b1" /><uipath:input name="folderPath" value="=bindings.b2" />'
)
COMPLETER = '<uipath:output name="completedBy" source="=hitlTask.CompletedByUser.EmailAddress" var="completedBy" />'


def _process(inputs: str = APP_INPUTS, *, version: str = "v2", folder: str = "Finance", output: str = COMPLETER):
    return ET.fromstring(
        f'<bpmn:definitions xmlns:bpmn="{NS["bpmn"]}" xmlns:uipath="{NS["uipath"]}"><bpmn:process>'
        "<bpmn:extensionElements><uipath:bindings>"
        '<uipath:binding id="b1" default="InvoiceApproval" resource="app" propertyAttribute="name" />'
        f'<uipath:binding id="b2" default="{folder}" resource="app" propertyAttribute="folderPath" />'
        "</uipath:bindings></bpmn:extensionElements>"
        '<bpmn:userTask id="review"><bpmn:extensionElements><uipath:activity>'
        f'<uipath:type value="Actions.HITL" version="{version}" />'
        f"<uipath:context>{inputs}</uipath:context>{output}"
        "</uipath:activity></bpmn:extensionElements></bpmn:userTask>"
        "</bpmn:process></bpmn:definitions>"
    )


def test_accepts_task_bound_to_the_named_app() -> None:
    check(_process(), "InvoiceApproval", "Finance")


@pytest.mark.parametrize(
    ("root", "message"),
    [
        (_process('<uipath:input name="hitlType" value="quick" />'), "inline form"),
        (_process('<uipath:input name="appId" value="InvoiceApproval" />', version="v1"), "only at v2"),
        (_process('<uipath:input name="name" value="InvoiceApproval" />'), "not a reference"),
        (_process(folder="Sandbox"), "Sandbox"),
        (_process(output=""), "completer"),
        (_process(output=COMPLETER.replace("EmailAddress", "DisplayName")), "completer"),
    ],
    ids=["inline-form", "v1-app-id", "literal-name", "other-folder", "no-completer", "display-name"],
)
def test_rejects(root: ET.Element, message: str) -> None:
    with pytest.raises(SystemExit, match=message):
        check(root, "InvoiceApproval", "Finance")
