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

KEYS = 'AnnotationAssertion(:datatype :SalesOrder.orderNumber "key")\nAnnotationAssertion(:datatype :Customer.customerName "key")\n'
SOURCE = 'import { defineOperation } from "@uipath/ontology-operations";\nexport default defineOperation({});\n'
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


def solution(tmp_path: Path, schema: str, source: str = SOURCE) -> Path:
    root = tmp_path / "OrdersModel"
    zips = root / "resources/files/ontology"
    zips.mkdir(parents=True)
    with zipfile.ZipFile(zips / "orders.zip", "w") as z:
        z.writestr("orders.ofn", schema)
        z.writestr("operations/ordersByStatus.js", "//")
        z.writestr("operations/closeOrder.js", "//")
    sources = root / ".ontology-operations/orders"
    sources.mkdir(parents=True)
    for name in ("ordersByStatus", "closeOrder"):
        (sources / f"{name}.ts").write_text(source)
    return root


def listing(state: str = "current") -> dict:
    return {"Result": "Success", "Data": [{"Name": "ordersByStatus", "Kind": "READ", "State": state},
                                          {"Name": "closeOrder", "Kind": "WRITE", "State": "current"}]}


def run_operations(tmp_path: Path, root: Path, response: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", str(GRADER), "operations", str(root), "orders", *OPERATIONS],
                          text=True, capture_output=True, env=stub(tmp_path, response))


def golden_with(keys: str) -> str:
    return GOLDEN.read_text().replace("\nDataPropertyDomain", "\n" + keys + "DataPropertyDomain", 1)


def test_operations_pass_when_current_compiled_and_every_class_is_keyed(tmp_path):
    root = solution(tmp_path, golden_with(KEYS))
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 0, result.stdout
    assert "OK:" in result.stdout


def test_operations_fail_when_a_declared_class_has_no_key(tmp_path):
    keys = 'AnnotationAssertion(:datatype :SalesOrder.orderNumber "key")\n'
    root = solution(tmp_path, golden_with(keys))
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 1
    assert "no key for Customer" in result.stdout


def test_operations_fail_when_no_class_has_a_key(tmp_path):
    root = solution(tmp_path, golden_with(""))
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 1
    assert "Customer" in result.stdout and "SalesOrder" in result.stdout


def test_operations_fail_when_an_operation_is_not_current(tmp_path):
    root = solution(tmp_path, golden_with(KEYS))
    result = run_operations(tmp_path, root, listing("stale"))
    assert result.returncode == 1
    assert "ordersByStatus" in result.stdout


def test_operations_fail_when_a_source_imports_more_than_define_operation(tmp_path):
    source = 'import { defineOperation } from "@uipath/ontology-operations";\nimport fs from "fs";\n'
    root = solution(tmp_path, golden_with(KEYS), source)
    result = run_operations(tmp_path, root, listing())
    assert result.returncode == 1
    assert "imports more than defineOperation" in result.stdout


def read_run(rows: list[dict], sql: str) -> dict:
    return {"Result": "Success", "Data": {"Statements": [{"Kind": "read", "Sql": sql, "Rows": len(rows)}], "Result": rows}}


def run_oprun(tmp_path: Path, response: dict, records: Path = RECORDS) -> subprocess.CompletedProcess:
    root = tmp_path / "OrdersModel"
    (root / ".ontology-operations/orders").mkdir(parents=True)
    return subprocess.run([sys.executable, "-I", str(GRADER), "oprun", str(root), "orders", "ordersByStatus",
                           '{"status": 0}', str(records), "status", "orderNumber", "SO-1", "SO-3"],
                          text=True, capture_output=True, env=stub(tmp_path, response))


FILTERED = 'select "so"."orderNumber" from "SalesOrder" as "so" where ("so"."status" = :status) order by "so"."orderNumber" limit 100'
UNFILTERED = 'select "so"."orderNumber", "so"."status" from "SalesOrder" as "so" where 1 = 1 order by "so"."orderNumber" limit 100'
MATCHING = [{"OrderNumber": "SO-1", "Status": 0}, {"OrderNumber": "SO-3", "Status": 0}]


def test_oprun_passes_when_the_statement_filters_and_only_matching_rows_return(tmp_path):
    result = run_oprun(tmp_path, read_run(MATCHING, FILTERED))
    assert result.returncode == 0, result.stdout
    assert "SO-1, SO-3" in result.stdout


def test_oprun_fails_when_the_statement_has_no_status_predicate(tmp_path):
    result = run_oprun(tmp_path, read_run(MATCHING, UNFILTERED))
    assert result.returncode == 1
    assert "filters on status" in result.stdout


def test_oprun_fails_when_a_non_matching_row_returns(tmp_path):
    rows = MATCHING + [{"OrderNumber": "SO-2", "Status": 1}]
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
                    "--solution-folder", copy, "--input", '{"status": 0}', "--output", "json"]
    assert "--yes" not in argv and "-y" not in argv  # a local mock run never needs confirmation


def test_oprun_without_enough_arguments_prints_the_usage(tmp_path):
    result = subprocess.run([sys.executable, "-I", str(GRADER), "oprun", "OrdersModel", "orders"],
                            text=True, capture_output=True, env=stub(tmp_path, {}))
    assert result.returncode == 1
    assert "check_ontology.py oprun" in result.stdout


def test_operations_listing_is_read_locally_from_the_solution(tmp_path):
    root = solution(tmp_path, golden_with(KEYS))
    run_operations(tmp_path, root, listing())
    (argv,) = calls(tmp_path)
    assert argv[:3] == ["ont", "operations", "list"] and "--local" in argv
