"""Unit tests for ``check_extract_document.py``, on ``.flow`` files written to a tmp sandbox."""

import json
import os
import shlex
import sys

import pytest
import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from check_extract_document import BUILT_IN_SHAPES, BUILT_IN_TYPES, EXTRACT_NODE_TYPE, main  # noqa: E402

NODE_ID = "extractInvoice1"
FILE_INPUT = {"id": "invoice", "direction": "in", "type": "file", "triggerNodeId": "start"}
# The built-in field types as extract-document-taxonomy.md's example writes them.
ALL_DEFS = {
    "ft-exact-text": {"title": "Exact Text", "type": ["string", "null"], "format": "verbatim"},
    "ft-inferred-text": {"title": "Inferred Text", "type": ["string", "null"]},
    "ft-date": {"title": "Date", "type": ["string", "null"], "format": "date"},
    "ft-number": {"title": "Number", "type": ["string", "null"], "format": "decimal"},
    "ft-monetary-quantity": {"title": "Monetary Quantity", "type": ["string", "null"], "format": "monetary"},
    "ft-boolean": {"title": "Boolean", "type": ["boolean", "null"]},
}
TAXONOMY_GUIDE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..", "..", "..", "..", "skills", "uipath-maestro-flow", "references", "extract-document-taxonomy.md",
)


def _field(ref, description="Read it from the page."):
    return {"$ref": f"#/$defs/{ref}", "description": description}


def _schema(groups=None, prompt="Extract the invoice.", defs=None):
    if groups is None:
        groups = {
            "Invoice": {
                "description": "The invoice header.",
                "properties": {
                    "Vendor Name": _field("ft-inferred-text"),
                    "Invoice Number": _field("ft-exact-text", "Drop the No. prefix."),
                    "Invoice Date": _field("ft-date"),
                    "Total": _field("ft-monetary-quantity"),
                },
            },
            "Line Items": {
                "description": "One row per line.",
                "type": ["array", "null"],
                "items": {"properties": {"Quantity": _field("ft-number")}},
            },
        }
    return {"prompt": prompt, "outputSchema": {"properties": groups, "$defs": dict(ALL_DEFS) if defs is None else defs}}


def _flow(file_ref="=js:$vars.start.output.invoice", globals_=(FILE_INPUT,), extra_nodes=(), edges=None, schema=None):
    inputs = {"fileRef": file_ref, "schemaDocument": _schema() if schema is None else schema}
    nodes = [
        {"id": "start", "type": "core.trigger.manual"},
        {"id": NODE_ID, "type": EXTRACT_NODE_TYPE, "inputs": inputs},
        *extra_nodes,
    ]
    if edges is None:
        edges = [{"sourceNodeId": "start", "sourcePort": "output", "targetNodeId": NODE_ID, "targetPort": "input"}]
    return {"nodes": nodes, "edges": edges, "variables": {"globals": list(globals_)}}


@pytest.fixture()
def write(tmp_path, monkeypatch):
    proj = tmp_path / "InvoiceReaderSolution" / "InvoiceReader"
    proj.mkdir(parents=True)
    (proj / "project.uiproj").write_text(json.dumps({"ProjectType": "Flow"}))
    monkeypatch.chdir(tmp_path)
    return lambda flow: (proj / "InvoiceReader.flow").write_text(json.dumps(flow))


def _run(*args):
    return main(["--flow-name", "InvoiceReader", *args])


def test_file_ref_to_a_declared_input_passes(write):
    write(_flow())
    assert _run("file-ref") == 0


def test_file_ref_as_js_expression_object_passes(write):
    write(_flow(file_ref={"type": "jsExpression", "expression": "$vars.start.output.invoice"}))
    assert _run("file-ref") == 0


@pytest.mark.parametrize(
    "file_ref, globals_",
    [
        ("=js:$vars.start.output.invoice", ()),
        ("=js:$vars.start.output.invoce", (FILE_INPUT,)),
        ("=js:$vars.start.output.invoice", ({**FILE_INPUT, "type": "string"},)),
        (None, (FILE_INPUT,)),
    ],
    ids=["undeclared", "typo", "not-a-file", "missing"],
)
def test_file_ref_to_no_declared_file_input_fails(write, capsys, file_ref, globals_):
    write(_flow(file_ref=file_ref, globals_=globals_))
    assert _run("file-ref") == 1
    assert "reads no declared file input" in capsys.readouterr().err


def test_edge_in_passes_on_the_named_port(write):
    write(_flow())
    assert _run("edge", "in", "input") == 0
    assert _run("edge", "out", "output") == 1


def test_unwired_node_fails_edge_in(write, capsys):
    write(_flow(edges=[]))
    assert _run("edge", "in", "input") == 1
    assert f"no edge into {NODE_ID}:input (edges: none)" in capsys.readouterr().err


@pytest.mark.parametrize("values", [("sideways", "input"), ("in",), ()])
def test_edge_with_bad_values_is_a_usage_error(write, values):
    write(_flow())
    assert _run("edge", *values) == 2


def test_no_other_ixp_fails_on_a_published_model_node(write, capsys):
    write(_flow(extra_nodes=[{"id": "invoiceModel", "type": "uipath.ixp.invoices"}]))
    assert _run("no-other-ixp") == 1
    assert "invoiceModel (uipath.ixp.invoices)" in capsys.readouterr().err


def test_no_other_ixp_fails_on_a_second_extract_document_node(write):
    write(_flow(extra_nodes=[{"id": "extractInvoice2", "type": EXTRACT_NODE_TYPE}]))
    assert _run("no-other-ixp") == 1


def test_lone_extract_document_node_passes_no_other_ixp(write):
    write(_flow())
    assert _run("no-other-ixp") == 0


