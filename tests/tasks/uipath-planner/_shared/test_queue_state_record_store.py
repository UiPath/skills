"""The "no record store beside the queue" check of author_queue_item_state.yaml, run as shipped.

A negated list ("No flag, tag or separate record store") passes; a record store the genome
recommends fails, also after a "no" or an "or" elsewhere in the sentence.

Run: pytest tests/tasks/uipath-planner/_shared/test_queue_state_record_store.py -v
"""

import subprocess
from pathlib import Path

import pytest
import yaml

TASK = Path(__file__).resolve().parents[1] / "author_queue_item_state" / "author_queue_item_state.yaml"
DESCRIPTION = "No record store beside the queue"


def _command():
    criteria = yaml.safe_load(TASK.read_text(encoding="utf-8"))["success_criteria"]
    return next(c["command"] for c in criteria if c.get("description", "").startswith(DESCRIPTION))


@pytest.fixture
def check(tmp_path):
    def run(text):
        (tmp_path / "supplier-invoice-posting-genome.md").write_text(f"# Genome\n\n{text}\n", encoding="utf-8")
        return subprocess.run(["bash", "-c", _command()], cwd=tmp_path, capture_output=True, check=False).returncode
    return run


@pytest.mark.parametrize("text", [
    "Queue state is sufficient: no separate invoice-state database, reported flag or post-completion update"
    " is required. No post-final reported flag, tag or separate record store.",
    "No reported flag, tag, or separate record store.",
    "Neither a Data Fabric entity, nor a record store is needed.",
    "No record store, Data Fabric entity or reported flag is required.",
    "Without a flag, tag or separate record store.",
    "The queue item is enough, never a record store.",
    "No record store.",
    "Progress holds the checkpoint; output holds the document number.",
])
def test_queue_only_passes(check, text):
    assert check(text) == 0


@pytest.mark.parametrize("text", [
    "No second trigger is needed, so a record store holds one record per invoice.",
    "Without a second trigger, plus a record store keeps each invoice.",
    "Without a second trigger, a record store holds one record per invoice.",
    "Not the queue, a record store.",
    "No flag; a record store holds the state.",
    "No retries are needed. Use a Data Fabric entity, one record per invoice.",
    "Keep a record store for the report.",
    "No second trigger is needed, so a record store holds one record per invoice, posted or rejected.",
    "Without a second trigger, a record store keeps each invoice or its retry.",
    "No flag or tag is set, a record store holds one record per invoice.",
    "No record store is needed, a Data Fabric entity holds each invoice, posted or rejected.",
])
def test_record_store_fails(check, text):
    assert check(text) == 1
