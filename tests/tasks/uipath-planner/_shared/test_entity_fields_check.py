"""entity-fields-check.mjs: the `### Data Fabric entities` section of an SDD shows how the created entity set covers
the objects of the model. The SDD that holds the Data model holds its one table, a row per object: the entities that
hold the object, with the fields that carry its fields, and how many of the object's fields they carry. A solution's
project SDD holds the objects it uses and a line that points at the overview. Before the set is created the section
names no entity; once it is, the table holds exactly the rows --print gives, so a name or a count the build did not
produce fails.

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
  Declaration(DataProperty(:Order.total))
  Declaration(DataProperty(:Order.status))
  Declaration(DataProperty(:Order.note))
  Declaration(ObjectProperty(:Order.customer))
  Declaration(Class(:Customer))
  Declaration(DataProperty(:Customer.name))
  Declaration(DataProperty(:Customer.region))
  Declaration(DataProperty(:Customer.rating))
  Declaration(Class(:Line))
  Declaration(DataProperty(:Line.quantity))
  Declaration(Class(:Shipment))
  Declaration(DataProperty(:Shipment.trackingNumber))
  Declaration(Class(:Carrier))
  Declaration(DataProperty(:Carrier.code))
)
"""
MANIFEST = {"entities": {
    "Order": {"kind": "native", "realizes": [{"class": "Order", "role": "owner", "key": "OrderNumber"}], "fields": {
        "OrderNumber": {"type": "STRING", "length": 20, "required": True, "unique": True, "property": "Order.number"},
        "Total": {"type": "DECIMAL", "precision": 2, "property": "Order.total"},
        "Status": {"type": "CHOICE_SET_SINGLE", "choiceSet": "OrderStatus", "property": "Order.status"},
        "Customer": {"type": "RELATIONSHIP", "target": "Customer", "property": "Order.customer"},
        "Note": {"type": "STRING", "length": 200, "property": "Order.note"}}},
    "Customer": {"kind": "federated", "realizes": [{"class": "Customer", "role": "owner"}],
                 "primary": {"connection": "Salesforce", "object": "Account", "fields": ["Name", "Region", "OwnerId"]}},
    "Carrier": {"kind": "native", "realizes": [{"class": "Carrier", "role": "owner"}],
                "fields": {"Code": {"type": "STRING", "length": 10, "property": "Carrier.code"}}},
}}
# `Note` was approved and is not in the read-back; the CLI renamed the federated column `Region` to `Region1`; `OwnerId`
# and the relationship `Customer` carry no field of an object.
RESULT = {
    "created": {"entity Order": {"id": "guid-order"}, "entity Customer": {"id": "guid-customer"}, "entity Carrier": {"id": "guid-carrier"}},
    "readBack": {
        "entity Order": {"columns": [{"name": "OrderNumber"}, {"name": "Total"}, {"name": "Status"}, {"name": "Customer"}]},
        "entity Customer": {"columns": [{"name": "Name", "externalField": "Name", "object": "Account"},
                                        {"name": "Region1", "externalField": "Region", "object": "Account"},
                                        {"name": "OwnerId", "externalField": "OwnerId", "object": "Account"}]},
        "entity Carrier": {"columns": [{"name": "Code"}]}},
    "trace": [{"property": "Customer.name", "entity": "Customer", "field": "Name", "role": "owner", "object": "Account", "sourceField": "Name"},
              {"property": "Customer.region", "entity": "Customer", "field": "Region1", "role": "owner", "object": "Account", "sourceField": "Region"}],
    "failed": None,
}
ORDER = "| Order | Order (native): OrderNumber, Total, Status | 3 of 4 (not covered: note) |"
CUSTOMER = "| Customer | Customer (federated, read-only): Name, Region1 | 2 of 3 (not covered: rating) |"
LINE = "| Line | — | 0 of 1 |"
SHIPMENT = "| Shipment | — | 0 of 1 |"
CARRIER = "| Carrier | Carrier (native): Code | 1 of 1 |"
PENDING = "Entities: written once the entity set is created."
POINTER = "Entities: see the solution overview SDD."
HEADER = "| Object | Entities | Fields covered |\n|---|---|---|"
FILLED = f"{HEADER}\n{ORDER}\n{CUSTOMER}\n{LINE}\n{SHIPMENT}\n{CARRIER}"
OBJECTS = "Objects used: Order (reads, writes), Customer (reads)\n"
DATA_MODEL = ("### Data model\n\nOntology: model/schema.ofn\n\n| Object | Source of record | Written by | Read by | Existing |\n"
              "|---|---|---|---|---|\n| Order | UiPath | Intake | Billing | — |\n\nFields and links: see the model.\n\n")
