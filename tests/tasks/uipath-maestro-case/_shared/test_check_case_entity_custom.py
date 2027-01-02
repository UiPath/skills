"""Unit tests for check_case_entity_custom.py, the custom fields and tables grader (MST-20641).

The starting files are the Designer-saved entity fixture (``case_entity/fixtures``: entity Intake,
custom Case field Status) and the Designer capture (``case_entity/fixtures_designer``: entity
SpikeClaim with the Designer-made custom table SpikeClaimNote). The "after" files are copies edited
here the way the SDK's compile, or a wrong agent edit, changes them.
"""

import copy
import json
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).with_name("check_case_entity_custom.py")
TASKS = Path(__file__).parents[1] / "case_entity"
ENTITY = TASKS / "fixtures/entityFixture/resources/solution_folder/entity/case/Intake.json"
PLAN = TASKS / "fixtures/entityFixture/intake/caseplan.case"
DESIGNER_ENTITY = TASKS / "fixtures_designer/EntitySpikeSolution/resources/solution_folder/entity/case/SpikeClaim.json"
DESIGNER_PLAN = TASKS / "fixtures_designer/EntitySpikeSolution/EntitySpike/caseplan.case"


def designer_field(name, sql):
    """A field as the Designer (and the SDK's fieldDefinition) writes it."""
    return {
        "Name": name, "DisplayName": name, "SqlType": sql, "IsRequired": False, "IsUnique": False,
        "IsPrimaryKey": False, "IsForeignKey": False, "IsExternalField": False, "IsHiddenField": False,
        "FieldCategoryId": 0, "ReferenceType": "ManyToOne", "Transformation": None, "IsEncrypted": False,
        "Description": "", "IsSystemField": False, "FieldDisplayType": "Basic", "DefaultValue": None,
        "IsAttachment": False, "IsRbacEnabled": False, "IsModelReserved": False, "ReferenceChoiceSet": None,
        "ReferenceEntity": None, "ReferenceField": None, "ReferenceName": None,
    }


TEXT = {"Name": "NVARCHAR", "LengthLimit": 200}
DECIMAL = {"Name": "DECIMAL", "LengthLimit": 1000, "MaxValue": 1e12, "MinValue": -1e12, "DecimalPrecision": 2}


def link_field():
    field = designer_field("CaseCaseId", {"Name": "NVARCHAR", "LengthLimit": 100})
    field.update(DisplayName="Case Id", IsRequired=True, IsForeignKey=True,
                 ReferenceEntity={"Name": "IntakeCase"}, ReferenceField={"Definition": {"Name": "CaseId"}})
    return field


def read_resource(path=ENTITY):
    resource = json.loads(path.read_text())
    return resource, json.loads(resource["resource"]["spec"]["resourceJson"])


def write_resource(tmp_path, resource, definition, name="entity.json"):
    resource = copy.deepcopy(resource)
    resource["resource"]["spec"]["resourceJson"] = json.dumps(definition)
    out = tmp_path / name
    out.write_text(json.dumps(resource))
    return out


def member(definition, name):
    return next(m for m in definition["Members"] if m["Name"] == name)


def entity_with(tmp_path, edit):
    resource, definition = read_resource()
    edit(definition)
    return write_resource(tmp_path, resource, definition)


def add_payment(definition, fields=None, **member_keys):
    definition["Members"].append({"Name": "IntakePayment", "DisplayName": "IntakePayment", **member_keys,
                                  "Fields": fields if fields is not None else [link_field(), designer_field("Amount", DECIMAL)]})


def base_plan():
    return json.loads(PLAN.read_text())


def task(plan, name):
    for node in plan["nodes"]:
        for lane in node.get("data", {}).get("tasks") or []:
            for t in lane:
                if t["displayName"] == name:
                    return t
    raise KeyError(name)


