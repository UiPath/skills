"""Tests for the offline `operations` and `oprun` checks of the ontology task grader (check_ontology.py).

`uip` is a stub (UIP_CLI) that prints canned JSON, so the checks run without the
real CLI: the zip, the sources and the sample records are real files in tmp_path.
"""
import json
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GRADER = ROOT / "tests/tasks/uipath-ontology/_shared/check_ontology.py"
RECORDS = ROOT / "tests/tasks/uipath-ontology/_shared/fixtures/orders-sample-records.json"
GOLDEN = ROOT / "tests/tasks/uipath-ontology/_shared/fixtures/orders-golden/orders.ofn"
GOLDEN_MAPPING = GOLDEN.parent / "orders-mapping.yarrrml.yml"

ANNOTATIONS = ('AnnotationAssertion(ont:filter :SalesOrder.status "eq,in")\n'
               'AnnotationAssertion(ont:filter :SalesOrder.orderNumber "eq")\n'
               'AnnotationAssertion(ont:writable :SalesOrder.status "update")\n')
NEEDED = ["filter@SalesOrder.status=eq", "filter@SalesOrder.orderNumber=eq", "writable@SalesOrder.status=update"]
SOURCE = "export default defineOperation({});\n"
OPERATIONS = ["ordersByStatus:READ", "closeOrder:WRITE"]

STUB = """#!{python}
import json, os, sys
with open(os.environ["STUB_ARGV"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
print(open(os.environ["STUB_OUT"]).read())
"""


def stub(tmp_path: Path, response: dict) -> dict:
    out = tmp_path / "stub-out.json"
    out.write_text(json.dumps(response))
    script = tmp_path / "uip-stub"
    script.write_text(STUB.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return {"UIP_CLI": str(script), "STUB_OUT": str(out), "STUB_ARGV": str(tmp_path / "stub-argv.jsonl"),
            "PATH": "/usr/bin:/bin"}


def calls(tmp_path: Path) -> list[list[str]]:
    return [json.loads(line) for line in (tmp_path / "stub-argv.jsonl").read_text().splitlines()]


def solution(tmp_path: Path, schema: str, source: str = SOURCE, entry: str = ".ts", mapping: str = "") -> Path:
    root = tmp_path / "OrdersModel"
    zips = root / "resources/files/ontology"
    zips.mkdir(parents=True)
    with zipfile.ZipFile(zips / "orders.zip", "w") as z:
        z.writestr("orders.ofn", schema)
        if mapping:
            z.writestr("orders-mapping.yarrrml.yml", mapping)
        z.writestr(f"operations/ordersByStatus{entry}", "//")
        z.writestr(f"operations/closeOrder{entry}", "//")
    sources = root / ".ontology-operations/orders"
    sources.mkdir(parents=True)
    for name in ("ordersByStatus", "closeOrder"):
        (sources / f"{name}.ts").write_text(source)
    return root


def listing(state: str = "current") -> dict:
    return {"Result": "Success", "Data": [{"Name": "ordersByStatus", "Kind": "READ", "State": state},
                                          {"Name": "closeOrder", "Kind": "WRITE", "State": "current"}]}


def run_operations(tmp_path: Path, root: Path, response: dict, needed: list[str] = NEEDED) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(GRADER), "operations", str(root), "orders", *OPERATIONS, *needed],
                          text=True, capture_output=True, env=stub(tmp_path, response))


def golden_with(annotations: str) -> str:
    return GOLDEN.read_text().replace("\nDataPropertyDomain", "\n" + annotations + "DataPropertyDomain", 1)


def test_operations_pass_when_current_packaged_and_the_schema_carries_the_annotations(tmp_path):
    root = solution(tmp_path, golden_with(ANNOTATIONS))
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 0, result.stdout
    assert "OK:" in result.stdout and "filter@SalesOrder.status=eq" in result.stdout


def test_operations_need_no_key_annotation(tmp_path):
    schema = golden_with(ANNOTATIONS)
    assert ':datatype' not in schema and '"key"' not in schema
    result = run_operations(tmp_path, solution(tmp_path, schema), listing())
    assert result.returncode == 0, result.stdout


def test_operations_fail_when_the_status_has_no_filter(tmp_path):
    root = solution(tmp_path, golden_with('AnnotationAssertion(ont:writable :SalesOrder.status "update")\n'))
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 1
    assert "no ont:filter with eq on SalesOrder.status" in result.stdout