def test_flow_without_the_node_fails_every_check(write, capsys):
    write({"nodes": [{"id": "start", "type": "core.trigger.manual"}], "edges": []})
    assert _run("file-ref") == 1
    assert "no Extract document node" in capsys.readouterr().err


def test_other_flow_name_fails(write, capsys):
    write(_flow())
    assert main(["--flow-name", "Other", "file-ref"]) == 1
    assert "no discovered .flow file is named Other.flow" in capsys.readouterr().err


def test_flow_path_ignores_a_backup_of_the_project(write, tmp_path):
    write(_flow())
    backup = tmp_path / "backup" / "InvoiceReaderSolution" / "InvoiceReader"
    backup.mkdir(parents=True)
    (backup / "project.uiproj").write_text(json.dumps({"ProjectType": "Flow"}))
    (backup / "InvoiceReader.flow").write_text(json.dumps(_flow(edges=[])))

    assert main(["--flow", "InvoiceReaderSolution/InvoiceReader/InvoiceReader.flow", "file-ref"]) == 0


def test_missing_flow_path_fails(write, capsys):
    assert main(["--flow", "nowhere/InvoiceReader.flow", "file-ref"]) == 1
    assert "no .flow file at nowhere/InvoiceReader.flow" in capsys.readouterr().err


def _fields(*entries, only=False):
    return _run("fields", *(["--only"] if only else []), json.dumps(list(entries)))


STRAY_DATE = {"G": {"description": "d", "properties": {
    "Invoice Date": _field("ft-inferred-text"),
    "Due Date": _field("ft-date"),
    "Vendor Name": _field("ft-inferred-text", "Drop the No. prefix."),
    "Invoice Number": _field("ft-exact-text"),
}}}


def test_fields_pass_when_every_entry_fits_a_field(write, capsys):
    write(_flow())
    assert _fields(
        {"name_matches": "vendor"},
        {"name_matches": "number", "type": "ft-exact-text", "instructions_matches": "prefix"},
        {"name_matches": "invoice date", "type": "ft-date"},
        {"name": "Total", "type": "ft-monetary-quantity", "instructions_matches": "page"},
        {"name_matches": "QUANT|qty", "type": "ft-number"},
    ) == 0
    assert "OK: fields" in capsys.readouterr().out


@pytest.mark.parametrize("entry", [
    {"type": "ft-boolean"}, {"instructions_matches": "IBAN"}, {"name_matches": "iban"}, {"name": "Vendor"}, {"id": "x"},
])
def test_any_single_key_is_checked(write, entry):
    write(_flow())
    assert _fields(entry) == 1


def test_type_and_instructions_are_checked_on_the_named_field(write, capsys):
    write(_flow(schema=_schema(STRAY_DATE)))
    assert _fields({"type": "ft-date"}) == 0
    assert _fields({"instructions_matches": "prefix"}) == 0
    assert _fields({"name_matches": "number", "instructions_matches": "prefix"}) == 1
    assert _fields({"name_matches": "invoice date", "type": "ft-date"}) == 1
    err = capsys.readouterr().err
    assert 'no field left fits {"name_matches": "invoice date", "type": "ft-date"}' in err
    assert "'G > Invoice Date' ft-inferred-text" in err


def test_one_field_cannot_answer_two_entries(write, capsys):
    write(_flow(schema=_schema({"Invoice": {"description": "d", "properties": {
        "Vendor ID": _field("ft-exact-text"),
        "Invoice Date": _field("ft-date"),
        "Total": _field("ft-monetary-quantity"),
    }}})))
    vendor, number = {"name_matches": "vendor|supplier|seller"}, {"name_matches": "number|(^|[^a-z])(no|id)([^a-z]|$)|#"}
    assert _fields(vendor) == 0 and _fields(number) == 0
    assert _fields(vendor, number) == 1
    assert 'no field left fits {"name_matches": "number|' in capsys.readouterr().err


def test_only_counts_claimed_fields(write, capsys):
    write(_flow(schema=_schema({"G": {"description": "d", "properties": {
        "Vendor Name": _field("ft-inferred-text"),
        "Vendor ID": _field("ft-exact-text"),
    }}})))
    assert _fields({"name_matches": "vendor"}, only=True) == 1
    assert "'G > Vendor ID' is a field no entry asks for" in capsys.readouterr().err


def test_every_missing_entry_is_reported(write, capsys):
    write(_flow())
    assert _fields({"name_matches": "vendor"}, {"name_matches": "iban"}, {"type": "ft-boolean"}) == 1
    err = capsys.readouterr().err
    assert '"iban"' in err and '"ft-boolean"' in err and 'fits {"name_matches": "vendor"}' not in err
    assert "Line Items > Quantity" in err


def test_name_is_an_exact_match(write):
    write(_flow())
    assert _fields({"name": "Total"}) == 0
    assert _fields({"name": "total"}) == 1
    assert _fields({"name": "Tot"}) == 1
    assert _fields({"name_matches": "tot"}) == 0


def test_group_is_an_exact_match_and_group_matches_a_pattern(write):
    write(_flow())
    assert _fields({"name": "Total", "group": "Invoice"}) == 0
    assert _fields({"name": "Total", "group": "Line Items"}) == 1
    assert _fields({"name": "Quantity", "group_matches": "^line"}) == 0
    assert _fields({"name": "Quantity", "group_matches": "^Invoice > "}) == 1


def test_repeats_says_whether_the_group_is_a_table(write):
    write(_flow())
    assert _fields({"name": "Quantity", "repeats": True}) == 0
    assert _fields({"name": "Total", "repeats": False}) == 0
    assert _fields({"name": "Total", "repeats": True}) == 1
    assert _fields({"name": "Quantity", "repeats": False}) == 1


