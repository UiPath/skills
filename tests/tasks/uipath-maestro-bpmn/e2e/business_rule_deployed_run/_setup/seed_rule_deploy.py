#!/usr/bin/env python3
"""pre_run: give the staged ClaimsRouting solution this run's name, and name the folder it deploys into.

Renames `./ClaimsRouting` and its `.uipx` to `ClaimsRouting<runId>` with a fresh `SolutionId`, so the
package, the Studio Web solution and the deployment all carry the run's id and parallel runs never
share one. Writes `seed.json` with api_workflow_composition's keys, so that task's
`_setup/teardown.py` (mounted beside this file) reclaims the deployment, the folder, the package
and the Studio Web solution by `runId` and `solutionName`. The runtime inputs are picked by the
grader after the agent stops.
"""
import json
import subprocess
import sys
import uuid
from pathlib import Path

PARENT_FOLDER_PATH = "Shared/uipath-maestro-bpmn-e2e"
STAGED = "ClaimsRouting"


# Three folder calls at most fit inside the task's 150 s pre_run budget.
CALL_TIMEOUT = 40


def uip_json(*args):
    try:
        r = subprocess.run(["uip", *args, "--output", "json"], capture_output=True, text=True, timeout=CALL_TIMEOUT)
    except subprocess.TimeoutExpired:
        sys.exit(f"seed_rule_deploy.py: `uip {' '.join(args)}` timed out after {CALL_TIMEOUT}s")
    try:
        return json.loads(r.stdout) if r.stdout.strip() else {}
    except json.JSONDecodeError:
        return {}


def ensure_parent_folder(path):
    if uip_json("or", "folders", "get", path).get("Result") == "Success":
        return
    parent, _, name = path.rpartition("/")
    created = uip_json("or", "folders", "create", name, "--parent", parent)
    if created.get("Result") == "Success" or uip_json("or", "folders", "get", path).get("Result") == "Success":
        return
    msg = created.get("Message") or created.get("Instructions") or "unknown error"
    sys.exit(f"seed_rule_deploy.py: failed to ensure parent folder {path}: {msg}")


ensure_parent_folder(PARENT_FOLDER_PATH)

run_id = uuid.uuid4().hex[:8]
solution_name = f"{STAGED}{run_id}"
staged = Path(STAGED)
if not (staged / f"{STAGED}.uipx").is_file():
    sys.exit(f"seed_rule_deploy.py: the staged solution ./{STAGED} is missing")
manifest = json.loads((staged / f"{STAGED}.uipx").read_text(encoding="utf-8"))
manifest["SolutionId"] = str(uuid.uuid4())
(staged / f"{STAGED}.uipx").unlink()
(staged / f"{solution_name}.uipx").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
staged.rename(solution_name)

seed = {
    "runId": run_id,
    "parentFolderPath": PARENT_FOLDER_PATH,
    "folderName": f"rule-deploy-run-{run_id}",
    "solutionName": solution_name,
}
Path("seed.json").write_text(json.dumps(seed, indent=2) + "\n", encoding="utf-8")
# The cleanup targets and the teardown that post_run runs live outside the agent's workspace.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from teardown import record_owner  # noqa: E402

record_owner(Path.cwd(), seed)
print(json.dumps(seed))
