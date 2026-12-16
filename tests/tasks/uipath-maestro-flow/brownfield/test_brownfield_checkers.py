"""The brownfield graders pass the right edits and fail the round-trip losses they exist for."""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixture" / "BillingDisputeResolution" / "BillingDisputeResolution"
FLOW = f"{FIXTURE.name}.flow"
ANALYST = "07b8b6ea-ce49-4d28-9370-7b8bee866def"
WRITER = "e6360c37-75b3-4315-b63e-afe9815dd65c"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


preserved = _load("check_brownfield_preserved", HERE.parent / "_shared" / "check_brownfield_preserved.py")
edit = _load("check_brownfield_edit", HERE / "check_brownfield_edit.py")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    target = tmp_path / FIXTURE.name
    shutil.copytree(FIXTURE, target)
    return target


def mutate(project: Path, change) -> None:
    path = project / FLOW
    flow = json.loads(path.read_text())
    change(flow)
    path.write_text(json.dumps(flow, indent=2))


def node(flow: dict, node_id: str) -> dict:
    return next(n for n in flow["nodes"] if n["id"] == node_id)


def graph(project: Path, *extra: str) -> int:
    return preserved.main(["--original", str(FIXTURE), "--project", str(project), *extra])


def layout(project: Path) -> int:
    return preserved.main(["--aspect", "layout", "--original", str(FIXTURE), "--project", str(project)])


def merged(project: Path) -> int:
    return preserved.main(["--aspect", "merged", "--original", str(FIXTURE), "--project", str(project)])


def intent(project: Path, which: str) -> int:
    return edit.main([which, "--original", str(FIXTURE), "--project", str(project)])


def insert_cap(flow: dict) -> None:
    cap = copy.deepcopy(node(flow, "logCreditAmount"))
    cap["id"] = "capCreditAmount"
    cap["inputs"]["script"] = "return { creditAmount: Math.min($vars.disputeAnalyst.output.creditAmount, 500) };"
    flow["nodes"].append(cap)
    flow["edges"] = [
        e for e in flow["edges"]
        if not (e["sourceNodeId"] == "logCreditAmount" and e["targetNodeId"] == "financialPosting")
    ]
    flow["edges"] += [
        {"id": "a", "sourceNodeId": "logCreditAmount", "sourcePort": "success", "targetNodeId": "capCreditAmount", "targetPort": "input"},
        {"id": "b", "sourceNodeId": "capCreditAmount", "sourcePort": "success", "targetNodeId": "financialPosting", "targetPort": "input"},
    ]
    flow["layout"]["nodes"]["capCreditAmount"] = {"position": {"x": 1632, "y": 96}, "size": {"width": 96, "height": 96}}


CAP_EDGE = "logCreditAmount:success>financialPosting:input"


def test_unedited_fixture_is_preserved(project: Path) -> None:
    assert graph(project) == 0
    assert layout(project) == 0
    assert merged(project) == 1
    for which in ("credit-cap", "switch-route", "writer-prompt"):
        assert intent(project, which) == 1


# What the compiler adds for a managed HTTP step that names no connection.
HTTP_BINDINGS = [
    {
        "id": "b-http-connection",
        "name": "uipath-uipath-http connection",
        "type": "string",
        "resource": "connection",
        "resourceKey": "",
        "default": "ImplicitConnection",
        "propertyAttribute": "ConnectionId",
    },
    {
        "id": "b-http-folder",
        "name": "FolderKey",
        "type": "string",
        "resource": "connection",
        "resourceKey": "",
        "propertyAttribute": "FolderKey",
    },
]
ALLOW_HTTP_BINDINGS = ("--added-binding", "uipath-uipath-http connection", "--added-binding", "FolderKey")


def add_bindings(*bindings: dict):
    return lambda flow: flow.setdefault("bindings", []).extend(copy.deepcopy(list(bindings)))


def test_added_binding_fails_unless_the_task_allows_it(project: Path, capsys) -> None:
    mutate(project, add_bindings(*HTTP_BINDINGS))

    assert graph(project) == 1
    out = capsys.readouterr().out
    assert "binding added: 'uipath-uipath-http connection'" in out and "binding added: 'FolderKey'" in out
    assert graph(project, *ALLOW_HTTP_BINDINGS) == 0


def test_allowing_one_binding_does_not_allow_another(project: Path, capsys) -> None:
    mutate(project, add_bindings(*HTTP_BINDINGS, {"id": "b-other", "name": "slackConnection", "resource": "connection"}))

    assert graph(project, *ALLOW_HTTP_BINDINGS) == 1
    assert capsys.readouterr().out.strip() == "FAIL: binding added: 'slackConnection'"
    assert graph(project, "--added-binding", "FolderKey") == 1


def test_allowed_binding_does_not_excuse_a_changed_original(project: Path, capsys) -> None:
    def change(flow: dict) -> None:
        original = next(b for b in flow["bindings"] if b["name"] == "FolderKey")
        original["resourceKey"] = "changed"

    mutate(project, change)

    assert graph(project, *ALLOW_HTTP_BINDINGS) == 1
    assert capsys.readouterr().out.strip() == "FAIL: binding removed or altered: 'FolderKey'"


def test_credit_cap_edit_passes_only_with_its_allowance(project: Path) -> None:
    mutate(project, insert_cap)
    assert intent(project, "credit-cap") == 0
    assert graph(project, "--removed-edge", CAP_EDGE) == 0
    assert graph(project) == 1
    assert layout(project) == 0


@pytest.mark.parametrize(
    "script",
    [
        pytest.param("return { creditAmount: Math.max($vars.disputeAnalyst.output.creditAmount, 500) };", id="max-not-min"),
        pytest.param("return { creditAmount: 500 };", id="constant"),
        pytest.param("return { creditAmount: Math.min($vars.disputeAnalyst.output.creditAmount, 5000) };", id="wrong-cap"),
        pytest.param("return Math.min($vars.disputeAnalyst.output.creditAmount, 500);", id="bare-number"),
    ],
)
def test_credit_cap_rejects_a_script_that_does_not_cap(project: Path, script: str) -> None:
    def wrong(flow: dict) -> None:
        insert_cap(flow)
        node(flow, "capCreditAmount")["inputs"]["script"] = script

    mutate(project, wrong)
    assert intent(project, "credit-cap") == 1


