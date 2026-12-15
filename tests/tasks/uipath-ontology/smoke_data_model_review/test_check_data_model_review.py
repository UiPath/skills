"""Calibrates check_data_model_review.py: an ideal pack scores 1.0 and each defect costs its part."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_data_model_review import score  # noqa: E402

MODEL = "student-club-insights"
CLASSES = ["Event", "Major", "ZipCode", "Attendance", "Budget", "Expense", "Income", "Member"]


def ideal():
    return {
        "pack": {"model": MODEL, "run": f"run:{MODEL}/<START_TIMESTAMP>",
                 "inputs": [{"path": "schema.ofn"}, {"path": "constraints-shapes.ttl"}]},
        "model": {"model": MODEL, "classes": [{"id": f"cls:{c}", "sourceOfRecord": "UiPath"} for c in CLASSES]},
        "partition": {"model": MODEL, "federated": [], "dropped": [],
                      "native": [{"id": f"grp:{c}", "entityName": c, "classes": [f"cls:{c}"], "pattern": "native"}
                                 for c in CLASSES]},
        "entities": {"version": 2, "model": MODEL, "choiceSets": {}, "entities": {
            c: {"kind": "native", "realizes": [{"class": c, "role": "owner"}],
                "fields": {"MemberRef": {"type": "RELATIONSHIP", "target": "Member"}} if c == "Attendance" else {}}
            for c in CLASSES}},
        "ledger": {"rows": [
            {"id": "D1", "kind": "decision", "phase": "4", "subject": [], "chose": "a", "over": ["b"], "why": "c"},
            {"id": "E1", "kind": "exception", "phase": "4", "subject": [], "blocks": ["ent:Member"],
             "needs": "display field", "recommends": "MemberId"}]},
    }


def write(tmp: Path, pack: dict):
    for key, data in pack.items():
        (tmp / f"{MODEL}-{key}.json").write_text(json.dumps(data), encoding="utf-8")


def test_the_ideal_pack_scores_one(tmp_path):
    write(tmp_path, ideal())
    assert score(tmp_path, MODEL, CLASSES)[0] == 1.0


def test_an_empty_folder_scores_zero(tmp_path):
    assert score(tmp_path, MODEL, CLASSES)[0] == 0.0


def test_a_class_sent_to_the_federated_lane_costs_model_and_partition(tmp_path):
    pack = ideal()
    pack["model"]["classes"][0]["sourceOfRecord"] = "SQL Server"
    pack["partition"]["native"].pop(0)
    pack["partition"]["federated"] = [{"id": "grp:Event", "classes": ["cls:Event"]}]
    write(tmp_path, pack)
    total, parts = score(tmp_path, MODEL, CLASSES)
    assert total == 0.6 and parts["model"] and parts["partition"]


def test_an_unrealized_class_costs_the_manifest(tmp_path):
    pack = ideal()
    del pack["entities"]["entities"]["ZipCode"]
    write(tmp_path, pack)
    total, parts = score(tmp_path, MODEL, CLASSES)
    assert total == 0.8 and "ZipCode" in parts["entities"][0]


def test_a_reused_ledger_id_and_a_bare_exception_cost_the_ledger(tmp_path):
    pack = ideal()
    pack["ledger"]["rows"].append({"id": "E1", "kind": "exception", "phase": "4", "subject": []})
    write(tmp_path, pack)
    total, parts = score(tmp_path, MODEL, CLASSES)
    assert total == 0.8 and any("reused" in w for w in parts["ledger"])


def test_the_pack_names_both_inputs(tmp_path):
    pack = ideal()
    pack["pack"]["inputs"] = [{"path": "schema.ofn"}]
    write(tmp_path, pack)
    assert score(tmp_path, MODEL, CLASSES)[1]["pack"] == ["inputs miss constraints-shapes.ttl"]
