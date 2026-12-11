"""`scaffold_movie_report_bpmn.splice_query_task` on both `uip maestro bpmn init` shapes."""
import os
import sys
import xml.etree.ElementTree as ET

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from scaffold_movie_report_bpmn import splice_query_task  # noqa: E402

BPMN = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
CONN_ID = "6f1c2d3e-4b5a-4c7d-8e9f-0a1b2c3d4e5f"
FOLDER_KEY = "d2b7e4a1-9c3f-4e8b-a6d5-1f0e2c3b4a59"

# uip 1.208: start event wired to an implicit end event.
INIT_START_TO_END = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:uipath="http://uipath.org/schema/bpmn" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:di="http://www.omg.org/spec/DD/20100524/DI" exporter="UiPath Maestro (https://uipath.com)" exporterVersion="1.208.0-preview.431">
  <bpmn:process id="Process_1" name="Maestro Process">
    <bpmn:extensionElements>
      <uipath:variables version="v1" />
      <uipath:bindings version="v1" />
      <uipath:migrationVersion version="21" />
      <uipath:intsvcActivityConfig version="v2" />
    </bpmn:extensionElements>
    <bpmn:startEvent id="Event_start" name="core.trigger.manual">
      <bpmn:extensionElements>
        <uipath:entryPointId value="29c91b3e-46d4-42a6-9677-4193b9ebff53" />
      </bpmn:extensionElements>
      <bpmn:outgoing>_Implicit_EndEvent_Flow</bpmn:outgoing>
    </bpmn:startEvent>
    <bpmn:endEvent id="_Implicit_EndEvent">
      <bpmn:incoming>_Implicit_EndEvent_Flow</bpmn:incoming>
    </bpmn:endEvent>
    <bpmn:sequenceFlow id="_Implicit_EndEvent_Flow" sourceRef="Event_start" targetRef="_Implicit_EndEvent" />
  </bpmn:process>
  <bpmndi:BPMNDiagram id="Diagram_1">
    <bpmndi:BPMNPlane id="Plane_1" bpmnElement="Process_1">
      <bpmndi:BPMNShape id="S_Event_start" bpmnElement="Event_start">
        <dc:Bounds x="256" y="144" width="96" height="96" />
        <bpmndi:BPMNLabel>
          <dc:Bounds x="256" y="245" width="96" height="14" />
        </bpmndi:BPMNLabel>
      </bpmndi:BPMNShape>
      <bpmndi:BPMNShape id="S__Implicit_EndEvent" bpmnElement="_Implicit_EndEvent">
        <dc:Bounds x="512" y="144" width="96" height="96" />
      </bpmndi:BPMNShape>
      <bpmndi:BPMNEdge id="E__Implicit_EndEvent_Flow" bpmnElement="_Implicit_EndEvent_Flow">
        <di:waypoint x="352" y="192" />
        <di:waypoint x="512" y="192" />
      </bpmndi:BPMNEdge>
    </bpmndi:BPMNPlane>
  </bpmndi:BPMNDiagram>
</bpmn:definitions>
"""

# uip 1.209+ (cli #6782): start event alone.
INIT_START_ONLY = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:uipath="http://uipath.org/schema/bpmn" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:di="http://www.omg.org/spec/DD/20100524/DI" exporter="UiPath Maestro (https://uipath.com)" exporterVersion="1.209.0-dev.10444">
  <bpmn:process id="Process_1" name="P">
    <bpmn:extensionElements>
      <uipath:variables version="v1" />
      <uipath:bindings version="v1" />
      <uipath:migrationVersion version="21" />
      <uipath:intsvcActivityConfig version="v2" />
    </bpmn:extensionElements>
    <bpmn:startEvent id="Event_start" name="Start event">
      <bpmn:extensionElements>
        <uipath:entryPointId value="2ad3721d-a4e6-4611-a71f-3bac0ef18357" />
      </bpmn:extensionElements>
    </bpmn:startEvent>
  </bpmn:process>
  <bpmndi:BPMNDiagram id="Diagram_1">
    <bpmndi:BPMNPlane id="Plane_1" bpmnElement="Process_1">
      <bpmndi:BPMNShape id="S_Event_start" bpmnElement="Event_start">
        <dc:Bounds x="260" y="200" width="36" height="36" />
        <bpmndi:BPMNLabel>
          <dc:Bounds x="250" y="240" width="56" height="14" />
        </bpmndi:BPMNLabel>
      </bpmndi:BPMNShape>
    </bpmndi:BPMNPlane>
  </bpmndi:BPMNDiagram>
</bpmn:definitions>
"""


def _process(text):
    return ET.fromstring(text.encode()).find(f"{BPMN}process")


def _flows(process):
    return sorted(
        (f.get("id"), f.get("sourceRef"), f.get("targetRef"))
        for f in process.findall(f"{BPMN}sequenceFlow")
    )


@pytest.mark.parametrize("init_xml", [INIT_START_TO_END, INIT_START_ONLY], ids=["start-to-end", "start-only"])
def test_splices_query_between_start_and_end(init_xml):
    process = _process(splice_query_task(init_xml, CONN_ID, FOLDER_KEY))

    (start,) = process.findall(f"{BPMN}startEvent")
    (task,) = process.findall(f"{BPMN}sendTask")
    (end,) = process.findall(f"{BPMN}endEvent")
    flows = {flow_id: (source, target) for flow_id, source, target in _flows(process)}
    into_task = [f for f, (s, t) in flows.items() if (s, t) == (start.get("id"), task.get("id"))]
    out_of_task = [f for f, (s, t) in flows.items() if (s, t) == (task.get("id"), end.get("id"))]

    assert len(flows) == 2 and len(into_task) == 1 and len(out_of_task) == 1
    assert [o.text for o in start.findall(f"{BPMN}outgoing")] == into_task
    assert [i.text for i in task.findall(f"{BPMN}incoming")] == into_task
    assert [o.text for o in task.findall(f"{BPMN}outgoing")] == out_of_task
    assert [i.text for i in end.findall(f"{BPMN}incoming")] == out_of_task


def test_both_init_shapes_give_the_same_process():
    def shape(init_xml):
        process = _process(splice_query_task(init_xml, CONN_ID, FOLDER_KEY))
        return [(child.tag, child.get("id")) for child in process], _flows(process)

    assert shape(INIT_START_TO_END) == shape(INIT_START_ONLY)


def test_refuses_init_without_start_event():
    with pytest.raises(SystemExit):
        splice_query_task(INIT_START_ONLY.replace('id="Event_start"', 'id="Event_other"'), CONN_ID, FOLDER_KEY)