def test_credit_cap_accepts_the_logged_amount(project: Path) -> None:
    def from_log(flow: dict) -> None:
        insert_cap(flow)
        node(flow, "capCreditAmount")["inputs"]["script"] = (
            "const amount = $vars.logCreditAmount.output.creditAmount;\nreturn { creditAmount: amount > 500 ? 500 : amount };"
        )

    mutate(project, from_log)
    assert intent(project, "credit-cap") == 0


def add_route(flow: dict, expression: str = "$vars.disputeAnalyst.output.recommendedAction === 'request_more_info'") -> dict:
    node(flow, "routeByAction")["inputs"]["cases"].append({"id": "info", "label": "request_more_info", "expression": expression})
    end = copy.deepcopy(node(flow, "returnRejection"))
    end["id"] = "returnInfoRequest"
    end["outputs"]["resolutionEmailBody"] = {"source": "=js:'More information was requested.'"}
    flow["nodes"].append(end)
    flow["edges"].append(
        {"id": "c", "sourceNodeId": "routeByAction", "sourcePort": "case-info", "targetNodeId": "returnInfoRequest", "targetPort": "input"}
    )
    flow["layout"]["nodes"]["returnInfoRequest"] = {"position": {"x": 1536, "y": 320}, "size": {"width": 96, "height": 96}}
    return end


def test_switch_route_edit(project: Path) -> None:
    mutate(project, add_route)
    assert intent(project, "switch-route") == 0
    assert graph(project, "--changed-node", "routeByAction") == 0
    assert layout(project) == 0


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda f: add_route(f, "$vars.disputeAnalyst.output.recommendedAction !== 'request_more_info'"), id="negated-condition"),
        pytest.param(lambda f: add_route(f, "$vars.disputeAnalyst.output.recommendedAction.includes('re')"), id="matches-other-actions"),
        pytest.param(lambda f: add_route(f)["outputs"].update(creditAmount={"source": "=js:0"}), id="pass-through-output-differs"),
        pytest.param(lambda f: add_route(f)["outputs"].update(resolutionEmailBody={"source": "=js:$vars.resolutionWriter.output.body"}), id="body-reads-writer"),
    ],
)
def test_switch_route_rejects_wrong_routes(project: Path, change) -> None:
    mutate(project, change)
    assert intent(project, "switch-route") == 1


def envelope(output: dict) -> None:
    source = output["source"]
    if source.startswith("=js:"):
        output["source"] = {"type": "jsExpression", "expression": source[4:], "fieldType": "string"}
    else:
        output["source"] = {"type": "literal", "expression": source, "fieldType": "string"}


def compiled_route(flow: dict, body: str = "=js:'More information was requested.'") -> None:
    end = add_route(flow)
    end["outputs"]["resolutionEmailBody"]["source"] = body
    for output in end["outputs"].values():
        envelope(output)


@pytest.mark.parametrize("body", ["=js:'More information was requested.'", "More information was requested."], ids=["js", "literal"])
def test_switch_route_accepts_compiled_envelopes(project: Path, body: str) -> None:
    mutate(project, lambda f: compiled_route(f, body))
    assert intent(project, "switch-route") == 0


@pytest.mark.parametrize(
    "source",
    [
        pytest.param({"type": "jsExpression", "expression": "'invalid'", "fieldType": "string"}, id="differing-expression"),
        pytest.param({"type": "literal", "expression": "=js:$vars.disputeAnalyst.output.determination", "fieldType": "string"}, id="literal-js-text"),
    ],
)
def test_switch_route_rejects_a_differing_envelope(project: Path, source: dict) -> None:
    def differ(flow: dict) -> None:
        compiled_route(flow)
        node(flow, "returnInfoRequest")["outputs"]["determination"]["source"] = source

    mutate(project, differ)
    assert intent(project, "switch-route") == 1


def test_switch_route_rejects_a_renamed_original_case(project: Path) -> None:
    def rename(flow: dict) -> None:
        cases = node(flow, "routeByAction")["inputs"]["cases"]
        cases[0]["id"] = "case_1"
        cases.append({"id": "info", "expression": "x === 'request_more_info'"})

    mutate(project, rename)
    assert intent(project, "switch-route") == 1


def requote_cases(flow: dict) -> None:
    for case in node(flow, "routeByAction")["inputs"]["cases"]:
        case["expression"] = case["expression"].replace("'", '"')


def test_switch_route_accepts_requoted_original_cases(project: Path) -> None:
    mutate(project, lambda f: (add_route(f), requote_cases(f)))
    assert intent(project, "switch-route") == 0


def test_switch_route_rejects_a_renamed_switch(project: Path) -> None:
    mutate(project, lambda f: (add_route(f), node(f, "routeByAction")["display"].update(label="routeByAction")))
    assert intent(project, "switch-route") == 1


def renumber_edges(flow: dict) -> None:
    for i, edge in enumerate(flow["edges"]):
        edge["id"] = f"edge_{i}"


@pytest.mark.parametrize("edit", [insert_cap, add_route], ids=["credit-cap", "switch-route"])
def test_hand_edit_fails_the_merge_check(project: Path, edit) -> None:
    mutate(project, edit)
    assert merged(project) == 1


@pytest.mark.parametrize("edit", [insert_cap, add_route], ids=["credit-cap", "switch-route"])
def test_merged_edit_passes_the_merge_check(project: Path, edit) -> None:
    mutate(project, lambda f: (edit(f), renumber_edges(f)))
    assert merged(project) == 0


NEW_LINE = "- Say the credit appears on the next statement within 5 business days."


def edit_writer(project: Path, change) -> None:
    path = project / WRITER / "agent.json"
    agent = json.loads(path.read_text())
    change(agent, next(m for m in agent["messages"] if m["role"] == "system"))
    path.write_text(json.dumps(agent))


def add_line(_agent: dict, system: dict) -> None:
    system["content"] = system["content"].replace("\n\nYou have no tools.", f"\n{NEW_LINE}\n\nYou have no tools.")
    system["contentTokens"][0]["rawString"] = system["content"]