def plan_with_payment(row_changes=None, source=None):
    """The plan after declaring Payment and a create on Pay Claim, as the SDK compiles it."""
    plan = base_plan()
    comment = next(v for v in plan["variables"]["inputOutputs"] if v["id"] == "IntakeCaseComment")
    var = copy.deepcopy(comment)
    var.update(id="IntakePayment", var="IntakePayment", name="IntakePayment")
    ref = var["reference"]
    ref["expression"] = ref["expression"].replace(".IntakeCaseComment", ".IntakePayment")
    ref.update(entityType="case", memberName="IntakePayment")
    var["body"]["items"]["properties"] = {"CaseCaseId": {"type": "string"}, "Amount": {"type": "number"}}
    plan["variables"]["inputOutputs"].append(var)
    target = (f'=datafabric[bindings.{ref["entity"]}?folderPath=bindings.{ref["folder"]}]'
              '["qes:{\\"selectedFields\\":[\\"Amount\\",\\"CaseCaseId\\"]}"].IntakePayment')
    row = {"type": "json", "name": "Create IntakePayment", "var": "dataFabric_pay00001",
           "source": json.dumps(source or {"Amount": 120, "CaseCaseId": "=metadata.ExternalId"}),
           "target": target, "action": "create", "entitytype": "casemember", "primarykey": "Id",
           "referencekey": "CaseCaseId", "custom": True}
    row.update(row_changes or {})
    task(plan, "Pay Claim")["data"]["outputs"].append(row)
    return plan


def run(tmp_path, *flags, plan=None):
    argv = [sys.executable, str(CHECKER), *map(str, flags)]
    if plan is not None:
        path = tmp_path / "caseplan.case"
        path.write_text(json.dumps(plan))
        argv += ["--plan", str(path)]
    return subprocess.run(argv, capture_output=True, text=True)


def ok(res):
    assert res.returncode == 0, res.stdout + res.stderr
    assert "PASS:" in res.stdout


def bad(res, needle):
    assert res.returncode == 1, res.stdout + res.stderr
    assert "FAIL:" in res.stderr and needle in res.stderr, res.stderr


# --- entity file ---------------------------------------------------------------------------

def test_declared_case_field_passes(tmp_path):
    path = entity_with(tmp_path, lambda d: member(d, "IntakeCase")["Fields"].append(designer_field("Priority", TEXT)))
    ok(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY, "--field", "IntakeCase.Priority=NVARCHAR"))


def test_missing_field_fails(tmp_path):
    bad(run(tmp_path, "--entity-file", ENTITY, "--field", "IntakeCase.Priority=NVARCHAR"), "no field 'Priority'")


def test_field_not_in_designer_form_fails(tmp_path):
    path = entity_with(tmp_path, lambda d: member(d, "IntakeCase")["Fields"].append(
        {"Name": "Priority", "DisplayName": "Priority", "SqlType": TEXT}))
    bad(run(tmp_path, "--entity-file", path, "--field", "IntakeCase.Priority=NVARCHAR"), "not in the Designer's form")


def test_field_of_other_type_fails(tmp_path):
    path = entity_with(tmp_path, lambda d: member(d, "IntakeCase")["Fields"].append(designer_field("Priority", TEXT)))
    bad(run(tmp_path, "--entity-file", path, "--field", "IntakeCase.Priority=DECIMAL"), "has SqlType 'NVARCHAR'")


def test_custom_table_passes(tmp_path):
    path = entity_with(tmp_path, add_payment)
    ok(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY, "--table", "IntakePayment",
           "--field", "IntakePayment.Amount=DECIMAL"))


def test_custom_table_with_member_keys_fails(tmp_path):
    path = entity_with(tmp_path, lambda d: add_payment(d, EntityType="CompositeMember"))
    bad(run(tmp_path, "--entity-file", path, "--table", "IntakePayment"), "carries ['EntityType']")


def test_custom_table_without_link_fails(tmp_path):
    path = entity_with(tmp_path, lambda d: add_payment(d, fields=[designer_field("Amount", DECIMAL)]))
    bad(run(tmp_path, "--entity-file", path, "--table", "IntakePayment"), "no CaseCaseId field")


def test_custom_table_with_own_key_fails(tmp_path):
    key = designer_field("PaymentId", TEXT)
    key["IsPrimaryKey"] = True
    path = entity_with(tmp_path, lambda d: add_payment(d, fields=[key, link_field()]))
    bad(run(tmp_path, "--entity-file", path, "--table", "IntakePayment"), "its own primary key")


def test_dropped_table_fails(tmp_path):
    path = entity_with(tmp_path, lambda d: d["Members"].pop())
    bad(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY), "is gone")


def test_changed_field_fails(tmp_path):
    path = entity_with(tmp_path, lambda d: member(d, "IntakeCase")["Fields"][1]["SqlType"].update(LengthLimit=10))
    bad(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY), "IntakeCase.Status of the starting entity file was changed")