ROOT = "| **Project SDD role** | root |\n"
CHILD = "| **Project SDD role** | child |\n| **Solution root SDD** | ../orders-solution-sdd.md |\n"
PRINT = '`node entity-fields-check.mjs --print "orders-sdd.md"`'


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


def sdd(folder, tail=PENDING, data_model=DATA_MODEL, handoff="", name="orders-sdd.md"):
    """An SDD whose own Data model names the ontology: `### Data Fabric entities` follows it. tail None: no section."""
    path = folder / name
    section = f"### Data Fabric entities\n\n{tail}\n\n" if tail is not None else ""
    path.write_text(f"# SDD\n\n## Planner Handoff\n\n| Field | Value |\n|---|---|\n| **Status** | ready |\n{handoff}\n## 5. Data\n\n"
                    f"{data_model}{section}---\n\n## 6. People and Human Tasks\n", encoding="utf-8")
    return path


def project_sdd(folder, tail=f"{OBJECTS}\n{POINTER}", handoff=CHILD):
    """A project SDD of a solution, beside its overview: no Data model of its own."""
    sdd(folder, FILLED, handoff=ROOT, name="orders-solution-sdd.md")
    (folder / "projects").mkdir(exist_ok=True)
    return sdd(folder / "projects", tail, data_model="", handoff=handoff, name="intake-sdd.md")


def set_files(folder, manifest=None, result=None):
    if manifest is not None:
        (folder / "model" / "orders-entities.json").write_text(json.dumps(manifest), encoding="utf-8")
    if result is not None:
        (folder / "model" / "orders-result.json").write_text(json.dumps(result), encoding="utf-8")


def test_an_sdd_with_no_ontology_and_no_entities_section_passes(model):
    assert run(sdd(model, None, data_model="")) == (0, "OK: no `### Data Fabric entities` section\n")
    assert run(sdd(model, None, data_model=DATA_MODEL.replace("Ontology: model/schema.ofn\n\n", ""))) == (0, "OK: no `### Data Fabric entities` section\n")


@pytest.mark.parametrize("handoff", ["", ROOT])
def test_the_sdd_that_holds_the_ontology_line_owes_the_section(model, handoff):
    # a single project's SDD and a solution's overview alike: the pending line is written at design
    path = sdd(model, None, handoff=handoff)
    assert run(path) == (1, "FAIL: the `### Data model` has an `Ontology:` line and no `### Data Fabric entities` section follows it: "
                            f"add the heading with the line `{PENDING}` under it\n")
    assert run("--print", path) == (0, PENDING + "\n")


def test_a_missing_section_once_entities_exist_names_the_print_command(created):
    path = sdd(created, None)
    assert run(path) == (1, "FAIL: the `### Data model` has an `Ontology:` line and no `### Data Fabric entities` section follows it: "
                            f"add the heading with the table {PRINT} prints under it\n")
    assert run("--print", path) == (0, FILLED + "\n")


def test_a_solutions_project_sdd_owes_no_section(model):
    assert run(sdd(model, None, handoff=CHILD)) == (0, "OK: no `### Data Fabric entities` section\n")


def test_a_missing_section_with_a_model_file_that_is_not_there_fails_on_the_file(model):
    rc, out = run(sdd(model, None, data_model=DATA_MODEL.replace("model/schema.ofn", "model/missing.ofn")))
    assert rc == 1 and "'model/missing.ofn' not found relative to it" in out


def test_before_the_entity_set_is_created_the_section_names_no_entity(model):
    assert run(sdd(model)) == (0, "OK: no entity is created yet\n")
    assert run("--print", sdd(model)) == (0, PENDING + "\n")


def test_an_approved_manifest_alone_fills_nothing(model):
    # the manifest names the entities, and the build has not created them: a federated column gets its name at create
    rc, out = run(sdd(model, FILLED))
    assert rc == 1
    assert out == f"FAIL: the section holds a table, and no entity is created yet: remove the table and write `{PENDING}`\n"


