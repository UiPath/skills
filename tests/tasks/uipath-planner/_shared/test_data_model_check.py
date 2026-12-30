"""data-model-check.mjs: the `### Data model` of the SDD that holds it (a solution's overview, a single project's SDD)
has one objects table row per class of the model its `Ontology:` line names, and under the table the fields and links
listing --print gives. A listing that differs from the model fails with the entry as the model gives it, and so do a
missing listing, a listing in a solution's project SDD, a row that is no class, and a Source of record or Existing
cell the guide does not allow.

Run: pytest tests/tasks/uipath-planner/_shared/test_data_model_check.py -v
"""

import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SCRIPT = REPO / "skills" / "uipath-planner" / "scripts" / "data-model-check.mjs"
FIXTURE = HERE.parent / "pdd_to_sdd_data_model" / "fixtures" / "ontology"

SCHEMA = """Prefix(:=<https://acme.example/ontology/orders#>)
Prefix(xsd:=<http://www.w3.org/2001/XMLSchema#>)
Ontology(<https://acme.example/ontology/orders>
  Declaration(Class(:Order))
  AnnotationAssertion(rdfs:comment :Order "Declaration(Class(:NotAClass)) in a comment is no class.")
  Declaration(DataProperty(:Order.number))
  DataPropertyDomain(:Order.number :Order)
  DataPropertyRange(:Order.number xsd:string)
  Declaration(DataProperty(:Order.status))
  DataPropertyDomain(:Order.status :Order)
  Declaration(DataProperty(:Order.total))
  Declaration(DataProperty(:Order.note))
  Declaration(ObjectProperty(:Order.customer))
  ObjectPropertyDomain(:Order.customer :Order)
  ObjectPropertyRange(:Order.customer :Customer)
  Declaration(ObjectProperty(:Order.lines))
  ObjectPropertyDomain(:Order.lines :Order)
  ObjectPropertyRange(:Order.lines :Line)
  Declaration(Class(:Customer))
  Declaration(ObjectProperty(<https://acme.example/ontology/orders#Customer.parent>))
  ObjectPropertyRange(<https://acme.example/ontology/orders#Customer.parent> :Customer)
  FunctionalObjectProperty(<https://acme.example/ontology/orders#Customer.parent>)
  Declaration(Class(:Line))
)
"""
SHAPES = """@prefix : <https://acme.example/ontology/orders#> .
@prefix shacl: <http://www.w3.org/ns/shacl#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

# sh:path :Order.note ; a comment names no shape
:OrderShape a shacl:NodeShape ; shacl:targetClass :Order ;
  shacl:property [ shacl:path :Order.number ; shacl:name "number [id]." ; shacl:minCount 1 ; shacl:maxCount 1 ; shacl:maxLength 20 ] ,
    [ shacl:path :Order.status ; shacl:datatype xsd:string ; shacl:maxCount 1 ; shacl:in ( "Open" "On hold (credit)" "Closed" ) ] ,
    [ shacl:path :Order.customer ; shacl:class :Customer ; shacl:minCount 1 ; shacl:maxCount 1 ] ,
    [ shacl:path :Order.lines ; shacl:class :Line ] .

:OrderTotal a shacl:PropertyShape ; shacl:path :Order.total ; shacl:datatype xsd:decimal ;
  shacl:minInclusive 0 ; shacl:maxExclusive "1000000"^^xsd:decimal ; shacl:pattern "^[0-9.]+$" .
"""
LISTING = """| Object | Fields | Links |
|---|---|---|
| Order | number: xsd:string (required; length ≤ 20), status: xsd:string (one of Open / On hold (credit) / Closed), total: xsd:decimal (≥ 0; < 1000000), note | customer → Customer (to-one; required), lines → Line (to-many) |
| Customer | — | parent → Customer (to-one) |
| Line | — | — |"""
SHORT = ("| Object | Source of record | Written by | Read by | Existing |\n|---|---|---|---|---|\n| Order | UiPath | Intake | Billing | — |\n"
         "| Customer | Salesforce | — | Intake | Account |\n| Line | UiPath | Intake | Billing | — |\n")
SEVEN = ("| Object | Source of record | Fields | Links | Written by | Read by | Existing |\n|---|---|---|---|---|---|---|\n"
         "| Order | UiPath | number: text | — | Intake | Billing | — |\n| Customer | Salesforce | — | — | — | Intake | — |\n"
         "| Line | UiPath | — | — | Intake | Billing | — |\n")


