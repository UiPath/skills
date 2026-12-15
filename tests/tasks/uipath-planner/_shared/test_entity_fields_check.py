"""entity-fields-check.mjs: the `### Data Fabric entities` section of a project SDD names only the entities the created
entity set holds, with the fields the read-back holds. Its one table is the entities; the objects the project uses are
the `Objects used:` line above it. Before the set is created the section names no entity; once it is, the table holds
exactly the rows --print gives, so a name the build did not produce fails.

Run: pytest tests/tasks/uipath-planner/_shared/test_entity_fields_check.py -v
"""

import json
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "skills" / "uipath-planner" / "scripts" / "entity-fields-check.mjs"

SCHEMA = """Prefix(:=<https://acme.example/ontology/orders#>)
Ontology(<https://acme.example/ontology/orders>
  Declaration(Class(:Order))
  Declaration(DataProperty(:Order.number))
  Declaration(Class(:Customer))
  Declaration(Class(:Line))
  Declaration(Class(:Shipment))
  Declaration(Class(:Carrier))
)
"""
MANIFEST = {"entities": {
    "Order": {"kind": "native", "realizes": [{"class": "Order", "role": "owner", "key": "OrderNumber"}], "fields": {
        "OrderNumber": {"type": "STRING", "length": 20, "required": True, "unique": True, "property": "Order.number"},
        "Total": {"type": "DECIMAL", "precision": 2, "property": "Order.total"},
        "Status": {"type": "CHOICE_SET_SINGLE", "choiceSet": "OrderStatus", "property": "Order.status"},
        "Customer": {"type": "RELATIONSHIP", "target": "Customer"},
        "Note": {"type": "STRING", "length": 200, "property": "Order.note"}}},
    "Customer": {"kind": "federated", "realizes": [{"class": "Customer", "role": "owner"}],
                 "primary": {"connection": "Salesforce", "object": "Account", "fields": ["Name", "Region"]}},
    "Carrier": {"kind": "native", "realizes": [{"class": "Carrier", "role": "owner"}],
                "fields": {"Code": {"type": "STRING", "length": 10, "property": "Carrier.code"}}},
}}
# `Note` was approved and is not in the read-back; the CLI renamed the federated column `Region` to `Region1`.
RESULT = {
    "created": {"entity Order": {"id": "guid-order"}, "entity Customer": {"id": "guid-customer"}, "entity Carrier": {"id": "guid-carrier"}},
    "readBack": {
        "entity Order": {"columns": [{"name": "OrderNumber"}, {"name": "Total"}, {"name": "Status"}, {"name": "Customer"}]},
        "entity Customer": {"columns": [{"name": "Name", "externalField": "Name", "object": "Account"},
                                        {"name": "Region1", "externalField": "Region", "object": "Account"}]},
        "entity Carrier": {"columns": [{"name": "Code"}]}},
    "trace": [{"property": "Customer.name", "entity": "Customer", "field": "Name", "role": "owner", "object": "Account", "sourceField": "Name"}],
    "failed": None,
}
ORDER = "| Order | native | Order | OrderNumber: STRING(20) (required; unique) = Order.number, Total: DECIMAL(2) = Order.total, Status: CHOICE_SET_SINGLE OrderStatus = Order.status, Customer → Customer |"
CUSTOMER = "| Customer | federated (read-only) | Customer | Name ← Account.Name = Customer.name, Region1 ← Account.Region |"
PENDING = "Entities: written once the entity set is created."
HEADER = "| Entity | Kind | Objects | Fields |\n|---|---|---|---|"
FILLED = f"{HEADER}\n{ORDER}\n{CUSTOMER}"
OBJECTS = "Objects used: Order (reads, writes), Customer (reads)\n"
DATA_MODEL = ("### Data model\n\nOntology: model/schema.ofn\n\n| Object | Source of record | Written by | Read by | Existing |\n"
              "|---|---|---|---|---|\n| Order | UiPath | Intake | Billing | — |\n\nFields and links: see the model.\n\n")