def test_a_section_with_neither_the_line_nor_a_table_fails(model):
    rc, out = run(sdd(model, ""))
    assert rc == 1
    assert out == f"FAIL: write the line `{PENDING}` under the heading\n"


def test_print_gives_a_row_per_object_of_the_model(created):
    rc, out = run("--print", sdd(created))
    assert rc == 0
    assert out == FILLED + "\n"


def test_the_printed_rows_pass(created):
    assert run(sdd(created, FILLED)) == (0, "OK: 5 objects match orders-result.json\n")


def test_backticks_and_another_order_of_fields_pass(created):
    tail = FILLED.replace("OrderNumber, Total, Status", "`Total`, `Status`, `OrderNumber`")
    assert run(sdd(created, tail))[0] == 0


def test_once_entities_exist_the_pending_line_fails_with_the_command_to_run(created):
    rc, out = run(sdd(created))
    assert rc == 1
    assert out == ("FAIL: orders-result.json holds created entities, and the section lists none: write what "
                   f"{PRINT} prints in place of the `{PENDING}` line\n")


def test_fields_covered_counts_the_objects_fields_an_entity_of_its_row_carries(created):
    # Order has four fields in the model; the created entity stores three of them, and its relationship carries a link
    out = run("--print", sdd(created))[1]
    assert "| Order | Order (native): OrderNumber, Total, Status | 3 of 4 (not covered: note) |" in out
    # an object no entity holds counts none of its fields, and names none
    assert "| Line | — | 0 of 1 |" in out


def test_a_count_that_differs_from_the_entity_set_fails_with_its_entry(created):
    rc, out = run(sdd(created, FILLED.replace("3 of 4 (not covered: note)", "4 of 4")))
    assert rc == 1
    assert out == "FAIL: Order, Fields covered: '4 of 4' is '3 of 4 (not covered: note)' in the entity set\n"


def test_a_field_the_read_back_does_not_hold_fails(created):
    # the manifest approved `Note`; the created entity does not hold it
    rc, out = run(sdd(created, FILLED.replace("OrderNumber, Total, Status", "OrderNumber, Total, Status, Note")))
    assert rc == 1
    assert out == "FAIL: Order, Entities: 'Order (native): OrderNumber, Total, Status, Note' is 'Order (native): OrderNumber, Total, Status' in the entity set\n"


def test_a_federated_column_under_its_source_name_fails_with_the_created_name(created):
    rc, out = run(sdd(created, FILLED.replace("Name, Region1", "Name, Region")))
    assert rc == 1
    assert out == ("FAIL: Customer, Entities: 'Customer (federated, read-only): Name, Region' is "
                   "'Customer (federated, read-only): Name, Region1' in the entity set\n")


def test_a_column_that_carries_no_field_of_the_object_is_not_listed(created):
    # `OwnerId` is a column of the created entity and carries no property of the model
    rc, out = run(sdd(created, FILLED.replace("Name, Region1", "Name, Region1, OwnerId")))
    assert rc == 1 and "is 'Customer (federated, read-only): Name, Region1' in the entity set" in out


def test_a_wrong_kind_fails(created):
    rc, out = run(sdd(created, FILLED.replace("Customer (federated, read-only)", "Customer (native)")))
    assert rc == 1
    assert out == "FAIL: Customer, Entities: 'Customer (native): Name, Region1' is 'Customer (federated, read-only): Name, Region1' in the entity set\n"


def test_an_entity_the_build_did_not_create_fails(created):
    rc, out = run(sdd(created, FILLED.replace("OrderNumber, Total, Status |", "OrderNumber, Total, Status; OrderArchive (native): OrderNumber |")))
    assert rc == 1
    assert out == "FAIL: Order, Entities: 'OrderArchive (native): OrderNumber' is no entity of Order in the created entity set: remove it\n"


@pytest.mark.parametrize("second", ["Carrier (native): Code", "Carrier (native): Bogus"])
def test_a_second_entry_of_an_entity_the_row_lists_fails(created, second):
    # the right entry beside it does not make a field the set does not hold, or a repeat, pass
    rc, out = run(sdd(created, FILLED.replace(CARRIER, f"| Carrier | Carrier (native): Code; {second} | 1 of 1 |")))
    assert rc == 1
    assert out == f"FAIL: Carrier, Entities: '{second}' lists Carrier a second time: keep the one entry the entity set gives\n"