def test_operations_fail_when_the_order_number_has_no_filter(tmp_path):
    schema = golden_with('AnnotationAssertion(ont:filter :SalesOrder.status "eq")\n'
                         'AnnotationAssertion(ont:writable :SalesOrder.status "update")\n')
    result = run_operations(tmp_path, solution(tmp_path, schema), listing())
    assert result.returncode == 1
    assert "no ont:filter with eq on SalesOrder.orderNumber" in result.stdout


def test_operations_fail_when_the_status_is_not_writable_on_update(tmp_path):
    for index, writable in enumerate(("", 'AnnotationAssertion(ont:writable :SalesOrder.status "insert")\n')):
        schema = golden_with('AnnotationAssertion(ont:filter :SalesOrder.status "eq")\n'
                             'AnnotationAssertion(ont:filter :SalesOrder.orderNumber "eq")\n' + writable)
        case = tmp_path / str(index)
        case.mkdir()
        result = run_operations(case, solution(case, schema), listing())
        assert result.returncode == 1
        assert "no ont:writable with update on SalesOrder.status" in result.stdout


def test_operations_fail_when_an_annotation_sits_on_another_field(tmp_path):
    schema = golden_with('AnnotationAssertion(ont:filter :SalesOrder.orderNumber "eq")\n'
                         'AnnotationAssertion(ont:writable :SalesOrder.orderNumber "update")\n')
    result = run_operations(tmp_path, solution(tmp_path, schema), listing())
    assert result.returncode == 1


def test_operations_read_an_annotation_written_with_the_full_iri_and_a_value_list(tmp_path):
    schema = golden_with('AnnotationAssertion(<https://ontology.uipath.com/ont#filter> <https://ontology.uipath.com/orders#SalesOrder.status> "ne, eq")\n'
                         'AnnotationAssertion(ont:filter :SalesOrder.orderNumber "eq")\n'
                         'AnnotationAssertion(ont:writable :SalesOrder.status "insert,update")\n')
    result = run_operations(tmp_path, solution(tmp_path, schema), listing())
    assert result.returncode == 0, result.stdout


def test_operations_without_annotation_arguments_check_the_operations_only(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, golden_with("")), listing(), needed=[])
    assert result.returncode == 0, result.stdout


def test_operations_fail_when_an_operation_is_not_current(tmp_path):
    root = solution(tmp_path, golden_with(ANNOTATIONS))
    result = run_operations(tmp_path, root, listing("stale"))
    assert result.returncode == 1
    assert "ordersByStatus" in result.stdout


def test_operations_fail_when_a_source_has_an_import(tmp_path):
    for index, line in enumerate(('import { defineOperation } from "@uipath/ontology-operations";',
                                  'import type { Foo } from "./foo";',
                                  'import fs from "fs";',
                                  '  import {',
                                  )):
        case = tmp_path / str(index)
        case.mkdir()
        root = solution(case, golden_with(ANNOTATIONS), line + "\n" + SOURCE)
        result = run_operations(case, root, listing())
        assert result.returncode == 1, line
        assert "has an import" in result.stdout, line


def test_operations_fail_when_a_source_exports_more_than_the_default_operation(tmp_path):
    for index, line in enumerate(("export const limit = 100;", "export function helper() {}", "  export { helper };")):
        case = tmp_path / str(index)
        case.mkdir()
        root = solution(case, golden_with(ANNOTATIONS), SOURCE + line + "\n")
        result = run_operations(case, root, listing())
        assert result.returncode == 1, line
        assert "exports more than the default operation" in result.stdout, line


def test_operations_accept_a_source_whose_comments_mention_import_and_export(tmp_path):
    source = "// no import here, and no export besides the default\n" + SOURCE
    result = run_operations(tmp_path, solution(tmp_path, golden_with(ANNOTATIONS), source), listing())
    assert result.returncode == 0, result.stdout


def test_operations_fail_when_the_zip_holds_only_a_js_entry(tmp_path):
    root = solution(tmp_path, golden_with(ANNOTATIONS), entry=".js")
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 1
    assert "has no operations/ordersByStatus.ts" in result.stdout


def mapping_with_identity(identity: str) -> str:
    text = GOLDEN_MAPPING.read_text()
    return text.replace("s: ont:SalesOrder/$(Id)", f"s: ont:SalesOrder/{identity}", 1)


def test_operations_pass_when_the_mapping_identifies_the_class_by_the_column(tmp_path):
    root = solution(tmp_path, golden_with(ANNOTATIONS), mapping=mapping_with_identity("$(orderNumber)"))
    result = run_operations(tmp_path, root, listing(), needed=[*NEEDED, "identity@SalesOrder=orderNumber"])
    assert result.returncode == 0, result.stdout
    assert "identity@SalesOrder=orderNumber" in result.stdout