def test_writer_prompt_edit(project: Path) -> None:
    edit_writer(project, add_line)
    assert intent(project, "writer-prompt") == 0
    assert graph(project, "--changed-agent", WRITER) == 0
    assert graph(project) == 1
    assert layout(project) == 0


def _content_only(_agent: dict, system: dict) -> None:
    system["content"] = system["content"].replace("\n\nYou have no tools.", f"\n{NEW_LINE}\n\nYou have no tools.")


def _drop_bullet(agent: dict, system: dict) -> None:
    add_line(agent, system)
    system["content"] = system["content"].replace('- Sign off as "Billing Operations Team".\n', "")
    system["contentTokens"][0]["rawString"] = system["content"]


def _schema_changed(agent: dict, system: dict) -> None:
    add_line(agent, system)
    agent["outputSchema"] = {}


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(_content_only, id="content-tokens-stale"),
        pytest.param(_drop_bullet, id="existing-line-dropped"),
        pytest.param(_schema_changed, id="output-schema-changed"),
    ],
)
def test_writer_prompt_rejects_collateral_changes(project: Path, change) -> None:
    edit_writer(project, change)
    assert intent(project, "writer-prompt") == 1


def test_writer_task_keeps_the_flow_node(project: Path) -> None:
    edit_writer(project, add_line)
    mutate(project, lambda f: node(f, "resolutionWriter")["inputs"]["agentInputVariables"].pop())
    assert graph(project, "--changed-agent", WRITER) == 1


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda f: node(f, "sopIndex").update(type="uipath.agent.resource.context.index.x."), id="context-index-id-lost"),
        pytest.param(lambda f: f["bindings"].append({**f["bindings"][0], "id": "dup"}), id="binding-duplicated"),
        pytest.param(lambda f: f["edges"].pop(next(i for i, e in enumerate(f["edges"]) if e["sourcePort"] == "default")), id="edge-dropped"),
        pytest.param(lambda f: f["variables"]["globals"].pop(), id="flow-output-dropped"),
        pytest.param(lambda f: f["definitions"].pop(), id="definition-dropped"),
        pytest.param(lambda f: f["definitions"][-1].update(description="rewritten"), id="definition-body-changed"),
        pytest.param(lambda f: node(f, "approvalDecision")["inputs"].update(expression="true"), id="untouched-node-rewritten"),
    ],
)
def test_round_trip_losses_fail_the_graph_check(project: Path, change) -> None:
    mutate(project, change)
    assert graph(project) == 1


def test_analyst_sidecar_change_fails(project: Path) -> None:
    resource = next((project / ANALYST / "resources").glob("*/resource.json"))
    data = json.loads(resource.read_text())
    data["indexName"] = ""
    resource.write_text(json.dumps(data))
    assert graph(project) == 1


def test_relayout_fails_the_layout_check(project: Path) -> None:
    mutate(project, lambda f: f["layout"]["nodes"]["financialPosting"]["position"].update(x=1920))
    assert graph(project) == 0
    assert layout(project) == 1


def test_new_node_on_top_of_another_fails_the_layout_check(project: Path) -> None:
    def stacked(flow: dict) -> None:
        insert_cap(flow)
        flow["layout"]["nodes"]["capCreditAmount"]["position"] = {"x": 1728, "y": -40}

    mutate(project, stacked)
    assert layout(project) == 1


DOWNSTREAM_OF_CAP = ("financialPosting", "resolutionWriter", "returnResolution")


def shift(flow: dict, node_ids, dx: int = 0, dy: int = 0) -> None:
    for node_id in node_ids:
        position = flow["layout"]["nodes"][node_id]["position"]
        position.update(x=position["x"] + dx, y=position["y"] + dy)


def make_room(flow: dict) -> None:
    insert_cap(flow)
    flow["layout"]["nodes"]["capCreditAmount"]["position"] = {"x": 1728, "y": -32}
    shift(flow, DOWNSTREAM_OF_CAP, dx=192)


def test_merge_making_room_passes_the_layout_check(project: Path) -> None:
    mutate(project, make_room)
    assert layout(project) == 0


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda f: shift(f, ["logCreditAmount"], dx=192), id="upstream-moved"),
        pytest.param(lambda f: shift(f, ["returnRejection"], dx=192), id="unrelated-moved"),
        pytest.param(lambda f: shift(f, ["returnResolution"], dx=-400), id="moved-left"),
        pytest.param(lambda f: shift(f, ["returnResolution"], dy=-200), id="moved-up"),
        pytest.param(lambda f: shift(f, ["financialPosting"], dx=96), id="gap-closed"),
        pytest.param(lambda f: shift(f, ["returnResolution"], dx=-150), id="lands-on-another"),
        pytest.param(lambda f: f["layout"]["nodes"]["financialPosting"].update(collapsed=True), id="entry-rewritten"),
    ],
)
def test_layout_check_rejects_moves_merge_does_not_make(project: Path, change) -> None:
    def moved(flow: dict) -> None:
        make_room(flow)
        change(flow)

    mutate(project, moved)
    assert layout(project) == 1


def container_flow(children: dict[str, dict], loop_size: dict, after_x: int = 800) -> dict:
    layout_nodes = {
        "start": {"position": {"x": 0, "y": 0}, "size": {"width": 96, "height": 96}},
        "loop": {"position": {"x": 192, "y": -112}, "size": loop_size},
        "after": {"position": {"x": after_x, "y": 0}, "size": {"width": 96, "height": 96}},
        "below": {"position": {"x": 256, "y": 300}, "size": {"width": 96, "height": 96}},
    }
    nodes = [{"id": i} for i in layout_nodes] + [{"id": i, "parentId": "loop"} for i in children]
    chain = ["loop", *children]
    edges = [{"sourceNodeId": "start", "targetNodeId": "loop"}, {"sourceNodeId": "loop", "targetNodeId": "after"}]
    edges += [{"sourceNodeId": a, "targetNodeId": b} for a, b in zip(chain, chain[1:])]
    return {"nodes": nodes, "edges": edges, "layout": {"nodes": {**layout_nodes, **children}}}