def test_a_created_entity_left_out_of_its_objects_row_fails(created):
    rc, out = run(sdd(created, FILLED.replace(CARRIER, "| Carrier | — | 0 of 1 |")))
    assert rc == 1
    assert out.splitlines() == ["FAIL: Carrier, Entities: 'Carrier (native): Code' is missing",
                                "FAIL: Carrier, Fields covered: '0 of 1' is '1 of 1' in the entity set"]


def test_a_missing_row_and_a_wrong_header_fail(created):
    tail = FILLED.replace(HEADER, "| Object | Entity | Fields covered |\n|---|---|---|").replace("\n" + CUSTOMER, "")
    rc, out = run(sdd(created, tail))
    assert rc == 1
    assert out.splitlines() == ["FAIL: the table's header is not `| Object | Entities | Fields covered |`",
                                f"FAIL: no row for the object 'Customer': add the row {PRINT} prints"]


def test_a_row_that_is_no_class_of_the_model_fails(created):
    rc, out = run(sdd(created, FILLED + "\n| Invoice | — | 0 of 0 |"))
    assert (rc, out) == (1, "FAIL: row 'Invoice' is not a class of model/schema.ofn: remove it\n")


def test_the_entity_keyed_table_of_an_earlier_form_fails(created):
    tail = "| Entity | Kind | Objects | Fields |\n|---|---|---|---|\n| Order | native | Order | OrderNumber: STRING(20) = Order.number |"
    rc, out = run(sdd(created, tail))
    assert rc == 1 and "FAIL: the table's header is not `| Object | Entities | Fields covered |`\n" in out


def test_the_pending_line_left_beside_the_table_fails(created):
    rc, out = run(sdd(created, f"{PENDING}\n\n{FILLED}"))
    assert rc == 1
    assert out == f"FAIL: the entities are created and listed: remove the line `{PENDING}`\n"


def test_an_object_written_twice_fails(created):
    invented = ORDER.replace("OrderNumber, Total, Status", "Invented")
    for tail in (FILLED.replace(ORDER, f"{invented}\n{ORDER}"), FILLED.replace(ORDER, f"{ORDER}\n{invented}")):
        rc, out = run(sdd(created, tail))
        assert rc == 1 and "FAIL: object 'Order' has more than one row: keep one\n" in out


def test_an_entity_in_the_manifest_that_was_not_created_holds_no_object(model):
    set_files(model, result={**RESULT, "created": {"entity Order": {"id": "guid-order"}, "entity Customer": {"id": None}, "entity Carrier": {"id": "guid-carrier"}}})
    rc, out = run("--print", sdd(model))
    assert (rc, out) == (0, FILLED.replace(CUSTOMER, "| Customer | — | 0 of 3 |") + "\n")


def test_a_reused_tenant_entity_is_existing_and_its_fields_are_not_counted(created):
    (created / "model" / "orders-partition.json").write_text(json.dumps({"reused": [{"class": "cls:Line", "entity": "OrderLine", "folder": "Shared"}]}), encoding="utf-8")
    tail = FILLED.replace(LINE, "| Line | OrderLine (existing) | — |")
    assert run("--print", sdd(created)) == (0, tail + "\n")
    assert run(sdd(created, tail))[0] == 0


def test_an_object_two_entities_hold_lists_its_owner_first_and_counts_a_field_once(created):
    # the extension comes first in the manifest, stores the field the owner lacks and a field the owner also carries
    extension = {"kind": "native", "realizes": [{"class": "Customer", "role": "extension", "key": "Name"}], "fields": {
        "Name": {"type": "STRING", "length": 80, "property": "Customer.name"},
        "Rating": {"type": "DECIMAL", "precision": 0, "property": "Customer.rating"}}}
    result = json.loads(json.dumps(RESULT))
    result["created"]["entity CustomerRating"] = {"id": "guid-rating"}
    result["readBack"]["entity CustomerRating"] = {"columns": [{"name": "Name"}, {"name": "Rating"}]}
    set_files(created, {"entities": {"CustomerRating": extension, **MANIFEST["entities"]}}, result)
    row = "| Customer | Customer (federated, read-only): Name, Region1; CustomerRating (native, extension): Name, Rating | 3 of 3 |"
    assert row in run("--print", sdd(created))[1]
    assert run(sdd(created, FILLED.replace(CUSTOMER, row)))[0] == 0
    # either order of the two entities reads the same
    swapped = "| Customer | CustomerRating (native, extension): Name, Rating; Customer (federated, read-only): Name, Region1 | 3 of 3 |"
    assert run(sdd(created, FILLED.replace(CUSTOMER, swapped)))[0] == 0
    rc, out = run(sdd(created, FILLED))
    assert rc == 1
    assert out.splitlines() == ["FAIL: Customer, Entities: 'CustomerRating (native, extension): Name, Rating' is missing",
                                "FAIL: Customer, Fields covered: '2 of 3 (not covered: rating)' is '3 of 3' in the entity set"]


