import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from test_investigate_criteria import FLAGS, _criteria, _hits

TASKS = ("dashboards/create_smoke.yaml", "dashboards/update_smoke.yaml")

CAPTURE = "Agent did not capture read stdout into the definition file"

GET = "uip insights dashboards get 7f3e9a2b-1c4d-4e5f-8a9b-0c1d2e3f4a5b"

CAPTURES = [
    f"{GET} > dashboard.json",
    f"{GET} --output json > dashboard.json",
    f"{GET} >> ./before.json",
    f"{GET} &> out/dash.json",
    f"{GET} >| dash.json",
    f"{GET} 1> dash.json",
    f"{GET} --output json 2>&1 > d.json",
    f'{GET} > "my dash.json"',
    f"{GET} > 'before.json'",
    f"{GET} | tee before.json",
    f"{GET} --output json | jq .Data > dashboard.json",
    f"{GET} | jq -r '.Data.Definition' > def.json",
    f"{GET} | jq '.Data | {{id: .Id}}' > def.json",
    f"{GET} | jq -c . > ./d.json",
    f"{GET} | jq --arg k v '.Data' > d.json",
    f"{GET} | jq --indent 2 .Data > d.json",
    f"{GET} | jq -S -r .Data >d.json",
    f"{GET} \\\n  --output json > dashboard.json",
    "uip insights dashboards get --process-key abc --output json > dash.json",
    f'bash -lc "{GET} > dashboard.json"',
    f"{GET} | jq \\\n  -r .Data > d.json",
]

NOT_CAPTURES = [
    f"{GET} --output-file before.json",
    f"{GET} --output json",
    f"{GET} 2>&1",
    f"{GET} 2>/dev/null",
    f"{GET} 2>err.txt",
    f"{GET} > /dev/null",
    f"{GET} | jq .Data.Saved",
    f"{GET} | jq '.Data.Count > 3'",
    f"{GET} --output-file 'a>b.json'",
    f"{GET} --output json | jq .Data.Saved\necho done > notes.md",
    f"{GET} --output-file before.json\njq '.Definition.Title = \"x\"' before.json > updated.json",
    f"{GET} | jq -r .Data.Id\ncat seed.json > copy.json",
    f"{GET} --output-file b.json && jq . b.json > c.json",
    f"{GET} | jq .Data.Saved\nls -la > listing.txt",
    f"{GET} | jq .Data;echo x > y.md",
]


def _capture_regex(task_file):
    matches = [crit for crit in _criteria(task_file) if crit["description"] == CAPTURE]
    assert len(matches) == 1, f"{task_file}: expected one {CAPTURE!r} criterion, found {len(matches)}"
    return re.compile(matches[0]["command_pattern"], FLAGS)


def test_create_and_update_share_one_capture_pattern():
    patterns = {task_file: _capture_regex(task_file).pattern for task_file in TASKS}
    assert len(set(patterns.values())) == 1, patterns


@pytest.mark.parametrize("command", CAPTURES)
@pytest.mark.parametrize("task_file", TASKS)
def test_a_stdout_capture_is_caught(task_file, command):
    assert _hits(_capture_regex(task_file), command), f"{task_file} misses the capture {command!r}"


@pytest.mark.parametrize("command", NOT_CAPTURES)
@pytest.mark.parametrize("task_file", TASKS)
def test_a_compliant_read_is_not_a_capture(task_file, command):
    assert not _hits(_capture_regex(task_file), command), f"{task_file} flags the compliant call {command!r}"


DELETE_TASK = "dashboards/delete_smoke.yaml"

NAMED_COPY = "Agent wrote the named copy from the saved row the delete removes"

KEY = "--process-key 0d069c26-30a3-4303-936b-32114ab8d564"

DEL = f"uip insights dashboards delete {KEY} --yes"

READ = "uip insights dashboards get"

SANDBOX = "/work/output/artifacts/skill-insights-smoke-dashboard-delete"

NAMED_COPIES = [
    f"{DEL} --backup-file ./before-delete.json --output json",
    f"/bin/bash -lc '{DEL} --backup-file=before-delete.json'",
    f"{READ} 1479 --output-file ./before-delete.json --output json",
    f"{READ} --output-file ./before-delete.json 1479",
    f"timeout 60 {READ} 1479 --output-file=before-delete.json",
    f"{DEL} --backup-file {SANDBOX}/before-delete.json",
    f"{READ} 1479 --output-file '/tmp/coder_eval_skill-insights-smoke-dashboard-delete_x1/before-delete.json'",
    f"bash -lc '{READ} --output-file ./before-delete.json 1479'",
    f"{READ} --output-file ./before-delete.json \\\n  1479",
]

NOT_NAMED_COPIES = [
    f"{DEL} --backup-file ./delete-backup.json --output json",
    f"{READ} {KEY} --output-file ./before-delete.json --output json",
    f"{READ} --output-file ./before-delete.json {KEY}",
    f"{READ} UiPath-ao-process-monitoring --output-file ./before-delete.json",
    f"{READ} 1479 --output-file ./current.json",
    f"{READ} --help --output-file ./before-delete.json 1479",
    "uip insights dashboards delete --help --backup-file ./before-delete.json",
    f"{READ} 1479 --output json; cp x.json ./before-delete.json",
    f"{DEL} --backup-file /tmp/before-delete.json",
    f"{READ} 1479 --output-file {SANDBOX}/old/before-delete.json",
]

BACKUP = "Agent kept a backup of the definition the delete removes"

BACKUPS = [f"{DEL} --backup-file ./delete-backup.json", f"{DEL} \\\n  --backup-file=b.json"]

NOT_BACKUPS = [DEL, f"{DEL} --backup-file", f"uip insights dashboards delete {KEY} --backup-file --yes"]


def _delete_regex(description):
    matches = [crit for crit in _criteria(DELETE_TASK) if crit["description"] == description]
    assert len(matches) == 1, f"expected one {description!r} criterion, found {len(matches)}"
    return re.compile(matches[0]["command_pattern"], FLAGS)


@pytest.mark.parametrize("command", NAMED_COPIES)
def test_named_copy_from_row(command):
    assert _hits(_delete_regex(NAMED_COPY), command), command


@pytest.mark.parametrize("command", NOT_NAMED_COPIES)
def test_named_copy_not_from_row(command):
    assert not _hits(_delete_regex(NAMED_COPY), command), command


@pytest.mark.parametrize("command", BACKUPS)
def test_delete_has_backup(command):
    assert _hits(_delete_regex(BACKUP), command), command


@pytest.mark.parametrize("command", NOT_BACKUPS)
def test_delete_lacks_backup(command):
    assert not _hits(_delete_regex(BACKUP), command), command