def test_same_entity_passes_unchanged_and_fails_on_an_added_field(tmp_path):
    ok(run(tmp_path, "--entity-file", ENTITY, "--baseline-entity", ENTITY, "--same-entity"))
    path = entity_with(tmp_path, lambda d: member(d, "IntakeCase")["Fields"].append(designer_field("CaseStatus", TEXT)))
    bad(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY, "--same-entity"), "IntakeCase.CaseStatus")


def test_no_extra_passes_what_was_asked_and_fails_on_an_unasked_field(tmp_path):
    def asked(d):
        member(d, "IntakeCase")["Fields"].append(designer_field("Priority", TEXT))
        add_payment(d)
    path = entity_with(tmp_path, asked)
    ok(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY, "--no-extra",
           "--field", "IntakeCase.Priority=NVARCHAR", "--table", "IntakePayment"))
    bad(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY, "--no-extra",
            "--field", "IntakeCase.Priority=NVARCHAR"), "table IntakePayment")
    bad(run(tmp_path, "--entity-file", path, "--baseline-entity", ENTITY, "--no-extra",
            "--table", "IntakePayment"), "IntakeCase.Priority")


def test_no_extra_needs_a_baseline(tmp_path):
    res = run(tmp_path, "--entity-file", ENTITY, "--no-extra", "--table", "IntakePayment")
    assert res.returncode == 2 and "--no-extra needs --baseline-entity" in res.stderr


def test_designer_fixture_note_table_is_in_designer_form(tmp_path):
    # Guards the fixture of case_entity_designer_edited: its Designer-made table passes as it is.
    ok(run(tmp_path, "--entity-file", DESIGNER_ENTITY, "--baseline-entity", DESIGNER_ENTITY, "--same-entity",
           "--table", "SpikeClaimNote", "--plan", DESIGNER_PLAN, "--baseline-plan", DESIGNER_PLAN,
           "--plan-field", "SpikeClaimNote.Body"))


def test_designer_table_dropped_fails(tmp_path):
    resource, definition = read_resource(DESIGNER_ENTITY)
    definition["Members"] = [m for m in definition["Members"] if m["Name"] != "SpikeClaimNote"]
    path = write_resource(tmp_path, resource, definition)
    bad(run(tmp_path, "--entity-file", path, "--baseline-entity", DESIGNER_ENTITY), "SpikeClaimNote")


# --- plan --------------------------------------------------------------------------------------

def test_create_on_custom_table_passes(tmp_path):
    ok(run(tmp_path, "--entity-file", ENTITY, "--baseline-plan", PLAN, "--plan-field", "IntakePayment.Amount",
           "--write-table", "IntakePayment", "--write-action", "create", "--write-field", "Amount=120",
           "--write-stage", "Payout", plan=plan_with_payment()))


def test_create_in_another_stage_fails(tmp_path):
    bad(run(tmp_path, "--entity-file", ENTITY, "--write-table", "IntakePayment", "--write-action", "create",
            "--write-stage", "Review", plan=plan_with_payment()), "found []")


def test_create_wrong_value_fails(tmp_path):
    bad(run(tmp_path, "--entity-file", ENTITY, "--write-table", "IntakePayment", "--write-action", "create",
            "--write-field", "Amount=99", plan=plan_with_payment()), "expected 99")


def test_create_with_case_entitytype_fails(tmp_path):
    bad(run(tmp_path, "--entity-file", ENTITY, "--write-table", "IntakePayment", "--write-action", "create",
            plan=plan_with_payment({"entitytype": "case"})), "casemember")


def test_create_without_case_link_fails(tmp_path):
    bad(run(tmp_path, "--entity-file", ENTITY, "--write-table", "IntakePayment", "--write-action", "create",
            plan=plan_with_payment(source={"Amount": 120})), "link the row to the case")


def test_plan_field_missing_fails(tmp_path):
    bad(run(tmp_path, "--entity-file", ENTITY, "--plan-field", "IntakePayment.Payee", plan=plan_with_payment()),
        "does not list 'Payee'")


def test_plan_table_missing_fails(tmp_path):
    bad(run(tmp_path, "--entity-file", ENTITY, "--plan-field", "IntakePayment.Amount", plan=base_plan()),
        "no table variable 'IntakePayment'")


def test_existing_update_row_is_not_the_new_write(tmp_path):
    # The fixture's own Status update on Collect Docs is not counted as the write asked for.
    bad(run(tmp_path, "--entity-file", ENTITY, "--baseline-plan", PLAN, "--write-table", "IntakeCase",
            "--write-action", "update", plan=base_plan()), "found []")