def test_instructions_is_an_exact_match(write):
    write(_flow())
    assert _fields({"name": "Invoice Number", "instructions": "Drop the No. prefix."}) == 0
    assert _fields({"name": "Invoice Number", "instructions": "Drop the No. prefix"}) == 1
    assert _fields({"name": "Invoice Number", "instructions": "drop the no. prefix."}) == 1


FIX_REJECTED_TASK = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "extract-document", "fix_rejected_taxonomy", "fix_rejected_taxonomy.yaml"
)


def _hatch_spec():
    with open(FIX_REJECTED_TASK, encoding="utf-8") as f:
        command = yaml.safe_load(f)["success_criteria"][0]["command"]
    return next(s for s in json.loads(shlex.split(command)[-1]) if s.get("name_matches") == "hatch")


# fix_rejected_taxonomy: the shortened year-of-hatch field keeps the user's sentence as its own sentence, before or after the words cut from its name.
@pytest.mark.parametrize("instructions, code", [
    ("The year the bird hatched, as printed in the year of hatch box.", 0),
    ("Year in which the bird hatched, as printed in the year of hatch box. The year the bird hatched.", 0),
    ("The year of hatch as printed in the year of hatch box.", 1),
    ("Not the year the bird hatched; the year it was ringed.", 1),
    ("Do not use: The year the bird hatched.", 1),
])
def test_hatch_instructions_keep_the_user_sentence_anywhere(write, instructions, code):
    write(_flow(schema=_schema({"Bird": {"description": "d", "properties": {
        "Year of Hatch": _field("ft-number", instructions),
    }}})))
    assert _fields(_hatch_spec()) == code


def test_id_is_checked_on_the_named_field(write, capsys):
    write(_flow(schema=_schema({"Invoice": {"description": "d", "properties": {
        "Total Amount": {**_field("ft-monetary-quantity"), "x-uipath-field-id": "id-total"},
        "Vendor Name": {**_field("ft-inferred-text"), "x-uipath-field-id": "id-vendor"},
    }}})))
    assert _fields({"name": "Total Amount", "id": "id-total"}) == 0
    assert _fields({"name": "Total Amount", "id": "id-vendor"}) == 1
    assert "'Invoice > Total Amount' ft-monetary-quantity id id-total" in capsys.readouterr().err


def test_only_fails_on_a_field_no_entry_asks_for(write, capsys):
    write(_flow())
    every = [{"name_matches": n} for n in ("vendor", "number", "date", "total", "quantity")]
    assert _fields(*every, only=True) == 0
    assert _fields(*every[:4], only=True) == 1
    assert "'Line Items > Quantity' is a field no entry asks for" in capsys.readouterr().err


@pytest.mark.parametrize("value", [
    "vendor", "[]", "{}", "[{}]", '[{"label": "x"}]', '[{"name": 1}]', '[{"name_matches": "("}]',
    '[{"id": true}]', '[{"instructions_matches": "["}]', '[{"group_matches": "("}]', '[{"repeats": "yes"}]',
    '[{"group": "Invoice", "table": true}]',
])
def test_malformed_fields_value_is_a_usage_error(write, value):
    write(_flow())
    assert _run("fields", value) == 2


def test_fields_takes_one_value(write):
    write(_flow())
    assert _run("fields", '[{"name": "a"}]', '[{"name": "b"}]') == 2


def test_has_instructions_names_each_gap(write, capsys):
    write(_flow(schema=_schema({"G": {"properties": {"Total": {"$ref": "#/$defs/ft-number"}}}}, prompt="")))
    assert _run("has-instructions") == 1
    err = capsys.readouterr().err
    assert "overall prompt is empty" in err
    assert "group 'G' has no description" in err
    assert "field 'G > Total' has no description" in err


def test_has_instructions_passes_a_fully_instructed_taxonomy(write):
    write(_flow())
    assert _run("has-instructions") == 0


def test_defs(write, capsys):
    write(_flow())
    assert _run("defs") == 0
    write(_flow(schema=_schema(defs={"ft-date": {}})))
    assert _run("defs") == 1
    assert "$defs is missing ft-boolean" in capsys.readouterr().err


def test_defs_only_refuses_any_other_type(write, capsys):
    write(_flow(schema=_schema(defs={**ALL_DEFS, "ft-text": {}})))
    assert _run("defs") == 0
    assert _run("defs", "--only") == 1
    assert "$defs also has ft-text" in capsys.readouterr().err


def test_defs_with_keys_needs_each_key(write, capsys):
    write(_flow(schema=_schema(defs={**ALL_DEFS, "ft-tier": {}})))
    assert _run("defs", "ft-tier") == 0
    assert _run("defs", "ft-tier", "ft-rate") == 1
    assert "$defs is missing ft-rate" in capsys.readouterr().err


def test_defs_only_with_keys_allows_just_those_keys(write, capsys):
    write(_flow(schema=_schema(defs={**ALL_DEFS, "ft-tier": {}, "ft-paperless": {}})))
    assert _run("defs", "--only", "ft-tier", "ft-paperless") == 0
    assert _run("defs", "--only", "ft-tier", "ft-boolean", "ft-paperless") == 0
    assert _run("defs", "--only", "ft-tier") == 1
    assert "$defs also has ft-paperless, which is not a built-in field type or a listed key" in (
        capsys.readouterr().err
    )


def test_defs_refuses_a_key_given_twice(write):
    write(_flow(schema=_schema(defs={**ALL_DEFS, "ft-tier": {}})))
    assert _run("defs", "ft-tier", "ft-tier") == 2


def test_built_in_shapes_match_the_taxonomy_guide():
    with open(TAXONOMY_GUIDE, encoding="utf-8") as f:
        example = f.read().split("```json", 1)[1].split("```", 1)[0]
    defs = json.loads(example)["outputSchema"]["$defs"]
    assert {k: (tuple(v["type"]), v.get("format")) for k, v in defs.items()} == BUILT_IN_SHAPES
    assert defs == ALL_DEFS