def at(x: int, y: int = 112) -> dict:
    return {"position": {"x": x, "y": y}, "size": {"width": 96, "height": 96}}


ORIGINAL_BODY = {"classify": at(144), "record": at(336)}
GROWN_BODY = {"classify": at(144), "dedupe": at(336), "record": at(528)}


def layout_of(tmp_path: Path, original: dict, final: dict, *extra: str) -> int:
    for name, flow in (("Original", original), ("Final", final)):
        (tmp_path / name).mkdir()
        (tmp_path / name / f"{name}.flow").write_text(json.dumps(flow))
    return preserved.main(["--aspect", "layout", "--original", str(tmp_path / "Original"), "--project", str(tmp_path / "Final"), *extra])


def test_container_growing_for_an_added_child_passes(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 560, "height": 320})
    final = container_flow(GROWN_BODY, {"width": 768, "height": 320}, after_x=1008)
    final["layout"]["nodes"]["below"]["position"]["y"] = 300
    assert layout_of(tmp_path, original, final) == 0


def test_sibling_under_a_grown_container_may_move_down(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 560, "height": 320})
    final = container_flow({"classify": at(144), "dedupe": at(336, 304), "record": at(336)}, {"width": 560, "height": 496})
    final["layout"]["nodes"]["below"]["position"]["y"] = 476
    assert layout_of(tmp_path, original, final) == 0


def test_container_resizing_without_a_changed_child_fails(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 560, "height": 320})
    final = container_flow(ORIGINAL_BODY, {"width": 768, "height": 320})
    assert layout_of(tmp_path, original, final) == 1


def test_container_shrinking_fails(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 560, "height": 320})
    final = container_flow({**ORIGINAL_BODY, "dedupe": at(144, 224)}, {"width": 480, "height": 320})
    assert layout_of(tmp_path, original, final) == 1


def test_grown_container_downstream_of_an_added_node_may_move(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 560, "height": 320})
    final = container_flow(GROWN_BODY, {"width": 768, "height": 320}, after_x=1200)
    final["nodes"].append({"id": "enrich"})
    final["edges"] = [e for e in final["edges"] if e["sourceNodeId"] != "start"]
    final["edges"] += [{"sourceNodeId": "start", "targetNodeId": "enrich"}, {"sourceNodeId": "enrich", "targetNodeId": "loop"}]
    final["layout"]["nodes"]["enrich"] = at(192, 0)
    final["layout"]["nodes"]["loop"]["position"]["x"] = 384
    assert layout_of(tmp_path, original, final) == 0


def test_added_child_outside_its_container_fails(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 560, "height": 320})
    final = container_flow({**ORIGINAL_BODY, "dedupe": at(528)}, {"width": 560, "height": 320})
    assert layout_of(tmp_path, original, final) == 1


def test_added_node_left_of_its_successor_fails(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 768, "height": 320})
    final = container_flow({"classify": at(144), "dedupe": at(528), "record": at(336)}, {"width": 768, "height": 320})
    assert layout_of(tmp_path, original, final) == 1


def test_moved_node_landing_on_another_fails(tmp_path: Path) -> None:
    original = container_flow({**ORIGINAL_BODY, "aside": at(528, 224)}, {"width": 768, "height": 320})
    final = container_flow({**GROWN_BODY, "record": at(528, 200), "aside": at(528, 224)}, {"width": 768, "height": 320})
    for flow in (original, final):
        flow["edges"] = [e for e in flow["edges"] if "aside" not in (e["sourceNodeId"], e["targetNodeId"])]
    assert layout_of(tmp_path, original, final) == 1


def retry_flow(fetch_x: int = 192, done_x: int = 384, retry: bool = False) -> dict:
    layout_nodes = {"start": at(0, 0), "fetch": at(fetch_x, 0), "done": at(done_x, 0)}
    edges = [{"sourceNodeId": "start", "targetNodeId": "fetch"}]
    if retry:
        layout_nodes["retry"] = at(384, 0)
        edges += [
            {"sourceNodeId": "fetch", "targetNodeId": "retry"},
            {"sourceNodeId": "retry", "targetNodeId": "fetch"},
            {"sourceNodeId": "retry", "targetNodeId": "done"},
        ]
    else:
        edges.append({"sourceNodeId": "fetch", "targetNodeId": "done"})
    return {"nodes": [{"id": i} for i in layout_nodes], "edges": edges, "layout": {"nodes": layout_nodes}}


def test_added_retry_edge_back_to_an_earlier_node_passes(tmp_path: Path) -> None:
    assert layout_of(tmp_path, retry_flow(), retry_flow(done_x=576, retry=True)) == 0


def test_retry_edge_does_not_let_its_target_move(tmp_path: Path) -> None:
    assert layout_of(tmp_path, retry_flow(), retry_flow(fetch_x=240, done_x=576, retry=True)) == 1


def test_malformed_edge_fails_instead_of_crashing(tmp_path: Path) -> None:
    final = retry_flow()
    final["edges"].append({"id": "broken", "sourceNodeId": "fetch"})
    assert layout_of(tmp_path, retry_flow(), final) == 1


def place_cap(flow: dict, x: int, y: int) -> None:
    flow["layout"]["nodes"]["capCreditAmount"]["position"] = {"x": x, "y": y}


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda f: f["layout"]["nodes"]["returnResolution"]["position"].update(x=5000), id="shift-beyond-room"),
        pytest.param(lambda f: shift(f, ["resolutionWriter", "returnResolution"], dy=3000), id="drop-with-no-growth"),
        pytest.param(lambda f: place_cap(f, 1400, 150), id="added-left-of-predecessor"),
        pytest.param(lambda f: place_cap(f, 1728, 900), id="added-rows-below-predecessor"),
    ],
)
def test_layout_check_caps_room_to_what_merge_needs(project: Path, change) -> None:
    def moved(flow: dict) -> None:
        make_room(flow)
        change(flow)

    mutate(project, moved)
    assert layout(project) == 1