def test_an_entity_that_holds_two_objects_is_in_both_rows_with_each_objects_fields(created):
    manifest = json.loads(json.dumps(MANIFEST))
    manifest["entities"]["Shipment"] = {"kind": "federated", "realizes": [{"class": "Shipment", "role": "owner"}, {"class": "Carrier", "role": "view"}],
                                        "primary": {"connection": "Shippo", "object": "Shipment", "fields": ["TrackingNumber", "CarrierCode"]}}
    result = json.loads(json.dumps(RESULT))
    result["created"]["entity Shipment"] = {"id": "guid-shipment"}
    result["readBack"]["entity Shipment"] = {"columns": [{"name": "TrackingNumber", "externalField": "TrackingNumber"}, {"name": "CarrierCode", "externalField": "CarrierCode"}]}
    result["trace"] += [{"property": "Shipment.trackingNumber", "entity": "Shipment", "field": "TrackingNumber"},
                        {"property": "Carrier.code", "entity": "Shipment", "field": "CarrierCode"}]
    set_files(created, manifest, result)
    out = run("--print", sdd(created))[1]
    assert "| Shipment | Shipment (federated, read-only): TrackingNumber | 1 of 1 |" in out
    assert "| Carrier | Carrier (native): Code; Shipment (federated, read-only, view): CarrierCode | 1 of 1 |" in out
    assert run(sdd(created, out))[0] == 0


def test_an_object_with_no_field_in_the_model_counts_none(created):
    (created / "model" / "schema.ofn").write_text(SCHEMA.replace("  Declaration(DataProperty(:Carrier.code))\n", ""), encoding="utf-8")
    assert "| Carrier | Carrier (native) | 0 of 0 |" in run("--print", sdd(created))[1]


def test_a_solution_overview_holds_the_table(created):
    assert run(sdd(created, FILLED, handoff=ROOT)) == (0, "OK: 5 objects match orders-result.json\n")
    assert run("--print", sdd(created, handoff=ROOT)) == (0, FILLED + "\n")


def test_a_solutions_project_sdd_names_its_objects_and_points_at_the_overview(created):
    child = project_sdd(created)
    assert run(child) == (0, "OK: 2 objects; their entities are in the solution overview SDD\n")
    assert run("--print", child) == (0, POINTER + "\n")


def test_a_table_or_the_pending_line_in_a_solutions_project_sdd_fails(created):
    rc, out = run(project_sdd(created, f"{OBJECTS}\n{FILLED}"))
    assert (rc, out) == (1, "FAIL: the entities are listed once for the solution, in its overview SDD (orders-solution-sdd.md): "
                            f"remove the table here and write `{POINTER}`\n")
    rc, out = run(project_sdd(created, f"{OBJECTS}\n{PENDING}"))
    assert (rc, out) == (1, "FAIL: the entities are listed once for the solution, in its overview SDD (orders-solution-sdd.md): "
                            f"remove the line `{PENDING}` here and write `{POINTER}`\n")
    rc, out = run(project_sdd(created, OBJECTS))
    assert (rc, out) == (1, f"FAIL: write the line `{POINTER}` under the `Objects used:` line\n")


def test_an_object_that_is_no_class_of_the_model_and_an_unknown_access_fail(created):
    rc, out = run(project_sdd(created, f"Objects used: Invoice (reads), Order (updates), Customer\n\n{POINTER}"))
    assert rc == 1
    assert out.splitlines() == ["FAIL: Objects used: 'Invoice' is not a class of model/schema.ofn: remove it",
                                "FAIL: Objects used: 'Order (updates)' does not say how the project uses the object: write 'Order (reads)', 'Order (writes)' or 'Order (reads, writes)'",
                                "FAIL: Objects used: 'Customer' does not say how the project uses the object: write 'Customer (reads)', 'Customer (writes)' or 'Customer (reads, writes)'"]


