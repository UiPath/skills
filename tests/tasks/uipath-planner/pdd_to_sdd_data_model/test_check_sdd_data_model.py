"""Calibrates check_sdd_data_model.py: an ideal table scores 1.0 and each defect costs its component."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_sdd_data_model import score  # noqa: E402

GOLDEN = json.loads((HERE / "golden.json").read_text(encoding="utf-8"))
HEADER = "| Entity | Source of record | Fields | Links | Written by | Read by |\n|---|---|---|---|---|---|\n"
KNOWN = [o for o in GOLDEN["objects"] if o["sourceOfRecord"] != "pending"]


def sdd(source=lambda o: o["sourceOfRecord"], written=lambda o: "—", drop=(), with_link_fields=False):
    rows = []
    for o in GOLDEN["objects"]:
        if o["name"] in drop:
            continue
        names = [f"{f['name']}: {f['type']}" for f in o["fields"]]
        if with_link_fields:
            names += [f"{l['field']}: xsd:string" for l in o["links"]]
        fields = ", ".join(names) or "—"
        links = ", ".join(f"{l['field']} → {l['target']} (to-one)" for l in o["links"]) or "—"
        rows.append(f"| {o['name']} | {source(o)} | {fields} | {links} | {written(o)} | Insights flow |\n")
    return "# SDD\n\n### Data model\n\n" + HEADER + "".join(rows) + "\n## Next\n"


def test_the_ideal_table_scores_one():
    assert score(sdd(), GOLDEN)[0] == 1.0


def test_the_connector_alone_is_a_known_source():
    assert score(sdd(source=lambda o: "pending" if o["sourceOfRecord"] == "pending" else "Database Hub"), GOLDEN)[0] == 1.0


def test_no_table_scores_zero():
    assert score("# SDD\n\nNo data model here.\n", GOLDEN)[0] == 0.0


def test_copying_the_connection_and_table_into_the_source_of_record_costs_the_source_component():
    def copied(o):
        if o["sourceOfRecord"] == "pending":
            return "pending"
        return f"Database Hub (SQL Server, `birdadmin_sqlserver`, table `bird_student_club_{o['name'].lower()}`)"

    total, notes = score(sdd(source=copied), GOLDEN)
    assert total == pytest.approx(1 - 0.2 * len(KNOWN) / len(GOLDEN["objects"]))
    assert any("source of record not the connector" in n for n in notes)


def test_the_system_without_its_connector_costs_the_source_component():
    total, _ = score(sdd(source=lambda o: "pending" if o["sourceOfRecord"] == "pending" else "SQL Server"), GOLDEN)
    assert total == pytest.approx(1 - 0.2 * len(KNOWN) / len(GOLDEN["objects"]))


def test_a_pending_source_filled_in_costs_its_share():
    total, _ = score(sdd(source=lambda o: "Database Hub (SQL Server)"), GOLDEN)
    assert total == pytest.approx(1 - 0.2 / len(GOLDEN["objects"]))


def test_a_link_named_among_the_fields_costs_nothing():
    assert score(sdd(with_link_fields=True), GOLDEN)[0] == 1.0


def test_a_writer_on_a_federated_row_costs_nothing():
    assert score(sdd(written=lambda o: "Insights flow"), GOLDEN)[0] == 1.0


def test_a_missing_object_costs_objects_fields_source_and_its_links():
    total, notes = score(sdd(drop=("Member",)), GOLDEN)
    assert 0.6 < total < 0.9
    assert "objects missing: ['member']" in notes