def test_invented_edge_gives_no_room(project: Path) -> None:
    def invented(flow: dict) -> None:
        make_room(flow)
        invented_edge = {"id": "x", "sourceNodeId": "capCreditAmount", "sourcePort": "success"}
        flow["edges"].append({**invented_edge, "targetNodeId": "returnManagerRejection", "targetPort": "input"})
        shift(flow, ["returnManagerRejection"], dx=192)

    mutate(project, invented)
    assert layout(project) == 1


def row_flow(positions: dict[str, tuple[int, int]], edges: list[tuple[str, str]], sticky: tuple[str, ...] = ()) -> dict:
    nodes = [{"id": i, **({"type": "stickyNote"} if i in sticky else {})} for i in positions]
    layout_nodes = {i: at(x, y) for i, (x, y) in positions.items()}
    return {"nodes": nodes, "edges": [{"sourceNodeId": u, "targetNodeId": v} for u, v in edges], "layout": {"nodes": layout_nodes}}


def test_insert_on_an_existing_retry_edge_makes_room_past_it(tmp_path: Path) -> None:
    cycle = [("a", "b"), ("b", "c"), ("c", "d")]
    original = row_flow({"a": (0, 0), "b": (192, 0), "c": (384, 0), "d": (576, 0)}, [*cycle, ("c", "a")])
    final = row_flow({"a": (0, 0), "b": (192, 0), "c": (384, 0), "n": (576, 0), "d": (768, 0)}, [*cycle, ("c", "n"), ("n", "a")])
    assert layout_of(tmp_path, original, final) == 0


def test_sticky_notes_are_left_out_of_order_and_overlap(project: Path) -> None:
    sticky = {"id": "note", "type": "stickyNote"}

    def with_note(flow: dict) -> None:
        flow["nodes"].append(dict(sticky))
        flow["layout"]["nodes"]["note"] = {"position": {"x": 1740, "y": -20}, "size": {"width": 96, "height": 96}}

    mutate(project, lambda f: (with_note(f), make_room(f)))
    original = project.parent / "original" / FIXTURE.name
    shutil.copytree(FIXTURE, original)
    mutate(original, with_note)
    assert preserved.main(["--aspect", "layout", "--original", str(original), "--project", str(project)]) == 0


def test_sibling_within_merge_padding_of_a_grown_container_may_move(tmp_path: Path) -> None:
    original = container_flow(ORIGINAL_BODY, {"width": 560, "height": 320})
    original["layout"]["nodes"]["below"]["position"]["y"] = 400
    final = container_flow({"classify": at(144), "dedupe": at(336, 304), "record": at(336)}, {"width": 560, "height": 496})
    final["layout"]["nodes"]["below"]["position"]["y"] = 576
    assert layout_of(tmp_path, original, final) == 0


def test_two_inserted_steps_make_room_for_both(tmp_path: Path) -> None:
    original = row_flow({"a": (0, 0), "b": (192, 0)}, [("a", "b")])
    final = row_flow({"a": (0, 0), "n1": (192, 0), "n2": (384, 0), "b": (576, 0)}, [("a", "n1"), ("n1", "n2"), ("n2", "b")])
    assert layout_of(tmp_path, original, final) == 0


FORK = {"a": (0, 0), "b": (192, 0), "d": (384, 0), "c": (192, 160), "e": (192, 400), "f": (420, 110)}
FORK_EDGES = [("a", "b"), ("b", "d"), ("a", "c")]


def fork_insert(**moves: tuple[int, int]) -> dict:
    positions = {**FORK, "n": (192, 0), "b": (384, 0), "d": (576, 0), "c": (384, 160), "f": (612, 110), **moves}
    return row_flow(positions, [("a", "b"), ("b", "d"), ("a", "n"), ("n", "c")])


def test_fork_insert_pushes_the_node_it_lands_on_and_its_downstream(tmp_path: Path) -> None:
    assert layout_of(tmp_path, row_flow(FORK, FORK_EDGES), fork_insert()) == 0


@pytest.mark.parametrize(
    "moves",
    [
        pytest.param({"e": (384, 400)}, id="node-nothing-landed-on"),
        pytest.param({"a": (48, 0)}, id="node-left-of-the-insertion"),
    ],
)
def test_fork_insert_moves_nothing_it_did_not_push(tmp_path: Path, moves) -> None:
    assert layout_of(tmp_path, row_flow(FORK, FORK_EDGES), fork_insert(**moves)) == 1


def test_replacing_a_removable_node_makes_room_past_it(tmp_path: Path) -> None:
    original = row_flow({"a": (0, 0), "h": (192, 0), "b": (520, 0)}, [("a", "h"), ("h", "b")])
    final = row_flow({"a": (0, 0), "n": (192, 0), "m": (384, 0), "b": (576, 0)}, [("a", "n"), ("n", "m"), ("m", "b")])
    assert layout_of(tmp_path, original, final, "--removable-node", "h") == 0


@pytest.mark.parametrize(
    "z, expected",
    [pytest.param((952, 200), 0, id="pushed"), pytest.param((1060, 330), 1, id="unplaced-node-pushes-nothing")],
)
def test_growth_pushes_an_author_node_and_what_it_lands_on(tmp_path: Path, z: tuple[int, int], expected: int) -> None:
    original = row_flow({"start": (0, 0), "after": (800, 0), "w": (1000, 220)}, [("start", "loop"), ("loop", "after")])
    original["nodes"] += [{"id": "loop"}, {"id": "classify", "parentId": "loop"}, {"id": "record", "parentId": "loop"}]
    original["layout"]["nodes"].update(
        loop={"position": {"x": 192, "y": -112}, "size": {"width": 560, "height": 320}}, classify=at(144), record=at(336)
    )
    original["edges"] += [{"sourceNodeId": "loop", "targetNodeId": "classify"}, {"sourceNodeId": "classify", "targetNodeId": "record"}]
    final = copy.deepcopy(original)
    final["nodes"] += [{"id": "z"}, {"id": "dedupe", "parentId": "loop"}]
    final["edges"] = [e for e in final["edges"] if e["sourceNodeId"] != "classify"]
    final["edges"] += [{"sourceNodeId": "classify", "targetNodeId": "dedupe"}, {"sourceNodeId": "dedupe", "targetNodeId": "record"}]
    final["layout"]["nodes"].update(
        loop={"position": {"x": 192, "y": -112}, "size": {"width": 752, "height": 320}},
        record=at(528), dedupe=at(336), after=at(992, 0), w=at(1192, 220), z=at(*z),
    )
    assert layout_of(tmp_path, original, final) == expected