def run(*args):
    done = subprocess.run(["node", str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8", check=False)
    return done.returncode, done.stdout


@pytest.fixture
def model(tmp_path):
    """A model folder with the approved manifest and no result: nothing is created yet."""
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "schema.ofn").write_text(SCHEMA, encoding="utf-8")
    (tmp_path / "model" / "orders-entities.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    return tmp_path


@pytest.fixture
def created(model):
    """The same folder once the entity set is created."""
    (model / "model" / "orders-result.json").write_text(json.dumps(RESULT), encoding="utf-8")
    return model


def sdd(folder, tail=PENDING, objects=OBJECTS, data_model=DATA_MODEL, handoff="", name="orders-sdd.md"):
    """A single project's SDD: its own Data model names the ontology, and `### Data Fabric entities` follows it."""
    path = folder / name
    section = f"### Data Fabric entities\n\n{objects}\n{tail}\n\n" if objects is not None else ""
    path.write_text(f"# SDD\n\n## Planner Handoff\n\n| Field | Value |\n|---|---|\n| **Status** | ready |\n{handoff}\n## 5. Data\n\n"
                    f"{data_model}{section}---\n\n## 6. People and Human Tasks\n", encoding="utf-8")
    return path


def test_an_sdd_with_no_entities_section_passes(model):
    assert run(sdd(model, objects=None)) == (0, "OK: no `### Data Fabric entities` section\n")


def test_before_the_entity_set_is_created_the_section_names_its_objects_and_no_entity(model):
    assert run(sdd(model)) == (0, "OK: 2 objects; no entity of theirs is created yet\n")
    assert run("--print", sdd(model)) == (0, PENDING + "\n")


def test_an_approved_manifest_alone_fills_nothing(model):
    # the manifest names the entities, and the build has not created them: a federated column gets its name at create
    rc, out = run(sdd(model, FILLED))
    assert rc == 1
    assert out == f"FAIL: the section names 'Order', 'Customer', and no entity of its objects is created yet: remove the table and write `{PENDING}`\n"


def test_a_section_with_neither_the_line_nor_a_table_fails(model):
    rc, out = run(sdd(model, ""))
    assert rc == 1
    assert out == f"FAIL: write the line `{PENDING}` under the `Objects used:` line\n"


def test_print_gives_the_created_entities_of_the_sdds_objects(created):
    rc, out = run("--print", sdd(created))
    assert rc == 0
    assert out == FILLED + "\n"


def test_the_printed_rows_pass(created):
    assert run(sdd(created, FILLED)) == (0, "OK: 2 entities of 2 objects match orders-result.json\n")


def test_backticks_another_order_and_ascii_arrows_pass(created):
    tail = FILLED.replace("OrderNumber: STRING(20) (required; unique) = Order.number, Total: DECIMAL(2) = Order.total",
                          "`Total`: DECIMAL(2) = Order.total, `OrderNumber`: STRING(20) (required; unique) = Order.number")
    assert run(sdd(created, tail.replace("→", "->").replace("←", "<-")))[0] == 0


def test_once_entities_exist_the_pending_line_fails_with_the_command_to_run(created):
    rc, out = run(sdd(created))
    assert rc == 1
    assert out == ("FAIL: orders-result.json holds created entities of this SDD's objects, and the section lists none: write what "
                   f"`node entity-fields-check.mjs --print \"orders-sdd.md\"` prints in place of the `{PENDING}` line\n")


def test_a_field_the_read_back_does_not_hold_fails(created):
    # the manifest approved `Note`; the created entity does not hold it
    rc, out = run(sdd(created, FILLED.replace(", Customer → Customer", ", Note: STRING(200) = Order.note, Customer → Customer")))
    assert rc == 1
    assert out == "FAIL: Order, Fields: 'Note: STRING(200) = Order.note' is not in the created entity: remove it\n"


def test_a_federated_column_under_its_source_name_fails_with_the_created_name(created):
    rc, out = run(sdd(created, FILLED.replace("Region1 ← Account.Region", "Region ← Account.Region")))
    assert rc == 1
    assert out.splitlines() == ["FAIL: Customer, Fields: 'Region1 ← Account.Region' is missing",
                                "FAIL: Customer, Fields: 'Region ← Account.Region' is not in the created entity: remove it"]


def test_a_type_that_differs_from_the_entity_set_fails_with_its_entry(created):
    rc, out = run(sdd(created, FILLED.replace("Total: DECIMAL(2)", "Total: INTEGER")))
    assert rc == 1
    assert out == "FAIL: Order, Fields: 'Total: INTEGER = Order.total' is 'Total: DECIMAL(2) = Order.total' in the entity set\n"


def test_a_missing_field_and_a_wrong_kind_fail(created):
    rc, out = run(sdd(created, FILLED.replace("Name ← Account.Name = Customer.name, ", "").replace("federated (read-only)", "native")))
    assert rc == 1
    assert out.splitlines() == ["FAIL: Customer, Kind: 'native' is 'federated (read-only)' in the entity set",
                                "FAIL: Customer, Fields: 'Name ← Account.Name = Customer.name' is missing"]


def test_an_entity_the_build_did_not_create_fails(created):
    rc, out = run(sdd(created, FILLED + "\n| OrderArchive | native | Order | OrderNumber: STRING(20) |"))
    assert rc == 1
    assert out == "FAIL: entity 'OrderArchive' is not in the created entity set (orders-result.json): remove the row\n"


def test_a_created_entity_of_an_object_the_sdd_does_not_list_fails(created):
    rc, out = run(sdd(created, FILLED + "\n| Carrier | native | Carrier | Code: STRING(10) = Carrier.code |"))
    assert rc == 1
    assert out == "FAIL: entity 'Carrier' realizes none of this SDD's objects: remove the row, or add its object to the `Objects used:` line\n"


def test_a_missing_row_and_a_wrong_header_fail(created):
    tail = FILLED.replace(HEADER, "| Entity | Type | Objects | Fields |\n|---|---|---|---|").replace("\n" + CUSTOMER, "")
    rc, out = run(sdd(created, tail))
    assert rc == 1
    assert out.splitlines() == ["FAIL: the entity table's header is not `| Entity | Kind | Objects | Fields |`",
                                "FAIL: no row for the created entity 'Customer': add the row `node entity-fields-check.mjs --print \"orders-sdd.md\"` prints"]


def test_the_pending_line_left_beside_the_table_fails(created):
    rc, out = run(sdd(created, f"{PENDING}\n\n{FILLED}"))
    assert rc == 1
    assert out == f"FAIL: the entities are created and listed: remove the line `{PENDING}`\n"


def test_an_object_with_no_created_entity_is_named_under_the_table(created):
    objects = OBJECTS.rstrip("\n") + ", Shipment (writes)\n"
    rc, out = run("--print", sdd(created, objects=objects))
    assert (rc, out) == (0, FILLED + "\n\nNo entity yet: Shipment.\n")
    assert run(sdd(created, FILLED + "\n\nNo entity yet: Shipment.", objects=objects))[0] == 0
    rc, out = run(sdd(created, FILLED, objects=objects))
    assert (rc, out) == (1, "FAIL: write the line `No entity yet: Shipment.` under the entity table\n")
    rc, out = run(sdd(created, FILLED + "\n\nNo entity yet: Shipment."))
    assert (rc, out) == (1, "FAIL: 'No entity yet: Shipment.': every object of the section has a created entity: remove the line\n")


def test_an_entity_in_the_manifest_that_was_not_created_is_no_row(model):
    result = {**RESULT, "created": {"entity Order": {"id": "guid-order"}, "entity Customer": {"id": None}}}
    (model / "model" / "orders-result.json").write_text(json.dumps(result), encoding="utf-8")
    rc, out = run("--print", sdd(model))
    assert (rc, out) == (0, f"{HEADER}\n{ORDER}\n\nNo entity yet: Customer.\n")


def test_a_reused_tenant_entity_is_an_existing_row_without_fields(created):
    (created / "model" / "orders-partition.json").write_text(json.dumps({"reused": [{"class": "cls:Line", "entity": "OrderLine", "folder": "Shared"}]}), encoding="utf-8")
    objects = "Objects used: Line (reads)\n"
    tail = f"{HEADER}\n| OrderLine | existing | Line | — |"
    assert run("--print", sdd(created, objects=objects)) == (0, tail + "\n")
    assert run(sdd(created, tail, objects=objects))[0] == 0


def test_an_object_that_is_no_class_of_the_model_and_an_unknown_access_fail(model):
    rc, out = run(sdd(model, objects="Objects used: Invoice (reads), Order (updates), Customer\n"))
    assert rc == 1
    assert out.splitlines() == ["FAIL: Objects used: 'Invoice' is not a class of model/schema.ofn: remove it",
                                "FAIL: Objects used: 'Order (updates)' does not say how the project uses the object: write 'Order (reads)', 'Order (writes)' or 'Order (reads, writes)'",
                                "FAIL: Objects used: 'Customer' does not say how the project uses the object: write 'Customer (reads)', 'Customer (writes)' or 'Customer (reads, writes)'"]


def test_a_section_without_its_objects_used_line_fails(model):
    rc, out = run(sdd(model, objects=""))
    assert rc == 1
    assert "FAIL: the section has no `Objects used:` line: name each object of the model this project reads or writes, `Objects used: <Object> (reads), <Object> (reads, writes)`, or remove the section" in out


def test_an_object_table_in_place_of_the_line_fails(model):
    # the section's one table is the entities: the objects are a line, never a table of their own
    rc, out = run(sdd(model, objects="| Object | Access |\n|---|---|\n| Order | reads |\n"))
    assert rc == 1
    assert out.startswith("FAIL: the section has no `Objects used:` line")


def test_a_solutions_project_sdd_reads_the_model_its_overview_names(created):
    sdd(created, objects=None, name="orders-solution-sdd.md")
    (created / "projects").mkdir()
    child = sdd(created / "projects", FILLED, data_model="", handoff="| **Project SDD role** | child |\n| **Solution root SDD** | ../orders-solution-sdd.md |\n", name="intake-sdd.md")
    assert run(child) == (0, "OK: 2 entities of 2 objects match orders-result.json\n")
    assert run("--print", child) == (0, FILLED + "\n")


def test_the_section_in_a_solution_overview_fails(created):
    rc, out = run(sdd(created, FILLED, handoff="| **Project SDD role** | root |\n"))
    assert (rc, out) == (1, "FAIL: `### Data Fabric entities` is in a solution overview SDD: move each object's row to the project SDD that reads or writes it, and remove the section here\n")


def test_a_project_sdd_whose_overview_is_not_found_fails(model):
    child = sdd(model, data_model="", handoff="| **Solution root SDD** | missing-sdd.md |\n")
    rc, out = run(child)
    assert (rc, out) == (1, "FAIL: the `Solution root SDD` row names 'missing-sdd.md', which is not found relative to the SDD\n")


def test_the_section_with_no_ontology_fails(model):
    rc, out = run(sdd(model, data_model="### Data model\n\n| Object | Fields | Source of record |\n|---|---|---|\n| Order | number | UiPath |\n\n"))
    assert rc == 1
    assert out.startswith("FAIL: `### Data Fabric entities` needs a model: neither this SDD's `### Data model` nor its solution overview's has an `Ontology:` line.")
    assert run("--print", sdd(model, data_model=""))[0] == 1


def test_a_result_without_its_manifest_or_one_that_is_no_json_fails(created):
    (created / "model" / "orders-result.json").write_text("{", encoding="utf-8")
    assert run(sdd(created, FILLED)) == (1, "FAIL: orders-result.json is not valid JSON\n")
    (created / "model" / "orders-result.json").write_text(json.dumps(RESULT), encoding="utf-8")
    (created / "model" / "orders-entities.json").unlink()
    assert run(sdd(created, FILLED)) == (1, "FAIL: orders-result.json sits beside the schema without orders-entities.json\n")


@pytest.mark.parametrize("content", ["null", "[]", '"text"', "7"])
@pytest.mark.parametrize("part", ["result", "entities"])
def test_a_manifest_or_result_that_holds_no_json_object_fails_with_one_line(created, part, content):
    (created / "model" / f"orders-{part}.json").write_text(content, encoding="utf-8")
    assert run(sdd(created, FILLED)) == (1, f"FAIL: orders-{part}.json does not hold a JSON object\n")


def test_a_result_whose_parts_are_not_the_shapes_the_compiler_writes_names_no_entity(created):
    (created / "model" / "orders-result.json").write_text(json.dumps({"created": [], "readBack": "x", "trace": {}}), encoding="utf-8")
    assert run(sdd(created))[0] == 0
    assert run(sdd(created, FILLED))[0] == 1


def test_a_creation_that_stopped_partway_is_no_entity_set(created):
    # the compiler stops at the first failed step and keeps what it created: the SDD names none of it until the run finishes
    partial = {**RESULT, "failed": {"step": "entity Customer", "platform": {"status": 409}}}
    (created / "model" / "orders-result.json").write_text(json.dumps(partial), encoding="utf-8")
    assert run(sdd(created)) == (0, "OK: 2 objects; no entity of theirs is created yet\n")
    assert run("--print", sdd(created))[1] == PENDING + "\n"
    rc, out = run(sdd(created, FILLED))
    assert rc == 1 and "no entity of its objects is created yet" in out


def test_an_entity_written_twice_fails(created):
    # a second row for a created entity, in either order, is not what the print gives
    invented = ORDER.replace("OrderNumber: STRING(20) (required; unique) = Order.number", "Invented: STRING(5)")
    for tail in (f"{HEADER}\n{invented}\n{ORDER}\n{CUSTOMER}", f"{HEADER}\n{ORDER}\n{invented}\n{CUSTOMER}"):
        rc, out = run(sdd(created, tail))
        assert rc == 1 and "FAIL: entity 'Order' has more than one row: keep one\n" in out


def test_a_federated_column_read_from_a_native_entity_is_listed_under_its_stored_name(created):
    manifest = json.loads(json.dumps(MANIFEST))
    manifest["entities"]["Customer"]["sources"] = [{"entity": "Carrier", "fields": {"Code": "CarrierCode", "Name": "CarrierName"}}]
    result = json.loads(json.dumps(RESULT))
    result["readBack"]["entity Customer"]["columns"].append({"name": "CarrierCode"})
    (created / "model" / "orders-entities.json").write_text(json.dumps(manifest), encoding="utf-8")
    (created / "model" / "orders-result.json").write_text(json.dumps(result), encoding="utf-8")
    row = CUSTOMER[:-2] + ", CarrierCode ← Carrier.Code |"
    assert row in run("--print", sdd(created))[1]  # `CarrierName` is not in the read-back: no entry
    assert run(sdd(created, f"{HEADER}\n{ORDER}\n{row}"))[0] == 0
    rc, out = run(sdd(created, FILLED))
    assert rc == 1 and "Customer, Fields: 'CarrierCode ← Carrier.Code' is missing" in out


def test_a_bom_and_crlf_line_endings_read_the_same(created):
    path = sdd(created, FILLED)
    path.write_bytes(b"\xef\xbb\xbf" + path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    for name in ("schema.ofn", "orders-entities.json", "orders-result.json"):
        file = created / "model" / name
        file.write_bytes(b"\xef\xbb\xbf" + file.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    assert run(path)[0] == 0


@pytest.mark.parametrize("args", [(), ("--print",), ("a-sdd.md", "b-sdd.md"), ("--verbose",)])
def test_usage_errors_exit_2(args):
    rc, out = run(*args)
    assert rc == 2
    assert out.startswith("usage: node entity-fields-check.mjs <SDD.md>")


def test_a_missing_sdd_is_a_usage_error(tmp_path):
    assert run(tmp_path / "none-sdd.md") == (2, f"usage: {tmp_path / 'none-sdd.md'} not found\n")
