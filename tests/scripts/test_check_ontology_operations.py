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
GOLDEN_MAPPING = ROOT / "tests/tasks/uipath-ontology/_shared/fixtures/orders-golden/orders-mapping.yarrrml.yml"

KEYED = GOLDEN_MAPPING.read_text().replace("      - [ont:SalesOrder.orderNumber,",
                                           "      - [ont:SalesOrder.salesOrderId, $(Id)]\n      - [ont:SalesOrder.orderNumber,", 1)
STATUS = 'ont:filter ( "=" "IN" ) ; ont:writable ( "update" )'
NUMBER = 'ont:filter ( "=" )'
KEY = 'ont:filter ( "=" )'
NEEDED = ["filter@SalesOrder.status==", "filter@SalesOrder.orderNumber==", "writable@SalesOrder.status=update",
          "key@SalesOrder"]
SOURCE = "export default async function defineOperation(ctx: Context): Promise<void> {\n}\n"
OPERATIONS = ["ordersByStatus:READ", "closeOrder:WRITE"]

STUB = """#!{python}
import json, os, pathlib, sys
with open(os.environ["STUB_ARGV"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if "--solution-folder" in sys.argv:
    for samples in pathlib.Path(sys.argv[sys.argv.index("--solution-folder") + 1]).glob("ontology/*/sample-records.json"):
        pathlib.Path(os.environ["STUB_SAMPLES"]).write_text(samples.read_text())
print(open(os.environ["STUB_OUT"]).read())
"""


def stub(tmp_path: Path, response: dict) -> dict:
    out = tmp_path / "stub-out.json"
    out.write_text(json.dumps(response))
    script = tmp_path / "uip-stub"
    script.write_text(STUB.format(python=sys.executable))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return {"UIP_CLI": str(script), "STUB_OUT": str(out), "STUB_ARGV": str(tmp_path / "stub-argv.jsonl"),
            "STUB_SAMPLES": str(tmp_path / "stub-samples.json"), "PATH": "/usr/bin:/bin"}


def calls(tmp_path: Path) -> list[list[str]]:
    return [json.loads(line) for line in (tmp_path / "stub-argv.jsonl").read_text().splitlines()]


def shapes(status: str = STATUS, number: str = NUMBER, key: str = KEY) -> str:
    """A shapes file for the orders ontology with these `ont:` terms on SalesOrder's status, order number and key."""
    block = "  sh:property [ sh:path :SalesOrder.{} ; sh:maxCount 1 ; {} ] ;\n"
    return ("@prefix sh: <http://www.w3.org/ns/shacl#> .\n@prefix ont: <https://ontology.uipath.com/ont#> .\n"
            "@prefix : <https://ontology.uipath.com/orders#> .\n"
            ":SalesOrderShape a sh:NodeShape ; sh:targetClass :SalesOrder ;\n"
            + block.format("salesOrderId", key) + block.format("orderNumber", number) + block.format("status", status)
            + "  sh:name \"sales order\" .\n")


def solution(tmp_path: Path, shapes_text: str | None = None, mapping: str = KEYED, source: str = SOURCE,
             entry: str = ".ts", types: bool = True) -> Path:
    root = tmp_path / "OrdersModel"
    zips = root / "resources/files/ontology"
    zips.mkdir(parents=True)
    with zipfile.ZipFile(zips / "orders.zip", "w") as z:
        z.writestr("orders.ofn", GOLDEN.read_text())
        z.writestr("orders-shapes.ttl", shapes() if shapes_text is None else shapes_text)
        z.writestr("orders-mapping.yarrrml.yml", mapping)
        if types:
            z.writestr("orders.d.ts", "//")
        z.writestr(f"operations/ordersByStatus{entry}", "//")
        z.writestr(f"operations/closeOrder{entry}", "//")
    sources = root / "ontology/orders/operations"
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


def test_operations_pass_when_current_packaged_and_the_shapes_and_mapping_carry_the_terms(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path), listing())
    assert result.returncode == 0, result.stdout
    assert "OK:" in result.stdout and "filter@SalesOrder.status==" in result.stdout


def test_operations_fail_when_the_mapping_gives_the_order_no_key(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, mapping=GOLDEN_MAPPING.read_text()), listing())
    assert result.returncode == 1
    assert "gives SalesOrder no key" in result.stdout


def test_operations_fail_when_the_key_does_not_filter_with_equals(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, shapes(key="sh:minCount 1")), listing())
    assert result.returncode == 1
    assert 'the key SalesOrder.salesOrderId no ont:filter with "="' in result.stdout


def test_operations_fail_when_the_zip_has_no_generated_declarations(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, types=False), listing())
    assert result.returncode == 1
    assert "has no orders.d.ts" in result.stdout