@pytest.mark.parametrize(
    ("key", "entry", "messages"),
    [
        (
            "ft-boolean",
            {"title": "Boolean", "type": ["string", "null"], "enum": ["Yes", "No", None]},
            [
                '$defs ft-boolean has type ["string", "null"], not ["boolean", "null"]',
                '$defs ft-boolean has an enum ["Yes", "No", null]; a built-in field type has none',
            ],
        ),
        ("ft-boolean", {"type": ["string", "null"]}, ['$defs ft-boolean has type ["string", "null"], not ["boolean", "null"]']),
        ("ft-exact-text", {"title": "Exact Text", "type": ["string", "null"]}, ['$defs ft-exact-text has format none, not "verbatim"']),
        (
            "ft-inferred-text",
            {"title": "Inferred Text", "type": ["string", "null"], "format": "verbatim"},
            ['$defs ft-inferred-text has format "verbatim", not none'],
        ),
        ("ft-date", {"title": "Date", "type": "string", "format": "date"}, ['$defs ft-date has type "string", not ["string", "null"]']),
        ("ft-number", [], ["$defs ft-number is [], not an object"]),
    ],
    ids=["boolean-as-choice", "boolean-as-string", "exact-text-without-format", "inferred-text-with-format",
         "date-not-nullable", "number-not-an-object"],
)
def test_defs_fails_a_redefined_built_in(write, capsys, key, entry, messages):
    write(_flow(schema=_schema(defs={**ALL_DEFS, key: entry})))
    assert _run("defs") == 1
    err = capsys.readouterr().err
    for message in messages:
        assert message in err
    assert _run("defs", "--only") == 1


def test_defs_ignores_the_order_of_a_built_in_type_list(write):
    write(_flow(schema=_schema(defs={**ALL_DEFS, "ft-boolean": {"title": "Boolean", "type": ["null", "boolean"]}})))
    assert _run("defs", "--only") == 0


TIER_ENUM = ["Home", "Shop", "Plant", None]


def _choice_schema(tier_ref="ft-tier", tier_def=None, extra_groups=None):
    """A taxonomy with one Choice field, Tier, and a plain field typed by a built-in type."""
    groups = {
        "bill": {
            "description": "The bill.",
            "properties": {"Tier": _field(tier_ref), "Account": _field("ft-exact-text")},
        },
        **(extra_groups or {}),
    }
    if tier_def is None:
        tier_def = {"title": "Tier", "type": ["string", "null"], "enum": TIER_ENUM}
    return _schema(groups=groups, defs={**ALL_DEFS, "ft-tier": tier_def})


def _choice(**entry):
    return json.dumps([{"name": "Tier", "enum": TIER_ENUM, **entry}])


def test_choice_passes_the_exact_enum_with_title_key_and_group(write, capsys):
    write(_flow(schema=_choice_schema()))
    assert _run("choice", _choice()) == 0
    assert _run("choice", _choice(title="Tier", key="ft-tier", group="bill")) == 0
    assert "OK: choice" in capsys.readouterr().out


@pytest.mark.parametrize(
    "enum",
    [
        ["Shop", "Home", "Plant", None],
        ["Home", "Shop", "Plant"],
        ["Home", "Shop", "Plant", "Other", None],
        ["Home", "Shop", "Factory", None],
        [None, "Home", "Shop", "Plant"],
    ],
    ids=["reordered", "no-null", "extra-class", "renamed-class", "null-first"],
)
def test_choice_fails_any_other_enum(write, capsys, enum):
    write(_flow(schema=_choice_schema(tier_def={"title": "Tier", "type": ["string", "null"], "enum": enum})))
    assert _run("choice", _choice()) == 1
    err = capsys.readouterr().err
    assert f"$defs ft-tier has enum {json.dumps(enum)}, not {json.dumps(TIER_ENUM)}" in err


def test_choice_fails_a_field_typed_by_a_built_in_type(write, capsys):
    write(_flow(schema=_choice_schema(tier_ref="ft-inferred-text")))
    assert _run("choice", _choice()) == 1
    assert "'bill > Tier' is typed ft-inferred-text, a built-in field type, not a Choice" in capsys.readouterr().err


def test_choice_fails_a_ref_to_no_defs_entry(write, capsys):
    write(_flow(schema=_choice_schema(tier_ref="ft-tiers")))
    assert _run("choice", _choice()) == 1
    assert "'bill > Tier' has $ref \"#/$defs/ft-tiers\", which names no $defs entry" in capsys.readouterr().err


def test_choice_names_a_wrong_title_and_key(write, capsys):
    write(_flow(schema=_choice_schema()))
    assert _run("choice", _choice(title="Tariff", key="ft-tariff")) == 1
    err = capsys.readouterr().err
    assert "'bill > Tier' uses $defs key ft-tier, not ft-tariff" in err
    assert '$defs ft-tier has title "Tier", not "Tariff"' in err


def test_choice_fails_a_missing_field_or_one_in_another_group(write, capsys):
    write(_flow(schema=_choice_schema()))
    assert _run("choice", json.dumps([{"name": "Rate", "enum": TIER_ENUM}])) == 1
    assert "'Rate' names no field" in capsys.readouterr().err
    assert _run("choice", _choice(group="bill > Items")) == 1
    assert "'bill > Items > Tier' names no field" in capsys.readouterr().err


def test_choice_asks_for_a_group_when_two_fields_share_the_name(write, capsys):
    second = {"bill (2)": {"description": "More.", "properties": {"Tier": _field("ft-tier")}}}
    write(_flow(schema=_choice_schema(extra_groups=second)))
    assert _run("choice", _choice()) == 1
    assert "'Tier' names 2 fields; give its group" in capsys.readouterr().err
    assert _run("choice", _choice(group="bill (2)")) == 0