def nested_flow(layout: dict[str, tuple[int, ...]], inserted: bool) -> dict:
    nodes = [{"id": "s"}, {"id": "B"}, {"id": "A", "parentId": "B"}, {"id": "a1", "parentId": "A"}, {"id": "t"}]
    edges = [("s", "B"), ("B", "t")]
    if inserted:
        nodes.append({"id": "n1", "parentId": "A"})
        edges.append(("a1", "n1"))
    boxes = {i: {"position": {"x": v[0], "y": v[1]}, "size": dict(zip(("width", "height"), v[2:] or (96, 96)))} for i, v in layout.items()}
    return {"nodes": nodes, "edges": [{"sourceNodeId": u, "targetNodeId": v} for u, v in edges], "layout": {"nodes": boxes}}


NESTED = {"s": (0, 0), "B": (192, 0, 560, 320), "A": (24, 24, 300, 200), "a1": (24, 24), "t": (900, 0)}
# placeAddedNodes' own output on UiPath/builder-sdk#1501 da19d881.
NESTED_MERGED = {**NESTED, "B": (192, 0, 624, 320), "A": (24, 24, 456, 200), "t": (964, 0), "n1": (216, 24)}


@pytest.mark.parametrize(
    "change, expected",
    [
        pytest.param({}, 0, id="as-merged"),
        pytest.param({"t": (1900, 0)}, 1, id="sibling-pushed-past-growth"),
        pytest.param({"B": (192, 0, 5000, 320)}, 1, id="outer-grows-past-its-body"),
        pytest.param({"A": (24, 24, 2000, 200)}, 1, id="inner-grows-past-its-body"),
        pytest.param({"B": (192, 0, 624, 2000)}, 1, id="grows-taller-than-its-body"),
        pytest.param({"n1": (1000, 24)}, 1, id="added-outside-its-container"),
    ],
)
def test_nested_growth_stays_within_what_the_body_needs(tmp_path: Path, change: dict, expected: int) -> None:
    final = nested_flow({**NESTED_MERGED, **change}, inserted=True)
    assert layout_of(tmp_path, nested_flow(NESTED, inserted=False), final) == expected


def test_container_shrinking_around_an_added_child_fails(tmp_path: Path) -> None:
    final = container_flow({"classify": at(144), "dedupe": at(240, 216), "record": at(336)}, {"width": 480, "height": 320})
    assert layout_of(tmp_path, container_flow(ORIGINAL_BODY, {"width": 560, "height": 320}), final) == 1


def test_container_growing_within_its_body_without_a_changed_child_fails(tmp_path: Path) -> None:
    body = {"classify": at(144), "record": at(528)}
    original = container_flow(body, {"width": 560, "height": 320}, after_x=1008)
    assert layout_of(tmp_path, original, container_flow(body, {"width": 700, "height": 320}, after_x=1008)) == 1


def test_two_pushed_nodes_swapping_order_in_a_row_fails(tmp_path: Path) -> None:
    original = row_flow({"a": (0, 0), "p": (300, 0), "q": (420, 80)}, [])
    final = row_flow({"a": (0, 0), "n1": (192, 0), "n2": (384, 0), "p": (700, 0), "q": (500, 80)}, [("a", "n1"), ("n1", "n2")])
    assert layout_of(tmp_path, original, final) == 1


AGENT_INDEX = {"s": (768, -48), "agent": (960, -160), "index": (1008, 32), "next": (1344, -16)}


def agent_flow(positions: dict[str, tuple[int, int]], edges: list[tuple[str, str]]) -> dict:
    flow = row_flow(positions, edges)
    flow["layout"]["nodes"]["agent"]["size"]["width"] = 288
    return flow


@pytest.mark.parametrize(
    "index_x, expected",
    # 1536 is placeAddedNodes' own output on UiPath/builder-sdk#1501 c92ecfb3.
    [pytest.param(1536, 0, id="as-merged"), pytest.param(1736, 1, id="pushed-past-the-agent-and-the-slot")],
)
def test_insert_before_an_index_tucked_under_its_agent_clears_the_agent(tmp_path: Path, index_x: int, expected: int) -> None:
    original = agent_flow(AGENT_INDEX, [("s", "agent"), ("agent", "index"), ("agent", "next")])
    merged = {**AGENT_INDEX, "n": (1344, 32), "index": (index_x, 32), "next": (1872, -16)}
    final = agent_flow(merged, [("s", "agent"), ("agent", "n"), ("n", "index"), ("agent", "next")])
    assert layout_of(tmp_path, original, final) == expected


# placeAddedNodes' own merge output on UiPath/builder-sdk#1501 2501a23c, 75a5a57c and 8a0fedc2, one case per room or row allowance it needs.
MERGE_LAYOUTS = json.loads((HERE / "merge_layouts.json").read_text())


@pytest.mark.parametrize("name", sorted(MERGE_LAYOUTS))
def test_merge_output_passes_the_layout_check(name: str) -> None:
    case = MERGE_LAYOUTS[name]
    assert preserved.check_layout(case["original"], case["final"]) == []


RETRY_ROW = {"a": (0, 0), "b": (192, 0), "c": (384, 0), "d": (576, 0), "e": (768, 0)}
RETRY_ROW_EDGES = [("a", "b"), ("b", "c"), ("c", "d"), ("d", "e"), ("e", "a")]


@pytest.mark.parametrize(
    "dx, expected", [pytest.param(192, 0, id="insert-makes-one-slot"), pytest.param(500, 1, id="retry-split-gives-no-room")]
)
def test_insert_on_a_retry_edge_gives_no_room_to_the_row(tmp_path: Path, dx: int, expected: int) -> None:
    moved = {"n": (384, 0), "c": (576 + dx - 192, 0), "d": (768 + dx - 192, 0), "e": (960 + dx - 192, 0), "m": (1152 + dx - 192, 0)}
    edges = [("a", "b"), ("b", "n"), ("n", "c"), ("c", "d"), ("d", "e"), ("e", "m"), ("m", "a")]
    assert layout_of(tmp_path, row_flow(RETRY_ROW, RETRY_ROW_EDGES), row_flow({**RETRY_ROW, **moved}, edges)) == expected