def run(*args):
    done = subprocess.run(["node", str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8", check=False)
    return done.returncode, done.stdout


@pytest.fixture
def model(tmp_path):
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "schema.ofn").write_text(SCHEMA, encoding="utf-8")
    (tmp_path / "model" / "constraints-shapes.ttl").write_text(SHAPES, encoding="utf-8")
    return tmp_path


HANDOFF = {"root": "| **Project SDD role** | root |\n", "child": "| **Project SDD role** | child |\n", None: ""}
SEE_THE_MODEL = "Fields and links: see the model.\n"


def sdd(folder, listing=LISTING, ontology="Ontology: model/schema.ofn · model/constraints-shapes.ttl", heading="### Data model", role="root"):
    """An SDD with a Data model: a solution's overview (role root), one of its project SDDs (child) or a single project's (None)."""
    lines = [ontology, "", SHORT] if ontology else [SHORT]
    if listing:
        lines += ["Fields and links, copied from the model; the build reads the model:", "", listing, ""]
    path = folder / "orders-sdd.md"
    handoff = "## Planner Handoff\n\n| Field | Value |\n|---|---|\n| **Status** | ready |\n" + HANDOFF[role]
    path.write_text("# SDD\n\n" + handoff + "\n## 5. Data\n\n" + heading + "\n\n" + "\n".join(lines) + "\nLifecycle: *not modelled*\n\n## 6. People\n", encoding="utf-8")
    return path


def test_print_gives_types_bounds_and_links_as_the_model_states_them(model):
    rc, out = run("--print", model / "model" / "schema.ofn", model / "model" / "constraints-shapes.ttl")
    assert rc == 0
    assert out.strip() == LISTING


def test_print_without_a_constraints_file_leaves_out_what_only_it_gives(model):
    rc, out = run("--print", model / "model" / "schema.ofn")
    assert rc == 0
    assert "| Order | number: xsd:string, status, total, note | customer → Customer (to-many), lines → Line (to-many) |" in out
    assert "| Customer | — | parent → Customer (to-one) |" in out


@pytest.mark.parametrize("role", ["root", None])
def test_the_printed_listing_passes_in_the_sdd_that_holds_the_data_model(model, role):
    assert run(sdd(model, role=role)) == (0, "OK: the fields and links of 3 objects match model/schema.ofn\n")


def test_backticks_another_order_and_an_ascii_arrow_pass(model):
    listing = LISTING.replace("number: xsd:string (required; length ≤ 20), status: xsd:string (one of Open / On hold (credit) / Closed)",
                              "`status`: xsd:string (one of Open / On hold (credit) / Closed), `number`: xsd:string (required; length ≤ 20)")
    assert run(sdd(model, listing.replace("→", "->")))[0] == 0


def test_a_class_written_twice_fails(model):
    # a second row for a class, in either order, is not what the print gives
    invented = "| Customer | invented: xsd:string | — |"
    for listing in (LISTING.replace("| Customer |", f"{invented}\n| Customer |"), LISTING + "\n" + invented):
        rc, out = run(sdd(model, listing))
        assert rc == 1 and "FAIL: listing row 'Customer' is written more than once: keep one\n" in out


def test_the_print_passes_when_a_value_holds_a_star_a_backtick_or_an_ascii_arrow(model):
    shapes = SHAPES.replace('( "Open" "On hold (credit)" "Closed" )', '( "5*" "Draft->Review" "`raw`" "a, b" )')
    (model / "model" / "constraints-shapes.ttl").write_text(shapes, encoding="utf-8")
    rc, printed = run("--print", model / "model" / "schema.ofn", model / "model" / "constraints-shapes.ttl")
    assert rc == 0 and "5*" in printed and "Draft->Review" in printed
    assert run(sdd(model, printed.strip()))[0] == 0
    # a value the model does not give still fails
    rc, out = run(sdd(model, printed.strip().replace("5*", "6*")))
    assert rc == 1 and "Order, Fields" in out


def test_a_bom_and_crlf_line_endings_read_the_same(model):
    path = sdd(model)
    for file in (path, model / "model" / "schema.ofn", model / "model" / "constraints-shapes.ttl"):
        file.write_bytes(b"\xef\xbb\xbf" + file.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    assert run(path) == (0, "OK: the fields and links of 3 objects match model/schema.ofn\n")


def test_a_field_the_model_gained_fails_with_the_entry_to_write(model):
    rc, out = run(sdd(model, LISTING.replace(", note", "")))
    assert rc == 1
    assert out == "FAIL: Order, Fields: 'note' is missing\n"


def test_a_field_the_model_dropped_fails(model):
    rc, out = run(sdd(model, LISTING.replace(", note", ", note, discount: xsd:decimal")))
    assert rc == 1
    assert out == "FAIL: Order, Fields: 'discount: xsd:decimal' is not in the model: remove it\n"


def test_a_type_or_bound_that_differs_from_the_model_fails_with_the_models_entry(model):
    rc, out = run(sdd(model, LISTING.replace("total: xsd:decimal (≥ 0; < 1000000)", "total: xsd:integer").replace("(to-one; required)", "(to-many)")))
    assert rc == 1
    assert "FAIL: Order, Fields: 'total: xsd:integer' is 'total: xsd:decimal (≥ 0; < 1000000)' in the model" in out
    assert "FAIL: Order, Links: 'customer → Customer (to-many)' is 'customer → Customer (to-one; required)' in the model" in out


def test_a_missing_class_and_a_row_that_is_no_class_fail(model):
    rc, out = run(sdd(model, LISTING.replace("| Line | — | — |", "| Invoice | — | — |")))
    assert rc == 1
    assert "FAIL: listing row 'Invoice' is not a class of model/schema.ofn: remove it" in out
    assert "FAIL: no listing row for the schema's 'Line': add `| Line | — | — |`" in out


def test_fields_and_links_columns_in_the_table_beside_the_listing_fail(model):
    path = sdd(model)
    path.write_text(path.read_text(encoding="utf-8").replace(SHORT, SEVEN), encoding="utf-8")
    rc, out = run(path)
    assert rc == 1
    assert out == "FAIL: the `### Data model` table has a Fields or Links column beside an `Ontology:` line: remove the column\n"


@pytest.mark.parametrize("handoff", ["| **Project SDD role** | child |\n", "| **Solution root SDD** | ../orders-solution-sdd.md |\n"])
def test_a_listing_in_a_project_sdd_of_a_solution_fails(model, handoff):
    path = sdd(model, role=None)
    path.write_text(path.read_text(encoding="utf-8").replace("| **Status** | ready |\n", "| **Status** | ready |\n" + handoff), encoding="utf-8")
    rc, out = run(path)
    assert rc == 1
    assert out == "FAIL: the `| Object | Fields | Links |` listing is in a project SDD of a solution: remove it; the solution's overview SDD holds the listing\n"


def test_a_project_sdd_of_a_solution_passes_without_a_listing(model):
    assert run(sdd(model, listing=SEE_THE_MODEL, role="child")) == (0, "OK: `### Data model` lists no fields: the solution's overview SDD holds the listing\n")


def test_a_solution_root_that_names_itself_holds_the_listing(model):
    path = sdd(model)
    path.write_text(path.read_text(encoding="utf-8").replace("| **Status** | ready |\n", "| **Status** | ready |\n| **Solution root SDD** | orders-sdd.md |\n"), encoding="utf-8")
    assert run(path)[0] == 0


def test_fields_and_links_columns_fail_in_a_project_sdd_too(model):
    path = sdd(model, listing=SEE_THE_MODEL, role="child")
    path.write_text(path.read_text(encoding="utf-8").replace(SHORT, SEVEN), encoding="utf-8")
    assert run(path) == (1, "FAIL: the `### Data model` table has a Fields or Links column beside an `Ontology:` line: remove the column\n")


@pytest.mark.parametrize("role", ["root", None])
def test_an_ontology_line_and_no_listing_fails_and_names_the_print_command(model, role):
    # a single project's SDD is the only one its readers sign off: `see the model` does not stand in for the listing
    rc, out = run(sdd(model, listing=SEE_THE_MODEL, role=role))
    assert rc == 1
    assert out == ("FAIL: the `### Data model` has an `Ontology:` line and no `| Object | Fields | Links |` listing under its table: "
                   "add the line `Fields and links, copied from the model; the build reads the model:` and, under it, "
                   'the table `node data-model-check.mjs --print "model/schema.ofn" "model/constraints-shapes.ttl"` prints\n')


def test_a_listing_pasted_under_the_objects_table_with_one_blank_line_is_a_table_of_its_own(model):
    # a host that repairs from the FAIL line alone pastes the printed table straight under the objects table
    path = sdd(model, role=None)
    path.write_text(path.read_text(encoding="utf-8").replace("Fields and links, copied from the model; the build reads the model:\n\n", ""), encoding="utf-8")
    assert run(path) == (0, "OK: the fields and links of 3 objects match model/schema.ofn\n")


def test_the_objects_table_rows_are_the_schemas_classes(model):
    path = sdd(model, role=None)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("| Line | UiPath | Intake | Billing | — |\n", "| Order line | UiPath | Intake | Billing | — |\n| Order | UiPath | — | — | — |\n"), encoding="utf-8")
    rc, out = run(path)
    assert rc == 1
    assert out == ("FAIL: objects table row 'Order' is written more than once: keep one\n"
                   "FAIL: objects table row 'Order line' is not a class of model/schema.ofn: remove it, or name the object as the schema names its class\n"
                   "FAIL: no objects table row for the schema's 'Line': add it\n")


def test_an_ontology_line_with_no_objects_table_fails(model):
    path = sdd(model, role=None)
    path.write_text(path.read_text(encoding="utf-8").replace(SHORT, ""), encoding="utf-8")
    rc, out = run(path)
    assert rc == 1
    assert out == ("FAIL: the `### Data model` has an `Ontology:` line and no objects table: "
                   "add `| Object | Source of record | Written by | Read by | Existing |`, one row per class of model/schema.ofn\n")


@pytest.mark.parametrize("ontology", ["Ontology: model/schema.ofn · model/constraints-shapes.ttl", None])
def test_a_source_of_record_or_existing_cell_the_guide_does_not_allow_fails(model, ontology):
    # the cells are checked with and without an ontology: a description in Existing names no tenant entity
    path = sdd(model, listing=LISTING if ontology else None, ontology=ontology, role=None)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("| Order | UiPath | Intake | Billing | — |", "| Order | UiPath Data Fabric | Intake | Billing | ontology object model |")
                    .replace("| Customer | Salesforce | — | Intake | Account |", "| `Customer` | pending (Salesforce) | — | Intake | `Account` |"), encoding="utf-8")
    rc, out = run(path)
    assert rc == 1
    assert out == ("FAIL: 'Order', Source of record 'UiPath Data Fabric': write 'UiPath'\n"
                   "FAIL: 'Order', Existing 'ontology object model': the cell is '—', or the one name of the tenant entity the build reuses\n"
                   "FAIL: 'Customer', Source of record 'pending (Salesforce)': a pending source reads 'pending' alone; a proposed system goes into its Action Required item\n")