@pytest.mark.parametrize(
    "value",
    [
        "not json",
        "[]",
        '{"name": "Tier", "enum": ["Home", null]}',
        '[{"enum": ["Home", null]}]',
        '[{"name": "Tier"}]',
        '[{"name": "Tier", "enum": []}]',
        '[{"name": "Tier", "enum": ["Home", 3]}]',
        '[{"name": "Tier", "enum": ["Home", null], "title": 1}]',
        '[{"name": "Tier", "enum": ["Home", null], "type": "ft-tier"}]',
    ],
    ids=["not-json", "empty", "object", "no-name", "no-enum", "empty-enum", "number-in-enum", "number-title", "unknown-key"],
)
def test_malformed_choice_value_is_a_usage_error(write, value):
    write(_flow(schema=_choice_schema()))
    assert _run("choice", value) == 2


def test_choice_takes_one_value(write):
    write(_flow(schema=_choice_schema()))
    assert _run("choice") == 2
    assert _run("choice", _choice(), _choice()) == 2


DU_MIGRATION_TASK = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "extract-document", "du_modern_migration", "du_modern_migration.yaml"
)


def test_prompt_passes_the_exact_text(write):
    write(_flow())
    assert _run("prompt", "Extract the invoice.") == 0


def test_prompt_fails_any_other_text(write, capsys):
    write(_flow())
    assert _run("prompt", "Extract the invoice") == 1
    assert 'the prompt is "Extract the invoice.", not "Extract the invoice"' in capsys.readouterr().err


@pytest.mark.parametrize("values", [[], ["one", "two"]], ids=["none", "two"])
def test_prompt_takes_one_value(write, values):
    write(_flow())
    assert _run("prompt", *values) == 2


def test_group_passes_its_description_and_kind(write):
    write(_flow())
    assert (
        _run(
            "group",
            '[{"key": "Invoice", "description": "The invoice header.", "repeats": false},'
            ' {"key": "Line Items", "repeats": true}]',
        )
        == 0
    )


def test_group_names_a_wrong_description_a_wrong_kind_and_a_missing_group(write, capsys):
    write(_flow())
    assert (
        _run(
            "group",
            '[{"key": "Invoice", "description": "The invoice."}, {"key": "Line Items", "repeats": false},'
            ' {"key": "Taxes", "repeats": true}]',
        )
        == 1
    )
    err = capsys.readouterr().err
    assert 'group "Invoice" has description "The invoice header.", not "The invoice."' in err
    assert 'group "Line Items" is a table' in err
    assert 'no group "Taxes" (groups: ["Invoice", "Line Items"])' in err


@pytest.mark.parametrize(
    "value",
    [
        "{",
        "[]",
        '{"key": "Invoice"}',
        '[{"key": "Invoice"}]',
        '[{"description": "x"}]',
        '[{"key": "Invoice", "repeats": "no"}]',
        '[{"key": "Invoice", "name": "x"}]',
    ],
    ids=["not-json", "empty", "object", "key-only", "no-key", "string-repeats", "unknown-key"],
)
def test_malformed_group_value_is_a_usage_error(write, value):
    write(_flow())
    assert _run("group", value) == 2


def test_order_passes_groups_and_fields_in_the_listed_order(write):
    write(_flow())
    assert (
        _run("order", '{"groups": ["Invoice", "Line Items"], "fields": {"Invoice": ["Vendor Name", "Total"]}}') == 0
    )


def test_order_fails_groups_out_of_order(write, capsys):
    write(_flow())
    assert _run("order", '{"groups": ["Line Items", "Invoice"]}') == 1
    assert 'the groups come in the order ["Invoice", "Line Items"], not ["Line Items", "Invoice"]' in (
        capsys.readouterr().err
    )


def test_order_fails_fields_out_of_order_and_names_a_missing_one(write, capsys):
    write(_flow())
    assert (
        _run("order", '{"fields": {"Invoice": ["Total", "Vendor Name"], "Line Items": ["Quantity", "Price"]}}') == 1
    )
    err = capsys.readouterr().err
    assert 'the fields of "Invoice" come in the order ["Vendor Name", "Total"], not ["Total", "Vendor Name"]' in err
    assert 'the fields of "Line Items" do not include ["Price"]' in err


def test_order_names_a_missing_group(write, capsys):
    write(_flow())
    assert _run("order", '{"fields": {"Taxes": ["Rate"]}}') == 1
    assert 'no group "Taxes"' in capsys.readouterr().err


@pytest.mark.parametrize(
    "value",
    [
        "{",
        "{}",
        '["Invoice"]',
        '{"groups": []}',
        '{"groups": "Invoice"}',
        '{"fields": {"Invoice": []}}',
        '{"rows": []}',
    ],
    ids=["not-json", "empty", "array", "empty-groups", "string-groups", "empty-fields", "unknown-key"],
)
def test_malformed_order_value_is_a_usage_error(write, value):
    write(_flow())
    assert _run("order", value) == 2


def _returning_flow(name="invoiceData", expression=f"$vars.{NODE_ID}.output.result.output"):
    flow = _flow()
    flow["nodes"].append(
        {
            "id": "end",
            "type": "core.control.end",
            "outputs": {name: {"source": {"type": "jsExpression", "expression": expression}}},
        }
    )
    return flow


def test_output_passes_when_an_end_node_returns_the_result_by_that_name(write):
    write(_returning_flow())
    assert _run("output", "invoiceData") == 0


@pytest.mark.parametrize(
    "flow",
    [_returning_flow(name="data"), _returning_flow(expression=f"$vars.{NODE_ID}.output"), _flow()],
    ids=["other-name", "other-source", "no-end-node"],
)
def test_output_fails_another_name_another_source_or_no_end_node(write, capsys, flow):
    write(flow)
    assert _run("output", "invoiceData") == 1
    assert f"no End node returns $vars.{NODE_ID}.output.result.output as invoiceData" in capsys.readouterr().err