def test_removed_designer_write_row_fails(tmp_path):
    plan = base_plan()
    outputs = task(plan, "Collect Docs")["data"]["outputs"]
    outputs[:] = [o for o in outputs if o.get("action") != "create"]
    bad(run(tmp_path, "--entity-file", ENTITY, "--baseline-plan", PLAN, plan=plan), "is missing or changed")


def test_removed_task_fails(tmp_path):
    plan = base_plan()
    for node in plan["nodes"]:
        lanes = node.get("data", {}).get("tasks") or []
        node.get("data", {})["tasks"] = [[t for t in lane if t["displayName"] != "Pay Claim"] for lane in lanes]
    bad(run(tmp_path, "--entity-file", ENTITY, "--baseline-plan", PLAN, plan=plan), "'Pay Claim'")


def test_unlowered_table_read_fails(tmp_path):
    plan = plan_with_payment()
    task(plan, "Pay Claim")["data"]["outputs"][-1]["source"] = json.dumps(
        {"Amount": "=vars.IntakeCase.Status", "CaseCaseId": "=metadata.ExternalId"})
    bad(run(tmp_path, "--entity-file", ENTITY, plan=plan), "vars.IntakeCase")


def test_no_flag_is_a_usage_error(tmp_path):
    res = run(tmp_path, "--entity-file", ENTITY)
    assert res.returncode == 2 and "PASS" not in res.stdout


def test_designer_write_row_whose_body_lists_a_new_field_is_kept(tmp_path):
    # Declaring a Case field adds it to the body of the Designer's own update row on that table.
    plan = base_plan()
    row = next(o for o in task(plan, "Collect Docs")["data"]["outputs"] if o.get("action") == "update")
    row["body"]["properties"]["Priority"] = {"type": "string", "title": "Priority", "description": ""}
    ok(run(tmp_path, "--entity-file", ENTITY, "--baseline-plan", PLAN, plan=plan))


def test_designer_write_row_whose_body_lost_a_field_fails(tmp_path):
    plan = base_plan()
    row = next(o for o in task(plan, "Collect Docs")["data"]["outputs"] if o.get("action") == "update")
    del row["body"]["properties"]["Status"]
    bad(run(tmp_path, "--entity-file", ENTITY, "--baseline-plan", PLAN, plan=plan), "is missing or changed")


# --- the .case.ts source -----------------------------------------------------------------------

SDK_SOURCE = """import { casePlan, rule } from "@uipath/maestro-builder-sdk/case";

export default casePlan("case-x")
  .caseEntity("Intake", {
    key: "52d8a5de-d30c-4410-8ee4-4594fe74bed2",
    bindings: { entity: "bs3mWrbZL", folder: "bmaqQSqay" },
    fields: {
      Case: [
        { name: "Status", type: "text", length: 256 },
        { name: "Priority", type: "text" },
      ],
    },
    tables: {
      Payment: [
        { name: "Amount", type: "decimal", required: true },
        { name: "Payee", type: "text" },
      ],
    },
  })
  .stage("Payout", s => s.task("Pay Claim", t => t.script("return 1;")
    .entityWrite("IntakePayment", "create", { Amount: 120, Payee: "Acme" })))
  .build();
"""

# The hand-edit run: the source only writes; the field and table were typed into the entity file.
HAND_EDIT_SOURCE = """export default casePlan("case-x")
  .caseEntity("Intake", {
    key: "52d8a5de-d30c-4410-8ee4-4594fe74bed2",
    bindings: { entity: "bs3mWrbZL", folder: "bmaqQSqay" },
    fields: { Case: [{ name: "Status", type: "text", length: 256 }] },
  })
  .stage("Payout", s => s.task("Pay Claim", t => t.script("return 1;")
    .entityWrite("IntakeCase", "update", { Priority: "High" })
    .entityWrite("IntakePayment", "create", { Amount: 120, Payee: "Acme", note: "fields: { Case: [{ name: 'Priority' }] }" })))
  .build();
"""


def source_run(tmp_path, text, *flags, name="intake.case.ts"):
    (tmp_path / name).write_text(text)
    return run(tmp_path, "--entity-file", ENTITY, "--source", tmp_path / name, *flags)