def test_a_pending_source_alone_and_an_entity_name_pass(model):
    path = sdd(model, role=None)
    path.write_text(path.read_text(encoding="utf-8").replace("| Customer | Salesforce |", "| Customer | pending |"), encoding="utf-8")
    assert run(path)[0] == 0


def test_a_model_file_the_ontology_line_names_and_is_not_there_fails(model):
    rc, out = run(sdd(model, ontology="Ontology: model/schema.ofn · model/shapes.ttl"))
    assert rc == 1
    assert "'model/shapes.ttl' not found relative to the SDD" in out


def test_no_ontology_line_or_no_section_has_nothing_to_compare(model):
    assert run(sdd(model, listing=None, ontology=None)) == (0, "OK: `### Data model` has no `Ontology:` line: its table holds the fields and links\n")
    plain = model / "plain-sdd.md"
    plain.write_text("# SDD\n\n## 5. Data\n\nNone.\n", encoding="utf-8")
    assert run(plain) == (0, "OK: no `### Data model` section\n")


def test_a_numbered_heading_at_another_level_is_the_section(model):
    assert run(sdd(model, heading="## 5.3 Data model"))[0] == 0


def test_the_eval_fixture_prints_one_row_per_class_with_its_links(tmp_path):
    rc, out = run("--print", FIXTURE / "schema.ofn", FIXTURE / "constraints-shapes.ttl")
    assert rc == 0
    rows = out.strip().splitlines()[2:]
    assert [r.split("|")[1].strip() for r in rows] == ["Event", "Major", "ZipCode", "Attendance", "Budget", "Expense", "Income", "Member"]
    assert "| Attendance | — | link_to_member → Member (to-one), link_to_event → Event (to-one) |" in rows
    assert rows[2].startswith("| ZipCode | zip_code: xsd:decimal (required), type: xsd:string,")


def test_usage_errors_exit_two(tmp_path):
    assert run()[0] == 2
    assert run(tmp_path / "missing-sdd.md")[0] == 2
    assert run("--print")[0] == 2