@pytest.mark.parametrize("values", [[], ["a", "b"]], ids=["none", "two"])
def test_output_takes_one_name(write, values):
    write(_returning_flow())
    assert _run("output", *values) == 2


def test_file_ref_with_a_name_checks_the_input_id(write, capsys):
    write(_flow())
    assert _run("file-ref", "invoice") == 0
    assert _run("file-ref", "document") == 1
    assert "reads no declared file input named document" in capsys.readouterr().err
    assert _run("file-ref", "invoice", "document") == 2


def test_negative_lookahead_needs_dotall_to_see_past_a_line_break(write):
    phone = _field("ft-exact-text", "The phone.\nAs printed.")
    write(_flow(schema=_schema(groups={"Invoice": {"properties": {"Phone": phone}}})))
    assert _run("fields", '[{"name": "Phone", "instructions_matches": "^(?!.*As printed)"}]') == 0
    assert _run("fields", '[{"name": "Phone", "instructions_matches": "(?s)^(?!.*As printed)"}]') == 1


def test_du_migration_negative_lookaheads_span_lines():
    with open(DU_MIGRATION_TASK, encoding="utf-8") as f:
        commands = [c.get("command", "") for c in yaml.safe_load(f)["success_criteria"]]
    patterns = [
        entry["instructions_matches"]
        for words in map(shlex.split, commands)
        if "fields" in words
        for entry in json.loads(words[-1])
        if "(?!" in entry.get("instructions_matches", "")
    ]
    assert patterns
    assert [p for p in patterns if not p.startswith("(?s)")] == []


def test_only_applies_to_fields_and_defs(write):
    write(_flow())
    assert _run("has-instructions", "--only") == 2
    assert _run("choice", "--only", _choice()) == 2


def test_checks_without_values_refuse_them(write):
    write(_flow())
    assert _run("has-instructions", "extra") == 2


def _seeded_schema():
    """A taxonomy shaped like the InvoiceReader fixture: ids, required lists, config."""
    schema = _schema()
    schema["config"] = {"model": {"family": "gemini"}}
    invoice = schema["outputSchema"]["properties"]["Invoice"]
    invoice["x-uipath-field-group-id"] = "id-group"
    invoice["required"] = list(invoice["properties"])
    for n, field in enumerate(invoice["properties"].values()):
        field["x-uipath-field-id"] = f"id-{n}"
    return schema


def _rename(schema, old, new):
    invoice = schema["outputSchema"]["properties"]["Invoice"]
    invoice["properties"] = {new if k == old else k: v for k, v in invoice["properties"].items()}
    invoice["required"] = [new if k == old else k for k in invoice["required"]]
    return schema


@pytest.fixture()
def original(tmp_path):
    path = tmp_path / "original.flow"
    path.write_text(json.dumps(_flow(schema=_seeded_schema())))
    return str(path)


def test_unchanged_passes_the_same_taxonomy(write, original):
    write(_flow(schema=_seeded_schema()))
    assert _run("unchanged", original) == 0


def test_unchanged_passes_only_the_requested_rename(write, original):
    write(_flow(schema=_rename(_seeded_schema(), "Total", "Total Amount")))
    assert _run("unchanged", original, "Total=Total Amount") == 0
    assert _run("unchanged", original) == 1


def test_unchanged_ignores_the_order_of_required(write, original):
    schema = _seeded_schema()
    schema["outputSchema"]["properties"]["Invoice"]["required"].reverse()
    write(_flow(schema=schema))
    assert _run("unchanged", original) == 0


def _change_prompt(schema):
    schema["prompt"] = "Extract everything."


def _change_type(schema):
    schema["outputSchema"]["properties"]["Invoice"]["properties"]["Total Amount"]["$ref"] = "#/$defs/ft-number"


def _change_instructions(schema):
    schema["outputSchema"]["properties"]["Invoice"]["properties"]["Vendor Name"]["description"] = "The vendor."


def _rename_group_and_drop_its_id(schema):
    groups = schema["outputSchema"]["properties"]
    header = groups.pop("Invoice")
    del header["x-uipath-field-group-id"]
    groups["Header"] = header


def _drop_field_id(schema):
    del schema["outputSchema"]["properties"]["Invoice"]["properties"]["Total Amount"]["x-uipath-field-id"]


def _change_config(schema):
    schema["config"]["model"]["family"] = "gpt"


def _add_def(schema):
    schema["outputSchema"]["$defs"]["ft-text"] = {}


@pytest.mark.parametrize("change, named", [
    (_change_prompt, "prompt was"),
    (_change_type, "Total Amount.$ref was"),
    (_change_instructions, "Vendor Name.description was"),
    (_rename_group_and_drop_its_id, "outputSchema.properties.Invoice was dropped"),
    (_drop_field_id, "Total Amount.x-uipath-field-id was dropped"),
    (_change_config, "config.model.family was"),
    (_add_def, "$defs.ft-text was added"),
])
def test_unchanged_names_each_other_change(write, original, capsys, change, named):
    schema = _rename(_seeded_schema(), "Total", "Total Amount")
    change(schema)
    write(_flow(schema=schema))
    assert _run("unchanged", original, "Total=Total Amount") == 1
    assert named in capsys.readouterr().err


def test_unchanged_rename_of_a_field_the_original_lacks_fails(write, original, capsys):
    write(_flow(schema=_seeded_schema()))
    assert _run("unchanged", original, "Grand Total=Total Amount") == 1
    assert "the original taxonomy has no field named 'Grand Total'" in capsys.readouterr().err