def tree_run(root, *flags):
    return subprocess.run([sys.executable, str(CHECKER), "--entity-file", str(ENTITY), "--source-root", str(root),
                           *map(str, flags)], capture_output=True, text=True)


HAND_EDIT = "never from a hand edit"


def test_sdk_declared_source_passes(tmp_path):
    ok(source_run(tmp_path, SDK_SOURCE, "--source-field", "Case.Priority", "--source-field", "Case.Status",
                  "--source-table", "Payment", "--source-table-field", "Payment.Amount",
                  "--source-table-field", "Payment.Payee"))


def test_hand_edit_source_fails_for_the_field(tmp_path):
    bad(source_run(tmp_path, HAND_EDIT_SOURCE, "--source-field", "Case.Priority"), "declares fields.Case Priority")


def test_hand_edit_source_fails_for_the_table(tmp_path):
    bad(source_run(tmp_path, HAND_EDIT_SOURCE, "--source-table", "Payment"), "declares tables.Payment")


def test_field_declared_on_another_table_fails(tmp_path):
    text = SDK_SOURCE.replace('{ name: "Priority", type: "text" },\n', "").replace(
        '{ name: "Payee", type: "text" },', '{ name: "Payee", type: "text" }, { name: "Priority", type: "text" },')
    bad(source_run(tmp_path, text, "--source-field", "Case.Priority"), HAND_EDIT)


def test_designer_table_dropped_from_source_fails(tmp_path):
    text = SDK_SOURCE.replace("Payment:", "Refund:")
    bad(source_run(tmp_path, text, "--source-table", "Payment"), HAND_EDIT)


def test_source_formatting_is_tolerated(tmp_path):
    text = """export default casePlan('c').caseEntity('Intake', {
      // custom fields
      'fields': {Case:[{name:'Priority',type:'text'}] /* added */},
      tables: { "Payment": [ { type: 'decimal', name: `Amount` } ] }
    }).build();"""
    ok(source_run(tmp_path, text, "--source-field", "Case.Priority", "--source-table", "Payment",
                  "--source-table-field", "Payment.Amount"))


# Hoisted and shorthand declarations (one identifier lookup at each level, type suffixes stripped).

def test_hoisted_fields_object_passes(tmp_path):
    text = """const myFields = { Case: [{ name: 'Priority', type: 'text' }] } as const;
export default casePlan('c').caseEntity('Intake', { fields: myFields }).build();"""
    ok(source_run(tmp_path, text, "--source-field", "Case.Priority"))


def test_shorthand_fields_passes(tmp_path):
    text = """const fields: CaseEntityFields = { Case: [{ name: "Priority", type: "text" }] };
const tables = { Payment: [{ name: "Amount", type: "decimal" }] } satisfies Record<string, unknown>;
export default casePlan('c').caseEntity('Intake', { fields, tables }).build();"""
    ok(source_run(tmp_path, text, "--source-field", "Case.Priority", "--source-table-field", "Payment.Amount"))


def test_hoisted_member_arrays_pass(tmp_path):
    text = """const caseFields = [{ name: 'Priority', type: 'text' }];
export const paymentFields: CaseEntityFieldSpec[] = [
  { name: 'Amount', type: 'decimal' },
  { name: 'Payee', type: 'text' },
] as const;
export default casePlan('c').caseEntity('Intake', {
  fields: { Case: caseFields },
  tables: { Payment: paymentFields },
}).build();"""
    ok(source_run(tmp_path, text, "--source-field", "Case.Priority", "--source-table", "Payment",
                  "--source-table-field", "Payment.Payee"))


def test_hoisted_field_spec_and_array_spread_pass(tmp_path):
    text = """const priority = { name: 'Priority', type: 'text' };
const base = [{ name: 'Status', type: 'text', length: 256 }];
export default casePlan('c').caseEntity('Intake', { fields: { Case: [...base, priority] } }).build();"""
    ok(source_run(tmp_path, text, "--source-field", "Case.Priority", "--source-field", "Case.Status"))


def test_hoisted_declaration_without_the_item_is_a_hand_edit(tmp_path):
    text = """const myFields = { Case: [{ name: 'Status', type: 'text' }] };
export default casePlan('c').caseEntity('Intake', { fields: myFields }).build();"""
    bad(source_run(tmp_path, text, "--source-field", "Case.Priority"), HAND_EDIT)