def test_operations_fail_when_the_status_has_no_filter(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, shapes(status='ont:writable ( "update" )')), listing())
    assert result.returncode == 1
    assert "no ont:filter with = on SalesOrder.status" in result.stdout


def test_operations_fail_when_the_order_number_has_no_filter(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, shapes(number="sh:minCount 1")), listing())
    assert result.returncode == 1
    assert "no ont:filter with = on SalesOrder.orderNumber" in result.stdout


def test_operations_fail_when_the_status_is_not_writable_on_update(tmp_path):
    for index, status in enumerate(('ont:filter ( "=" )', 'ont:filter ( "=" ) ; ont:writable ( "insert" )')):
        case = tmp_path / str(index)
        case.mkdir()
        result = run_operations(case, solution(case, shapes(status=status)), listing())
        assert result.returncode == 1
        assert "no ont:writable with update on SalesOrder.status" in result.stdout


def test_operations_fail_when_a_term_sits_on_another_field(tmp_path):
    root = solution(tmp_path, shapes(status="sh:minCount 1", number='ont:filter ( "=" ) ; ont:writable ( "update" )'))
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 1


def test_operations_fail_on_the_word_operators_of_older_shapes(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, shapes(status='ont:filter ( "eq" ) ; ont:writable ( "update" )')),
                            listing())
    assert result.returncode == 1
    assert "no ont:filter with = on SalesOrder.status" in result.stdout


def test_operations_read_a_term_and_a_path_written_with_the_full_iri(tmp_path):
    text = shapes().replace("sh:path :SalesOrder.status", "sh:path <https://ontology.uipath.com/orders#SalesOrder.status>")
    text = text.replace('ont:filter ( "=" "IN" )', '<https://ontology.uipath.com/ont#filter> ( "<>" "=" )')
    result = run_operations(tmp_path, solution(tmp_path, text), listing())
    assert result.returncode == 0, result.stdout


def test_operations_without_term_arguments_check_the_operations_only(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, shapes("", "", "")), listing(), needed=[])
    assert result.returncode == 0, result.stdout


def test_operations_fail_when_an_operation_is_not_current(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path), listing("stale"))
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
        result = run_operations(case, solution(case, source=line + "\n" + SOURCE), listing())
        assert result.returncode == 1, line
        assert "has an import" in result.stdout, line


def test_operations_fail_when_a_source_exports_more_than_the_default_operation(tmp_path):
    for index, line in enumerate(("export const limit = 100;", "export function helper() {}", "  export { helper };")):
        case = tmp_path / str(index)
        case.mkdir()
        result = run_operations(case, solution(case, source=SOURCE + line + "\n"), listing())
        assert result.returncode == 1, line
        assert "exports more than the default operation" in result.stdout, line


def test_operations_accept_a_source_whose_comments_mention_import_and_export(tmp_path):
    source = "// no import here, and no export besides the default\n" + SOURCE
    result = run_operations(tmp_path, solution(tmp_path, source=source), listing())
    assert result.returncode == 0, result.stdout


def test_operations_fail_when_the_zip_holds_only_a_js_entry(tmp_path):
    result = run_operations(tmp_path, solution(tmp_path, entry=".js"), listing())
    assert result.returncode == 1
    assert "has no operations/ordersByStatus.ts" in result.stdout


def read_run(rows: list[dict], sql: str) -> dict:
    return {"Result": "Success", "Data": {"Statements": [{"Kind": "read", "Sql": sql, "Rows": len(rows)}], "Result": rows}}


def run_oprun(tmp_path: Path, response: dict, records: Path = RECORDS) -> subprocess.CompletedProcess:
    root = tmp_path / "OrdersModel"
    (root / "ontology/orders").mkdir(parents=True, exist_ok=True)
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
    marker = tmp_path / "OrdersModel/ontology/orders/sample-records.json"
    run_oprun(tmp_path, read_run(MATCHING, FILTERED))
    assert not marker.exists()


def test_oprun_gives_each_record_a_value_for_its_object_key(tmp_path):
    solution(tmp_path)
    run_oprun(tmp_path, read_run(MATCHING, FILTERED))
    written = json.loads((tmp_path / "stub-samples.json").read_text())
    assert [r["salesOrderId"] for r in written["SalesOrder"]] == ["SalesOrder-1", "SalesOrder-2", "SalesOrder-3"]
    assert [r["orderNumber"] for r in written["SalesOrder"]] == ["SO-1", "SO-2", "SO-3"]
    assert "salesOrderId" not in written["Customer"][0]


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
    root = solution(tmp_path)
    run_operations(tmp_path, root, listing())
    (argv,) = calls(tmp_path)
    assert argv[:3] == ["ont", "operations", "list"] and "--local" in argv