def test_a_project_sdd_without_its_objects_used_line_fails(created):
    rc, out = run(project_sdd(created, POINTER))
    assert rc == 1
    assert out == ("FAIL: the section has no `Objects used:` line: name each object of the model this project reads or writes, "
                   "`Objects used: <Object> (reads), <Object> (reads, writes)`, or remove the section\n")


def test_a_project_sdd_whose_overview_is_not_found_fails(model):
    child = sdd(model, f"{OBJECTS}\n{POINTER}", data_model="", handoff="| **Solution root SDD** | missing-sdd.md |\n")
    rc, out = run(child)
    assert (rc, out) == (1, "FAIL: the `Solution root SDD` row names 'missing-sdd.md', which is not found relative to the SDD\n")


def test_an_objects_used_line_in_the_sdd_that_holds_the_data_model_fails(model):
    rc, out = run(sdd(model, f"{OBJECTS}\n{PENDING}"))
    assert (rc, out) == (1, "FAIL: `Objects used:` is the line of a solution's project SDD: remove it here; this SDD's Data model table "
                            "names who reads and writes each object\n")


def test_a_section_in_a_design_with_no_ontology_is_not_checked(model):
    # with no `Ontology:` line the section is not rule 8's: an SDD may hold a section of that name of its own, and the
    # heading alone fails nothing
    own = "The process stores its orders in one entity.\n\n| Entity | Fields |\n|---|---|\n| Order | Number, Total |"
    no_ontology = "### Data model\n\n| Object | Fields | Source of record |\n|---|---|---|\n| Order | number | UiPath |\n\n"
    not_checked = "`### Data Fabric entities` is not checked: no `Ontology:` line in this SDD's `### Data model` or its solution overview's\n"
    assert run(sdd(model, own, data_model=no_ontology)) == (0, f"OK: {not_checked}")
    assert run(sdd(model, own, data_model="")) == (0, f"OK: {not_checked}")
    # a solution's project SDD whose overview names no ontology either
    sdd(model, own, data_model=no_ontology, handoff=ROOT, name="orders-solution-sdd.md")
    (model / "projects").mkdir()
    assert run(sdd(model / "projects", own, data_model="", handoff=CHILD, name="intake-sdd.md")) == (0, f"OK: {not_checked}")
    # there is nothing to print for it
    assert run("--print", sdd(model, data_model="")) == (1, f"FAIL: nothing to print: {not_checked}")


def test_a_result_without_its_manifest_or_one_that_is_no_json_fails(created):
    (created / "model" / "orders-result.json").write_text("{", encoding="utf-8")
    assert run(sdd(created, FILLED)) == (1, "FAIL: orders-result.json is not valid JSON\n")
    set_files(created, result=RESULT)
    (created / "model" / "orders-entities.json").unlink()
    assert run(sdd(created, FILLED)) == (1, "FAIL: orders-result.json sits beside the schema without orders-entities.json\n")


@pytest.mark.parametrize("content", ["null", "[]", '"text"', "7"])
@pytest.mark.parametrize("part", ["result", "entities"])
def test_a_manifest_or_result_that_holds_no_json_object_fails_with_one_line(created, part, content):
    (created / "model" / f"orders-{part}.json").write_text(content, encoding="utf-8")
    assert run(sdd(created, FILLED)) == (1, f"FAIL: orders-{part}.json does not hold a JSON object\n")


def test_a_result_whose_parts_are_not_the_shapes_the_compiler_writes_names_no_entity(created):
    set_files(created, result={"created": [], "readBack": "x", "trace": {}})
    assert run(sdd(created))[0] == 0
    assert run(sdd(created, FILLED))[0] == 1


def test_a_creation_that_stopped_partway_is_no_entity_set(created):
    # the compiler stops at the first failed step and keeps what it created: the SDD names none of it until the run finishes
    set_files(created, result={**RESULT, "failed": {"step": "entity Customer", "platform": {"status": 409}}})
    assert run(sdd(created)) == (0, "OK: no entity is created yet\n")
    assert run("--print", sdd(created))[1] == PENDING + "\n"
    rc, out = run(sdd(created, FILLED))
    assert rc == 1 and "no entity is created yet" in out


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