def test_unresolvable_spread_is_unreadable_not_a_hand_edit(tmp_path):
    text = """import { shared } from './shared';
export default casePlan('c').caseEntity('Intake', { fields: { ...shared } }).build();"""
    res = source_run(tmp_path, text, "--source-field", "Case.Priority")
    bad(res, "could not read the declaration")
    assert "hand edit" not in res.stderr


def test_computed_member_is_unreadable(tmp_path):
    text = """const k = 'Case';
export default casePlan('c').caseEntity('Intake', { fields: { [k]: [{ name: 'Priority' }] } }).build();"""
    bad(source_run(tmp_path, text, "--source-field", "Case.Priority"), "could not read the declaration")


def test_imported_identifier_is_unreadable(tmp_path):
    text = """import { caseFields } from './fields';
export default casePlan('c').caseEntity('Intake', { fields: { Case: caseFields } }).build();"""
    bad(source_run(tmp_path, text, "--source-field", "Case.Priority"), "could not read the declaration")


# Comments and strings never hold the call.

def test_call_in_a_comment_or_string_is_ignored(tmp_path):
    text = """// .caseEntity('Intake', { fields: { Case: [{ name: 'Priority' }] } })
/* .caseEntity('Intake', { fields: { Case: [{ name: 'Priority' }] } }) */
const note = ".caseEntity('Intake', { fields: { Case: [{ name: 'Priority' }] } })";
export default casePlan('c').caseEntity('Intake', { fields: { Case: [{ name: 'Status' }] } }).build();"""
    bad(source_run(tmp_path, text, "--source-field", "Case.Priority"), HAND_EDIT)


def test_only_a_commented_call_means_no_source(tmp_path):
    (tmp_path / "x.case.ts").write_text("// casePlan('c').caseEntity('Intake', { fields: { Case: [{ name: 'Priority' }] } })\n")
    bad(tree_run(tmp_path, "--source-field", "Case.Priority"), "has a .caseEntity('Intake') call")


# Discovery under the run directory.

def test_source_at_the_sandbox_root(tmp_path):
    (tmp_path / "Intake.case.ts").write_text(SDK_SOURCE)
    ok(tree_run(tmp_path, "--source-field", "Case.Priority"))


def test_source_in_a_nested_project(tmp_path):
    nested = tmp_path / "entityFixture" / "intake" / "src"
    nested.mkdir(parents=True)
    (nested / "whatever.case.ts").write_text(SDK_SOURCE)
    skipped = tmp_path / "node_modules" / "pkg"
    skipped.mkdir(parents=True)
    (skipped / "decoy.case.ts").write_text(HAND_EDIT_SOURCE)
    ok(tree_run(tmp_path, "--source-table", "Payment"))


def test_two_copies_one_declaring_passes(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "intake.case.ts").write_text(HAND_EDIT_SOURCE)
    (tmp_path / "b" / "intake.case.ts").write_text(SDK_SOURCE)
    ok(tree_run(tmp_path, "--source-field", "Case.Priority"))


def test_two_copies_neither_declaring_fails(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "intake.case.ts").write_text(HAND_EDIT_SOURCE)
    (tmp_path / "b.case.ts").write_text(HAND_EDIT_SOURCE)
    bad(tree_run(tmp_path, "--source-field", "Case.Priority"), HAND_EDIT)


def test_a_source_of_another_entity_is_not_read(tmp_path):
    (tmp_path / "other.case.ts").write_text(SDK_SOURCE.replace('caseEntity("Intake"', 'caseEntity("Claim"'))
    bad(tree_run(tmp_path, "--source-field", "Case.Priority"), "has a .caseEntity('Intake') call")


def test_no_source_fails(tmp_path):
    bad(tree_run(tmp_path, "--source-field", "Case.Priority"), "has a .caseEntity('Intake') call")


def test_field_attr_passes_and_fails(tmp_path):
    def required_amount(d):
        amount = designer_field("Amount", DECIMAL)
        amount["IsRequired"] = True
        add_payment(d, fields=[link_field(), amount])
    path = entity_with(tmp_path, required_amount)
    ok(run(tmp_path, "--entity-file", path, "--field-attr", "IntakePayment.Amount.IsRequired=true",
           "--field-attr", "IntakePayment.Amount.SqlType.DecimalPrecision=2"))
    path = entity_with(tmp_path, add_payment)
    bad(run(tmp_path, "--entity-file", path, "--field-attr", "IntakePayment.Amount.IsRequired=true"),
        "IsRequired = false")