@pytest.mark.parametrize("values", [(), ("orig.flow", "Total"), ("orig.flow", "=Total Amount")])
def test_unchanged_with_bad_values_is_a_usage_error(write, values):
    write(_flow())
    assert _run("unchanged", *values) == 2


def _grow(schema):
    """What add_line_items asks for: a header field and a nested table, with a broader prompt.

    The table's Unit column takes a Choice, the one field type the guide has the agent add.
    """
    schema["prompt"] = "Extract the invoice header and every line item."
    groups = schema["outputSchema"]["properties"]
    groups["Invoice"]["properties"]["PO Number"] = _field("ft-exact-text")
    groups["Invoice"]["required"].append("PO Number")
    groups["Invoice > Lines"] = {
        "type": "array",
        "description": "One entry per line.",
        "items": {"properties": {"Amount": _field("ft-monetary-quantity"), "Unit": _field("ft-unit")}},
    }
    schema["outputSchema"]["required"] = ["Invoice", "Invoice > Lines"]
    schema["outputSchema"]["$defs"]["ft-unit"] = {"title": "Unit", "type": ["string", "null"], "enum": ["pcs", "kg"]}
    return schema


def test_extends_passes_the_same_taxonomy_and_one_that_only_adds(write, original):
    write(_flow(schema=_seeded_schema()))
    assert _run("extends", original) == 0
    write(_flow(schema=_grow(_seeded_schema())))
    assert _run("extends", original) == 0
    assert _run("unchanged", original) == 1


def _drop_required(schema):
    schema["outputSchema"]["properties"]["Invoice"]["required"].remove("Total")


def _drop_group(schema):
    del schema["outputSchema"]["properties"]["Line Items"]


def _drop_def(schema):
    del schema["outputSchema"]["$defs"]["ft-boolean"]


def _change_def(schema):
    schema["outputSchema"]["$defs"]["ft-date"]["title"] = "Day"


@pytest.mark.parametrize("change, named", [
    (lambda s: _change_type(_rename(s, "Total", "Total Amount")), "Invoice.properties.Total was dropped"),
    (lambda s: s["outputSchema"]["properties"]["Invoice"]["properties"]["Total"].update(description="x"),
     "Total.description was"),
    (lambda s: s["outputSchema"]["properties"]["Invoice"]["properties"]["Total"].pop("x-uipath-field-id"),
     "Total.x-uipath-field-id was dropped"),
    (_rename_group_and_drop_its_id, "outputSchema.properties.Invoice was dropped"),
    (_drop_group, "outputSchema.properties.Line Items was dropped"),
    (_drop_required, 'Invoice.required lost ["Total"]'),
    (_change_config, "config.model.family was"),
    (_change_def, "$defs.ft-date.title was"),
    (_drop_def, "$defs.ft-boolean was dropped"),
])
def test_extends_names_each_change_to_what_was_there(write, original, capsys, change, named):
    schema = _grow(_seeded_schema())
    change(schema)
    write(_flow(schema=schema))
    assert _run("extends", original) == 1
    assert named in capsys.readouterr().err


@pytest.mark.parametrize("values", [(), ("orig.flow", "Total=Total Amount")])
def test_extends_with_bad_values_is_a_usage_error(write, values):
    write(_flow())
    assert _run("extends", *values) == 2


TARGET_ID = "extractCreditNote1"


def _two_node_flow(target_schema):
    """The source node holds the seeded taxonomy; the target node is the one under test."""
    target = {"id": TARGET_ID, "type": EXTRACT_NODE_TYPE, "inputs": {"schemaDocument": target_schema}}
    return _flow(schema=_seeded_schema(), extra_nodes=[target])


def _copy(schema):
    """What a copy through ``nodes schema set`` leaves: new ids and the target's own config."""
    schema = json.loads(json.dumps(schema).replace('"id-', '"new-id-'))
    schema["config"] = {"model": {"family": "gpt"}}
    return schema


def _run_on_target(*args):
    return main(["--flow-name", "InvoiceReader", "--node-id", TARGET_ID, *args])


def test_node_id_selects_the_node_under_test(write, capsys):
    write(_two_node_flow(_schema(groups={}, prompt="")))
    assert _run("has-instructions") == 0
    assert _run_on_target("has-instructions") == 1
    assert "the overall prompt is empty" in capsys.readouterr().err


def test_node_id_naming_no_extract_document_node_fails(write, capsys):
    write(_flow())
    assert main(["--flow-name", "InvoiceReader", "--node-id", "start", "has-instructions"]) == 1
    assert "no Extract document node start" in capsys.readouterr().err


def test_node_id_selects_the_same_node_in_the_original(write, tmp_path):
    flow = _two_node_flow(_schema(groups={}, prompt="Extract the credit note."))
    path = tmp_path / "two_node_original.flow"
    path.write_text(json.dumps(flow))
    write(flow)
    assert _run_on_target("unchanged", str(path)) == 0
    assert _run_on_target("extends", str(path)) == 0


def test_copies_passes_a_copy_with_other_ids_and_config(write, original):
    write(_two_node_flow(_copy(_seeded_schema())))
    assert _run_on_target("copies", original, NODE_ID) == 0


def test_copies_passes_a_copy_that_kept_the_source_ids(write, original):
    write(_two_node_flow(_seeded_schema()))
    assert _run_on_target("copies", original, NODE_ID) == 0


def _add_choice_values(schema):
    schema["outputSchema"]["$defs"]["ft-date"]["enum"] = ["2026"]