@pytest.mark.parametrize("child", [pytest.param({}, id="no-layout-entry"), pytest.param({"type": "stickyNote"}, id="sticky-note")])
def test_container_growing_around_nothing_on_the_canvas_fails(child: dict) -> None:
    loop = {"id": "c", "type": "core.logic.loop"}
    box_c = {"position": {"x": 0, "y": 0}, "size": {"width": 560, "height": 320}}
    original = {"nodes": [loop], "edges": [], "layout": {"nodes": {"c": box_c}}}
    final = copy.deepcopy(original)
    final["nodes"].append({"id": "k", "parentId": "c", **child})
    final["edges"].append({"sourceNodeId": "c", "targetNodeId": "k"})
    final["layout"]["nodes"]["c"]["size"]["width"] = 700
    if child:
        final["layout"]["nodes"]["k"] = at(144, 96)
    assert preserved.check_layout(original, final) != []


def test_added_node_right_of_its_successor_on_another_row_fails(tmp_path: Path) -> None:
    original = row_flow({"a": (0, 0), "b": (384, 0)}, [("a", "b")])
    final = row_flow({"a": (0, 0), "n": (600, 200), "b": (384, 0)}, [("a", "n"), ("n", "b")])
    assert layout_of(tmp_path, original, final) == 1


@pytest.mark.parametrize("r_x, expected", [pytest.param(672, 0, id="pushed-clear-of-the-added-node"), pytest.param(1200, 1, id="pushed-further")])
def test_added_node_pushes_the_original_node_it_points_to(tmp_path: Path, r_x: int, expected: int) -> None:
    original = row_flow({"a": (0, 0), "r": (384, 160)}, [("a", "r")])
    final = row_flow({"a": (0, 0), "n": (480, -16), "r": (r_x, 160)}, [("a", "r"), ("a", "n"), ("n", "r")])
    assert layout_of(tmp_path, original, final) == expected


def test_original_node_moved_by_an_edge_from_a_kept_node_fails(tmp_path: Path) -> None:
    original = row_flow({"a": (0, 0), "b": (192, 0), "r": (384, 160)}, [("a", "b")])
    final = row_flow({"a": (0, 0), "b": (192, 0), "r": (576, 160)}, [("a", "b"), ("b", "r")])
    assert layout_of(tmp_path, original, final) == 1


def test_node_left_of_the_insertion_gets_no_room_from_it(tmp_path: Path) -> None:
    original = row_flow({"a": (0, 0), "p": (500, 0), "o": (200, 100)}, [("a", "p")])
    final = row_flow({"a": (0, 0), "p": (500, 0), "n": (692, 0), "o": (900, 100)}, [("a", "p"), ("p", "n")])
    assert layout_of(tmp_path, original, final) == 1


@pytest.mark.parametrize("x", [pytest.param(900, id="past-the-row"), pytest.param(480, id="between-its-successors")])
def test_original_retry_edge_gives_an_insert_no_pass_to_point_left(tmp_path: Path, x: int) -> None:
    row = {"s": (0, 0), "a": (192, 0), "b": (384, 0), "c": (576, 0), "z": (768, 0)}
    retry_loop = [("s", "a"), ("b", "c"), ("c", "z"), ("c", "a")]
    original = row_flow(row, [("a", "b"), *retry_loop])
    final = row_flow({**row, "X": (x, 0)}, [("a", "X"), ("X", "b"), *retry_loop])
    assert layout_of(tmp_path, original, final) == 1


@pytest.mark.parametrize("n", [pytest.param((0, 160), id="below-its-predecessor"), pytest.param((-400, 0), id="left-of-the-row")])
def test_insert_on_a_retry_loop_left_of_its_predecessor_fails(tmp_path: Path, n: tuple[int, int]) -> None:
    row = {"s": (0, 0), "a": (192, 0), "b": (384, 0), "c": (576, 0)}
    retry_loop = [("s", "a"), ("b", "c"), ("c", "a")]
    original = row_flow(row, [("a", "b"), *retry_loop])
    final = row_flow({**row, "n": n}, [("a", "n"), ("n", "b"), *retry_loop])
    assert layout_of(tmp_path, original, final) == 1


@pytest.mark.parametrize("note_x, expected", [pytest.param(1282, 0, id="with-its-node"), pytest.param(1482, 1, id="past-its-node")])
def test_sticky_note_moves_only_with_the_node_it_covers(tmp_path: Path, note_x: int, expected: int) -> None:
    def flow(body: dict, loop_width: int, z_x: int, note_x: int) -> dict:
        built = container_flow(body, {"width": loop_width, "height": 320})
        kept = [n for n in built["nodes"] if n["id"] not in ("after", "below")]
        built["nodes"] = kept + [{"id": "z"}, {"id": "note", "type": "stickyNote"}]
        built["edges"] = [e for e in built["edges"] if e["targetNodeId"] != "after"] + [{"sourceNodeId": "loop", "targetNodeId": "z"}]
        layout = built["layout"]["nodes"]
        del layout["after"], layout["below"]
        layout["z"] = at(z_x, 0)
        layout["note"] = {"position": {"x": note_x, "y": -20}, "size": {"width": 120, "height": 130}}
        return built

    original = flow(ORIGINAL_BODY, 560, 1100, 1090)
    # placeAddedNodes' own output on UiPath/builder-sdk#1501 8a0fedc2: the loop grows, z moves 192 and its note with it.
    final = flow({"classify": at(144), "dedupe": at(336), "record": at(528)}, 752, 1292, note_x)
    assert layout_of(tmp_path, original, final) == expected


SWAP_FIXTURE = HERE / "fixture_ticket_triage" / "TicketTriageSolution" / "TicketTriage"
NEW_CONNECTION = "c0ffee00-1111-4222-8333-944445555666"
NEW_FOLDER_KEY = "f01de200-aaaa-4bbb-8ccc-dddddddddddd"