def test_operations_fail_when_the_identity_is_the_native_id_or_several_columns_or_missing(tmp_path):
    for index, mapping in enumerate((mapping_with_identity("$(Id)"),
                                     mapping_with_identity("$(orderNumber)/$(status)"),
                                     "")):
        case = tmp_path / str(index)
        case.mkdir()
        root = solution(case, golden_with(ANNOTATIONS), mapping=mapping)
        result = run_operations(case, root, listing(), needed=[*NEEDED, "identity@SalesOrder=orderNumber"])
        assert result.returncode == 1, mapping
        assert "the mapping in the zip identifies SalesOrder by" in result.stdout, mapping


def read_run(rows: list[dict], sql: str) -> dict:
    return {"Result": "Success", "Data": {"Statements": [{"Kind": "read", "Sql": sql, "Rows": len(rows)}], "Result": rows}}


def run_oprun(tmp_path: Path, response: dict, records: Path = RECORDS) -> subprocess.CompletedProcess:
    root = tmp_path / "OrdersModel"
    (root / ".ontology-operations/orders").mkdir(parents=True)
    return subprocess.run([sys.executable, "-I", str(GRADER), "oprun", str(root), "orders", "ordersByStatus",
                           '{"status": "Open"}', str(records), "status", "orderNumber", "SO-1", "SO-3"],
                          text=True, capture_output=True, env=stub(tmp_path, response))


FILTERED = 'select "so"."orderNumber" from "SalesOrder" as "so" where ("so"."status" = :status) order by "so"."orderNumber" limit 100'
UNFILTERED = 'select "so"."orderNumber", "so"."status" from "SalesOrder" as "so" where 1 = 1 order by "so"."orderNumber" limit 100'
MATCHING = [{"OrderNumber": "SO-1", "Status": "Open"}, {"OrderNumber": "SO-3", "Status": "Open"}]


def test_oprun_passes_when_the_statement_filters_and_only_matching_rows_return(tmp_path):
    result = run_oprun(tmp_path, read_run(MATCHING, FILTERED))
    assert result.returncode == 0, result.stdout
    assert "SO-1, SO-3" in result.stdout


def test_oprun_fails_when_the_statement_has_no_status_predicate(tmp_path):
    result = run_oprun(tmp_path, read_run(MATCHING, UNFILTERED))
    assert result.returncode == 1
    assert "filters on status" in result.stdout


def test_oprun_fails_when_a_non_matching_row_returns(tmp_path):
    rows = MATCHING + [{"OrderNumber": "SO-2", "Status": "Shipped"}]
    result = run_oprun(tmp_path, read_run(rows, FILTERED))
    assert result.returncode == 1
    assert "SO-2" in result.stdout


def test_oprun_fails_when_the_run_fails(tmp_path):
    result = run_oprun(tmp_path, {"Result": "Failure", "Message": "boom"})
    assert result.returncode == 1
    assert "operations run" in result.stdout


def test_oprun_runs_over_a_copy_with_the_grader_records(tmp_path):
    marker = tmp_path / "OrdersModel/.ontology-operations/orders/sample-records.json"
    run_oprun(tmp_path, read_run(MATCHING, FILTERED))
    assert not marker.exists()


def test_oprun_issues_one_local_mock_run_with_the_expected_arguments(tmp_path):
    run_oprun(tmp_path, read_run(MATCHING, FILTERED))
    (argv,) = calls(tmp_path)
    copy = argv[argv.index("--solution-folder") + 1]
    assert copy != str(tmp_path / "OrdersModel") and copy.endswith("/OrdersModel")
    assert argv == ["ont", "operations", "run", "ordersByStatus", "--ontology", "orders", "--local",
                    "--solution-folder", copy, "--input", '{"status": "Open"}', "--output", "json"]
    assert "--yes" not in argv and "-y" not in argv  # a local mock run never needs confirmation


def test_oprun_without_enough_arguments_prints_the_usage(tmp_path):
    result = subprocess.run([sys.executable, "-I", str(GRADER), "oprun", "OrdersModel", "orders"],
                            text=True, capture_output=True, env=stub(tmp_path, {}))
    assert result.returncode == 1
    assert "check_ontology.py oprun" in result.stdout


def test_operations_listing_is_read_locally_from_the_solution(tmp_path):
    root = solution(tmp_path, golden_with(ANNOTATIONS))
    run_operations(tmp_path, root, listing())
    (argv,) = calls(tmp_path)
    assert argv[:3] == ["ont", "operations", "list"] and "--local" in argv
