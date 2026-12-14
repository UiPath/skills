"""Calibrates check_sdd_data_model.py: an ideal section scores 1.0 and each defect costs its component."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_sdd_data_model import score  # noqa: E402

GOLDEN = json.loads((HERE / "golden.json").read_text(encoding="utf-8"))
SCRIPT = HERE.parents[3] / "skills" / "uipath-planner" / "scripts" / "data-model-check.mjs"
HEADER = "| Object | Source of record | Written by | Read by | Existing |\n|---|---|---|---|---|\n"
LONG_HEADER = "| Object | Source of record | Fields | Links | Written by | Read by | Existing |\n|---|---|---|---|---|---|---|\n"
LISTING_HEADER = "| Object | Fields | Links |\n|---|---|---|\n"
KNOWN = [o for o in GOLDEN["objects"] if o["sourceOfRecord"] != "pending"]
N = len(GOLDEN["objects"])


def field_entry(f):
    return f"{f['name']}: {f['type']}" + (" (required)" if f.get("required") else "")


def link_entry(l):
    return f"{l['field']} → {l['target']} ({l['bound']})"


def listing(fields=field_entry, links=link_entry, drop=()):
    rows = []
    for o in GOLDEN["objects"]:
        if o["name"] in drop:
            continue
        rows.append(f"| {o['name']} | {', '.join(map(fields, o['fields'])) or '—'} | {', '.join(map(links, o['links'])) or '—'} |\n")
    return "Fields and links, copied from the model; the build reads the model:\n\n" + LISTING_HEADER + "".join(rows)


def sdd(source=lambda o: o["sourceOfRecord"], written=lambda o: "—", drop=(), repeat_model=False, below=None):
    rows = []
    for o in GOLDEN["objects"]:
        if o["name"] in drop:
            continue
        model = f" {', '.join(map(field_entry, o['fields'])) or '—'} | {', '.join(map(link_entry, o['links'])) or '—'} |" if repeat_model else ""
        rows.append(f"| {o['name']} | {source(o)} |{model} {written(o)} | Insights flow | — |\n")
    below = listing(drop=drop) if below is None else below
    return ("# SDD\n\n### Data model\n\nOntology: ontology/schema.ofn · ontology/constraints-shapes.ttl\n\n"
            + (LONG_HEADER if repeat_model else HEADER) + "".join(rows) + "\n" + below + "\nLifecycle: *not modelled*\n\n## Next\n")


def test_the_ideal_section_scores_one():
    assert score(sdd(), GOLDEN)[0] == 1.0


def test_the_listing_the_skill_prints_for_the_fixture_scores_one():
    printed = subprocess.run(["node", str(SCRIPT), "--print", str(HERE / "fixtures" / "ontology" / "schema.ofn"),
                              str(HERE / "fixtures" / "ontology" / "constraints-shapes.ttl")], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert score(sdd(below=printed), GOLDEN)[0] == 1.0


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
    assert total == pytest.approx(1 - 0.25 * len(KNOWN) / N, abs=1e-4)
    assert any("source of record not the connector" in n for n in notes)


def test_the_system_without_its_connector_costs_the_source_component():
    total, _ = score(sdd(source=lambda o: "pending" if o["sourceOfRecord"] == "pending" else "SQL Server"), GOLDEN)
    assert total == pytest.approx(1 - 0.25 * len(KNOWN) / N, abs=1e-4)


def test_a_pending_source_filled_in_costs_its_share():
    total, _ = score(sdd(source=lambda o: "Database Hub (SQL Server)"), GOLDEN)
    assert total == pytest.approx(1 - 0.25 / N, abs=1e-4)


def test_fields_and_links_as_columns_of_the_table_cost_the_short_component():
    total, notes = score(sdd(repeat_model=True), GOLDEN)
    assert total == pytest.approx(0.90)
    assert any("the listing holds them" in n for n in notes)


def test_no_listing_costs_fields_and_links_and_fails_the_threshold():
    total, notes = score(sdd(below="Fields and links: see the model.\n"), GOLDEN)
    assert total == pytest.approx(0.65)
    assert any("no `| Object | Fields | Links |` listing" in n for n in notes)


def test_field_names_without_the_models_types_keep_half_the_fields_component():
    with_fields = sum(1 for o in GOLDEN["objects"] if o["fields"])
    total, _ = score(sdd(below=listing(fields=lambda f: f["name"])), GOLDEN)
    assert total == pytest.approx(1 - 0.25 * 0.5 * with_fields / N, abs=1e-4)


def test_a_required_bound_the_model_does_not_give_costs_that_field():
    total, _ = score(sdd(below=listing(fields=lambda f: f"{f['name']}: {f['type']} (required)")), GOLDEN)
    assert 0.85 < total < 1.0


def test_a_link_without_its_bound_costs_the_links_component():
    total, _ = score(sdd(below=listing(links=lambda l: f"{l['field']} → {l['target']}")), GOLDEN)
    assert total == pytest.approx(0.90)


def test_a_writer_on_a_federated_row_costs_nothing():
    assert score(sdd(written=lambda o: "Insights flow"), GOLDEN)[0] == 1.0


def test_a_missing_object_costs_objects_source_fields_and_its_links():
    total, notes = score(sdd(drop=("Member",)), GOLDEN)
    assert 0.8 < total < 0.95
    assert "objects missing: ['member']" in notes


def test_a_listing_under_its_own_subheading_is_still_read():
    text = sdd().replace("Fields and links, copied from the model; the build reads the model:", "#### Fields and links")
    assert score(text, GOLDEN)[0] == 1.0