def swap_detail(flow: dict) -> None:
    detail = node(flow, edit.SWAP_NODE)["inputs"]["detail"]
    detail["connectionId"] = detail["connectionResourceId"] = NEW_CONNECTION
    detail["connectionFolderKey"] = NEW_FOLDER_KEY


def swapped(flow: dict) -> None:
    swap_detail(flow)
    flow["bindings"] = [
        {"resource": "connection", "propertyAttribute": "ConnectionId", "resourceKey": NEW_CONNECTION, "default": NEW_CONNECTION},
        {"resource": "connection", "propertyAttribute": "FolderKey", "resourceKey": NEW_CONNECTION, "default": NEW_FOLDER_KEY},
    ]


@pytest.fixture
def swap_project(tmp_path: Path, monkeypatch) -> Path:
    target = tmp_path / SWAP_FIXTURE.name
    shutil.copytree(SWAP_FIXTURE, target)
    monkeypatch.setattr(edit, "folder_connections", lambda: {NEW_CONNECTION: NEW_FOLDER_KEY})
    return target


def swap_mutate(project: Path, change) -> None:
    path = project / f"{SWAP_FIXTURE.name}.flow"
    flow = json.loads(path.read_text())
    change(flow)
    path.write_text(json.dumps(flow, indent=2))


def swap_check(project: Path) -> int:
    return edit.main(["connection-swap", "--original", str(SWAP_FIXTURE), "--project", str(project)])


def test_swap_fixture_starts_without_bindings() -> None:
    flow = json.loads((SWAP_FIXTURE / f"{SWAP_FIXTURE.name}.flow").read_text())
    assert "bindings" not in flow


def test_connection_swap_passes_with_rows(swap_project: Path) -> None:
    swap_mutate(swap_project, swapped)
    assert swap_check(swap_project) == 0


@pytest.mark.parametrize(
    "change",
    [
        lambda flow: None,
        swap_detail,
        lambda flow: (swapped(flow), flow["bindings"][1].update(default=edit.OLD_FOLDER_KEY)),
    ],
    ids=["untouched", "detail-only-hand-edit", "stale-folder-row"],
)
def test_connection_swap_fails(swap_project: Path, change, capsys) -> None:
    swap_mutate(swap_project, change)
    assert swap_check(swap_project) == 1
    assert "FAIL:" in capsys.readouterr().out


TREE_ONLY_FIXTURE = HERE / "fixture_invoice_intake" / "InvoiceIntakeSolution" / "InvoiceIntake"
COMPILED_EXPRESSION = "parentFolderId == 'AAMkADInbox=' && (contains(subject,'Invoice'))"


@pytest.fixture
def tree_only_project(tmp_path: Path) -> Path:
    target = tmp_path / TREE_ONLY_FIXTURE.name
    shutil.copytree(TREE_ONLY_FIXTURE, target)
    return target


def trigger_check(project: Path) -> int:
    return edit.main(["trigger-filter", "--original", str(TREE_ONLY_FIXTURE), "--project", str(project)])


def set_expression(expression) -> object:
    def change(flow: dict) -> None:
        node(flow, edit.TRIGGER_NODE)["inputs"]["detail"]["filterExpression"] = expression

    return change


def test_tree_only_fixture_has_a_tree_and_no_expression() -> None:
    flow = json.loads((TREE_ONLY_FIXTURE / f"{TREE_ONLY_FIXTURE.name}.flow").read_text())
    detail = node(flow, edit.TRIGGER_NODE)["inputs"]["detail"]
    assert "Invoice" in detail["configuration"]
    assert not detail.get("filterExpression")


def test_trigger_filter_passes_with_the_compiled_expression(tree_only_project: Path) -> None:
    flow_path = tree_only_project / f"{TREE_ONLY_FIXTURE.name}.flow"
    flow = json.loads(flow_path.read_text())
    set_expression(COMPILED_EXPRESSION)(flow)
    flow_path.write_text(json.dumps(flow, indent=2))
    assert trigger_check(tree_only_project) == 0


@pytest.mark.parametrize(
    "expression",
    [
        None,
        "",
        "parentFolderId == 'AAMkADInbox='",
        "contains(subject,'Receipt') && parentFolderId == 'AAMkADInbox='",
        "contains(subject,'Invoice')",
        "parentFolderId == 'AAMkADInbox=' && !contains(subject,'Invoice')",
        "parentFolderId == 'AAMkADInbox=' && contains(subject,'Invoice') || true",
        "parentFolderId == 'AAMkADInbox=' && contains(subject,'Invoice') || parentFolderId == 'Other'",
        "parentFolderId == 'AAMkADInbox=' && contains(subject,'Invoices')",
        "parentFolderId == 'AAMkADOther=' && contains(subject,'Invoice')",
        "parentFolderId == 'AAMkADInbox=' && contains(subject,'Invoice') && hasAttachments == `true`",
    ],
    ids=[
        "untouched",
        "empty",
        "folder-only",
        "wrong-subject",
        "folder-lost",
        "negated-subject",
        "or-true",
        "or-folder",
        "wrong-subject-literal",
        "wrong-folder-literal",
        "extra-conjunct",
    ],
)
def test_trigger_filter_fails(tree_only_project: Path, expression, capsys) -> None:
    path = tree_only_project / f"{TREE_ONLY_FIXTURE.name}.flow"
    flow = json.loads(path.read_text())
    set_expression(expression)(flow)
    path.write_text(json.dumps(flow, indent=2))
    assert trigger_check(tree_only_project) == 1
    assert "FAIL:" in capsys.readouterr().out


def test_tree_only_fixture_edge_ids_do_not_collide_with_the_compiler(tree_only_project: Path) -> None:
    def merged_check(project: Path) -> int:
        return preserved.main(["--aspect", "merged", "--original", str(TREE_ONLY_FIXTURE), "--project", str(project)])

    assert merged_check(tree_only_project) == 1
    mutate_flow = tree_only_project / f"{TREE_ONLY_FIXTURE.name}.flow"
    flow = json.loads(mutate_flow.read_text())
    renumber_edges(flow)
    mutate_flow.write_text(json.dumps(flow, indent=2))
    assert merged_check(tree_only_project) == 0