@pytest.mark.parametrize("change, named", [
    (_change_prompt, "prompt was"),
    (lambda s: _rename(s, "Total", "Total Amount"), "Invoice.properties.Total was dropped"),
    (lambda s: s["outputSchema"]["properties"]["Invoice"]["properties"]["Total"].update({"$ref": "#/$defs/ft-number"}),
     "Total.$ref was"),
    (_change_instructions, "Vendor Name.description was"),
    (_drop_group, "outputSchema.properties.Line Items was dropped"),
    (_drop_def, "$defs.ft-boolean was dropped"),
    (_add_choice_values, "$defs.ft-date.enum was added"),
])
def test_copies_names_each_difference_from_the_source(write, original, capsys, change, named):
    schema = _copy(_seeded_schema())
    change(schema)
    write(_two_node_flow(schema))
    assert _run_on_target("copies", original, NODE_ID) == 1
    assert named in capsys.readouterr().err


def test_copies_fails_an_empty_target(write, original, capsys):
    write(_two_node_flow(_schema(groups={}, prompt="")))
    assert _run_on_target("copies", original, NODE_ID) == 1
    assert "outputSchema.properties.Invoice was dropped" in capsys.readouterr().err


def test_copies_of_a_source_the_original_lacks_fails(write, original, capsys):
    write(_two_node_flow(_seeded_schema()))
    assert _run_on_target("copies", original, "extractReceipt1") == 1
    assert "no Extract document node extractReceipt1 in the original" in capsys.readouterr().err


@pytest.mark.parametrize("values", [(), ("orig.flow",), ("orig.flow", NODE_ID, "extra")])
def test_copies_with_bad_values_is_a_usage_error(write, values):
    write(_flow())
    assert _run("copies", *values) == 2


PROCESSOR_KEY = "5d0b6e3c-2f4a-4c1e-9a7b-8e6f1d2c3b4a"


def _keyed_flow(key=PROCESSOR_KEY):
    flow = _flow()
    flow["nodes"][1]["inputs"]["processorKey"] = key
    return flow


@pytest.fixture()
def solution(tmp_path):
    """The flow's solution root, holding a .uipx, and a writer for its idpProcessor resources."""
    root = tmp_path / "InvoiceReaderSolution"
    root.mkdir(exist_ok=True)
    (root / "InvoiceReaderSolution.uipx").write_text("{}")
    extraction = root / "resources" / "solution_folder" / "idpProcessor" / "extraction"

    def write_resource(key, kind="idpProcessor", name="Extract Invoice"):
        extraction.mkdir(parents=True, exist_ok=True)
        (extraction / f"{name}.json").write_text(json.dumps({"resource": {"name": name, "kind": kind, "key": key}}))

    return write_resource


@pytest.mark.parametrize("kind", ["idpProcessor", "IdpProcessor"])
def test_processor_passes_a_key_the_solution_holds(write, solution, kind):
    write(_keyed_flow())
    solution(PROCESSOR_KEY, kind=kind)
    assert _run("processor") == 0


@pytest.mark.parametrize(
    "key, named",
    [
        (None, "inputs.processorKey is null, not a GUID"),
        ("", 'inputs.processorKey is "", not a GUID'),
        ("not-a-guid", 'inputs.processorKey is "not-a-guid", not a GUID'),
    ],
)
def test_processor_fails_a_node_without_a_key(write, solution, capsys, key, named):
    write(_flow() if key is None else _keyed_flow(key))
    solution(PROCESSOR_KEY)
    assert _run("processor") == 1
    assert named in capsys.readouterr().err


def test_processor_names_the_keys_the_solution_holds_instead(write, solution, capsys):
    write(_keyed_flow())
    solution("0f1e2d3c-4b5a-4968-8776-655443322110")
    assert _run("processor") == 1
    assert "idpProcessor keys: 0f1e2d3c-4b5a-4968-8776-655443322110" in capsys.readouterr().err


def test_processor_ignores_a_resource_of_another_kind(write, solution, capsys):
    write(_keyed_flow())
    solution(PROCESSOR_KEY, kind="process")
    assert _run("processor") == 1
    assert "idpProcessor keys: none" in capsys.readouterr().err


def test_processor_passes_a_keyed_flow_outside_a_solution(write):
    write(_keyed_flow())
    assert _run("processor") == 0


def test_processor_fails_a_keyless_flow_outside_a_solution(write, capsys):
    write(_keyed_flow(None))
    assert _run("processor") == 1
    assert "not a GUID" in capsys.readouterr().err


def test_processor_takes_no_values(write):
    write(_keyed_flow())
    assert _run("processor", "extra") == 2


def _configured_flow(**settings):
    flow = _flow()
    flow["nodes"][1]["inputs"]["modelConfig"] = settings
    return flow


def test_model_config_passes_when_every_named_setting_has_its_value(write):
    write(_configured_flow(model_version="gpt-6-luna", attribution_method="word_ids", input_config="none"))
    assert _run("model-config", '{"model_version": "gpt-6-luna", "attribution_method": "word_ids"}') == 0


def test_model_config_names_each_setting_with_another_value(write, capsys):
    write(_configured_flow(model_version="gemini_2_5_flash"))
    assert _run("model-config", '{"model_version": "gpt-6-luna", "attribution_method": "table_heuristic"}') == 1
    assert (
        'inputs.modelConfig: model_version is "gemini_2_5_flash", not "gpt-6-luna"; '
        'attribution_method is null, not "table_heuristic"'
    ) in capsys.readouterr().err


def test_model_config_fails_a_node_without_model_settings(write, capsys):
    write(_flow())
    assert _run("model-config", '{"model_version": "gpt-6-luna"}') == 1
    assert 'model_version is null, not "gpt-6-luna"' in capsys.readouterr().err


@pytest.mark.parametrize("values", [[], ["{"], ["[]"], ["{}"], ['{"model_version": "a"}', "extra"]])
def test_model_config_with_bad_values_is_a_usage_error(write, values):
    write(_configured_flow(model_version="gpt-6-luna"))
    assert _run("model-config", *values) == 2
